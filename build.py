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
    "theme": "panel",
    # "classic" is a markdown README with live widgets. "full" and "simple" use the drawn SVG panels.
    "style": "classic",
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
        ("Consulting", "Programming consultant for Tonbridge School's CanSat 2027 team"),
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
    # Only projects that exist, in this order. A project with "repo": None is private:
    # its card shows "note" and links to "link" instead of GitHub.
    "projects": [
        {"title": "Lemma", "tag": "PLATFORM", "repo": None,
         "note": "PRIVATE – AVAILABLE ON REQUEST", "link": "https://jhleez1.github.io/projects.html",
         "desc": "Olympiad practice site for BIO, Perse, BMO and BPhO. 69 original problems, "
                 "a wasmtime-sandboxed judge that marks Python against hidden tests, and teacher marking.",
         "stack": ["Python", "Django", "WebAssembly"]},
        {"title": "PLC Sudoku Solver", "tag": "AUTOMATION",
         "repo": "plc-sudoku-solver",
         "desc": "Backtracking Sudoku solver running on a B&R PLC. PLCs have no recursion, "
                 "so it keeps its own stack of board states. Loads puzzles from a file and shows the result over VNC.",
         "stack": ["Structured Text", "B&R"]},
        {"title": "st-tidy", "tag": "TOOLING", "repo": "st-tidy",
         "desc": "Formatter and linter for IEC 61131-3 Structured Text, "
                 "for B&R, CODESYS and TwinCAT projects.",
         "stack": ["Python", "Parsing", "IEC 61131-3"]},
        {"title": "conveyor-sorter", "tag": "AUTOMATION", "repo": "conveyor-sorter",
         "desc": "Colour-sorting conveyor written in B&R Structured Text, "
                 "with a browser simulator to drive it.",
         "stack": ["Structured Text", "JavaScript"]},
        {"title": "Space-Sim", "tag": "SIMULATION", "repo": "Space-Sim",
         "desc": "Explore planets and stars in 3D, with information on each, "
                 "and watch their orbits play out in the browser.",
         "stack": ["JavaScript", "Three.js", "WebGL"]},
        {"title": "revise", "tag": "APP", "repo": "revise",
         "desc": "Offline flashcards with spaced repetition and a focus timer.",
         "stack": ["JavaScript", "Offline-first"]},
    ],
    # GitHub reads B&R files as other languages. They are all Structured Text.
    "language_names": {"Smalltalk": "Structured Text", "Standard ML": "Structured Text",
                       "xBase": "Structured Text"},
}

THEMES = {
    "neonled": {
        "dark": dict(bg="#070a12", bg2="#0c1222", panel="#0c1222", line="#1d2a44", grid="#121a2e",
                     text="#e6f1ff", dim="#7f92b8", a1="#00e5ff", a2="#ff5fd8", a3="#8b5cff",
                     ok="#39ff88", warn="#ffb020", err="#ff4d6d", led1="#00e5ff", led2="#ff2bd6", disp="#05070d"),
        "light": dict(bg="#eef2fa", bg2="#e2e8f4", panel="#e2e8f4", line="#c5cfe3", grid="#d8dff0",
                      text="#0d1526", dim="#56688c", a1="#0284c7", a2="#c026d3", a3="#6d28d9",
                      ok="#059669", warn="#d97706", err="#e11d48", led1="#00e5ff", led2="#ff2bd6", disp="#05070d"),
    },
    "panel": {
        "dark": dict(bg="#121416", bg2="#191c1f", panel="#191c1f", line="#2d3136", grid="#202327",
                     text="#e9e7e2", dim="#8c9197", a1="#ffa62b", a2="#79b0ff", a3="#3d8bff",
                     ok="#39d86a", warn="#ffc93c", err="#ff4b3e"),
        "light": dict(bg="#efeeea", bg2="#e4e2dd", panel="#e4e2dd", line="#c6c3bc", grid="#d9d7d1",
                      text="#1b1d20", dim="#5f646a", a1="#d27300", a2="#1f5fbf", a3="#1d6fd6",
                      ok="#13893b", warn="#a87900", err="#cf2a1d"),
    },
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
    """A flat panel with a screw in each corner. No gradients."""
    body = (f'<rect width="{w}" height="{h}" rx="8" fill="{p["bg"]}"/>'
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="8" fill="none" stroke="{p["line"]}"/>')
    for sx, sy in ((12, 12), (w - 12, 12), (12, h - 12), (w - 12, h - 12)):
        body += (f'<circle cx="{sx}" cy="{sy}" r="4" fill="{p["bg2"]}" stroke="{p["line"]}"/>'
                 f'<path d="M{sx - 2.4} {sy + 1.2}L{sx + 2.4} {sy - 1.2}" stroke="{p["dim"]}" stroke-width="1"/>')
    return "", body


def led(x, y, color, r=4.5, blink=None, begin="0s"):
    anim = ""
    if blink:
        anim = (f'<animate attributeName="opacity" values="1;1;.15;.15" keyTimes="0;.5;.5;1" '
                f'dur="{blink}s" begin="{begin}" repeatCount="indefinite"/>')
    return (f'<g>{anim}<circle cx="{f(x)}" cy="{f(y)}" r="{f(r * 1.9)}" fill="{color}" opacity=".16"/>'
            f'<circle cx="{f(x)}" cy="{f(y)}" r="{r}" fill="{color}"/>'
            f'<circle cx="{f(x - r * .3)}" cy="{f(y - r * .3)}" r="{f(r * .3)}" fill="#fff" opacity=".45"/></g>')


# 5x7 dot-matrix letters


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


# --------------------------------------------------------------------------
# Images
# --------------------------------------------------------------------------
BOARD254 = ("[[0, 0, 0, 2, 6, 0, 7, 0, 1],[6, 8, 0, 0, 7, 0, 0, 9, 0],[1, 9, 0, 0, 0, 4, 5, 0, 0],"
            "[8, 2, 0, 1, 0, 0, 0, 4, 0],[0, 0, 4, 6, 0, 2, 9, 0, 0],[0, 5, 0, 0, 0, 3, 0, 2, 8],"
            "[0, 0, 9, 3, 0, 0, 0, 7, 4],[0, 4, 0, 0, 5, 0, 0, 3, 6],[7, 0, 3, 0,1, 8, 0, 0, 0]]")


def solve_sudoku(text):
    """Same rules as the PLC solver: row, column and box, filled by backtracking."""
    digits = [int(ch) for ch in text if ch.isdigit()]
    g = [digits[r * 9:r * 9 + 9] for r in range(9)]

    def ok(r, c, n):
        if n in g[r] or any(g[i][c] == n for i in range(9)):
            return False
        br, bc = r // 3 * 3, c // 3 * 3
        return all(g[br + i][bc + j] != n for i in range(3) for j in range(3))

    def bt():
        for r in range(9):
            for c in range(9):
                if g[r][c] == 0:
                    for n in range(1, 10):
                        if ok(r, c, n):
                            g[r][c] = n
                            if bt():
                                return True
                            g[r][c] = 0
                    return False
        return True

    puzzle = [row[:] for row in g]
    bt()
    return puzzle, g


GLYPHS = {
    "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    " ": ["00000"] * 7,
}

# 7-segment digits: segments a b c d e f g


SEG = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd",
       "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg"}


def seven_seg(x, y, w, h, ch, on, off, t=None):
    """One 7-segment digit with its top-left at (x, y). Unlit segments are drawn faintly, like a real display."""
    s = max(w * .16, 1.6)  # segment thickness
    g = s * .35
    hw, hh = w, h / 2
    segs = {
        "a": (x + g, y, hw - 2 * g, s, "h"), "g": (x + g, y + hh - s / 2, hw - 2 * g, s, "h"),
        "d": (x + g, y + h - s, hw - 2 * g, s, "h"),
        "f": (x, y + g, s, hh - 2 * g, "v"), "b": (x + w - s, y + g, s, hh - 2 * g, "v"),
        "e": (x, y + hh + g, s, hh - 2 * g, "v"), "c": (x + w - s, y + hh + g, s, hh - 2 * g, "v"),
    }

    def poly(sx, sy, sw, sh, o):
        k = s / 2
        if o == "h":
            pts = [(sx + k, sy), (sx + sw - k, sy), (sx + sw, sy + k), (sx + sw - k, sy + sh), (sx + k, sy + sh), (sx, sy + k)]
        else:
            pts = [(sx + k, sy), (sx + sw, sy + k), (sx + sw, sy + sh - k), (sx + k, sy + sh), (sx, sy + sh - k), (sx, sy + k)]
        return "M" + "L".join(f"{f(round(a, 1))} {f(round(b, 1))}" for a, b in pts) + "Z"

    lit = SEG.get(ch, "")
    ghost = "".join(poly(*segs[k]) for k in "abcdefg")
    out = f'<path d="{ghost}" fill="{off}"/>'
    if lit:
        out += f'<path d="{"".join(poly(*segs[k]) for k in lit)}" fill="{on}"{t or ""}/>'
    return out


def seven_seg_text(x, y, w, h, text, on, off, gap=None):
    gap = gap if gap is not None else w * .45
    out, cx = "", x
    for ch in text:
        if ch in ",.":
            out += f'<rect x="{f(cx - gap * .6)}" y="{f(y + h - w * .16)}" width="{f(w * .16)}" height="{f(w * .16)}" fill="{on}"/>'
            continue
        out += seven_seg(cx, y, w, h, ch, on, off)
        cx += w + gap
    return out, cx - gap


def name_block(p, c, style, x, y, w, h):
    """The name, drawn without the dot-matrix sign. x, y, w, h is the space it fills."""
    name = c["name"]
    if style == "type":
        # Plain heavy lettering with a small handle above it
        return (f'<text x="{x}" y="{y + 18}" class="m" font-size="14" fill="{p["a1"]}" letter-spacing="3">@{esc(c["login"])}</text>'
                f'<text x="{x - 4}" y="{y + h - 8}" class="s" font-size="96" font-weight="800" letter-spacing="1" '
                f'fill="{p["text"]}">{esc(name)}</text>')
    if style == "neon":
        # A neon-tube sign: a glowing tube with a bright core, on a dark backing board
        tube = p.get("led1", p["a1"])
        return (f'<filter id="tube" x="-20%" y="-40%" width="140%" height="180%"><feGaussianBlur stdDeviation="5"/></filter>'
                f'<rect x="{x}" y="{y}" width="{f(w)}" height="{f(h)}" rx="6" fill="{p.get("disp", "#141619")}" stroke="{p["line"]}" stroke-width="3"/>'
                f'<g class="s" font-size="84" font-weight="700" letter-spacing="6" fill="none" stroke-linejoin="round">'
                f'<text x="{x + 28}" y="{y + h - 30}" stroke="{tube}" stroke-width="7" opacity=".55" filter="url(#tube)">{esc(name)}</text>'
                f'<text x="{x + 28}" y="{y + h - 30}" stroke="{tube}" stroke-width="3.2">{esc(name)}</text>'
                f'<text x="{x + 28}" y="{y + h - 30}" stroke="#f4feff" stroke-width="1" opacity=".9">{esc(name)}</text></g>')
    if style == "plate":
        # An engraved metal rating plate, like the one riveted to a machine
        metal, ink = "#c7cbd0", "#24272b"
        out = (f'<rect x="{x}" y="{y}" width="{f(w)}" height="{f(h)}" rx="5" fill="{metal}" stroke="#8d9298" stroke-width="2"/>'
               f'<rect x="{x + 6}" y="{y + 6}" width="{f(w - 12)}" height="{f(h - 12)}" rx="3" fill="none" stroke="#9ea3a9"/>')
        for sx, sy in ((x + 16, y + 16), (x + w - 16, y + 16), (x + 16, y + h - 16), (x + w - 16, y + h - 16)):
            out += (f'<circle cx="{f(sx)}" cy="{f(sy)}" r="5" fill="#a7acb2" stroke="#7d8288"/>'
                    f'<path d="M{f(sx - 3)} {f(sy)}H{f(sx + 3)}M{f(sx)} {f(sy - 3)}V{f(sy + 3)}" stroke="#666b71" stroke-width="1.2"/>')
        out += (f'<text x="{x + 36}" y="{y + 36}" class="m" font-size="12" font-weight="700" fill="{ink}" letter-spacing="2.5">'
                f'TYPE JHLEEZ1   ·   REV 2026   ·   MADE IN UK</text>'
                f'<text x="{x + 34}" y="{y + h - 22}" class="s" font-size="76" font-weight="800" fill="{ink}" letter-spacing="3">{esc(name)}</text>')
        return out
    raise ValueError(style)


def hero(p, c):
    W, H = 1200, 400
    _, body = backdrop(p, W, H)
    # LED displays sit behind dark glass in both GitHub themes
    disp, amber, green = p.get("disp", "#141619"), p.get("led1", "#ffa62b"), p.get("led2", "#39d86a")
    off = mix(disp, amber, .13)

    # Name on a dot-matrix display. Columns light up left to right once, like the sign powering on.
    text = c["name"]
    pitch, r = 12.6, 4.7
    cols = len(text) * 6 - 1
    dx, dy = 70, 70
    pad = 16
    dw, dh = cols * pitch + 2 * pad, 7 * pitch + 2 * pad
    style = c.get("name_style", "led")
    if style == "led":
        body += (f'<rect x="{dx - pad}" y="{dy - pad}" width="{f(dw)}" height="{f(dh)}" rx="4" fill="{disp}" stroke="{p["line"]}" stroke-width="3"/>')
        lit_cols = {}
        for i, ch in enumerate(text):
            for row, bits in enumerate(GLYPHS.get(ch, GLYPHS[" "])):
                for k, b in enumerate(bits):
                    col = i * 6 + k
                    x, y = dx + col * pitch + pitch / 2, dy + row * pitch + pitch / 2
                    if b == "1":
                        lit_cols.setdefault(col, []).append((x, y))
                    else:
                        body += f'<circle cx="{f(x)}" cy="{f(y)}" r="{r}" fill="{off}"/>'
            if i < len(text) - 1:  # spacer column
                col = i * 6 + 5
                for row in range(7):
                    body += f'<circle cx="{f(dx + col * pitch + pitch / 2)}" cy="{f(dy + row * pitch + pitch / 2)}" r="{r}" fill="{off}"/>'
        for col, pts in sorted(lit_cols.items()):
            dots = "".join(f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r * 1.7)}" fill="{amber}" opacity=".18"/>'
                           f'<circle cx="{f(x)}" cy="{f(y)}" r="{r}" fill="{amber}"/>' for x, y in pts)
            body += (f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{f(.3 + col * .03)}s" dur=".05s" fill="freeze"/>'
                     f'{dots}</g>')

    else:
        body += name_block(p, c, style, dx - pad, dy - pad, dw, dh)

    sub_y = dy + dh + 18
    body += (f'<text x="{dx - pad}" y="{sub_y + 26}" class="s" font-size="22" fill="{p["text"]}">'
             f'Algorithms, maths and the machines they run on.</text>'
             f'<text x="{dx - pad}" y="{sub_y + 62}" class="m" font-size="14" fill="{p["dim"]}" letter-spacing="1">'
             + "  ·  ".join(esc(r_) for r_ in c["roles"][:2]) + '</text>')
    years = dt.date.today().year - c["since"]
    facts = [("PWR", p["ok"], None), ("RUN", p["ok"], 1.6), (f"YEAR 12 · UK", None, None),
             ("ENGLISH / 한국어", None, None), (f"CODING SINCE {c['since']}", None, None)]
    fx = dx - pad + 6
    fy = H - 52
    for label, col, blink in facts:
        if col:
            body += led(fx, fy - 4, col, 4, blink)
            body += f'<text x="{fx + 12}" y="{fy}" class="m" font-size="12" font-weight="700" fill="{p["dim"]}" letter-spacing="1.5">{label}</text>'
            fx += 76
        else:
            body += f'<text x="{fx}" y="{fy}" class="m" font-size="12" fill="{p["dim"]}" letter-spacing="1.5">{esc(label)}</text>'
            fx += sum(2 if ord(ch) > 0x2000 else 1 for ch in label) * (12 * CW + 1.5) + 34

    # The PLC solver's board254 on 7-segment digits, filling itself in
    puzzle, solved = solve_sudoku(BOARD254)
    cs, gx, gy = 30, 850, 48
    period, step, hold = 13.0, 0.085, 4.0
    body += (f'<rect x="{gx - 12}" y="{gy - 12}" width="{9 * cs + 24}" height="{9 * cs + 24}" rx="4" '
             f'fill="{disp}" stroke="{p["line"]}" stroke-width="3"/>')
    for k in range(10):
        thick = k % 3 == 0
        col = "#6b7077" if thick else "#33373c"
        sw = 1.6 if thick else .8
        body += (f'<line x1="{gx}" y1="{gy + k * cs}" x2="{gx + 9 * cs}" y2="{gy + k * cs}" stroke="{col}" stroke-width="{sw}"/>'
                 f'<line x1="{gx + k * cs}" y1="{gy}" x2="{gx + k * cs}" y2="{gy + 9 * cs}" stroke="{col}" stroke-width="{sw}"/>')
    empties = [(r_, cc) for r_ in range(9) for cc in range(9) if puzzle[r_][cc] == 0]
    fill_end = 0.8 + len(empties) * step
    fade = fill_end + hold
    cur = [(0, gx), (0.8, gx)]
    cur_y = [(0, gy), (0.8, gy)]
    for i, (r_, cc) in enumerate(empties):
        t = 0.8 + i * step
        cur.append((t, gx + cc * cs))
        cur_y.append((t, gy + r_ * cs))
    vx, kx = keytimes(cur, period)
    vy, ky = keytimes(cur_y, period)
    body += (f'<rect x="{gx}" y="{gy}" width="{cs}" height="{cs}" fill="none" stroke="{green}" stroke-width="1.5">'
             f'<animate attributeName="x" calcMode="discrete" values="{vx}" keyTimes="{kx}" dur="{period}s" repeatCount="indefinite"/>'
             f'<animate attributeName="y" calcMode="discrete" values="{vy}" keyTimes="{ky}" dur="{period}s" repeatCount="indefinite"/>'
             f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;{f(fill_end / period)};{f((fill_end + .1) / period)};1" '
             f'dur="{period}s" repeatCount="indefinite"/></rect>')
    ghost = mix(disp, amber, .09)
    dw_, dh_ = 11, 19
    for r_ in range(9):
        for cc in range(9):
            x, y = gx + cc * cs + (cs - dw_) / 2, gy + r_ * cs + (cs - dh_) / 2
            if puzzle[r_][cc]:
                body += seven_seg(x, y, dw_, dh_, str(puzzle[r_][cc]), amber, ghost)
            else:
                t = 0.8 + empties.index((r_, cc)) * step
                anim = (f' opacity="0"><animate attributeName="opacity" values="0;0;1;1;0;0" '
                        f'keyTimes="0;{f(t / period)};{f((t + .02) / period)};{f(fade / period)};{f((fade + .3) / period)};1" '
                        f'dur="{period}s" repeatCount="indefinite"/></path')
                seg = seven_seg(x, y, dw_, dh_, str(solved[r_][cc]), green, ghost, anim)
                body += seg.replace("</path/>", "</path>")
    body += (f'<text x="{gx + 9 * cs / 2}" y="{gy + 9 * cs + 36}" text-anchor="middle" class="m" font-size="12" '
             f'fill="{p["dim"]}">board254.txt from my PLC Sudoku solver</text>')
    return doc(W, H, f"{c['name']}: {c['roles'][0]}", body)


def section(p, num, title, sub):
    W, H = 1200, 64
    tw = len(title) * 15 * CW * 1.25 + 22
    body = (
        f'<text x="2" y="30" class="m" font-size="15" font-weight="700" fill="{p["text"]}" letter-spacing="3.5">{esc(title.upper())}</text>'
        f'<line x1="{f(tw)}" y1="25" x2="{W - 2}" y2="25" stroke="{p["line"]}" stroke-width="1"/>'
        f'<text x="2" y="54" class="s" font-size="14" fill="{p["dim"]}">{esc(sub)}</text>'
    )
    return doc(W, H, title, body)


def button(p, label, icon):
    """A panel push-button: an illuminated square and an engraved label."""
    W, H = 300, 58
    col = {"◆": p["ok"], "▶": p["a1"], "▤": p["a3"]}.get(icon, p["a1"])
    body = (f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="6" fill="{p["bg"]}" stroke="{p["line"]}"/>'
            f'<rect x="14" y="13" width="32" height="32" rx="4" fill="{p["bg2"]}" stroke="{p["line"]}"/>'
            f'<rect x="19" y="18" width="22" height="22" rx="2" fill="{col}" opacity=".9"/>'
            f'<rect x="19" y="18" width="22" height="7" rx="2" fill="#fff" opacity=".18"/>'
            f'<text x="62" y="35" class="m" font-size="15" font-weight="700" fill="{p["text"]}" letter-spacing="2.5">{esc(label)}</text>')
    return doc(W, H, label, body)


def terminal(p, c):
    """About: a status panel. Each line has its own indicator, and they switch on in turn."""
    W = 1200
    about = c["about"]
    rh = 34
    H = 60 + len(about) * rh + 30
    _, body = backdrop(p, W, H)

    # A plain DIP chip, as it would look on a board
    gx, gy = 190, H / 2
    bw, bh = 150, 230
    pins = 9
    epoxy = "#1e2023" if p["bg"].startswith("#1") or p["bg"].startswith("#0") else "#2a2c30"
    for k in range(pins):
        y = gy - bh / 2 + 22 + k * (bh - 44) / (pins - 1)
        body += (f'<rect x="{gx - bw / 2 - 16}" y="{f(y - 4)}" width="16" height="8" fill="#a9adb3"/>'
                 f'<rect x="{gx + bw / 2}" y="{f(y - 4)}" width="16" height="8" fill="#a9adb3"/>')
    body += (f'<rect x="{gx - bw / 2}" y="{gy - bh / 2}" width="{bw}" height="{bh}" rx="5" fill="{epoxy}" stroke="{p["line"]}"/>'
             f'<path d="M{gx - 14} {gy - bh / 2}A14 14 0 0 0 {gx + 14} {gy - bh / 2}" fill="{p["bg"]}" stroke="{p["line"]}"/>'
             f'<circle cx="{gx - bw / 2 + 18}" cy="{gy - bh / 2 + 22}" r="5" fill="#141517" stroke="#3a3d42"/>'
             f'<text x="{gx}" y="{gy - 8}" text-anchor="middle" class="m" font-size="21" font-weight="700" fill="#d9d9d6" letter-spacing="2">JHLEEZ1</text>'
             f'<text x="{gx}" y="{gy + 16}" text-anchor="middle" class="m" font-size="11" fill="#8d9096" letter-spacing="1">B&amp;R · S7 · PY</text>'
             f'<text x="{gx}" y="{gy + 34}" text-anchor="middle" class="m" font-size="11" fill="#8d9096" letter-spacing="1">UK 2612</text>')

    ix, kx = 400, 560
    fs = min(17, (W - 40 - kx) / (max(len(v) for _, v in about) * CW))
    for i, (k, v) in enumerate(about):
        y = 60 + i * rh
        learning = k.lower() in ("learning", "building")
        col = p["a1"] if learning else p["ok"]
        t0 = .4 + i * .12
        body += (f'<g opacity=".25"><animate attributeName="opacity" from=".25" to="1" begin="{f(t0)}s" dur=".01s" fill="freeze"/>'
                 f'{led(ix, y - 5, col, 4.2, 1.2 if learning else None)}</g>'
                 f'<text x="{ix + 18}" y="{y}" class="m" font-size="13" font-weight="700" fill="{p["dim"]}" letter-spacing="2">{esc(k.upper())}</text>'
                 f'<text x="{kx}" y="{y}" class="m" font-size="{f(fs)}" fill="{p["text"]}">{esc(v)}</text>')
        if i < len(about) - 1:
            body += f'<line x1="{ix - 10}" y1="{y + 12}" x2="{W - 40}" y2="{y + 12}" stroke="{p["grid"]}"/>'
    return doc(W, H, "About Jihan", body)


ST_CODE = [
    "CASE State OF",
    "  STATE_IDLE:",
    "    IF diStart AND NOT diStop THEN",
    "      State := STATE_RUNNING;",
    "    END_IF;",
    "",
    "  STATE_RUNNING:",
    "    IF diStop THEN",
    "      State := STATE_IDLE;",
    "    END_IF;",
    "",
    "  STATE_FAULT:",
    "    IF NOT diEStop AND diReset THEN",
    "      State := STATE_IDLE;",
    "    END_IF;",
    "END_CASE;",
]
ST_FIRST_LINE = 21  # where this block starts in Cyclic.st


def st_line(p, s):
    import re
    kw = {"CASE", "OF", "IF", "THEN", "END_IF", "END_CASE", "AND", "NOT", "TRUE", "FALSE"}
    out = []
    for tok in re.findall(r"\s+|:=|[A-Za-z_][A-Za-z0-9_]*|.", s):
        if tok.isspace():
            out.append(tok.replace(" ", " "))
            continue
        col = p["text"]
        if tok in kw:
            col = p["a2"]
        elif tok.startswith("STATE_"):
            col = p["a1"]
        elif tok in (":=", ";", ":"):
            col = p["dim"]
        elif tok.startswith(("di", "do", "ai")):
            col = p["warn"]
        out.append(f'<tspan fill="{col}">{esc(tok)}</tspan>')
    return "".join(out)


def control_room(p, c):
    W, H = 1200, 380
    defs, body = backdrop(p, W, H, glow=False)
    # Code panel: the real state machine, with the line the PLC is on highlighted
    px, py, pw = 24, 24, 440
    lh = 17
    body += (f'<rect x="{px}" y="{py}" width="{pw}" height="{H - 48}" rx="10" fill="{p["panel"]}" stroke="{p["line"]}"/>'
             f'<path d="M{px + 10} {py + .5}H{px + pw - 10}A9.5 9.5 0 0 1 {px + pw - .5} {py + 10}V{py + 34}H{px + .5}V{py + 10}A9.5 9.5 0 0 1 {px + 10} {py + .5}Z" fill="{p["bg2"]}"/>'
             f'<text x="{px + 16}" y="{py + 22}" class="m" font-size="12.5" fill="{p["text"]}">Cyclic.st</text>'
             f'<text x="{px + pw - 16}" y="{py + 22}" text-anchor="end" class="m" font-size="11.5" fill="{p["dim"]}">'
             f'State = <tspan fill="{p["ok"]}">STATE_RUNNING</tspan></text>')
    code_y = py + 62
    order = [0, 6, 7, 9, 15]
    step = 0.5
    frames = [(i * step, code_y + ln * lh - 14) for i, ln in enumerate(order)]
    vals, kts = keytimes(frames, len(order) * step)
    body += (f'<rect x="{px + 8}" y="{code_y - 14}" width="{pw - 16}" height="{lh}" rx="3" fill="{p["a1"]}" fill-opacity=".14" '
             f'stroke="{p["a1"]}" stroke-opacity=".45">'
             f'<animate attributeName="y" calcMode="discrete" values="{vals}" keyTimes="{kts}" dur="{f(len(order) * step)}s" repeatCount="indefinite"/></rect>')
    for i, line in enumerate(ST_CODE):
        y = code_y + i * lh
        body += (f'<text x="{px + 16}" y="{y}" class="m" font-size="11" fill="{p["dim"]}" opacity=".6">{i + ST_FIRST_LINE:>2}</text>'
                 f'<text x="{px + 44}" y="{y}" class="m" font-size="13">{st_line(p, line)}</text>')

    # Conveyor, seen from above: red to bin A, blue to bin B, green to the end of the belt
    x0, x1, by = 510, 1160, 160
    v, S, n = 120.0, 1.5, 6
    P = S * n
    red, blue, green = p["err"], p["a3"], p["ok"]
    gates = {0: (780, red, "BIN A · red"), 1: (960, blue, "BIN B · blue")}
    colours = [red, blue, green]
    drop = 80
    end_x = x1 - 10
    defs += (f'<pattern id="belt" width="18" height="26" patternUnits="userSpaceOnUse" y="{by - 13}">'
             f'<rect width="18" height="26" fill="{p["bg2"]}"/><path d="M4 26L14 0" stroke="{p["line"]}" stroke-width="3"/>'
             f'<animateTransform attributeName="patternTransform" type="translate" from="0 0" to="18 0" dur="{f(18 / v)}s" repeatCount="indefinite"/></pattern>')
    body += (f'<text x="{x0 - 10}" y="54" class="m" font-size="12" fill="{p["dim"]}" letter-spacing="1.5">'
             f'conveyor-sorter · simulated</text>'
             f'<rect x="{x0 - 20}" y="{by - 17}" width="{x1 - x0 + 30}" height="34" rx="17" fill="{p["panel"]}" stroke="{p["line"]}"/>'
             f'<rect x="{x0 - 8}" y="{by - 13}" width="{x1 - x0 + 6}" height="26" fill="url(#belt)"/>'
             f'<circle cx="{x0 - 3}" cy="{by}" r="11" fill="{p["panel"]}" stroke="{p["dim"]}"/>'
             f'<circle cx="{x1 - 3}" cy="{by}" r="11" fill="{p["panel"]}" stroke="{p["dim"]}"/>'
             f'<text x="{x1 - 3}" y="{by + 38}" text-anchor="middle" class="m" font-size="11" fill="{p["dim"]}">END · green</text>')
    for k, (gx, col, name) in gates.items():
        arrive = (gx - x0) / v
        push = drop / v
        D = 3 * S
        begin = (k * S + arrive) % D - D
        body += (f'<rect x="{gx - 34}" y="{by + 40}" width="68" height="76" rx="8" fill="{p["bg2"]}" stroke="{col}" stroke-opacity=".7" stroke-dasharray="5 4"/>'
                 f'<text x="{gx}" y="{by + 136}" text-anchor="middle" class="m" font-size="11" fill="{p["dim"]}">{name}</text>'
                 f'<g><rect x="{gx - 3}" y="60" width="6" height="80" fill="{p["dim"]}"/>'
                 f'<rect x="{gx - 18}" y="{by - 24}" width="36" height="8" rx="2" fill="{col}"/>'
                 f'<animateTransform attributeName="transform" type="translate" values="0 0;0 {drop};0 0;0 0" '
                 f'keyTimes="0;{f(push / D)};{f((push + .35) / D)};1" dur="{f(D)}s" begin="{f(begin)}s" repeatCount="indefinite"/></g>'
                 f'<rect x="{gx - 13}" y="66" width="26" height="52" rx="4" fill="{p["panel"]}" stroke="{p["line"]}"/>'
                 f'<text x="{gx}" y="96" text-anchor="middle" class="m" font-size="9.5" fill="{p["dim"]}">'
                 f'{"RED" if k == 0 else "BLUE"}</text>')
    # Colour sensor
    sx = 610
    pass_t = (sx - x0) / v
    body += (f'<polygon points="{sx},{by - 30} {sx - 12},{by + 13} {sx + 12},{by + 13}" fill="{p["a1"]}" opacity=".08">'
             f'<animate attributeName="opacity" values=".08;.55;.08;.08" keyTimes="0;.08;.3;1" dur="{S}s" '
             f'begin="{f(pass_t - .1 - S * math.ceil(pass_t / S))}s" repeatCount="indefinite"/></polygon>'
             f'<rect x="{sx - 22}" y="{by - 52}" width="44" height="22" rx="4" fill="{p["panel"]}" stroke="{p["a1"]}"/>'
             f'<text x="{sx}" y="{by - 37}" text-anchor="middle" class="m" font-size="10" fill="{p["a1"]}">colour</text>')
    # Parts
    for i in range(n):
        k = i % 3
        if k in gates:
            gx = gates[k][0]
            path = f"M{x0} {by}H{gx}V{by + drop}"
            travel = (gx - x0 + drop) / v
        else:
            path = f"M{x0} {by}H{end_x}"
            travel = (end_x - x0) / v
        tf = travel / P
        body += (f'<g opacity="0"><rect x="-10" y="-10" width="20" height="20" rx="3.5" fill="{colours[k]}" '
                 f'stroke="{p["text"]}" stroke-opacity=".35"/>'
                 f'<animateMotion path="{path}" keyPoints="0;1;1" keyTimes="0;{f(tf)};1" '
                 f'calcMode="linear" dur="{f(P)}s" begin="{f(i * S - P)}s" repeatCount="indefinite"/>'
                 f'<animate attributeName="opacity" values="0;1;1;0;0" keyTimes="0;.03;{f(tf + .02)};{f(tf + .07)};1" '
                 f'dur="{f(P)}s" begin="{f(i * S - P)}s" repeatCount="indefinite"/></g>')
    # Outputs, named as in the program
    ry = H - 40
    body += f'<rect x="{x0 - 20}" y="{ry - 22}" width="{x1 - x0 + 30}" height="34" rx="8" fill="{p["panel"]}" stroke="{p["line"]}"/>'
    hx = x0
    for label, col, blink in [("doMotor", p["ok"], None), ("doLampRun", p["ok"], 1.4),
                              ("doPushRed", red, None), ("doPushBlue", blue, None), ("doLampFault", p["line"], None)]:
        body += led(hx, ry - 5, col, 3.5, blink)
        body += f'<text x="{hx + 12}" y="{ry}" class="m" font-size="12" fill="{p["text"]}">{label}</text>'
        hx += 132
    return doc(W, H, "Conveyor sorter: state machine and simulated belt", body, defs)


def stack(p, c):
    W = 1200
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
            w = len(name) * 15 * CW + 50
            if x + w > max_x:
                x = label_w
                y += 52
            row_items.append((x, y, w, name, learning))
            x += w + 12
        layout.append((group, row_items))
        y += 76
    H = y + 30
    _, body = backdrop(p, W, H)
    for ry in (24, H - 36):
        body += f'<rect x="30" y="{ry}" width="{W - 60}" height="12" rx="2" fill="{p["bg2"]}" stroke="{p["line"]}"/>'
        for sx in range(50, W - 30, 90):
            body += (f'<circle cx="{sx}" cy="{ry + 6}" r="3" fill="{p["bg"]}" stroke="{p["dim"]}"/>')
    rnd = random.Random(4)
    for gi, (group, items) in enumerate(layout):
        gy = items[0][1]
        body += (f'<text x="56" y="{gy + 18}" class="m" font-size="14" font-weight="700" fill="{p["text"]}" letter-spacing="3">{esc(group)}</text>'
                 f'<text x="56" y="{gy + 36}" class="m" font-size="11" fill="{p["dim"]}" letter-spacing="1.5">{len(items)} items</text>')
        for x, y, w, name, learning in items:
            lc = p["a1"] if learning else p["ok"]
            body += f'<rect x="{f(x)}" y="{y}" width="{f(w)}" height="40" rx="4" fill="{p["bg2"]}" stroke="{p["line"]}"/>'
            blink = round(rnd.uniform(.9, 1.6), 2) if learning else None
            body += led(x + 18, y + 20, lc, 3.6, blink)
            body += f'<text x="{f(x + 32)}" y="{y + 25}" class="m" font-size="15" fill="{p["text"]}">{esc(name)}</text>'
    body += (f'<text x="{W - 50}" y="{H - 50}" text-anchor="end" class="m" font-size="11" fill="{p["dim"]}" letter-spacing="1">'
             f'<tspan fill="{p["ok"]}">●</tspan> in use   <tspan fill="{p["a1"]}">●</tspan> learning now</text>')
    return doc(W, H, "Tech stack", body)


def card(p, c, i, proj):
    W, H = 600, 240
    _, body = backdrop(p, W, H)
    private = proj["repo"] is None
    col = p["a1"] if private else p["ok"]
    status = proj.get("note", "PRIVATE") if private else "OPEN SOURCE"
    body += (led(36, 38, col, 4.2) +
             f'<text x="50" y="42" class="m" font-size="11.5" font-weight="700" fill="{p["dim"]}" letter-spacing="1.5">{esc(status)}</text>'
             f'<text x="{W - 30}" y="42" text-anchor="end" class="m" font-size="11.5" fill="{p["dim"]}" letter-spacing="1.5">{esc(proj["tag"])}</text>')
    title_size = 30 if len(proj["title"]) <= 20 else 26
    body += f'<text x="30" y="92" class="s" font-size="{title_size}" font-weight="700" fill="{p["text"]}">{esc(proj["title"])}</text>'
    for j, line in enumerate(wrap(proj["desc"], 62)[:3]):
        body += f'<text x="30" y="{124 + j * 23}" class="s" font-size="15.5" fill="{p["dim"]}">{esc(line)}</text>'
    body += (f'<line x1="30" y1="{H - 50}" x2="{W - 30}" y2="{H - 50}" stroke="{p["grid"]}"/>'
             f'<text x="30" y="{H - 26}" class="m" font-size="12.5" fill="{p["text"]}">{esc(" / ".join(proj["stack"]))}</text>')
    where = f"github.com/{c['login']}/{proj['repo']}" if not private else proj.get("link", "").replace("https://", "")
    body += f'<text x="{W - 30}" y="{H - 26}" text-anchor="end" class="m" font-size="11.5" fill="{p["dim"]}">{esc(where)}</text>'
    return doc(W, H, f"Project: {proj['title']}", body)


def stats_card(p, c, st):
    W, H = 1200, 470
    _, body = backdrop(p, W, H)
    tiles = [("CONTRIBUTIONS", f'{st["contributions"]:,}', "last 12 months")]
    if st["longest_streak"] >= 7:
        tiles.append(("LONGEST STREAK", f'{st["longest_streak"]}', "days in a row"))
    else:
        tiles.append(("OLYMPIAD PROBLEMS", "69", "written for Lemma"))
    tiles += [("PUBLIC REPOS", f'{st["repos"]}', "on GitHub"),
              ("LANGUAGES", f'{len(st["languages"])}', "in public code"),
              ("YEARS CODING", f'{dt.date.today().year - c["since"]}', f'since {c["since"]}')]
    tw = (W - 60 - 4 * 14) / 5
    amber = p["a1"]
    disp = p.get("disp", "#141619")
    led1 = p.get("led1", "#ffa62b")
    for i, (label, val, sub) in enumerate(tiles):
        x = 30 + i * (tw + 14)
        body += (f'<rect x="{f(x)}" y="30" width="{f(tw)}" height="116" rx="4" fill="{p["bg2"]}" stroke="{p["line"]}"/>'
                 f'<text x="{f(x + 16)}" y="54" class="m" font-size="11" font-weight="700" fill="{p["dim"]}" letter-spacing="2">{label}</text>')
        body += f'<rect x="{f(x + 10)}" y="62" width="{f(tw - 20)}" height="50" rx="3" fill="{disp}"/>'
        digits, _ = seven_seg_text(x + 20, 68, 20, 38, val, led1, mix(disp, led1, .09), 8)
        body += digits
        body += f'<text x="{f(x + 16)}" y="132" class="m" font-size="11" fill="{p["dim"]}">{esc(sub)}</text>'

    # Commits per week as an LED bar graph
    ox, oy, ow, oh = 30, 160, 740, 282
    body += (f'<rect x="{ox}" y="{oy}" width="{ow}" height="{oh}" rx="4" fill="{p["bg2"]}" stroke="{p["line"]}"/>'
             f'<text x="{ox + 20}" y="{oy + 28}" class="m" font-size="12" font-weight="700" fill="{p["text"]}" letter-spacing="2">'
             f'COMMITS PER WEEK <tspan fill="{p["dim"]}" font-weight="400">· last 12 months</tspan></text>')
    weeks = (st["weeks"][-52:] or [0])
    peak = max(max(weeks), 1)
    rows = 14
    gx0, gy0 = ox + 22, oy + 50
    px_ = (ow - 44) / len(weeks)
    py_ = (oh - 84) / rows
    rr = min(px_, py_) * .36
    offc = mix(p["bg2"], p["ok"], .10)
    pk = weeks.index(max(weeks))
    lit_d, off_d, peak_d = [], [], []
    for j, w in enumerate(weeks):
        n = math.ceil(rows * w / peak) if w else 0
        for k in range(rows):
            cx_, cy_ = gx0 + j * px_ + px_ / 2, gy0 + (rows - 1 - k) * py_ + py_ / 2
            dot = f"M{f(round(cx_ - rr, 1))} {f(round(cy_, 1))}a{f(round(rr, 1))} {f(round(rr, 1))} 0 1 0 {f(round(2 * rr, 1))} 0a{f(round(rr, 1))} {f(round(rr, 1))} 0 1 0 {f(round(-2 * rr, 1))} 0"
            if k < n:
                (peak_d if j == pk else lit_d).append(dot)
            else:
                off_d.append(dot)
    body += (f'<path d="{"".join(off_d)}" fill="{offc}"/>'
             f'<path d="{"".join(lit_d)}" fill="{p["ok"]}"/>'
             f'<path d="{"".join(peak_d)}" fill="{amber}"/>')
    body += (f'<text x="{gx0}" y="{oy + oh - 12}" class="m" font-size="11" fill="{p["dim"]}">-52 wk</text>'
             f'<text x="{ox + ow / 2}" y="{oy + oh - 12}" text-anchor="middle" class="m" font-size="11" fill="{p["dim"]}">'
             f'<tspan fill="{amber}">●</tspan> busiest week: {max(weeks)} commits</text>'
             f'<text x="{ox + ow - 22}" y="{oy + oh - 12}" text-anchor="end" class="m" font-size="11" fill="{p["dim"]}">now</text>')

    # Languages as segmented bar meters
    lx, lw = 790, W - 30 - 790
    body += (f'<rect x="{lx}" y="{oy}" width="{lw}" height="{oh}" rx="4" fill="{p["bg2"]}" stroke="{p["line"]}"/>'
             f'<text x="{lx + 20}" y="{oy + 28}" class="m" font-size="12" font-weight="700" fill="{p["text"]}" letter-spacing="2">'
             f'LANGUAGES <tspan fill="{p["dim"]}" font-weight="400">· public repos</tspan></text>')
    nseg = 25
    sw_ = (lw - 40) / nseg
    for k, (name, pct) in enumerate(st["languages"][:6]):
        yy = oy + 62 + k * 36
        n = max(1, round(nseg * pct / 100))
        body += (f'<text x="{lx + 20}" y="{yy}" class="m" font-size="13" fill="{p["text"]}">{esc(name)}</text>'
                 f'<text x="{lx + lw - 20}" y="{yy}" text-anchor="end" class="m" font-size="13" fill="{p["dim"]}">{pct:.1f}%</text>')
        for s in range(nseg):
            on = s < n
            body += (f'<rect x="{f(lx + 20 + s * sw_)}" y="{yy + 8}" width="{f(sw_ - 2.5)}" height="9" rx="1" '
                     f'fill="{amber if on else mix(p["bg2"], amber, .10)}"/>')
    body += (f'<text x="{W - 34}" y="{H - 10}" text-anchor="end" class="m" font-size="10.5" fill="{p["dim"]}" letter-spacing="1">'
             f'updated {esc(st["updated"])}</text>')
    return doc(W, H, "GitHub stats", body)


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
def asset(name):
    """Path with a content hash, so GitHub's image cache picks up every change."""
    import hashlib
    digest = hashlib.sha1((ASSETS / name).read_bytes()).hexdigest()[:10]
    return f"https://raw.githubusercontent.com/{CONFIG['login']}/{CONFIG['login']}/main/assets/{name}?v={digest}"


def pic(name, alt, width="100%"):
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="{asset(name + "-dark.svg")}">'
            f'<source media="(prefers-color-scheme: light)" srcset="{asset(name + "-light.svg")}">'
            f'<img alt="{esc(alt)}" src="{asset(name + "-dark.svg")}" width="{width}"></picture>')


def readme(c, style):
    site = c["site"]
    login = c["login"]
    parts = [
        "<!-- Generated by build.py. Edit CONFIG in build.py and run it, rather than editing this file. -->",
        f'<div align="center">\n\n{pic("hero", "Jihan Lee: algorithms, maths and the machines they run on")}\n',
        f'<a href="{site}">{pic("btn-portfolio", "Portfolio", "31%")}</a>&nbsp;'
        f'<a href="{site}/control.html">{pic("btn-control", "Control room", "31%")}</a>&nbsp;'
        f'<a href="{site}/projects.html">{pic("btn-projects", "Projects", "31%")}</a>\n',
        f'<br>{pic("sec-01", "About")}\n',
        f'{pic("terminal", "About Jihan")}\n',
        f'<br>{pic("sec-02", "Control room")}\n',
        f'<a href="{site}/conveyor-sorter/">{pic("control", "Conveyor sorter: Structured Text state machine and a simulated belt")}</a>\n',
        f'<br>{pic("sec-03", "What I use")}\n',
        f'{pic("stack", "Tech stack")}\n',
        f'<br>{pic("sec-04", "Projects")}\n',
    ]
    cards = []
    for i, proj in enumerate(c["projects"]):
        href = f"https://github.com/{login}/{proj['repo']}" if proj["repo"] else proj.get("link", site)
        cards.append(f'<a href="{href}">{pic(f"card-{i + 1}", proj["title"], "49%")}</a>')
    for i in range(0, len(cards), 2):
        parts.append("&nbsp;".join(cards[i:i + 2]) + "\n")
    if style == "simple":
        return "\n".join(parts + ["</div>\n"])
    parts += [
        f'<br>{pic("sec-05", "Activity")}\n',
        f'{pic("stats", "GitHub stats")}\n',
        "</div>\n",
    ]
    return "\n".join(parts)


def workflow(theme, style):
    d, l = THEMES[theme]["dark"], THEMES[theme]["light"]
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
"""


# --------------------------------------------------------------------------
# --------------------------------------------------------------------------
# "classic" style: a markdown README with live widgets, real recordings and real code
# --------------------------------------------------------------------------
TOKYO = "70A5FD"  # matches the tokyonight theme of the stats cards

STACK_BADGES = [
    ("Python", "3776AB", "python", "white"),
    ("JavaScript", "F7DF1E", "javascript", "black"),
    ("TypeScript", "3178C6", "typescript", "white"),
    ("C", "A8B9CC", "c", "black"),
    ("Structured Text", "E2001A", "", "white"),
    ("STEP 7 STL", "009999", "siemens", "white"),
    ("B%26R Automation Studio", "FF8200", "", "white"),
    ("Django", "092E20", "django", "white"),
    ("Three.js", "000000", "threedotjs", "white"),
    ("WebAssembly", "654FF0", "webassembly", "white"),
    ("LaTeX", "008080", "latex", "white"),
    ("Git", "F05032", "git", "white"),
]

# Lines 38-59 of conveyor-sorter/src/ConveyorSorter/Cyclic.st, unchanged
TRACKING_ST = """(* ---------- 3. Tracking: remember each part at the colour sensor ---------- *)
SensorEdge(CLK := diPartAtSensor);

IF State = STATE_RUNNING AND SensorEdge.Q THEN
    IF diColourRed THEN
        IF RedCount < QUEUE_SIZE THEN
            RedQueue[(RedHead + RedCount) MOD QUEUE_SIZE] := aiEncoder + RED_OFFSET;
            RedCount := RedCount + 1;
        ELSE
            DroppedParts := DroppedParts + 1;
        END_IF;
    ELSIF diColourBlue THEN
        IF BlueCount < QUEUE_SIZE THEN
            BlueQueue[(BlueHead + BlueCount) MOD QUEUE_SIZE] := aiEncoder + BLUE_OFFSET;
            BlueCount := BlueCount + 1;
        ELSE
            DroppedParts := DroppedParts + 1;
        END_IF;
    ELSE
        GreenParts := GreenParts + 1;  (* green rides to the end of the belt *)
    END_IF;
END_IF;"""

TREE = """Algorithms & Automation
       │
       ├── PLC programming
       │     ├── B&R Automation Studio · Structured Text
       │     ├── Siemens STEP 7 STL · STEP 5 · Ladder
       │     ├── State machines, E-STOP latching, encoder tracking
       │     └── Backtracking with a hand-built stack (no recursion on a PLC)
       │
       ├── Problem setting
       │     ├── 69 original problems for BIO, Perse, BMO and BPhO practice
       │     └── Python marked automatically in a wasmtime sandbox
       │
       ├── Simulators
       │     ├── Conveyor belt physics in the browser, running the same logic as the PLC
       │     ├── An S7 CPU emulator that runs real STL, scan by scan
       │     └── The solar system in 3D with Three.js
       │
       └── Tools
             └── st-tidy: a formatter and linter for Structured Text"""


def media(name):
    import hashlib
    digest = hashlib.sha1((ROOT / "media" / name).read_bytes()).hexdigest()[:10]
    return f"https://raw.githubusercontent.com/{CONFIG['login']}/{CONFIG['login']}/main/media/{name}?v={digest}"


def readme_classic(c):
    from urllib.parse import quote
    login, site = c["login"], c["site"]
    lines = "PLC programmer · Structured Text and STEP 7;Writing olympiad problems for Lemma;Backtracking on a PLC, without recursion;Maths, algorithms and the machines they run on"
    typing = (f"https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=20&pause=1200&color={TOKYO}"
              f"&center=true&vCenter=true&width=620&lines={quote(lines, safe=';')}")

    def badge(label, color, logo="", logo_color="white", style="for-the-badge"):
        url = f"https://img.shields.io/badge/{label.replace(' ', '_').replace('-', '--')}-{color}?style={style}"
        if logo:
            url += f"&logo={logo}&logoColor={logo_color}"
        return url

    def b(label, color, logo="", logo_color="white"):
        return f'<img src="{badge(label, color, logo, logo_color)}" alt="{esc(label.replace("%26", "&"))}"/>'

    links = " ".join([
        f'<a href="{site}"><img src="{badge("Portfolio", TOKYO, "githubpages", "white")}" alt="Portfolio"/></a>',
        f'<a href="{site}/projects.html"><img src="{badge("Projects", "BF91F3", "", "white")}" alt="Projects"/></a>',
        f'<a href="{site}/conveyor-sorter/"><img src="{badge("Try the conveyor", "38BDAE", "", "white")}" alt="conveyor-sorter demo"/></a>',
        f'<a href="{site}/traffic-light-controller/"><img src="{badge("Try the traffic lights", "E0AF68", "", "black")}" alt="traffic lights demo"/></a>',
    ])
    stack = "\n".join(b(*s) for s in STACK_BADGES)
    cards = "https://github-profile-summary-cards.vercel.app/api/cards"
    years = dt.date.today().year - c["since"]
    return f"""<!-- Generated by build.py. Edit CONFIG in build.py and run it, rather than editing this file. -->
<div align="center">

# Hi there, I'm Jihan Lee 👋

**🏭 PLC programmer · 🧮 Algorithms · 📐 Maths**

*Year 12 · Maths, Further Maths, Physics and Computer Science · UK*

<img src="{typing}" alt="Typing banner"/>

{links}

</div>

---

## 👨‍💻 About me

I write algorithms, and programs for PLCs: the controllers that run factory machines. Sometimes both at once, which is how I ended up with a Sudoku solver running on a B&R PLC.

| | |
| --- | --- |
| 🎓 **School** | Year 12: Maths, Further Maths, Physics and Computer Science |
| 🏭 **Automation** | B&R Automation Studio (Structured Text) · Siemens STEP 7 (STL) and STEP 5 |
| 🧩 **Building** | **Lemma**, olympiad practice for BIO, Perse, BMO and BPhO: 69 problems so far, Python marked automatically |
| 🛰️ **Consulting** | Programming consultant for Tonbridge School's CanSat 2027 team |
| 📚 **Learning** | Siemens TIA Portal and OPC UA |
| 🌏 **Languages** | English · 한국어 |
| ⏱️ **Coding since** | {c["since"]} ({years} years) |

## 🔬 What I build

```
{TREE}
```

## 🎬 See it running

These are screen recordings of my simulators, not mock-ups. Click either one to try it yourself.

<p align="center">
<a href="{site}/conveyor-sorter/"><img src="{media("conveyor.gif")}" width="100%" alt="conveyor-sorter: parts sorted by colour on a simulated belt"/></a>
</p>

<p align="center">
<a href="{site}/traffic-light-controller/"><img src="{media("traffic.gif")}" width="62%" alt="traffic-light-controller: STEP 7 STL running on an S7 emulator"/></a>
</p>

<details>
<summary><b>📄 Some real code: how the conveyor keeps track of each part</b></summary>

<br>

The pushers sit further down the belt than the colour sensor, so the program can't just fire a pusher when it sees a colour. Instead it stores *encoder now + distance to the pusher* in a fixed-size ring buffer (PLCs avoid dynamic memory), and fires when the belt has moved that far. From [`Cyclic.st`](https://github.com/{login}/conveyor-sorter/blob/main/src/ConveyorSorter/Cyclic.st#L38-L59):

```pascal
{TRACKING_ST}
```

</details>

## 🚀 Highlights

| Project | What it is | Built with |
| --- | --- | --- |
| 🧩 **Lemma** · [private – available on request]({site}/projects.html) | Olympiad practice site: 69 original problems, Python marked against hidden tests in a wasmtime sandbox | Python · Django · WebAssembly |
| 🔢 **[plc-sudoku-solver](https://github.com/{login}/plc-sudoku-solver)** | Backtracking Sudoku solver on a B&R PLC. PLCs can't recurse, so it keeps its own stack of board states | Structured Text · B&R |
| 🏭 **[conveyor-sorter](https://github.com/{login}/conveyor-sorter)** | Colour-sorting conveyor with encoder tracking and an E-STOP latch, plus a browser simulator | Structured Text · JavaScript |
| 🚦 **[traffic-light-controller](https://github.com/{login}/traffic-light-controller)** | A junction with a pedestrian crossing in STEP 7 STL, run by an S7 emulator I wrote | STEP 7 STL · JavaScript |
| 🧹 **[st-tidy](https://github.com/{login}/st-tidy)** | Formatter and linter for IEC 61131-3 Structured Text | Python |
| 🪐 **[Space-Sim](https://github.com/{login}/Space-Sim)** | Planets and stars in 3D, with their orbits | JavaScript · Three.js |
| 🗂️ **[revise](https://github.com/{login}/revise)** | Offline flashcards with spaced repetition and a focus timer | JavaScript |

## 🛠️ Tech stack

<p align="center">
{stack}
</p>

## 📊 GitHub stats

<p align="center">
<img src="{cards}/repos-per-language?username={login}&theme=tokyonight" width="49%" alt="Repos per language"/>
<img src="{cards}/most-commit-language?username={login}&theme=tokyonight" width="49%" alt="Most used languages in commits"/>
</p>

<p align="center">
<img src="{cards}/profile-details?username={login}&theme=tokyonight" width="100%" alt="Profile details"/>
</p>

<p align="center">
<picture>
<source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/{login}/{login}/output/snake-dark.svg">
<source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/{login}/{login}/output/snake-light.svg">
<img src="https://raw.githubusercontent.com/{login}/{login}/output/snake-dark.svg" alt="Snake eating my contribution graph"/>
</picture>
</p>

<p align="center"><i>More about me and my projects on <a href="{site}">jhleez1.github.io</a></i></p>
"""


SNAKE_WORKFLOW = """# Generated by build.py.
name: Draw the contribution snake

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
  snake:
    runs-on: ubuntu-latest
    steps:
      - name: Draw the contribution snake
        uses: Platane/snk/svg-only@v3
        with:
          github_user_name: ${{ github.repository_owner }}
          outputs: |
            dist/snake-light.svg?color_snake=#7aa2f7&color_dots=#ebedf0,#c6d4f5,#9cb5ee,#7aa2f7,#4f6fd1
            dist/snake-dark.svg?palette=github-dark&color_snake=#bb9af7&color_dots=#1a1b27,#2c3a66,#3d5aa0,#5a7fd6,#70a5fd

      - name: Publish the snake to the output branch
        uses: crazy-max/ghaction-github-pages@v4
        with:
          target_branch: output
          build_dir: dist
          commit_message: Update snake
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--theme", choices=sorted(THEMES))
    ap.add_argument("--style", choices=["classic", "full", "simple"])
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()
    c = CONFIG
    theme = args.theme or c["theme"]
    style = args.style or c["style"]
    if style == "classic":
        # Markdown README with live widgets. Only the snake needs a workflow.
        (ROOT / "README.md").write_text(readme_classic(c), encoding="utf-8")
        wf = ROOT / ".github" / "workflows"
        wf.mkdir(parents=True, exist_ok=True)
        (wf / "refresh.yml").write_text(SNAKE_WORKFLOW, encoding="utf-8")
        print("built the classic README")
        return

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
            "btn-portfolio": button(p, "PORTFOLIO", "◆"),
            "btn-control": button(p, "CONTROL ROOM", "▶"),
            "btn-projects": button(p, "PROJECTS", "▤"),
            "sec-01": section(p, "01", "About", "a bit about me"),
            "sec-02": section(p, "02", "Control room", "the state machine from my conveyor sorter, on a simulated belt. Click to try the real simulator"),
            "sec-03": section(p, "03", "What I use", "languages and tools I have actually built things with"),
            "sec-04": section(p, "04", "Projects", "the ones worth a look"),
            "sec-05": section(p, "05", "Activity", "updated every day from GitHub"),
        }
        for i, proj in enumerate(c["projects"]):
            out[f"card-{i + 1}"] = card(p, c, i, proj)
        for name, svg in out.items():
            (ASSETS / f"{name}-{mode}.svg").write_text(svg, encoding="utf-8")
    # Clear out cards left over from projects that were removed from CONFIG
    for old in ASSETS.glob("card-*.svg"):
        if int(old.stem.split("-")[1]) > len(c["projects"]):
            old.unlink()
    (ROOT / "README.md").write_text(readme(c, style), encoding="utf-8")
    wf = ROOT / ".github" / "workflows"
    wf.mkdir(parents=True, exist_ok=True)
    (wf / "refresh.yml").write_text(workflow(theme, style), encoding="utf-8")
    print(f"built {len(out) * 2} images with the '{theme}' theme, '{style}' style")


if __name__ == "__main__":
    main()
