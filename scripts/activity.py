"""activity_{dark,light}.svg: what happened each month (the last few months).

Like GitHub's own "Contribution activity" list: commits per repository, repos
created and pull requests, month by month. A pixel cat climbs the timeline
toward a feather toy at the top, lighting up each month as she reaches it, then
drops back to the bottom and starts again. Private repositories are never named.
"""

import random
from datetime import date, datetime, timedelta

from common import (MANILA, PAD, SAMPLE, USER, W, gql, heading, mono, pixels, spans, svg_open, tiles,
                    write)

MONTHS = 4
TOP_REPOS = 5
TOP_CREATED = 4
ROW = 20

MONTH_QUERY = """
{key}: contributionsCollection(from: "{start}", to: "{end}") {{
  commitContributionsByRepository(maxRepositories: 25) {{
    repository {{ name isPrivate }}
    contributions {{ totalCount }}
  }}
  repositoryContributions(first: 50) {{
    nodes {{ occurredAt repository {{ name isPrivate isFork primaryLanguage {{ name }} }} }}
  }}
  pullRequestContributions(first: 1) {{ totalCount }}
  restrictedContributionsCount
}}
"""


def month_starts(n: int) -> list[date]:
    today = datetime.now(MANILA).date()
    y, m, out = today.year, today.month, []
    for _ in range(n):
        out.append(date(y, m, 1))
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return out  # newest first


def fetch() -> list[dict]:
    starts = month_starts(MONTHS)
    if SAMPLE:
        return sample(starts)
    parts = []
    for i, s in enumerate(starts):
        next_month = (s.replace(day=28) + timedelta(days=4)).replace(day=1)
        start = datetime.combine(s, datetime.min.time(), MANILA)
        end = datetime.combine(next_month, datetime.min.time(), MANILA) - timedelta(seconds=1)
        parts.append(MONTH_QUERY.format(key=f"m{i}", start=start.isoformat(), end=end.isoformat()))
    data = gql(f'query($login: String!) {{ user(login: $login) {{ {"".join(parts)} }} }}', {"login": USER})["user"]
    months = []
    for i, s in enumerate(starts):
        m = data[f"m{i}"]
        repos = [(("private repo" if r["repository"]["isPrivate"] else r["repository"]["name"]),
                  r["contributions"]["totalCount"]) for r in m["commitContributionsByRepository"]]
        created = [(n["repository"]["name"], (n["repository"]["primaryLanguage"] or {}).get("name", ""),
                    datetime.fromisoformat(n["occurredAt"].replace("Z", "+00:00")).astimezone(MANILA).date())
                   for n in m["repositoryContributions"]["nodes"] if not n["repository"]["isPrivate"]]
        hidden = sum(1 for n in m["repositoryContributions"]["nodes"] if n["repository"]["isPrivate"])
        months.append(dict(start=s, repos=sorted(repos, key=lambda r: -r[1]), created=created,
                           hidden_created=hidden, prs=m["pullRequestContributions"]["totalCount"],
                           private=m["restrictedContributionsCount"]))
    return months


def sample(starts: list[date]) -> list[dict]:
    rng = random.Random(3)
    names = ["NursePrep", "lesson-flow", "Llanes_Portfolio", "FoodOrderingv2", "wazuh-shuffle",
             "linux-zabbix-core-switches-setup", "CyberSentinel", "volatility", "navinskyy"]
    out = []
    for s in starts:
        picks = rng.sample(names, rng.randint(2, 7))
        repos = sorted(((n, rng.randint(1, 40)) for n in picks), key=lambda r: -r[1])
        created = [(n, rng.choice(["Python", "TypeScript", "HTML", "Shell", ""]), s + timedelta(days=rng.randint(0, 27)))
                   for n in rng.sample(names, rng.randint(0, 3))]
        out.append(dict(start=s, repos=repos, created=created, hidden_created=rng.randint(0, 1), prs=rng.randint(0, 2),
                        private=rng.choice([0, 0, 12])))
    return out


# An orange tabby seen from behind, climbing. O fur, S stripes, P paws, E ear insides.
CAT = [
    ["..O...O..",
     ".OEO.OEO.",
     ".OOOOOOO.",
     "PO.OOO..P",
     ".OOSOSOO.",
     "..OOOOO..",
     "..OSOSO..",
     "..OOOOO..",
     ".P.OOO..P",
     "....O....",
     ".....O...",
     "....O...."],
    ["..O...O..",
     ".OEO.OEO.",
     ".OOOOOOO.",
     "P..OOO.OP",
     ".OOSOSOO.",
     "..OOOOO..",
     "..OSOSO..",
     "..OOOOO..",
     "P..OOO.P.",
     "....O....",
     "...O.....",
     "....O...."],
]
# A feather toy on a string: Q quill, F feather, G tip.
FEATHER = ["...G...",
           "..GFG..",
           "..FFF..",
           ".FFFFF.",
           ".FFQFF.",
           "FFFQFFF",
           ".FFQFF.",
           ".FFQFF.",
           "..FQF..",
           "...Q...",
           "...Q...",
           "...Q..."]

CLIMB = 9.0      # seconds to climb from the bottom to the toy
PLAY = 1.4       # seconds batting the toy at the top
DROP = 0.7       # seconds falling back down
REST = 1.2       # seconds sitting at the bottom


def cat_and_toy(marks, rail_x, rail_top, rail_bot, text_x, right, t) -> list[str]:
    """Feather toy at the top of the rail, month markers that light up as the cat climbs past."""
    px = 2
    dur = CLIMB + PLAY + DROP + REST
    top_y = rail_top + 14                     # where the cat's centre stops, just under the toy
    bot_y = rail_bot - 14
    k = lambda s: f"{s / dur:.4f}"
    loop = f'dur="{dur}s" repeatCount="indefinite"'
    land = CLIMB + PLAY + DROP
    out = []

    # month markers and labels: plain until the cat reaches them, lit until she lands again
    for my, label in marks:
        reach = max(0.0, (bot_y - (my - 4)) / (bot_y - top_y) * CLIMB)
        steps = f'keyTimes="0;{k(reach)};{k(land)}" calcMode="discrete" {loop}'
        out.append(f'<rect x="{text_x - 30}" y="{my - 17}" width="{right - text_x + 30}" height="24" fill="{t["gold"]}" '
                   f'opacity="0"><animate attributeName="opacity" values="0;0.10;0" {steps}/></rect>')
        out.append(f'<rect x="{rail_x - 5}" y="{my - 9}" width="10" height="10" fill="{t["line"]}" shape-rendering="crispEdges">'
                   f'<animate attributeName="fill" values="{t["line"]};{t["gold"]};{t["line"]}" {steps}/></rect>')
        text = mono(text_x, my, label, 12, t["dim"], extra='font-weight="700"')
        glow = f'<animate attributeName="fill" values="{t["dim"]};{t["gold"]};{t["dim"]}" {steps}/>'
        out.append(text.replace("</text>", glow + "</text>"))

    # the toy: a feather on a string, swinging; it swings harder while the cat plays with it
    ty = rail_top - 34
    feather = pixels(FEATHER, px, {"Q": t["dim"], "F": t["key"], "G": t["gold"]})
    out.append(f'<g transform="translate({rail_x},{ty})">'
               f'<g><line x1="0" y1="-14" x2="0" y2="0" stroke="{t["dim"]}"/>'
               f'<g transform="translate(0,12)" shape-rendering="crispEdges">{feather}</g>'
               f'<animateTransform attributeName="transform" type="rotate" values="-8;8;-8" dur="2.2s" repeatCount="indefinite"/>'
               f'<animateTransform attributeName="transform" type="rotate" additive="sum" '
               f'values="0;0;-22;22;-14;0;0" keyTimes="0;{k(CLIMB)};{k(CLIMB + PLAY * 0.25)};{k(CLIMB + PLAY * 0.5)};'
               f'{k(CLIMB + PLAY * 0.75)};{k(CLIMB + PLAY)};1" {loop}/></g></g>')

    # the cat: climbs at a steady pace, bats the toy, drops, rests
    cols = {"O": "#f0883e", "S": "#b3541e", "P": "#ffe3c7", "E": "#ff9bb0"}
    a, b = (pixels(f, px, cols) for f in CAT)
    flip = 'dur="0.4s" repeatCount="indefinite" calcMode="discrete"'
    sprite = (f'<g shape-rendering="crispEdges"><g>{a}<animate attributeName="opacity" values="1;0" {flip}/></g>'
              f'<g opacity="0">{b}<animate attributeName="opacity" values="0;1" {flip}/></g></g>')
    out.append(f'<g transform="translate({rail_x},{bot_y})">{sprite}'
               f'<animateTransform attributeName="transform" type="translate" calcMode="spline" '
               f'values="{rail_x},{bot_y};{rail_x},{top_y};{rail_x},{top_y - 4};{rail_x},{top_y};{rail_x},{bot_y};{rail_x},{bot_y}" '
               f'keyTimes="0;{k(CLIMB)};{k(CLIMB + PLAY / 2)};{k(CLIMB + PLAY)};{k(land)};1" '
               f'keySplines="0 0 1 1;0.3 0 0.7 1;0.3 0 0.7 1;0.55 0 1 0.6;0 0 1 1" {loop}/></g>')
    return out


def plural(n: int, word: str) -> str:
    if n == 1:
        return f"1 {word}"
    return f"{n} {word[:-1]}ies" if word.endswith("y") else f"{n} {word}s"


def render(months: list[dict], t: dict) -> str:
    rail_x = PAD + 14
    text_x = rail_x + 22
    right = W - PAD
    bar_x, bar_w = right - 150, 150

    body, y = [], PAD + 34 + 44 + 70
    marks = []   # (marker y, month label)
    for m in months:
        label = m["start"].strftime("%B %Y").upper()
        marks.append((y, label))
        lx = text_x + len(label) * 12 * 0.6 + 12
        body.append(f'<line x1="{lx:.1f}" y1="{y - 4}" x2="{right}" y2="{y - 4}" stroke="{t["line"]}" stroke-dasharray="2 4"/>')
        y += ROW + 8

        commits = sum(n for _, n in m["repos"])
        if commits:
            body.append(spans(text_x, y, [("Created ", t["dim"]), (plural(commits, "commit"), t["key"]),
                                          (" in ", t["dim"]), (plural(len(m["repos"]), "repository"), t["key"])], 12))
            y += ROW
            peak = m["repos"][0][1]
            for name, n in m["repos"][:TOP_REPOS]:
                body.append(mono(text_x + 18, y, name[:48], 11.5, t["value"]))
                body.append(mono(bar_x - 12, y, plural(n, "commit"), 10.5, t["dim"], anchor="end"))
                body.append(f'<rect x="{bar_x}" y="{y - 8}" width="{bar_w}" height="8" fill="{t["levels"][0]}"/>')
                body.append(f'<rect x="{bar_x}" y="{y - 8}" width="{max(2, bar_w * n / peak):.1f}" height="8" '
                            f'fill="{t["levels"][3]}"/>')
                y += ROW - 2
            if len(m["repos"]) > TOP_REPOS:
                body.append(mono(text_x + 18, y, f"+{len(m['repos']) - TOP_REPOS} more", 10.5, t["dim"]))
                y += ROW - 2
            y += 6

        made = len(m["created"]) + m["hidden_created"]
        if made:
            body.append(spans(text_x, y, [("Created ", t["dim"]), (plural(made, "repository"), t["key"])], 12))
            y += ROW
            for name, lang, day in sorted(m["created"], key=lambda r: r[2], reverse=True)[:TOP_CREATED]:
                body.append(mono(text_x + 18, y, name[:48], 11.5, t["value"]))
                body.append(mono(right, y, f"{lang + ' · ' if lang else ''}{day:%b} {day.day}", 10.5, t["dim"], anchor="end"))
                y += ROW - 2
            extra = made - min(len(m["created"]), TOP_CREATED)
            if extra:
                body.append(mono(text_x + 18, y, f"+{extra} more" + (" (incl. private)" if m["hidden_created"] else ""),
                                 10.5, t["dim"]))
                y += ROW - 2
            y += 6

        if m["prs"]:
            body.append(spans(text_x, y, [("Opened ", t["dim"]), (plural(m["prs"], "pull request"), t["key"])], 12))
            y += ROW + 6
        if m["private"]:
            body.append(spans(text_x, y, [("Made ", t["dim"]), (plural(m["private"], "contribution"), t["key"]),
                                          (" in private repositories", t["dim"])], 12))
            y += ROW + 6
        if not (commits or made or m["prs"] or m["private"]):
            body.append(mono(text_x, y, "Quiet month.", 12, t["dim"]))
            y += ROW + 6
        y += 10

    H = int(y + PAD - 10)
    rail_top, rail_bot = PAD + 34 + 44 + 52, H - PAD
    totals = dict(
        commits=sum(n for m in months for _, n in m["repos"]),
        repos=len({r for m in months for r, _ in m["repos"]}),
        made=sum(len(m["created"]) + m["hidden_created"] for m in months),
        prs=sum(m["prs"] for m in months),
    )

    out = [svg_open(W, H, f"Contribution activity for {USER}: commits per repository and new repositories, "
                          f"last {MONTHS} months", t)]
    out.append(heading(PAD, PAD + 12, "ACTIVITY", f"last {MONTHS} months", right, t))
    out.append(tiles(PAD, PAD + 34, W - 2 * PAD, [
        (totals["commits"], "Commits"), (totals["repos"], "Active repos"),
        (totals["made"], "Repos created"), (totals["prs"], "Pull requests"),
    ], t))
    out.append(f'<line x1="{rail_x}" y1="{rail_top}" x2="{rail_x}" y2="{rail_bot}" stroke="{t["line"]}" stroke-width="2"/>')
    out += body

    out += cat_and_toy(marks, rail_x, rail_top, rail_bot, text_x, right, t)
    out.append("</svg>")
    return "".join(out)


def main() -> None:
    months = fetch()
    write("activity", lambda t: render(months, t))


if __name__ == "__main__":
    main()
