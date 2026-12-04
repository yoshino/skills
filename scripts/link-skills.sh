#!/usr/bin/env bash
set -euo pipefail

# Links this repository into ~/.claude/skills/yoshino. The repository holds
# .claude-plugin/plugin.json, so Claude Code loads the folder as the plugin
# "yoshino" and each skill runs as /yoshino:<skill-name>. The link points into
# this checkout, so a `git pull` keeps the skills current. Run it once per
# machine. A link to a single skill of this repository, left by the earlier
# version of this script, is removed so that no skill is listed twice.

REPO="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$HOME/.claude/skills"
TARGET="$DEST/yoshino"
mkdir -p "$DEST"

find "$REPO/skills" -name SKILL.md -print0 | while IFS= read -r -d '' skill_md; do
  name="$(basename "$(dirname "$skill_md")")"
  if [ -L "$DEST/$name" ]; then
    rm "$DEST/$name"
    echo "removed the old link $name"
  fi
done

if [ -e "$TARGET" ] && [ ! -L "$TARGET" ]; then
  echo "skipped: $TARGET is not a symlink" >&2
  exit 1
fi
ln -sfn "$REPO" "$TARGET"
echo "linked yoshino -> $REPO"
