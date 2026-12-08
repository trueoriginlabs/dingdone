#!/usr/bin/env bash
# Removes what install.sh added: the Stop hook, ~/.claude/session-chime,
# the claude-chime link, cached sounds, and (with --purge) your config.
set -euo pipefail
CLAUDE_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
SETTINGS="$CLAUDE_DIR/settings.json"

if [ -f "$SETTINGS" ]; then
  python3 - "$SETTINGS" <<'PY'
import json, shutil, sys
settings = sys.argv[1]
with open(settings) as f:
    data = json.load(f)
hooks = data.get("hooks", {})
stop = [g for g in hooks.get("Stop", [])
        if not any("session-chime" in h.get("command", "") for h in g.get("hooks", []))]
if stop != hooks.get("Stop", []):
    shutil.copy2(settings, settings + ".bak-session-chime")
    if stop:
        hooks["Stop"] = stop
    else:
        hooks.pop("Stop", None)
    with open(settings, "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    print("removed Stop hook from", settings)
PY
fi
for c in chime chime-on chime-off; do
  f="$CLAUDE_DIR/commands/$c.md"
  [ -f "$f" ] && grep -q "session-chime/chime.py" "$f" && rm -f "$f"
done
rm -rf "$CLAUDE_DIR/session-chime" "${XDG_CACHE_HOME:-$HOME/.cache}/claude-session-chime"
[ -L "$HOME/.local/bin/claude-chime" ] && rm -f "$HOME/.local/bin/claude-chime"
if [ "${1:-}" = "--purge" ]; then rm -rf "${XDG_CONFIG_HOME:-$HOME/.config}/claude-session-chime"; fi
echo "claude-session-chime uninstalled."
