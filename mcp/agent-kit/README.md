# Fintrack agent folder

A folder that any coding agent — Claude Code, Gemini CLI or Codex — can work in as your personal finance assistant.
Each one runs with **your own account or subscription**: this kit adds no service and needs no AI API key. It gives
the agent the same instructions (`AGENTS.md`), the `fintrack-advisor` skill and the connection to your Fintrack
through its MCP server.

```
fintrack-agent/
  AGENTS.md                         instructions shared by every agent
  CLAUDE.md                         makes Claude Code read AGENTS.md
  .gemini/settings.json             makes Gemini CLI read AGENTS.md + Fintrack MCP + skills on
  .codex/config.toml                Fintrack MCP for Codex
  .mcp.json                         Fintrack MCP for Claude Code
  .agents/skills/fintrack-advisor/  the skill (Gemini CLI, Codex)
  .claude/skills/fintrack-advisor/  the same skill (Claude Code)
  .env.example                      Fintrack URL and token
  .gitignore                        keeps .env, PERFIL.md and PLAN-FINANCIERO.md out of git
```

Your profile and plan (`PERFIL.md`, `PLAN-FINANCIERO.md`) are created here the first time you ask for advice. They
are plain Markdown: any agent reads them, and switching agents keeps them.

## Setup

1. Download `fintrack-agent-kit.zip` from the GitHub release matching your Fintrack version and unzip it where the
   agent will run (your computer, a server, an LXC…). It pins the MCP to that version.
2. In Fintrack → **Settings → AI access (MCP)** create a token (read only is enough to start) and check that the
   backend address works from that machine (see the MCP README).
3. `cp .env.example .env`, fill in `FINTRACK_URL` and `FINTRACK_TOKEN`, and load it in the shell that starts the
   agent: `set -a; . ./.env; set +a` (or export both variables in your shell profile).
4. Install [`uv`](https://docs.astral.sh/uv/) (`uvx` starts the MCP server) and your agent, then start it **inside
   the folder**:

| Agent | Start | First run |
|---|---|---|
| Claude Code | `claude` | Approve the project MCP server `fintrack`; `/mcp` shows it connected. If you had added `fintrack` before with `claude mcp add`, remove that one (`claude mcp remove fintrack -s user`) so only the folder's is used |
| Gemini CLI | `gemini` | Trust the folder; `/mcp` lists `fintrack`, `/skills` lists `fintrack-advisor` |
| Codex | `codex` | Trust the project so `.codex/config.toml` loads; `/mcp` lists `fintrack` |

5. Ask something like "¿cómo va mi cartera?" — the agent should answer with your real figures.

## Notes

- **Upgrading Fintrack:** download the new kit and copy over everything except `.env`, `PERFIL.md` and
  `PLAN-FINANCIERO.md`.
- **Writes:** with a read-and-write token the agent can add records (operations, dividends…), always after showing
  you what it will save. No token can delete anything.
- **Privacy:** what the agent reads is sent to its AI provider to answer you. Use a read-only token unless you want
  it to record things.
- **Subscriptions:** each agent's terms apply. Anthropic allows Claude subscriptions only in its own products, which
  is why the kit uses the official agents instead of a bot of its own.
