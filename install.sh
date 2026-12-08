#!/usr/bin/env bash
# session-chime installer: works for Claude Code, Codex, Gemini CLI, Cursor and OpenCode.
#   ./install.sh [--style NAME] [AGENT ...]       (default: every agent found)
#   curl -fsSL https://raw.githubusercontent.com/trueoriginlabs/claude-session-chime/main/install.sh | bash
#   curl -fsSL .../install.sh | bash -s -- codex gemini
# Copies the files to ~/.local/share/session-chime, adds a hook to each agent's
# config (backups are kept as *.bak-session-chime), and links ~/.local/bin/session-chime.
set -euo pipefail

REPO_RAW="https://raw.githubusercontent.com/trueoriginlabs/claude-session-chime/main"
DEST="${XDG_DATA_HOME:-$HOME/.local/share}/session-chime"
BIN_DIR="$HOME/.local/bin"
STYLE=""
AGENTS=()

while [ $# -gt 0 ]; do
  case "$1" in
    --style) STYLE="${2:?--style needs a value}"; shift 2 ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    -*) echo "unknown option: $1" >&2; exit 1 ;;
    *) AGENTS+=("$1"); shift ;;
  esac
done

command -v python3 >/dev/null || { echo "python3 is required" >&2; exit 1; }

SRC=""
if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "$(dirname "${BASH_SOURCE[0]}")/chime.py" ]; then
  SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi

FILES="chime.py docs/index.html docs/CUSTOM_STYLES.md examples/styles/rain.py
       commands/chime.md commands/chime-on.md commands/chime-off.md commands/chime-volume.md"
mkdir -p "$DEST/docs" "$DEST/commands" "$DEST/examples/styles"
if [ -n "$SRC" ]; then
  for f in $FILES; do cp "$SRC/$f" "$DEST/$f"; done
else
  echo "downloading from $REPO_RAW"
  for f in $FILES; do curl -fsSL "$REPO_RAW/$f" -o "$DEST/$f"; done
fi
chmod +x "$DEST/chime.py"

mkdir -p "$BIN_DIR"
ln -sf "$DEST/chime.py" "$BIN_DIR/session-chime"
ln -sf "$DEST/chime.py" "$BIN_DIR/claude-chime"   # older name, kept as an alias

echo "Hooking up agents:"
python3 "$DEST/chime.py" setup ${AGENTS[@]+"${AGENTS[@]}"} || true
[ -n "$STYLE" ] && python3 "$DEST/chime.py" set "$STYLE" >/dev/null

echo
python3 "$DEST/chime.py" list | head -1
case ":$PATH:" in *":$BIN_DIR:"*) ;; *) echo "Note: $BIN_DIR is not on your PATH; use python3 $DEST/chime.py instead of session-chime." ;; esac
cat <<MSG

Installed. Restart open agent sessions so they load the hook.
  session-chime audition         hear your style
  session-chime picker           pick a style in the browser
  session-chime volume 20        loudness, 0-100
  In Claude Code: /chime  /chime-off  /chime-on  /chime-volume
MSG
