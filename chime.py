#!/usr/bin/env python3
"""dingdone: a gentle sound when your AI coding agent finishes a turn.

Works with Claude Code, Codex, Gemini CLI, Cursor, OpenCode, and anything else
that can run a command when it is done. Every session gets its own chime: the
session id is hashed, and the hash picks the key, notes and timbre, so you can
tell sessions apart by ear.

    dingdone setup [AGENT ...]       wire up hooks (default: every agent found)
    dingdone remove [AGENT ...]      undo setup
    dingdone hook [--agent NAME]     hook entry point (reads the agent's hook JSON)
    dingdone ping [--session ID]     chime now, for tools without hooks
    dingdone attention [on|off]      the "needs you" sound (questions, permission prompts)
    dingdone list                    styles and current settings
    dingdone set STYLE [--agent A]   choose a style (optionally per agent)
    dingdone volume [0-100|up|down]  show or change loudness
    dingdone off | on [--session ID] [all]   mute / unmute
    dingdone play [-s STYLE] [--session ID]  hear a chime now
    dingdone audition STYLE          play four random sessions of a style
    dingdone picker                  open the style picker in a browser

Config:        $XDG_CONFIG_HOME/dingdone/config.json (~/.config/...)
Custom styles: $XDG_CONFIG_HOME/dingdone/styles/*.py (see docs/CUSTOM_STYLES.md)
Cache:         $XDG_CACHE_HOME/dingdone/ (rendered WAVs)

Only the Python standard library is used. The built-in synthesis is mirrored 1:1
in docs/index.html (same hash, PRNG and draw order); tests/parity.py checks it.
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
CONFIG_DIR = os.path.join(_XDG_CONFIG, "dingdone")
CONFIG = os.path.join(CONFIG_DIR, "config.json")
STYLE_DIR = os.path.join(CONFIG_DIR, "styles")
MUTED = os.path.join(CONFIG_DIR, "muted-sessions")
CACHE = os.path.join(_XDG_CACHE, "dingdone")
SR = 48000
VERSION = "v1"  # bump when built-in synthesis changes; invalidates cached WAVs
M32 = 0xFFFFFFFF
TAU = 2 * math.pi
DEFAULTS = {"style": "glass", "gain": 0.35, "enabled": True, "attention": True, "agents": {}}
AGENTS = ("claude", "codex", "gemini", "cursor", "opencode")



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


def attention_variant(buf):
    """The "needs you" sound: the session's own chime, a fourth higher, played
    twice (ding-ding). Same identity as the session's chime, clearly different
    from "finished"."""
    ratio = 2 ** (5 / 12)
    n = int(len(buf) / ratio)
    up = []
    for i in range(n):
        x = i * ratio
        j = int(x)
        a = buf[j]
        b = buf[j + 1] if j + 1 < len(buf) else 0.0
        up.append(a + (b - a) * (x - j))
    off = int(0.2 * SR)
    out = [0.0] * (n + off)
    for i, v in enumerate(up):
        out[i] += v
        out[i + off] += 0.75 * v
    want = max(abs(x) for x in buf) or 1.0
    got = max(abs(x) for x in out) or 1.0
    return [v * want / got for v in out]




BUILTIN_STYLES = frozenset(STYLES)


# ---------------------------------------------------------------- custom styles
def load_custom_styles(verbose=False):
    """Load ~/.config/dingdone/styles/*.py. Each file defines
    render(r) -> list of floats at SR (or (list, trim)) and may set DESCRIPTION.
    The building blocks below are pre-imported into each file's namespace."""
    try:
        names = sorted(f for f in os.listdir(STYLE_DIR) if f.endswith(".py"))
    except OSError:
        return
    helpers = {"SR": SR, "TAU": TAU, "math": math, "pick": pick, "mtof": mtof, "scale": scale,
               "step_from": step_from, "tone": tone, "glide": glide, "ks_pluck": ks_pluck,
               "zeros": lambda sec: [0.0] * int(sec * SR), "PENT": PENT}
    for fname in names:
        name = fname[:-3]
        path = os.path.join(STYLE_DIR, fname)
        ns = dict(helpers, __file__=path, __name__=f"chime_style_{name}")
        try:
            with open(path) as f:
                exec(compile(f.read(), path, "exec"), ns)
            fn = ns["render"]
        except Exception as e:  # a broken custom style must never break the hook
            if verbose:
                print(f"custom style {fname}: {type(e).__name__}: {e}", file=sys.stderr)
            continue
        STYLES[name] = (fn, "(custom) " + str(ns.get("DESCRIPTION", "your own style")))
        CUSTOM_MTIME[name] = int(os.path.getmtime(path))


CUSTOM_MTIME = {}


# ---------------------------------------------------------------- audio out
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
_EXTRA_PATH = "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin"


def _audio_env():
    # Some agents run hooks with a stripped environment; the desktop audio
    # server is found through XDG_RUNTIME_DIR on Linux.
    env = dict(os.environ)
    env["PATH"] = env.get("PATH", "") + os.pathsep + _EXTRA_PATH
    if sys.platform.startswith("linux") and not env.get("XDG_RUNTIME_DIR"):
        run = f"/run/user/{os.getuid()}"
        if os.path.isdir(run):
            env["XDG_RUNTIME_DIR"] = run
    return env


def play(path):
    if not hasattr(os, "fork"):
        try:
            import winsound
            winsound.PlaySound(path, winsound.SND_FILENAME)
            return True
        except Exception:
            return False
    env = _audio_env()
    for cmd in PLAYERS:
        exe = shutil.which(cmd[0], path=env["PATH"])
        if exe:
            subprocess.run([exe] + cmd[1:] + [path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=10, env=env)
            return True
    return False


# ---------------------------------------------------------------- config
def load_config():
    cfg = json.loads(json.dumps(DEFAULTS))
    try:
        with open(CONFIG) as f:
            cfg.update(json.load(f))
    except (OSError, ValueError):
        pass
    env_style = os.environ.get("DINGDONE_STYLE")
    if env_style:
        cfg["style"] = env_style
    if cfg["style"] not in STYLES:
        cfg["style"] = DEFAULTS["style"]
    try:
        cfg["gain"] = max(0.0, min(1.0, float(cfg["gain"])))
    except (TypeError, ValueError):
        cfg["gain"] = DEFAULTS["gain"]
    if not isinstance(cfg.get("agents"), dict):
        cfg["agents"] = {}
    return cfg


def save_config(cfg):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    out = {k: cfg[k] for k in DEFAULTS}
    if not out["agents"]:
        del out["agents"]
    with open(CONFIG, "w") as f:
        json.dump(out, f, indent=2)
        f.write("\n")


def style_for(cfg, agent):
    s = cfg["agents"].get(agent or "")
    return s if s in STYLES else cfg["style"]


def chime_path(style, session_id, gain, attention=False):
    """Rendered WAV for this style+session, cached. A custom style that fails to
    render falls back to the default style rather than staying silent."""
    try:
        return _chime_path(style, session_id, gain, attention)
    except Exception:
        if style in BUILTIN_STYLES:
            raise
        return _chime_path(DEFAULTS["style"], session_id, gain, attention)


def _chime_path(style, session_id, gain, attention):
    os.makedirs(CACHE, exist_ok=True)
    ver = f"c{CUSTOM_MTIME[style]}" if style in CUSTOM_MTIME else VERSION
    kind = "-attn" if attention else ""
    tag = f"{style}{kind}-{fnv1a(session_id):08x}-{int(gain * 1000)}-{ver}.wav"
    path = os.path.join(CACHE, tag)
    if not os.path.exists(path):
        samples = render(style, session_id, gain)
        write_wav(path, attention_variant(samples) if attention else samples)
    return path


# ---------------------------------------------------------------- muting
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


def volume_pct(cfg):
    return int(round(cfg["gain"] * 100))


def status_text(cfg, session_id):
    lines = [f"style {cfg['style']}, volume {volume_pct(cfg)}%, "
             f"needs-you sound {'on' if cfg['attention'] else 'off'}"]
    if not cfg["enabled"]:
        lines.append("chime is OFF for all sessions (/chime-on all to turn it back on)")
    elif session_id and session_muted(session_id):
        lines.append("chime is OFF for this session (/chime-on to unmute)")
    else:
        lines.append("chime is ON" + (" for this session" if session_id else ""))
    return "\n".join(lines)


# ---------------------------------------------------------------- firing
def interactive_session(agent):
    """Only chime for sessions a person is attending. For Claude Code, `claude -p`,
    the Agent SDK and other headless runs set CLAUDE_CODE_SESSION_ATTENDED=0 and
    an sdk-* CLAUDE_CODE_ENTRYPOINT. (Subagents never fire Stop.)"""
    if os.environ.get("DINGDONE_ALWAYS") == "1" or agent != "claude":
        return True
    attended = os.environ.get("CLAUDE_CODE_SESSION_ATTENDED")
    if attended is not None:
        return attended == "1"
    entry = os.environ.get("CLAUDE_CODE_ENTRYPOINT")
    if entry is not None:
        return entry == "cli"
    return True


SESSION_KEYS = ("session_id", "conversation_id", "thread-id", "thread_id", "sessionID", "sessionId")


def session_from(payload):
    if isinstance(payload, dict):
        for k in SESSION_KEYS:
            if payload.get(k):
                return str(payload[k])
    for k in ("CLAUDE_CODE_SESSION_ID", "GEMINI_SESSION_ID", "CODEX_THREAD_ID"):
        if os.environ.get(k):
            return os.environ[k]
    return None


def fallback_session():
    """For `ping` with no id: one chime per terminal."""
    for k in ("TERM_SESSION_ID", "WT_SESSION", "TMUX_PANE", "WINDOWID"):
        if os.environ.get(k):
            return os.environ[k]
    for fd in (0, 1, 2):
        try:
            return os.ttyname(fd)
        except OSError:
            continue
    return "default"


def fire(cfg, session_id, agent, detach=True, attention=False):
    if not cfg["enabled"] or session_muted(session_id) or not interactive_session(agent):
        return 0
    if attention and (not cfg["attention"] or _recently_alerted(session_id)):
        return 0
    style = style_for(cfg, agent)
    if not detach or not hasattr(os, "fork"):
        play(chime_path(style, session_id, cfg["gain"], attention))
        return 0
    if os.fork() > 0:  # return at once; never keep the agent waiting
        return 0
    os.setsid()
    devnull = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(devnull, fd)
    try:
        play(chime_path(style, session_id, cfg["gain"], attention))
        prune_mutes()
    finally:
        os._exit(0)


def _recently_alerted(session_id, window=15.0):
    """One "needs you" sound per wait: a question can raise both the tool hook and
    the permission notification, seconds apart."""
    import time
    os.makedirs(CACHE, exist_ok=True)
    stamp = os.path.join(CACHE, "attn-" + os.path.basename(_mute_file(session_id)))
    try:
        if time.time() - os.path.getmtime(stamp) < window:
            return True
    except OSError:
        pass
    open(stamp, "w").close()
    return False


def run_hook(cfg, agent, kind="done"):
    payload = {}
    if not sys.stdin.isatty():
        try:
            payload = json.loads(sys.stdin.read() or "{}")
        except ValueError:
            payload = {}
    if agent == "cursor" and isinstance(payload, dict) and payload.get("status") == "aborted":
        return 0  # you pressed stop, so you are already looking
    return fire(cfg, session_from(payload) or "unknown", agent, attention=kind == "attention")


# ---------------------------------------------------------------- agent setup
MARK = "dingdone"
OPENCODE_PLUGIN = """// dingdone for OpenCode: a chime when a session finishes a turn (session.idle),
// and the "needs you" variant when it waits on you (permission or question).
// Installed by `dingdone setup opencode`; remove with `dingdone remove opencode`.
import { spawn } from "node:child_process";

const SCRIPT = %s;
const NEEDS_YOU = new Set(["permission.asked", "permission.updated", "question.asked"]);

function ding(id, kind) {
  try {
    spawn("python3", [SCRIPT, "ping", "--agent", "opencode", "--kind", kind, "--session", String(id ?? "opencode")],
          { detached: true, stdio: "ignore" }).unref();
  } catch {}
}

export const Dingdone = async () => ({
  event: async ({ event }) => {
    const p = event?.properties ?? {};
    const id = p.sessionID ?? p.info?.sessionID ?? p.session_id;
    if (event?.type === "session.idle") ding(id, "done");
    else if (NEEDS_YOU.has(event?.type)) ding(id, "attention");
  },
});
"""


def _home(*p):
    return os.path.join(os.path.expanduser("~"), *p)


def agent_paths():
    claude = os.environ.get("CLAUDE_CONFIG_DIR") or _home(".claude")
    codex = os.environ.get("CODEX_HOME") or _home(".codex")
    return {
        "claude": os.path.join(claude, "settings.json"),
        "codex": os.path.join(codex, "hooks.json"),
        "gemini": _home(".gemini", "settings.json"),
        "cursor": _home(".cursor", "hooks.json"),
        "opencode": os.path.join(_XDG_CONFIG, "opencode", "plugins", "dingdone.js"),
    }


def detect_agents():
    found = []
    paths = agent_paths()
    for a in AGENTS:
        cfg_dir = os.path.dirname(paths[a])
        if a == "opencode":
            cfg_dir = os.path.dirname(cfg_dir)
        bins = {"cursor": ("cursor", "cursor-agent")}.get(a, (a,))
        if os.path.isdir(cfg_dir) or any(shutil.which(b) for b in bins):
            found.append(a)
    return found


def _edit_json(path, mutate):
    data = {}
    if os.path.exists(path):
        try:
            with open(path) as f:
                data = json.load(f)
        except ValueError as e:
            return f"skipped: {path} is not plain JSON ({e}); edit it by hand"
    before = json.dumps(data, sort_keys=True)
    msg = mutate(data)
    if json.dumps(data, sort_keys=True) == before:
        return msg or "unchanged"
    if os.path.exists(path):
        shutil.copy2(path, path + ".bak-dingdone")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    return msg or "updated"


def _ours(entry):
    """True if a hook entry (any agent's shape) was added by dingdone, from any
    install path."""
    if not isinstance(entry, dict):
        return False
    if entry.get("name") == MARK or 'chime.py" hook' in str(entry.get("command", "")):
        return True
    return any(_ours(h) for h in entry.get("hooks", []) if isinstance(h, dict))


def _set_event(data, event, entry, key="hooks"):
    hooks = data.setdefault(key, {})
    kept = [e for e in hooks.get(event, []) if not _ours(e)]
    if entry is not None:
        kept.append(entry)
    if kept:
        hooks[event] = kept
    else:
        hooks.pop(event, None)


def _command(agent, kind="done"):
    extra = " --kind attention" if kind == "attention" else ""
    return f'python3 "{os.path.abspath(__file__)}" hook --agent {agent}{extra}'


# Per agent: (event, matcher, kind). "done" = finished its turn; "attention" =
# waiting on you mid-task (a question, a plan to approve, a permission prompt).
#  Claude Code: questions/plan approval fire at once (PreToolUse); permission and
#    MCP prompts fire after ~6 s without typing (Notification, Claude Code's own
#    "you seem away" timer).
#  Codex: PermissionRequest fires when it asks for approval; request_user_input
#    is its question tool.
#  Gemini CLI: Notification (ToolPermission); ask_user / exit_plan_mode tools.
#  Cursor: has no hook for "waiting on you" (and its preToolUse treats empty
#    output as a block), so only "done".
HOOK_EVENTS = {
    "claude": (("Stop", None, "done"),
               ("PreToolUse", "AskUserQuestion|ExitPlanMode", "attention"),
               ("Notification", "permission_prompt|elicitation_dialog|elicitation_url_dialog", "attention")),
    "codex": (("Stop", None, "done"),
              ("PermissionRequest", None, "attention"),
              ("PreToolUse", "^request_user_input$", "attention")),
    "gemini": (("AfterAgent", "*", "done"),
               ("Notification", "*", "attention"),
               ("BeforeTool", "^(ask_user|exit_plan_mode)$", "attention")),
}


def _hook_entry(agent, matcher, kind):
    h = {"type": "command", "command": _command(agent, kind), "timeout": 5}
    if agent == "gemini":
        h = {"name": MARK, "type": "command", "command": _command(agent, kind), "timeout": 5000}  # ms
    entry = {"hooks": [h]}
    return {"matcher": matcher, **entry} if matcher else entry


def setup_agent(agent, install):
    path = agent_paths()[agent]
    if agent in HOOK_EVENTS:
        def mutate(d):
            plugin = agent == "claude" and any(
                k.split("@")[0] == MARK and v
                for k, v in d.get("enabledPlugins", {}).items())
            for event, matcher, kind in HOOK_EVENTS[agent]:
                _set_event(d, event, _hook_entry(agent, matcher, kind) if install and not plugin else None)
            if not d.get("hooks"):
                d.pop("hooks", None)
            if install and plugin:
                return "plugin already installed; using that"
        msg = _edit_json(path, mutate)
        if agent == "claude":
            msg += "; " + _claude_commands(os.path.dirname(path), install and "plugin" not in msg)
        if agent == "codex" and install:
            msg += "; trust the hooks once in Codex with /hooks"
        return msg
    if agent == "cursor":
        def mutate(d):
            d.setdefault("version", 1)
            _set_event(d, "stop", {"command": _command(agent), "timeout": 5} if install else None)
        return _edit_json(path, mutate) + ('; "needs you" is not available in Cursor' if install else "")
    if agent == "opencode":
        plugdir = os.path.dirname(path)
        if install:
            os.makedirs(plugdir, exist_ok=True)
            with open(path, "w") as f:
                f.write(OPENCODE_PLUGIN % json.dumps(os.path.abspath(__file__)))
            return "plugin written"
        if os.path.exists(path):
            os.remove(path)
            return "plugin removed"
        return "unchanged"
    raise ValueError(agent)


def _claude_commands(claude_dir, install):
    src = os.path.join(HERE, "commands")
    dest = os.path.join(claude_dir, "commands")
    names = sorted(f for f in os.listdir(src) if f.endswith(".md")) if os.path.isdir(src) else []
    if install and names:
        os.makedirs(dest, exist_ok=True)
        for n in names:
            with open(os.path.join(src, n)) as f:
                body = f.read().replace("${CLAUDE_PLUGIN_ROOT}/chime.py", os.path.abspath(__file__))
            with open(os.path.join(dest, n), "w") as f:
                f.write(body)
        return "slash commands installed"
    removed = 0
    for n in ("chime.md", "chime-on.md", "chime-off.md", "chime-volume.md"):
        p = os.path.join(dest, n)
        try:
            with open(p) as f:
                if "chime.py" in f.read():
                    os.remove(p)
                    removed += 1
        except OSError:
            pass
    return f"{removed} slash commands removed" if removed else "no slash commands"


# ---------------------------------------------------------------- cli
def picker_path():
    for p in (os.path.join(HERE, "docs", "index.html"), os.path.join(HERE, "picker.html")):
        if os.path.exists(p):
            return p
    return None


def parse_volume(value, cfg):
    v = value.strip().lower().rstrip("%")
    cur = volume_pct(cfg)
    if v in ("up", "+", "louder"):
        pct = cur + 10
    elif v in ("down", "-", "quieter", "softer"):
        pct = cur - 10
    else:
        pct = float(v)
        if 0 < pct <= 1 and "." in v:  # 0.35 style gain
            pct *= 100
    return max(0.0, min(100.0, pct)) / 100


def main(argv=None):
    if argv is None:  # console-script entry point (pip / pipx install)
        argv = sys.argv[1:]
    load_custom_styles(verbose=argv[:1] in ([], ["list"], ["play"], ["audition"]))
    cfg = load_config()
    styles = list(STYLES)
    ap = argparse.ArgumentParser(prog="dingdone",
                                 description="Per-session completion chime for AI coding agents.")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("hook", help="hook entry point (reads hook JSON on stdin)")
    p.add_argument("--agent", default="claude", choices=AGENTS)
    p.add_argument("--kind", default="done", choices=["done", "attention"],
                   help='"attention" plays the "needs you" variant')
    p = sub.add_parser("attention", help='turn the "needs you" sound on or off')
    p.add_argument("state", nargs="?", choices=["on", "off"])
    p = sub.add_parser("ping", help="chime now, detached (for tools without hooks)")
    p.add_argument("--agent", default="other")
    p.add_argument("--session", help="session id (default: this terminal)")
    p.add_argument("--kind", default="done", choices=["done", "attention"])
    for name in ("setup", "remove"):
        p = sub.add_parser(name, help=f"{name} hooks for agents (default: all detected)")
        p.add_argument("agents", nargs="*", choices=list(AGENTS) + ["all"], metavar="AGENT")
    sub.add_parser("list", help="list styles")
    p = sub.add_parser("set", help="choose a style")
    p.add_argument("style", choices=styles)
    p.add_argument("--agent", choices=AGENTS, help="only for this agent")
    p = sub.add_parser("volume", help="show or set volume: 0-100, up, down")
    p.add_argument("value", nargs="?")
    p = sub.add_parser("gain", help=argparse.SUPPRESS)
    p.add_argument("value")
    for name, verb in (("on", "unmute"), ("off", "mute")):
        p = sub.add_parser(name, help=f"{verb} every session, or one with --session")
        p.add_argument("--session", help=f"{verb} only this session id")
        p.add_argument("scope", nargs="?", choices=["all"], help=f"{verb} every session even with --session")
    p = sub.add_parser("status", help="show state (optionally set a style first)")
    p.add_argument("--session")
    p.add_argument("style", nargs="?", choices=styles)
    p = sub.add_parser("play", help="play a chime now")
    p.add_argument("-s", "--style", choices=styles)
    p.add_argument("--attention", action="store_true", help='play the "needs you" variant')
    p.add_argument("--session", default="preview")
    p = sub.add_parser("audition", help="play four random sessions of a style")
    p.add_argument("style", nargs="?", choices=styles)
    sub.add_parser("picker", help="open the style picker in a browser")
    args = ap.parse_args(argv)

    if args.cmd == "hook":
        return run_hook(cfg, args.agent, args.kind)
    if args.cmd == "attention":
        if args.state:
            cfg["attention"] = args.state == "on"
            save_config(cfg)
        print('"needs you" sound is ' + ("on" if cfg["attention"] else "off"))
        return 0
    if args.cmd == "ping":
        return fire(cfg, args.session or fallback_session(), args.agent, attention=args.kind == "attention")
    if args.cmd in ("setup", "remove"):
        targets = list(AGENTS) if "all" in args.agents else (args.agents or detect_agents())
        if not targets:
            print("no supported agents found; name one: " + ", ".join(AGENTS))
            return 1
        for a in targets:
            print(f"  {a:9} {setup_agent(a, args.cmd == 'setup')}")
        return 0
    if args.cmd in (None, "list"):
        state = "on" if cfg["enabled"] else "off (muted)"
        print(f"chime is {state}, volume {volume_pct(cfg)}%, config {CONFIG}")
        for agent, s in cfg["agents"].items():
            print(f"  {agent} uses {s}")
        for name, (_, desc) in STYLES.items():
            print(f" {'*' if name == cfg['style'] else ' '} {name:9} {desc}")
        return 0
    if args.cmd == "set":
        if args.agent:
            cfg["agents"][args.agent] = args.style
        else:
            cfg["style"] = args.style
    elif args.cmd in ("volume", "gain"):
        if args.value is None:
            print(f"volume {volume_pct(cfg)}%")
            return 0
        try:
            cfg["gain"] = parse_volume(args.value, cfg) if args.cmd == "volume" else float(args.value)
        except ValueError:
            print("volume takes a number from 0 to 100, or up / down", file=sys.stderr)
            return 1
        save_config(cfg)
        print(f"Chime volume {volume_pct(cfg)}%." + (" (0% is silent)" if cfg["gain"] == 0 else ""))
        return 0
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
        if not play(chime_path(args.style or cfg["style"], args.session, cfg["gain"], args.attention)):
            print(f"no audio player found (tried {', '.join(c[0] for c in PLAYERS)})", file=sys.stderr)
            return 1
        return 0
    elif args.cmd == "audition":
        import random
        import time
        style = args.style or cfg["style"]
        for _ in range(4):
            sid = "%08x" % random.getrandbits(32)
            print(f"{style} / session {sid}")
            play(chime_path(style, sid, cfg["gain"]))
            time.sleep(0.4)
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
    print(f"style {cfg['style']}, volume {volume_pct(cfg)}%, {'on' if cfg['enabled'] else 'off'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
