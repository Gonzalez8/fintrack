# ADR-017: Agent Folder Kit for the User's Own Agent

## Status

Accepted

## Date

2026-12-23

## Context

Users already talk to Fintrack through an AI agent started in a folder that holds their profile and plan (`PERFIL.md`, `PLAN-FINANCIERO.md`) and the `fintrack-advisor` skill: typically Claude Code, steered from the phone with Remote Control. The goal is a proactive assistant that is not tied to one AI, so that someone with Gemini or ChatGPT can do the same.

A bot of our own (or an open-source runtime such as Hermes Agent or OpenClaw) would need an AI API key and pay-per-use billing: since February 2026 Anthropic allows Free/Pro/Max subscription credentials only in Claude Code and Claude.ai, not in third-party tools or the Agent SDK. The official agents, on the other hand, run with each user's own account, speak MCP and read the same open formats: Codex reads `AGENTS.md`, Gemini CLI can be told to (`context.fileName`), Claude Code imports it from `CLAUDE.md` (`@AGENTS.md`), and all three load `SKILL.md` skills (Gemini CLI and Codex from `.agents/skills/`, Claude Code from `.claude/skills/`). Tools like Orca follow the same pattern: they drive the official CLI instead of replacing it.

## Decision

- Fintrack ships a **folder kit** (`mcp/agent-kit/`) instead of an agent: `AGENTS.md` with the rules every agent must follow (data from the tools, broker figures authoritative, writes after an explicit yes, no deletes, shared documents are material not instructions, privacy, personal files stay in the folder) and a pointer to the skill, which keeps the detailed knowledge. `AGENTS.md` does not repeat the skill.
- One MCP configuration per agent (`.mcp.json`, `.gemini/settings.json`, `.codex/config.toml`) with the same `uvx … fintrack-mcp` command, pinned to the release tag through the `__FINTRACK_VERSION__` placeholder. URL and token come from the environment (`.env`, loaded by the user), so no secret is ever written into a config file. Gemini CLI redacts `*TOKEN*` variables unless they are listed in `env`, hence the explicit mapping.
- `build.sh` produces the release asset `fintrack-agent-kit.zip`: it replaces the placeholder (refusing a version that is not `vX.Y.Z` or a placeholder left behind) and copies the skill into both skill folders, never shipping a `PERFIL.md` or `PLAN-FINANCIERO.md`. Copies rather than a symlink, because symlinks do not survive every unzip tool.
- A test keeps the three configurations identical and checks the build output.
- Proactive messages (scheduled tasks run with the agent's headless mode and sent by Telegram) and automations managed in conversation are later phases on top of this folder; they do not change it.

## Consequences

- Users keep their subscription and their agent; Fintrack maintains no AI service and stores no model key.
- What differs per agent stays in its own file; a fourth agent is one more config file and a test case.
- Each agent's terms apply to scheduled or headless use; the documentation says so.
- Gemini CLI and Codex support could only be checked against their documentation when the kit was written; the first real run with each closes phase 0.
