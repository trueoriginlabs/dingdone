---
description: Unmute the completion chime for this session ("all" unmutes every session)
argument-hint: "[all]"
allowed-tools: Bash(python3:*)
---
!`python3 "${CLAUDE_PLUGIN_ROOT}/chime.py" on --session "${CLAUDE_SESSION_ID}" $ARGUMENTS`

Reply with only the line above, verbatim. Do nothing else.
