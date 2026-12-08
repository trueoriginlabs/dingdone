# Writing a custom chime style

This page is written so you can hand it to your AI coding agent: *"Read
docs/CUSTOM_STYLES.md in trueoriginlabs/claude-session-chime and make me a chime
style that sounds like ___."* It has everything an agent needs.

## The contract

A style is one Python file in `~/.config/claude-session-chime/styles/` (or
`$XDG_CONFIG_HOME/claude-session-chime/styles/`). The file name is the style name:
`styles/rain.py` becomes the style `rain`.

The file must define:

```python
DESCRIPTION = "one line shown in `session-chime list`"   # optional

def render(r):
    buf = zeros(1.0)          # list of floats, mono, SR (48000) samples per second
    ...                       # add sound into buf
    return buf                # or (buf, trim) with trim in 0..1 to sit quieter
```

- `r` is a seeded random function returning floats in [0, 1). It is seeded from
  the session id, so **every choice that should differ between sessions must come
  from `r()`**. Never use the `random` module or the clock: the same session must
  always produce the same sound.
- Don't normalise. The result is peak-normalised to the user's volume, a 30 ms
  fade-out is applied, and it is cached as a WAV.
- Keep it short and gentle: about 0.5 to 2.5 seconds, soft attacks (at least 1 ms),
  nothing harsh above about 4 kHz. It plays after every turn, all day long.
- Standard library only. Rendering runs once per session in pure Python, so keep
  it to a few hundred thousand sample operations (under about 0.5 s to render).

## Building blocks (already in scope, no imports needed)

| Name | What it does |
|-|-|
| `SR`, `TAU`, `math` | sample rate (48000), 2π, the math module |
| `zeros(sec)` | a silent buffer `sec` seconds long |
| `pick(r, list)` | choose one item using `r` |
| `mtof(midi)` | MIDI note number to Hz (69 = A4 = 440 Hz) |
| `scale(key, lo, hi)` | MIDI notes of the major pentatonic scale in `key` (0-11) between `lo` and `hi` |
| `step_from(n, i, step)` | move `step` places from index `i` in a list of length `n`, reflecting at the ends |
| `tone(buf, t0, f, amp, decay, attack, partials)` | add a struck tone at `t0` seconds: exponential decay `decay` s, linear attack `attack` s, `partials` = list of `(freq_ratio, amp, decay_multiplier)` |
| `glide(buf, t0, dur, fn, amp, h2=0, h3=0, attack=0.006, release=0.03)` | add a tone whose frequency is `fn(u)` for `u` from 0 to 1 over `dur` s, with optional 2nd/3rd harmonics |
| `ks_pluck(buf, t0, f, amp, r, damp)` | add a Karplus-Strong plucked string (`damp` about 0.994-0.998) |

You can also write samples directly: `buf[i] += ...`.

## Workflow

`session-chime` below is the command that `install.sh` puts in `~/.local/bin`. If it isn't on PATH (for example
with the Claude Code plugin only), use `python3 <path>/chime.py` instead; the plugin's copy is at
`~/.claude/plugins/cache/claude-session-chime/session-chime/<version>/chime.py`.

1. Write `~/.config/claude-session-chime/styles/<name>.py`.
2. `session-chime audition <name>` plays four random sessions. Check that they
   differ from each other but all sound like the same family.
3. `session-chime list` shows the style; errors in the file are printed there.
4. `session-chime set <name>`, or `/chime <name>` inside Claude Code.

A broken style file never breaks the hook; it is skipped and the default style
plays instead. Editing a style file re-renders its cached sounds automatically.

See `examples/styles/rain.py` for a complete example. The built-in styles in
`chime.py` (`s_glass`, `s_marimba`, `s_piyo`, …) are good references.

Custom styles don't appear in the browser picker, which only knows the built-in
styles. Use `audition` instead.
