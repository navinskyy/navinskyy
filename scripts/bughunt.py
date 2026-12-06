"""bughunt_{dark,light}.svg: stat tiles + the year's contribution grid.

Every day with contributions starts as a little bug. A pixel spider crawls the
year from left to right, spinning a thread as it goes; each bug it reaches turns
into that day's coloured cell. Pure SVG animation (SMIL), no JavaScript or GIF.
"""

from datetime import timedelta

from common import PAD, USER, W, calendar, heading, mono, spider, streaks, svg_open, tiles, write

CELL, GAP = 12, 4
PITCH = CELL + GAP
SECONDS_PER_CELL = 0.07   # crawl speed, in seconds per cell of distance
HOLD = 4.0                # seconds the finished grid stays up before it loops


def level(n: int, peak: int) -> int:
    if n == 0:
        return 0
    return min(4, 1 + int(3 * n / max(peak, 1)))


def render(days, t) -> str:
    today, n_today = days[-1]
    cur, longest = streaks(days)
    total = sum(c for _, c in days)
    last = lambda k: sum(c for _, c in days[-k:])
    peak = sorted(c for _, c in days if c)[int(0.9 * (sum(1 for _, c in days if c) - 1))] if total else 1

    grid_w = 53 * PITCH - GAP
    gx = (W - grid_w) / 2
    gy = 160
    H = gy + 7 * PITCH + 46

    first_sunday = days[0][0] - timedelta(days=(days[0][0].weekday() + 1) % 7)
    pos = {}
    for d, c in days:
        week = (d - first_sunday).days // 7
        pos[d] = (gx + week * PITCH, gy + ((d.weekday() + 1) % 7) * PITCH)

    out = [svg_open(W, H, f"Contribution grid for {USER}: a pixel spider webs up every day with contributions", t)]
    out.append(heading(PAD, PAD + 12, "BUG HUNT", f"last 12 months · {total:,} contributions", W - PAD, t))
    out.append(tiles(PAD, PAD + 34, W - 2 * PAD, [
        (n_today, "Today"), (days[-2][1], "Yesterday"), (last(7), "Last 7 days"),
        (last(30), "Last 30 days"), (f"{cur}d", "Current streak"), (f"{longest}d", "Longest streak"),
    ], t))

    # month labels
    seen = set()
    for d, _ in days:
        if d.day <= 7 and d.month not in seen and pos[d][0] < gx + grid_w - 20:
            seen.add(d.month)
            out.append(mono(pos[d][0], gy - 9, d.strftime("%b"), 10, t["dim"]))

    # the route: active days column by column, snaking down then up so the crawl is smooth
    active = [d for d, c in days if c]
    by_week = {}
    for d in active:
        by_week.setdefault(pos[d][0], []).append(d)
    route = []
    for i, x in enumerate(sorted(by_week)):
        col = sorted(by_week[x], key=lambda d: pos[d][1])
        route += col if i % 2 == 0 else col[::-1]

    centre = lambda d: (pos[d][0] + CELL / 2, pos[d][1] + CELL / 2)
    # start just left of the first bug, so an empty stretch of the year doesn't get a long thread
    first = centre(route[0]) if route else (gx, gy + 3 * PITCH + CELL / 2)
    start = (first[0] - 1.5 * PITCH, first[1])
    points = [start] + [centre(d) for d in route]
    dist = [0.0]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        dist.append(dist[-1] + ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5)
    length = dist[-1] or 1
    move = max(8.0, length / PITCH * SECONDS_PER_CELL)
    dur = move + HOLD
    m = move / dur
    loop = f'dur="{dur:.2f}s" repeatCount="indefinite"'
    caught = {d: dist[i + 1] / length * m for i, d in enumerate(route)}

    data = {d: c for d, c in days}
    for d, (x, y) in pos.items():
        c = data[d]
        colour = t["levels"][level(c, peak)]
        tip = f"<title>{d:%b %d, %Y}: {c} contribution{'s' * (c != 1)}</title>"
        if not c:
            out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{CELL}" height="{CELL}" rx="2" fill="{colour}">{tip}</rect>')
            continue
        k = min(caught[d], m)
        out.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{CELL}" height="{CELL}" rx="2" fill="{t["levels"][0]}">{tip}'
            f'<animate attributeName="fill" values="{t["levels"][0]};{colour}" keyTimes="0;{k:.4f}" '
            f'calcMode="discrete" {loop}/></rect>'
            f'<rect x="{x + 4:.1f}" y="{y + 4:.1f}" width="4" height="4" fill="{t["key"]}" shape-rendering="crispEdges">'
            f'<animate attributeName="opacity" values="1;0" keyTimes="0;{k:.4f}" calcMode="discrete" {loop}/></rect>'
        )

    path = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in points)
    out.append(f'<path d="{path}" fill="none" stroke="{t["dim"]}" stroke-width="0.8" stroke-opacity="0.45" '
               f'stroke-dasharray="{length:.1f}" stroke-dashoffset="{length:.1f}">'
               f'<animate attributeName="stroke-dashoffset" values="{length:.1f};0;0" keyTimes="0;{m:.4f};1" {loop}/></path>')
    out.append(f'<g>{spider(1.6, t)}'
               f'<animateMotion path="{path}" keyPoints="0;1;1" keyTimes="0;{m:.4f};1" calcMode="linear" '
               f'rotate="auto" {loop}/></g>')

    # legend
    ly = gy + 7 * PITCH + 18
    out.append(mono(gx, ly + 9, "bug = a day you shipped · the spider webs them up", 10, t["dim"]))
    lx = gx + grid_w - 5 * (CELL + 3) - 34
    out.append(mono(lx - 6, ly + 9, "less", 10, t["dim"], anchor="end"))
    for i, c in enumerate(t["levels"]):
        out.append(f'<rect x="{lx + i * (CELL + 3)}" y="{ly}" width="{CELL}" height="{CELL}" rx="2" fill="{c}"/>')
    out.append(mono(lx + 5 * (CELL + 3) + 3, ly + 9, "more", 10, t["dim"]))
    out.append("</svg>")
    return "".join(out)


def main() -> None:
    days = calendar()
    write("bughunt", lambda t: render(days, t))


if __name__ == "__main__":
    main()
