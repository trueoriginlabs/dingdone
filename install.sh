#!/usr/bin/env bash
# claude-session-chime installer (for setups without the plugin system).
#   ./install.sh [--style NAME]
#   curl -fsSL https://raw.githubusercontent.com/trueoriginlabs/claude-session-chime/main/install.sh | bash
# Copies the chime into ~/.claude/session-chime, adds a Stop hook to
# ~/.claude/settings.json (a backup is kept), installs the /chime, /chime-on and
# /chime-off slash commands, and links ~/.local/bin/claude-chime.
set -euo pipefail

REPO_RAW="https://raw.githubusercontent.com/trueoriginlabs/claude-session-chime/main"
CLAUDE_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
DEST="$CLAUDE_DIR/session-chime"
SETTINGS="$CLAUDE_DIR/settings.json"
BIN_DIR="$HOME/.local/bin"
STYLE=""

while [ $# -gt 0 ]; do
  case "$1" in
    --style) STYLE="${2:?--style needs a value}"; shift 2 ;;
    -h|--help) sed -n '2,7p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 1 ;;
  esac
done

command -v python3 >/dev/null || { echo "python3 is required" >&2; exit 1; }

SRC=""
if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "$(dirname "${BASH_SOURCE[0]}")/chime.py" ]; then
  SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi

FILES="chime.py docs/index.html commands/chime.md commands/chime-on.md commands/chime-off.md"
mkdir -p "$DEST/docs" "$DEST/commands"
if [ -n "$SRC" ]; then
  for f in $FILES; do cp "$SRC/$f" "$DEST/$f"; done
else
  echo "downloading from $REPO_RAW"
  for f in $FILES; do curl -fsSL "$REPO_RAW/$f" -o "$DEST/$f"; done
fi
chmod +x "$DEST/chime.py"

# Slash commands: same files the plugin ships, with the plugin path filled in.
mkdir -p "$CLAUDE_DIR/commands"
for c in chime chime-on chime-off; do
  sed "s|\${CLAUDE_PLUGIN_ROOT}|$DEST|g" "$DEST/commands/$c.md" > "$CLAUDE_DIR/commands/$c.md"
done
rm -rf "$DEST/commands"

# Add the Stop hook (idempotent: replaces any earlier session-chime entry).
python3 - "$SETTINGS" "$DEST/chime.py" <<'PY'
import json, os, shutil, sys
settings, script = sys.argv[1], sys.argv[2]
data = {}
if os.path.exists(settings):
    with open(settings) as f:
        data = json.load(f)
    shutil.copy2(settings, settings + ".bak-session-chime")
hooks = data.setdefault("hooks", {})
stop = [g for g in hooks.get("Stop", [])
        if not any("session-chime" in h.get("command", "") for h in g.get("hooks", []))]
stop.append({"hooks": [{"type": "command", "command": f'python3 "{script}" hook', "timeout": 5}]})
hooks["Stop"] = stop
os.makedirs(os.path.dirname(settings), exist_ok=True)
with open(settings, "w") as f:
    json.dump(data, f, indent=2)
    f.write("\n")
PY

mkdir -p "$BIN_DIR"
ln -sf "$DEST/chime.py" "$BIN_DIR/claude-chime"
[ -n "$STYLE" ] && python3 "$DEST/chime.py" set "$STYLE" >/dev/null

echo
echo "Installed claude-session-chime."
python3 "$DEST/chime.py" list
echo
case ":$PATH:" in *":$BIN_DIR:"*) ;; *) echo "Note: $BIN_DIR is not on your PATH; use python3 $DEST/chime.py instead of claude-chime." ;; esac
echo "In Claude Code:   /chime-off  /chime-on  /chime [style]   (this session; add 'all' for every session)"
echo "Try it:          claude-chime play"
echo "Pick a style:    claude-chime picker   (or claude-chime set <style>)"
echo "Restart open Claude Code sessions (or open /hooks) to pick up the hook."
