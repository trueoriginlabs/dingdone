---
description: Show the chime state for this session, or switch style (e.g. /chime glass)
argument-hint: "[style]"
allowed-tools: Bash(python3:*)
---
!`python3 "${CLAUDE_PLUGIN_ROOT}/chime.py" status --session "${CLAUDE_SESSION_ID}" $ARGUMENTS`

Reply with only the lines above, verbatim. Do nothing else.
