#!/usr/bin/env python3
"""Generate every SVG used by the Cleler profile README (light + dark variants).

Usage:
    GITHUB_TOKEN=... python3 scripts/build.py

Without a token, the static assets are still built; the activity grid falls
back to an empty calendar. The drawing code lives in svgkit.py.
"""
from __future__ import annotations

import math
from datetime import date
from html import escape
from pathlib import Path

import svgkit as k
from svgkit import CH, CW, W

USER = "Cleler"
ORG = "BUT-Lcoussy"
OUT = Path(__file__).resolve().parent.parent / "assets"

LANG_EXCLUDE = {"Jupyter Notebook"}  # notebooks weigh megabytes of JSON, they drown everything
# imported copies of other people's code: not counted in the language breakdown
REPO_EXCLUDE = {"reiverr-debrid-stream", "reiverr-plugin-RD"}

EMAIL = "coussy.leandre+githubprofile@gmail.com"  # used by the mailto link in README.md
LINKS = [("github", "github", "github.com/Cleler"),
         ("email", "mail", "email me")]  # first one gets PAD_LEFT, see padded_link

# (file slug, repo name, description lines, language, motif)
PROJECTS = [
    ("wold", "wold", ["recursive wake-on-lan: powers a", "multi-network fleet on and off", "through jump hosts."], "Go", k.motif_wake),
    ("docker-python-ai", "docker-python-ai", ["ready-to-use docker image for ml:", "pytorch, tensorflow, sklearn,", "preconfigured jupyter."], "Dockerfile", k.motif_stack),
    ("ai-final-project", "AI-final-project", ["multi-label tagging of github", "repositories from their readme."], "Jupyter Notebook", k.motif_tags(["ai", "web", "devops", "data", "cli"])),
    ("devcontainer-features", "devcontainer-features", ["my registry of dev container", "features."], "Shell", k.motif_blocks),
    ("alpine-setup", "alpine-setup", ["yash shell config for alpine", "linux, ready to deploy."], "Shell", k.motif_term(["$ apk add yash", "$ cp .yashrc ~", "$ exec yash"])),
]

TITLES = ["Projects", "Organisations", "Activity", "Stack"]

STACK = [("linux", "#fcc624"), ("git", "#f05032"), ("docker", "#2496ed"), ("kubernetes", "#326ce5"),
         ("terraform", "#7b42bc"), ("github actions", "#2088ff"), ("python", "#3572a5"), ("go", "#00add8"),
         ("bash", "#89e051"), ("javascript", "#f1e05a"), ("html/css", "#e34c26"), ("mysql", "#4479a1")]

def ago(iso: str | None) -> str:
    if not iso:
        return "—"
    days = (date.today() - date.fromisoformat(iso[:10])).days
    return "today" if days <= 0 else f"{days}d ago"


# favourite languages & tools, scrolling under the whoami panel: (name, dot colour)
FAVORITES = [("golang", "#00add8"), ("docker", "#2496ed"), ("devcontainer", "#007acc"),
             ("posix shell", "#89e051"), ("alpine linux", "#0d597f")]


def marquee(t, x: float, y: float, w: float, items, speed: float = 28.0) -> tuple[str, str]:
    """Pills sliding right-to-left forever inside a (w x 30) window at (x, y). Returns (css, svg)."""
    pills, px = [], 0.0
    for name, color in items:
        pw = 30 + len(name) * 7.2
        pills.append(f'<g transform="translate({px:.1f},0)"><rect x=".5" y=".5" width="{pw - 1:.1f}" height="25" rx="12.5" '
                     f'fill="{t["card"]}" stroke="{t["border"]}"/><circle cx="14" cy="13" r="4" fill="{color}"/>'
                     f'<text x="24" y="17.5" class="fg" font-size="11.5">{escape(name)}</text></g>')
        px += pw + 8
    loop = px  # width of one full set; two copies make the loop seamless
    strip = "".join(pills)
    css = k.kf("mq", [(0, "transform:translateX(0)"), (100, f"transform:translateX(-{loop:.1f}px)")])
    css += f".mq{{animation:mq {loop / speed:.1f}s linear infinite}}"
    fade = (f'<linearGradient id="mqf" x1="0" x2="1"><stop offset="0" stop-color="{t["card"]}"/>'
            f'<stop offset=".08" stop-color="{t["card"]}" stop-opacity="0"/><stop offset=".92" stop-color="{t["card"]}" '
            f'stop-opacity="0"/><stop offset="1" stop-color="{t["card"]}"/></linearGradient>')
    body = (f'<defs><clipPath id="mqc"><rect x="{x}" y="{y}" width="{w}" height="27"/></clipPath>{fade}</defs>'
            f'<g clip-path="url(#mqc)"><g transform="translate({x},{y})"><g class="mq">{strip}'
            f'<g transform="translate({loop:.1f},0)">{strip}</g></g></g></g>'
            f'<rect x="{x}" y="{y}" width="{w}" height="27" fill="url(#mqf)"/>')
    return css, body


# bottom row of the header, laid out on the same 840px grid as header.svg
PAD_LEFT = 36            # pills start under the "hey there" text
ROW_GAP = 4              # the &nbsp; between the two pills in README.md
PANEL_X, PANEL_W, PANEL_RIGHT = 506, 310, 816   # same column as the whoami card
ROW_H = 48


def pill_width(text: str) -> int:
    return int(46 + len(text) * 7.3)  # same formula as svgkit.link


def padded_link(icon: str, text: str, pad: int):
    """svgkit.link with transparent space on the left (to line up with the header text)."""
    inner = k.link(icon, text)

    def build(t, mode):
        w = pill_width(text)
        svg = inner(t, mode)
        body = svg[svg.index(">") + 1:svg.rindex("</svg>")]
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w + pad}" height="32" viewBox="0 0 {w + pad} 32" '
                f'role="img" aria-label="{escape(text)}"><g transform="translate({pad},0)">{body}</g></svg>\n')
    return build


def favorites_width() -> int:
    left = PAD_LEFT + pill_width(LINKS[0][2]) + ROW_GAP + pill_width(LINKS[1][2])
    return W - left - 6  # 6px of slack so the row never wraps


def favorites(t, mode):
    fw = favorites_width()
    start = W - fw - 6                    # where this image begins on the 840px grid
    x = PANEL_RIGHT - PANEL_W - start     # so the panel sits exactly under the whoami card
    cmd = "$ uses"
    css, strip = marquee(t, x + 82, 11, PANEL_W - 94, FAVORITES)
    body = (f'<rect x="{x + .5}" y=".5" width="{PANEL_W - 1}" height="{ROW_H - 1}" rx="10" fill="{t["card"]}" stroke="{t["border"]}"/>'
            f'<text x="{x + 18}" y="29" class="mu" font-size="12">{cmd}</text>'
            f'<path d="M{x + 72} 12V36" stroke="{t["border"]}"/>{strip}')
    return k.svg(fw, ROW_H, t, css, body, "favorites: " + ", ".join(n for n, _ in FAVORITES))


# whoami titles: typed after `$ whoami`, then thrown by a stick figure next to "hey there, i'm"
TITLES_WHOAMI = ["a Software developer", "a Fullstack developer", "a Cloud developer", "a Web developer",
                 "an MLOps engineer", "a DevOps engineer", "a Go developer", "a Linux enthusiast", "an Infra builder", "a Problem solver"]
CARD_X, CARD_Y, CARD_W, CARD_H = 506, 30, 310, 160
PROMPT_Y = CARD_Y + 27               # baseline of "$ whoami"
LINE_Y = CARD_Y + 39                 # separator under the prompt: the figure stands on it
CARD_CW = 7.2                        # monospace advance at 12px
FIG_X = CARD_X + 22 + 9 * CARD_CW + 7   # just right of "$ whoami "
OUT_X = FIG_X + 12                   # typed answer starts right of the figure
HEY_Y = 72                           # baseline of "hey there, i'm"
HEY_CW = 10.2                        # monospace advance at 17px
LAND_X = 36 + len("hey there, i'm ") * HEY_CW
SCALE = 17 / 12                      # card text -> header text
TYPE_CHAR, ERASE_CHAR = .08, .035
EPS = .01


class Track:
    """Keyframes for one CSS property, given in seconds and converted to % of the loop."""

    def __init__(self, total: float, fmt):
        self.total, self.fmt, self.frames, self.steps = total, fmt, {}, set()

    def at(self, sec: float, *v):
        self.frames[round(sec, 3)] = self.fmt(*v)  # same instant: last write wins
        return self

    def hold(self, sec: float, *v):
        """Keep the previous value until `sec`, then switch to v instantly.
        Done with `animation-timing-function: step-end` on the previous keyframe: no in-between state at all
        (two keyframes a few ms apart would still be interpolated, e.g. a 360deg spin back in 20ms)."""
        key = round(sec, 3)
        before = [k for k in self.frames if k < key]
        if before:
            self.steps.add(max(before))
        return self.at(sec, *v)

    def css(self, name: str) -> str:
        frames = [(sec, val) for sec, val in sorted(self.frames.items()) if 0 <= sec <= self.total]
        body = "".join(f"{sec / self.total * 100:.3f}%{{{val}"
                       + (";animation-timing-function:step-end" if sec in self.steps else "") + "}"
                       for sec, val in frames)
        return f"@keyframes {name}{{{body}}}" + f".{name}{{animation:{name} {self.total}s linear infinite}}"


def show_len(i: int) -> float:
    """Title on display: until the figure has finished its move (+ a short breath)."""
    move = MOVES[i % len(MOVES)][1]
    return max(T_SHOW, T_MOVE_START + move[-1][0] + T_AFTER_MOVE)


def after_landing(i: int) -> float:
    """Landing -> end of the slot: the figure, with the title erased so that it ends with it."""
    title, move = TITLES_WHOAMI[i], MOVES[i % len(MOVES)][1]
    return max(T_MOVE_START + move[-1][0], T_MIN_SHOW + len(title) * ERASE_CHAR) + T_GAP


def slot_len(title: str) -> float:
    i = TITLES_WHOAMI.index(title)
    return T_LEAD + len(title) * TYPE_CHAR + T_LOOK + T_RELEASE + T_FLIGHT + after_landing(i)


T_LEAD, T_LOOK, T_THROW, T_FLIGHT, T_SHOW, T_GAP = .35, .7, 1.25, 1.1, 2.2, .15
T_MOVE_START, T_AFTER_MOVE = .45, .45   # landing -> figure starts / figure ends -> cursor comes back
T_MIN_SHOW = .5      # the title stays at least this long before being erased
T_RELEASE = 1.0   # from the first step to the moment the line leaves the hands

# limb angles (deg) for a figure facing +x; negative = forward. tor = torso lean around the hips
LIMBS = ["th1", "kn1", "th2", "kn2", "tor", "ar1", "el1", "ar2", "el2", "nk"]
POSES = {
    #          th1  kn1  th2  kn2  tor  ar1  el1  ar2  el2   nk
    "idle":    (-3,   5,   4,   6,   0,   8, -16,  -6, -14,   0),
    "idle2":   (-3,   6,   4,   7,   1,  10, -18,  -4, -16,   2),
    "look":    (-3,   5,   4,   6,  -4,  10, -20,  -2, -22,   8),
    "step":    (-22,  8,  16,  28,  -6, -14, -10,  14, -16,   4),
    "reach":   (-44, 70, -22,  56, -32, -58, -18, -50, -24,  10),
    "lift":    (-4,   6,   4,   8,   4, -168, -12, -160, -18, -6),
    "windup":  (-24, 26,  28,  14,  20,  148, -46, 140, -40, -10),
    "release": (-40, 12,  32,  34, -24, -150,  -4, -142, -8,   6),
    "follow":  (-34, 18,  28,  40, -18, -56, -12, -48, -16,   4),
    # acrobatics, made while the title is on display
    "crouch2": (-50, 92, -46, 88, -22,  40, -10,  34, -12,   6),
    "takeoff": (-4,   0,   4,   0,   2, -150,  0, -140,  0,  -6),
    "tuck":    (-122, 150, -112, 146, -8, -58, -62, -48, -70, 12),
    "layout":  (-4,   0,   8,   0,   0, -95,   0,  95,   0,  -4),
    "star":    (-36,  0,  36,   0,   0, -148,  0, 148,   0,  -4),
    "hand":    (-8,   4,  10,   4,   0, -158,  0, 158,   0,  50),
    "hsplit":  (-42,  0,  42,   0,   0, -158,  0, 158,   0,  50),
    "hwalk_a": (-14,  6,  16,   6,   0, -146,  0, 166,   0,  50),
    "hwalk_b": (-14,  6,  16,   6,   0, -166,  0, 146,   0,  50),
    "land":    (-44, 70, -38, 64, -18, -62, -14, -54, -18,   4),
    "pike":    (-108, 0, -102,  0, -24, -72,   0, -64,   0,  12),
    # push-ups: body rotated forward (+62deg / +75deg), arms vertical in the world, elbows going back
    "runA":    (-38, 20,  30,  60, -12,  40, -70, -48, -60,   4),
    "runB":    (30,  60, -38,  20, -12, -48, -60,  40, -70,   4),
    "plank":   (-2,   0,   2,   0,   0, -62,   0, -60,   0,  -8),
    "pushdn":  (-2,   0,   2,   0,   0, -30, -65, -28, -66, -12),
}

# one acrobatic figure per title, and each one carries the figure to the other end of the `$ whoami` line.
# Written in a "forward" frame: start at x=0 facing the way it travels (+1), end at x=CROSS.
# The thrower mirrors it (x and facing) when the figure starts from the right end.
# steps: (seconds from start, pose, body y, whole-body rotation around the hips, x, facing or None)
CROSS = 150          # local units (x1.25 px): from just after "whoami" to the right end of the line
_roll_y = lambda deg: round(11.2 - max(17 * -math.cos(math.radians(deg)), 7), 1)


def _superflip(turn, air, high, back):
    """One big flip from 0 to CROSS; back flips are done facing away from where they go."""
    f = -1 if back else 1
    lead = [(0, "idle", 0, 0, 0, None)] + ([(.12, "idle", 0, 0, 0, -1)] if back else [])
    return lead + [(.3, "crouch2", 3, 0, 0, f), (.44, "takeoff", -9, turn * .1, 12, f),
                   (.62, air, high, turn * .45, 62, f), (.8, air, high * .8, turn * .78, 112, f),
                   (.96, "land", 3, turn, CROSS, f), (1.25, "idle", 0, turn, CROSS, f)]


def _run(t0, x0, x1, stride=.15):
    steps, n = [], max(2, round(abs(x1 - x0) / 14))
    for k in range(n + 1):
        steps.append((t0 + k * stride, "runA" if k % 2 == 0 else "runB", -1.2 * (k % 2), 0, x0 + (x1 - x0) * k / n, 1))
    return steps


def _carts(t0, n, dur=.62):
    out = [(t0, "star", -5, 0, 0, 1)]
    for k in range(n):
        x0, x1, b = CROSS * k / n, CROSS * (k + 1) / n, 360 * k
        for q in range(1, 5):
            out.append((t0 + k * dur + q * dur / 4, "star", -7.5 if q == 2 else -6 if q != 4 else -5,
                        b + 90 * q, x0 + (x1 - x0) * q / 4, 1))
    return out


def _walkovers(t0, n=3, dur=.75, hold_in=1):
    out, t = [], t0
    for k in range(n):
        x = CROSS * k / n
        step = CROSS / n
        b = 360 * k
        out += [(t, "takeoff", -2, b + 50, x + step * .1, 1), (t + dur * .3, "hand", -6.1, b + 180, x + step * .35, 1)]
        if k == hold_in:  # a proper handstand in the middle, legs opening and closing
            out += [(t + dur * .3 + .35, "hsplit", -6.1, b + 180, x + step * .35, 1),
                    (t + dur * .3 + .7, "hand", -6.1, b + 180, x + step * .35, 1)]
            t += .7
        out += [(t + dur * .65, "star", -4, b + 280, x + step * .75, 1), (t + dur, "land", 3, b + 360, x + step, 1)]
        t += dur + .1
    return out + [(t + .1, "idle", 0, 360 * n, CROSS, 1)]


def _rolls(t0, n=4, dur=.62):
    out = [(t0, "crouch2", 4, 0, 0, 1)]
    for k in range(n):
        for q in range(1, 9):
            deg = 360 * k + 45 * q
            out.append((t0 + .1 + k * dur + q * dur / 8, "tuck", _roll_y(deg), deg, CROSS * (k + q / 8) / n, 1))
    end = t0 + .1 + n * dur
    return out + [(end + .15, "crouch2", 4, 360 * n, CROSS, 1), (end + .4, "idle", 0, 360 * n, CROSS, 1)]


def _handwalk(t0, steps=9, dur=.2):
    out = [(t0, "crouch2", 3, 0, 0, 1), (t0 + .2, "takeoff", -2, 60, 4, 1), (t0 + .45, "hand", -6.1, 180, 10, 1)]
    for j in range(steps):
        out.append((t0 + .65 + j * dur, "hwalk_a" if j % 2 == 0 else "hwalk_b", -6.1, 180, 10 + (CROSS - 22) * (j + 1) / steps, 1))
    t = t0 + .65 + steps * dur
    return out + [(t + .2, "takeoff", -2, 300, CROSS - 6, 1), (t + .4, "land", 3, 360, CROSS, 1), (t + .65, "idle", 0, 360, CROSS, 1)]


MOVES = [
    ("backflip", _superflip(-360, "tuck", -21, back=True)),
    ("cartwheels", [(0, "idle", 0, 0, 0, None), (.15, "crouch2", 2, 0, 0, 1)] + _carts(.3, 4)
                   + [(.3 + 4 * .62 + .25, "idle", 0, 1440, CROSS, 1)]),
    ("frontflip", _superflip(360, "tuck", -21, back=False)),
    ("handstand", [(0, "idle", 0, 0, 0, None), (.2, "crouch2", 3, 0, 0, 1)] + _walkovers(.4)),
    ("layout", _superflip(-360, "layout", -21, back=True)),
    ("rolls", [(0, "idle", 0, 0, 0, None)] + _rolls(.15)),
    ("double", [(0, "idle", 0, 0, 0, None), (.12, "idle", 0, 0, 0, -1), (.3, "crouch2", 3, 0, 0, -1),
                (.42, "takeoff", -10, -40, 10, -1), (.58, "tuck", -19, -250, 45, -1), (.74, "tuck", -22, -440, 85, -1),
                (.9, "tuck", -18, -620, 125, -1), (1.04, "land", 3, -720, CROSS, -1), (1.32, "idle", 0, -720, CROSS, -1)]),
    ("handwalk", [(0, "idle", 0, 0, 0, None)] + _handwalk(.15)),
    ("aerial", [(0, "idle", 0, 0, 0, None)] + _run(.1, 0, 70)
               + [(.85, "crouch2", 3, 0, 76, 1), (1.0, "takeoff", -10, 40, 88, 1), (1.18, "star", -20, 180, 112, 1),
                  (1.34, "star", -16, 300, 136, 1), (1.48, "land", 3, 360, CROSS, 1), (1.75, "idle", 0, 360, CROSS, 1)]),
    ("pushups", [(0, "idle", 0, 0, 0, None)] + _run(.1, 0, CROSS)
                + [(1.8, "idle", 0, 0, CROSS, -1), (2.0, "crouch2", 3, 0, CROSS, -1), (2.25, "plank", 6, 62, CROSS - 4, -1)]
                + [st for j in range(3) for st in [(2.55 + j * .5, "pushdn", 8.4, 75, CROSS - 4, -1),
                                                   (2.8 + j * .5, "plank", 6, 62, CROSS - 4, -1)]]
                + [(4.05, "crouch2", 3, 0, CROSS, -1), (4.3, "idle", 0, 0, CROSS, -1)]),
]
# never two flips in a row (even number of titles, so it also holds across the loop,
# and the figure is back on the left when the loop starts again)
FLIPS = {"backflip", "frontflip", "layout", "double", "aerial"}
MOVE_ORDER = ["backflip", "cartwheels", "frontflip", "handstand", "layout",
              "rolls", "double", "handwalk", "aerial", "pushups"]
_by_name = dict(MOVES)
MOVES = [(n, _by_name[n]) for n in MOVE_ORDER]


def title_thrower(t) -> tuple[str, str]:
    """Answers typed after `$ whoami`, picked up by a stick figure and thrown next to "hey there, i'm"."""
    n = len(TITLES_WHOAMI)
    total = round(sum(slot_len(x) for x in TITLES_WHOAMI), 2)
    clip = Track(total, lambda px: f"width:{px:.1f}px")
    caret = Track(total, lambda x, y, sc: f"transform:translate({x:.1f}px,{y:.1f}px) scale({sc:.3f})")
    cvis = Track(total, lambda o: f"opacity:{o}")
    in_card = lambda c: (OUT_X + 1 + c * CARD_CW, PROMPT_Y - 10, 1)                     # after c typed chars
    in_hey = lambda c: (LAND_X + 1 + c * HEY_CW, HEY_Y - 10 * SCALE, SCALE)            # after c chars up there
    typed = [Track(total, lambda o: f"opacity:{o}") for _ in TITLES_WHOAMI]
    fly = [Track(total, lambda x, y, a, sc, o: f"opacity:{o};transform:translate({x:.1f}px,{y:.1f}px) "
                                               f"rotate({a:.1f}deg) scale({sc:.3f})") for _ in TITLES_WHOAMI]
    erase = [Track(total, lambda px: f"width:{px:.1f}px") for _ in TITLES_WHOAMI]
    face = Track(total, lambda f: f"transform:scaleX({f})")
    sink = Track(total, lambda y: f"transform:translateY({y:.2f}px)")
    shift = Track(total, lambda x: f"transform:translateX({x:.1f}px)")
    spin = Track(total, lambda d: f"transform:rotate({d}deg)")
    limbs = {nm: Track(total, lambda d: f"transform:rotate({d}deg)") for nm in LIMBS}

    def pose(sec, name, y=0.0, dx=None):
        for nm, d in zip(LIMBS, POSES[name]):
            limbs[nm].at(sec, d)
        sink.at(sec, y)
        if dx is not None:
            shift.at(sec, dx)

    def turn(sec, f):
        face.hold(sec, f)

    def breathe(t0, t1, name="idle"):
        sec, i = t0, 0
        while sec < t1:
            pose(sec, name if i % 2 == 0 else "idle2", -.5 * (i % 2))
            sec += .7
            i += 1
        pose(t1, name)

    cw = lambda title: len(title) * CARD_CW     # text width at 12px
    # flying copy is drawn centred on its own origin, so it can spin around its middle
    centre = lambda left, y, title, sc: (left + cw(title) * sc / 2, y - 4 * sc)

    clip.at(0, 0); caret.at(0, *in_card(0)); cvis.at(0, 1)
    face.at(0, 1); shift.at(0, 0); spin.at(0, 0); pose(0, "idle")
    for i, title in enumerate(TITLES_WHOAMI):  # nothing on display when the readme loads
        x, y = centre(LAND_X, HEY_Y, title, SCALE)
        fly[i].at(0, x, y, 0, SCALE, 0)
        erase[i].at(0, 0)
        typed[i].at(0, 0)

    sec = 0.0
    for i, title in enumerate(TITLES_WHOAMI):
        w = cw(title)
        # which end of the line the figure is at: each figure carries it to the other end
        base = 0 if i % 2 == 0 else CROSS        # local units
        sgn = 1 if base == 0 else -1             # direction of the typed answer / of the next crossing
        fig_x = FIG_X + base * 1.25              # in svg px
        turn(sec + .05, sgn)                     # look at the answer being typed
        # 1. type the answer, the figure watches it come
        for j, tr in enumerate(typed):
            tr.hold(sec, 1 if j == i else 0)
        breathe(sec, sec + T_LEAD + len(title) * TYPE_CHAR, "look")
        sec += T_LEAD
        for c in range(1, len(title) + 1):
            sec += TYPE_CHAR
            clip.hold(sec, c * CARD_CW); caret.hold(sec, *in_card(c))
        breathe(sec, sec + T_LOOK, "look")
        sec += T_LOOK

        # 2. the throw: step in, crouch, grab, lift, turn, wind up, release, follow through
        g = sec
        pose(g + .12, "step", 0, base + sgn * 1.5)
        pose(g + .3, "reach", 3.2, base + sgn * 2)
        grab = g + .38
        x0, y0 = centre(OUT_X, PROMPT_Y, title, 1)
        fly[i].hold(grab, x0, y0, 0, 1, 1)       # appears in place of the typed line, instantly
        erase[i].hold(grab, w + 20)
        typed[i].hold(grab + .01, 0)
        clip.hold(grab + .01, 0)
        cvis.hold(grab, 0)                       # the figure takes the line: the cursor goes away
        fly[i].at(grab + .1, x0 - 2, y0 - 4, -3, 1, 1)
        pose(g + .55, "lift", -.5, base + sgn * 1)
        fly[i].at(g + .55, fig_x + 10, LINE_Y - 46, 4, 1, 1)             # held by the middle, over the head
        turn(g + .62, -1)                                                # throws towards "hey there, i'm"
        pose(g + .85, "windup", 1.6, base - 3)
        fly[i].at(g + .85, fig_x + 22, LINE_Y - 41, 12, 1, 1)            # pulled back behind the head, tilted
        release = g + T_RELEASE
        pose(release, "release", 1, base + 2)
        rx, ry = fig_x - 6, LINE_Y - 50
        fly[i].at(release, rx, ry, -8, 1, 1)
        pose(g + 1.15, "follow", 1.2, base + 2.5)
        pose(g + T_THROW, "idle", 0, base + 2.5)
        sec = release
        # 3. flight: arc, wobble and grow, then a little bounce on landing
        lx, ly = centre(LAND_X, HEY_Y, title, SCALE)
        steps = 18
        import math
        for j in range(1, steps + 1):
            f = j / steps
            ease = f * f * (3 - 2 * f) * .35 + f * .65
            x = rx + (lx - rx) * ease
            y = ry + (ly - ry) * f - 22 * 4 * f * (1 - f)
            ang = -8 * (1 - f) + 16 * math.sin(f * math.pi * 2.2) * (1 - f)
            fly[i].at(sec + f * T_FLIGHT, x, y, ang, 1 + (SCALE - 1) * f, 1)
        land = sec + T_FLIGHT
        fly[i].at(land + .08, lx, ly + 2.5, 2, SCALE * 1.06, 1)
        fly[i].at(land + .2, lx, ly - 1, -1, SCALE * .98, 1)
        fly[i].at(land + .32, lx, ly, 0, SCALE, 1)
        # the figure walks back to its spot and looks at the card again
        pose(land - .3, "step", 0, base + sgn * 1)
        turn(land - .1, sgn)
        pose(land + .1, "idle", 0, base)
        sec = land
        # 4. on display, then erased char by char (so the loop ends and starts empty);
        #    meanwhile the figure greets the reader, with a different gesture each time
        g0 = sec + T_MOVE_START
        _, moves = MOVES[i % len(MOVES)]
        breathe(sec + .2, g0)
        spin.hold(g0, 0)
        prev_rot = 0
        for dt, name, y, rot, dx, f in moves:
            pose(g0 + dt, name, y, base + sgn * dx)        # mirrored when starting from the right end
            if rot != prev_rot and (rot - prev_rot) % 360 == 0:
                spin.hold(g0 + dt, rot)    # same posture, no spin back
            else:
                spin.at(g0 + dt, rot)
            prev_rot = rot
            if f is not None:
                turn(g0 + dt, sgn * f)
        end = g0 + moves[-1][0]
        spin.hold(end + .02, 0)        # a whole number of turns: back to 0 instantly (no spin back)
        # (no going back: the figure stays at the other end, the next answer is typed on its other side)
        # 5. the cursor comes back up there and erases the title, timed so that the last character
        #    goes exactly when the figure lands; then it jumps to whoami and the next answer follows
        e = max(land + T_MIN_SHOW, end - len(title) * ERASE_CHAR)
        caret.hold(e, *in_hey(len(title)))
        cvis.hold(e, 1)
        for c in range(len(title) - 1, -1, -1):
            e += ERASE_CHAR
            erase[i].hold(e, c * CARD_CW)
            caret.hold(e, *in_hey(c))
        fly[i].hold(e + .02, lx, ly, 0, SCALE, 0)
        sec = max(end, e)
        caret.hold(sec + .05, *in_card(0))       # over to whoami for the next answer
        sec += T_GAP
    assert abs(sec - total) < .05, (sec, total)
    # what appears/disappears ends on its last state and switches at the loop boundary (it is hidden then);
    # the body, which is always visible, blends back into its starting pose instead of snapping
    for tr in [clip, caret, cvis, *typed, *fly, *erase]:
        tr.frames[round(total, 3)] = tr.frames[max(tr.frames)]
    for tr in [face, sink, shift, spin, *limbs.values()]:
        tr.frames[round(total, 3)] = tr.frames[0.0]

    css = [tr.css(nm) for nm, tr in [("tc", clip), ("tk", caret), ("tv", cvis), ("ff", face), ("fs", sink), ("fx", shift), ("fr", spin)]]
    css += [tr.css(f"f{nm}") for nm, tr in limbs.items()]
    body = [f'<clipPath id="tclip"><rect class="tc" x="{OUT_X}" y="{PROMPT_Y - 11}" height="15" width="0"/></clipPath>',
            '<g clip-path="url(#tclip)">']
    for i, title in enumerate(TITLES_WHOAMI):
        css.append(typed[i].css(f"ty{i}"))
        body.append(f'<text class="fg ty{i}" x="{OUT_X}" y="{PROMPT_Y}" font-size="12">{escape(title)}</text>')
    body.append("</g>")
    body.append('<g class="tk"><g class="tv"><rect class="cur ac" x="0" y="0" width="7" height="12"/></g></g>')

    # the figure (drawn before the flying titles so they pass in front of it)
    ink = lambda wdt=1.6: f'stroke="{t["ac"]}" stroke-width="{wdt}" stroke-linecap="round" stroke-linejoin="round" fill="none"'
    limb = lambda a, b, l1, l2, wdt=1.6: (
        f'<g class="f{a}"><line x1="0" y1="0" x2="0" y2="{l1}" {ink(wdt)}/>'
        f'<g transform="translate(0,{l1})"><g class="f{b}"><line x1="0" y1="0" x2="0" y2="{l2}" {ink(wdt)}/>'
        f'</g></g></g>')
    foot = f'<line x1="0" y1="0" x2="2.2" y2="0" {ink(1.6)}/>'
    leg = lambda a, b: (f'<g class="f{a}"><line x1="0" y1="0" x2="0" y2="5.6" {ink(1.8)}/>'
                        f'<g transform="translate(0,5.6)"><g class="f{b}"><line x1="0" y1="0" x2="0" y2="5.6" {ink(1.8)}/>'
                        f'<g transform="translate(0,5.6)">{foot}</g></g></g></g>')
    figure = (f'<g transform="translate({FIG_X},{LINE_Y - .8}) scale(1.25)"><g class="fx"><g class="ff"><g class="fs">'
              f'<g transform="translate(0,-11.2)"><g class="fr">{leg("th2", "kn2")}'
              f'<g class="ftor">'
              f'<g transform="translate(0,-8.6)">{limb("ar2", "el2", 4.8, 4.4)}</g>'
              f'<path d="M0 0 L0.4 -9.2" {ink(2.1)}/>'
              f'<g transform="translate(0.4,-9.6)"><g class="fnk"><line x1="0" y1="0" x2="0" y2="-1.6" {ink(1.6)}/>'
              f'<circle cx="0.4" cy="-4.9" r="3.3" fill="{t["ac"]}"/>'
              f'<circle cx="1.7" cy="-5.4" r=".62" fill="{t["card"]}"/><circle cx="3.1" cy="-5.4" r=".62" fill="{t["card"]}"/>'
              f'</g></g>'
              f'<g transform="translate(0,-8.6)">{limb("ar1", "el1", 4.8, 4.4)}</g>'
              f'</g>{leg("th1", "kn1")}</g></g></g></g></g></g>')
    body.append(figure)
    for i, title in enumerate(TITLES_WHOAMI):
        w = cw(title)
        css.append(fly[i].css(f"fy{i}") + erase[i].css(f"fe{i}"))
        body.append(f'<clipPath id="fc{i}"><rect class="fe{i}" x="{-w / 2:.1f}" y="-14" height="22" width="0"/></clipPath>'
                    f'<g class="fy{i}"><text class="ac" x="{-w / 2:.1f}" y="4" font-size="12" clip-path="url(#fc{i})">'
                    f'{escape(title)}</text></g>')
    return "".join(css), "".join(body)


# "I build ..." words: typed, held, erased one character at a time, then the next one
BUILD_WORDS = ["software", "fullstack apps", "devops infrastructure", "cloud deployments", "ml pipelines",
               "microservices", "cli tools", "dev environments", "little games"]
BUILD_Y = 191                    # baseline of "I build"
BUILD_FS, BUILD_CW = 17, 10.2    # monospace advance = 0.6em
WORD_X = 36 + len("I build ") * BUILD_CW
W_TYPE, W_ERASE = .09, .045      # seconds per character
W_HOLD, W_PAUSE = 2.4, .35       # word fully shown / empty line before the next word


def typewriter(t) -> tuple[str, str]:
    """One clip + one cursor shared by all words, moving in character-sized stairs;
    each word is only visible during its own window."""
    total = round(sum(len(w) * (W_TYPE + W_ERASE) + W_HOLD + W_PAUSE for w in BUILD_WORDS), 2)
    width = Track(total, lambda px: f"width:{px:.1f}px")
    caret = Track(total, lambda px: f"transform:translateX({px:.1f}px)")
    shown = [Track(total, lambda o: f"opacity:{o}") for _ in BUILD_WORDS]

    def chars(sec, n):
        width.hold(sec, n * BUILD_CW)
        caret.hold(sec, n * BUILD_CW)

    width.at(0, 0); caret.at(0, 0)
    sec = 0.0
    for i, word in enumerate(BUILD_WORDS):
        for j, tr in enumerate(shown):
            tr.hold(sec, 1 if j == i else 0)
        sec += W_PAUSE / 2
        for c in range(1, len(word) + 1):       # type
            sec += W_TYPE
            chars(sec, c)
        sec += W_HOLD
        for c in range(len(word) - 1, -1, -1):  # erase, last character first
            sec += W_ERASE
            chars(sec, c)
        sec += W_PAUSE / 2
    for tr in [width, caret, *shown]:
        tr.frames[round(total, 3)] = tr.frames[max(tr.frames)]  # end on the last state, restart at 0%

    css = [width.css("bw"), caret.css("bc")]
    body = [f'<clipPath id="bclip"><rect class="bw" x="{WORD_X:.1f}" y="{BUILD_Y - 15}" height="21" width="0"/></clipPath>',
            '<g clip-path="url(#bclip)">']
    for i, word in enumerate(BUILD_WORDS):
        css.append(shown[i].css(f"bs{i}"))
        body.append(f'<text class="ac bs{i}" x="{WORD_X:.1f}" y="{BUILD_Y}" font-size="{BUILD_FS}">{escape(word)}</text>')
    body.append("</g>")
    body.append(f'<g class="bc"><rect class="cur ac" x="{WORD_X + 1:.1f}" y="{BUILD_Y - 13}" width="9" height="16"/></g>')
    return "".join(css), "".join(body)


def header(data):
    """Business-card header: greeting + github login on the left, a live `whoami` panel on the right."""
    H = 202
    login = data["login"]
    rows = [("latest", data["latest"] or "—"), ("pushed", ago(data["pushed"])),
            ("streak", f'{data["streak"]} day{"s" if data["streak"] != 1 else ""}' if data["streak"] is not None else "—"),
            ("top lang", data["langs"][0][0].lower() if data["langs"] else "—"),
            ("based in", (data["location"] or "—").lower())]

    def build(t, mode):
        name, _ = k.text_path(login, 78, 34, HEY_Y + 78)
        css = k.BLINK
        body = [f'<text x="36" y="{HEY_Y}" class="mu" font-size="17">hey there, i\'m</text>',
                f'<g fill="{t["fg"]}">{name}</g>',
                f'<text x="36" y="{BUILD_Y}" class="mu" font-size="{BUILD_FS}">I build</text>']
        bcss, words = typewriter(t)
        css += bcss
        body.append(words)
        cx, cy, cw, ch = CARD_X, CARD_Y, CARD_W, CARD_H
        body += [f'<rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="10" fill="{t["card"]}" stroke="{t["border"]}"/>',
                 f'<text x="{cx + 22}" y="{cy + 27}" class="mu" font-size="12">$ whoami</text>',
                 f'<path d="M{cx + 22} {cy + 39}H{cx + cw - 22}" stroke="{t["border"]}"/>']
        for i, (key, val) in enumerate(rows):
            y = cy + 62 + i * 21
            css += k.kf(f"row{i}", [(0, "opacity:0"), (8 + i * 10, "opacity:0"), (18 + i * 10, "opacity:1"), (100, "opacity:1")])
            body.append(f'<g style="animation:row{i} 2.5s ease-out 1 forwards">'
                        f'<text x="{cx + 22}" y="{y}" class="ac" font-size="12.5">{escape(key)}</text>'
                        f'<text x="{cx + cw - 22}" y="{y}" class="fg" font-size="12.5" text-anchor="end">{escape(val)}</text></g>')
        fcss, scene = title_thrower(t)  # drawn last: the titles fly over everything
        css += fcss
        body.append(scene)
        label = (f"hey there, i'm {login} — " + ", ".join(TITLES_WHOAMI)
                 + ". I build " + ", ".join(BUILD_WORDS))
        return k.svg(W, H, t, css, "".join(body), label)
    return build


# ------------------------------------------------------------------ organisation card
ORG_NODES = [(560, 80, ""), (610, 80, ""), (660, 80, "v0.5"), (640, 40, ""), (700, 40, ""),
             (740, 80, "v1.0"), (700, 120, ""), (790, 80, "")]
ORG_HOPS = [(0, 1), (1, 2), (1, 3), (3, 4), (2, 6), (4, 5), (6, 5), (5, 7)]


def org_card(repo_count: int | None, avatar: str | None):
    H = 160

    def build(t, mode):
        cycle, start, hop = 10.0, 0.8, 0.55
        css, art = k.network(t, ORG_NODES, ORG_HOPS, prefix="o", cycle=cycle, start=start, hop=hop,
                             hold_until=start + len(ORG_HOPS) * hop + 3.0, shape="commit", dashed=False)
        count = f"{repo_count} public projects · " if repo_count else ""
        if avatar:  # org logo on the soft tile
            logo = ('<clipPath id="av"><rect x="33" y="33" width="34" height="34" rx="7"/></clipPath>'
                    f'<image href="{avatar}" x="33" y="33" width="34" height="34" clip-path="url(#av)"/>')
        else:
            logo = '<text x="50" y="57" class="ac" font-size="15" font-weight="700" text-anchor="middle">BUT</text>'
        body = [k.card(W, H),
                f'<rect x="28" y="28" width="44" height="44" rx="10" fill="{t["soft"]}" stroke="{t["ac"]}" stroke-width="1.5"/>',
                logo,
                f'<text x="88" y="46" class="fg" font-size="17" font-weight="700">{ORG}</text>',
                '<text x="88" y="66" class="mu" font-size="12">bachelor of technology in computer science</text>',
                '<text x="28" y="102" class="mu" font-size="12">archive of my 3 years of university projects,</text>',
                '<text x="28" y="120" class="mu" font-size="12">mirrored from the university gitlab with full history.</text>',
                f'<text x="28" y="{H - 18}" class="ac" font-size="12">{escape(count)}see the organisation →</text>',
                f'<g transform="translate(-20,10)">{art}</g>']
        return k.svg(W, H, t, css, "".join(body), f"{ORG} — university projects archive")
    return build


# ------------------------------------------------------------------ data + activity
def fetch() -> dict:
    out = {"repos": 0, "stars": 0, "followers": 0, "contribs": None, "weeks": None, "langs": [],
           "org_repos": None, "org_avatar": None, "login": USER, "location": None,
           "latest": None, "pushed": None, "streak": None}
    try:
        user = k.gh(f"https://api.github.com/users/{USER}")
        repos = k.gh(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner")
    except Exception as e:  # offline: keep going with empty data
        print(f"warn: github api unavailable ({e})")
        return out
    own = [r for r in repos if not r["fork"]]
    out.update(repos=len(own), stars=sum(r["stargazers_count"] for r in own), followers=user["followers"],
               login=user["login"], location=user.get("location"))
    # latest project = most recently pushed repo, ignoring this profile repo (the bot pushes it daily)
    recent = sorted((r for r in own if r["name"].lower() != user["login"].lower()),
                    key=lambda r: r["pushed_at"] or "", reverse=True)
    if recent:
        out.update(latest=recent[0]["name"], pushed=recent[0]["pushed_at"])
    out["langs"] = k.lang_totals(own, LANG_EXCLUDE, REPO_EXCLUDE)
    try:
        org_repos = k.gh(f"https://api.github.com/orgs/{ORG}/repos?per_page=100&type=public")
        out["org_repos"] = len([r for r in org_repos if r["name"] != ".github"])
        org = k.gh(f"https://api.github.com/orgs/{ORG}")
        out["org_avatar"] = k.image_data_uri(org["avatar_url"] + "&s=96")
    except Exception as e:
        print(f"warn: org repos unavailable ({e})")
    if k.token():
        q = """query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{
               totalContributions weeks{contributionDays{contributionLevel contributionCount date}}}}}}"""
        try:
            cal = k.gh("https://api.github.com/graphql", {"query": q, "variables": {"u": USER}})
            cal = cal["data"]["user"]["contributionsCollection"]["contributionCalendar"]
            lv = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
            out["contribs"] = cal["totalContributions"]
            out["weeks"] = [[lv[d["contributionLevel"]] for d in w["contributionDays"]] for w in cal["weeks"]]
            days = [d for w in cal["weeks"] for d in w["contributionDays"]]
            if days and days[-1]["contributionCount"] == 0:
                days = days[:-1]  # nothing yet today: the streak is still alive
            streak = 0
            for d in reversed(days):
                if d["contributionCount"] == 0:
                    break
                streak += 1
            out["streak"] = streak
        except Exception as e:
            print(f"warn: graphql unavailable ({e})")
    return out


def activity(data):
    weeks = data["weeks"] or [[0] * 7 for _ in range(53)]
    stats = [(data["contribs"] if data["contribs"] is not None else "—", "contributions / year"),
             (data["repos"], "repositories"), (data["stars"], "stars"), (data["followers"], "followers")]
    cell, gap = 11, 3
    gx, gy = 36, 104
    grid_w = len(weeks) * (cell + gap) - gap
    H = gy + 7 * (cell + gap) + 30

    def build(t, mode):
        lv = k.LEVELS[mode]
        css = k.kf("scan", [(0, "transform:translateX(-30px);opacity:0"), (4, "opacity:.9"),
                            (60, f"transform:translateX({grid_w + 10}px);opacity:.9"),
                            (64, f"transform:translateX({grid_w + 10}px);opacity:0"),
                            (100, f"transform:translateX({grid_w + 10}px);opacity:0")])
        css += ".scan{animation:scan 9s linear infinite}"
        body = [k.card(W, H)]
        col = (W - 72) / len(stats)
        for i, (v, label) in enumerate(stats):
            x = 36 + i * col
            body.append(f'<text x="{x}" y="54" class="fg" font-size="26" font-weight="700">{v}</text>'
                        f'<text x="{x}" y="76" class="mu" font-size="12">{label}</text>')
        for wi, days in enumerate(weeks):
            for di, level in enumerate(days):
                body.append(f'<rect x="{gx + wi * (cell + gap)}" y="{gy + di * (cell + gap)}" width="{cell}" '
                            f'height="{cell}" rx="2.5" fill="{lv[level]}"/>')
        body.append(f'<defs><linearGradient id="sg" x1="0" x2="1"><stop offset="0" stop-color="{t["ac"]}" stop-opacity="0"/>'
                    f'<stop offset="1" stop-color="{t["ac"]}" stop-opacity=".45"/></linearGradient></defs>'
                    f'<g transform="translate({gx},{gy - 4})"><rect class="scan" width="30" '
                    f'height="{7 * (cell + gap) + 5}" rx="3" fill="url(#sg)"/></g>')
        ly = H - 14
        body.append(f'<text x="{gx}" y="{ly}" class="mu" font-size="10.5">last 12 months · updated {date.today():%Y-%m-%d}</text>')
        lx = gx + grid_w - 5 * 14 - 36
        body.append(f'<text x="{lx - 8}" y="{ly}" class="mu" font-size="10.5" text-anchor="end">less</text>')
        body += [f'<rect x="{lx + i * 14}" y="{ly - 9}" width="{cell}" height="{cell}" rx="2.5" fill="{c}"/>'
                 for i, c in enumerate(lv)]
        body.append(f'<text x="{lx + 5 * 14 + 4}" y="{ly}" class="mu" font-size="10.5">more</text>')
        return k.svg(W, H, t, css, "".join(body), "github activity")
    return build


# ------------------------------------------------------------------ main
def main() -> None:
    for i, (slug, icon, text) in enumerate(LINKS):
        k.write(OUT, f"link-{slug}", padded_link(icon, text, PAD_LEFT) if i == 0 else k.link(icon, text))
    k.write(OUT, "favorites", favorites)
    for slug, name, desc, lang, motif in PROJECTS:
        k.write(OUT, f"project-{slug}", k.project(name, desc, lang, motif))
    k.write(OUT, "stack", k.stack(STACK))
    data = fetch()
    k.write(OUT, "header", header(data))
    k.write(OUT, "org-but-lcoussy", org_card(data["org_repos"], data["org_avatar"]))
    for name in TITLES:
        k.write(OUT, f"title-{name.lower()}", k.title(name))
    k.write(OUT, "activity", activity(data))
    k.write(OUT, "langs", k.langs(data["langs"]))
    print(f"wrote {len(list(OUT.glob('*.svg')))} svg files to {OUT}")


if __name__ == "__main__":
    main()
