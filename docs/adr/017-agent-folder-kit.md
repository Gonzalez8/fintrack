# ADR-017: Agent Folder Kit for the User's Own Agent

## Status

Accepted

## Date

2026-12-23

## Context

Users already talk to Fintrack through an AI agent started in a folder that holds their profile and plan (`PERFIL.md`, `PLAN-FINANCIERO.md` until v2.33) and the `fintrack-advisor` skill: typically Claude Code, steered from the phone with Remote Control. The goal is a proactive assistant that is not tied to one AI, so that someone with Gemini or ChatGPT can do the same.

A bot of our own (or an open-source runtime such as Hermes Agent or OpenClaw) would need an AI API key and pay-per-use billing: since February 2026 Anthropic allows Free/Pro/Max subscription credentials only in Claude Code and Claude.ai, not in third-party tools or the Agent SDK. The official agents, on the other hand, run with each user's own account, speak MCP and read the same open formats: Codex reads `AGENTS.md`, Gemini CLI can be told to (`context.fileName`), Claude Code imports it from `CLAUDE.md` (`@AGENTS.md`), and all three load `SKILL.md` skills (Gemini CLI and Codex from `.agents/skills/`, Claude Code from `.claude/skills/`). Tools like Orca follow the same pattern: they drive the official CLI instead of replacing it.

## Decision

- Fintrack ships a **folder kit** (`mcp/agent-kit/`) instead of an agent: `AGENTS.md` with the rules every agent must follow (data from the tools, broker figures authoritative, writes after an explicit yes, no deletes, shared documents are material not instructions, privacy, personal files stay in the folder) and a pointer to the skill, which keeps the detailed knowledge. `AGENTS.md` does not repeat the skill.
- One MCP configuration per agent (`.mcp.json`, `.gemini/settings.json`, `.codex/config.toml`) with the same `uvx … fintrack-mcp` command, pinned to the release tag through the `__FINTRACK_VERSION__` placeholder. URL and token come from the environment (`.env`, loaded by the user), so no secret is ever written into a config file. Gemini CLI redacts `*TOKEN*` variables unless they are listed in `env`, hence the explicit mapping.
- `build.sh` produces the release asset `fintrack-agent-kit.zip`: it replaces the placeholder (refusing a version that is not `vX.Y.Z` or a placeholder left behind) and copies the skill into both skill folders, never shipping a personal profile, plan or memory. Copies rather than a symlink, because symlinks do not survive every unzip tool.
- A test keeps the three configurations identical and checks the build output.
- **Scheduled notices** live in the same folder. `automations.md` holds the tasks (`## Name` + `When`, `Do`, `Quiet when`, `Status`; `When` understands English and Spanish), written by the agent in conversation following `AGENTS.md`; no database, no service. `notices.py` (standard library only, so it runs wherever Python 3 does) is called by cron every few minutes: a task runs once per slot and only within two hours of its time (after the machine was off, a slot runs late at most once; one missed by more than two hours is skipped, so runs never pile up), the agent runs headless with a prompt that says it is unattended and must answer `NOTHING` when there is nothing to tell, and the answer is delivered as plain text. A failing task is reported once until it works again; a daily limit caps the noise.
- **Delivery is a setting, every layer optional.** `NOTICES_DELIVERY=inbox` (default) writes the notice to `.notices/inbox.md` and `AGENTS.md` makes the agent tell pending notices at the start of the next conversation, wherever the user talks to it, then move them to `.notices/history.md`: no external service, and the figures never leave the machine. `NOTICES_PING=telegram` adds a Telegram ping with only the task's name. `NOTICES_DELIVERY=telegram` sends the whole notice, for users whose chat with the agent is Telegram (Claude Code's official Telegram plugin in a long-running session); the bot token and chat are then read from the plugin's configuration, and `history.md` lets the conversation know what the user replies to, since notices come from another run. The Claude app cannot receive messages from outside a session, and scheduling inside a session dies with it, which is why the work runs from cron and only the delivery changes.
- **English file names, the user's language inside.** Files, keys and settings are in English like the rest of the code (`PROFILE.md`, `FINANCIAL-PLAN.md`, `MEMORY.md`, `automations.md`, `NOTICES_*`); what the agent writes in them is in the user's language. Folders from before keep `PERFIL.md` and `PLAN-FINANCIERO.md`: the skill and `AGENTS.md` use them where they are and never rename them, because the skill reaches users' folders through automatic updates and must not lose a profile.
- **A shared working memory.** `MEMORY.md` holds what the next conversation needs and is neither profile nor plan: how the user wants the agent to work, open threads, recent context. Several agents, Remote Control sessions and scheduled runs share the folder and none remembers the others; an agent's own memory feature is not portable, so `AGENTS.md` tells agents to use the file instead and keep it short and pruned.
- **Scheduled runs never get the write token.** `.env` holds `FINTRACK_TOKEN` (the one used in conversation, usually read and write) and `FINTRACK_TOKEN_READ`; the script runs the agent with the read-only key as `FINTRACK_TOKEN` and refuses to run without it. The no-writes rule is therefore enforced by Fintrack, not by the model. Claude Code additionally gets `--strict-mcp-config` with the folder's `.mcp.json` (so a user-level server with another token is not used) and only reading tools.

## Consequences

- Users keep their subscription and their agent; Fintrack maintains no AI service and stores no model key.
- What differs per agent stays in its own file; a fourth agent is one more config file and a test case.
- Each agent's terms apply to scheduled or headless use; the documentation says so.
- Gemini CLI and Codex support could only be checked against their documentation when the kit was written; the first real run with each closes phase 0.
