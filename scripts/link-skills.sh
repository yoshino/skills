#!/usr/bin/env bash
set -euo pipefail

# Links every skill in this repository into ~/.claude/skills. Each entry is a
# symlink into this repository, so a `git pull` keeps the installed skills
# current. Re-run after adding, removing, or renaming a skill. An entry that
# is a real directory, not a symlink, is left alone and reported.

REPO="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$HOME/.claude/skills"
mkdir -p "$DEST"

find "$REPO/skills" -name SKILL.md -print0 | while IFS= read -r -d '' skill_md; do
  src="$(dirname "$skill_md")"
  name="$(basename "$src")"
  target="$DEST/$name"
  if [ -e "$target" ] && [ ! -L "$target" ]; then
    echo "skipped $name: $target is not a symlink" >&2
    continue
  fi
  ln -sfn "$src" "$target"
  echo "linked $name -> $src"
done
