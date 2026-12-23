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
  automatizaciones.md               scheduled notices, managed by the agent when you ask
  avisos.py                         runs the notices that are due (cron) and sends them by Telegram
  .env.example                      Fintrack URL and tokens, Telegram bot
  .gitignore                        keeps .env and your personal files out of git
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

## Scheduled notices by Telegram (optional)

Ask the agent things like "avísame los lunes y martes a las 8 de cómo va la cartera, solo si algo se mueve más de un
3 %". It writes the task in `automatizaciones.md` (one section per task: when, what to do, when to stay quiet,
active or paused) and `avisos.py` does the rest: cron runs it every few minutes, and when a task is due it starts
your agent without a screen (`claude -p`, `gemini -p` or `codex exec`) and sends the answer by Telegram — or nothing,
when the agent says there is nothing to tell. To change a notice, tell the agent ("solo los lunes", "pausa el
resumen"); you never edit the script.

1. **Read-only token.** Create a second token in Fintrack, *read only*, and put it in `FINTRACK_TOKEN_READ`. Scheduled
   runs only get this one, so Fintrack refuses any write they attempt: nobody is there to confirm. Anything worth
   recording comes to you in the message, and you record it later talking to the agent.
2. **Telegram bot.** Create one with [@BotFather](https://t.me/BotFather), put its token in `TELEGRAM_BOT_TOKEN`,
   send it any message and run `python3 avisos.py --telegram-chat` to get your `TELEGRAM_CHAT_ID`.
3. **Try it.** `python3 avisos.py --listar` checks `automatizaciones.md`; `python3 avisos.py --ahora "Resumen de la
   mañana" --en-seco` runs that task now and prints the answer instead of sending it.
4. **Cron** (`crontab -e`, on the machine where the folder lives and your agent is logged in):
   ```
   */5 * * * * cd /path/to/fintrack-agent && python3 avisos.py
   ```

How it behaves: a task missed while the machine was off runs once when it comes back, only within two hours of its
time; a failing task is reported once, not on every run; at most `AVISOS_MAX_DIA` messages a day (5 by default);
everything is logged in `.avisos/registro.log`. `AVISOS_AGENTE` picks the agent (`claude` by default). With Claude
Code the run only loads the folder's MCP and only reading tools; Gemini CLI runs with `--approval-mode yolo`
restricted to the `fintrack` server, and Codex in its read-only sandbox — both untested so far. Each scheduled run
uses your agent's plan like any other request.

## Notes

- **Upgrading Fintrack:** download the new kit and copy over everything except `.env`, `PERFIL.md`,
  `PLAN-FINANCIERO.md`, `automatizaciones.md` and `.avisos/`.
- **Writes:** with a read-and-write token the agent can add records (operations, dividends…), always after showing
  you what it will save. No token can delete anything.
- **Privacy:** what the agent reads is sent to its AI provider to answer you. Use a read-only token unless you want
  it to record things.
- **Subscriptions:** each agent's terms apply. Anthropic allows Claude subscriptions only in its own products, which
  is why the kit uses the official agents instead of a bot of its own.
