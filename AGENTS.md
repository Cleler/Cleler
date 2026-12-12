# AGENTS.md

Guide for anyone (human or agent) editing a **GitHub profile README that is made of generated SVGs**.
This file is written to be copied as-is between the profile repos (`Cleler/Cleler` and `BUT-Lcoussy/.github`);
only the section "This repo" differs.

## How it works

The README contains almost no text: every block (header, cards, headings, language bar…) is an SVG
produced by Python, stdlib only, no dependencies. Each SVG exists in a `-light` and a `-dark` variant and the README
picks one with `<picture>`:

```html
<picture><source media="(prefers-color-scheme: dark)" srcset="assets/x-dark.svg"><img alt="…" src="assets/x-light.svg" width="100%"></picture>
```

```
scripts/build.py     what to draw: content, layout, GitHub API calls   (one per repo)
scripts/svgkit.py    shared drawing toolkit                            (IDENTICAL in both repos)
scripts/cards.py     drawing code only this repo needs (BUT-Lcoussy)   (optional, per repo)
scripts/titlefont.json + make_titlefont.py + OFL-title-font.txt   headings drawn as paths (see below)
scripts/logos.json + make_logos.py   brand logos from Simple Icons (Cleler/Cleler only)
assets/ or profile/assets/   generated output, committed
.github/workflows/profile.yml   rebuilds the assets (cron + manual + on push to scripts/)
```

Run: `GITHUB_TOKEN=$(gh auth token) python3 scripts/build.py` (works without a token, API data is then missing).
The workflow does the same and commits `assets/` when it changed.

## Rules to keep everything consistent

1. **Never edit a generated SVG by hand.** Change the script, rebuild. Delete stale files in the assets folder
   when a slug is renamed (the build only adds/overwrites, it never cleans).
2. **`svgkit.py` is shared and must stay byte-identical in both repos.** Do not put profile-specific code in it.
   If something is needed by one profile only, put it in `scripts/cards.py` (or `build.py`). If it benefits both,
   change `svgkit.py` and copy it to the other repo in the same session (`cp`, then `diff -q` to check).
   Another session may overwrite it: check `git status`/`diff` before and after touching it.
3. **Always go through `write(out, name, builder)`**: it produces both themes from one builder `build(t, mode)`.
   Use only theme tokens (`t["fg"]`, `t["mu"]`, `t["ac"]`, `t["soft"]`, `t["off"]`, `t["line"]`, `t["card"]`,
   `t["border"]`), never hard-coded colors, so light and dark stay in sync. Exceptions are real-world colors
   (language colors in `LANG_COLORS`, the Liero scene in `motif_dig`).
4. **Canvas is `W = 840` wide.** Full-width blocks are 840. Cards sit in rows: 1 card = 840 (`width="100%"`),
   2 = 412 (`49%`), 3 = 272 (`32%`). A category always fills exactly one row; do not leave a half-empty row.
   Keep paddings fixed: 36 px for full-width cards, 24 px for project cards.
5. **Text**: monospace stack from svgkit (`MONO`), sizes 11.5–16. Sentences and names start with a capital
   (`Year 1`, `Tutored project - Log Base`, project names as in the repo name). Language names keep their official casing.
6. **Headings use the title font** (`text_path`): outlines from `titlefont.json`, so they look the same
   everywhere. Only glyphs present in that file can be used (letters, digits, ` .,-_/&'()·→é`). To add one,
   rerun `make_titlefont.py` (needs `fonttools`) and commit the json.
7. **Animations are CSS only** (`@keyframes` through `kf()`), no JS, no web fonts, no external URLs:
   GitHub renders SVGs inside `<img>`, scripts and external resources are blocked and links inside an SVG are
   not clickable. Keyframe names must be unique inside one SVG. Prefer `transform`/`opacity`/`fill`.
   Animations must look right at their first frame (screenshots and previews show frame 0).
8. **Links live in the README**, not in SVGs: wrap the `<picture>` in `<a href>`. A pill drawn inside a card
   is not clickable on its own.
9. **Project cards**: `project(name, desc, langs, motif, cw, ch)`.
   - `name`: repo name without the `BUT-N-` prefix, and without `SAE-`/`Pro-` when the category already says it.
   - Languages come from the GitHub API (`repo_langs`: ≥ 5 % of the code, max 3, noise like Makefile/Dockerfile/HTML/CSS excluded).
     Override in `FIXED_LANGS` only when the default branch does not reflect the real code, and say why in a comment.
   - A **motif** returns `(css, svg_body)` drawn for an art box of x 280..400, y 28..122 (a 410×140 card).
     The card moves/scales it (right edge; ×1.1 on wide cards; ×0.85 bottom-right on narrow ones), so never
     hard-code a card size inside a motif.
10. **Order in the README** follows `YEARS` in `build.py` (newest year first, then categories). When adding a
    project: add it to `PROJECTS`, to its category in `YEARS`, rebuild, then add the `<a><picture>` line to the README
    (same width class as its row).

## Checking your work

Open the SVGs in a browser, or screenshot the README locally:

```bash
chromium --headless --no-sandbox --virtual-time-budget=1500 --screenshot=out.png --window-size=860,2200 page.html
```

Look at light **and** dark, at the row layouts (no card alone on a half row, no empty vertical space), at text
overflow in the narrow 272 px cards, and at the first animation frame. Validate XML with `xmllint --noout file.svg`.

## This repo (Cleler/Cleler): personal profile

- README: `README.md` at the root (GitHub shows it on github.com/Cleler). Assets: `assets/`.
  Everything that defines this profile lives in `scripts/build.py`; there is no `cards.py` here.
- **Header** (`header` in `build.py`), one SVG with three animations that must stay in sync:
  - the `$ whoami` card: answers from `TITLES_WHOAMI` are typed after a stick figure, which grabs the line and
    throws it next to "hey there, i'm" (`title_thrower`);
  - after each throw the figure does one move from `MOVES` (order in `MOVE_ORDER`) that carries it to the other
    end of the `whoami` line. Moves are written in a "forward" frame (start at x=0, end at `CROSS`) and mirrored
    when the figure starts from the right. Never two flips in a row (`FLIPS`), and the number of titles must stay
    **even** so the alternation and the figure's side are the same when the loop restarts;
  - the title is erased by the shared cursor so that its last character goes exactly when the move ends,
    then the next answer is typed right away;
  - "I build …" below the name is an independent typewriter (`BUILD_WORDS`).
  Timings are in seconds and go through `Track`: use `hold()` for anything that must switch instantly
  (it uses `animation-timing-function: step-end`), `at()` for interpolated motion. Postures are angles in `POSES`.
- Under the header, the row `github` / `email me` / `$ uses` is three separate images (links must be in the README):
  their `width` percentages in `README.md` are computed from the pill texts (`pill_width`, `favorites_width`).
  If a pill text changes, recompute them.
- **Working on** (above Projects): full-width cards for unfinished work, no link while there is no public repo.
  `homelab_card` (`WORKING_ON`): text and tags on the left, three nodes that boot over pxe one after the other
  and refill their seaweedfs volumes on the right (10 s loop, frame 0 shows the cluster up).
- Project cards here use `svgkit.project(name, desc, lang, motif)` with a single language (`PROJECTS` in `build.py`).
  Only `devcontainer-features` is shown in the README for now; the other cards are still generated.
- The organisation card links to github.com/BUT-Lcoussy; its logo is the org avatar, downloaded and inlined.
- Data from the API: login, location, latest pushed repo, streaks, contribution calendar and breakdown
  (GraphQL, needs a token).
- **Activity** is three cards (`activity`, `ghstats`, `langs_card` in `build.py`). Every element plays an entrance
  animation then replays it every `RELOAD` seconds (`again()` / `regrow()`); keep one keyframe set per card
  (`reload_css(...)`), and remember an element with an animation *list* has one delay per animation.
  The contribution calendar is the snake from [Platane/snk](https://github.com/Platane/snk) (MIT): the workflow
  runs `Platane/snk/svg-only` before `build.py` and writes its raw SVG to `assets/snake.svg`; `snake()` inlines it
  in the card with its classes and keyframes prefixed `sk` and its colors replaced by the theme tokens
  (`LEVELS`, `t["ac"]` for the snake), so one raw file serves both themes. Without that file the card shows a
  static calendar. The three activity cards do not use the 14 s `RELOAD` clock: they replay their entrance when
  the snake's loop restarts. `game_clock(data)` gives that loop length (read from the snake SVG) and that moment,
  and every card uses it (`again`/`regrow` with `period`, `start` and the `againG`/`reupG` keyframes).
  To refresh the snake locally: `docker run --rm -v "$PWD/assets:/out" -e INPUT_GITHUB_USER_NAME=Cleler
  -e INPUT_GITHUB_TOKEN=$(gh auth token) -e INPUT_OUTPUTS=/out/snake.svg platane/snk` (the action's image).
- **Languages** = the lines I added, file by file, over every public repo I committed to (mine, my orgs',
  open source), all years, merge commits excluded, generated files included (`contributed_langs`). Language comes
  from the file extension (`EXT_LANG`). Per-commit counts are cached in `assets/lang-cache.json` (commit ids and
  numbers only); bump `LANG_RULES_VERSION` when the counting rules change so the cache is rebuilt.
- **Stack** is drawn like a GitHub Actions run graph (`workflow(PIPELINE)`): stages left to right, a stage with
  several jobs is a matrix (tabbed box) whose jobs start together. Each job goes queued → running (spinner) → done,
  and while it runs it opens a panel listing its tools (one at a time: below the job, else above, else beside it,
  always inside the graph area). Each tool's logo then leaves the panel and is pushed at the end of its stage's row
  in the **artifacts** queue under the graph (one row per stage, a gap between jobs). After "success" the queue is
  emptied front first and the run goes back to queued with an empty queue, which is frame 0.
  Stages, jobs and tools are in `PIPELINE` (official casing). Logos are vendored in `scripts/logos.json` by
  `make_logos.py`: Simple Icons paths (CC0, a few MIT/CC-BY, license kept per logo; tool → slug in `SLUGS`), the
  projects' own artwork for gRPC, k0s and SeaweedFS (`ART`, embedded as isolated svg images, light/dark variants,
  cropped with `crop`/`CLIP`) and a drawn icon for PXE (`DRAWN`). Rerun it when a tool is added. A brand color
  without enough contrast on a theme's card falls back to `t["fg"]` (`logo()`, `contrast()`).
- The workflow runs daily (06:00 UTC) and on pushes touching `scripts/build.py` or the workflow.
