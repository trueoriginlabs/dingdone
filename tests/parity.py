#!/usr/bin/env python3
"""Check that docs/index.html (JS) and chime.py render identical samples.
Needs node. Run: python3 tests/parity.py"""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import chime  # noqa: E402

IDS = ["abc-123", "5f0c2a9e-1d2b-4c3e-9f00-aa11bb22cc33", "x", "ünïcode-ｓｅｓｓｉｏｎ"]
html = open(os.path.join(ROOT, "docs", "index.html"), encoding="utf-8").read()
js = re.search(r"<script>(.*)</script>", html, re.S).group(1)
with tempfile.TemporaryDirectory() as tmp:
    with open(os.path.join(tmp, "chime.js"), "w", encoding="utf-8") as f:
        f.write(js)
    driver = ("const {render,STYLES}=require('./chime.js');const ids=%s;const o={};"
              "for(const s of Object.keys(STYLES))for(const i of ids)o[s+'|'+i]=Array.from(render(s,i,0.35));"
              "process.stdout.write(JSON.stringify(o));") % json.dumps(IDS)
    out = subprocess.run(["node", "-e", driver], cwd=tmp, capture_output=True, text=True, check=True).stdout
js_renders = json.loads(out)
assert set(s for s in (k.split("|")[0] for k in js_renders)) == set(chime.STYLES), "style lists differ"
worst = 0.0
for key, samples in js_renders.items():
    style, sid = key.split("|", 1)
    py = chime.render(style, sid, 0.35)
    assert len(py) == len(samples), f"{key}: length {len(py)} vs {len(samples)}"
    worst = max(worst, max(abs(a - b) for a, b in zip(py, samples)))
print(f"{len(js_renders)} renders compared, max abs diff {worst:.2e}")
sys.exit(0 if worst < 1e-6 else 1)
