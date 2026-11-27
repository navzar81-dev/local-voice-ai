#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILL_SRC="$ROOT/SKILL.md"

for dir in \
  "$HOME/.gemini/config/skills/local-voice-ai" \
  "$HOME/.claude/skills/local-voice-ai" \
  "$HOME/.cursor/skills/local-voice-ai" \
  "$HOME/.agents/skills/local-voice-ai"; do
  mkdir -p "$dir"
  cp "$SKILL_SRC" "$dir/SKILL.md"
  echo "Installed skill -> $dir/SKILL.md"
done
