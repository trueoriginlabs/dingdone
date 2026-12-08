#!/usr/bin/env bash
# Removes what install.sh added: agent hooks, Claude slash commands, the files,
# the dingdone command and cached sounds. --purge also deletes your config and
# custom styles.
set -euo pipefail
DEST="${XDG_DATA_HOME:-$HOME/.local/share}/dingdone"
[ -f "$DEST/chime.py" ] && { python3 "$DEST/chime.py" remove all || true; }
rm -rf "$DEST" "${XDG_CACHE_HOME:-$HOME/.cache}/dingdone"
[ -L "$HOME/.local/bin/dingdone" ] && rm -f "$HOME/.local/bin/dingdone"
if [ "${1:-}" = "--purge" ]; then rm -rf "${XDG_CONFIG_HOME:-$HOME/.config}/dingdone"; fi
echo "dingdone uninstalled."
