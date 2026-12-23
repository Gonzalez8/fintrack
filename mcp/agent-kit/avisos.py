#!/usr/bin/env python3
"""Scheduled notices for the agent folder.

Cron runs it every few minutes. It reads automatizaciones.md, starts the user's agent without a screen for each task
whose time has come (with the READ-ONLY Fintrack token) and delivers the answer, unless the agent says there is
nothing to tell. AVISOS_ENTREGA picks where: "bandeja" (default) leaves it in .avisos/bandeja.md for the agent to tell
in the next conversation (AVISOS_PING=telegram adds a short Telegram ping without figures); "telegram" sends the whole
text (Telegram used as the chat with the agent) and keeps it in .avisos/historial.md. Standard library only.

    python3 avisos.py                          run the tasks that are due (what cron calls)
    python3 avisos.py --listar                 check automatizaciones.md and show when each task runs
    python3 avisos.py --ahora "Nombre"         run one task now and deliver it
    python3 avisos.py --ahora "Nombre" --en-seco   run it now and print the answer instead of sending it
    python3 avisos.py --telegram-chat          show the chat id of whoever last wrote to the bot
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASKS_FILE = HERE / "automatizaciones.md"
STATE_DIR = HERE / ".avisos"
# A task missed while the server was off still runs if it is no later than this; never twice, never piled up
CATCH_UP = timedelta(hours=2)
AGENT_TIMEOUT = 600
TELEGRAM_LIMIT = 4000
DEFAULT_MAX_PER_DAY = 5
HISTORY_KEEP = 30
AGENTS = ("claude", "gemini", "codex")

DAY_WORDS = {
    "lun": 0, "lunes": 0, "mar": 1, "martes": 1, "mie": 2, "miercoles": 2, "jue": 3, "jueves": 3,
    "vie": 4, "viernes": 4, "sab": 5, "sabado": 5, "dom": 6, "domingo": 6,
}  # fmt: skip
WEEKDAY_NAMES = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def plain(text: str) -> str:
    """Lowercase without accents, so 'Cuándo' and 'cuando' or 'miércoles' and 'miercoles' match."""
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


@dataclass
class Task:
    name: str
    weekdays: frozenset[int]  # empty = any day of the week
    month_days: frozenset[int]  # empty = any day of the month
    times: tuple[time, ...]
    what: str
    quiet: str
    active: bool

    def slots(self, day: date) -> list[datetime]:
        if self.weekdays and day.weekday() not in self.weekdays:
            return []
        if self.month_days and day.day not in self.month_days:
            return []
        return [datetime.combine(day, t) for t in self.times]

    def describe_when(self) -> str:
        days = "todos los días"
        if self.weekdays:
            days = ", ".join(WEEKDAY_NAMES[d] for d in sorted(self.weekdays))
        if self.month_days:
            monthly = "día " + ", ".join(str(d) for d in sorted(self.month_days))
            days = f"{monthly} ({days})" if self.weekdays else monthly
        return f"{days} a las " + ", ".join(t.strftime("%H:%M") for t in self.times)


def parse_when(text: str) -> tuple[frozenset[int], frozenset[int], tuple[time, ...]]:
    p = plain(text)
    times = tuple(sorted({time(int(h), int(m)) for h, m in re.findall(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", p)}))
    if not times:
        raise ValueError("falta la hora (HH:MM)")
    # "día 1", but not the "días 21" of "todos los días 21:15"
    month_days = {int(d) for d in re.findall(r"\bdias? (\d{1,2})\b(?!:)", p)}
    if any(not 1 <= d <= 31 for d in month_days):
        raise ValueError("el día del mes va de 1 a 31")
    weekdays: set[int] = set()
    if "laborable" in p:
        weekdays |= {0, 1, 2, 3, 4}
    if "fin de semana" in p or "fines de semana" in p:
        weekdays |= {5, 6}
    for word in re.findall(r"[a-z]+", p):
        if word in DAY_WORDS:
            weekdays.add(DAY_WORDS[word])
    return frozenset(weekdays), frozenset(month_days), times


def parse_tasks(text: str) -> tuple[list[Task], list[str]]:
    """Each '## Name' section is a task with '- Cuándo:', '- Qué hacer:', '- Cuándo callar:' and '- Estado:' lines."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    tasks: list[Task] = []
    errors: list[str] = []
    seen: set[str] = set()
    for section in re.split(r"^## ", text, flags=re.M)[1:]:
        name, _, body = section.partition("\n")
        name = name.strip()
        fields = {plain(k).strip(): v.strip() for k, v in re.findall(r"^\s*[-*]\s*([^:\n]+):\s*(.*)$", body, re.M)}
        problems = []
        if plain(name) in seen:
            problems.append("nombre repetido")
        seen.add(plain(name))
        when = fields.get("cuando", "")
        what = fields.get("que hacer", "")
        state = plain(fields.get("estado", ""))
        if not what:
            problems.append("falta «Qué hacer»")
        if state.startswith("activ"):
            active = True
        elif "pausa" in state:
            active = False
        else:
            problems.append("«Estado» tiene que ser «activa» o «pausa»")
            active = False
        try:
            weekdays, month_days, times = parse_when(when)
        except ValueError as e:
            problems.append(f"«Cuándo»: {e}")
        if problems:
            errors.append(f"{name or '(sin nombre)'}: " + "; ".join(problems))
            continue
        tasks.append(Task(name, weekdays, month_days, times, what, fields.get("cuando callar", ""), active))
    return tasks, errors


def next_slot(task: Task, now: datetime) -> datetime | None:
    for offset in range(0, 400):
        for slot in task.slots(now.date() + timedelta(days=offset)):
            if slot > now:
                return slot
    return None


def slot_key(task: Task, slot: datetime) -> str:
    return f"{plain(task.name)}|{slot:%Y-%m-%dT%H:%M}"


def due_slots(task: Task, now: datetime, done: dict) -> list[datetime]:
    slots = task.slots(now.date() - timedelta(days=1)) + task.slots(now.date())
    return [s for s in slots if s <= now < s + CATCH_UP and slot_key(task, s) not in done]


def build_prompt(task: Task) -> str:
    quiet = task.quiet or "si no hay nada que el usuario necesite saber hoy"
    return (
        f"Tarea programada «{task.name}». Te estás ejecutando sin nadie delante.\n\n"
        f"Qué hacer: {task.what}\n"
        f"Cuándo callar: {quiet}\n\n"
        "Reglas de esta ejecución: solo lectura. No registres, cambies ni borres nada en Fintrack y no edites "
        "ficheros. Si encuentras algo que habría que registrar, dilo en el mensaje para que el usuario lo haga "
        "después contigo. Usa PERFIL.md y PLAN-FINANCIERO.md si te sirven.\n\n"
        "Si según «Cuándo callar» no hay nada que contar, responde exactamente NADA y nada más. Si no, responde "
        "solo el mensaje para el usuario, breve y en su idioma, sin explicar cómo lo has obtenido. Es para "
        "Telegram: texto plano, sin Markdown (nada de asteriscos ni almohadillas); guiones para las listas y los "
        "enlaces como URL sueltas."
    )


def is_silent(answer: str) -> bool:
    return re.sub(r"[^a-z]", "", plain(answer)) in ("", "nada")


def agent_command(agent: str, prompt: str, last_message: Path, mcp_config: Path | None = None) -> list[str]:
    if agent == "claude":
        # Only this MCP config (whatever else the user registered), and only reading tools without asking
        return [
            "claude", "-p", prompt, "--strict-mcp-config", "--mcp-config", str(mcp_config or HERE / ".mcp.json"),
            "--allowedTools", "mcp__fintrack", "Read", "Glob", "Grep", "WebSearch", "WebFetch",
        ]  # fmt: skip
    if agent == "gemini":
        return ["gemini", "-p", prompt, "--approval-mode", "yolo", "--allowed-mcp-server-names", "fintrack"]
    if agent == "codex":
        return ["codex", "exec", "--sandbox", "read-only", "--output-last-message", str(last_message), prompt]
    raise ValueError(f"AVISOS_AGENTE tiene que ser uno de {', '.join(AGENTS)}, no «{agent}»")


def run_agent(agent: str, prompt: str, env: dict) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        last_message = Path(tmp) / "last.txt"
        # AVISOS_MCP_CONFIG: for Claude Code users who registered the MCP with `claude mcp add` instead of .mcp.json
        mcp_config = Path(env["AVISOS_MCP_CONFIG"]) if env.get("AVISOS_MCP_CONFIG") else None
        cmd = agent_command(agent, prompt, last_message, mcp_config)
        try:
            result = subprocess.run(
                cmd, cwd=HERE, env=env, capture_output=True, text=True, timeout=AGENT_TIMEOUT, stdin=subprocess.DEVNULL
            )
        except FileNotFoundError:
            raise RuntimeError(f"no encuentro «{cmd[0]}»: ¿está instalado y en el PATH?") from None
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"el agente no terminó en {AGENT_TIMEOUT // 60} minutos") from None
        if result.returncode != 0:
            tail = (result.stderr or result.stdout).strip()[-500:]
            raise RuntimeError(f"el agente terminó con error {result.returncode}: {tail}")
        if last_message.exists():
            return last_message.read_text().strip()
        return result.stdout.strip()


def split_message(text: str, limit: int = TELEGRAM_LIMIT) -> list[str]:
    parts: list[str] = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit)
        cut = cut if cut > limit // 2 else limit
        parts.append(text[:cut].rstrip())
        text = text[cut:].lstrip("\n")
    return parts + ([text] if text else [])


def telegram(token: str, method: str, params: dict) -> dict:
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = urllib.parse.urlencode(params).encode()
    with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=30) as resp:
        body = json.load(resp)
    if not body.get("ok"):
        raise RuntimeError(f"Telegram: {body.get('description', 'error')}")
    return body


def telegram_plugin_dir(env: dict) -> Path:
    """Where Claude Code's Telegram plugin keeps its bot token and allowlist."""
    return Path(env.get("TELEGRAM_STATE_DIR") or Path.home() / ".claude/channels/telegram")


def telegram_target(env: dict) -> tuple[str, str]:
    """Bot token and chat from .env, else from the Telegram plugin (Telegram used as the chat with the agent)."""
    token, chat = env.get("TELEGRAM_BOT_TOKEN"), env.get("TELEGRAM_CHAT_ID")
    plugin = telegram_plugin_dir(env)
    if not token and (plugin / ".env").exists():
        for line in (plugin / ".env").read_text().splitlines():
            if line.strip().startswith("TELEGRAM_BOT_TOKEN="):
                token = line.split("=", 1)[1].strip().strip("'\"")
    if not chat and (plugin / "access.json").exists():
        allowed = json.loads((plugin / "access.json").read_text()).get("allowFrom") or []
        if len(allowed) == 1:  # a private chat's id is the user's id
            chat = str(allowed[0])
    if not token or not chat:
        raise RuntimeError("faltan TELEGRAM_BOT_TOKEN o TELEGRAM_CHAT_ID en .env")
    return token, chat


def send(env: dict, text: str) -> None:
    token, chat = telegram_target(env)
    for part in split_message(text):
        telegram(token, "sendMessage", {"chat_id": chat, "text": part})


def append_entry(path: Path, title: str, text: str, now: datetime, keep: int | None = None) -> None:
    """Adds a '## date · title' entry; with keep, only the newest entries stay."""
    entries = re.split(r"(?m)^(?=## )", path.read_text()) if path.exists() else []
    header = entries.pop(0) if entries and not entries[0].startswith("## ") else ""
    entries.append(f"## {now:%Y-%m-%d %H:%M} · {title}\n\n{text.strip()}\n\n")
    if keep is not None:
        entries = entries[-keep:]
    path.write_text(header + "".join(entries))


def delivery_mode(env: dict) -> str:
    mode = plain(env.get("AVISOS_ENTREGA", "bandeja")).strip() or "bandeja"
    if mode not in ("bandeja", "telegram"):
        raise RuntimeError(f"AVISOS_ENTREGA tiene que ser «bandeja» o «telegram», no «{mode}»")
    return mode


def deliver(task: Task, text: str, env: dict, now: datetime) -> str:
    """Puts a notice where the user reads it: the inbox (told in the next conversation, plus an optional short
    Telegram ping without figures) or the whole text by Telegram. Returns the outcome for the log."""
    if delivery_mode(env) == "telegram":
        send(env, text)
        append_entry(STATE_DIR / "historial.md", task.name, text, now, keep=HISTORY_KEEP)
        return "envió"
    append_entry(STATE_DIR / "bandeja.md", task.name, text, now)
    if plain(env.get("AVISOS_PING", "")).strip() == "telegram":
        try:
            send(env, f"«{task.name}» listo. Pregúntame en el chat.")
        except Exception as e:  # noqa: BLE001 — the notice is already safe in the inbox
            return f"a la bandeja (sin ping: {e})"
        return "a la bandeja + ping"
    return "a la bandeja"


def load_env(path: Path) -> dict:
    """The process environment plus .env (cron starts with an almost empty environment)."""
    env = dict(os.environ)
    if path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
                value = value[1:-1]
            env.setdefault(key.strip(), value)
    home = Path.home()
    extra = [str(home / ".local/bin"), str(home / ".npm-global/bin"), "/usr/local/bin", "/opt/homebrew/bin"]
    env["PATH"] = os.pathsep.join(extra + [env.get("PATH", "/usr/bin:/bin")])
    return env


def agent_env(env: dict) -> dict:
    """Scheduled runs never see the write token: Fintrack itself refuses any write with the read-only one."""
    read_token = env.get("FINTRACK_TOKEN_READ")
    if not read_token:
        raise RuntimeError("falta FINTRACK_TOKEN_READ en .env (un token de solo lectura para los avisos)")
    return {**env, "FINTRACK_TOKEN": read_token}


class State:
    def __init__(self, path: Path):
        self.path = path
        data = json.loads(path.read_text()) if path.exists() else {}
        self.done: dict = data.get("done", {})
        self.failing: dict = data.get("failing", {})
        self.sent: dict = data.get("sent", {})

    def save(self, today: date) -> None:
        week_ago = (today - timedelta(days=7)).isoformat()
        self.done = {k: v for k, v in self.done.items() if k.split("|")[-1][:10] >= week_ago}
        self.sent = {k: v for k, v in self.sent.items() if k >= week_ago}
        payload = {"done": self.done, "failing": self.failing, "sent": self.sent}
        self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=1))


def log(line: str, now: datetime) -> None:
    with (STATE_DIR / "registro.log").open("a") as f:
        f.write(f"{now:%Y-%m-%d %H:%M} · {line}\n")


def run_task(task: Task, env: dict, state: State, now: datetime, dry_run: bool = False) -> str:
    """Runs one task and returns what happened: 'calló', 'envió', 'límite' or 'error: …'."""
    agent = env.get("AVISOS_AGENTE", "claude")
    try:
        answer = run_agent(agent, build_prompt(task), agent_env(env))
        if is_silent(answer):
            outcome = "calló"
            if dry_run:
                print("(el agente no tenía nada que contar)")
        elif dry_run:
            print(answer)
            outcome = "en seco"
        else:
            today = now.date().isoformat()
            limit = int(env.get("AVISOS_MAX_DIA", DEFAULT_MAX_PER_DAY))
            if state.sent.get(today, 0) >= limit:
                outcome = "límite"
            else:
                outcome = deliver(task, answer, env, now)
                state.sent[today] = state.sent.get(today, 0) + 1
        state.failing.pop(plain(task.name), None)
    except Exception as e:  # noqa: BLE001 — any failure is logged and reported once, never retried in a loop
        outcome = f"error: {e}"
        if dry_run:
            print(outcome, file=sys.stderr)
        elif plain(task.name) not in state.failing:
            # One message per task until it works again, not one per run
            state.failing[plain(task.name)] = now.isoformat(timespec="minutes")
            note = f"No se pudo ejecutar ({e}). Detalles en .avisos/registro.log."
            try:
                if delivery_mode(env) == "telegram":
                    send(env, f"Aviso «{task.name}»: {note}")
                else:
                    append_entry(STATE_DIR / "bandeja.md", f"{task.name} (error)", note, now)
            except Exception:  # noqa: BLE001
                pass
    log(f"{task.name} · {outcome}", now)
    return outcome


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Avisos programados de la carpeta del agente")
    parser.add_argument("--listar", action="store_true", help="comprobar automatizaciones.md y ver cuándo toca")
    parser.add_argument("--ahora", metavar="NOMBRE", help="ejecutar una tarea ya")
    parser.add_argument("--en-seco", action="store_true", help="con --ahora: mostrar la respuesta en vez de enviarla")
    parser.add_argument("--telegram-chat", action="store_true", help="ver el chat id de quien escribió al bot")
    args = parser.parse_args(argv)

    env = load_env(HERE / ".env")
    now = datetime.now().replace(second=0, microsecond=0)

    if args.telegram_chat:
        token = env.get("TELEGRAM_BOT_TOKEN")
        if not token:
            print("Falta TELEGRAM_BOT_TOKEN en .env", file=sys.stderr)
            return 1
        updates = telegram(token, "getUpdates", {})["result"]
        chats = {u["message"]["chat"]["id"]: u["message"]["chat"] for u in updates if "message" in u}
        if not chats:
            print("Nadie ha escrito al bot todavía: mándale un mensaje desde Telegram y repite.")
        for chat_id, chat in chats.items():
            print(f"TELEGRAM_CHAT_ID={chat_id}  ({chat.get('first_name') or chat.get('title') or ''})")
        return 0

    tasks, errors = parse_tasks(TASKS_FILE.read_text() if TASKS_FILE.exists() else "")

    if args.listar:
        for t in tasks:
            nxt = next_slot(t, now) if t.active else None
            status = f"próxima: {nxt:%a %d/%m %H:%M}" if nxt else ("en pausa" if not t.active else "sin fecha")
            print(f"- {t.name}: {t.describe_when()} · {status}")
        for e in errors:
            print(f"ERROR {e}", file=sys.stderr)
        if not tasks and not errors:
            print("No hay tareas en automatizaciones.md")
        return 1 if errors else 0

    STATE_DIR.mkdir(exist_ok=True)
    lock = (STATE_DIR / "lock").open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return 0  # the previous run is still working
    state = State(STATE_DIR / "estado.json")

    if args.ahora:
        task = next((t for t in tasks if plain(t.name) == plain(args.ahora)), None)
        if not task:
            print(f"No hay ninguna tarea «{args.ahora}» en automatizaciones.md", file=sys.stderr)
            return 1
        outcome = run_task(task, env, state, now, dry_run=args.en_seco)
        state.save(now.date())
        return 1 if outcome.startswith("error") else 0

    for e in errors:
        log(f"automatizaciones.md · {e}", now)
    for task in tasks:
        if not task.active:
            continue
        for slot in due_slots(task, now, state.done):
            # Marked before running: a failure is reported once, not retried every few minutes
            state.done[slot_key(task, slot)] = now.isoformat(timespec="minutes")
            run_task(task, env, state, now)
    state.save(now.date())
    return 0


if __name__ == "__main__":
    sys.exit(main())
