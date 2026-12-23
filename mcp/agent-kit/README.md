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
  automations.md                    scheduled notices, managed by the agent when you ask
  notices.py                        runs the notices that are due (cron) and delivers them
  .env.example                      Fintrack URL and tokens, where notices go
  .gitignore                        keeps .env and your personal files out of git
```

Your profile, plan and the agent's memory (`PROFILE.md`, `FINANCIAL-PLAN.md`, `MEMORY.md`) are created here the
first time they are needed. They are plain Markdown in your language: any agent reads them, switching agents keeps
them, and `MEMORY.md` is how a new session knows what the last one left open.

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

### From your phone (Claude app)

Claude Code's Remote Control lets you talk to the agent from the Claude app while it runs on your computer or server.
Run `claude` once in the folder to approve the `fintrack` server, then start `claude remote-control` **in the
folder**, with `.env` loaded. On a server, as a service: `WorkingDirectory=/path/to/fintrack-agent` and
`EnvironmentFile=/path/to/fintrack-agent/.env`. Every session you open from the app starts in the folder, so it reads
`AGENTS.md`, your profile and plan, and any pending notices.

### Already have a folder?

If you already run your agent in a folder with your profile, plan and the skill, you don't need to start over: copy
the kit's files into it except `CLAUDE.md`, and add the line `@AGENTS.md` to your own `CLAUDE.md` (keep the rest of
it). Your profile and plan are used as they are, also under their older names `PERFIL.md` and `PLAN-FINANCIERO.md`.
If you registered the MCP with `claude mcp add`, keep it for conversation; the notices use the folder's `.mcp.json`, which takes the token from `.env`.

### Day to day

Talk to it as you would to an advisor who can see your Fintrack:

- "¿Cómo va mi cartera?", "¿cuánto he ahorrado este año?", "¿me conviene vender X antes de fin de año?"
- "Me ha pagado dividendo Y: 12,40 € netos" → it shows what it will record and saves it after your yes (only with a
  read-and-write token).
- "Avísame los lunes a las 8 si algo se mueve más de un 3 %", "¿qué avisos tengo?", "pausa el resumen de la mañana"
  → it edits `automations.md` (layer 2 below).
- "Recuérdame en marzo revisar la nómina corregida", "no me pongas tickers" → it keeps it in `MEMORY.md`.
- "¿Qué hay nuevo?" → it tells you the notices waiting in the inbox.

## Three layers, all but the first optional

| Layer | What | Needs |
|---|---|---|
| 1. Base | This folder: talk to your agent about your money (terminal, Claude app with Remote Control, Gemini CLI, Codex) | Setup above |
| 2. Scheduled notices | The agent checks things on its own at the times you choose | A read-only token and one cron line |
| 3. Telegram as your chat | Talk to Claude Code from Telegram, notices in the same chat | Claude Code's Telegram plugin, always running |

Skip what you don't want: without the cron line there are no notices; without layer 3 Telegram is never used.

## Scheduled notices (optional)

Ask the agent things like "avísame los lunes y martes a las 8 de cómo va la cartera, solo si algo se mueve más de un
3 %". It writes the task in `automations.md` (one section per task: when, what to do, when to stay quiet, active or
paused). Cron runs `notices.py` every few minutes; when a task is due it starts your agent without a screen
(`claude -p`, `gemini -p` or `codex exec`) and delivers the answer — or nothing, when the agent says there is nothing
to tell. To change a notice, tell the agent ("solo los lunes", "pausa el resumen"); you never edit the script.

**Where notices go** (`NOTICES_DELIVERY` in `.env`):

| Mode | What happens | External service |
|---|---|---|
| `inbox` (default) | Saved in `.notices/inbox.md`; the agent tells you at the start of your next conversation, wherever you talk to it | None |
| `inbox` + `NOTICES_PING=telegram` | Same, plus a Telegram ping with only the task's name ("🔔 Resumen de la mañana") | Telegram (no figures) |
| `telegram` | The whole notice by Telegram, kept in `.notices/history.md` so the agent knows what you reply to | Telegram |

Setup:

1. **Read-only token.** Create a second token in Fintrack, *read only*, and put it in `FINTRACK_TOKEN_READ`. Scheduled
   runs only get this one, so Fintrack refuses any write they attempt: nobody is there to confirm. Anything worth
   recording reaches you in the notice, and you record it later talking to the agent.
2. **Telegram (only for the ping or `telegram`).** With layer 3 nothing else is needed: the bot and your chat are read
   from the plugin's configuration. Otherwise create a bot with [@BotFather](https://t.me/BotFather), put its token in
   `TELEGRAM_BOT_TOKEN`, write to it and run `python3 notices.py --telegram-chat` to get `TELEGRAM_CHAT_ID`.
3. **Try it.** `python3 notices.py --list` checks `automations.md`; `python3 notices.py --now "Morning summary"
   --dry-run` runs that task now and prints the answer instead of delivering it.
4. **Cron** (`crontab -e`, on the machine where the folder lives and your agent is logged in):
   ```
   */5 * * * * cd /path/to/fintrack-agent && python3 notices.py
   ```
   On a small server, cap its memory: `systemd-run --user --scope -p MemoryMax=600M python3 notices.py` (or run
   cron as root with `systemd-run --scope …`).

How it behaves: a task missed while the machine was off runs once when it comes back, only within two hours of its
time; a failing task is reported once, not on every run; at most `NOTICES_MAX_PER_DAY` notices a day (5 by default);
everything is logged in `.notices/notices.log`. `NOTICES_AGENT` picks the agent (`claude` by default). With Claude
Code the run only loads the folder's `.mcp.json` — or `NOTICES_MCP_CONFIG` if you registered the MCP with
`claude mcp add` — and only reading tools; Gemini CLI runs with `--approval-mode yolo` restricted to the `fintrack`
server, and Codex in its read-only sandbox — both untested so far. Each run uses your agent's plan like any other
request.

## Telegram as your chat (optional, Claude Code)

One Telegram chat to talk to your agent and receive its notices. It uses Claude Code's official
[Telegram plugin](https://github.com/anthropics/claude-plugins-official/tree/main/external_plugins/telegram) (research
preview): PDFs and photos you share reach the agent, permission prompts arrive as messages, and the conversation is a
single long session that Claude Code compacts by itself. You lose the Claude app's richer view (tables, tool calls,
model picker) while you use Telegram; Remote Control keeps working alongside if you want both. Your finances then go
through Telegram's servers (bot chats are not end-to-end encrypted).

1. Install [Bun](https://bun.sh) (the plugin runs on it) and create a bot with [@BotFather](https://t.me/BotFather).
2. In this folder run `claude`, then `/plugin install telegram@claude-plugins-official` and
   `/telegram:configure <bot token>`.
3. Keep a session running with the channel. It needs a terminal, hence tmux; as a systemd service:
   ```ini
   # /etc/systemd/system/fintrack-telegram.service
   [Unit]
   Description=Fintrack agent on Telegram (Claude Code)
   After=network-online.target

   [Service]
   Type=forking
   WorkingDirectory=/path/to/fintrack-agent
   EnvironmentFile=/path/to/fintrack-agent/.env
   # --continue resumes the same conversation after a restart (the first time there is none to resume)
   ExecStart=/usr/bin/tmux new-session -d -s fintrack-telegram "claude --continue --channels plugin:telegram@claude-plugins-official || claude --channels plugin:telegram@claude-plugins-official"
   ExecStop=/usr/bin/tmux kill-session -t fintrack-telegram
   MemoryMax=700M

   [Install]
   WantedBy=multi-user.target
   ```
   `systemctl enable --now fintrack-telegram`; `tmux attach -t fintrack-telegram` shows the session.
4. Write to the bot: it answers with a pairing code. In the session (`tmux attach`) run `/telegram:access pair <code>`
   and then `/telegram:access policy allowlist` so nobody else can reach it.
5. For notices in the same chat set `NOTICES_DELIVERY=telegram`. Only one program may *read* a bot's messages: the
   plugin does; `notices.py` only sends, so they don't clash (don't run `--telegram-chat` while the plugin runs).

To go back, stop the service and set `NOTICES_DELIVERY=inbox`: files, profile, plan and notices stay the same.

## Notes

- **Upgrading Fintrack:** download the new kit and copy over everything except `.env`, `PROFILE.md`,
  `FINANCIAL-PLAN.md`, `MEMORY.md`, `automations.md` and `.notices/` (and `PERFIL.md`, `PLAN-FINANCIERO.md` if you
  have them).
- **Writes:** with a read-and-write token the agent can add records (operations, dividends…), always after showing
  you what it will save. No token can delete anything.
- **Privacy:** what the agent reads is sent to its AI provider to answer you. Use a read-only token unless you want
  it to record things.
- **Subscriptions:** each agent's terms apply. Anthropic allows Claude subscriptions only in its own products, which
  is why the kit uses the official agents instead of a bot of its own.
