<div align="center">

# 🔔 claude-session-chime

### Stop watching Claude think.

**Hit enter, then walk away. Claude chimes when it's your turn.**

[![Claude Code plugin](https://img.shields.io/badge/Claude_Code-plugin-d97757)](#option-a-claude-code-plugin-recommended)
[![Zero dependencies](https://img.shields.io/badge/dependencies-zero-3d6b5c)](#install)
[![Hear it](https://img.shields.io/badge/%E2%96%B6_hear_it-in_your_browser-555)](https://trueoriginlabs.github.io/claude-session-chime/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

</div>

---

You give Claude a big task. Then you watch the spinner. You check back in 30 seconds. Then again. You alt-tab,
forget, and come back ten minutes later to find it has been waiting for you the whole time.

**Not any more.** Make a coffee. Stretch. Answer that email. Look out a window, or at your other monitor. When
Claude finishes, you'll hear a soft little chime, and you'll know **which** session finished, because every
session has its own sound.

- 🎵 **One sound per session.** Five terminals open? You can tell which one is calling by ear.
- 🤫 **Gentle on purpose.** Soft bells, pads and pure tones, not alarms. Comfortable in headphones all day.
- 🚦 **11 styles,** from glass chimes and singing bowls to Japanese pedestrian-crossing chirps.
- 🔇 **`/chime-off` when you're in the zone.** Mute one session or all of them, straight from Claude Code.
- 🧠 **Quiet when no one is listening.** Headless `claude -p` runs, the Agent SDK and subagents never make a sound.
- ⚡ **Gets out of the way.** Pure Python standard library; the hook returns in about 40 ms.

---

## What it does

A gentle sound when [Claude Code](https://claude.com/claude-code) finishes a prompt, **different for every
session**, so you can tell your terminals apart by ear.

The session id is hashed, and the hash picks the musical key, the notes and small timbre details. A session keeps
the same chime for its whole life, and two sessions almost never share one.

**▶ Hear the sounds first: https://trueoriginlabs.github.io/claude-session-chime/**

The picker page runs the exact synthesis code the hook runs, so what you hear there is what you get.

## Install

You need **Python 3** (standard library only, no pip packages) and an audio player that is almost certainly
already there: `pw-play` (PipeWire), `paplay` (PulseAudio) or `aplay` (ALSA) on Linux, `afplay` on macOS.

### Option A: Claude Code plugin (recommended)

Inside Claude Code:

```
/plugin marketplace add trueoriginlabs/claude-session-chime
/plugin install session-chime@claude-session-chime
```

Or from a shell:

```bash
claude plugin marketplace add trueoriginlabs/claude-session-chime
claude plugin install session-chime@claude-session-chime
```

New sessions chime from then on. Update later with `/plugin update session-chime`.

### Option B: install script

This adds a `Stop` hook to `~/.claude/settings.json` (after backing the file up) and a `claude-chime` command in
`~/.local/bin`:

```bash
curl -fsSL https://raw.githubusercontent.com/trueoriginlabs/claude-session-chime/main/install.sh | bash
```

or from a clone:

```bash
git clone https://github.com/trueoriginlabs/claude-session-chime
cd claude-session-chime
./install.sh --style glass        # --style is optional
```

Restart any open Claude Code sessions (or open `/hooks`) so they pick up the new hook.

> Use only one of the two options. If you install both, you will hear two chimes.

## Turning it on and off

Slash commands, inside Claude Code (both install options):

| Command | Effect |
|-|-|
| `/chime-off` | Mute this session only. Other sessions keep chiming |
| `/chime-on` | Unmute this session |
| `/chime-off all` / `/chime-on all` | Mute / unmute every session |
| `/chime` | Show the style and whether this session is muted |
| `/chime glass` | Switch style (for all sessions) |

With the plugin, the commands may show up as `/session-chime:chime-off` and so on; typing `/chime-off` finds them.
A muted session stays muted if you resume it. Mutes older than 30 days are cleaned up automatically.

Only sessions you are sitting at make a sound. `claude -p`, Agent SDK runs and other headless sessions stay silent
(the hook checks `CLAUDE_CODE_SESSION_ATTENDED` and `CLAUDE_CODE_ENTRYPOINT`), and subagents never trigger it. Set
`CLAUDE_CHIME_ALWAYS=1` if you want headless runs to chime too.

## Choosing a sound

Open the [picker](https://trueoriginlabs.github.io/claude-session-chime/) (or run `claude-chime picker` for the
local copy). Click session buttons to hear how chimes vary from session to session, click **Use this** on the style
you like, and paste the command it copies into a terminal. The command writes
`~/.config/claude-session-chime/config.json`, which both install options read:

```json
{ "style": "glass", "gain": 0.35, "enabled": true }
```

Changes apply to the next chime; there is nothing to restart.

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

## Commands

With option B, `claude-chime` is on your PATH. With the plugin, use the config file above, or run `chime.py` from a
clone of this repo; it reads the same config.

```
claude-chime list              styles, current setting, config path
claude-chime set musicbox      choose a style
claude-chime gain 0.2          loudness, 0.02-1.0 (default 0.35)
claude-chime off | on          mute / unmute every session
claude-chime off --session ID  mute one session (this is what /chime-off runs)
claude-chime status --session ID   is this session muted?
claude-chime play              hear your current style
claude-chime play -s bowl --session my-id     hear a given session's chime
claude-chime picker            open the picker page locally
```

`CLAUDE_CHIME_STYLE=pad claude` overrides the style for one session.

## How it works

- Claude Code runs the `Stop` hook each time it finishes responding, and passes JSON that includes `session_id`.
- `chime.py hook` reads that JSON, returns silently if the session is headless or muted, and otherwise forks into the background straight away, so Claude is never kept waiting
  (it returns in about 40 ms).
- The session id goes through FNV-1a to give a 32-bit seed for a mulberry32 PRNG. Each style draws from the PRNG to
  pick a key (pentatonic, so it always sounds consonant), the notes, and details such as detune or beat rate.
- The sound is synthesised with plain Python (sine partials, Karplus-Strong, pitch glides), peak-normalised to the
  gain, written to `~/.cache/claude-session-chime/` as a WAV once per session, and played from that file afterwards.
- `docs/index.html` contains a line-for-line JavaScript port. `tests/parity.py` renders every style in both versions
  and checks that the samples match.

## Platforms

- **Linux**: PipeWire, PulseAudio or ALSA.
- **macOS**: `afplay`.
- **Windows**: experimental. It plays through `winsound` in the foreground, so the hook takes about 1-2 s.

## Uninstall

- Plugin: `/plugin uninstall session-chime@claude-session-chime`
- Script: `./uninstall.sh` (add `--purge` to delete your config too), or
  `curl -fsSL https://raw.githubusercontent.com/trueoriginlabs/claude-session-chime/main/uninstall.sh | bash`

## Development

```bash
python3 tests/parity.py     # needs node; checks the JS picker and chime.py render identical audio
claude plugin validate .
```

If you change the synthesis, change it in both `chime.py` and `docs/index.html`, and bump `VERSION` in `chime.py`
so cached WAVs are re-rendered.

## License

MIT
