#!/usr/bin/env python3
"""claude-session-chime: a gentle sound when Claude Code finishes a prompt.

Every session gets its own chime: the session id is hashed, and the hash
picks the key, notes and timbre. The chime stays the same for the whole session.

    chime.py hook               Stop-hook entry point (reads hook JSON on stdin)
    chime.py list               list styles, marking the current one
    chime.py set STYLE          choose a style   (e.g. chime.py set glass)
    chime.py gain 0.25          loudness, 0.02-1.0 (default 0.35)
    chime.py off | on           mute / unmute every session
    chime.py off --session ID   mute one session (what /chime-off does)
    chime.py status [--session ID] [STYLE]   show state; with STYLE, also set it
    chime.py play [-s STYLE] [--session ID]   hear a chime now
    chime.py picker             open the style picker in your browser

Config: $XDG_CONFIG_HOME/claude-session-chime/config.json (~/.config/...)
Cache:  $XDG_CACHE_HOME/claude-session-chime/ (rendered WAVs)

Only the Python standard library is used. The synthesis is mirrored 1:1 in
docs/index.html (same hash, PRNG and draw order), so the picker plays exactly
what the hook plays. tests/parity.py checks this.
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
_XDG_CONFIG = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
_XDG_CACHE = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
CONFIG = os.path.join(_XDG_CONFIG, "claude-session-chime", "config.json")
CACHE = os.path.join(_XDG_CACHE, "claude-session-chime")
MUTED = os.path.join(os.path.dirname(CONFIG), "muted-sessions")
SR = 48000
VERSION = "v1"  # bump when synthesis changes; invalidates cached WAVs
M32 = 0xFFFFFFFF
TAU = 2 * math.pi
DEFAULTS = {"style": "glass", "gain": 0.35, "enabled": True}


# ---------------------------------------------------------------- hashing / rng
def fnv1a(text):
    h = 0x811C9DC5
    for b in text.encode("utf-8"):
        h ^= b
        h = (h * 0x01000193) & M32
    return h


def mulberry32(seed):
    state = seed & M32

    def rnd():
        nonlocal state
        state = (state + 0x6D2B79F5) & M32
        t = state
        t = ((t ^ (t >> 15)) * (t | 1)) & M32
        t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & M32)) & M32
        return ((t ^ (t >> 14)) & M32) / 4294967296

    return rnd


def pick(r, arr):
    return arr[int(r() * len(arr))]


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


PENT = [0, 2, 4, 7, 9]


def scale(key, lo, hi):
    return [m for m in range(lo, hi + 1) if (m - key) % 12 in PENT]


def step_from(n, a, step):
    b = a + step
    if b < 0 or b >= n:
        b = a - step
    return b


# ---------------------------------------------------------------- building blocks
def tone(buf, t0, f, amp, decay, attack, partials):
    start = int(t0 * SR)
    for ratio, pamp, dmul in partials:
        d = decay * dmul
        end = min(len(buf), start + int((attack + d * 9.2) * SR))
        w = TAU * f * ratio / SR
        for i in range(start, end):
            n = i - start
            t = n / SR
            env = (t / attack if t < attack else 1.0) * math.exp(-t / d)
            buf[i] += amp * pamp * env * math.sin(w * n)


def ks_pluck(buf, t0, f, amp, r, damp):
    size = max(2, int(SR / f + 0.5))
    line = []
    prev = 0.0
    for _ in range(size):
        x = r() * 2 - 1
        prev = prev + 0.5 * (x - prev)
        line.append(prev)
    idx = 0
    for i in range(int(t0 * SR), len(buf)):
        cur = line[idx]
        nxt = line[(idx + 1) % size]
        buf[i] += amp * cur
        line[idx] = damp * 0.5 * (cur + nxt)
        idx = (idx + 1) % size


# ---------------------------------------------------------------- styles
def s_glass(r):
    key = int(r() * 12)
    notes = scale(key, 72, 88)
    a = int(r() * len(notes))
    b = step_from(len(notes), a, pick(r, [-3, -2, 2, 3]))
    buf = [0.0] * int(1.8 * SR)
    p = [(1, 1, 1), (2.76, 0.22, 0.35), (5.4, 0.07, 0.15)]
    tone(buf, 0.0, mtof(notes[a]), 1.0, 0.9, 0.004, p)
    tone(buf, 0.13, mtof(notes[b]), 0.8, 0.9, 0.004, p)
    return buf


def s_marimba(r):
    key = int(r() * 12)
    notes = scale(key, 60, 79)
    count = 2 + int(r() * 2)
    gap = 0.1 + r() * 0.05
    idx = [int(r() * len(notes))]
    for _ in range(count - 1):
        idx.append(step_from(len(notes), idx[-1], pick(r, [-2, -1, 1, 2])))
    buf = [0.0] * int(1.2 * SR)
    p = [(1, 1, 1), (4, 0.12, 0.25), (9.2, 0.03, 0.1)]
    for k, j in enumerate(idx):
        tone(buf, k * gap, mtof(notes[j]), 1.0 - 0.15 * k, 0.32, 0.002, p)
    return buf


def s_pluck(r):
    key = int(r() * 12)
    notes = scale(key, 55, 76)
    a = int(r() * len(notes))
    b = step_from(len(notes), a, pick(r, [-4, -2, 2, 4]))
    damp = 0.994 + r() * 0.004
    buf = [0.0] * int(1.6 * SR)
    ks_pluck(buf, 0.0, mtof(notes[a]), 1.0, r, damp)
    ks_pluck(buf, 0.14, mtof(notes[b]), 0.85, r, damp)
    return buf


def s_pad(r):
    key = int(r() * 12)
    roots = scale(key, 55, 67)
    root = pick(r, roots)
    chord = pick(r, [[0, 7, 16], [0, 4, 7], [0, 7, 14], [0, 5, 9], [0, 3, 7]])
    detune = 0.6 + r() * 1.4
    n = int(1.6 * SR)
    buf = [0.0] * n
    att, hold, rel = 0.35, 0.7, 1.6
    for semi in chord:
        f = mtof(root + semi)
        for ff, a in ((f, 1.0), (f + detune, 1.0), (2 * f, 0.15)):
            w = TAU * ff / SR
            for i in range(n):
                t = i / SR
                if t < att:
                    env = 0.5 - 0.5 * math.cos(math.pi * t / att)
                elif t < hold:
                    env = 1.0
                else:
                    env = 0.5 + 0.5 * math.cos(math.pi * (t - hold) / (rel - hold))
                buf[i] += a * env * math.sin(w * i)
    return buf


def s_bowl(r):
    key = int(r() * 12)
    notes = scale(key, 60, 72)
    f0 = mtof(pick(r, notes))
    beat = 0.8 + r() * 2.2
    buf = [0.0] * int(2.4 * SR)
    for ratio, amp, dmul in ((1, 1.0, 1.0), (2.71, 0.35, 0.6), (5.15, 0.12, 0.35)):
        tone(buf, 0.0, f0 * ratio, amp * 0.5, 1.6, 0.02, [(1, 1, dmul)])
        tone(buf, 0.0, f0 * ratio + beat, amp * 0.5, 1.6, 0.02, [(1, 1, dmul)])
    return buf


def s_droplet(r):
    count = 2 + int(r() * 2)
    buf = [0.0] * int(0.9 * SR)
    t0 = 0.0
    for k in range(count):
        f = 600 + r() * 900
        start = int(t0 * SR)
        ph = 0.0
        amp = 1.0 - 0.18 * k
        for i in range(start, min(len(buf), start + int(0.5 * SR))):
            t = (i - start) / SR
            fi = f * (1 + 0.6 * (1 - math.exp(-t / 0.015)))
            ph += TAU * fi / SR
            env = (t / 0.002 if t < 0.002 else 1.0) * math.exp(-t / 0.07)
            buf[i] += amp * env * math.sin(ph)
        t0 += 0.08 + r() * 0.1
    return buf


def s_musicbox(r):
    key = int(r() * 12)
    notes = scale(key, 79, 96)
    a = int(r() * (len(notes) - 4))
    pat = pick(r, [[0, 1, 2], [0, 2, 4], [2, 1, 0], [0, 2, 1], [4, 2, 0], [0, 1, 3]])
    gap = 0.085 + r() * 0.04
    buf = [0.0] * int(1.4 * SR)
    p = [(1, 1, 1), (3, 0.18, 0.3), (6.3, 0.05, 0.12)]
    for k, s in enumerate(pat):
        tone(buf, k * gap, mtof(notes[a + s]), 0.9 - 0.07 * k, 0.7, 0.002, p)
    return buf


def s_softsine(r):
    key = int(r() * 12)
    notes = scale(key, 64, 84)
    a = int(r() * len(notes))
    b = step_from(len(notes), a, pick(r, [-2, -1, 1, 2, 3]))
    buf = [0.0] * int(0.6 * SR)
    length = int(0.28 * SR)
    for k, j in enumerate((a, b)):
        start = int(k * 0.2 * SR)
        w = TAU * mtof(notes[j]) / SR
        for n in range(length):
            env = 0.5 - 0.5 * math.cos(TAU * n / length)
            buf[start + n] += env * math.sin(w * n)
    return buf


# ---- Japanese crossing signals (音響式信号機, 擬音式) ----
# ピヨ / ピヨピヨ (chick) and カッコー / カカッコー (cuckoo), with the far-side
# pole answering the near one more quietly (異種鳴き交わし). Styles may return
# (buf, trim) to sit lower than the rest at the same gain.
def glide(buf, t0, dur, fn, amp, h2=0.0, h3=0.0, attack=0.006, release=0.03):
    start = int(t0 * SR)
    ph = 0.0
    for k in range(int(dur * SR)):
        i = start + k
        if i >= len(buf):
            break
        t = k / SR
        ph += TAU * fn(t / dur) / SR
        env = t / attack if t < attack else 1.0
        rem = dur - t
        if rem < release:
            env *= 0.5 - 0.5 * math.cos(math.pi * rem / release)
        buf[i] += amp * env * (math.sin(ph) + h2 * math.sin(2 * ph) + h3 * math.sin(3 * ph))


def piyo_call(buf, t0, fpk, count, gap, amp):
    def fn(u):
        if u < 0.15:
            return fpk * (0.82 + 0.18 * u / 0.15)
        return fpk * (1 - 0.4 * (u - 0.15) / 0.85)
    t = t0
    for _ in range(count):
        glide(buf, t, 0.11, fn, amp, h2=0.08)
        t += 0.11 + gap
    return t


def kakko_call(buf, t0, f1, f2, triple, amp):
    notes = [(f1, 0.09), (f1, 0.09), (f2, 0.3)] if triple else [(f1, 0.13), (f2, 0.32)]
    t = t0
    for f, d in notes:
        glide(buf, t, d, lambda u, f=f: f * (1 - 0.02 * u), amp,
              h2=0.05, h3=0.12, attack=0.008, release=0.05)
        t += d + 0.06
    return t


def s_piyo(r):
    fpk = 2200 + r() * 800
    gap = 0.035 + r() * 0.03
    main = 1 + int(r() * 2)
    buf = [0.0] * int(0.85 * SR)
    end = piyo_call(buf, 0.0, fpk, main, gap, 1.0)
    piyo_call(buf, end + 0.18, fpk * 0.97, 3 - main, gap, 0.45)
    return buf, 0.6


def s_kakko(r):
    f1 = 820 + r() * 320
    f2 = f1 / pick(r, [1.19, 1.26])
    triple = r() < 0.5
    buf = [0.0] * int(1.5 * SR)
    end = kakko_call(buf, 0.0, f1, f2, triple, 1.0)
    kakko_call(buf, end + 0.15, f1 * 0.98, f2 * 0.98, not triple, 0.4)
    return buf, 0.85


def s_crossing(r):
    return s_piyo(r) if r() < 0.5 else s_kakko(r)


STYLES = {
    "crossing": (s_crossing, "Japanese crossing: each session is either piyo or kakko"),
    "piyo": (s_piyo, "Japanese crossing, chick chirp: piyo / piyo-piyo"),
    "kakko": (s_kakko, "Japanese crossing, cuckoo: ka-kkoo / ka-ka-kkoo"),
    "glass": (s_glass, "Glass chime: two soft bell tones"),
    "marimba": (s_marimba, "Soft marimba: 2-3 wooden mallet notes"),
    "pluck": (s_pluck, "Kalimba pluck: two plucked-string notes"),
    "pad": (s_pad, "Warm pad: a slow swelling chord"),
    "bowl": (s_bowl, "Singing bowl: one long, gently beating tone"),
    "droplet": (s_droplet, "Water droplets: 2-3 rising bloops"),
    "musicbox": (s_musicbox, "Music box: a tiny high 3-note figure"),
    "softsine": (s_softsine, "Soft sine: two pure, very short tones"),
}


def render(style, session_id, gain):
    buf = STYLES[style][0](mulberry32(fnv1a(session_id)))
    trim = 1.0
    if isinstance(buf, tuple):
        buf, trim = buf
    gain *= trim
    peak = max(abs(x) for x in buf) or 1.0
    fade = int(0.03 * SR)
    n = len(buf)
    out = []
    for i, x in enumerate(buf):
        y = x / peak * gain
        if i >= n - fade:
            y *= (n - i) / fade
        out.append(y)
    return out


def write_wav(path, samples):
    tmp = f"{path}.{os.getpid()}.tmp"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(b"".join(
            int(max(-1.0, min(1.0, s)) * 32767).to_bytes(2, "little", signed=True)
            for s in samples))
    os.replace(tmp, path)


PLAYERS = (["pw-play"], ["paplay"], ["afplay"], ["aplay", "-q"])


def play(path):
    for cmd in PLAYERS:
        if shutil.which(cmd[0]):
            subprocess.run(cmd + [path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=10)
            return True
    return False


# ---------------------------------------------------------------- config / cli
def load_config():
    cfg = dict(DEFAULTS)
    try:
        with open(CONFIG) as f:
            cfg.update(json.load(f))
    except (OSError, ValueError):
        pass
    if os.environ.get("CLAUDE_CHIME_STYLE"):
        cfg["style"] = os.environ["CLAUDE_CHIME_STYLE"]
    if cfg["style"] not in STYLES:
        cfg["style"] = DEFAULTS["style"]
    try:
        cfg["gain"] = max(0.02, min(1.0, float(cfg["gain"])))
    except (TypeError, ValueError):
        cfg["gain"] = DEFAULTS["gain"]
    return cfg


def save_config(cfg):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG, "w") as f:
        json.dump({k: cfg[k] for k in DEFAULTS}, f, indent=2)
        f.write("\n")


def chime_path(style, session_id, gain):
    os.makedirs(CACHE, exist_ok=True)
    tag = f"{style}-{fnv1a(session_id):08x}-{int(gain * 1000)}-{VERSION}.wav"
    path = os.path.join(CACHE, tag)
    if not os.path.exists(path):
        write_wav(path, render(style, session_id, gain))
    return path


def _mute_file(session_id):
    safe = "".join(c for c in session_id if c.isalnum() or c in "-_")[:128]
    return os.path.join(MUTED, safe or f"{fnv1a(session_id):08x}")


def session_muted(session_id):
    return os.path.exists(_mute_file(session_id))


def set_session_muted(session_id, muted):
    path = _mute_file(session_id)
    if muted:
        os.makedirs(MUTED, exist_ok=True)
        open(path, "w").close()
    elif os.path.exists(path):
        os.remove(path)


def prune_mutes(max_age_days=30):
    try:
        import time
        cutoff = time.time() - max_age_days * 86400
        for name in os.listdir(MUTED):
            path = os.path.join(MUTED, name)
            if os.path.getmtime(path) < cutoff:
                os.remove(path)
    except OSError:
        pass


def status_text(cfg, session_id):
    lines = [f"style {cfg['style']}, gain {cfg['gain']}"]
    if not cfg["enabled"]:
        lines.append("chime is OFF for all sessions (/chime-on all to turn it back on)")
    elif session_id and session_muted(session_id):
        lines.append("chime is OFF for this session (/chime-on to unmute)")
    else:
        lines.append("chime is ON" + (" for this session" if session_id else ""))
    return "\n".join(lines)


def interactive_session():
    """True for a session a person is sitting at. `claude -p`, the Agent SDK and
    other headless runs set CLAUDE_CODE_SESSION_ATTENDED=0 and an sdk-*
    CLAUDE_CODE_ENTRYPOINT; those should stay silent. (Subagents never fire
    the Stop hook; they have SubagentStop.)"""
    if os.environ.get("CLAUDE_CHIME_ALWAYS") == "1":
        return True
    attended = os.environ.get("CLAUDE_CODE_SESSION_ATTENDED")
    if attended is not None:
        return attended == "1"
    entry = os.environ.get("CLAUDE_CODE_ENTRYPOINT")
    if entry is not None:
        return entry == "cli"
    return True


def run_hook(cfg):
    """Read the hook JSON, detach, and return at once so Claude is never blocked."""
    try:
        session_id = json.load(sys.stdin).get("session_id") or "unknown"
    except (ValueError, AttributeError):
        session_id = "unknown"
    if not cfg["enabled"] or session_muted(session_id) or not interactive_session():
        return 0
    if not hasattr(os, "fork"):  # Windows: no fork, play in the foreground (short)
        play_win(chime_path(cfg["style"], session_id, cfg["gain"]))
        return 0
    if os.fork() > 0:
        return 0
    os.setsid()
    devnull = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(devnull, fd)
    try:
        play(chime_path(cfg["style"], session_id, cfg["gain"]))
        prune_mutes()
    finally:
        os._exit(0)


def play_win(path):
    try:
        import winsound
        winsound.PlaySound(path, winsound.SND_FILENAME)
        return True
    except Exception:
        return False


def picker_path():
    for p in (os.path.join(HERE, "docs", "index.html"), os.path.join(HERE, "picker.html")):
        if os.path.exists(p):
            return p
    return None


def main(argv):
    cfg = load_config()
    ap = argparse.ArgumentParser(prog="chime", description="Per-session completion chime for Claude Code.")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("hook", help="Stop-hook entry point (reads hook JSON on stdin)")
    sub.add_parser("list", help="list styles")
    p_set = sub.add_parser("set", help="choose a style")
    p_set.add_argument("style", choices=list(STYLES))
    p_gain = sub.add_parser("gain", help="set loudness (0.02-1.0)")
    p_gain.add_argument("value", type=float)
    for name, verb in (("on", "unmute"), ("off", "mute")):
        p = sub.add_parser(name, help=f"{verb} every session, or one with --session")
        p.add_argument("--session", help=f"{verb} only this session id")
        p.add_argument("scope", nargs="?", choices=["all"], help=f"{verb} every session even if --session is given")
    p_status = sub.add_parser("status", help="show state (optionally set a style first)")
    p_status.add_argument("--session", help="session id to report on")
    p_status.add_argument("style", nargs="?", choices=list(STYLES))
    p_play = sub.add_parser("play", help="play a chime now")
    p_play.add_argument("-s", "--style", choices=list(STYLES))
    p_play.add_argument("--session", default="preview", help="session id to hash")
    sub.add_parser("picker", help="open the style picker in a browser")
    args = ap.parse_args(argv)

    if args.cmd == "hook":
        return run_hook(cfg)
    if args.cmd in (None, "list"):
        state = "on" if cfg["enabled"] else "off (muted)"
        print(f"chime is {state}, gain {cfg['gain']}, config {CONFIG}")
        for name, (_, desc) in STYLES.items():
            print(f" {'*' if name == cfg['style'] else ' '} {name:9} {desc}")
        return 0
    if args.cmd == "set":
        cfg["style"] = args.style
    elif args.cmd == "gain":
        cfg["gain"] = max(0.02, min(1.0, args.value))
    elif args.cmd in ("on", "off"):
        if args.session and args.scope != "all":
            set_session_muted(args.session, args.cmd == "off")
            if args.cmd == "off":
                print("Chime muted for this session. /chime-on turns it back on.")
            else:
                print("Chime on for this session." + (
                    "" if cfg["enabled"] else " It is still off for all sessions: /chime-on all."))
            return 0
        cfg["enabled"] = args.cmd == "on"
        if args.cmd == "on" and args.session:
            set_session_muted(args.session, False)
        save_config(cfg)
        print("Chime " + ("on" if cfg["enabled"] else "muted") + " for all sessions.")
        return 0
    elif args.cmd == "status":
        if args.style:
            cfg["style"] = args.style
            save_config(cfg)
        print(status_text(cfg, args.session))
        return 0
    elif args.cmd == "play":
        path = chime_path(args.style or cfg["style"], args.session, cfg["gain"])
        if not (play(path) if hasattr(os, "fork") else play_win(path)):
            print(f"no audio player found (tried {', '.join(c[0] for c in PLAYERS)}); wav at {path}",
                  file=sys.stderr)
            return 1
        return 0
    elif args.cmd == "picker":
        import webbrowser
        page = picker_path()
        if not page:
            print("picker page not found next to chime.py", file=sys.stderr)
            return 1
        webbrowser.open("file://" + page)
        print(page)
        return 0
    save_config(cfg)
    print(f"style {cfg['style']}, gain {cfg['gain']}, {'on' if cfg['enabled'] else 'off'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
