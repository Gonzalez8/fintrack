"""The agent folder kit: every agent gets the same MCP command, and the release build ships what it promises."""

import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parents[1] / "agent-kit"
PLACEHOLDER = "__FINTRACK_VERSION__"
EXPECTED_ARGS = [
    "--from",
    f"git+https://github.com/Gonzalez8/fintrack@{PLACEHOLDER}#subdirectory=mcp",
    "fintrack-mcp",
]


def _toml(path: Path) -> dict:
    if sys.version_info < (3, 11):
        pytest.skip("tomllib needs Python 3.11")
    import tomllib

    return tomllib.loads(path.read_text())


def test_claude_code_mcp():
    server = json.loads((KIT / ".mcp.json").read_text())["mcpServers"]["fintrack"]
    assert server["command"] == "uvx"
    assert server["args"] == EXPECTED_ARGS
    assert server["env"] == {"FINTRACK_URL": "${FINTRACK_URL}", "FINTRACK_TOKEN": "${FINTRACK_TOKEN}"}


def test_gemini_settings():
    settings = json.loads((KIT / ".gemini" / "settings.json").read_text())
    assert settings["context"]["fileName"] == ["AGENTS.md"]
    assert settings["skills"]["enabled"] is True
    server = settings["mcpServers"]["fintrack"]
    assert server["command"] == "uvx"
    assert server["args"] == EXPECTED_ARGS
    # Gemini CLI hides *TOKEN* variables from MCP servers unless they are listed in env
    assert server["env"] == {"FINTRACK_URL": "$FINTRACK_URL", "FINTRACK_TOKEN": "$FINTRACK_TOKEN"}


def test_codex_config():
    server = _toml(KIT / ".codex" / "config.toml")["mcp_servers"]["fintrack"]
    assert server["command"] == "uvx"
    assert server["args"] == EXPECTED_ARGS
    assert server["env_vars"] == ["FINTRACK_URL", "FINTRACK_TOKEN"]


def test_claude_md_imports_agents_md():
    assert (KIT / "CLAUDE.md").read_text().strip() == "@AGENTS.md"


def test_personal_files_are_ignored():
    ignored = set((KIT / ".gitignore").read_text().split())
    assert {".env", "PROFILE.md", "FINANCIAL-PLAN.md", "MEMORY.md", "automations.md", ".notices/"} <= ignored
    assert {"PERFIL.md", "PLAN-FINANCIERO.md"} <= ignored  # older names


def test_env_example_has_no_real_token():
    text = (KIT / ".env.example").read_text()
    assert re.search(r"^FINTRACK_TOKEN=ft_your_token$", text, re.M)


@pytest.mark.skipif(shutil.which("zip") is None, reason="zip not installed")
def test_build_pins_version_and_ships_the_skill(tmp_path):
    out = tmp_path / "kit.zip"
    subprocess.run(["sh", str(KIT / "build.sh"), "v9.8.7", str(out)], check=True, capture_output=True)
    with zipfile.ZipFile(out) as z:
        names = set(z.namelist())
        texts = {n: z.read(n).decode() for n in names if not n.endswith("/")}
    root = "fintrack-agent/"
    for f in [
        "AGENTS.md",
        "CLAUDE.md",
        "README.md",
        ".mcp.json",
        ".gemini/settings.json",
        ".codex/config.toml",
        ".env.example",
        ".gitignore",
        "automations.md",
        "notices.py",
        ".agents/skills/fintrack-advisor/SKILL.md",
        ".agents/skills/fintrack-advisor/templates/PROFILE.template.md",
        ".agents/skills/fintrack-advisor/templates/MEMORY.template.md",
        ".claude/skills/fintrack-advisor/SKILL.md",
    ]:
        assert root + f in names, f
    personal = ("/PROFILE.md", "/FINANCIAL-PLAN.md", "/MEMORY.md", "/PERFIL.md", "/PLAN-FINANCIERO.md", "/.env")
    assert not any(n.endswith(personal) for n in names)
    assert not any(PLACEHOLDER in t for t in texts.values())
    assert "fintrack@v9.8.7#subdirectory=mcp" in texts[root + ".gemini/settings.json"]
    assert "build.sh" not in {Path(n).name for n in names}


def test_build_rejects_a_bad_version(tmp_path):
    result = subprocess.run(
        ["sh", str(KIT / "build.sh"), "latest", str(tmp_path / "kit.zip")], capture_output=True, text=True
    )
    assert result.returncode != 0
    assert "vX.Y.Z" in result.stderr
