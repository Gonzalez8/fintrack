#!/usr/bin/env python3
"""Scheduled notices for the agent folder.

Cron runs it every few minutes. It reads automations.md, starts the user's agent without a screen for each task whose
time has come (with the READ-ONLY Fintrack token) and delivers the answer, unless the agent says there is nothing to
tell. NOTICES_DELIVERY picks where: "inbox" (default) leaves it in .notices/inbox.md for the agent to tell in the next
conversation (NOTICES_PING=telegram adds a short Telegram ping without figures); "telegram" sends the whole text
(Telegram used as the chat with the agent) and keeps it in .notices/history.md. Standard library only.

    python3 notices.py                          run the tasks that are due (what cron calls)
    python3 notices.py --list                   check automations.md and show when each task runs
    python3 notices.py --now "Name"             run one task now and deliver it
    python3 notices.py --now "Name" --dry-run   run it now and print the answer instead of delivering it
    python3 notices.py --telegram-chat          show the chat id of whoever last wrote to the bot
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
TASKS_FILE = HERE / "automations.md"
STATE_DIR = HERE / ".notices"
# A task missed while the server was off still runs if it is no later than this; never twice, never piled up
CATCH_UP = timedelta(hours=2)
AGENT_TIMEOUT = 600
TELEGRAM_LIMIT = 4000
DEFAULT_MAX_PER_DAY = 5
HISTORY_KEEP = 30
AGENTS = ("claude", "gemini", "codex")

# Days are understood in English and Spanish
DAY_WORDS = {
    "mon": 0, "monday": 0, "tue": 1, "tues": 1, "tuesday": 1, "wed": 2, "wednesday": 2,
    "thu": 3, "thur": 3, "thurs": 3, "thursday": 3, "fri": 4, "friday": 4,
    "sat": 5, "saturday": 5, "sun": 6, "sunday": 6,
    "lun": 0, "lunes": 0, "mar": 1, "martes": 1, "mie": 2, "miercoles": 2, "jue": 3, "jueves": 3,
    "vie": 4, "viernes": 4, "sab": 5, "sabado": 5, "dom": 6, "domingo": 6,
}  # fmt: skip
WEEKDAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def plain(text: str) -> str:
    """Lowercase without accents, so 'Miércoles' and 'miercoles' match."""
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
        days = "every day"
        if self.weekdays:
            days = ", ".join(WEEKDAY_NAMES[d] for d in sorted(self.weekdays))
        if self.month_days:
            monthly = "day " + ", ".join(str(d) for d in sorted(self.month_days))
            days = f"{monthly} ({days})" if self.weekdays else monthly
        return f"{days} at " + ", ".join(t.strftime("%H:%M") for t in self.times)


def parse_when(text: str) -> tuple[frozenset[int], frozenset[int], tuple[time, ...]]:
    p = plain(text)
    times = tuple(sorted({time(int(h), int(m)) for h, m in re.findall(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", p)}))
    if not times:
        raise ValueError("no time (HH:MM)")
    # "day 1" / "día 1", but not the "day 21" of "every day 21:15"
    month_days = {int(d) for d in re.findall(r"\b(?:days?|dias?) (\d{1,2})\b(?!:)", p)}
    if any(not 1 <= d <= 31 for d in month_days):
        raise ValueError("the day of the month goes from 1 to 31")
    weekdays: set[int] = set()
    if "weekday" in p or "laborable" in p:
        weekdays |= {0, 1, 2, 3, 4}
    if "weekend" in p or "fin de semana" in p or "fines de semana" in p:
        weekdays |= {5, 6}
    for word in re.findall(r"[a-z]+", p):
        if word in DAY_WORDS:
            weekdays.add(DAY_WORDS[word])
    return frozenset(weekdays), frozenset(month_days), times


def parse_tasks(text: str) -> tuple[list[Task], list[str]]:
    """Each '## Name' section is a task with '- When:', '- Do:', '- Quiet when:' and '- Status:' lines."""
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
            problems.append("repeated name")
        seen.add(plain(name))
        what = fields.get("do", "")
        status = plain(fields.get("status", "")).strip()
        if not what:
            problems.append("no 'Do'")
        if status not in ("active", "paused"):
            problems.append("'Status' must be 'active' or 'paused'")
        try:
            weekdays, month_days, times = parse_when(fields.get("when", ""))
        except ValueError as e:
            problems.append(f"'When': {e}")
        if problems:
            errors.append(f"{name or '(no name)'}: " + "; ".join(problems))
            continue
        tasks.append(Task(name, weekdays, month_days, times, what, fields.get("quiet when", ""), status == "active"))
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
    quiet = task.quiet or "when there is nothing the user needs to know today"
    return (
        f'Scheduled task "{task.name}". You are running unattended: nobody is there to answer.\n\n'
        f"Do: {task.what}\n"
        f"Quiet when: {quiet}\n\n"
        "Rules for this run: read only. Do not record, change or delete anything in Fintrack and do not edit files. "
        "If you find something that should be recorded, say so in the message so the user does it with you later. "
        "Use PROFILE.md, FINANCIAL-PLAN.md and MEMORY.md (PERFIL.md and PLAN-FINANCIERO.md in older folders) if "
        "they help.\n\n"
        "If, by 'Quiet when', there is nothing to tell, answer exactly NOTHING and nothing else. Otherwise answer only "
        "the message for the user, short and in their language (the one of the task and of PROFILE.md), without "
        "explaining how you got it. It may be read in Telegram: plain text, no Markdown (no asterisks or hashes); "
        "dashes for lists and links as bare URLs."
    )


def is_silent(answer: str) -> bool:
    return re.sub(r"[^a-z]", "", plain(answer)) in ("", "nothing")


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
    raise ValueError(f"NOTICES_AGENT must be one of {', '.join(AGENTS)}, not '{agent}'")


def run_agent(agent: str, prompt: str, env: dict) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        last_message = Path(tmp) / "last.txt"
        # NOTICES_MCP_CONFIG: for Claude Code users who registered the MCP with `claude mcp add` instead of .mcp.json
        mcp_config = Path(env["NOTICES_MCP_CONFIG"]) if env.get("NOTICES_MCP_CONFIG") else None
        cmd = agent_command(agent, prompt, last_message, mcp_config)
        try:
            result = subprocess.run(
                cmd, cwd=HERE, env=env, capture_output=True, text=True, timeout=AGENT_TIMEOUT, stdin=subprocess.DEVNULL
            )
        except FileNotFoundError:
            raise RuntimeError(f"'{cmd[0]}' not found: is it installed and in the PATH?") from None
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"the agent did not finish in {AGENT_TIMEOUT // 60} minutes") from None
        if result.returncode != 0:
            tail = (result.stderr or result.stdout).strip()[-500:]
            raise RuntimeError(f"the agent failed with exit code {result.returncode}: {tail}")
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
        raise RuntimeError("TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID missing in .env")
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
    mode = plain(env.get("NOTICES_DELIVERY", "inbox")).strip() or "inbox"
    if mode not in ("inbox", "telegram"):
        raise RuntimeError(f"NOTICES_DELIVERY must be 'inbox' or 'telegram', not '{mode}'")
    return mode


def deliver(task: Task, text: str, env: dict, now: datetime) -> str:
    """Puts a notice where the user reads it: the inbox (told in the next conversation, plus an optional short
    Telegram ping without figures) or the whole text by Telegram. Returns the outcome for the log."""
    if delivery_mode(env) == "telegram":
        send(env, text)
        append_entry(STATE_DIR / "history.md", task.name, text, now, keep=HISTORY_KEEP)
        return "sent"
    append_entry(STATE_DIR / "inbox.md", task.name, text, now)
    if plain(env.get("NOTICES_PING", "")).strip() == "telegram":
        try:
            # Only the task's name, in the user's own words: no figures, no language of ours
            send(env, f"🔔 {task.name}")
        except Exception as e:  # noqa: BLE001 — the notice is already safe in the inbox
            return f"inbox (no ping: {e})"
        return "inbox + ping"
    return "inbox"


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
        raise RuntimeError("FINTRACK_TOKEN_READ missing in .env (a read-only token for the notices)")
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
    with (STATE_DIR / "notices.log").open("a") as f:
        f.write(f"{now:%Y-%m-%d %H:%M} · {line}\n")


def run_task(task: Task, env: dict, state: State, now: datetime, dry_run: bool = False) -> str:
    """Runs one task and returns what happened: 'quiet', 'sent', 'inbox…', 'daily limit' or 'error: …'."""
    agent = env.get("NOTICES_AGENT", "claude")
    try:
        answer = run_agent(agent, build_prompt(task), agent_env(env))
        if is_silent(answer):
            outcome = "quiet"
            if dry_run:
                print("(the agent had nothing to tell)")
        elif dry_run:
            print(answer)
            outcome = "dry run"
        else:
            today = now.date().isoformat()
            limit = int(env.get("NOTICES_MAX_PER_DAY", DEFAULT_MAX_PER_DAY))
            if state.sent.get(today, 0) >= limit:
                outcome = "daily limit"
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
            note = f"Could not run ({e}). Details in .notices/notices.log."
            try:
                if delivery_mode(env) == "telegram":
                    send(env, f"⚠️ {task.name}: {note}")
                else:
                    append_entry(STATE_DIR / "inbox.md", f"{task.name} (error)", note, now)
            except Exception:  # noqa: BLE001
                pass
    log(f"{task.name} · {outcome}", now)
    return outcome


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scheduled notices of the agent folder")
    parser.add_argument("--list", action="store_true", help="check automations.md and show when each task runs")
    parser.add_argument("--now", metavar="NAME", help="run one task now")
    parser.add_argument("--dry-run", action="store_true", help="with --now: print the answer instead of delivering it")
    parser.add_argument("--telegram-chat", action="store_true", help="show the chat id of whoever wrote to the bot")
    args = parser.parse_args(argv)

    env = load_env(HERE / ".env")
    now = datetime.now().replace(second=0, microsecond=0)

    if args.telegram_chat:
        token = env.get("TELEGRAM_BOT_TOKEN")
        if not token:
            print("TELEGRAM_BOT_TOKEN missing in .env", file=sys.stderr)
            return 1
        updates = telegram(token, "getUpdates", {})["result"]
        chats = {u["message"]["chat"]["id"]: u["message"]["chat"] for u in updates if "message" in u}
        if not chats:
            print("Nobody has written to the bot yet: send it a message from Telegram and try again.")
        for chat_id, chat in chats.items():
            print(f"TELEGRAM_CHAT_ID={chat_id}  ({chat.get('first_name') or chat.get('title') or ''})")
        return 0

    tasks, errors = parse_tasks(TASKS_FILE.read_text() if TASKS_FILE.exists() else "")

    if args.list:
        for t in tasks:
            nxt = next_slot(t, now) if t.active else None
            status = f"next: {nxt:%a %d/%m %H:%M}" if nxt else ("paused" if not t.active else "never")
            print(f"- {t.name}: {t.describe_when()} · {status}")
        for e in errors:
            print(f"ERROR {e}", file=sys.stderr)
        if not tasks and not errors:
            print("No tasks in automations.md")
        return 1 if errors else 0

    STATE_DIR.mkdir(exist_ok=True)
    lock = (STATE_DIR / "lock").open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return 0  # the previous run is still working
    state = State(STATE_DIR / "state.json")

    if args.now:
        task = next((t for t in tasks if plain(t.name) == plain(args.now)), None)
        if not task:
            print(f"No task '{args.now}' in automations.md", file=sys.stderr)
            return 1
        outcome = run_task(task, env, state, now, dry_run=args.dry_run)
        state.save(now.date())
        return 1 if outcome.startswith("error") else 0

    for e in errors:
        log(f"automations.md · {e}", now)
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
