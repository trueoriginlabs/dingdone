#!/usr/bin/env bash
# Removes what install.sh added: agent hooks, Claude slash commands, the files,
# the session-chime command and cached sounds. --purge also deletes your config
# and custom styles.
set -euo pipefail
DEST="${XDG_DATA_HOME:-$HOME/.local/share}/session-chime"
for d in "$DEST" "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/session-chime"; do   # second: v1.0-1.1 location
  [ -f "$d/chime.py" ] && python3 "$d/chime.py" remove all || true
done
rm -rf "$DEST" "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/session-chime" "${XDG_CACHE_HOME:-$HOME/.cache}/claude-session-chime"
for b in session-chime claude-chime; do [ -L "$HOME/.local/bin/$b" ] && rm -f "$HOME/.local/bin/$b"; done
if [ "${1:-}" = "--purge" ]; then rm -rf "${XDG_CONFIG_HOME:-$HOME/.config}/claude-session-chime"; fi
echo "session-chime uninstalled."
