"""Writes preview.html: the README as GitHub would show it, with a dark/light switch."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
import re
readme = re.sub(r"https://raw\.githubusercontent\.com/[^/]+/[^/]+/main/(assets/[^?\"]+\?v=\w+)", r"\1", (ROOT / "README.md").read_text(encoding="utf-8"))
html = f"""<!doctype html><meta charset="utf-8"><title>Profile preview</title>
<style>
body{{margin:0;font-family:system-ui;transition:background .3s}}
body.dark{{background:#0d1117;color:#e6edf3}} body.light{{background:#fff;color:#1f2328}}
.bar{{position:sticky;top:0;padding:10px;text-align:center;background:inherit;z-index:2}}
button{{font:600 14px system-ui;padding:6px 16px;border-radius:6px;border:1px solid #888;cursor:pointer;margin:0 4px}}
.box{{max-width:860px;margin:16px auto 60px;padding:24px;border:1px solid #30363d;border-radius:6px}}
.light .box{{border-color:#d0d7de}} img{{max-width:100%}} a{{text-decoration:none}}
</style>
<body class="dark"><div class="bar"><button onclick="setMode('dark')">Dark</button><button onclick="setMode('light')">Light</button></div>
<div class="box">{readme}</div>
<script>
const imgs=[...document.querySelectorAll('picture')].map(p=>{{const i=p.querySelector('img');
 const d=p.querySelector('source[media*=dark]').srcset,l=p.querySelector('source[media*=light]').srcset;
 p.querySelectorAll('source').forEach(s=>s.remove());return {{i,d,l}}}});
function setMode(m){{document.body.className=m;imgs.forEach(o=>o.i.src=m=='dark'?o.d:o.l)}}
setMode(location.hash=='#light'?'light':'dark');
</script>"""
(ROOT / f"preview-{sys.argv[1]}.html" if len(sys.argv) > 1 else ROOT / "preview.html").write_text(html, encoding="utf-8")
print("preview.html written")
