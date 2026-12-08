<div align="center">

<img src="https://raw.githubusercontent.com/trueoriginlabs/dingdone/main/docs/social.png" alt="dingdone: Hit enter. Walk away. It'll call you back." width="100%">

### Stop watching your AI think.

**Hit enter, then walk away. Your agent chimes when it's your turn.**

Works with **Claude Code** · **Codex** · **Gemini CLI** · **Cursor** · **OpenCode** · anything that can run a command

<sub>Tested on Claude Code. The others are built from each agent's hook docs and should work, but haven't been tried
with the real agent yet. <a href="#testing-status">Help test them</a>.</sub>

[![Claude Code plugin](https://img.shields.io/badge/Claude_Code-plugin-d97757)](#claude-code-plugin)
[![Zero dependencies](https://img.shields.io/badge/dependencies-zero-3d6b5c)](#install)
[![Hear it](https://img.shields.io/badge/%E2%96%B6_hear_it-in_your_browser-555)](https://trueoriginlabs.github.io/dingdone/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](https://github.com/trueoriginlabs/dingdone/blob/main/LICENSE)

</div>

---

You give your agent a big task. Then you watch the spinner. You check back in 30 seconds. Then again. You
alt-tab, forget, and come back ten minutes later to find it has been waiting for you the whole time.

**Not any more.** Make a coffee. Stretch. Answer that email. Look out a window, or at your other monitor. When
the agent finishes, you'll hear a soft little chime, and you'll know **which** session finished, because every
session has its own sound.

- 🎵 **One sound per session.** Five terminals open? You can tell which one is calling by ear.
- 🙋 **It also tells you when the agent is stuck waiting on you.** A question, a plan to approve, a permission prompt: you hear a "needs you" version of the session's sound, so the agent never sits blocked while you're away.
- 🤝 **Every agent, one setup.** Claude Code, Codex, Gemini CLI, Cursor and OpenCode, and you can give each agent its own style.
- 🤫 **Gentle on purpose.** Soft bells, pads and pure tones, not alarms. Comfortable in headphones all day.
- 🚦 **11 styles,** from glass chimes and singing bowls to Japanese pedestrian-crossing chirps.
- 🪄 **Make your own sound by asking your AI.** *"Make me a chime that sounds like rain on a tin roof."* Done.
- 🔇 **`/chime-off` and `/chime-volume` when you're in the zone.** Mute or turn down one session or all of them, straight from Claude Code.
- 🧠 **Quiet when no one is listening.** Headless `claude -p` runs, the Agent SDK and subagents never make a sound.
- ⚡ **Gets out of the way.** Pure Python standard library; the hook returns in about 40 ms.

---

## What it does

Every time your agent finishes a turn, it plays a short, gentle sound that is **different for every session**.

The session id is hashed, and the hash picks the musical key, the notes and small timbre details. A session keeps
the same chime for its whole life, and two sessions almost never share one.

**▶ Hear the sounds first: https://trueoriginlabs.github.io/dingdone/**

The picker page runs the exact synthesis code the hook runs, so what you hear there is what you get.

## Install

You need **Python 3** (standard library only, no pip packages) and an audio player that is almost certainly
already there: `pw-play` (PipeWire), `paplay` (PulseAudio) or `aplay` (ALSA) on Linux, `afplay` on macOS.

### Any agent: one command

```bash
curl -fsSL https://raw.githubusercontent.com/trueoriginlabs/dingdone/main/install.sh | bash
```

This finds the agents you have and hooks each one up. To pick specific agents:

```bash
curl -fsSL https://raw.githubusercontent.com/trueoriginlabs/dingdone/main/install.sh | bash -s -- codex gemini
```

Or from a clone: `./install.sh [--style glass] [AGENT ...]`. It copies the files to `~/.local/share/dingdone`,
adds the `dingdone` command to `~/.local/bin`, and backs up every config file it touches
(`*.bak-dingdone`). Restart open agent sessions afterwards so they load the hook.

| Agent | What gets added | Notes |
|-|-|-|
| **Claude Code** | Hooks in `~/.claude/settings.json`, plus the `/chime…` slash commands | Skipped if the plugin is installed |
| **Codex** | Hooks in `~/.codex/hooks.json` | Codex asks you to trust new hooks once: open `/hooks` |
| **Gemini CLI** | Hooks in `~/.gemini/settings.json` | |
| **Cursor** | `stop` hook in `~/.cursor/hooks.json` | Stays quiet if you pressed stop yourself. No "needs you" (see below) |
| **OpenCode** | Plugin `~/.config/opencode/plugins/dingdone.js` | |
| **Anything else** | Run `dingdone ping` when it's done | See below |

### pip / pipx

dingdone is also on PyPI as `dingdone-chime` (the plain name `dingdone` belongs to an unrelated project):

```bash
pipx install dingdone-chime   # or: pip install --user dingdone-chime
dingdone setup                # hook up every agent found (or: dingdone setup claude codex)
```

The hooks point at the installed copy, so after `pipx upgrade` or a Python upgrade, run `dingdone setup` again.

### Claude Code plugin

For Claude Code alone, you can also install it as a plugin instead:

```
/plugin marketplace add trueoriginlabs/dingdone
/plugin install dingdone@dingdone
```

Update later with `/plugin update dingdone`. If you also run `install.sh` for other agents, it sees the plugin
and leaves Claude Code alone, so you never get two chimes.

### Other tools

Anything that can run a command when it finishes can chime:

```bash
some-long-task; dingdone ping                     # after any shell command
aider --notifications-command "dingdone ping --agent aider"
```

`ping` returns immediately. Without `--session`, each terminal gets its own sound.

### Testing status

| Agent | Status |
|-|-|
| **Claude Code** | ✅ Tested with the real agent: plugin and `install.sh`, done and needs-you sounds, slash commands, headless runs stay quiet |
| **Codex** | 🧪 Should work. Built from the official hook docs and tested with simulated hook input, not with Codex itself |
| **Gemini CLI** | 🧪 Should work. Same: docs plus simulated input, including Gemini's stripped-down hook environment |
| **Cursor** | 🧪 Should work. Same: docs plus simulated input |
| **OpenCode** | 🧪 Should work. The plugin was run with simulated events in Node, not inside OpenCode |

If you use one of the 🧪 agents, please tell us how it went: an
[issue](https://github.com/trueoriginlabs/dingdone/issues/new/choose) saying "works on Codex 0.x" (or what broke)
is a real help, and a fix is even better. See [Contributing](#contributing).

## "Done" and "needs you"

There are two sounds per session, so you know whether to come back now or just eventually:

| You hear | It means |
|-|-|
| The session's chime | **Done.** The agent finished its turn |
| The same chime, a fourth higher, twice ("ding-ding") | **Needs you.** It's waiting on you mid-task: a question, a plan to approve, a permission prompt |

What triggers "needs you" in each agent:

| Agent | Done | Needs you |
|-|-|-|
| **Claude Code** | `Stop` | Right away when Claude asks a question (`AskUserQuestion`) or wants a plan approved (`ExitPlanMode`). Permission prompts and MCP forms after they have waited about 6 s without you typing (`Notification`, Claude Code's own "you seem away" timer, so you don't get a sound for prompts you're already answering) |
| **Codex** | `Stop` | When Codex asks for approval (`PermissionRequest`) or asks you a question (`request_user_input`) |
| **Gemini CLI** | `AfterAgent` | Tool-permission prompts (`Notification`) and questions or plan approval (`ask_user`, `exit_plan_mode`) |
| **OpenCode** | `session.idle` | Permission prompts (`permission.asked`) and questions (`question.asked`) |
| **Cursor** | `stop` | Not available: Cursor has no hook for "waiting on you" |
| **Anything else** | `dingdone ping` | `dingdone ping --kind attention` |

You get at most one "needs you" sound per wait. Turn it off with `dingdone attention off`, and hear it with
`dingdone play --attention`.

## Turning it on and off, and volume

Slash commands, inside Claude Code:

| Command | Effect |
|-|-|
| `/chime-off` | Mute this session only. Other sessions keep chiming |
| `/chime-on` | Unmute this session |
| `/chime-off all` / `/chime-on all` | Mute / unmute every session |
| `/chime-volume 20` | Set the volume, 0-100 (default 35) |
| `/chime-volume up` / `down` | 10 louder / quieter |
| `/chime` | Show the style, volume and whether this session is muted |
| `/chime glass` | Switch style |

With the plugin, the commands may show up as `/dingdone:chime-off` and so on; typing `/chime-off` finds them.
A muted session stays muted if you resume it. Mutes older than 30 days are cleaned up automatically.

For every agent, the same things work from a terminal:

```
dingdone off --session ID     mute one session      dingdone off / on        everything
dingdone volume 20            0-100, up, down       dingdone set kakko --agent codex
```

Only sessions you are sitting at make a sound. `claude -p`, Agent SDK runs and other headless Claude sessions stay
silent (the hook checks `CLAUDE_CODE_SESSION_ATTENDED` and `CLAUDE_CODE_ENTRYPOINT`), and subagents never trigger
it. Set `DINGDONE_ALWAYS=1` if you want headless runs to chime too.

## Choosing a sound

Open the [picker](https://trueoriginlabs.github.io/dingdone/), or run `dingdone picker` for the
local copy. Click session buttons to hear how chimes vary from session to session, click **Use this** on the style
you like, and paste the command it copies into a terminal. Or just `dingdone set <style>`, or `/chime <style>`.

| Style | Sound |
|-|-|
| `glass` (default) | Two soft bell tones |
| `marimba` | Two or three short wooden notes |
| `pluck` | Two plucked-string notes, like a kalimba (Karplus-Strong) |
| `pad` | A slowly swelling chord with no attack. The softest style |
| `bowl` | One long singing-bowl tone that slowly beats. The beat rate differs per session |
| `droplet` | Two or three rising water-drop bloops |
| `musicbox` | A tiny, high three-note figure. The easiest to tell apart |
| `softsine` | Two pure, very short tones, like a UI blip |
| `crossing` | A Japanese pedestrian-crossing signal. Each session gets either *piyo* or *kakko* |
| `piyo` | The ピヨ chick-chirp crossing signal; the far-side pole answers more quietly |
| `kakko` | The カッコー cuckoo crossing signal; the far-side pole answers more quietly |

**Know which agent is calling:** give each agent its own style, for example
`dingdone set kakko --agent codex` and `dingdone set glass --agent claude`.

## 🪄 Make your own sound with your AI

A style is a short Python file, and the rules are written up for AI agents to follow. Paste this into Claude Code,
Codex, Gemini or whatever you use:

> Read https://github.com/trueoriginlabs/dingdone/blob/main/docs/CUSTOM_STYLES.md and write me a
> dingdone style called `rain` that sounds like a few soft raindrops on a tin roof. Save it to
> `~/.config/dingdone/styles/rain.py`, play it with `dingdone audition rain`, and adjust it until
> it sounds right. Then make it my style.

Your agent writes the file, listens to the output through `audition` (four random sessions, so you hear how it
varies), and switches you over. Ask for anything: *a temple bell*, *two notes from a 90s phone*, *a sleepy owl*,
*a soft knock on a wooden door*. `examples/styles/rain.py` is a complete 20-line example.

Custom styles live in `~/.config/dingdone/styles/`, survive updates, and a broken one never breaks the
hook: the default style plays instead.

## Commands

```
dingdone list                 styles, volume, config path
dingdone set STYLE [--agent A]   choose a style (for all agents, or one)
dingdone volume [0-100|up|down]  loudness
dingdone off | on [--session ID] [all]   mute / unmute
dingdone play [-s STYLE] [--session ID] [--attention]  hear a chime now
dingdone attention [on|off]   the "needs you" sound
dingdone audition [STYLE]     four random sessions in a row
dingdone picker               open the picker page
dingdone setup [AGENT ...]    hook up agents (default: all detected)
dingdone remove [AGENT ...]   unhook them
dingdone ping [--session ID]  chime now, for tools without hooks
```

Plugin-only users can run the same commands with `python3` and the `chime.py` path inside
`~/.claude/plugins/cache/dingdone/`, or just use the slash commands.

## How it works

- Each agent runs the hook when it finishes a turn (and, in Claude Code, when it starts waiting on you) and passes JSON that identifies the session (`session_id`,
  Cursor's `conversation_id`, OpenCode's `sessionID`).
- `chime.py hook` reads that, returns silently if the session is headless or muted, and otherwise forks into the
  background straight away, so the agent is never kept waiting (it returns in about 40 ms).
- The session id goes through FNV-1a to give a 32-bit seed for a mulberry32 PRNG. Each style draws from the PRNG to
  pick a key (pentatonic, so it always sounds consonant), the notes, and details such as detune or beat rate.
- The sound is synthesised with plain Python (sine partials, Karplus-Strong, pitch glides), peak-normalised to your
  volume, written to `~/.cache/dingdone/` as a WAV once per session, and played from that file afterwards.
- `docs/index.html` contains a line-for-line JavaScript port. `tests/parity.py` renders every built-in style in both
  versions and checks that the samples match.

## Platforms

- **Linux**: PipeWire, PulseAudio or ALSA.
- **macOS**: `afplay`.
- **Windows**: experimental. It plays through `winsound` in the foreground, so the hook takes about 1-2 s.

## Uninstall

- Script install: run
  `curl -fsSL https://raw.githubusercontent.com/trueoriginlabs/dingdone/main/uninstall.sh | bash`
  (add `-s -- --purge` to also delete your config and custom styles). This unhooks every agent.
- Plugin: `/plugin uninstall dingdone@dingdone`
- pip / pipx: `dingdone remove`, then `pipx uninstall dingdone-chime`

## Contributing

**PRs are welcome from anyone**: new sounds, support for more agents, bug fixes, docs, or ideas. You don't need to
ask first. Some good places to start:

- 🎵 **Share a sound.** Made a custom style you love? Turn it into a built-in style for everyone.
- 🧪 **Test it on your agent.** Only Claude Code has been tested for real so far. If you use Codex, Gemini CLI,
  Cursor or OpenCode, a quick "works on version X" or "this broke" report is one of the most useful things you can do.
- 🤖 **Add an agent.** If your agent has a hook for "turn finished" or "waiting on you", wire it up.
- 🐛 **Fix a bug** or [report one](https://github.com/trueoriginlabs/dingdone/issues/new/choose).
- 💡 **Suggest an idea** in [issues](https://github.com/trueoriginlabs/dingdone/issues).

[CONTRIBUTING.md](https://github.com/trueoriginlabs/dingdone/blob/main/CONTRIBUTING.md) has the few ground rules (standard library only, never slow the agent down,
never lose anyone's config) and how to test against a throwaway `HOME`. Your AI agent can do most of the work:
point it at CONTRIBUTING.md and describe what you want.

## Development

```bash
python3 tests/parity.py     # needs node; checks the JS picker and chime.py render identical audio
claude plugin validate .
```

If you change built-in synthesis, change it in both `chime.py` and `docs/index.html`, and bump `VERSION` in
`chime.py` so cached WAVs are re-rendered.

## License

MIT
