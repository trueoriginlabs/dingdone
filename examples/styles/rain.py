# Example custom style: a few soft raindrops on a tin roof.
# Copy to ~/.config/claude-session-chime/styles/rain.py, then:
#   session-chime audition rain      # hear four random sessions
#   session-chime set rain           # use it
DESCRIPTION = "A few soft raindrops on a tin roof"


def render(r):
    buf = zeros(1.2)                      # 1.2 s of silence at SR samples/s
    key = int(r() * 12)                   # every r() call is a per-session choice
    notes = scale(key, 76, 96)            # pentatonic notes, so drops never clash
    t = 0.0
    for k in range(3 + int(r() * 3)):     # 3-5 drops
        f = mtof(pick(r, notes))
        tone(buf, t, f, 1.0 - 0.12 * k, 0.09, 0.001,
             [(1, 1, 1), (2.3, 0.2, 0.5)])  # (ratio, amp, decay multiplier)
        t += 0.06 + r() * 0.12
    return buf, 0.7                       # optional trim: sit a little quieter
