---
description: Show or set the chime volume, e.g. /chime-volume 20, /chime-volume up, /chime-volume down
argument-hint: "[0-100 | up | down]"
allowed-tools: Bash(python3:*)
---
!`python3 "${CLAUDE_PLUGIN_ROOT}/chime.py" volume $ARGUMENTS`

Reply with only the line above, verbatim. Do nothing else.
