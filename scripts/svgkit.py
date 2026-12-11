"""Shared SVG toolkit for the profile READMEs (Cleler + BUT-Lcoussy).

Every builder takes a theme dict `t` and returns SVG text. CSS-only animations,
no JS, no web fonts: GitHub renders them inside a README <img>.
Keep this file identical in both repositories.
"""
from __future__ import annotations

import json
import os
import urllib.request
from html import escape
from pathlib import Path

W = 840
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"

THEMES = {
    "light": dict(card="#ffffff", border="#d0d7de", fg="#1f2328", mu="#656d76",
                  ac="#e8590c", soft="#ffe8d9", off="#eaeef2", line="#c4ccd5"),
    "dark": dict(card="#0d1117", border="#30363d", fg="#e6edf3", mu="#8b949e",
                 ac="#ff7a3d", soft="#3a2216", off="#21262d", line="#3d444d"),
}
LEVELS = {  # contribution levels 0..4
    "light": ["#eaeef2", "#ffd2b8", "#ffa36e", "#f0702b", "#c2410c"],
    "dark": ["#161b22", "#4a2414", "#8a3a14", "#d4581c", "#ff8a4c"],
}
LANG_COLORS = {
    "Python": "#3572A5", "Go": "#00ADD8", "Shell": "#89e051", "Dockerfile": "#384d54",
    "JavaScript": "#f1e05a", "TypeScript": "#3178c6", "HTML": "#e34c26", "CSS": "#663399",
    "Svelte": "#ff3e00", "C": "#555555", "C++": "#f34b7d", "Java": "#b07219",
    "Jupyter Notebook": "#DA5B0B", "Makefile": "#427819", "PHP": "#4F5D95", "PLpgSQL": "#336790",
    "QMake": "#8a8a8a",
}


# ------------------------------------------------------------------ basics
def kf(name: str, steps: list[tuple[float, str]]) -> str:
    body = "".join(f"{max(0.0, min(100.0, p)):.2f}%{{{v}}}" for p, v in steps)
    return f"@keyframes {name}{{{body}}}"


BLINK = (kf("blink", [(0, "opacity:1"), (49.9, "opacity:1"), (50, "opacity:0"), (100, "opacity:0")])
         + ".cur{animation:blink 1s step-end infinite}")


def svg(w: int, h: int, t: dict, css: str, body: str, label: str) -> str:
    base = (
        f"text{{font-family:{MONO}}}"
        f".fg{{fill:{t['fg']}}}.mu{{fill:{t['mu']}}}.ac{{fill:{t['ac']}}}"
        f".card{{fill:{t['card']};stroke:{t['border']}}}"
        f".ln{{stroke:{t['line']};fill:none}}"
        ".pop{transform-box:fill-box;transform-origin:center}"
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-label="{escape(label)}">'
        f"<style>{base}{css}</style>{body}</svg>\n"
    )


def write(out: Path, name: str, build) -> None:
    for mode, t in THEMES.items():
        path = out / f"{name}-{mode}.svg"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(build(t, mode), encoding="utf-8")


def card(w: int, h: int) -> str:
    return f'<rect class="card" x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="12"/>'


# ------------------------------------------------------------------ section titles
_FONT = None


def _font() -> dict:
    global _FONT
    if _FONT is None:
        _FONT = json.loads((Path(__file__).with_name("titlefont.json")).read_text(encoding="utf-8"))
    return _FONT


def text_path(s: str, size: float, x: float, baseline: float) -> tuple[str, float]:
    """Text drawn as outlines from titlefont.json. Returns (svg, advance width in px)."""
    f = _font()
    scale = size / f["upm"]
    parts, pen = [], 0.0
    for ch in s:
        g = f["glyphs"].get(ch) or f["glyphs"][" "]
        if g["d"]:
            parts.append(f'<path transform="translate({x + pen * scale:.2f},{baseline}) '
                         f'scale({scale:.5f},{-scale:.5f})" d="{g["d"]}"/>')
        pen += g["w"]
    return "".join(parts), pen * scale


def title(s: str):
    """Section heading: status LED + text in the title font + a rule running to the edge."""
    H = 44

    def build(t, mode):
        glyphs, w = text_path(s, 22, 28, 29)
        css = kf("pulse", [(0, "opacity:.8;transform:scale(1)"), (70, "opacity:0;transform:scale(2.6)"),
                           (100, "opacity:0;transform:scale(2.6)")])
        body = (f'<circle class="pop" cx="12" cy="21" r="4" fill="none" stroke="{t["ac"]}" stroke-width="1.5" '
                f'style="animation:pulse 2.4s ease-out infinite"/><circle cx="12" cy="21" r="4" fill="{t["ac"]}"/>'
                f'<g fill="{t["fg"]}">{glyphs}</g>'
                f'<path d="M{28 + w + 14:.1f} 21.5H{W}" stroke="{t["border"]}" stroke-width="1"/>')
        return svg(W, H, t, css, body, s)
    return build


def image_data_uri(url: str) -> str | None:
    """Download an image (e.g. a GitHub avatar) and inline it: README <img> SVGs can't load external files."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "profile-readme-build"})
        with urllib.request.urlopen(req, timeout=30) as r:
            kind = r.headers.get_content_type() or "image/png"
            import base64
            return f"data:{kind};base64,{base64.b64encode(r.read()).decode()}"
    except Exception as e:
        print(f"warn: could not fetch {url} ({e})")
        return None


# ------------------------------------------------------------------ network
def machine(t: dict) -> str:
    return (f'<rect x="-17" y="-12" width="34" height="24" rx="5" fill="{t["card"]}" stroke="{t["fg"]}" '
            f'stroke-width="1.5"/><path d="M-10 -3h12M-10 3h8" stroke="{t["mu"]}" stroke-width="1.5" '
            f'stroke-linecap="round"/>')


def network(t: dict, nodes: list, hops: list, *, prefix: str, cycle: float, start: float,
            hop: float, hold_until: float, labels: bool = True, shape: str = "machine",
            dashed: bool = True) -> tuple[str, str]:
    """Nodes switched on one after another by a packet travelling along the links.

    nodes: [(x, y, label)], node 0 is on from the start.
    hops:  [(src, dst)] in wake order.
    shape: "machine" (box + LED) or "commit" (git-graph dot).
    """
    pct = lambda s: s / cycle * 100
    off_at, dark_at = pct(hold_until), pct(hold_until + 1.2)
    css, links, packets, items = [], [], [], []
    arrive = {0: None}
    for k, (a, b) in enumerate(hops):
        arrive[b] = start + (k + 1) * hop
    dash = ' stroke-dasharray="3 4"' if dashed else ""

    for k, (a, b) in enumerate(hops):
        (x1, y1, _), (x2, y2, _) = nodes[a], nodes[b]
        lit = pct(arrive[b])
        css.append(kf(f"{prefix}l{k}", [
            (0, f"stroke:{t['line']}"), (lit - 0.1, f"stroke:{t['line']}"), (lit, f"stroke:{t['ac']}"),
            (off_at, f"stroke:{t['ac']}"), (dark_at, f"stroke:{t['line']}"), (100, f"stroke:{t['line']}")]))
        if shape == "commit" and y1 != y2:  # git-graph style elbow
            mx = (x1 + x2) / 2
            d = f"M{x1} {y1}C{mx} {y1} {mx} {y2} {x2} {y2}"
        else:
            d = f"M{x1} {y1}L{x2} {y2}"
        links.append(f'<path class="ln" d="{d}" stroke-width="{2 if shape == "commit" else 1.5}"{dash} '
                     f'style="animation:{prefix}l{k} {cycle}s linear infinite"/>')

        s, e = pct(start + k * hop), pct(start + (k + 1) * hop - 0.08)
        css.append(kf(f"{prefix}p{k}", [
            (0, f"opacity:0;transform:translate({x1}px,{y1}px)"),
            (s, f"opacity:0;transform:translate({x1}px,{y1}px)"),
            (s + 0.3, f"opacity:1;transform:translate({x1}px,{y1}px)"),
            (e, f"opacity:1;transform:translate({x2}px,{y2}px)"),
            (e + 0.3, f"opacity:0;transform:translate({x2}px,{y2}px)"),
            (100, f"opacity:0;transform:translate({x2}px,{y2}px)")]))
        packets.append(f'<circle r="3.5" class="ac" style="animation:{prefix}p{k} {cycle}s '
                       f'cubic-bezier(.5,0,.5,1) infinite"/>')

    for i, (x, y, label) in enumerate(nodes):
        on = arrive[i]
        if on is None:
            anim = f"fill:{t['ac']}"
            ring = ""
        else:
            p = pct(on)
            css.append(kf(f"{prefix}n{i}", [
                (0, f"fill:{t['off']}"), (p - 0.1, f"fill:{t['off']}"), (p, f"fill:{t['ac']}"),
                (off_at, f"fill:{t['ac']}"), (dark_at, f"fill:{t['off']}"), (100, f"fill:{t['off']}")]))
            css.append(kf(f"{prefix}r{i}", [
                (0, "opacity:0;transform:scale(.6)"), (p - 0.1, "opacity:0;transform:scale(.6)"),
                (p, "opacity:.9;transform:scale(.6)"), (p + 8, "opacity:0;transform:scale(2.4)"),
                (100, "opacity:0;transform:scale(2.4)")]))
            anim = f"animation:{prefix}n{i} {cycle}s linear infinite"
            ring = (f'<circle class="pop" r="{12 if shape == "machine" else 8}" fill="none" stroke="{t["ac"]}" '
                    f'stroke-width="1.5" style="animation:{prefix}r{i} {cycle}s ease-out infinite"/>')
        if shape == "machine":
            shape_svg = f'{machine(t)}<circle cx="11" cy="-6" r="2.2" style="{anim}"/>'
            label_y = 26
        else:
            shape_svg = f'<circle r="6" stroke="{t["fg"]}" stroke-width="2" style="{anim}"/>'
            label_y = -14
        items.append(f'<g transform="translate({x},{y})">{ring}{shape_svg}</g>')
        if labels and label:
            items.append(f'<text x="{x}" y="{y + label_y}" class="mu" font-size="9.5" '
                         f'text-anchor="middle">{escape(label)}</text>')
    return "".join(css), "".join(links + items + packets)


# ------------------------------------------------------------------ hero / header
def hero(t: dict, *, path: str, title: str, lines: list[tuple[str, str]], cmd: str, done: str,
         net: tuple[str, str], net_done: float, cycle: float, hold: float, label: str, h: int = 230) -> str:
    """Left: text block + a typed shell command. Right: an animated network/graph."""
    pct = lambda s: s / cycle * 100
    css, art = net
    cw = len(cmd) * 8.4
    css += kf("type", [(0, "width:0"), (pct(0.3), "width:0"), (pct(1.4), f"width:{cw}px"),
                       (pct(hold), f"width:{cw}px"), (pct(hold + 0.01), "width:0"), (100, "width:0")])
    css += kf("ok", [(0, "opacity:0"), (pct(net_done), "opacity:0"), (pct(net_done) + 2, "opacity:1"),
                     (pct(hold), "opacity:1"), (pct(hold + 0.6), "opacity:0"), (100, "opacity:0")])
    css += (f".type{{animation:type {cycle}s steps({len(cmd)}) infinite}}"
            f".ok{{animation:ok {cycle}s linear infinite}}" + BLINK)
    body = [card(W, h),
            f'<text x="36" y="52" class="mu" font-size="13">{escape(path)}</text>',
            f'<text x="36" y="94" class="fg" font-size="27" font-weight="700">{escape(title)}</text>']
    body += [f'<text x="36" y="{124 + i * 22}" class="{cls}" font-size="14">{escape(s)}</text>'
             for i, (s, cls) in enumerate(lines)]
    body += ['<clipPath id="tc"><rect class="type" x="54" y="170" height="24" width="0"/></clipPath>',
             '<text x="36" y="187" class="ac" font-size="14" font-weight="700">$</text>',
             f'<text x="54" y="187" class="fg" font-size="14" clip-path="url(#tc)">{escape(cmd)}</text>',
             f'<rect class="cur ac" x="{54 + len(cmd) * 8.45 + 3}" y="176" width="8" height="14"/>',
             f'<text x="36" y="208" class="mu ok" font-size="12">{escape(done)}</text>', art]
    return svg(W, h, t, css, "".join(body), label)


# ------------------------------------------------------------------ link pills
ICONS = {
    "linkedin": '<rect x="-6" y="-6" width="12" height="12" rx="2.5"/><path d="M-3 -1v4M-3 -3.4v.1M0 3v-4M0 .8c0-1.6 3-1.9 3 0V3"/>',
    "github": '<circle r="6"/><path d="M-2 5.6v-2.4c0-.8.4-1.3.9-1.5-1.8-.2-3.2-.9-3.2-3 0-.7.3-1.3.7-1.7-.1-.4-.2-1.1.1-1.8 0 0 .7-.2 2 .7a6 6 0 0 1 3 0c1.3-.9 2-.7 2-.7.3.7.2 1.4.1 1.8.4.4.7 1 .7 1.7 0 2.1-1.4 2.8-3.2 3 .5.2.9.7.9 1.5v2.4"/>',
    "star": '<path d="M0 -6.5l1.9 4.1 4.4.5-3.3 3 .9 4.4L0 3.3l-3.9 2.2.9-4.4-3.3-3 4.4-.5z"/>',
    "mail": '<rect x="-6.5" y="-4.5" width="13" height="9" rx="1.5"/><path d="M-6 -3.8L0 .8 6 -3.8"/>',
    "back": '<path d="M5 0H-5M-1.5 -4L-5.5 0-1.5 4"/>',
}


def link(icon: str, text: str):
    w = int(46 + len(text) * 7.3)

    def build(t, mode):
        css = (f".pl{{fill:{t['card']};stroke:{t['border']}}}"
               f".ic{{fill:none;stroke:{t['ac']};stroke-width:1.4;stroke-linecap:round;stroke-linejoin:round}}")
        body = (f'<rect class="pl" x=".5" y=".5" width="{w - 1}" height="31" rx="15.5"/>'
                f'<g class="ic" transform="translate(20,16)">{ICONS[icon]}</g>'
                f'<text x="35" y="20.5" class="fg" font-size="12.5">{escape(text)}</text>')
        return svg(w, 32, t, css, body, text)
    return build


# ------------------------------------------------------------------ project cards
CW, CH = 410, 140


def project(name: str, desc: list[str], lang: str, motif, tag: str | None = None):
    def build(t, mode):
        css, art = motif(t)
        body = [card(CW, CH), f'<text x="24" y="40" class="fg" font-size="16" font-weight="700">{escape(name)}</text>']
        body += [f'<text x="24" y="{66 + i * 18}" class="mu" font-size="12">{escape(l)}</text>' for i, l in enumerate(desc)]
        body.append(f'<circle cx="29" cy="{CH - 24}" r="5" fill="{LANG_COLORS.get(lang, t["mu"])}"/>'
                    f'<text x="40" y="{CH - 20}" class="mu" font-size="11.5">{escape(lang.lower())}</text>')
        if tag:
            tx = 40 + len(lang) * 7 + 14
            tw = 12 + len(tag) * 6.6
            body.append(f'<rect x="{tx}" y="{CH - 33}" width="{tw}" height="18" rx="9" fill="{t["soft"]}"/>'
                        f'<text x="{tx + tw / 2}" y="{CH - 20}" class="ac" font-size="10.5" text-anchor="middle">{escape(tag)}</text>')
        body.append(art)
        return svg(CW, CH, t, css, "".join(body), f"{name} — {' '.join(desc)}")
    return build


# motifs: each returns (css, body), drawn in the right part of a 410x140 card
def motif_wake(t):
    nodes = [(300, 68, ""), (338, 44, ""), (376, 74, ""), (340, 106, "")]
    return network(t, nodes, [(0, 1), (1, 2), (0, 3)], prefix="w", cycle=8.0,
                   start=0.6, hop=0.7, hold_until=5.5, labels=False)


def motif_services(t):
    """Three services exchanging calls (microservices / grpc)."""
    nodes = [(296, 70, ""), (376, 46, ""), (376, 100, "")]
    return network(t, nodes, [(0, 1), (1, 2), (2, 0)], prefix="v", cycle=6.0,
                   start=0.5, hop=0.8, hold_until=4.2, labels=False, dashed=False)


def motif_graph(t):
    """Small node graph (graphql schema)."""
    nodes = [(338, 72, ""), (296, 44, ""), (382, 40, ""), (300, 106, ""), (384, 104, "")]
    return network(t, nodes, [(0, 1), (0, 2), (0, 3), (0, 4), (2, 4)], prefix="q", cycle=7.0,
                   start=0.5, hop=0.6, hold_until=5.0, labels=False, shape="commit", dashed=False)


def motif_stack(t):
    css, body = [], []
    boxes = [(278, 96), (320, 96), (362, 96), (299, 70), (341, 70), (320, 44)]
    for i, (x, y) in enumerate(boxes):
        p = 6 + i * 8
        css.append(kf(f"d{i}", [(0, "opacity:0;transform:translateY(-40px)"),
                                 (p, "opacity:0;transform:translateY(-40px)"),
                                 (p + 7, "opacity:1;transform:translateY(0)"),
                                 (82, "opacity:1;transform:translateY(0)"), (90, "opacity:0;transform:translateY(0)"),
                                 (100, "opacity:0;transform:translateY(0)")]))
        body.append(f'<g style="animation:d{i} 7s cubic-bezier(.3,1.4,.6,1) infinite">'
                    f'<rect x="{x}" y="{y}" width="40" height="22" rx="3" fill="{t["soft"]}" stroke="{t["ac"]}" stroke-width="1.5"/>'
                    f'<path d="M{x + 10} {y + 4}v14M{x + 20} {y + 4}v14M{x + 30} {y + 4}v14" stroke="{t["ac"]}" stroke-width="1.2" opacity=".6"/></g>')
    body.append(f'<path d="M272 122h136" stroke="{t["fg"]}" stroke-width="1.5" stroke-linecap="round"/>')
    return "".join(css), "".join(body)


def motif_tags(tags: list[str]):
    def m(t):
        css, body = [], []
        x, y = 290, 42
        for i, label in enumerate(tags):
            w = 12 + len(label) * 7
            if x + w > 400:
                x, y = 290, y + 30
            p = 8 + i * (60 / len(tags))
            css.append(kf(f"g{i}", [(0, "opacity:0;transform:scale(.4)"), (p, "opacity:0;transform:scale(.4)"),
                                     (p + 5, "opacity:1;transform:scale(1)"), (84, "opacity:1;transform:scale(1)"),
                                     (92, "opacity:0;transform:scale(1)"), (100, "opacity:0;transform:scale(1)")]))
            body.append(f'<g class="pop" style="animation:g{i} 7s ease-out infinite">'
                        f'<rect x="{x}" y="{y - 13}" width="{w}" height="19" rx="9.5" fill="{t["soft"]}" stroke="{t["ac"]}"/>'
                        f'<text x="{x + w / 2}" y="{y}" class="ac" font-size="10.5" text-anchor="middle">{escape(label)}</text></g>')
            x += w + 8
        return "".join(css), "".join(body)
    return m


def motif_bars(t):
    heights = [26, 54, 38, 70, 46, 62]
    css, body = [], []
    for i, h in enumerate(heights):
        p = 4 + i * 7
        css.append(kf(f"b{i}", [(0, "transform:scaleY(0)"), (p, "transform:scaleY(0)"),
                                 (p + 14, "transform:scaleY(1)"), (84, "transform:scaleY(1)"),
                                 (94, "transform:scaleY(0)"), (100, "transform:scaleY(0)")]))
        body.append(f'<rect x="{296 + i * 15}" y="{118 - h}" width="10" height="{h}" rx="2" fill="{t["ac"]}" '
                    f'style="transform-box:fill-box;transform-origin:bottom;animation:b{i} 6s ease-out infinite"/>')
    body.append(f'<path d="M290 119h96" stroke="{t["fg"]}" stroke-width="1.5" stroke-linecap="round"/>')
    return "".join(css), "".join(body)


def _window(t, x=282, y=30, w=112, h=86):
    return [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="{t["card"]}" stroke="{t["fg"]}" stroke-width="1.5"/>',
            f'<path d="M{x} {y + 14}h{w}" stroke="{t["fg"]}" stroke-width="1.2"/>',
            *(f'<circle cx="{x + 10 + i * 9}" cy="{y + 7}" r="2.4" fill="{c}"/>'
              for i, c in enumerate([t["ac"], t["mu"], t["mu"]]))]


def motif_term(lines: list[str]):
    def m(t):
        css, body = [BLINK], _window(t)
        for i, ln in enumerate(lines):
            s, e = 5 + i * 22, 18 + i * 22
            css.append(kf(f"tl{i}", [(0, "width:0"), (s, "width:0"), (e, f"width:{len(ln) * 6.1}px"),
                                      (88, f"width:{len(ln) * 6.1}px"), (88.01, "width:0"), (100, "width:0")]))
            css.append(f".tl{i}{{animation:tl{i} 8s steps({len(ln)}) infinite}}")
            y = 62 + i * 17
            body.append(f'<clipPath id="tc{i}"><rect class="tl{i}" x="290" y="{y - 10}" height="14" width="0"/></clipPath>'
                        f'<text x="290" y="{y}" class="fg" font-size="10" clip-path="url(#tc{i})">{escape(ln)}</text>')
        body.append(f'<rect class="cur ac" x="290" y="104" width="6" height="9"/>')
        return "".join(css), "".join(body)
    return m


def motif_browser(t):
    """Web page blocks loading in a browser window."""
    css, body = [], _window(t)
    blocks = [(290, 52, 96, 8), (290, 66, 44, 30), (340, 66, 46, 30), (290, 102, 30, 8)]
    for i, (x, y, w, h) in enumerate(blocks):
        p = 8 + i * 12
        css.append(kf(f"o{i}", [(0, "opacity:0"), (p, "opacity:0"), (p + 6, "opacity:1"),
                                 (84, "opacity:1"), (92, "opacity:0"), (100, "opacity:0")]))
        fill = t["ac"] if i in (0, 3) else t["soft"]
        body.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2.5" fill="{fill}" '
                    f'style="animation:o{i} 6s ease-out infinite"/>')
    return "".join(css), "".join(body)


def motif_blocks(t):
    css, body = [], []
    order = [4, 0, 2, 6, 8, 1, 3, 5, 7]
    for k, idx in enumerate(order):
        cx, cy = idx % 3, idx // 3
        p = 5 + k * 7
        css.append(kf(f"k{k}", [(0, f"fill:{t['off']}"), (p, f"fill:{t['off']}"), (p + 4, f"fill:{t['ac']}"),
                                 (86, f"fill:{t['ac']}"), (94, f"fill:{t['off']}"), (100, f"fill:{t['off']}")]))
        body.append(f'<rect x="{300 + cx * 28}" y="{36 + cy * 28}" width="22" height="22" rx="4" '
                    f'style="animation:k{k} 7s linear infinite"/>')
    return "".join(css), "".join(body)


def motif_api(t):
    """Client <-> server: request goes out, response comes back."""
    css = [kf("rq", [(0, "opacity:0;transform:translateX(0)"), (8, "opacity:1;transform:translateX(0)"),
                     (40, "opacity:1;transform:translateX(62px)"), (44, "opacity:0;transform:translateX(62px)"),
                     (100, "opacity:0;transform:translateX(62px)")]),
           kf("rs", [(0, "opacity:0;transform:translateX(0)"), (50, "opacity:0;transform:translateX(0)"),
                     (54, "opacity:1;transform:translateX(0)"), (86, "opacity:1;transform:translateX(-62px)"),
                     (90, "opacity:0;transform:translateX(-62px)"), (100, "opacity:0;transform:translateX(-62px)")])]
    body = [f'<rect x="282" y="48" width="36" height="48" rx="5" fill="{t["card"]}" stroke="{t["fg"]}" stroke-width="1.5"/>',
            f'<path d="M290 60h20M290 68h14" stroke="{t["mu"]}" stroke-width="1.5" stroke-linecap="round"/>',
            f'<text x="300" y="112" class="mu" font-size="9.5" text-anchor="middle">client</text>',
            f'<rect x="358" y="40" width="40" height="64" rx="5" fill="{t["card"]}" stroke="{t["fg"]}" stroke-width="1.5"/>',
            *(f'<path d="M366 {52 + i * 16}h24" stroke="{t["mu"]}" stroke-width="1.5" stroke-linecap="round"/>'
              f'<circle cx="392" cy="{52 + i * 16}" r="1.8" fill="{t["ac"]}"/>' for i in range(3)),
            f'<text x="378" y="118" class="mu" font-size="9.5" text-anchor="middle">api</text>',
            f'<path d="M322 64h32M322 80h32" class="ln" stroke-width="1.5" stroke-dasharray="3 4"/>',
            f'<g style="animation:rq 3s ease-in-out infinite"><rect x="322" y="60" width="16" height="8" rx="4" fill="{t["ac"]}"/></g>',
            f'<g style="animation:rs 3s ease-in-out infinite"><rect x="338" y="76" width="16" height="8" rx="4" fill="{t["fg"]}"/></g>']
    return "".join(css), "".join(body)


def motif_chip(t):
    """Microcontroller with blinking LED and pulsing wifi waves."""
    css = [kf("wv", [(0, "opacity:0"), (20, "opacity:1"), (60, "opacity:0"), (100, "opacity:0")]),
           kf("led", [(0, f"fill:{t['off']}"), (49, f"fill:{t['off']}"), (50, f"fill:{t['ac']}"), (100, f"fill:{t['ac']}")])]
    x, y, s = 316, 64, 48
    body = [f'<rect x="{x}" y="{y}" width="{s}" height="{s}" rx="4" fill="{t["card"]}" stroke="{t["fg"]}" stroke-width="1.5"/>',
            f'<rect x="{x + 12}" y="{y + 12}" width="{s - 24}" height="{s - 24}" rx="2" fill="{t["soft"]}" stroke="{t["ac"]}"/>']
    for i in range(4):
        o = 9 + i * 10
        body.append(f'<path d="M{x - 7} {y + o}h7M{x + s} {y + o}h7M{x + o} {y + s}v7" stroke="{t["fg"]}" stroke-width="1.5"/>')
    body.append(f'<circle cx="{x + s - 7}" cy="{y + 7}" r="2.4" style="animation:led 1.2s step-end infinite"/>')
    for i in range(3):
        r = 8 + i * 8
        body.append(f'<path d="M{x + s / 2 - r} {y - 8}a{r} {r} 0 0 1 {2 * r} 0" fill="none" stroke="{t["ac"]}" '
                    f'stroke-width="1.6" stroke-linecap="round" style="animation:wv 2.4s {i * 0.3:.1f}s ease-out infinite;opacity:0"/>')
    return "".join(css), "".join(body)


def motif_dig(t):
    """Pixel underground: a shell flies in an arc and blows a crater."""
    css, body = [], []
    cols, rows, px = 12, 4, 9
    gx, gy = 286, 82
    crater = {(7, 0), (8, 0), (9, 0), (8, 1), (7, 1), (9, 1), (8, 2)}
    cycle = 4.0
    css.append(kf("cr", [(0, "opacity:1"), (52, "opacity:1"), (54, "opacity:0"), (92, "opacity:0"), (96, "opacity:1"), (100, "opacity:1")]))
    for c in range(cols):
        for r in range(rows):
            fill = t["ac"] if r == 0 else (t["soft"] if r == 1 else t["off"])
            anim = ' style="animation:cr 4s linear infinite"' if (c, r) in crater else ""
            body.append(f'<rect x="{gx + c * px}" y="{gy + r * px}" width="{px - 1}" height="{px - 1}" fill="{fill}"{anim}/>')
    # shooter on the left
    body.append(f'<rect x="{gx + 4}" y="{gy - 12}" width="10" height="12" rx="3" fill="{t["fg"]}"/>')
    # parabola from (gx+14, gy-12) to crater centre
    x0, y0, x1, y1 = gx + 14, gy - 12, gx + 8 * px + 4, gy
    steps = []
    n = 10
    for i in range(n + 1):
        f = i / n
        x = x0 + (x1 - x0) * f
        y = y0 + (y1 - y0) * f - 46 * 4 * f * (1 - f)
        steps.append((f * 52, f"opacity:1;transform:translate({x:.1f}px,{y:.1f}px)"))
    steps = [(0, f"opacity:0;transform:translate({x0}px,{y0}px)")] + steps[1:] + [
        (53, f"opacity:0;transform:translate({x1}px,{y1}px)"), (100, f"opacity:0;transform:translate({x1}px,{y1}px)")]
    css.append(kf("sh", steps))
    css.append(kf("bm", [(0, "opacity:0;transform:scale(.2)"), (52, "opacity:0;transform:scale(.2)"),
                         (54, "opacity:1;transform:scale(1)"), (66, "opacity:0;transform:scale(1.8)"), (100, "opacity:0;transform:scale(1.8)")]))
    body.append(f'<circle r="3.2" fill="{t["fg"]}" style="animation:sh {cycle}s linear infinite"/>')
    body.append(f'<circle class="pop" cx="{x1}" cy="{y1}" r="10" fill="none" stroke="{t["ac"]}" stroke-width="2" '
                f'style="animation:bm {cycle}s ease-out infinite"/>')
    return "".join(css), "".join(body)


def motif_chat(t):
    """Prompt in, tokens streamed out (llm serving)."""
    css, body = [BLINK], []
    body.append(f'<rect x="330" y="32" width="68" height="20" rx="10" fill="{t["soft"]}" stroke="{t["ac"]}"/>'
                f'<text x="364" y="46" class="ac" font-size="10" text-anchor="middle">prompt</text>')
    body.append(f'<rect x="282" y="60" width="106" height="56" rx="10" fill="{t["card"]}" stroke="{t["fg"]}" stroke-width="1.5"/>')
    widths = [80, 66, 46]
    for i, w in enumerate(widths):
        s, e = 15 + i * 22, 33 + i * 22
        css.append(kf(f"ch{i}", [(0, "width:0"), (s, "width:0"), (e, f"width:{w}px"), (86, f"width:{w}px"),
                                  (90, "width:0"), (100, "width:0")]))
        body.append(f'<rect x="294" y="{72 + i * 13}" height="6" rx="3" fill="{t["mu"]}" '
                    f'style="animation:ch{i} 6s steps({w // 8}) infinite;width:0"/>')
    return "".join(css), "".join(body)


# ------------------------------------------------------------------ stack
def stack(items: list[tuple[str, str]]):
    def build(t, mode):
        x, y, body = 0, 0, []
        for name, color in items:
            w = int(34 + len(name) * 7.6)
            if x + w > W:
                x, y = 0, y + 40
            body.append(f'<g transform="translate({x},{y})"><rect x=".5" y=".5" width="{w - 1}" height="31" rx="15.5" '
                        f'fill="{t["card"]}" stroke="{t["border"]}"/><circle cx="17" cy="16" r="4.5" fill="{color}"/>'
                        f'<text x="28" y="20.5" class="fg" font-size="12.5">{escape(name)}</text></g>')
            x += w + 8
        return svg(W, y + 32, t, "", "".join(body), "stack: " + ", ".join(n for n, _ in items))
    return build


# ------------------------------------------------------------------ languages
def langs(items: list[tuple[str, int]], title: str = "languages"):
    items = items[:8]
    total = sum(n for _, n in items) or 1
    rows = max(1, (len(items) + 3) // 4)
    H = 74 + rows * 24 + 16

    def build(t, mode):
        body = [card(W, H), f'<text x="36" y="40" class="fg" font-size="13" font-weight="700">{escape(title)}</text>',
                '<clipPath id="bar"><rect x="36" y="54" width="768" height="10" rx="5"/></clipPath><g clip-path="url(#bar)">',
                f'<rect x="36" y="54" width="768" height="10" fill="{t["off"]}"/>']
        x, css = 36.0, ""
        for i, (lang, n) in enumerate(items):
            w = 768 * n / total
            css += kf(f"lg{i}", [(0, "transform:scaleX(0)"), (10 + i * 6, "transform:scaleX(0)"),
                                  (30 + i * 6, "transform:scaleX(1)"), (100, "transform:scaleX(1)")])
            body.append(f'<rect x="{x:.1f}" y="54" width="{w + 1:.1f}" height="10" fill="{LANG_COLORS.get(lang, t["mu"])}" '
                        f'style="transform-box:fill-box;transform-origin:left;animation:lg{i} 3s ease-out 1 forwards"/>')
            x += w
        body.append("</g>")
        for i, (lang, n) in enumerate(items):
            cx, cy = 36 + (i % 4) * 192, 92 + (i // 4) * 24
            body.append(f'<circle cx="{cx + 5}" cy="{cy - 4}" r="5" fill="{LANG_COLORS.get(lang, t["mu"])}"/>'
                        f'<text x="{cx + 16}" y="{cy}" class="fg" font-size="12">{escape(lang.lower())}</text>'
                        f'<text x="{cx + 16 + len(lang) * 7.3 + 6}" y="{cy}" class="mu" font-size="12">{n / total:.1%}</text>')
        if not items:
            body.append('<text x="36" y="92" class="mu" font-size="12">no data yet (run the workflow)</text>')
        return svg(W, H, t, css, "".join(body), f"{title}: " + ", ".join(l for l, _ in items))
    return build


# ------------------------------------------------------------------ github api
def token() -> str | None:
    return os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")


def gh(url: str, payload: dict | None = None):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-readme-build"}
    if token():
        headers["Authorization"] = f"Bearer {token()}"
    data = json.dumps(payload).encode() if payload else None
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=30) as r:
        return json.load(r)


def lang_totals(repos: list[dict], exclude_langs=frozenset(), exclude_repos=frozenset()) -> list[tuple[str, int]]:
    totals: dict[str, int] = {}
    for r in repos:
        if r["fork"] or r["name"] in exclude_repos:
            continue
        try:
            for lang, n in gh(r["languages_url"]).items():
                if lang not in exclude_langs:
                    totals[lang] = totals.get(lang, 0) + n
        except Exception:
            pass
    return sorted(totals.items(), key=lambda kv: -kv[1])
