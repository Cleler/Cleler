#!/usr/bin/env python3
"""Extract glyph outlines from a TTF into scripts/titlefont.json (dev-only, needs fonttools).

Section titles are drawn as plain SVG paths from this JSON, so build.py stays
stdlib-only and titles look identical for every viewer.

Usage:
    pip install fonttools
    python3 scripts/make_titlefont.py SpaceGrotesk[wght].ttf --wght 700
"""
from __future__ import annotations

import argparse
import json
import string
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

CHARS = string.ascii_letters + string.digits + " .,-_/&'()·→é"

ap = argparse.ArgumentParser()
ap.add_argument("ttf")
ap.add_argument("--wght", type=float, default=700)
ap.add_argument("-o", default=str(Path(__file__).with_name("titlefont.json")))
a = ap.parse_args()

font = TTFont(a.ttf)
if "fvar" in font:
    font = instantiateVariableFont(font, {"wght": a.wght})
cmap, gs = font.getBestCmap(), font.getGlyphSet()
glyphs = {}
for ch in CHARS:
    name = cmap.get(ord(ch))
    if not name:
        continue
    pen = SVGPathPen(gs)
    gs[name].draw(pen)
    glyphs[ch] = {"d": pen.getCommands(), "w": gs[name].width}
name = f'{font["name"].getDebugName(16) or font["name"].getDebugName(1)} (wght {a.wght:g})'
out = {"family": name, "upm": font["head"].unitsPerEm, "ascender": font["hhea"].ascent,
       "license": "SIL Open Font License 1.1, see scripts/OFL-title-font.txt", "glyphs": glyphs}
Path(a.o).write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
print(f"{name}: {len(glyphs)} glyphs -> {a.o}")
