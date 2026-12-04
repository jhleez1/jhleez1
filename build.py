#!/usr/bin/env python3
"""Builds every image on the jhleez1 GitHub profile, plus README.md and the workflow.

    python build.py                   build with the theme set in CONFIG
    python build.py --theme amber     build with another theme (neon, amber, matrix, synthwave)
    python build.py --offline         skip the GitHub API and reuse stats.json

Each image is drawn twice, once for GitHub's dark mode and once for light mode,
and the README shows whichever one matches the viewer's GitHub theme.
"""
import argparse
import datetime as dt
import json
import math
import os
import random
import subprocess
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"

# --------------------------------------------------------------------------
# Content. Edit this, then run the script.
# --------------------------------------------------------------------------
CONFIG = {
    "login": "jhleez1",
    "name": "JIHAN LEE",
    "theme": "neon",
    "site": "https://jhleez1.github.io",
    "since": 2023,
    "roles": [
        "Maths & Computer Science student",
        "PLC programmer · Structured Text & STEP 7",
        "Olympiad problem writer",
        "Python & Django developer",
        "Builder of simulators",
        "Algorithms & problem solving",
    ],
    "about": [
        ("Role", "Maths & Computer Science student, UK"),
        ("Mission", "Algorithms, maths and the machines they run on"),
        ("Languages", "Python · JavaScript · TypeScript · C · Structured Text"),
        ("Automation", "B&R Automation Studio · Siemens STEP 7 / STEP 5"),
        ("Shipped", "Lemma: 69 olympiad problems + a judge that marks code"),
        ("Building", "A conveyor sorting station in B&R Automation Studio"),
        ("Learning", "Siemens TIA Portal and OPC UA"),
        ("Reading", "Programmable Logic Controllers (Petruzella)"),
        ("Speaks", "English · 한국어"),
    ],
    "stack": [
        ("LANGUAGES", ["Python", "JavaScript", "TypeScript", "C", "Structured Text",
                       "STEP 7 STL", "HTML & CSS", "LaTeX"]),
        ("AUTOMATION", ["B&R Automation Studio", "Siemens STEP 7", "Siemens STEP 5",
                        "Ladder logic", "VNC & Watch debugging", "Siemens TIA Portal*", "OPC UA*"]),
        ("WEB & 3D", ["Django", "Three.js", "GSAP", "GLSL shaders", "Canvas", "Electron"]),
        ("SYSTEMS", ["Git & GitHub", "WebAssembly (wasmtime)", "State machines",
                     "Backtracking", "Parsers & linters"]),
    ],
    # Only projects that exist. "repo": None means the repository is private.
    "projects": [
        {"title": "Lemma", "tag": "PLATFORM", "repo": None, "link": "/projects.html",
         "desc": "Olympiad practice site for BIO, Perse, BMO and BPhO. 69 original problems, "
                 "a wasmtime-sandboxed judge that marks Python against hidden tests, and teacher marking.",
         "stack": ["Python", "Django", "WebAssembly"]},
        {"title": "PLC Sudoku Solver", "tag": "AUTOMATION",
         "repo": "Structured-Text-ST-language-PLC-Sudoku-Solver",
         "desc": "Backtracking Sudoku solver running on a B&R PLC. PLCs have no recursion, "
                 "so it keeps its own stack of board states. Watch it solve live over VNC.",
         "stack": ["Structured Text", "B&R"]},
        {"title": "ECHO", "tag": "WEB / 3D", "repo": None, "link": "/projects.html",
         "desc": "Cinematic 3D landing page for a fictional headphone brand, "
                 "built with Three.js, GSAP, Lenis and custom GLSL shaders.",
         "stack": ["TypeScript", "Three.js", "GLSL"]},
        {"title": "st-tidy", "tag": "TOOLING", "repo": "st-tidy",
         "desc": "Formatter and linter for IEC 61131-3 Structured Text, "
                 "for B&R, CODESYS and TwinCAT projects.",
         "stack": ["Python", "Parsing", "IEC 61131-3"]},
        {"title": "conveyor-sorter", "tag": "AUTOMATION", "repo": "conveyor-sorter",
         "desc": "Colour-sorting conveyor written in B&R Structured Text, "
                 "with a browser simulator to drive it.",
         "stack": ["Structured Text", "JavaScript"]},
        {"title": "traffic-light-controller", "tag": "AUTOMATION", "repo": "traffic-light-controller",
         "desc": "Siemens STEP 7 STL traffic lights, running on an S7 emulator in the browser.",
         "stack": ["STEP 7 STL", "JavaScript"]},
        {"title": "Space-Sim", "tag": "SIMULATION", "repo": "Space-Sim",
         "desc": "Explore planets and stars and watch their orbits play out in the browser.",
         "stack": ["JavaScript", "Canvas"]},
        {"title": "revise", "tag": "APP", "repo": "revise",
         "desc": "Offline flashcards with spaced repetition and a focus timer.",
         "stack": ["JavaScript", "Offline-first"]},
    ],
    # GitHub reads B&R files as other languages. They are all Structured Text.
    "language_names": {"Smalltalk": "Structured Text", "Standard ML": "Structured Text",
                       "xBase": "Structured Text"},
}

THEMES = {
    "neon": {
        "dark": dict(bg="#05070d", bg2="#0a1020", panel="#0b1222", line="#1b2a46", grid="#0e1830",
                     text="#e6f1ff", dim="#7f92b8", a1="#00e5ff", a2="#ff2bd6", a3="#8b5cff",
                     ok="#39ff88", warn="#ffb020", err="#ff4d6d"),
        "light": dict(bg="#f7f9fd", bg2="#eef2fa", panel="#ffffff", line="#d3dbeb", grid="#e7ecf5",
                      text="#0d1526", dim="#56688c", a1="#0284c7", a2="#c026d3", a3="#6d28d9",
                      ok="#059669", warn="#d97706", err="#e11d48"),
    },
    "amber": {
        "dark": dict(bg="#0a0806", bg2="#120e09", panel="#15100a", line="#3a2a14", grid="#1c150c",
                     text="#ffeccc", dim="#b0916a", a1="#ffb000", a2="#ff5f1f", a3="#ffd76a",
                     ok="#9be564", warn="#ffcc33", err="#ff4f3d"),
        "light": dict(bg="#fdfaf4", bg2="#f6efe2", panel="#ffffff", line="#e6d6bb", grid="#f1e7d6",
                      text="#2a1a05", dim="#7d6340", a1="#c77700", a2="#d9480f", a3="#a16207",
                      ok="#3f8f1c", warn="#b45309", err="#c2410c"),
    },
    "matrix": {
        "dark": dict(bg="#030806", bg2="#06100b", panel="#07140d", line="#123a24", grid="#0a1d13",
                     text="#d9ffe9", dim="#6fa88a", a1="#00ff9c", a2="#00d1ff", a3="#b6ff3b",
                     ok="#00ff9c", warn="#e5ff3b", err="#ff5d73"),
        "light": dict(bg="#f5fbf7", bg2="#e9f5ee", panel="#ffffff", line="#cfe6d8", grid="#e2f0e8",
                      text="#06210f", dim="#4c7a60", a1="#059669", a2="#0891b2", a3="#4d7c0f",
                      ok="#059669", warn="#a16207", err="#be123c"),
    },
    "synthwave": {
        "dark": dict(bg="#0d0221", bg2="#140433", panel="#170a3a", line="#3b1f6e", grid="#1f0b4a",
                     text="#fbe9ff", dim="#a98bd1", a1="#ff3cac", a2="#2de2e6", a3="#f9c80e",
                     ok="#2de2e6", warn="#f9c80e", err="#ff3864"),
        "light": dict(bg="#fdf6ff", bg2="#f5e8fc", panel="#ffffff", line="#e5cff2", grid="#f1e2f8",
                      text="#24063d", dim="#7a5a99", a1="#c2187a", a2="#0e7490", a3="#a16207",
                      ok="#0e7490", warn="#a16207", err="#be123c"),
    },
}

MONO = "'JetBrains Mono','Fira Code','Cascadia Code','SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace"
SANS = "'Segoe UI','Inter',system-ui,-apple-system,'Helvetica Neue',Arial,sans-serif"
CW = 0.61  # width of one monospace character, as a fraction of the font size


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def esc(s):
    return escape(str(s), {'"': "&quot;"})


def f(x):
    """Short number formatting for SVG attributes."""
    return f"{x:.3f}".rstrip("0").rstrip(".") if isinstance(x, float) else str(x)


def mix(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def doc(w, h, title, body, defs=""):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'role="img" aria-label="{esc(title)}"><title>{esc(title)}</title>'
        f'<style>.m{{font-family:{MONO}}}.s{{font-family:{SANS}}}</style>'
        '<defs><filter id="glow" x="-50%" y="-50%" width="200%" height="200%">'
        '<feGaussianBlur stdDeviation="3.5" result="b"/><feMerge><feMergeNode in="b"/>'
        '<feMergeNode in="SourceGraphic"/></feMerge></filter>'
        '<filter id="softglow" x="-50%" y="-50%" width="200%" height="200%">'
        '<feGaussianBlur stdDeviation="8"/></filter>'
        f'{defs}</defs>{body}</svg>'
    )


def keytimes(frames, total):
    """frames: list of (time, value). Returns (values, keyTimes) strings for a discrete animation."""
    frames = sorted(frames, key=lambda fr: fr[0])
    merged = []
    for t, v in frames:
        t = round(min(t / total, 1), 5)
        if merged and merged[-1][0] == t:
            merged[-1] = (t, v)
        else:
            merged.append((t, v))
    if merged[0][0] != 0:
        merged.insert(0, (0, merged[0][1]))
    return ";".join(f(v) for _, v in merged), ";".join(f(t) for t, _ in merged)


def backdrop(p, w, h, glow=True):
    defs = (
        f'<pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">'
        f'<path d="M32 0H0V32" fill="none" stroke="{p["grid"]}" stroke-width="1"/></pattern>'
        f'<radialGradient id="g1"><stop offset="0" stop-color="{p["a1"]}" stop-opacity=".22"/>'
        f'<stop offset="1" stop-color="{p["a1"]}" stop-opacity="0"/></radialGradient>'
        f'<radialGradient id="g2"><stop offset="0" stop-color="{p["a2"]}" stop-opacity=".16"/>'
        f'<stop offset="1" stop-color="{p["a2"]}" stop-opacity="0"/></radialGradient>'
    )
    body = (f'<rect width="{w}" height="{h}" rx="14" fill="{p["bg"]}"/>'
            f'<rect width="{w}" height="{h}" rx="14" fill="url(#grid)"/>')
    if glow:
        body += (f'<ellipse cx="{w * .18}" cy="{h * .2}" rx="{w * .35}" ry="{h * .9}" fill="url(#g1)">'
                 f'<animate attributeName="rx" values="{w * .33};{w * .4};{w * .33}" dur="9s" repeatCount="indefinite"/></ellipse>'
                 f'<ellipse cx="{w * .85}" cy="{h * .9}" rx="{w * .3}" ry="{h * .8}" fill="url(#g2)">'
                 f'<animate attributeName="rx" values="{w * .3};{w * .24};{w * .3}" dur="11s" repeatCount="indefinite"/></ellipse>')
    body += f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="14" fill="none" stroke="{p["line"]}"/>'
    return defs, body


def brackets(x, y, w, h, n, color, sw=2):
    d = (f"M{x} {y + n}V{y}H{x + n} M{x + w - n} {y}H{x + w}V{y + n} "
         f"M{x + w} {y + h - n}V{y + h}H{x + w - n} M{x + n} {y + h}H{x}V{y + h - n}")
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" stroke-linecap="square"/>'


def led(x, y, color, r=4.5, blink=None, begin="0s"):
    anim = ""
    if blink:
        anim = (f'<animate attributeName="opacity" values="1;1;.25;1" keyTimes="0;.6;.8;1" '
                f'dur="{blink}s" begin="{begin}" repeatCount="indefinite"/>')
    return (f'<g>{anim}<circle cx="{f(x)}" cy="{f(y)}" r="{r * 2.2}" fill="{color}" opacity=".18"/>'
            f'<circle cx="{f(x)}" cy="{f(y)}" r="{r}" fill="{color}"/></g>')


def wrap(text, width):
    lines, cur = [], ""
    for word in text.split():
        if len(cur) + len(word) + (1 if cur else 0) > width:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}" if cur else word
    if cur:
        lines.append(cur)
    return lines


def typewriter(texts, x, y, size, fill, cursor, uid):
    """Cycles through texts, typing each one out and deleting it again."""
    cw = size * CW
    t, sched = 0.5, []
    for s in texts:
        start = t
        hold_end = start + len(s) * 0.055 + 2.0
        end = hold_end + len(s) * 0.022
        sched.append((s, start, hold_end))
        t = end + 0.45
    total = t
    out, cursor_frames = [], [(0, x)]
    for i, (s, start, hold_end) in enumerate(sched):
        n = len(s)
        frames = [(0, 0)]
        frames += [(start + k * 0.055, k * cw) for k in range(1, n + 1)]
        frames += [(hold_end + k * 0.022, (n - k) * cw) for k in range(1, n + 1)]
        cursor_frames += [(tt, x + w) for tt, w in frames[1:]]
        vals, kts = keytimes(frames, total)
        out.append(
            f'<clipPath id="{uid}{i}"><rect x="{x - 2}" y="{y - size}" height="{size * 1.5}" width="0">'
            f'<animate attributeName="width" calcMode="discrete" values="{vals}" keyTimes="{kts}" '
            f'dur="{f(total)}s" repeatCount="indefinite"/></rect></clipPath>'
            f'<text x="{x}" y="{y}" class="m" font-size="{size}" fill="{fill}" clip-path="url(#{uid}{i})">{esc(s)}</text>')
    vals, kts = keytimes(cursor_frames, total)
    out.append(
        f'<rect x="{x}" y="{y - size * .82}" width="{size * .52}" height="{size * 1.02}" fill="{cursor}">'
        f'<animate attributeName="x" calcMode="discrete" values="{vals}" keyTimes="{kts}" dur="{f(total)}s" repeatCount="indefinite"/>'
        f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;.5;.5;1" dur="1s" repeatCount="indefinite"/></rect>')
    return "".join(out)


def trace_pulses(p, paths, seed, color_keys=("a1", "a2", "a3")):
    """PCB-style traces with light pulses running along them."""
    rnd = random.Random(seed)
    out = []
    for i, pts in enumerate(paths):
        d = "M" + " L".join(f"{f(a)} {f(b)}" for a, b in pts)
        length = sum(math.dist(pts[k], pts[k + 1]) for k in range(len(pts) - 1))
        c = p[color_keys[i % len(color_keys)]]
        seg = 34
        dur = round(length / rnd.uniform(110, 190), 2)
        delay = round(-rnd.uniform(0, dur), 2)
        out.append(f'<path d="{d}" fill="none" stroke="{p["line"]}" stroke-width="1.5"/>')
        out.append(f'<circle cx="{f(pts[0][0])}" cy="{f(pts[0][1])}" r="3" fill="none" stroke="{p["line"]}" stroke-width="1.5"/>')
        out.append(f'<circle cx="{f(pts[-1][0])}" cy="{f(pts[-1][1])}" r="3" fill="{p["line"]}"/>')
        out.append(
            f'<path d="{d}" fill="none" stroke="{c}" stroke-width="2" stroke-linecap="round" filter="url(#glow)" '
            f'stroke-dasharray="{seg} {f(length + seg)}" stroke-dashoffset="{seg}">'
            f'<animate attributeName="stroke-dashoffset" values="{seg};{f(-length)}" dur="{dur}s" begin="{delay}s" '
            f'repeatCount="indefinite"/></path>')
    return "".join(out)


def random_traces(seed, w, h, n, bands):
    rnd = random.Random(seed)
    paths = []
    for i in range(n):
        y0, y1 = bands[i % len(bands)]
        y = rnd.randrange(y0, y1, 8)
        x = rnd.randrange(20, w - 300, 8)
        pts = [(x, y)]
        x2 = x + rnd.randrange(60, 220, 8)
        pts.append((x2, y))
        dy = rnd.choice([-1, 1]) * 10
        pts.append((x2 + abs(dy), y + dy))
        pts.append((min(w - 20, x2 + abs(dy) + rnd.randrange(40, 200, 8)), y + dy))
        paths.append(pts)
    return paths


# --------------------------------------------------------------------------
# Images
# --------------------------------------------------------------------------
def hero(p, c):
    W, H = 1200, 420
    defs, body = backdrop(p, W, H)
    defs += (
        f'<linearGradient id="ng" x1="0" y1="0" x2="1" y2="0" spreadMethod="reflect">'
        f'<stop offset="0" stop-color="{p["a1"]}"/><stop offset=".5" stop-color="{p["a3"]}"/>'
        f'<stop offset="1" stop-color="{p["a2"]}"/>'
        f'<animateTransform attributeName="gradientTransform" type="translate" values="0 0;1 0;0 0" '
        f'dur="10s" repeatCount="indefinite"/></linearGradient>'
        f'<linearGradient id="scan" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{p["a1"]}" stop-opacity="0"/>'
        f'<stop offset="1" stop-color="{p["a1"]}" stop-opacity=".14"/></linearGradient>'
    )
    traces = random_traces(11, W, H, 10, [(26, 36), (334, 344)])
    body += f'<g opacity=".9">{trace_pulses(p, traces, 3)}</g>'
    body += brackets(18, 18, W - 36, H - 36, 26, p["a1"])

    # Top label
    body += led(78, 62, p["ok"], 4, blink=1.6)
    body += (f'<text x="94" y="67" class="m" font-size="14" fill="{p["dim"]}" letter-spacing="2">'
             f'SYS://{esc(c["login"].upper())}  <tspan fill="{p["line"]}">──</tspan>  NODE 01  '
             f'<tspan fill="{p["line"]}">──</tspan>  STATUS: <tspan fill="{p["ok"]}">ONLINE</tspan></text>')

    # Name with glitch layers
    name = esc(c["name"])
    common = f'x="70" y="196" class="s" font-size="98" font-weight="800" letter-spacing="5"'
    kt = "0;.86;.865;.87;.9;.905;.91;1"
    body += (
        f'<text {common} fill="{p["a2"]}" opacity="0">{name}'
        f'<animate attributeName="opacity" values="0;0;.8;0;0;.7;0;0" keyTimes="{kt}" dur="6s" repeatCount="indefinite"/>'
        f'<animateTransform attributeName="transform" type="translate" values="0 0;0 0;-7 2;0 0;0 0;5 -2;0 0;0 0" '
        f'keyTimes="{kt}" dur="6s" repeatCount="indefinite"/></text>'
        f'<text {common} fill="{p["a1"]}" opacity="0">{name}'
        f'<animate attributeName="opacity" values="0;0;.8;0;0;.7;0;0" keyTimes="{kt}" dur="6s" begin=".03s" repeatCount="indefinite"/>'
        f'<animateTransform attributeName="transform" type="translate" values="0 0;0 0;6 -2;0 0;0 0;-4 1;0 0;0 0" '
        f'keyTimes="{kt}" dur="6s" begin=".03s" repeatCount="indefinite"/></text>'
        f'<text {common} fill="url(#ng)">{name}</text>'
    )
    body += (f'<rect x="72" y="214" height="3" width="0" rx="1.5" fill="url(#ng)">'
             f'<animate attributeName="width" values="0;150;150;0" keyTimes="0;.15;.85;1" dur="7s" repeatCount="indefinite"/></rect>')

    # Typewriter roles
    body += f'<text x="70" y="266" class="m" font-size="26" font-weight="700" fill="{p["a1"]}">&gt;</text>'
    body += typewriter(c["roles"], 100, 266, 26, p["text"], p["a1"], "tw")
    body += (f'<text x="72" y="314" class="s" font-size="20" fill="{p["dim"]}">Algorithms, maths and '
             f'<tspan fill="{p["a2"]}" font-weight="600">the machines they run on.</tspan></text>')

    # HUD
    cx, cy = 965, 196
    rot = lambda dur, rev=False: (f'<animateTransform attributeName="transform" type="rotate" '
                                 f'from="{360 if rev else 0} {cx} {cy}" to="{0 if rev else 360} {cx} {cy}" '
                                 f'dur="{dur}s" repeatCount="indefinite"/>')
    ticks = "".join(
        f'<line x1="{f(cx + 112 * math.cos(a))}" y1="{f(cy + 112 * math.sin(a))}" '
        f'x2="{f(cx + (124 if i % 5 == 0 else 118) * math.cos(a))}" y2="{f(cy + (124 if i % 5 == 0 else 118) * math.sin(a))}" '
        f'stroke="{p["a1"] if i % 15 == 0 else p["dim"]}" stroke-width="{2 if i % 5 == 0 else 1}"/>'
        for i in range(60) for a in [i * math.pi / 30])
    hexagon = lambda r, rotd=0: " ".join(
        f"{f(cx + r * math.cos(math.radians(60 * k + rotd)))},{f(cy + r * math.sin(math.radians(60 * k + rotd)))}"
        for k in range(6))
    body += (
        f'<circle cx="{cx}" cy="{cy}" r="96" fill="{p["a1"]}" opacity=".07" filter="url(#softglow)"/>'
        f'<g><circle cx="{cx}" cy="{cy}" r="152" fill="none" stroke="{p["line"]}" stroke-width="1.5" stroke-dasharray="2 7"/>{rot(80)}</g>'
        f'<g><circle cx="{cx}" cy="{cy}" r="138" fill="none" stroke="{p["a1"]}" stroke-opacity=".55" stroke-width="2" '
        f'stroke-dasharray="70 18 8 18 140 30"/>{rot(26, True)}</g>'
        f'<g>{ticks}{rot(60)}</g>'
        f'<g><circle cx="{cx}" cy="{cy}" r="100" fill="none" stroke="{p["a2"]}" stroke-width="3" stroke-linecap="round" '
        f'stroke-dasharray="46 582" filter="url(#glow)"/>'
        f'<circle cx="{cx}" cy="{cy}" r="100" fill="none" stroke="{p["a3"]}" stroke-width="3" stroke-linecap="round" '
        f'stroke-dasharray="18 610" stroke-dashoffset="-314" filter="url(#glow)"/>{rot(5)}</g>'
        f'<polygon points="{hexagon(66, 30)}" fill="{p["panel"]}" fill-opacity=".85" stroke="{p["a1"]}" stroke-width="2.5" filter="url(#glow)"/>'
        f'<g><polygon points="{hexagon(52)}" fill="none" stroke="{p["a3"]}" stroke-width="1.5" stroke-opacity=".7"/>{rot(14, True)}</g>'
        f'<text x="{cx}" y="{cy + 16}" text-anchor="middle" class="m" font-size="46" font-weight="800" fill="url(#ng)">JL</text>'
        f'<circle r="5" fill="{p["a2"]}" filter="url(#glow)"><animateMotion dur="9s" repeatCount="indefinite" '
        f'path="M{cx + 138} {cy} A138 138 0 1 1 {cx - 138} {cy} A138 138 0 1 1 {cx + 138} {cy}"/></circle>'
        f'<circle r="3.5" fill="{p["a1"]}" filter="url(#glow)"><animateMotion dur="14s" repeatCount="indefinite" keyPoints="1;0" keyTimes="0;1" calcMode="linear" '
        f'path="M{cx + 152} {cy} A152 152 0 1 1 {cx - 152} {cy} A152 152 0 1 1 {cx + 152} {cy}"/></circle>'
    )
    small = f'class="m" font-size="11" fill="{p["dim"]}" letter-spacing="1.5"'
    body += (f'<text x="{cx + 120}" y="{cy - 140}" {small}>SYNC <tspan fill="{p["ok"]}">100%</tspan></text>'
             f'<text x="{cx - 200}" y="{cy + 150}" {small}>SCAN <tspan fill="{p["a1"]}">4 ms</tspan></text>'
             f'<text x="{cx + 128}" y="{cy + 150}" {small}>I/O <tspan fill="{p["a2"]}">32/32</tspan></text>')

    # Status bar
    years = dt.date.today().year - c["since"]
    body += f'<rect x="30" y="364" width="{W - 60}" height="34" rx="8" fill="{p["panel"]}" fill-opacity=".9" stroke="{p["line"]}"/>'
    items = [("RUN", p["ok"], 1.2), ("I/O OK", p["a1"], None), ("EN / KO", p["a3"], None),
             ("UK", p["a2"], None), (f"CODING SINCE {c['since']} · {years} YRS", p["warn"], 2.4)]
    x = 52
    for label, col, blink in items:
        body += led(x, 381, col, 3.5, blink)
        body += f'<text x="{x + 12}" y="386" class="m" font-size="12.5" fill="{p["text"]}" letter-spacing="1.5">{esc(label)}</text>'
        x += 12 + len(label) * (12.5 * CW + 1.5) + 34
    body += (f'<text x="{W - 52}" y="386" text-anchor="end" class="m" font-size="12.5" fill="{p["dim"]}" '
             f'letter-spacing="1.5">github.com/<tspan fill="{p["a1"]}">{esc(c["login"])}</tspan></text>')

    # Scan line
    body += (f'<rect x="0" y="-60" width="{W}" height="60" fill="url(#scan)">'
             f'<animate attributeName="y" values="-60;{H}" dur="6s" repeatCount="indefinite"/></rect>')
    return doc(W, H, f"{c['name']}: {c['roles'][0]}", body, defs)


def section(p, num, title, sub):
    W, H = 1200, 76
    tw = 70 + (len(title) + 3) * (24 * CW + 4) + 10
    line_x = max(tw + 30, 70 + len(sub) * 13 * CW + 30)
    defs = (f'<linearGradient id="ln" gradientUnits="userSpaceOnUse" x1="{f(line_x)}" y1="0" x2="{W}" y2="0"><stop offset="0" stop-color="{p["a1"]}"/>'
            f'<stop offset=".6" stop-color="{p["a2"]}" stop-opacity=".5"/><stop offset="1" stop-color="{p["a2"]}" stop-opacity="0"/></linearGradient>')
    body = (
        f'<text x="6" y="48" class="m" font-size="34" font-weight="800" fill="{p["a1"]}" filter="url(#glow)">{num}</text>'
        f'<text x="70" y="40" class="m" font-size="24" font-weight="800" fill="{p["text"]}" letter-spacing="4">'
        f'<tspan fill="{p["a2"]}">//</tspan> {esc(title)}</text>'
        f'<text x="72" y="64" class="m" font-size="13" fill="{p["dim"]}" letter-spacing="1">{esc(sub)}</text>'
        f'<line x1="{f(line_x)}" y1="33" x2="{W - 6}" y2="33" stroke="url(#ln)" stroke-width="1.5"/>'
        f'<rect x="{f(line_x)}" y="29" width="8" height="8" fill="{p["a1"]}" transform="rotate(45 {f(line_x + 4)} 33)"/>'
        f'<circle cy="33" r="3" fill="{p["text"]}" filter="url(#glow)">'
        f'<animate attributeName="cx" values="{f(line_x + 14)};{W - 6}" dur="3.5s" repeatCount="indefinite"/>'
        f'<animate attributeName="opacity" values="1;1;0" keyTimes="0;.7;1" dur="3.5s" repeatCount="indefinite"/></circle>'
    )
    return doc(W, H, f"{num} {title}", body, defs)


def button(p, label, icon):
    W, H = 300, 58
    defs = (f'<linearGradient id="bd" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{p["a1"]}"/>'
            f'<stop offset="1" stop-color="{p["a2"]}"/></linearGradient>'
            f'<linearGradient id="sh" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{p["text"]}" stop-opacity="0"/>'
            f'<stop offset=".5" stop-color="{p["text"]}" stop-opacity=".14"/><stop offset="1" stop-color="{p["text"]}" stop-opacity="0"/></linearGradient>'
            f'<clipPath id="bc"><rect x="2" y="2" width="{W - 4}" height="{H - 4}" rx="10"/></clipPath>')
    body = (
        f'<rect x="2" y="2" width="{W - 4}" height="{H - 4}" rx="10" fill="{p["panel"]}" stroke="url(#bd)" stroke-width="2"/>'
        f'<g clip-path="url(#bc)"><rect x="-120" y="0" width="90" height="{H}" fill="url(#sh)" transform="skewX(-20)">'
        f'<animate attributeName="x" values="-120;-120;{W + 60}" keyTimes="0;.55;1" dur="4s" repeatCount="indefinite"/></rect></g>'
        f'<text x="28" y="37" class="m" font-size="18" fill="{p["a1"]}" filter="url(#glow)">{icon}</text>'
        f'<text x="58" y="36" class="m" font-size="15" font-weight="700" fill="{p["text"]}" letter-spacing="2.5">{esc(label)}</text>'
        f'<text x="{W - 26}" y="36" text-anchor="end" class="m" font-size="16" fill="{p["a2"]}">↗</text>'
    )
    return doc(W, H, label, body, defs)


def terminal(p, c):
    W = 1200
    about = c["about"]
    top = 44
    H = top + 92 + len(about) * 33 + 110
    defs, body = backdrop(p, W, H)
    defs += (f'<linearGradient id="ng" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{p["a1"]}"/>'
             f'<stop offset=".5" stop-color="{p["a3"]}"/><stop offset="1" stop-color="{p["a2"]}"/></linearGradient>')
    # Window chrome
    body += (f'<path d="M14 .5H{W - 14}A13.5 13.5 0 0 1 {W - .5} 14V{top}H.5V14A13.5 13.5 0 0 1 14 .5Z" fill="{p["bg2"]}" stroke="{p["line"]}"/>'
             f'<circle cx="28" cy="22" r="6.5" fill="{p["err"]}"/><circle cx="50" cy="22" r="6.5" fill="{p["warn"]}"/>'
             f'<circle cx="72" cy="22" r="6.5" fill="{p["ok"]}"/>'
             f'<text x="{W / 2}" y="27" text-anchor="middle" class="m" font-size="13" fill="{p["dim"]}">'
             f'jihan@{esc(c["login"])}: ~ — zsh — 120×40</text>')

    # Prompt with the command typed out once
    py = top + 46
    cmd = "neofetch --profile"
    cx0 = 40 + len(f"jihan@{c['login']}:~$ ") * 17 * CW
    frames = [(0, 0)] + [(0.4 + k * 0.07, k * 17 * CW) for k in range(1, len(cmd) + 1)]
    vals, kts = keytimes(frames, 0.4 + len(cmd) * 0.07)
    body += (f'<text x="40" y="{py}" class="m" font-size="17"><tspan fill="{p["ok"]}">jihan@{esc(c["login"])}</tspan>'
             f'<tspan fill="{p["dim"]}">:</tspan><tspan fill="{p["a1"]}">~</tspan><tspan fill="{p["dim"]}">$ </tspan></text>'
             f'<clipPath id="cmd"><rect x="{f(cx0 - 1)}" y="{py - 20}" height="28" width="0">'
             f'<animate attributeName="width" calcMode="discrete" values="{vals}" keyTimes="{kts}" '
             f'dur="{f(0.4 + len(cmd) * 0.07)}s" fill="freeze"/></rect></clipPath>'
             f'<text x="{f(cx0)}" y="{py}" class="m" font-size="17" fill="{p["text"]}" clip-path="url(#cmd)">{cmd}</text>')
    t0 = 0.4 + len(cmd) * 0.07 + 0.3

    def appear(i, inner):
        return (f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{f(t0 + i * 0.09)}s" dur=".25s" fill="freeze"/>'
                f'<animateTransform attributeName="transform" type="translate" from="-12 0" to="0 0" begin="{f(t0 + i * 0.09)}s" dur=".25s" fill="freeze"/>'
                f'{inner}</g>')

    # Chip graphic
    gx, gy, s = 220, py + 40 + (len(about) * 33) / 2 + 10, 170
    pins = []
    for k in range(7):
        o = -s / 2 + 22 + k * (s - 44) / 6
        pins += [f'<rect x="{f(gx + o - 4)}" y="{f(gy - s / 2 - 16)}" width="8" height="14" rx="2" fill="{p["dim"]}"/>',
                 f'<rect x="{f(gx + o - 4)}" y="{f(gy + s / 2 + 2)}" width="8" height="14" rx="2" fill="{p["dim"]}"/>',
                 f'<rect x="{f(gx - s / 2 - 16)}" y="{f(gy + o - 4)}" width="14" height="8" rx="2" fill="{p["dim"]}"/>',
                 f'<rect x="{f(gx + s / 2 + 2)}" y="{f(gy + o - 4)}" width="14" height="8" rx="2" fill="{p["dim"]}"/>']
    chip_traces = []
    for k in (0, 2, 4, 6):
        o = -s / 2 + 22 + k * (s - 44) / 6
        chip_traces.append([(gx + o, gy - s / 2 - 16), (gx + o, gy - s / 2 - 40 - k * 4), (gx + o - 30, gy - s / 2 - 70 - k * 4)])
        chip_traces.append([(gx + o, gy + s / 2 + 16), (gx + o, gy + s / 2 + 40 + k * 4), (gx + o + 30, gy + s / 2 + 70 + k * 4)])
    body += f'<g opacity=".9">{trace_pulses(p, chip_traces, 5)}</g>'
    body += "".join(pins)
    body += (f'<rect x="{gx - s / 2}" y="{gy - s / 2}" width="{s}" height="{s}" rx="16" fill="{p["panel"]}" stroke="url(#ng)" stroke-width="2.5" filter="url(#glow)"/>'
             f'<rect x="{gx - s / 2 + 22}" y="{gy - s / 2 + 22}" width="{s - 44}" height="{s - 44}" rx="8" fill="none" stroke="{p["line"]}" stroke-width="1.5">'
             f'<animate attributeName="stroke" values="{p["line"]};{p["a1"]};{p["line"]}" dur="3s" repeatCount="indefinite"/></rect>'
             f'<text x="{gx}" y="{gy + 14}" text-anchor="middle" class="m" font-size="44" font-weight="800" fill="url(#ng)">JL</text>'
             f'<text x="{gx}" y="{gy + 40}" text-anchor="middle" class="m" font-size="10" fill="{p["dim"]}" letter-spacing="2">JHLEEZ1-X1</text>'
             f'<circle cx="{gx - s / 2 + 14}" cy="{gy - s / 2 + 14}" r="3.5" fill="{p["a1"]}"/>')

    # Info column
    ix, kx = 450, 600
    ly = py + 52
    body += appear(0, f'<text x="{ix}" y="{ly}" class="m" font-size="22" font-weight="800">'
                      f'<tspan fill="{p["a1"]}">jihan</tspan><tspan fill="{p["dim"]}">@</tspan>'
                      f'<tspan fill="{p["a2"]}">{esc(c["login"])}</tspan></text>'
                      f'<line x1="{ix}" y1="{ly + 13}" x2="{ix + 250}" y2="{ly + 13}" stroke="{p["line"]}" stroke-width="2" stroke-dasharray="6 4"/>')
    for i, (k, v) in enumerate(about, 1):
        y = ly + 14 + i * 33
        body += appear(i, f'<text x="{ix}" y="{y}" class="m" font-size="17" font-weight="700" fill="{p["a1"]}">{esc(k)}</text>'
                          f'<text x="{kx - 18}" y="{y}" class="m" font-size="17" fill="{p["dim"]}">:</text>'
                          f'<text x="{kx}" y="{y}" class="m" font-size="17" fill="{p["text"]}">{esc(v)}</text>')
    y = ly + 14 + (len(about) + 1) * 33 - 8
    cols = [p["bg2"], p["err"], p["ok"], p["warn"], p["a1"], p["a2"], p["a3"], p["text"]]
    blocks = "".join(f'<rect x="{ix + i * 40}" y="{y - 14}" width="36" height="20" rx="3" fill="{col}" stroke="{p["line"]}"/>'
                     for i, col in enumerate(cols))
    body += appear(len(about) + 1, blocks)
    fy = H - 30
    body += appear(len(about) + 2,
                   f'<text x="40" y="{fy}" class="m" font-size="17"><tspan fill="{p["ok"]}">jihan@{esc(c["login"])}</tspan>'
                   f'<tspan fill="{p["dim"]}">:</tspan><tspan fill="{p["a1"]}">~</tspan><tspan fill="{p["dim"]}">$ </tspan></text>'
                   f'<rect x="{f(cx0)}" y="{fy - 15}" width="10" height="20" fill="{p["a1"]}">'
                   f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;.5;.5;1" dur="1s" repeatCount="indefinite"/></rect>')
    return doc(W, H, "neofetch: about Jihan", body, defs)


ST_CODE = [
    "PROGRAM _CYCLIC",
    "  CASE state OF",
    "    IDLE:",
    "      IF diSensor THEN state := MEASURE; END_IF",
    "    MEASURE:",
    "      colour := ReadColour(aiRGB);",
    "      state := SORT;",
    "    SORT:",
    "      doGate[colour] := TRUE;",
    "      state := IDLE;",
    "  END_CASE",
    "END_PROGRAM",
]


def st_line(p, s):
    import re
    kw = {"PROGRAM", "CASE", "OF", "IF", "THEN", "END_IF", "END_CASE", "END_PROGRAM", "TRUE", "FALSE"}
    states = {"IDLE", "MEASURE", "SORT"}
    out = []
    for tok in re.findall(r"\s+|:=|[A-Za-z_][A-Za-z0-9_]*|.", s):
        if tok.isspace():
            out.append(tok.replace(" ", " "))
            continue
        col = p["text"]
        if tok in kw:
            col = p["a2"]
        elif tok in states:
            col = p["a1"]
        elif tok == "_CYCLIC" or tok == "ReadColour":
            col = p["a3"]
        elif tok in (":=", ";", ":", "(", ")", "[", "]"):
            col = p["dim"]
        elif tok.startswith(("di", "do", "ai")):
            col = p["warn"]
        out.append(f'<tspan fill="{col}">{esc(tok)}</tspan>')
    return "".join(out)


def control_room(p, c):
    W, H = 1200, 360
    defs, body = backdrop(p, W, H, glow=False)
    # Code panel
    px, py, pw = 24, 24, 470
    lh = 21
    body += (f'<rect x="{px}" y="{py}" width="{pw}" height="{H - 48}" rx="10" fill="{p["panel"]}" stroke="{p["line"]}"/>'
             f'<path d="M{px + 10} {py + .5}H{px + pw - 10}A9.5 9.5 0 0 1 {px + pw - .5} {py + 10}V{py + 34}H{px + .5}V{py + 10}A9.5 9.5 0 0 1 {px + 10} {py + .5}Z" fill="{p["bg2"]}"/>'
             f'<text x="{px + 16}" y="{py + 22}" class="m" font-size="12.5" fill="{p["text"]}">sorter.st</text>'
             f'<text x="{px + pw - 16}" y="{py + 22}" text-anchor="end" class="m" font-size="11.5" fill="{p["dim"]}" letter-spacing="1">'
             f'TASK CYCLIC #1 · <tspan fill="{p["ok"]}">4 ms</tspan></text>')
    code_y = py + 64
    order = [0, 1, 2, 3, 1, 4, 5, 6, 1, 7, 8, 9, 10, 11]
    step = 0.42
    frames = [(i * step, code_y + ln * lh - 15) for i, ln in enumerate(order)]
    vals, kts = keytimes(frames, len(order) * step)
    body += (f'<rect x="{px + 8}" y="{code_y - 15}" width="{pw - 16}" height="{lh}" rx="3" fill="{p["a1"]}" fill-opacity=".14" '
             f'stroke="{p["a1"]}" stroke-opacity=".45">'
             f'<animate attributeName="y" calcMode="discrete" values="{vals}" keyTimes="{kts}" dur="{f(len(order) * step)}s" repeatCount="indefinite"/></rect>')
    for i, line in enumerate(ST_CODE):
        y = code_y + i * lh
        body += (f'<text x="{px + 18}" y="{y}" class="m" font-size="11.5" fill="{p["dim"]}" opacity=".6">{i + 1:>2}</text>'
                 f'<text x="{px + 46}" y="{y}" class="m" font-size="13.5">{st_line(p, line)}</text>')

    # Conveyor, seen from above
    x0, x1, by = 520, 1160, 150
    v, S, n = 120.0, 1.5, 6
    P = S * n
    gates = [760, 900, 1040]
    colours = [p["a2"], p["ok"], p["a1"]]
    names = ["BIN A", "BIN B", "BIN C"]
    drop = 77
    defs += (f'<pattern id="belt" width="18" height="26" patternUnits="userSpaceOnUse" y="{by - 13}">'
             f'<rect width="18" height="26" fill="{p["bg2"]}"/><path d="M4 26L14 0" stroke="{p["line"]}" stroke-width="3"/>'
             f'<animateTransform attributeName="patternTransform" type="translate" from="0 0" to="18 0" dur="{f(18 / v)}s" repeatCount="indefinite"/></pattern>')
    body += (f'<text x="{x0 - 8}" y="52" class="m" font-size="12" fill="{p["dim"]}" letter-spacing="2">LINE 1 · COLOUR SORTER</text>'
             f'<rect x="{x0 - 20}" y="{by - 17}" width="{x1 - x0 + 30}" height="34" rx="17" fill="{p["panel"]}" stroke="{p["line"]}"/>'
             f'<rect x="{x0 - 8}" y="{by - 13}" width="{x1 - x0 + 6}" height="26" fill="url(#belt)"/>'
             f'<circle cx="{x0 - 3}" cy="{by}" r="11" fill="{p["panel"]}" stroke="{p["dim"]}"/>'
             f'<circle cx="{x1 - 3}" cy="{by}" r="11" fill="{p["panel"]}" stroke="{p["dim"]}"/>')
    # Bins and pistons
    for k, (gx, col) in enumerate(zip(gates, colours)):
        arrive = (gx - x0) / v
        push = drop / v
        begin = (k * S + arrive) % (3 * S) - 3 * S
        D = 3 * S
        body += (f'<rect x="{gx - 34}" y="{by + 38}" width="68" height="74" rx="8" fill="{p["bg2"]}" stroke="{col}" stroke-opacity=".7" stroke-dasharray="5 4"/>'
                 f'<text x="{gx}" y="{by + 130}" text-anchor="middle" class="m" font-size="11" fill="{p["dim"]}" letter-spacing="1.5">{names[k]}</text>')
        body += (f'<g><circle cx="{gx + 26}" cy="{by + 47}" r="4" fill="{col}" opacity=".25">'
                 f'<animate attributeName="opacity" values=".25;1;.25;.25" keyTimes="0;{f(push / D)};{f((push + .5) / D)};1" '
                 f'dur="{f(D)}s" begin="{f(begin)}s" repeatCount="indefinite"/></circle></g>')
        body += (f'<g><rect x="{gx - 3}" y="56" width="6" height="74" fill="{p["dim"]}"/>'
                 f'<rect x="{gx - 18}" y="126" width="36" height="8" rx="2" fill="{col}"/>'
                 f'<animateTransform attributeName="transform" type="translate" values="0 0;0 {drop};0 0;0 0" '
                 f'keyTimes="0;{f(push / D)};{f((push + .35) / D)};1" dur="{f(D)}s" begin="{f(begin)}s" repeatCount="indefinite"/></g>'
                 f'<rect x="{gx - 13}" y="62" width="26" height="50" rx="4" fill="{p["panel"]}" stroke="{p["line"]}"/>'
                 f'<text x="{gx}" y="91" text-anchor="middle" class="m" font-size="10.5" fill="{p["dim"]}">Y{k}</text>')
    # Colour sensor
    sx = 600
    pass_t = (sx - x0) / v
    body += (f'<polygon points="{sx},{by - 30} {sx - 12},{by + 13} {sx + 12},{by + 13}" fill="{p["a1"]}" opacity=".08">'
             f'<animate attributeName="opacity" values=".08;.55;.08;.08" keyTimes="0;.08;.3;1" dur="{S}s" '
             f'begin="{f(pass_t - .1 - S * math.ceil(pass_t / S))}s" repeatCount="indefinite"/></polygon>'
             f'<rect x="{sx - 16}" y="{by - 52}" width="32" height="22" rx="4" fill="{p["panel"]}" stroke="{p["a1"]}"/>'
             f'<text x="{sx}" y="{by - 37}" text-anchor="middle" class="m" font-size="10" fill="{p["a1"]}">RGB</text>')
    # Boxes
    for i in range(n):
        k = i % 3
        gx = gates[k]
        travel = (gx - x0 + drop) / v
        tf = travel / P
        body += (f'<g opacity="0"><rect x="-10" y="-10" width="20" height="20" rx="3.5" fill="{colours[k]}" '
                 f'stroke="{p["text"]}" stroke-opacity=".35" filter="url(#glow)"/>'
                 f'<animateMotion path="M{x0} {by}H{gx}V{by + drop}" keyPoints="0;1;1" keyTimes="0;{f(tf)};1" '
                 f'calcMode="linear" dur="{f(P)}s" begin="{f(i * S - P)}s" repeatCount="indefinite"/>'
                 f'<animate attributeName="opacity" values="0;1;1;0;0" keyTimes="0;.03;{f(tf + .03)};{f(tf + .08)};1" '
                 f'dur="{f(P)}s" begin="{f(i * S - P)}s" repeatCount="indefinite"/></g>')
    # HMI readouts
    rate = round(n / P * 60)
    ry = H - 42
    body += f'<rect x="{x0 - 20}" y="{ry - 22}" width="{x1 - x0 + 30}" height="34" rx="8" fill="{p["panel"]}" stroke="{p["line"]}"/>'
    hx = x0
    for label, val, col, blink in [("MODE", "AUTO", p["ok"], 1.4), ("RATE", f"{rate}/min", p["a1"], None),
                                   ("STATE", "SORTING", p["a2"], .8), ("FAULTS", "0", p["ok"], None)]:
        body += led(hx, ry - 5, col, 3.5, blink)
        body += (f'<text x="{hx + 12}" y="{ry}" class="m" font-size="12" fill="{p["dim"]}" letter-spacing="1.5">{label} '
                 f'<tspan fill="{p["text"]}" font-weight="700">{esc(val)}</tspan></text>')
        hx += 160
    return doc(W, H, "Control room: animated PLC colour sorter", body, defs)


def stack(p, c):
    W = 1200
    rows = []
    label_w = 230
    max_x = W - 40
    y = 70
    layout = []
    for group, items in c["stack"]:
        x = label_w
        row_items = []
        for item in items:
            learning = item.endswith("*")
            name = item.rstrip("*")
            w = len(name) * 15 * CW + 50 + (40 if learning else 0)
            if x + w > max_x:
                x = label_w
                y += 52
            row_items.append((x, y, w, name, learning))
            x += w + 12
        layout.append((group, y - (y - (row_items[0][1])), row_items))
        y += 76
    H = y + 6
    defs, body = backdrop(p, W, H)
    # Rack rails
    for ry in (18, H - 30):
        body += f'<rect x="20" y="{ry}" width="{W - 40}" height="12" rx="3" fill="{p["bg2"]}" stroke="{p["line"]}"/>'
        for sx in range(40, W - 20, 90):
            body += (f'<circle cx="{sx}" cy="{ry + 6}" r="3.2" fill="{p["panel"]}" stroke="{p["dim"]}"/>'
                     f'<path d="M{sx - 2} {ry + 6}H{sx + 2}" stroke="{p["dim"]}"/>')
    rnd = random.Random(4)
    for gi, (group, _, items) in enumerate(layout):
        gy = items[0][1]
        bottom = items[-1][1] + 40
        col = [p["a1"], p["a2"], p["a3"], p["ok"]][gi % 4]
        body += (f'<rect x="36" y="{gy - 2}" width="4" height="{bottom - gy + 4}" rx="2" fill="{col}" filter="url(#glow)"/>'
                 f'<text x="56" y="{gy + 18}" class="m" font-size="15" font-weight="800" fill="{p["text"]}" letter-spacing="3">{esc(group)}</text>'
                 f'<text x="56" y="{gy + 36}" class="m" font-size="11" fill="{p["dim"]}" letter-spacing="1.5">SLOT {gi + 1:02d} · {len(items)} MODULES</text>')
        for x, y, w, name, learning in items:
            lc = p["warn"] if learning else col
            body += (f'<rect x="{f(x)}" y="{y}" width="{f(w)}" height="40" rx="7" fill="{p["panel"]}" stroke="{p["line"]}"/>'
                     f'<rect x="{f(x)}" y="{y}" width="3" height="40" rx="1.5" fill="{lc}" opacity=".8"/>')
            body += led(x + 20, y + 20, lc, 3.8, round(rnd.uniform(1.8, 4.5), 2), f"{round(-rnd.uniform(0, 4), 2)}s")
            body += f'<text x="{f(x + 34)}" y="{y + 25}" class="m" font-size="15" fill="{p["text"]}">{esc(name)}</text>'
            if learning:
                body += (f'<text x="{f(x + w - 12)}" y="{y + 25}" text-anchor="end" class="m" font-size="10" '
                         f'font-weight="700" fill="{p["warn"]}" letter-spacing="1">LRN</text>')
    body += (f'<text x="{W - 40}" y="{H - 40}" text-anchor="end" class="m" font-size="11" fill="{p["dim"]}" letter-spacing="1">'
             f'<tspan fill="{p["warn"]}">●</tspan> LRN = learning now</text>')
    return doc(W, H, "Tech stack", body, defs)


def card(p, c, i, proj):
    W, H = 600, 240
    defs, body = backdrop(p, W, H, glow=False)
    defs += (f'<linearGradient id="ng" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{p["a1"]}"/>'
             f'<stop offset="1" stop-color="{p["a2"]}"/></linearGradient>'
             f'<radialGradient id="cg" cx="1" cy="0" r="1"><stop offset="0" stop-color="{p["a2"] if i % 2 else p["a1"]}" stop-opacity=".16"/>'
             f'<stop offset="1" stop-color="{p["a1"]}" stop-opacity="0"/></radialGradient>')
    per = 2 * (W - 4 + H - 4)
    body += (f'<rect width="{W}" height="{H}" rx="14" fill="url(#cg)"/>'
             f'<rect x="2" y="2" width="{W - 4}" height="{H - 4}" rx="12" fill="none" stroke="url(#ng)" stroke-width="2.5" '
             f'stroke-dasharray="140 {per - 140}" filter="url(#glow)">'
             f'<animate attributeName="stroke-dashoffset" values="0;{-per}" dur="{7 + i % 3}s" begin="{-i * 1.3}s" repeatCount="indefinite"/></rect>'
             f'<text x="{W - 26}" y="92" text-anchor="end" class="m" font-size="96" font-weight="800" fill="{p["text"]}" opacity=".06">{i + 1:02d}</text>')
    # Tag and visibility
    tag = proj["tag"]
    tw = len(tag) * 11 * CW + 30
    body += (f'<rect x="28" y="26" width="{f(tw)}" height="24" rx="12" fill="{p["a1"]}" fill-opacity=".12" stroke="{p["a1"]}" stroke-opacity=".5"/>'
             f'{led(42, 38, p["a1"], 3, 2)}'
             f'<text x="52" y="42" class="m" font-size="11" font-weight="700" fill="{p["a1"]}" letter-spacing="1.5">{esc(tag)}</text>')
    vis = "PRIVATE REPO" if proj["repo"] is None else "OPEN SOURCE"
    vcol = p["warn"] if proj["repo"] is None else p["ok"]
    body += (f'<text x="{f(28 + tw + 14)}" y="42" class="m" font-size="11" fill="{vcol}" letter-spacing="1.5">'
             f'{"◆" if proj["repo"] is None else "◇"} {vis}</text>')
    title_size = 30 if len(proj["title"]) <= 20 else 26
    body += f'<text x="28" y="92" class="s" font-size="{title_size}" font-weight="800" fill="{p["text"]}">{esc(proj["title"])}</text>'
    for j, line in enumerate(wrap(proj["desc"], 62)[:3]):
        body += f'<text x="28" y="{124 + j * 23}" class="s" font-size="15.5" fill="{p["dim"]}">{esc(line)}</text>'
    x = 28
    for s in proj["stack"]:
        w = len(s) * 12 * CW + 22
        body += (f'<rect x="{f(x)}" y="{H - 44}" width="{f(w)}" height="24" rx="5" fill="{p["bg2"]}" stroke="{p["line"]}"/>'
                 f'<text x="{f(x + 11)}" y="{H - 27}" class="m" font-size="12" fill="{p["text"]}">{esc(s)}</text>')
        x += w + 8
    body += f'<text x="{W - 28}" y="{H - 27}" text-anchor="end" class="m" font-size="13" font-weight="700" fill="{p["a2"]}">OPEN ↗</text>'
    return doc(W, H, f"Project: {proj['title']}", body, defs)


def stats_card(p, c, st):
    W, H = 1200, 470
    defs, body = backdrop(p, W, H)
    defs += (f'<linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{p["a1"]}" stop-opacity=".35"/>'
             f'<stop offset="1" stop-color="{p["a1"]}" stop-opacity="0"/></linearGradient>'
             f'<linearGradient id="ng" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{p["a1"]}"/>'
             f'<stop offset="1" stop-color="{p["a2"]}"/></linearGradient>')
    tiles = [("CONTRIBUTIONS", f'{st["contributions"]:,}', "last 12 months", p["a1"])]
    if st["longest_streak"] >= 7:  # streaks only once they're worth showing off
        tiles.append(("LONGEST STREAK", f'{st["longest_streak"]}d', "days in a row", p["a2"]))
    else:
        tiles.append(("OLYMPIAD PROBLEMS", "69", "written for Lemma", p["a2"]))
    tiles += [("PUBLIC REPOS", f'{st["repos"]}', "and counting", p["a3"]),
              ("LANGUAGES", f'{len(st["languages"])}', "in public code", p["ok"]),
              ("YEARS CODING", f'{dt.date.today().year - c["since"]}', f'since {c["since"]}', p["warn"])]
    tw = (W - 60 - 4 * 14) / 5
    for i, (label, val, sub, col) in enumerate(tiles):
        x = 30 + i * (tw + 14)
        body += (f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{i * .12}s" dur=".5s" fill="freeze"/>'
                 f'<rect x="{f(x)}" y="28" width="{f(tw)}" height="112" rx="10" fill="{p["panel"]}" stroke="{p["line"]}"/>'
                 f'{brackets(x + 6, 34, tw - 12, 100, 10, col, 1.5)}'
                 f'<text x="{f(x + 20)}" y="58" class="m" font-size="11.5" font-weight="700" fill="{col}" letter-spacing="2">{label}</text>'
                 f'<text x="{f(x + 18)}" y="104" class="m" font-size="40" font-weight="800" fill="{p["text"]}" filter="url(#glow)">{esc(val)}</text>'
                 f'<text x="{f(x + 20)}" y="126" class="m" font-size="11" fill="{p["dim"]}">{esc(sub)}</text></g>')

    # Oscilloscope of weekly contributions
    ox, oy, ow, oh = 30, 160, 740, 282
    body += (f'<rect x="{ox}" y="{oy}" width="{ow}" height="{oh}" rx="10" fill="{p["panel"]}" stroke="{p["line"]}"/>'
             f'<text x="{ox + 20}" y="{oy + 28}" class="m" font-size="12" font-weight="700" fill="{p["text"]}" letter-spacing="2">'
             f'SIGNAL <tspan fill="{p["dim"]}" font-weight="400">// commits per week, last 52 weeks</tspan></text>')
    gx0, gy0, gw, gh = ox + 20, oy + 48, ow - 40, oh - 78
    for k in range(5):
        yy = gy0 + gh * k / 4
        body += f'<line x1="{gx0}" y1="{f(yy)}" x2="{gx0 + gw}" y2="{f(yy)}" stroke="{p["grid"]}" stroke-width="1.5"/>'
    for k in range(13):
        xx = gx0 + gw * k / 12
        body += f'<line x1="{f(xx)}" y1="{gy0}" x2="{f(xx)}" y2="{gy0 + gh}" stroke="{p["grid"]}" stroke-width="1.5"/>'
    weeks = st["weeks"][-52:] or [0]
    peak = max(max(weeks), 1)
    pts = [(gx0 + gw * j / max(len(weeks) - 1, 1), gy0 + gh - gh * 0.9 * w / peak) for j, w in enumerate(weeks)]
    d = "M" + " ".join(f"{f(a)} {f(b)}" for a, b in pts)
    body += (f'<path d="{d} L{f(pts[-1][0])} {gy0 + gh} L{f(pts[0][0])} {gy0 + gh}Z" fill="url(#area)" opacity="0">'
             f'<animate attributeName="opacity" from="0" to="1" begin="1.2s" dur="1s" fill="freeze"/></path>'
             f'<path d="{d}" fill="none" stroke="url(#ng)" stroke-width="2.5" stroke-linejoin="round" filter="url(#glow)" '
             f'pathLength="1" stroke-dasharray="1" stroke-dashoffset="1">'
             f'<animate attributeName="stroke-dashoffset" from="1" to="0" begin=".3s" dur="2s" fill="freeze"/></path>')
    j = weeks.index(max(weeks))
    px_, py_ = pts[j]
    body += (f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="2.2s" dur=".4s" fill="freeze"/>'
             f'<circle cx="{f(px_)}" cy="{f(py_)}" r="5" fill="{p["a2"]}" filter="url(#glow)"/>'
             f'<circle cx="{f(px_)}" cy="{f(py_)}" r="5" fill="none" stroke="{p["a2"]}">'
             f'<animate attributeName="r" values="5;16" dur="1.6s" repeatCount="indefinite"/>'
             f'<animate attributeName="opacity" values="1;0" dur="1.6s" repeatCount="indefinite"/></circle>'
             f'<text x="{f(min(max(px_, gx0 + 60), gx0 + gw - 60))}" y="{f(max(py_ - 14, gy0 + 12))}" text-anchor="middle" class="m" '
             f'font-size="11" fill="{p["a2"]}">PEAK {max(weeks)}/wk</text></g>')
    body += (f'<rect x="{gx0}" y="{gy0}" width="2" height="{gh}" fill="{p["a1"]}" opacity=".5">'
             f'<animate attributeName="x" values="{gx0};{gx0 + gw}" dur="5s" repeatCount="indefinite"/></rect>'
             f'<text x="{gx0}" y="{oy + oh - 10}" class="m" font-size="11" fill="{p["dim"]}">-52 wk</text>'
             f'<text x="{gx0 + gw}" y="{oy + oh - 10}" text-anchor="end" class="m" font-size="11" fill="{p["dim"]}">now</text>')

    # Languages
    lx, lw = 790, W - 30 - 790
    body += (f'<rect x="{lx}" y="{oy}" width="{lw}" height="{oh}" rx="10" fill="{p["panel"]}" stroke="{p["line"]}"/>'
             f'<text x="{lx + 20}" y="{oy + 28}" class="m" font-size="12" font-weight="700" fill="{p["text"]}" letter-spacing="2">'
             f'LANGUAGES <tspan fill="{p["dim"]}" font-weight="400">// public code</tspan></text>')
    cols = [p["a1"], p["a2"], p["a3"], p["ok"], p["warn"], p["err"]]
    langs = st["languages"][:6]
    bar_w = lw - 40
    for k, (name, pct) in enumerate(langs):
        yy = oy + 62 + k * 36
        col = cols[k % len(cols)]
        bw = max(bar_w * pct / 100, 4)
        body += (f'<text x="{lx + 20}" y="{yy}" class="m" font-size="13" fill="{p["text"]}">{esc(name)}</text>'
                 f'<text x="{lx + lw - 20}" y="{yy}" text-anchor="end" class="m" font-size="13" fill="{col}">{pct:.1f}%</text>'
                 f'<rect x="{lx + 20}" y="{yy + 8}" width="{bar_w}" height="7" rx="3.5" fill="{p["bg2"]}"/>'
                 f'<rect x="{lx + 20}" y="{yy + 8}" width="0" height="7" rx="3.5" fill="{col}" filter="url(#glow)">'
                 f'<animate attributeName="width" from="0" to="{f(bw)}" begin="{.4 + k * .15}s" dur="1.2s" fill="freeze" '
                 f'calcMode="spline" keySplines=".2 .8 .2 1" keyTimes="0;1"/></rect>')
    body += (f'<text x="{W - 34}" y="{H - 8}" text-anchor="end" class="m" font-size="10.5" fill="{p["dim"]}" letter-spacing="1">'
             f'LAST SYNC {esc(st["updated"])} · refreshed daily by GitHub Actions</text>')
    return doc(W, H, "GitHub telemetry", body, defs)


def footer(p, c):
    W, H = 1200, 130
    defs = (f'<linearGradient id="wv" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{p["a1"]}" stop-opacity="0"/>'
            f'<stop offset=".3" stop-color="{p["a1"]}"/><stop offset=".7" stop-color="{p["a2"]}"/>'
            f'<stop offset="1" stop-color="{p["a2"]}" stop-opacity="0"/></linearGradient>')
    body = ""
    for k, (amp, per, dur, op) in enumerate([(16, 200, 6, 1), (10, 140, 4, .5), (22, 300, 9, .3)]):
        d = "M" + " L".join(f"{x} {f(40 + amp * math.sin(2 * math.pi * x / per))}" for x in range(-per, W + 1, 10))
        body += (f'<path d="{d}" fill="none" stroke="url(#wv)" stroke-width="{2.2 - k * .5}" opacity="{op}" filter="url(#glow)">'
                 f'<animateTransform attributeName="transform" type="translate" from="0 0" to="{per} 0" dur="{dur}s" repeatCount="indefinite"/></path>')
    body += (f'<text x="{W / 2}" y="98" text-anchor="middle" class="m" font-size="15" fill="{p["text"]}" letter-spacing="4">'
             f'<tspan fill="{p["a2"]}">//</tspan> END OF TRANSMISSION <tspan fill="{p["a2"]}">//</tspan></text>'
             f'<text x="{W / 2}" y="120" text-anchor="middle" class="m" font-size="11.5" fill="{p["dim"]}" letter-spacing="1.5">'
             f'thanks for stopping by · every graphic here is generated by build.py</text>')
    return doc(W, H, "End of transmission", body, defs)


# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------
def token():
    for k in ("GH_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(k):
            return os.environ[k]
    try:
        return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return None


QUERY = """query($login:String!){user(login:$login){
  repositories(ownerAffiliations:OWNER, privacy:PUBLIC, isFork:false, first:100){
    totalCount nodes{ name stargazerCount languages(first:10, orderBy:{field:SIZE, direction:DESC}){ edges{ size node{ name } } } } }
  contributionsCollection{ contributionCalendar{ totalContributions weeks{ contributionDays{ date contributionCount } } } }
}}"""


def fetch_stats(c):
    tok = token()
    if not tok:
        raise RuntimeError("no GitHub token")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": c["login"]}}).encode(),
        headers={"Authorization": f"bearer {tok}", "Content-Type": "application/json", "User-Agent": "profile-build"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise RuntimeError(data["errors"])
    u = data["data"]["user"]
    langs = {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            name = c["language_names"].get(e["node"]["name"], e["node"]["name"])
            langs[name] = langs.get(name, 0) + e["size"]
    total = sum(langs.values()) or 1
    languages = sorted(((k, 100 * v / total) for k, v in langs.items()), key=lambda kv: -kv[1])
    cal = u["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    counts = [d["contributionCount"] for d in days]
    longest = run = 0
    for n in counts:
        run = run + 1 if n else 0
        longest = max(longest, run)
    current = 0
    idx = len(counts) - 1
    if counts and counts[idx] == 0:
        idx -= 1  # today has not finished yet
    while idx >= 0 and counts[idx]:
        current += 1
        idx -= 1
    return {
        "contributions": cal["totalContributions"],
        "current_streak": current,
        "longest_streak": longest,
        "active_days": sum(1 for n in counts if n),
        "repos": u["repositories"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
        "weeks": [sum(d["contributionCount"] for d in w["contributionDays"]) for w in cal["weeks"]],
        "languages": [[k, round(v, 1)] for k, v in languages],
        "updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    }


# --------------------------------------------------------------------------
# README and workflow
# --------------------------------------------------------------------------
def pic(name, alt, width="100%"):
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="assets/{name}-dark.svg">'
            f'<source media="(prefers-color-scheme: light)" srcset="assets/{name}-light.svg">'
            f'<img alt="{esc(alt)}" src="assets/{name}-dark.svg" width="{width}"></picture>')


def readme(c):
    site = c["site"]
    login = c["login"]
    snake = f"https://raw.githubusercontent.com/{login}/{login}/output"
    parts = [
        "<!-- Generated by build.py. Edit CONFIG in build.py and run it, rather than editing this file. -->",
        f'<div align="center">\n\n{pic("hero", "Jihan Lee: algorithms, maths and the machines they run on")}\n',
        f'<a href="{site}">{pic("btn-portfolio", "Portfolio", "31%")}</a>&nbsp;'
        f'<a href="{site}/control.html">{pic("btn-control", "Control room", "31%")}</a>&nbsp;'
        f'<a href="{site}/projects.html">{pic("btn-projects", "Projects", "31%")}</a>\n',
        f'<br>{pic("sec-01", "01 whoami")}\n',
        f'{pic("terminal", "About Jihan")}\n',
        f'<br>{pic("sec-02", "02 control room")}\n',
        f'<a href="{site}/control.html">{pic("control", "Animated PLC colour sorter with Structured Text")}</a>\n',
        f'<br>{pic("sec-03", "03 stack")}\n',
        f'{pic("stack", "Tech stack")}\n',
        f'<br>{pic("sec-04", "04 featured builds")}\n',
    ]
    cards = []
    for i, proj in enumerate(c["projects"]):
        href = f"https://github.com/{login}/{proj['repo']}" if proj["repo"] else site + proj.get("link", "")
        cards.append(f'<a href="{href}">{pic(f"card-{i + 1}", proj["title"], "49%")}</a>')
    for i in range(0, len(cards), 2):
        parts.append("&nbsp;".join(cards[i:i + 2]) + "\n")
    parts += [
        f'<br>{pic("sec-05", "05 telemetry")}\n',
        f'{pic("stats", "GitHub stats")}\n',
        f'<picture><source media="(prefers-color-scheme: dark)" srcset="{snake}/snake-dark.svg">'
        f'<source media="(prefers-color-scheme: light)" srcset="{snake}/snake-light.svg">'
        f'<img alt="Snake eating the contribution graph" src="{snake}/snake-dark.svg" width="100%"></picture>\n',
        f'{pic("footer", "End of transmission")}\n',
        "</div>\n",
    ]
    return "\n".join(parts)


def workflow(theme):
    d, l = THEMES[theme]["dark"], THEMES[theme]["light"]
    dots_d = ",".join([d["panel"]] + [mix(d["panel"], d["a1"], t) for t in (.3, .55, .8, 1)])
    dots_l = ",".join([l["bg2"]] + [mix(l["bg2"], l["a1"], t) for t in (.3, .55, .8, 1)])
    return f"""# Generated by build.py.
name: Refresh profile

on:
  schedule:
    - cron: "17 3 * * *"
  workflow_dispatch:
  push:
    branches: [main]

permissions:
  contents: write

concurrency:
  group: profile
  cancel-in-progress: true

jobs:
  refresh:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Rebuild images with fresh stats
        env:
          GH_TOKEN: ${{{{ secrets.GITHUB_TOKEN }}}}
        run: python build.py

      - name: Commit if anything changed
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add -A
          git diff --cached --quiet || (git commit -m "Refresh profile stats" && git push)

      - name: Draw the contribution snake
        uses: Platane/snk/svg-only@v3
        with:
          github_user_name: ${{{{ github.repository_owner }}}}
          outputs: |
            dist/snake-light.svg?color_snake={l["a2"]}&color_dots={dots_l}
            dist/snake-dark.svg?palette=github-dark&color_snake={d["a2"]}&color_dots={dots_d}

      - name: Publish the snake to the output branch
        uses: crazy-max/ghaction-github-pages@v4
        with:
          target_branch: output
          build_dir: dist
          commit_message: Update snake
        env:
          GITHUB_TOKEN: ${{{{ secrets.GITHUB_TOKEN }}}}
"""


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--theme", choices=sorted(THEMES))
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()
    c = CONFIG
    theme = args.theme or c["theme"]

    stats_path = ROOT / "stats.json"
    st = None
    if not args.offline:
        try:
            st = fetch_stats(c)
            stats_path.write_text(json.dumps(st, indent=2), encoding="utf-8")
            print("stats: fetched from GitHub")
        except Exception as e:  # keep the last good numbers
            print(f"stats: fetch failed ({e}), using stats.json")
    if st is None:
        st = json.loads(stats_path.read_text(encoding="utf-8"))

    ASSETS.mkdir(exist_ok=True)
    for mode in ("dark", "light"):
        p = THEMES[theme][mode]
        out = {
            "hero": hero(p, c),
            "terminal": terminal(p, c),
            "control": control_room(p, c),
            "stack": stack(p, c),
            "stats": stats_card(p, c, st),
            "footer": footer(p, c),
            "btn-portfolio": button(p, "PORTFOLIO", "◆"),
            "btn-control": button(p, "CONTROL ROOM", "▶"),
            "btn-projects": button(p, "PROJECTS", "▤"),
            "sec-01": section(p, "01", "WHOAMI", "$ neofetch --profile"),
            "sec-02": section(p, "02", "CONTROL ROOM", "a PLC scan cycle sorting parts by colour. click to play the real one"),
            "sec-03": section(p, "03", "STACK", "modules installed in the rack"),
            "sec-04": section(p, "04", "FEATURED BUILDS", "things that exist and run"),
            "sec-05": section(p, "05", "TELEMETRY", "live from the GitHub API"),
        }
        for i, proj in enumerate(c["projects"]):
            out[f"card-{i + 1}"] = card(p, c, i, proj)
        for name, svg in out.items():
            (ASSETS / f"{name}-{mode}.svg").write_text(svg, encoding="utf-8")
    (ROOT / "README.md").write_text(readme(c), encoding="utf-8")
    wf = ROOT / ".github" / "workflows"
    wf.mkdir(parents=True, exist_ok=True)
    (wf / "refresh.yml").write_text(workflow(theme), encoding="utf-8")
    print(f"built {len(out) * 2} images with the '{theme}' theme")


if __name__ == "__main__":
    main()
