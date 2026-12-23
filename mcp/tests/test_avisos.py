"""avisos.py: reading automatizaciones.md, when a task is due, and what a run does (agent and Telegram faked)."""

import importlib.util
import sys
from datetime import date, datetime, time
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parents[1] / "agent-kit"
_spec = importlib.util.spec_from_file_location("avisos", KIT / "avisos.py")
avisos = importlib.util.module_from_spec(_spec)
sys.modules["avisos"] = avisos
_spec.loader.exec_module(avisos)

TEMPLATE = (KIT / "automatizaciones.template.md").read_text()


def task(when="lunes y martes, 08:00", active=True, name="Resumen"):
    weekdays, month_days, times = avisos.parse_when(when)
    return avisos.Task(name, weekdays, month_days, times, "mira la cartera", "si no hay nada", active)


# --- Cuándo ---


@pytest.mark.parametrize(
    "when, weekdays, month_days, times",
    [
        ("lunes y martes, 08:00", {0, 1}, set(), [time(8)]),
        ("Miércoles 7:30", {2}, set(), [time(7, 30)]),
        ("laborables 08:00 y 20:00", {0, 1, 2, 3, 4}, set(), [time(8), time(20)]),
        ("fines de semana 10:00", {5, 6}, set(), [time(10)]),
        ("todos los días 21:15", set(), set(), [time(21, 15)]),
        ("día 1 09:00", set(), {1}, [time(9)]),
        ("lun, mié, vie 06:45", {0, 2, 4}, set(), [time(6, 45)]),
        ("sábado 09:00", {5}, set(), [time(9)]),
    ],
)
def test_parse_when(when, weekdays, month_days, times):
    assert avisos.parse_when(when) == (frozenset(weekdays), frozenset(month_days), tuple(times))


@pytest.mark.parametrize("when", ["lunes", "", "día 40 08:00"])
def test_parse_when_rejects(when):
    with pytest.raises(ValueError):
        avisos.parse_when(when)


# --- automatizaciones.md ---


def test_template_reads_and_starts_paused():
    tasks, errors = avisos.parse_tasks(TEMPLATE)
    assert errors == []
    assert [t.name for t in tasks] == ["Resumen de la mañana"]
    assert tasks[0].active is False
    assert tasks[0].weekdays == {0, 1}
    assert "3 %" in tasks[0].quiet


def test_parse_tasks_reports_each_problem():
    text = """
## Buena
- Cuándo: laborables 08:00
- Qué hacer: algo
- Estado: activa

## Sin hora
- Cuándo: lunes
- Qué hacer: algo
- Estado: activa

## Sin estado
- Cuando: lunes 08:00
- Que hacer: algo

## Buena
- Cuándo: lunes 09:00
- Qué hacer: otra
- Estado: pausa
"""
    tasks, errors = avisos.parse_tasks(text)
    assert [t.name for t in tasks] == ["Buena"]
    assert len(errors) == 3
    assert "Sin hora" in errors[0] and "hora" in errors[0]
    assert "Sin estado" in errors[1] and "Estado" in errors[1]
    assert "repetido" in errors[2]


def test_comments_are_ignored():
    tasks, errors = avisos.parse_tasks("<!--\n## Falsa\n- Cuándo: lunes\n-->\n")
    assert tasks == [] and errors == []


# --- When it runs ---


def test_due_on_its_day_and_time_once():
    t = task()
    monday_8 = datetime(2026, 12, 21, 8, 0)
    assert avisos.due_slots(t, monday_8, {}) == [monday_8]
    done = {avisos.slot_key(t, monday_8): "x"}
    assert avisos.due_slots(t, datetime(2026, 12, 21, 8, 5), done) == []


def test_not_before_its_time_nor_on_other_days():
    t = task()
    assert avisos.due_slots(t, datetime(2026, 12, 21, 7, 55), {}) == []
    assert avisos.due_slots(t, datetime(2026, 12, 23, 8, 0), {}) == []  # Wednesday


def test_catch_up_after_downtime_only_within_two_hours():
    t = task()
    assert avisos.due_slots(t, datetime(2026, 12, 21, 9, 30), {}) == [datetime(2026, 12, 21, 8, 0)]
    assert avisos.due_slots(t, datetime(2026, 12, 21, 10, 30), {}) == []


def test_late_evening_task_caught_after_midnight():
    t = task("todos los días 23:30")
    assert avisos.due_slots(t, datetime(2026, 12, 22, 0, 15), {}) == [datetime(2026, 12, 21, 23, 30)]


def test_monthly_task():
    t = task("día 1 09:00")
    assert t.slots(date(2027, 1, 1)) == [datetime(2027, 1, 1, 9)]
    assert t.slots(date(2027, 1, 2)) == []


def test_next_slot():
    assert avisos.next_slot(task(), datetime(2026, 12, 23, 12, 0)) == datetime(2026, 12, 28, 8, 0)


# --- Answers and Telegram ---


@pytest.mark.parametrize("answer, silent", [("NADA", True), (" nada.\n", True), ("", True), ("Nvidia +5 %", False)])
def test_is_silent(answer, silent):
    assert avisos.is_silent(answer) is silent


def test_split_message_keeps_lines_whole():
    text = "\n".join(f"línea {i} " + "x" * 50 for i in range(200))
    parts = avisos.split_message(text, limit=1000)
    assert all(len(p) <= 1000 for p in parts)
    assert "\n".join(parts) == text


def test_prompt_is_read_only_and_asks_for_nada():
    prompt = avisos.build_prompt(task())
    assert "solo lectura" in prompt and "NADA" in prompt and "mira la cartera" in prompt
    assert "sin Markdown" in prompt


# --- Tokens and agents ---


def test_agent_never_gets_the_write_token():
    env = avisos.agent_env({"FINTRACK_TOKEN": "ft_write", "FINTRACK_TOKEN_READ": "ft_read"})
    assert env["FINTRACK_TOKEN"] == "ft_read"


def test_no_read_token_no_run():
    with pytest.raises(RuntimeError, match="FINTRACK_TOKEN_READ"):
        avisos.agent_env({"FINTRACK_TOKEN": "ft_write"})


def test_claude_uses_only_the_folder_mcp(tmp_path):
    cmd = avisos.agent_command("claude", "hola", tmp_path / "x")
    assert cmd[:3] == ["claude", "-p", "hola"]
    assert "--strict-mcp-config" in cmd
    assert str(KIT / ".mcp.json") in cmd
    allowed = cmd[cmd.index("--allowedTools") + 1 :]
    assert "mcp__fintrack" in allowed
    assert not {"Bash", "Edit", "Write"} & set(allowed)


def test_unknown_agent(tmp_path):
    with pytest.raises(ValueError):
        avisos.agent_command("hermes", "hola", tmp_path / "x")


def test_load_env_reads_file_without_overriding(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text("# comment\nTELEGRAM_CHAT_ID='123'\nAVISOS_AGENTE=gemini\n")
    monkeypatch.setenv("AVISOS_AGENTE", "codex")
    env = avisos.load_env(f)
    assert env["TELEGRAM_CHAT_ID"] == "123"
    assert env["AVISOS_AGENTE"] == "codex"
    assert ".local/bin" in env["PATH"]


# --- A whole run ---


@pytest.fixture
def run(tmp_path, monkeypatch):
    """main() against a temporary folder, with the agent and Telegram faked."""
    monkeypatch.setattr(avisos, "TASKS_FILE", tmp_path / "automatizaciones.md")
    monkeypatch.setattr(avisos, "STATE_DIR", tmp_path / ".avisos")
    monkeypatch.setattr(avisos, "HERE", tmp_path)
    (tmp_path / ".env").write_text(
        "FINTRACK_TOKEN=ft_write\nFINTRACK_TOKEN_READ=ft_read\nTELEGRAM_BOT_TOKEN=t\nTELEGRAM_CHAT_ID=1\n"
        "AVISOS_ENTREGA=telegram\n"
    )
    calls = {"agent": [], "sent": [], "answer": "Nvidia ha subido un 5 %"}

    def fake_agent(agent, prompt, env):
        calls["agent"].append(env["FINTRACK_TOKEN"])
        if isinstance(calls["answer"], Exception):
            raise calls["answer"]
        return calls["answer"]

    monkeypatch.setattr(avisos, "run_agent", fake_agent)
    monkeypatch.setattr(avisos, "send", lambda env, text: calls["sent"].append(text))

    class Clock(datetime):
        current = datetime(2026, 12, 21, 8, 0)

        @classmethod
        def now(cls, tz=None):
            return cls.current

    monkeypatch.setattr(avisos, "datetime", Clock)
    for k in (
        "FINTRACK_TOKEN",
        "FINTRACK_TOKEN_READ",
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_CHAT_ID",
        "TELEGRAM_STATE_DIR",
        "AVISOS_MAX_DIA",
        "AVISOS_ENTREGA",
        "AVISOS_PING",
        "AVISOS_MCP_CONFIG",
    ):
        monkeypatch.delenv(k, raising=False)

    def go(tasks_md, at=None, args=()):
        (tmp_path / "automatizaciones.md").write_text(tasks_md)
        if at:
            Clock.current = at
        return avisos.main(list(args))

    go.calls = calls
    go.dir = tmp_path
    return go


ACTIVE = "## Resumen\n- Cuándo: lunes 08:00\n- Qué hacer: mira la cartera\n- Estado: activa\n"


def test_run_sends_once_with_the_read_token(run):
    assert run(ACTIVE) == 0
    assert run.calls["agent"] == ["ft_read"]
    assert run.calls["sent"] == ["Nvidia ha subido un 5 %"]
    run(ACTIVE, at=datetime(2026, 12, 21, 8, 5))
    assert len(run.calls["agent"]) == 1
    assert "Resumen · envió" in (run.dir / ".avisos" / "registro.log").read_text()


def test_paused_task_does_not_run(run):
    run(ACTIVE.replace("activa", "pausa"))
    assert run.calls["agent"] == []


def test_nada_sends_nothing(run):
    run.calls["answer"] = "NADA"
    run(ACTIVE)
    assert run.calls["sent"] == []
    assert "calló" in (run.dir / ".avisos" / "registro.log").read_text()


def test_error_is_reported_once(run):
    run.calls["answer"] = RuntimeError("sin red")
    run(ACTIVE)
    run(ACTIVE, at=datetime(2026, 12, 28, 8, 0))
    assert len(run.calls["sent"]) == 1
    assert "No se pudo ejecutar" in run.calls["sent"][0]
    run.calls["answer"] = "ya va"
    run(ACTIVE, at=datetime(2027, 1, 4, 8, 0))
    assert run.calls["sent"][-1] == "ya va"


def test_daily_limit(run):
    md = "".join(f"## T{i}\n- Cuándo: lunes 08:00\n- Qué hacer: x\n- Estado: activa\n\n" for i in range(4))
    (run.dir / ".env").write_text((run.dir / ".env").read_text() + "AVISOS_MAX_DIA=2\n")
    run(md)
    assert len(run.calls["agent"]) == 4
    assert len(run.calls["sent"]) == 2


def test_ahora_en_seco_prints(run, capsys):
    assert run(ACTIVE, at=datetime(2026, 12, 23, 15, 0), args=["--ahora", "resumen", "--en-seco"]) == 0
    assert "Nvidia" in capsys.readouterr().out
    assert run.calls["sent"] == []


def test_listar_flags_errors(run, capsys):
    bad = ACTIVE + "\n## Rota\n- Cuándo: lunes\n- Qué hacer: x\n- Estado: activa\n"
    assert run(bad, args=["--listar"]) == 1
    out = capsys.readouterr()
    assert "Resumen" in out.out and "Rota" in out.err


# --- Delivery: inbox (default) or Telegram ---


def _env_without_telegram(run, extra=""):
    (run.dir / ".env").write_text("FINTRACK_TOKEN_READ=ft_read\n" + extra)


def test_inbox_by_default_without_telegram(run):
    _env_without_telegram(run)
    run(ACTIVE)
    assert run.calls["sent"] == []
    inbox = (run.dir / ".avisos" / "bandeja.md").read_text()
    assert "## 2026-12-21 08:00 · Resumen" in inbox
    assert "Nvidia ha subido un 5 %" in inbox
    assert "a la bandeja" in (run.dir / ".avisos" / "registro.log").read_text()


def test_inbox_keeps_every_pending_notice(run):
    _env_without_telegram(run)
    run(ACTIVE)
    run.calls["answer"] = "segundo"
    run(ACTIVE, at=datetime(2026, 12, 28, 8, 0))
    inbox = (run.dir / ".avisos" / "bandeja.md").read_text()
    assert inbox.count("## ") == 2 and inbox.index("Nvidia") < inbox.index("segundo")


def test_inbox_with_ping_sends_no_figures(run):
    _env_without_telegram(run, "AVISOS_PING=telegram\nTELEGRAM_BOT_TOKEN=t\nTELEGRAM_CHAT_ID=1\n")
    run(ACTIVE)
    assert run.calls["sent"] == ["«Resumen» listo. Pregúntame en el chat."]
    assert "Nvidia" in (run.dir / ".avisos" / "bandeja.md").read_text()


def test_telegram_delivery_keeps_history(run):
    run(ACTIVE)
    assert run.calls["sent"] == ["Nvidia ha subido un 5 %"]
    assert "Nvidia" in (run.dir / ".avisos" / "historial.md").read_text()
    assert not (run.dir / ".avisos" / "bandeja.md").exists()


def test_error_goes_to_the_inbox_once(run):
    _env_without_telegram(run)
    run.calls["answer"] = RuntimeError("sin red")
    run(ACTIVE)
    run(ACTIVE, at=datetime(2026, 12, 28, 8, 0))
    inbox = (run.dir / ".avisos" / "bandeja.md").read_text()
    assert inbox.count("(error)") == 1 and "sin red" in inbox


def test_bad_delivery_mode_is_an_error(run):
    _env_without_telegram(run, "AVISOS_ENTREGA=whatsapp\n")
    run(ACTIVE)
    assert "AVISOS_ENTREGA" in (run.dir / ".avisos" / "registro.log").read_text()


def test_history_keeps_the_newest(tmp_path):
    path = tmp_path / "historial.md"
    for i in range(5):
        avisos.append_entry(path, f"T{i}", "x", datetime(2026, 12, 21, 8, i), keep=3)
    text = path.read_text()
    assert "T0" not in text and "T1" not in text and "T4" in text


def test_telegram_target_from_the_plugin(tmp_path):
    (tmp_path / ".env").write_text("TELEGRAM_BOT_TOKEN=123:abc\n")
    (tmp_path / "access.json").write_text('{"dmPolicy": "allowlist", "allowFrom": ["412587349"]}')
    env = {"TELEGRAM_STATE_DIR": str(tmp_path), "TELEGRAM_BOT_TOKEN": "", "TELEGRAM_CHAT_ID": ""}
    assert avisos.telegram_target(env) == ("123:abc", "412587349")


def test_telegram_target_needs_a_single_chat(tmp_path):
    (tmp_path / ".env").write_text("TELEGRAM_BOT_TOKEN=123:abc\n")
    (tmp_path / "access.json").write_text('{"allowFrom": ["1", "2"]}')
    with pytest.raises(RuntimeError, match="TELEGRAM_CHAT_ID"):
        avisos.telegram_target({"TELEGRAM_STATE_DIR": str(tmp_path)})


def test_mcp_config_override(tmp_path):
    cmd = avisos.agent_command("claude", "hola", tmp_path / "x", tmp_path / "avisos-mcp.json")
    assert str(tmp_path / "avisos-mcp.json") in cmd
