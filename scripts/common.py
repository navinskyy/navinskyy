"""Shared look and data for the profile panels.

Every panel is drawn twice, once per theme, so the README can pick the one that
matches the reader's GitHub theme with #gh-dark-mode-only / #gh-light-mode-only. All text is monospace and every
line gets a fixed textLength, so the layout holds in Consolas, Menlo or DejaVu.
"""

import json
import os
import random
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
USER = os.environ.get("GH_USER", "navinskyy")
MANILA = timezone(timedelta(hours=8))
SAMPLE = "--sample" in sys.argv

W = 920          # every panel is the same width, so they stack into one column
PAD = 28
FONT = "Consolas, Menlo, 'DejaVu Sans Mono', 'Courier New', monospace"
CW = 0.6         # monospace glyph width as a share of font size

THEMES = {
    "dark": dict(bg="#0d1117", panel="#161b22", line="#30363d", text="#c9d1d9", dim="#6e7681",
                 key="#ff7b72", value="#79c0ff", gold="#e3b341",
                 levels=["#21262d", "#4c1a1d", "#7d2327", "#c13a35", "#ff7b72"]),
    "light": dict(bg="#ffffff", panel="#f6f8fa", line="#d0d7de", text="#1f2328", dim="#8c959f",
                  key="#cf222e", value="#0969da", gold="#9a6700",
                  levels=["#ebeef1", "#ffcecb", "#ff8f8a", "#e5534b", "#a40e26"]),
}


# ---------------------------------------------------------------- drawing

def svg_open(width: int, height: int, label: str, t: dict) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}" '
            f'font-family="{FONT}" shape-rendering="geometricPrecision">'
            f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" '
            f'fill="{t["panel"]}" stroke="{t["line"]}"/>')


def mono(x: float, y: float, text: str, size: float, fill: str, anchor: str = "start",
         extra: str = "") -> str:
    """One line of monospace text, stretched to exactly len(text) cells wide."""
    if not text:
        return ""
    length = len(text) * size * CW
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
            f'textLength="{length:.1f}" lengthAdjust="spacingAndGlyphs" xml:space="preserve" {extra}>'
            f'{escape(text)}</text>')


def spans(x: float, y: float, parts: list[tuple[str, str]], size: float, extra: str = "") -> str:
    """A monospace line made of differently coloured pieces: [(text, colour), ...]."""
    total = sum(len(p) for p, _ in parts)
    body = "".join(f'<tspan fill="{c}">{escape(p)}</tspan>' for p, c in parts if p)
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" textLength="{total * size * CW:.1f}" '
            f'lengthAdjust="spacingAndGlyphs" xml:space="preserve" {extra}>{body}</text>')


def tiles(x: float, y: float, width: float, items: list[tuple[str, str]], t: dict) -> str:
    """A row of stat tiles: big number, small caption, a gold bar on the left."""
    gap = 14
    w = (width - gap * (len(items) - 1)) / len(items)
    out = []
    for i, (value, caption) in enumerate(items):
        tx = x + i * (w + gap)
        out.append(f'<rect x="{tx:.1f}" y="{y}" width="3" height="44" fill="{t["gold"]}"/>')
        out.append(mono(tx + 12, y + 22, str(value), 20, t["text"], extra='font-weight="700"'))
        out.append(mono(tx + 12, y + 40, caption, 10.5, t["dim"]))
    return "".join(out)


def heading(x: float, y: float, title: str, note: str, right: float, t: dict) -> str:
    return (mono(x, y, title, 14, t["gold"], extra='font-weight="700"')
            + mono(right, y, note, 10.5, t["dim"], anchor="end"))


def write(name: str, render) -> None:
    for theme, t in THEMES.items():
        (ROOT / f"{name}_{theme}.svg").write_text(render(t), encoding="utf-8")
    print(f"wrote {name}_dark.svg / {name}_light.svg")


# Pixel spider seen from above, facing right. Two frames so the legs scuttle.
# '#' body and legs, 'o' eyes.
SPIDER = [
    ["#.......#..",
     ".#..#..#...",
     "..#####.#..",
     "#.#######oo",
     ".########.#",
     "#.#######oo",
     "..#####.#..",
     ".#..#..#...",
     "#.......#.."],
    [".#.....#...",
     "#...#...#..",
     ".######.#..",
     "..#######oo",
     "#########.#",
     "..#######oo",
     ".######.#..",
     "#...#...#..",
     ".#.....#..."],
]


def pixels(rows: list[str], px: float, colours: dict[str, str]) -> str:
    """Pixel art centred on (0, 0)."""
    h, w = len(rows), len(rows[0])
    out = []
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in colours:
                out.append(f'<rect x="{(x - w / 2) * px:.2f}" y="{(y - h / 2) * px:.2f}" '
                           f'width="{px:.2f}" height="{px:.2f}" fill="{colours[ch]}"/>')
    return "".join(out)


def spider(px: float, t: dict, step: float = 0.18) -> str:
    """The animated spider: frame A and B swap every `step` seconds."""
    cols = {"#": t["text"], "o": t["key"]}
    a, b = (pixels(f, px, cols) for f in SPIDER)
    flip = f'dur="{step * 2}s" repeatCount="indefinite" calcMode="discrete"'
    return (f'<g shape-rendering="crispEdges"><g>{a}<animate attributeName="opacity" values="1;0" {flip}/></g>'
            f'<g opacity="0">{b}<animate attributeName="opacity" values="0;1" {flip}/></g></g>')


# ---------------------------------------------------------------- data

def gql(query: str, variables: dict | None = None) -> dict:
    token = os.environ.get("ACCESS_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("Set GITHUB_TOKEN (or pass --sample for made-up data).")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables or {}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.load(resp)
    if data.get("errors"):
        sys.exit(f"GraphQL error: {data['errors']}")
    return data["data"]


CALENDAR = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}
"""


def calendar() -> list[tuple[date, int]]:
    """The last year of daily contribution counts, oldest first (GitHub's own calendar)."""
    if SAMPLE:
        return sample_calendar()
    weeks = gql(CALENDAR, {"login": USER})["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [(date.fromisoformat(d["date"]), d["contributionCount"])
            for w in weeks for d in w["contributionDays"]]


def sample_calendar() -> list[tuple[date, int]]:
    rng = random.Random(7)
    today = datetime.now(MANILA).date()
    start = today - timedelta(days=364 + (today.weekday() + 1) % 7)
    days, n = [], (today - start).days + 1
    for i in range(n):
        d = start + timedelta(days=i)
        busy = 0.35 + 0.45 * (i / n)
        c = 0 if rng.random() > busy else int(rng.expovariate(0.35)) + 1
        days.append((d, c))
    return days


def streaks(days: list[tuple[date, int]]) -> tuple[int, int]:
    """(current, longest). Today with no contributions yet doesn't break the streak."""
    longest = run = 0
    for _, c in days:
        run = run + 1 if c else 0
        longest = max(longest, run)
    cur, i = 0, len(days) - 1
    if i >= 0 and days[i][1] == 0:
        i -= 1
    while i >= 0 and days[i][1]:
        cur, i = cur + 1, i - 1
    return cur, longest
