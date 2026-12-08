# Contributing to dingdone

Pull requests are welcome from anyone: new sounds, new agents, bug fixes, docs, ideas. You don't need to ask first.
For anything big, opening an issue to talk it over first can save you work, but it's not required.

## Good first contributions

- **Test it on an agent other than Claude Code.** Only Claude Code has been tested with the real agent. Codex,
  Gemini CLI, Cursor and OpenCode support is built from their docs and simulated hook input. Open an issue saying
  which agent and version you tried and whether the "done" and "needs you" sounds played; if something broke,
  include `dingdone list` output and the agent's hook config.
- **A new built-in style.** Write it as a custom style first (see [docs/CUSTOM_STYLES.md](docs/CUSTOM_STYLES.md)).
  Once you like it, add it to `chime.py` **and** port it to the JavaScript in `docs/index.html` so the picker can
  play it. `tests/parity.py` checks that the two match. (You can ask your AI agent to do the port; point it at
  this file.)
- **A new agent.** If an agent has a hook or plugin that fires when it finishes a turn or is waiting on you, add it
  to `HOOK_EVENTS` / `setup_agent()` in `chime.py`, the table in the README, and a line in `detect_agents()`. Link
  the agent's hook docs in your PR.
- **Better "needs you" coverage**, for example for Cursor if it gains a suitable hook.
- **Platform fixes.** Windows support is experimental, and other Linux audio setups or macOS quirks are welcome.
- **Bugs.** If a chime doesn't play, plays twice, or plays when it shouldn't, a fix (or just a good report) helps.

## Ground rules

1. **Standard library only.** `chime.py` must run on a stock Python 3 with no `pip install`.
2. **Never slow the agent down or change its behaviour.** Hooks must return quickly (fork, then play), print
   nothing to stdout unless the agent requires it, and exit 0. Some agents treat hook output or a non-zero exit as
   a decision (to block a tool, for example), so be careful there.
3. **Never lose someone's config.** `setup` merges into existing agent configs and keeps a `*.bak-dingdone` backup;
   `remove` must restore them exactly. Test both on a throwaway `HOME` (see below).
4. **Gentle by default.** Sounds play after every turn, all day long. Soft attacks, no harsh highs, under about 2.5 s.
5. **Deterministic sounds.** A style draws every per-session choice from the seeded `r()`. No `random` module and no
   clock.

## Testing your change

```bash
python3 tests/parity.py            # needs node; JS picker and Python must render identical audio
claude plugin validate .           # if you touched the Claude Code plugin files

# Install into a throwaway HOME, so your real configs are never touched:
T=$(mktemp -d); mkdir -p $T/.claude $T/.codex $T/.gemini $T/.cursor $T/.config/opencode
HOME=$T XDG_CONFIG_HOME= XDG_CACHE_HOME= XDG_DATA_HOME= ./install.sh
echo '{"session_id":"test"}' | HOME=$T python3 $T/.local/share/dingdone/chime.py hook --agent codex
HOME=$T XDG_CONFIG_HOME= XDG_CACHE_HOME= XDG_DATA_HOME= ./uninstall.sh
```

If you add or change an agent integration, say in the PR which agent version you tested against, or that you could
only test it with simulated hook input.

## Pull requests

- Keep each PR focused on one thing; small PRs get merged faster.
- Describe what you changed and how you tested it. A recording or a description of how a new sound sounds helps.
- If you changed built-in synthesis, bump `VERSION` in `chime.py` so cached WAVs are re-rendered.
- Bump `version` in `.claude-plugin/plugin.json` for user-visible changes.

By contributing, you agree that your contribution is licensed under the [MIT License](LICENSE).
