"""notices.py: reading automations.md, when a task is due, and what a run does (agent and Telegram faked)."""

import importlib.util
import sys
from datetime import date, datetime, time
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parents[1] / "agent-kit"
_spec = importlib.util.spec_from_file_location("notices", KIT / "notices.py")
notices = importlib.util.module_from_spec(_spec)
sys.modules["notices"] = notices
_spec.loader.exec_module(notices)

TEMPLATE = (KIT / "automations.template.md").read_text()


def task(when="mon, tue 08:00", active=True, name="Summary"):
    weekdays, month_days, times = notices.parse_when(when)
    return notices.Task(name, weekdays, month_days, times, "look at the portfolio", "if nothing", active)


# --- When ---


@pytest.mark.parametrize(
    "when, weekdays, month_days, times",
    [
        ("mon, tue 08:00", {0, 1}, set(), [time(8)]),
        ("Wednesday 7:30", {2}, set(), [time(7, 30)]),
        ("weekdays 08:00 and 20:00", {0, 1, 2, 3, 4}, set(), [time(8), time(20)]),
        ("weekends 10:00", {5, 6}, set(), [time(10)]),
        ("every day 21:15", set(), set(), [time(21, 15)]),
        ("day 1 09:00", set(), {1}, [time(9)]),
        ("Thu, Fri and Sun 06:45", {3, 4, 6}, set(), [time(6, 45)]),
        # Spanish works too
        ("lunes y martes, 08:00", {0, 1}, set(), [time(8)]),
        ("Miércoles 7:30", {2}, set(), [time(7, 30)]),
        ("laborables 08:00 y 20:00", {0, 1, 2, 3, 4}, set(), [time(8), time(20)]),
        ("fines de semana 10:00", {5, 6}, set(), [time(10)]),
        ("todos los días 21:15", set(), set(), [time(21, 15)]),
        ("día 1 09:00", set(), {1}, [time(9)]),
        ("lun, mié, vie 06:45", {0, 2, 4}, set(), [time(6, 45)]),
    ],
)
def test_parse_when(when, weekdays, month_days, times):
    assert notices.parse_when(when) == (frozenset(weekdays), frozenset(month_days), tuple(times))


@pytest.mark.parametrize("when", ["monday", "", "day 40 08:00"])
def test_parse_when_rejects(when):
    with pytest.raises(ValueError):
        notices.parse_when(when)


# --- automations.md ---


def test_template_reads_and_starts_paused():
    tasks, errors = notices.parse_tasks(TEMPLATE)
    assert errors == []
    assert [t.name for t in tasks] == ["Morning summary"]
    assert tasks[0].active is False
    assert tasks[0].weekdays == {0, 1}
    assert "3 %" in tasks[0].quiet


def test_parse_tasks_reports_each_problem():
    text = """
## Good
- When: weekdays 08:00
- Do: something
- Status: active

## No time
- When: monday
- Do: something
- Status: active

## No status
- when: monday 08:00
- do: something

## Good
- When: monday 09:00
- Do: another
- Status: paused
"""
    tasks, errors = notices.parse_tasks(text)
    assert [t.name for t in tasks] == ["Good"]
    assert len(errors) == 3
    assert "No time" in errors[0] and "time" in errors[0]
    assert "No status" in errors[1] and "Status" in errors[1]
    assert "repeated" in errors[2]


def test_comments_are_ignored():
    tasks, errors = notices.parse_tasks("<!--\n## Fake\n- When: monday\n-->\n")
    assert tasks == [] and errors == []


# --- When it runs ---


def test_due_on_its_day_and_time_once():
    t = task()
    monday_8 = datetime(2026, 12, 21, 8, 0)
    assert notices.due_slots(t, monday_8, {}) == [monday_8]
    done = {notices.slot_key(t, monday_8): "x"}
    assert notices.due_slots(t, datetime(2026, 12, 21, 8, 5), done) == []


def test_not_before_its_time_nor_on_other_days():
    t = task()
    assert notices.due_slots(t, datetime(2026, 12, 21, 7, 55), {}) == []
    assert notices.due_slots(t, datetime(2026, 12, 23, 8, 0), {}) == []  # Wednesday


def test_catch_up_after_downtime_only_within_two_hours():
    t = task()
    assert notices.due_slots(t, datetime(2026, 12, 21, 9, 30), {}) == [datetime(2026, 12, 21, 8, 0)]
    assert notices.due_slots(t, datetime(2026, 12, 21, 10, 30), {}) == []


def test_late_evening_task_caught_after_midnight():
    t = task("every day 23:30")
    assert notices.due_slots(t, datetime(2026, 12, 22, 0, 15), {}) == [datetime(2026, 12, 21, 23, 30)]


def test_monthly_task():
    t = task("day 1 09:00")
    assert t.slots(date(2027, 1, 1)) == [datetime(2027, 1, 1, 9)]
    assert t.slots(date(2027, 1, 2)) == []


def test_next_slot():
    assert notices.next_slot(task(), datetime(2026, 12, 23, 12, 0)) == datetime(2026, 12, 28, 8, 0)


# --- Answers and Telegram ---


@pytest.mark.parametrize(
    "answer, silent", [("NOTHING", True), (" nothing.\n", True), ("", True), ("Nvidia +5 %", False)]
)
def test_is_silent(answer, silent):
    assert notices.is_silent(answer) is silent


def test_split_message_keeps_lines_whole():
    text = "\n".join(f"line {i} " + "x" * 50 for i in range(200))
    parts = notices.split_message(text, limit=1000)
    assert all(len(p) <= 1000 for p in parts)
    assert "\n".join(parts) == text


def test_prompt_is_read_only_and_asks_for_nothing():
    prompt = notices.build_prompt(task())
    assert "read only" in prompt and "NOTHING" in prompt and "look at the portfolio" in prompt
    assert "no Markdown" in prompt and "MEMORY.md" in prompt


# --- Tokens and agents ---


def test_agent_never_gets_the_write_token():
    env = notices.agent_env({"FINTRACK_TOKEN": "ft_write", "FINTRACK_TOKEN_READ": "ft_read"})
    assert env["FINTRACK_TOKEN"] == "ft_read"


def test_no_read_token_no_run():
    with pytest.raises(RuntimeError, match="FINTRACK_TOKEN_READ"):
        notices.agent_env({"FINTRACK_TOKEN": "ft_write"})


def test_claude_uses_only_the_folder_mcp(tmp_path):
    cmd = notices.agent_command("claude", "hi", tmp_path / "x")
    assert cmd[:3] == ["claude", "-p", "hi"]
    assert "--strict-mcp-config" in cmd
    assert str(KIT / ".mcp.json") in cmd
    allowed = cmd[cmd.index("--allowedTools") + 1 :]
    assert "mcp__fintrack" in allowed
    assert not {"Bash", "Edit", "Write"} & set(allowed)


def test_unknown_agent(tmp_path):
    with pytest.raises(ValueError):
        notices.agent_command("hermes", "hi", tmp_path / "x")


def test_load_env_reads_file_without_overriding(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text("# comment\nTELEGRAM_CHAT_ID='123'\nNOTICES_AGENT=gemini\n")
    monkeypatch.setenv("NOTICES_AGENT", "codex")
    env = notices.load_env(f)
    assert env["TELEGRAM_CHAT_ID"] == "123"
    assert env["NOTICES_AGENT"] == "codex"
    assert ".local/bin" in env["PATH"]


# --- A whole run ---


@pytest.fixture
def run(tmp_path, monkeypatch):
    """main() against a temporary folder, with the agent and Telegram faked."""
    monkeypatch.setattr(notices, "TASKS_FILE", tmp_path / "automations.md")
    monkeypatch.setattr(notices, "STATE_DIR", tmp_path / ".notices")
    monkeypatch.setattr(notices, "HERE", tmp_path)
    (tmp_path / ".env").write_text(
        "FINTRACK_TOKEN=ft_write\nFINTRACK_TOKEN_READ=ft_read\nTELEGRAM_BOT_TOKEN=t\nTELEGRAM_CHAT_ID=1\n"
        "NOTICES_DELIVERY=telegram\n"
    )
    calls = {"agent": [], "sent": [], "answer": "Nvidia is up 5 %"}

    def fake_agent(agent, prompt, env):
        calls["agent"].append(env["FINTRACK_TOKEN"])
        if isinstance(calls["answer"], Exception):
            raise calls["answer"]
        return calls["answer"]

    monkeypatch.setattr(notices, "run_agent", fake_agent)
    monkeypatch.setattr(notices, "send", lambda env, text: calls["sent"].append(text))

    class Clock(datetime):
        current = datetime(2026, 12, 21, 8, 0)

        @classmethod
        def now(cls, tz=None):
            return cls.current

    monkeypatch.setattr(notices, "datetime", Clock)
    for k in (
        "FINTRACK_TOKEN",
        "FINTRACK_TOKEN_READ",
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_CHAT_ID",
        "TELEGRAM_STATE_DIR",
        "NOTICES_MAX_PER_DAY",
        "NOTICES_DELIVERY",
        "NOTICES_PING",
        "NOTICES_MCP_CONFIG",
    ):
        monkeypatch.delenv(k, raising=False)

    def go(tasks_md, at=None, args=()):
        (tmp_path / "automations.md").write_text(tasks_md)
        if at:
            Clock.current = at
        return notices.main(list(args))

    go.calls = calls
    go.dir = tmp_path
    return go


ACTIVE = "## Summary\n- When: monday 08:00\n- Do: look at the portfolio\n- Status: active\n"


def test_run_sends_once_with_the_read_token(run):
    assert run(ACTIVE) == 0
    assert run.calls["agent"] == ["ft_read"]
    assert run.calls["sent"] == ["Nvidia is up 5 %"]
    run(ACTIVE, at=datetime(2026, 12, 21, 8, 5))
    assert len(run.calls["agent"]) == 1
    assert "Summary · sent" in (run.dir / ".notices" / "notices.log").read_text()


def test_paused_task_does_not_run(run):
    run(ACTIVE.replace("active", "paused"))
    assert run.calls["agent"] == []


def test_nothing_sends_nothing(run):
    run.calls["answer"] = "NOTHING"
    run(ACTIVE)
    assert run.calls["sent"] == []
    assert "quiet" in (run.dir / ".notices" / "notices.log").read_text()


def test_error_is_reported_once(run):
    run.calls["answer"] = RuntimeError("no network")
    run(ACTIVE)
    run(ACTIVE, at=datetime(2026, 12, 28, 8, 0))
    assert len(run.calls["sent"]) == 1
    assert "Could not run" in run.calls["sent"][0]
    run.calls["answer"] = "works again"
    run(ACTIVE, at=datetime(2027, 1, 4, 8, 0))
    assert run.calls["sent"][-1] == "works again"


def test_daily_limit(run):
    md = "".join(f"## T{i}\n- When: monday 08:00\n- Do: x\n- Status: active\n\n" for i in range(4))
    (run.dir / ".env").write_text((run.dir / ".env").read_text() + "NOTICES_MAX_PER_DAY=2\n")
    run(md)
    assert len(run.calls["agent"]) == 4
    assert len(run.calls["sent"]) == 2


def test_now_dry_run_prints(run, capsys):
    assert run(ACTIVE, at=datetime(2026, 12, 23, 15, 0), args=["--now", "summary", "--dry-run"]) == 0
    assert "Nvidia" in capsys.readouterr().out
    assert run.calls["sent"] == []


def test_list_flags_errors(run, capsys):
    bad = ACTIVE + "\n## Broken\n- When: monday\n- Do: x\n- Status: active\n"
    assert run(bad, args=["--list"]) == 1
    out = capsys.readouterr()
    assert "Summary" in out.out and "Broken" in out.err


# --- Delivery: inbox (default) or Telegram ---


def _env_without_telegram(run, extra=""):
    (run.dir / ".env").write_text("FINTRACK_TOKEN_READ=ft_read\n" + extra)


def test_inbox_by_default_without_telegram(run):
    _env_without_telegram(run)
    run(ACTIVE)
    assert run.calls["sent"] == []
    inbox = (run.dir / ".notices" / "inbox.md").read_text()
    assert "## 2026-12-21 08:00 · Summary" in inbox
    assert "Nvidia is up 5 %" in inbox
    assert "inbox" in (run.dir / ".notices" / "notices.log").read_text()


def test_inbox_keeps_every_pending_notice(run):
    _env_without_telegram(run)
    run(ACTIVE)
    run.calls["answer"] = "second"
    run(ACTIVE, at=datetime(2026, 12, 28, 8, 0))
    inbox = (run.dir / ".notices" / "inbox.md").read_text()
    assert inbox.count("## ") == 2 and inbox.index("Nvidia") < inbox.index("second")


def test_inbox_with_ping_sends_no_figures(run):
    _env_without_telegram(run, "NOTICES_PING=telegram\nTELEGRAM_BOT_TOKEN=t\nTELEGRAM_CHAT_ID=1\n")
    run(ACTIVE)
    assert run.calls["sent"] == ["🔔 Summary"]
    assert "Nvidia" in (run.dir / ".notices" / "inbox.md").read_text()


def test_telegram_delivery_keeps_history(run):
    run(ACTIVE)
    assert run.calls["sent"] == ["Nvidia is up 5 %"]
    assert "Nvidia" in (run.dir / ".notices" / "history.md").read_text()
    assert not (run.dir / ".notices" / "inbox.md").exists()


def test_error_goes_to_the_inbox_once(run):
    _env_without_telegram(run)
    run.calls["answer"] = RuntimeError("no network")
    run(ACTIVE)
    run(ACTIVE, at=datetime(2026, 12, 28, 8, 0))
    inbox = (run.dir / ".notices" / "inbox.md").read_text()
    assert inbox.count("(error)") == 1 and "no network" in inbox


def test_bad_delivery_mode_is_an_error(run):
    _env_without_telegram(run, "NOTICES_DELIVERY=whatsapp\n")
    run(ACTIVE)
    assert "NOTICES_DELIVERY" in (run.dir / ".notices" / "notices.log").read_text()


def test_history_keeps_the_newest(tmp_path):
    path = tmp_path / "history.md"
    for i in range(5):
        notices.append_entry(path, f"T{i}", "x", datetime(2026, 12, 21, 8, i), keep=3)
    text = path.read_text()
    assert "T0" not in text and "T1" not in text and "T4" in text


def test_telegram_target_from_the_plugin(tmp_path):
    (tmp_path / ".env").write_text("TELEGRAM_BOT_TOKEN=123:abc\n")
    (tmp_path / "access.json").write_text('{"dmPolicy": "allowlist", "allowFrom": ["412587349"]}')
    env = {"TELEGRAM_STATE_DIR": str(tmp_path), "TELEGRAM_BOT_TOKEN": "", "TELEGRAM_CHAT_ID": ""}
    assert notices.telegram_target(env) == ("123:abc", "412587349")


def test_telegram_target_needs_a_single_chat(tmp_path):
    (tmp_path / ".env").write_text("TELEGRAM_BOT_TOKEN=123:abc\n")
    (tmp_path / "access.json").write_text('{"allowFrom": ["1", "2"]}')
    with pytest.raises(RuntimeError, match="TELEGRAM_CHAT_ID"):
        notices.telegram_target({"TELEGRAM_STATE_DIR": str(tmp_path)})


def test_mcp_config_override(tmp_path):
    cmd = notices.agent_command("claude", "hi", tmp_path / "x", tmp_path / "notices-mcp.json")
    assert str(tmp_path / "notices-mcp.json") in cmd
