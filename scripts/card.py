"""card_{dark,light}.svg: ASCII portrait + neofetch-style info, with live GitHub stats.

Edit PROFILE to change what the card says. "{uptime}" and the stats lines are
filled in from GitHub on every run.
"""

from datetime import datetime, timezone

from common import MANILA, PAD, ROOT, SAMPLE, THEMES, USER, W, gql, mono, spans, svg_open

HANDLE = "navin@llanes"
PROFILE = [
    ("Name", "Navin Llanes"),
    ("Uptime", "{uptime}"),
    ("Host", "LPU - Manila"),
    ("Focus", "Cybersecurity, Networking"),
    None,
    ("Labs.SOC", "Wazuh, Shuffle SOAR"),
    ("Labs.Forensics", "Volatility"),
    ("Labs.Network", "Zabbix, Cisco CCNA"),
    ("Studying", "CompTIA A+, Security+"),
    None,
    ("Orgs", "LPE VP Committee, LPU Esports"),
    ("Awards", "Dean's Lister"),
    "Contact",
    ("Email", "navinbyronllanes@gmail.com"),
    ("LinkedIn", "in/navin-llanes"),
    ("Portfolio", "navinbyron-llanes.netlify.app"),
    "GitHub Stats",
    "{stats1}",
    "{stats2}",
]

ASCII_SIZE, ASCII_LINE = 8, 9.25          # portrait: 8px glyphs, 4.8 x 9.25 cells
INFO_SIZE, INFO_LINE = 13, 18
INFO_COLS = 55

STATS = """
query($login: String!) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, first: 100) {
      totalCount
      nodes { stargazerCount isFork }
    }
  }
}
"""


def fetch() -> dict:
    if SAMPLE:
        return dict(created=datetime(2023, 9, 1, tzinfo=timezone.utc), followers=12, repos=25,
                    forks=10, stars=6, commits=731, year=412)
    u = gql(STATS, {"login": USER})["user"]
    created = datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00"))
    now = datetime.now(timezone.utc)
    # contributionsCollection covers at most a year, so ask for each year since joining.
    parts = [
        f'y{y}: contributionsCollection(from: "{max(created, datetime(y, 1, 1, tzinfo=timezone.utc)).isoformat()}", '
        f'to: "{min(now, datetime(y, 12, 31, 23, 59, 59, tzinfo=timezone.utc)).isoformat()}") '
        "{ totalCommitContributions restrictedContributionsCount contributionCalendar { totalContributions } }"
        for y in range(created.year, now.year + 1)
    ]
    years = gql(f'query($login: String!) {{ user(login: $login) {{ {" ".join(parts)} }} }}', {"login": USER})["user"]
    repos = u["repositories"]["nodes"]
    return dict(
        created=created,
        followers=u["followers"]["totalCount"],
        repos=u["repositories"]["totalCount"],
        forks=sum(r["isFork"] for r in repos),
        stars=sum(r["stargazerCount"] for r in repos),
        commits=sum(y["totalCommitContributions"] + y["restrictedContributionsCount"] for y in years.values()),
        year=years[f"y{now.year}"]["contributionCalendar"]["totalContributions"],
    )


def uptime(since: datetime) -> str:
    now = datetime.now(MANILA)
    since = since.astimezone(MANILA)
    months = (now.year - since.year) * 12 + now.month - since.month - (now.day < since.day)
    anchor_y, anchor_m = since.year + (since.month - 1 + months) // 12, (since.month - 1 + months) % 12 + 1
    days = (now.date() - since.date().replace(year=anchor_y, month=anchor_m)).days
    plural = lambda n, w: f"{n} {w}{'' if n == 1 else 's'}"
    return f"{plural(months // 12, 'year')}, {plural(months % 12, 'month')}, {plural(days, 'day')}"


def info_lines(s: dict, t: dict) -> list[list[tuple[str, str]]]:
    k, v, d, tx = t["key"], t["value"], t["dim"], t["text"]

    def row(key, value):
        dots = INFO_COLS - len(key) - len(value) - 5
        return [(". ", d), (key, k), (": ", tx), ("." * dots, d), (" ", d), (value, v)]

    def pair(k1, v1, k2, v2):
        half = (INFO_COLS - 3) // 2
        a = row(k1, v1)
        a[3] = ("." * (half - len(k1) - len(v1) - 5), d)
        b = [(k2, k), (": ", tx), ("." * (INFO_COLS - half - 3 - len(k2) - len(v2) - 3), d), (" ", d), (v2, v)]
        return a + [(" | ", d)] + b

    lines = [[(HANDLE, t["gold"]), (" " + "-" * (INFO_COLS - len(HANDLE) - 1), d)]]
    for item in PROFILE:
        if item is None:
            lines.append([(".", d)])
        elif item == "{stats1}":
            lines.append(pair("Repos", f"{s['repos']} {{Forks: {s['forks']}}}", "Stars", str(s["stars"])))
        elif item == "{stats2}":
            lines.append(pair("Commits", f"{s['commits']:,}", "Followers", str(s["followers"])))
        elif isinstance(item, str):
            lines.append([("- ", d), (item, t["gold"]), (" " + "-" * (INFO_COLS - len(item) - 3), d)])
        else:
            key, value = item
            lines.append(row(key, uptime(s["created"]) if value == "{uptime}" else value))
    return lines


def render(s: dict, t: dict, theme: str) -> str:
    portrait = (ROOT / "assets" / f"portrait_{theme}.txt").read_text().rstrip("\n").split("\n")
    info = info_lines(s, t)
    ascii_h = len(portrait) * ASCII_LINE
    info_h = len(info) * INFO_LINE
    body_h = max(ascii_h, info_h)
    H = int(PAD * 2 + body_h + 34)
    ascii_w = max(map(len, portrait)) * ASCII_SIZE * 0.6
    info_x = W - PAD - INFO_COLS * INFO_SIZE * 0.6

    out = [svg_open(W, H, f"Profile card for {USER}: ASCII portrait and GitHub stats", t)]
    ax = PAD + (info_x - 30 - PAD - ascii_w) / 2
    ay = PAD + (body_h - ascii_h) / 2 + ASCII_SIZE
    for i, line in enumerate(portrait):
        out.append(mono(ax, ay + i * ASCII_LINE, line, ASCII_SIZE, t["text"]))
    iy = PAD + (body_h - info_h) / 2 + INFO_SIZE
    for i, parts in enumerate(info):
        out.append(spans(info_x, iy + i * INFO_LINE, parts, INFO_SIZE))
    # neofetch's colour blocks
    by = PAD + body_h + 12
    swatch = [t["levels"][1], t["key"], t["gold"], t["value"], t["levels"][3], t["dim"], t["text"], t["line"]]
    for i, c in enumerate(swatch):
        out.append(f'<rect x="{info_x + i * 26:.1f}" y="{by}" width="22" height="12" fill="{c}"/>')
    stamp = datetime.now(MANILA).strftime("updated %b %d, %H:%M PHT")
    out.append(mono(W - PAD, by + 10, stamp, 10, t["dim"], anchor="end"))
    out.append("</svg>")
    return "".join(out)


def main() -> None:
    s = fetch()
    for theme, t in THEMES.items():
        (ROOT / f"card_{theme}.svg").write_text(render(s, t, theme), encoding="utf-8")
    print("wrote card_dark.svg / card_light.svg")


if __name__ == "__main__":
    main()
