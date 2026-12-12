#!/usr/bin/env python3
"""Generate every SVG used by the Cleler profile README (light + dark variants).

Usage:
    GITHUB_TOKEN=... python3 scripts/build.py

Without a token, the static assets are still built; the activity grid falls
back to an empty calendar. The drawing code lives in svgkit.py.
"""
from __future__ import annotations

import json
import math
import re
from concurrent.futures import ThreadPoolExecutor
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

TITLES = ["Working on", "Projects", "Organisations", "Activity", "Stack"]

# the stack as a CI workflow graph: stages run one after the other, a stage can hold parallel jobs (a matrix);
# each job opens on its tools while it runs. Names keep their official casing.
PIPELINE = [
    ("Code", [("Languages", ["Go", "Python", "TypeScript", "JavaScript", "Shell"]),
              ("Frameworks", ["FastAPI", "Gin", "gRPC", "React", "NestJS", "Tailwind CSS"]),
              ("Databases", ["PostgreSQL", "MySQL", "SQLite"]),
              ("ML", ["PyTorch", "scikit-learn", "pandas", "Jupyter"])]),
    ("Versioning", [("Versioning", ["Git", "GitHub", "GitLab"])]),
    ("CI/CD", [("CI/CD", ["GitHub Actions", "GitLab CI"])]),
    ("Deploy", [("Containers", ["Docker", "Docker Compose", "Dev Containers"]),
                ("Clusters", ["Kubernetes", "k0s"]),
                ("Provisioning", ["Terraform", "PXE boot"])]),
    ("Run", [("Systems", ["Linux", "Alpine Linux"]), ("Storage", ["SeaweedFS"])]),
]
LOGOS = json.loads((Path(__file__).with_name("logos.json")).read_text())["logos"]   # make_logos.py (Simple Icons)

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


# ------------------------------------------------------------------ stack
def luminance(hex_color: str) -> float:
    """WCAG relative luminance of #rrggbb."""
    lin = lambda c: c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    r, g, b = (lin(int(hex_color[i:i + 2], 16) / 255) for i in (1, 3, 5))
    return .2126 * r + .7152 * g + .0722 * b


def contrast(c1: str, c2: str) -> float:
    l1, l2 = sorted((luminance(c1), luminance(c2)), reverse=True)
    return (l1 + .05) / (l2 + .05)


def logo(tool: str, t: dict, mode: str, size: float) -> str:
    """Brand logo of a tool drawn in a size x size box at the origin. Simple Icons paths take their brand color
    (the text color when it would not show on the theme); project artwork is an isolated svg image."""
    lg = LOGOS[tool]
    if mode in lg:   # artwork with its own styles: kept in its own document
        return f'<image width="{size}" height="{size}" href="{lg[mode]}"/>'
    c = lg["hex"] or t["fg"]
    # would not show on this theme's card (bright brand colors stay on light: their shapes are big enough)
    if contrast(c, t["card"]) < (2.5 if mode == "dark" else 1.3):
        c = t["fg"]
    rule = ' fill-rule="evenodd"' if lg.get("evenodd") else ""
    return f'<path transform="scale({size / 24:.4f})" d="{lg["path"]}" fill="{c}"{rule}/>'


def workflow(stages):
    """The stack drawn like a GitHub Actions run graph, filling an artifacts queue.
    Stages run left to right; the jobs of a stage (a matrix, in a tabbed box) start together and open one
    after the other on their tools. Each tool logo then leaves the panel and is pushed at the end of its
    stage's row in the artifacts queue under the graph. After "success" the queue is emptied (front first)
    and the run goes back to queued with an empty queue, which is frame 0."""
    JW, JH, PITCH, PAD = 116, 32, 40, 8          # job box, row pitch, padding inside a matrix
    TOP, LINE = 62, .4                           # matrix box top, edge light-up
    CW, ROW, ICON, QI = 6.9, 24, 18, 22          # advance at 11.5px, panel row, panel logo, queue logo
    QP, QROW, QGAP, QLABEL = 28, 32, 12, 104     # queue: logo pitch, row pitch, gap between jobs, label column
    EMIT, FLY, DRAIN = .22, .6, .05              # between two logos leaving a panel, flight, between two dequeues
    widths = [JW + 2 * PAD if len(jobs) > 1 else JW for _, jobs in stages]
    gap = (W - 72 - sum(widths)) / (len(stages) - 1)
    xs = [36 + sum(widths[:i]) + i * gap for i in range(len(stages))]
    port_y = TOP + PAD + JH / 2
    graph_b = TOP + 2 * PAD + max(len(j) for _, j in stages) * PITCH - (PITCH - JH)
    tools = [tl for _, jobs in stages for _, tls in jobs for tl in tls]
    sep_y = graph_b + 22
    q_top = sep_y + 38
    H = q_top + len(stages) * QROW + 6
    slots = {}
    for si, (_, jobs) in enumerate(stages):      # one row per stage, a small gap between its jobs
        x = 36 + QLABEL
        for _, tls in jobs:
            for tl in tls:
                slots[tl] = (x, q_top + si * QROW)
                x += QP
            x += QGAP

    # timeline (seconds): the run, success, then the queue is emptied and the run is queued again
    t, plan, edges = .6, [], []
    for _, jobs in stages:
        start, rows = t, []
        for _, tls in jobs:
            opened = t
            emits = [opened + .5 + r * EMIT for r in range(len(tls))]
            t = emits[-1] + .45
            rows.append((start, opened, emits, t))
        plan.append(rows)
        edges.append(t)
        t += LINE
    run0, finish = plan[0][0][0], t - LINE + FLY
    drain = {tl: finish + 2.6 + i * DRAIN for i, tl in enumerate(tools)}
    reset = drain[tools[-1]] + .6
    cyc = reset + .8
    pct = lambda sec: sec / cyc * 100
    step = lambda name, pts: k.kf(name, [(pct(sec), v) for sec, v in pts] + [(100, pts[-1][1])])
    stepped = lambda name: f'style="animation:{name} {cyc:.2f}s step-end infinite"'

    def build(t, mode):
        css = [k.kf("wfspin", [(0, "transform:rotate(0)"), (100, "transform:rotate(360deg)")]),
               ".wfs{transform-box:fill-box;transform-origin:center;animation:wfspin .9s linear infinite}"]
        body, over, fly = [k.card(W, H)], [], []
        # header: workflow name, trigger, status
        body.append(f'<text x="36" y="34" class="fg" font-size="13" font-weight="700">stack.yml</text>'
                    f'<text x="{36 + 10 * 7.8:.1f}" y="34" class="mu" font-size="11.5">on: push</text>')
        css.append(step("wfq", [(0, "opacity:1"), (run0, "opacity:0"), (reset, "opacity:1")]))
        css.append(step("wfrun", [(0, "opacity:0"), (run0, "opacity:1"), (finish, "opacity:0")]))
        css.append(step("wfok", [(0, "opacity:0"), (finish, "opacity:1"), (reset, "opacity:0")]))
        sx = W - 36
        body.append(f'<text x="{sx}" y="34" class="mu" font-size="11.5" text-anchor="end" {stepped("wfq")}>queued</text>'
                    f'<text x="{sx}" y="34" class="ac" font-size="11.5" text-anchor="end" {stepped("wfrun")}>in progress</text>'
                    f'<text x="{sx}" y="34" class="ac" font-size="11.5" text-anchor="end" {stepped("wfok")}>'
                    f'success · {finish - run0:.0f}s</text>')
        # edges between stages: grey, lit when the stage before is done, until the run is queued again
        for i in range(len(stages) - 1):
            x0, x1 = xs[i] + widths[i], xs[i + 1]
            ln = x1 - x0
            body.append(f'<path d="M{x0:.1f} {port_y}H{x1:.1f}" stroke="{t["line"]}" stroke-width="1.5"/>')
            css.append(k.kf(f"wfe{i}", [(0, f"stroke-dashoffset:{ln:.1f}"), (pct(edges[i]), f"stroke-dashoffset:{ln:.1f}"),
                                        (pct(edges[i] + LINE), "stroke-dashoffset:0"), (pct(reset), "stroke-dashoffset:0"),
                                        (pct(reset) + .01, f"stroke-dashoffset:{ln:.1f}"), (100, f"stroke-dashoffset:{ln:.1f}")]))
            body.append(f'<path d="M{x0:.1f} {port_y}H{x1:.1f}" stroke="{t["ac"]}" stroke-width="1.5" '
                        f'stroke-dasharray="{ln:.1f}" style="animation:wfe{i} {cyc:.2f}s linear infinite"/>')
        for si, ((stage, jobs), x, w) in enumerate(zip(stages, xs, widths)):
            if len(jobs) > 1:   # matrix: tab with the stage name, box around the jobs
                tw = 16 + len(stage) * 7.2
                bh = 2 * PAD + len(jobs) * PITCH - (PITCH - JH)
                body.append(f'<rect x="{x:.1f}" y="{TOP - 18}" width="{tw:.1f}" height="22" rx="5" class="card"/>'
                            f'<rect x="{x:.1f}" y="{TOP}" width="{w}" height="{bh}" rx="7" class="card"/>'
                            f'<rect x="{x + 1:.1f}" y="{TOP - 2}" width="{tw - 2:.1f}" height="4" fill="{t["card"]}"/>'
                            f'<text x="{x + 8:.1f}" y="{TOP - 4}" class="mu" font-size="11.5">{escape(stage)}</text>')
            for side in ((x, x + w) if si not in (0, len(stages) - 1) else ((x + w,) if si == 0 else (x,))):
                body.append(f'<circle cx="{side:.1f}" cy="{port_y}" r="3" fill="{t["mu"]}"/>')
            for j, (job, tls) in enumerate(jobs):
                start, opened, emits, done = plan[si][j]
                jx = x + PAD if len(jobs) > 1 else x
                jy = TOP + PAD + j * PITCH if len(jobs) > 1 else TOP + PAD
                n = f"{si}_{j}"
                css.append(step(f"wfb{n}", [(0, f"stroke:{t['border']}"), (start, f"stroke:{t['ac']}"), (done, f"stroke:{t['border']}")]))
                css.append(step(f"wfq{n}", [(0, "opacity:1"), (start, "opacity:0"), (reset, "opacity:1")]))
                css.append(step(f"wfr{n}", [(0, "opacity:0"), (start, "opacity:1"), (done, "opacity:0")]))
                css.append(step(f"wfd{n}", [(0, "opacity:0"), (done, "opacity:1"), (reset, "opacity:0")]))
                ix, iy = jx + 14, jy + JH / 2
                body.append(f'<rect x="{jx:.1f}" y="{jy}" width="{JW}" height="{JH}" rx="6" fill="{t["card"]}" {stepped(f"wfb{n}")}/>'
                            f'<circle cx="{ix:.1f}" cy="{iy}" r="6" fill="none" stroke="{t["mu"]}" stroke-width="1.5" '
                            f'stroke-dasharray="2.5 2.2" {stepped(f"wfq{n}")}/>'
                            f'<g {stepped(f"wfr{n}")}><circle cx="{ix:.1f}" cy="{iy}" r="6" fill="none" stroke="{t["soft"]}" stroke-width="2"/>'
                            f'<circle class="wfs" cx="{ix:.1f}" cy="{iy}" r="6" fill="none" stroke="{t["ac"]}" stroke-width="2" '
                            f'stroke-linecap="round" stroke-dasharray="9.4 28.3"/></g>'
                            f'<g {stepped(f"wfd{n}")}><circle cx="{ix:.1f}" cy="{iy}" r="6.5" fill="{t["ac"]}"/>'
                            f'<path d="M{ix - 3:.1f} {iy}l2 2.2 4-4.4" fill="none" stroke="{t["card"]}" stroke-width="1.6" '
                            f'stroke-linecap="round" stroke-linejoin="round"/></g>'
                            f'<text x="{jx + 27:.1f}" y="{jy + 20}" class="fg" font-size="11.5">{escape(job)}</text>')
                # the job opens on its tools while it runs: below the box, else above, else beside it,
                # always inside the graph area
                pw = max(JW, 40 + max(len(tl) for tl in tls) * CW)
                ph = len(tls) * ROW + 10
                lo, hi = TOP - 18, graph_b + 10
                if jy + JH - 2 + ph <= hi:
                    px, py, origin = min(jx, W - 12 - pw), jy + JH - 2, "top"
                elif jy + 2 - ph >= lo:
                    px, py, origin = min(jx, W - 12 - pw), jy + 2 - ph, "bottom"
                else:
                    right = jx + JW + 6 + pw <= W - 12
                    px = jx + JW + 6 if right else jx - 6 - pw
                    py, origin = min(max(jy - 6, lo), hi - ph), "left" if right else "right"
                a, b, fade = pct(opened), pct(done), .25 / cyc * 100
                axis = "X" if origin in ("left", "right") else "Y"
                css.append(k.kf(f"wfo{n}", [(0, f"opacity:0;transform:scale{axis}(.2)"), (a, f"opacity:0;transform:scale{axis}(.2)"),
                                            (a + fade, f"opacity:1;transform:scale{axis}(1)"), (b - fade, f"opacity:1;transform:scale{axis}(1)"),
                                            (b, f"opacity:0;transform:scale{axis}(.2)"), (100, f"opacity:0;transform:scale{axis}(.2)")]))
                rows = "".join(f'<text x="{px + 34:.1f}" y="{py + 21 + r * ROW}" class="fg" font-size="11.5">{escape(tl)}</text>'
                               for r, tl in enumerate(tls))
                over.append(f'<g style="transform-box:fill-box;transform-origin:{origin};'
                            f'animation:wfo{n} {cyc:.2f}s {EASE_RE} infinite">'
                            f'<rect x="{px:.1f}" y="{py}" width="{pw:.1f}" height="{ph}" rx="6" fill="{t["card"]}" stroke="{t["ac"]}"/>'
                            f'{rows}</g>')
                # each logo: hidden -> in its panel row -> pushed in the queue -> dequeued at the end
                for r, tl in enumerate(tls):
                    qx, qy = slots[tl]
                    rx, ry, sc = px + 9, py + 8 + r * ROW, ICON / QI
                    at = lambda x_, y_, s_=1.0: f"transform:translate({x_:.1f}px,{y_:.1f}px) scale({s_:.3f})"
                    e0, d0 = emits[r], drain[tl]
                    nm = f"wfl{n}_{r}"
                    css.append(k.kf(nm, [(0, f"opacity:0;{at(rx, ry, sc)}"), (pct(opened + .2), f"opacity:0;{at(rx, ry, sc)}"),
                                         (pct(opened + .3), f"opacity:1;{at(rx, ry, sc)}"), (pct(e0), f"opacity:1;{at(rx, ry, sc)}"),
                                         (pct(e0 + FLY), f"opacity:1;{at(qx, qy)}"), (pct(d0), f"opacity:1;{at(qx, qy)}"),
                                         (pct(d0 + .3), f"opacity:0;{at(qx - 16, qy)}"), (100, f"opacity:0;{at(rx, ry, sc)}")]))
                    fly.append(f'<g style="animation:{nm} {cyc:.2f}s {EASE_RE} infinite">{logo(tl, t, mode, QI)}</g>')
        # the artifacts queue: one row per stage
        body.append(f'<path d="M36 {sep_y}.5H{W - 36}" stroke="{t["border"]}"/>'
                    f'<text x="36" y="{sep_y + 24}" class="fg" font-size="12" font-weight="700">artifacts</text>'
                    f'<text x="{W - 36}" y="{sep_y + 24}" class="mu" font-size="11.5" text-anchor="end">{len(tools)} tools</text>')
        for si, (stage, _) in enumerate(stages):
            body.append(f'<text x="36" y="{q_top + si * QROW + 15}" class="mu" font-size="11.5">{escape(stage)}</text>')
        body += [f'<rect x="{qx - 2.5:.1f}" y="{qy - 2.5}" width="{QI + 5}" height="{QI + 5}" rx="6" fill="{t["card"]}" '
                 f'stroke="{t["border"]}" stroke-dasharray="3 2"/>'
                 for qx, qy in slots.values()]
        label = "stack: " + " → ".join(f"{s} ({'; '.join(j + ': ' + ', '.join(tl) for j, tl in jobs)})" for s, jobs in stages)
        return k.svg(W, H, t, "".join(css), "".join(body + over + fly), label)
    return build


# ------------------------------------------------------------------ working on
WORKING_ON = ("homelab", ["A k0s cluster on home machines that hosts my", "services and projects, managed through gitops."],
              ["k0s", "gitops", "pxe", "seaweedfs"])


def homelab_card(name: str, desc: list[str], tags: list[str]):
    """Full-width card: text and tags on the left; on the right three nodes boot over pxe one after the other,
    then their seaweedfs volumes fill. Frame 0 shows the cluster up (everything on)."""
    H, cyc = 150, 10.0
    nodes = [(486 + i * 106, 34) for i in range(3)]
    nw, nh = 92, 44
    bar_y = 104

    def build(t, mode):
        cw = 7.2   # monospace advance at 12px
        css = [k.kf("hlpulse", [(0, "opacity:1"), (50, "opacity:.25"), (100, "opacity:1")]),
               ".hlp{animation:hlpulse 1.6s ease-in-out infinite}",
               k.kf("hlflow", [(0, "stroke-dashoffset:12"), (100, "stroke-dashoffset:0")]),
               f".hlf{{stroke:{t['ac']};stroke-dasharray:3 3;animation:hlflow .8s linear infinite}}"]
        body = [k.card(W, H), f'<text x="36" y="44" class="fg" font-size="16" font-weight="700">{escape(name)}</text>']
        tx = 36 + len(name) * 9.6 + 14   # "in progress" tag after the name
        body.append(f'<rect x="{tx}" y="30" width="96" height="19" rx="9.5" fill="{t["soft"]}"/>'
                    f'<circle class="hlp" cx="{tx + 12}" cy="39.5" r="3.5" fill="{t["ac"]}"/>'
                    f'<text x="{tx + 21}" y="43.5" class="ac" font-size="11">in progress</text>')
        body += [f'<text x="36" y="{72 + i * 18}" class="mu" font-size="12">{escape(l)}</text>' for i, l in enumerate(desc)]
        x = 36
        for tag in tags:
            w = 16 + len(tag) * 6.9
            body.append(f'<rect x="{x}" y="{H - 40}" width="{w:.1f}" height="20" rx="10" fill="none" stroke="{t["border"]}"/>'
                        f'<text x="{x + w / 2:.1f}" y="{H - 26}" class="fg" font-size="11.5" text-anchor="middle">{escape(tag)}</text>')
            x += w + 8
        # nodes: on until 50%, off at 52%, boot one by one (pxe) at 58/64/70%, volumes refill after their node
        for i, (nx, ny) in enumerate(nodes):
            boot = 58 + i * 6
            css.append(k.kf(f"hln{i}", [(0, "opacity:1"), (50, "opacity:1"), (50.01, "opacity:.35"),
                                        (boot, "opacity:.35"), (boot + .01, "opacity:1"), (100, "opacity:1")]))
            css.append(k.kf(f"hll{i}", [(0, f"fill:{t['ac']}"), (50, f"fill:{t['ac']}"), (50.01, f"fill:{t['off']}"),
                                        (boot - 4, f"fill:{t['off']}"), (boot - 3, f"fill:{t['mu']}"),
                                        (boot - 2, f"fill:{t['off']}"), (boot - 1, f"fill:{t['mu']}"),
                                        (boot, f"fill:{t['off']}"), (boot + .01, f"fill:{t['ac']}"),
                                        (100, f"fill:{t['ac']}")]))
            css.append(k.kf(f"hlv{i}", [(0, "transform:scaleX(1)"), (50, "transform:scaleX(1)"),
                                        (50.01, "transform:scaleX(0)"), (boot + 4, "transform:scaleX(0)"),
                                        (boot + 16, "transform:scaleX(1)"), (100, "transform:scaleX(1)")]))
            anim = lambda n: f'style="animation:{n} {cyc}s linear infinite"'
            body.append(f'<g {anim(f"hln{i}")}>'
                        f'<rect x="{nx}" y="{ny}" width="{nw}" height="{nh}" rx="6" fill="{t["card"]}" stroke="{t["border"]}"/>'
                        f'<path d="M{nx + 12} {ny + 30}h34M{nx + 12} {ny + 35}h22" stroke="{t["line"]}" stroke-width="2" stroke-linecap="round"/>'
                        f'<text x="{nx + 12}" y="{ny + 20}" class="fg" font-size="11.5">node-{i + 1}</text>'
                        f'<path class="hlf" d="M{nx + nw / 2} {ny + nh}V{bar_y}" fill="none"/></g>'
                        f'<circle cx="{nx + nw - 14}" cy="{ny + 16}" r="3.5" {anim(f"hll{i}")}/>')
            # this node's seaweedfs volume, one third of the shared bar
            body.append(f'<rect x="{nx}" y="{bar_y}" width="{nw}" height="8" rx="4" fill="{t["off"]}"/>'
                        f'<rect x="{nx}" y="{bar_y}" width="{nw * (.85 - i * .15):.1f}" height="8" rx="4" fill="{t["ac"]}" '
                        f'style="transform-box:fill-box;transform-origin:left;animation:hlv{i} {cyc}s {EASE_RE} infinite"/>')
        body.append(f'<text x="{nodes[0][0]}" y="{bar_y + 26}" class="mu" font-size="11.5">seaweedfs volumes</text>'
                    f'<text x="{nodes[-1][0] + nw}" y="{bar_y + 26}" class="mu" font-size="11.5" text-anchor="end">'
                    f'k0s · {len(nodes)} nodes</text>')
        return k.svg(W, H, t, "".join(css), "".join(body), f"{name} — {' '.join(desc)}")
    return build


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
# ------------------------------------------------------------------ languages from the lines I wrote
# Every public repo I committed to (mine, my organisations', open source), every commit of mine on its default
# branch, every file of those commits: the lines added count for the language of the file (by extension;
# files that are not code, like .md or .json, have no language). Generated files count like the others. Per-commit results are cached (commits never change), so the daily
# workflow only looks at new commits.
LANG_CACHE = OUT / "lang-cache.json"
EXT_LANG = {
    ".py": "Python", ".js": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript", ".jsx": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript", ".go": "Go", ".sh": "Shell", ".bash": "Shell", ".zsh": "Shell",
    ".c": "C", ".h": "C", ".cpp": "C++", ".cc": "C++", ".cxx": "C++", ".hpp": "C++", ".hh": "C++",
    ".java": "Java", ".kt": "Kotlin", ".php": "PHP", ".rb": "Ruby", ".rs": "Rust", ".lua": "Lua",
    ".html": "HTML", ".htm": "HTML", ".css": "CSS", ".scss": "SCSS", ".sql": "SQL", ".svelte": "Svelte",
    ".vue": "Vue", ".ps1": "PowerShell", ".graphql": "GraphQL", ".gql": "GraphQL", ".ipynb": "Jupyter Notebook",
}
LANG_RULES_VERSION = 3   # bump when the rules above change: the cache is then rebuilt


def lang_of(path: str) -> str | None:
    name = path.lower().rsplit("/", 1)[-1]   # every line counts, generated files included
    if name.startswith("dockerfile"):
        return "Dockerfile"
    return EXT_LANG.get("." + name.rsplit(".", 1)[-1]) if "." in name else None


def contributed_langs(login: str) -> list[tuple[str, int]]:
    if not k.token():
        return []
    gq = lambda q: k.gh("https://api.github.com/graphql", {"query": q})["data"]
    me = gq(f'query{{user(login:"{login}"){{id contributionsCollection{{contributionYears}}}}}}')["user"]
    repos = {}
    for y in me["contributionsCollection"]["contributionYears"]:
        d = gq(f'query{{user(login:"{login}"){{contributionsCollection(from:"{y}-01-01T00:00:00Z",to:"{y}-12-31T23:59:59Z")'
               f'{{commitContributionsByRepository(maxRepositories:100){{repository{{nameWithOwner isPrivate}}}}}}}}}}')
        for e in d["user"]["contributionsCollection"]["commitContributionsByRepository"]:
            r = e["repository"]
            if not r["isPrivate"]:      # public only: same result locally and in GitHub Actions
                repos[r["nameWithOwner"]] = True
    shas = {}                            # sha -> repo (mirrors share their commits: counted once)
    for full in repos:
        owner, name = full.split("/")
        cursor = None
        while True:
            after = f',after:"{cursor}"' if cursor else ""
            d = gq(f'query{{repository(owner:"{owner}",name:"{name}"){{defaultBranchRef{{target{{... on Commit{{'
                   f'history(first:100,author:{{id:"{me["id"]}"}}{after}){{pageInfo{{hasNextPage endCursor}}'
                   f'nodes{{oid parents{{totalCount}}}}}}}}}}}}}}}}')
            ref = (d.get("repository") or {}).get("defaultBranchRef")
            if not ref:
                break
            h = ref["target"]["history"]
            for c in h["nodes"]:
                if c["parents"]["totalCount"] <= 1:     # merge commits would count the same lines twice
                    shas.setdefault(c["oid"], full)
            if not h["pageInfo"]["hasNextPage"]:
                break
            cursor = h["pageInfo"]["endCursor"]
    try:
        saved = json.loads(LANG_CACHE.read_text())
        cache = saved["commits"] if saved.get("version") == LANG_RULES_VERSION else {}
    except (OSError, ValueError, KeyError, AttributeError):
        cache = {}

    def per_commit(item):
        sha, full = item
        files = k.gh(f"https://api.github.com/repos/{full}/commits/{sha}").get("files", [])
        out = {}
        for f in files:
            lang = lang_of(f["filename"])
            if lang and f.get("additions"):
                out[lang] = out.get(lang, 0) + f["additions"]
        return sha, out

    todo = [(sha, full) for sha, full in shas.items() if sha not in cache]
    with ThreadPoolExecutor(8) as pool:
        for sha, langs in pool.map(per_commit, todo):
            cache[sha] = langs
    cache = {sha: cache[sha] for sha in sorted(shas) if sha in cache}
    LANG_CACHE.write_text(json.dumps({"version": LANG_RULES_VERSION, "commits": cache}, separators=(",", ":"), sort_keys=True))
    totals = {}
    for langs in cache.values():  # (cache keys are commit ids only: no repo names, no code)
        for lang, n in langs.items():
            totals[lang] = totals.get(lang, 0) + n
    print(f"languages: {len(repos)} public repos, {len(shas)} commits ({len(todo)} fetched, rest cached)")
    return sorted(totals.items(), key=lambda kv: -kv[1])


def fetch() -> dict:
    out = {"repos": 0, "stars": 0, "followers": 0, "contribs": None, "weeks": None, "langs": [],
           "org_repos": None, "org_avatar": None, "login": USER, "location": None,
           "latest": None, "pushed": None, "streak": None, "longest": None, "months": None,
           "commits": None, "prs": None, "issues": None, "reviews": None, "contributed": None}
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
        q = """query($u:String!){user(login:$u){contributionsCollection{
               totalCommitContributions totalPullRequestContributions totalIssueContributions
               totalPullRequestReviewContributions totalRepositoriesWithContributedCommits
               contributionCalendar{totalContributions weeks{contributionDays{contributionLevel contributionCount date}}}}}}"""
        try:
            cc = k.gh("https://api.github.com/graphql", {"query": q, "variables": {"u": USER}})
            cc = cc["data"]["user"]["contributionsCollection"]
            out.update(commits=cc["totalCommitContributions"], prs=cc["totalPullRequestContributions"],
                       issues=cc["totalIssueContributions"], reviews=cc["totalPullRequestReviewContributions"],
                       contributed=cc["totalRepositoriesWithContributedCommits"])
            cal = cc["contributionCalendar"]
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
            # longest streak over the year, and contributions per calendar month (last 12 months)
            run = best = 0
            months: dict[str, int] = {}
            for d in (dd for w in cal["weeks"] for dd in w["contributionDays"]):
                run = run + 1 if d["contributionCount"] else 0
                best = max(best, run)
                months[d["date"][:7]] = months.get(d["date"][:7], 0) + d["contributionCount"]
            out["longest"] = best
            out["months"] = sorted(months.items())[-12:]
        except Exception as e:
            print(f"warn: graphql unavailable ({e})")
        try:
            langs = contributed_langs(user["login"])
            if langs:
                out["langs"] = langs
        except Exception as e:
            print(f"warn: contributed languages unavailable, falling back to repo sizes ({e})")
    return out


# ------------------------------------------------------------------ activity blocks
# Three cards: stats + contribution grid (with the snake), github stats, languages.
# Every element plays an entrance animation, then replays it every RELOAD seconds, a little
# staggered from one element to the next (the "reload" effect).
RELOAD = 14.0
EASE_IN, EASE_RE = "cubic-bezier(.2,.7,.2,1)", "cubic-bezier(.4,0,.2,1)"
_RELOAD_KF = dict(
    rise=k.kf("rise", [(0, "opacity:0;transform:translateY(8px)"), (100, "opacity:1;transform:translateY(0)")]),
    again=k.kf("again", [(0, "opacity:1;transform:translateY(0)"), (2, "opacity:0;transform:translateY(8px)"),
                     (6, "opacity:1;transform:translateY(0)"), (100, "opacity:1;transform:translateY(0)")]),
    upY=k.kf("upY", [(0, "transform:scaleY(0)"), (100, "transform:scaleY(1)")]),
    reupY=k.kf("reupY", [(0, "transform:scaleY(1)"), (3, "transform:scaleY(0)"), (9, "transform:scaleY(1)"), (100, "transform:scaleY(1)")]),
    upX=k.kf("upX", [(0, "transform:scaleX(0)"), (100, "transform:scaleX(1)")]),
    reupX=k.kf("reupX", [(0, "transform:scaleX(1)"), (3, "transform:scaleX(0)"), (9, "transform:scaleX(1)"), (100, "transform:scaleX(1)")]),
)


def reload_css(*names: str) -> str:
    return "".join(_RELOAD_KF[n] for n in names)


def again(d: float, period: float = RELOAD, start: float = 4.0, name: str = "again") -> str:
    """Fade-and-rise in at d seconds, then again every `period` seconds from `start` + d."""
    return (f'style="animation:rise .8s {EASE_IN} {d:.2f}s backwards,'
            f'{name} {period}s {EASE_RE} {d + start:.2f}s infinite"')


def again_kf(name: str, period: float) -> str:
    """Same dip as `again` (out in .28s, back in .84s), for any period."""
    a, b = .28 / period * 100, .84 / period * 100
    return k.kf(name, [(0, "opacity:1;transform:translateY(0)"), (a, "opacity:0;transform:translateY(8px)"),
                       (b, "opacity:1;transform:translateY(0)"), (100, "opacity:1;transform:translateY(0)")])


_again = again   # the cards shadow `again` with a local version on the game clock


def regrow(d: float, axis: str, origin: str, period: float = RELOAD, start: float = 4.0, name: str = "") -> str:
    """Grow from 0 along an axis at d seconds, then shrink and regrow every `period` seconds from `start` + d."""
    name = name or "reup" + axis
    return (f'style="transform-box:fill-box;transform-origin:{origin};'
            f'animation:up{axis} .9s {EASE_IN} {d:.2f}s backwards,{name} {period}s {EASE_RE} {d + start:.2f}s infinite"')


def regrow_kf(name: str, axis: str, period: float) -> str:
    """Same shrink/regrow as reupX/reupY (down in .42s, back by 1.26s), for any period."""
    a, b = .42 / period * 100, 1.26 / period * 100
    return k.kf(name, [(0, f"transform:scale{axis}(1)"), (a, f"transform:scale{axis}(0)"),
                       (b, f"transform:scale{axis}(1)"), (100, f"transform:scale{axis}(1)")])


# The contribution grid game is Platane/snk (MIT): the workflow runs it before this script and writes
# its raw SVG to assets/snake.svg; the activity card inlines it, recolored with the theme tokens.
SNAKE = OUT / "snake.svg"
SNAKE_PERIOD = 30.0   # used only when there is no snake yet (static grid)


def snake_period() -> float:
    """Loop length of the snake, in seconds (snk writes it as `<n>ms` on every animation)."""
    if SNAKE.exists():
        m = re.search(r"(\d+)ms", SNAKE.read_text())
        if m:
            return int(m.group(1)) / 1000
    return SNAKE_PERIOD


def game_clock(data) -> tuple[float, float]:
    """(loop length, moment the grid comes back) of the contribution-graph game. All three activity cards
    replay their entrance at that moment, so the whole activity section reloads together with the graph.
    The snake's grid comes back when its loop restarts."""
    p = snake_period()
    return p, p


def snake(t, lv) -> tuple[str, str, float, float] | None:
    """snk's SVG as (css, body, width, height) for our document: its classes and keyframes get an `sk`
    prefix (no clash with the card's), its colors become theme tokens. None when there is no snake yet."""
    if not SNAKE.exists():
        return None
    s = SNAKE.read_text()
    vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', s).group(1).split()]
    css = re.search(r"<style>(.*?)</style>", s, re.S).group(1)
    body = s[s.index("</style>") + 8:s.rindex("</svg>")]
    colors = {"cb": "transparent", "cs": t["ac"], "ce": lv[0], **{f"c{i}": c for i, c in enumerate(lv)}}
    css = re.sub(r":root\{[^}]*\}", ".sk{" + ";".join(f"--{n}:{c}" for n, c in colors.items()) + "}", css)
    css = re.sub(r"@keyframes (\w+)", r"@keyframes sk\1", css)
    css = re.sub(r"animation-name:(\w+)", r"animation-name:sk\1", css)
    css = re.sub(r"\.([a-z]\w*)(?=[^{}]*\{)", r".sk\1", css).replace(".sksk{", ".sk{")
    body = re.sub(r'class="([^"]+)"', lambda m: 'class="' + " ".join("sk" + c for c in m.group(1).split()) + '"', body)
    return css, f'<g class="sk" transform="translate({-vb[0]},{-vb[1]})">{body}</g>', vb[2], vb[3]


def fmt_int(n) -> str:
    return f"{n:,}" if isinstance(n, int) else str(n)


def activity(data):
    """Five big numbers, then the contribution calendar eaten by a snake (Platane/snk)."""
    weeks = data["weeks"] or [[0] * 7 for _ in range(53)]
    na = lambda v: "—" if v is None else v
    stats = [(fmt_int(na(data["contribs"])), "contributions"), (data["repos"], "public repos"),
             (data["stars"], "stars"), (data["followers"], "followers"),
             (f'{data["longest"]}d' if data["longest"] is not None else "—", "longest streak")]
    cell, gap, sep, gy = 11, 3, 100, 112
    has_snake = SNAKE.exists()
    if has_snake:   # snk's whole picture (snake lane, grid, progress bar) scaled to the card's inner width
        _, _, sw, sh = snake(k.THEMES["light"], k.LEVELS["light"])
        scale = (W - 72) / sw
        H = gy + sh * scale + 40
    else:           # no snake yet: the plain calendar
        grid_w = len(weeks) * (cell + gap) - gap
        gx = (W - grid_w) / 2
        H = gy + 7 * (cell + gap) + 60

    def build(t, mode):
        lv = k.LEVELS[mode]
        period, back = game_clock(data)   # the card reloads when the snake's grid comes back
        sync = lambda d: _again(d, period=period, start=back, name="againG")
        css, body = reload_css("rise") + again_kf("againG", period), [k.card(W, H)]
        col = (W - 72) / len(stats)
        for i, (v, label) in enumerate(stats):
            x = 36 + i * col
            body.append(f'<g {sync(.1 + i * .06)}><text x="{x:.1f}" y="58" class="fg" font-size="26" font-weight="700">'
                        f'{escape(str(v))}</text><text x="{x:.1f}" y="78" class="mu" font-size="11.5">{label}</text></g>')
        body.append(f'<path d="M36 {sep}.5H{W - 36}" stroke="{t["border"]}" {sync(.4)}/>')
        if has_snake:
            scss, game, _, _ = snake(t, lv)
            css += scss
            body.append(f'<g transform="translate(36 {gy}) scale({scale:.4f})">{game}</g>')
        else:
            body += [f'<rect x="{gx + wi * (cell + gap):.1f}" y="{gy + 10 + di * (cell + gap)}" width="{cell}" '
                     f'height="{cell}" rx="2.5" fill="{lv[lev]}"/>'
                     for wi, days in enumerate(weeks) for di, lev in enumerate(days)]
        ly = H - 14
        body.append(f'<g {sync(.6)}><text x="36" y="{ly}" class="mu" font-size="10.5">last 12 months · updated '
                    f'{date.today():%Y-%m-%d}</text>')
        lx = W - 36 - 30 - 5 * 14
        body.append(f'<text x="{lx - 8}" y="{ly}" class="mu" font-size="10.5" text-anchor="end">less</text>')
        body += [f'<rect x="{lx + i * 14}" y="{ly - 9}" width="{cell}" height="{cell}" rx="2.5" fill="{c}"/>'
                 for i, c in enumerate(lv)]
        body.append(f'<text x="{lx + 5 * 14 + 4}" y="{ly}" class="mu" font-size="10.5">more</text></g>')
        return k.svg(W, H, t, css, "".join(body), "github activity: " + ", ".join(f"{v} {l}" for v, l in stats))
    return build


def rank(data) -> tuple[str, float]:
    """Grade + percentile, same formula as github-readme-stats' calculateRank (MIT, anuraghazra)."""
    expo = lambda x: 1 - 2 ** -x
    lognorm = lambda x: x / (1 + x)
    parts = [(2, expo((data["commits"] or 0) / 250)), (3, expo((data["prs"] or 0) / 50)),
             (1, expo((data["issues"] or 0) / 25)), (1, expo((data["reviews"] or 0) / 2)),
             (4, lognorm((data["stars"] or 0) / 50)), (1, lognorm((data["followers"] or 0) / 10))]
    pct = (1 - sum(w * v for w, v in parts) / sum(w for w, _ in parts)) * 100
    for limit, grade in zip([1, 12.5, 25, 37.5, 50, 62.5, 75, 87.5, 100], ["S", "A+", "A", "A-", "B+", "B", "B-", "C+", "C"]):
        if pct <= limit:
            return grade, pct
    return "C", pct


ICONS_STATS = {
    "commits": '<circle r="3"/><path d="M-7 0h4M3 0h4"/>',
    "prs": '<circle cx="-3" cy="-4.5" r="1.7"/><circle cx="-3" cy="4.5" r="1.7"/><circle cx="3.5" cy="4.5" r="1.7"/>'
           '<path d="M-3 -2.8V2.8M3.5 2.8V-1.5Q3.5 -4.5 .5 -4.5H-.8"/>',
    "issues": '<circle r="5.6"/><circle r="1" fill="currentColor"/>',
    "reviews": '<path d="M-6.5 0Q0 -5.5 6.5 0Q0 5.5 -6.5 0Z"/><circle r="1.9"/>',
    "contributed": '<rect x="-4.6" y="-5.8" width="9.2" height="11.6" rx="1.4"/><path d="M-2.4 2.8h4.8"/>',
}


def ghstats(data):
    """github stats list | rank ring | contributions by month, all with the reload effect."""
    H = 216
    rows = [("commits", "commits", data["commits"]), ("prs", "pull requests", data["prs"]),
            ("issues", "issues", data["issues"]), ("reviews", "code reviews", data["reviews"]),
            ("contributed", "contributed to", data["contributed"])]
    grade, pct = rank(data)
    months = data["months"] or []
    letters = "jfmamjjasond"

    def build(t, mode):
        lv = k.LEVELS[mode]
        period, back = game_clock(data)
        again = lambda d: _again(d, period=period, start=back, name="againG")
        css, body = reload_css("rise", "upY") + again_kf("againG", period) + regrow_kf("reupG", "Y", period), [k.card(W, H)]
        body += [f'<g {again(.1)}><text x="36" y="44" class="fg" font-size="13" font-weight="700">github stats</text>'
                 '<text x="300" y="44" class="mu" font-size="11" text-anchor="end">past year</text></g>']
        for i, (ic, label, v) in enumerate(rows):
            y = 80 + i * 26
            body.append(f'<g {again(.2 + i * .08)}><g transform="translate(43,{y - 4})" fill="none" stroke="{t["mu"]}" '
                        f'stroke-width="1.3" stroke-linecap="round" color="{t["mu"]}">{ICONS_STATS[ic]}</g>'
                        f'<text x="60" y="{y}" class="mu" font-size="12">{label}</text>'
                        f'<text x="300" y="{y}" class="fg" font-size="12" font-weight="700" text-anchor="end">'
                        f'{fmt_int(v) if v is not None else "—"}</text></g>')
        body += [f'<path d="M324 30V188M488 30V188" stroke="{t["border"]}" {again(.3)}/>']
        # rank ring: fills up to the level reached, empties and refills with the others
        cx, cy, r = 406, 122, 38
        circ = 2 * math.pi * r
        off = circ - circ * max(0.0, min(1.0, (100 - pct) / 100))
        css += (k.kf("fill", [(0, f"stroke-dashoffset:{circ:.1f}"), (100, f"stroke-dashoffset:{off:.1f}")])
                + k.kf("refill", [(0, f"stroke-dashoffset:{off:.1f}"), (.42 / period * 100, f"stroke-dashoffset:{circ:.1f}"),
                                  (1.68 / period * 100, f"stroke-dashoffset:{off:.1f}"), (100, f"stroke-dashoffset:{off:.1f}")]))
        body += [f'<text x="{cx}" y="44" class="fg" font-size="13" font-weight="700" text-anchor="middle" {again(.2)}>rank</text>',
                 f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{t["off"]}" stroke-width="7"/>',
                 f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{t["ac"]}" stroke-width="7" '
                 f'stroke-linecap="round" stroke-dasharray="{circ:.1f}" stroke-dashoffset="{off:.1f}" '
                 f'transform="rotate(-90 {cx} {cy})" style="animation:fill 1.4s cubic-bezier(.6,0,.2,1) .4s backwards,'
                 f'refill {period}s {EASE_RE} {back + .4:.2f}s infinite"/>',
                 f'<g {again(.9)}><text x="{cx}" y="{cy + 9}" class="fg" font-size="26" font-weight="700" text-anchor="middle">{grade}</text>'
                 f'<text x="{cx}" y="{cy + r + 24}" class="mu" font-size="10.5" text-anchor="middle">top {pct:.0f}%</text></g>']
        # contributions by month
        x0, x1, base, top = 512, 804, 172, 86
        body.append(f'<text x="{x0}" y="44" class="fg" font-size="13" font-weight="700" {again(.3)}>contributions by month</text>')
        slot = (x1 - x0) / 12
        biggest = max([v for _, v in months] or [1]) or 1
        for i in range(12):
            ym, v = months[i] if i < len(months) else ("", 0)
            cxb = x0 + slot * (i + .5)
            h = 2 if v == 0 else max(4, (base - top) * v / biggest)
            color = t["off"] if v == 0 else lv[1 + min(3, int(v / biggest * 3.999))]
            body.append(f'<rect x="{cxb - 7.5:.1f}" y="{base - h:.1f}" width="15" height="{h:.1f}" rx="2.5" fill="{color}" '
                        f'{regrow(.4 + i * .05, "Y", "bottom", period, back, "reupG")}/>')
            month = int(ym[5:7]) - 1 if ym else i
            body.append(f'<text x="{cxb:.1f}" y="{base + 18}" class="mu" font-size="10.5" text-anchor="middle" '
                        f'{again(.5 + i * .03)}>{letters[month]}</text>')
            if v == biggest and v:
                body.append(f'<text x="{cxb:.1f}" y="{base - h - 7:.1f}" class="mu" font-size="10.5" text-anchor="middle" '
                            f'{again(1.1)}>{v}</text>')
        return k.svg(W, H, t, css, "".join(body),
                     f"github stats: {', '.join(f'{v} {l}' for _, l, v in rows)}; rank {grade}")
    return build


LANG_SHADES = {  # one hue, darkest = most used
    "light": ["#c2410c", "#e8590c", "#f4823f", "#f9a874", "#fbc59c", "#fcd9be"],
    "dark": ["#ff8a4c", "#e8692c", "#c2551f", "#9a4318", "#7a3614", "#5e2a10"],
}


def langs_card(data):
    """Segmented bar (one hue) + legend: the languages of the lines I wrote."""
    items = data["langs"]
    top, rest = items[:5], sum(n for _, n in items[5:])
    if rest:
        top = top + [("other", rest)]
    total = sum(n for _, n in top) or 1
    H, bx, bw, by, gap = 112, 36, W - 72, 40, 6

    def build(t, mode):
        shades = LANG_SHADES[mode]
        period, back = game_clock(data)
        again = lambda d: _again(d, period=period, start=back, name="againG")
        css, body = reload_css("rise", "upX") + again_kf("againG", period) + regrow_kf("reupG", "X", period), [k.card(W, H)]
        x = float(bx)
        usable = bw - gap * (len(top) - 1)
        for i, (lang, n) in enumerate(top):
            w = usable * n / total
            body.append(f'<rect x="{x:.1f}" y="{by}" width="{w:.1f}" height="8" rx="3" fill="{shades[i]}" '
                        f'{regrow(.1 + i * .12, "X", "left", period, back, "reupG")}/>')
            x += w + gap
        # legend: items laid out by their own width (monospace 11.5px = 6.9px per char), wrapping if needed
        lx, ly = float(bx), by + 34
        for i, (lang, n) in enumerate(top):
            label = f"{lang.lower()} {n / total:.1%}"
            w = 15 + len(label) * 6.9 + 22
            if lx + w > bx + bw + 22 and lx > bx:
                lx, ly = float(bx), ly + 22
            body.append(f'<g {again(.6 + i * .08)}><circle cx="{lx + 5:.1f}" cy="{ly}" r="4.5" fill="{shades[i]}"/>'
                        f'<text x="{lx + 15:.1f}" y="{ly + 4}" class="fg" font-size="11.5">{escape(lang.lower())} '
                        f'<tspan class="mu">{n / total:.1%}</tspan></text></g>')
            lx += w
        if not top:
            body.append(f'<text x="36" y="{by + 38}" class="mu" font-size="12">no data yet (run the workflow)</text>')
        return k.svg(W, H, t, css, "".join(body), "languages of the lines I wrote: "
                     + ", ".join(f"{l} {n / total:.0%}" for l, n in top))
    return build


# ------------------------------------------------------------------ main
def main() -> None:
    for i, (slug, icon, text) in enumerate(LINKS):
        k.write(OUT, f"link-{slug}", padded_link(icon, text, PAD_LEFT) if i == 0 else k.link(icon, text))
    k.write(OUT, "favorites", favorites)
    for slug, name, desc, lang, motif in PROJECTS:
        k.write(OUT, f"project-{slug}", k.project(name, desc, lang, motif))
    k.write(OUT, "stack", workflow(PIPELINE))
    k.write(OUT, "working-homelab", homelab_card(*WORKING_ON))
    data = fetch()
    k.write(OUT, "header", header(data))
    k.write(OUT, "org-but-lcoussy", org_card(data["org_repos"], data["org_avatar"]))
    for name in TITLES:
        k.write(OUT, f"title-{name.lower().replace(' ', '-')}", k.title(name))
    k.write(OUT, "activity", activity(data))
    k.write(OUT, "ghstats", ghstats(data))
    k.write(OUT, "langs", langs_card(data))
    print(f"wrote {len(list(OUT.glob('*.svg')))} svg files to {OUT}")


if __name__ == "__main__":
    main()
