#!/usr/bin/env sh
# Builds the agent folder kit for a release: the files of this folder with the MCP pinned to the release tag,
# plus the fintrack-advisor skill in .agents/skills (Gemini CLI, Codex) and .claude/skills (Claude Code).
#
#   mcp/agent-kit/build.sh v2.34.0 /tmp/fintrack-agent-kit.zip
set -eu

version="${1:?usage: build.sh <vX.Y.Z> <output.zip>}"
out="${2:?usage: build.sh <vX.Y.Z> <output.zip>}"
case "$version" in
  v[0-9]*.[0-9]*.[0-9]*) ;;
  *) echo "version must look like vX.Y.Z, got: $version" >&2; exit 1 ;;
esac

here="$(cd "$(dirname "$0")" && pwd)"
skill="$here/../skills/fintrack-advisor"
case "$out" in /*) ;; *) out="$(pwd)/$out" ;; esac

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
kit="$work/fintrack-agent"
mkdir -p "$kit"

for f in AGENTS.md CLAUDE.md README.md .mcp.json .env.example .gitignore .gemini .codex; do
  cp -R "$here/$f" "$kit/"
done
# In the repo the template has another name, because the kit's own .gitignore ignores the user's copy
cp "$here/automations.template.md" "$kit/automations.md"
cp "$here/notices.py" "$kit/notices.py" && chmod +x "$kit/notices.py"
for f in .mcp.json .gemini/settings.json .codex/config.toml; do
  sed "s/__FINTRACK_VERSION__/$version/g" "$kit/$f" > "$kit/$f.tmp" && mv "$kit/$f.tmp" "$kit/$f"
done
if grep -rq "__FINTRACK_VERSION__" "$kit"; then
  echo "unreplaced version placeholder left in the kit" >&2
  exit 1
fi

for dir in .agents/skills .claude/skills; do
  mkdir -p "$kit/$dir"
  cp -R "$skill" "$kit/$dir/"
  # A personal profile, plan or memory next to the skill must never ship
  for personal in PROFILE.md FINANCIAL-PLAN.md MEMORY.md PERFIL.md PLAN-FINANCIERO.md; do
    rm -f "$kit/$dir/fintrack-advisor/$personal"
  done
done

rm -f "$out"
(cd "$work" && zip -qr "$out" fintrack-agent -x '*.DS_Store' '*__pycache__*')
echo "$out"
