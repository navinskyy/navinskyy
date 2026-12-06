"""bombrun_{dark,light}.svg: stat tiles + the year's contribution grid as a bomb maze.

Every day with contributions is buried under a brick. A pixel demolition worker
walks the grid, drops a bomb on each brick, and the plus-shaped blast clears it
(and any bricks right next to it), uncovering that day's coloured cell.
Pure SVG animation (SMIL), no JavaScript or GIF.
"""

from datetime import timedelta

from common import PAD, USER, W, calendar, heading, mono, pixels, streaks, svg_open, tiles, write

CELL, GAP = 12, 4
PITCH = CELL + GAP
SECONDS_PER_CELL = 0.09   # walking speed, in seconds per cell
FUSE = 0.7                # seconds between dropping a bomb and the blast
FLAME = 0.35              # how long the blast stays on screen
HOLD = 4.0                # seconds the cleared grid stays up before it loops

# The demolition worker, 10 x 12 pixels. H hat, K skin, G shades, R shirt, B trousers, S boots.
WORKER = [
    ["...HHHH...",
     "..HHHHHH..",
     ".HHHHHHHH.",
     "..KKKKKK..",
     "..GGGGGG..",
     "..KGKKGK..",
     "...KKKK...",
     "..RRRRRR..",
     ".KRRRRRRK.",
     "..BBBBBB..",
     "..BB..BB..",
     ".SS....SS."],
    ["...HHHH...",
     "..HHHHHH..",
     ".HHHHHHHH.",
     "..KKKKKK..",
     "..GGGGGG..",
     "..KGKKGK..",
     "...KKKK...",
     "..RRRRRR..",
     ".KRRRRRRK.",
     "..BBBBBB..",
     "...BBBB...",
     "...SSSS..."],
]
BOMB = [".....s.",
        "....s..",
        "..###..",
        ".#####.",
        ".#o####",
        ".#####.",
        "..###.."]


def level(n: int, peak: int) -> int:
    if n == 0:
        return 0
    return min(4, 1 + int(3 * n / max(peak, 1)))


def worker(t: dict, step: float = 0.16) -> str:
    cols = {"H": t["gold"], "K": "#d9a066", "G": "#0d1117", "R": t["key"], "B": t["value"], "S": t["text"]}
    a, b = (pixels(f, 1.5, cols) for f in WORKER)
    flip = f'dur="{step * 2}s" repeatCount="indefinite" calcMode="discrete"'
    return (f'<g shape-rendering="crispEdges"><g>{a}<animate attributeName="opacity" values="1;0" {flip}/></g>'
            f'<g opacity="0">{b}<animate attributeName="opacity" values="0;1" {flip}/></g></g>')


def brick(x: float, y: float, t: dict) -> str:
    """A brick tile: block plus mortar lines."""
    m = t["panel"]
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{CELL}" height="{CELL}" rx="1.5" fill="{t["dim"]}"/>'
            f'<path d="M{x:.1f},{y + 4:.1f}h{CELL}M{x:.1f},{y + 8:.1f}h{CELL}'
            f'M{x + 6:.1f},{y:.1f}v4M{x + 3:.1f},{y + 4:.1f}v4M{x + 9:.1f},{y + 4:.1f}v4M{x + 6:.1f},{y + 8:.1f}v4" '
            f'stroke="{m}" stroke-width="1" shape-rendering="crispEdges"/>')


def render(days, t) -> str:
    today, n_today = days[-1]
    cur, longest = streaks(days)
    total = sum(c for _, c in days)
    last = lambda k: sum(c for _, c in days[-k:])
    active_counts = sorted(c for _, c in days if c)
    peak = active_counts[int(0.9 * (len(active_counts) - 1))] if active_counts else 1

    grid_w = 53 * PITCH - GAP
    gx = (W - grid_w) / 2
    gy = 160
    H = gy + 7 * PITCH + 46

    first_sunday = days[0][0] - timedelta(days=(days[0][0].weekday() + 1) % 7)
    cell = {}
    for d, _ in days:
        cell[d] = ((d - first_sunday).days // 7, (d.weekday() + 1) % 7)
    at = {v: d for d, v in cell.items()}
    xy = lambda c, r: (gx + c * PITCH, gy + r * PITCH)
    centre = lambda c, r: (gx + c * PITCH + CELL / 2, gy + r * PITCH + CELL / 2)

    # Visiting order: bricks column by column, snaking down then up.
    data = dict(days)
    bricks = [d for d, c in days if c]
    by_col = {}
    for d in bricks:
        by_col.setdefault(cell[d][0], []).append(d)
    order = []
    for i, col in enumerate(sorted(by_col)):
        ds = sorted(by_col[col], key=lambda d: cell[d][1])
        order += ds if i % 2 == 0 else ds[::-1]

    # Walk there along the grid (across, then up or down), bomb it; the blast clears neighbours too.
    pos = (cell[order[0]][0] - 2, cell[order[0]][1]) if order else (0, 3)
    path = [centre(*pos)]
    walked = 0.0
    bombs = []            # (cell, time walked when dropped, cells cleared)
    cleared = set()
    for d in order:
        if d in cleared:
            continue
        c, r = cell[d]
        for nxt in ((c, pos[1]), (c, r)):
            if nxt != pos:
                walked += abs(nxt[0] - pos[0]) + abs(nxt[1] - pos[1])
                pos = nxt
                path.append(centre(*pos))
        hit = [d] + [at[n] for n in ((c - 1, r), (c + 1, r), (c, r - 1), (c, r + 1))
                     if n in at and data[at[n]] and at[n] not in cleared]
        cleared.update(hit)
        bombs.append(((c, r), walked, hit))

    move = max(6.0, walked * SECONDS_PER_CELL)
    dur = move + FUSE + FLAME + HOLD
    loop = f'dur="{dur:.2f}s" repeatCount="indefinite"'
    k = lambda seconds: f"{min(seconds / dur, 1):.4f}"
    when = lambda w: w / max(walked, 1) * move     # seconds after the start at which `w` cells are walked

    out = [svg_open(W, H, f"Contribution grid for {USER}: a pixel demolition worker bombs every brick "
                          "hiding a day with contributions", t)]
    out.append(heading(PAD, PAD + 12, "BOMB RUN", f"last 12 months · {total:,} contributions", W - PAD, t))
    out.append(tiles(PAD, PAD + 34, W - 2 * PAD, [
        (n_today, "Today"), (days[-2][1], "Yesterday"), (last(7), "Last 7 days"),
        (last(30), "Last 30 days"), (f"{cur}d", "Current streak"), (f"{longest}d", "Longest streak"),
    ], t))

    seen = set()
    for d, _ in days:
        x = xy(*cell[d])[0]
        if d.day <= 7 and d.month not in seen and x < gx + grid_w - 20:
            seen.add(d.month)
            out.append(mono(x, gy - 9, d.strftime("%b"), 10, t["dim"]))

    blast_at = {}
    for (c, r), w, hit in bombs:
        for d in hit:
            blast_at[d] = when(w) + FUSE

    # floor and uncovered cells
    for d, (c, r) in cell.items():
        x, y = xy(c, r)
        n = data[d]
        tip = f"<title>{d:%b %d, %Y}: {n} contribution{'s' * (n != 1)}</title>"
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{CELL}" height="{CELL}" rx="2" '
                   f'fill="{t["levels"][level(n, peak)]}">{tip}</rect>')
    # bricks on top, each vanishing when its blast goes off
    for d, s in blast_at.items():
        x, y = xy(*cell[d])
        out.append(f'<g>{brick(x, y, t)}<animate attributeName="opacity" values="1;0" keyTimes="0;{k(s)}" '
                   f'calcMode="discrete" {loop}/></g>')

    # bombs and blasts, clipped to the grid
    out.append(f'<clipPath id="grid"><rect x="{gx - 2}" y="{gy - 2}" width="{grid_w + 4}" height="{7 * PITCH}"/></clipPath>')
    out.append('<g clip-path="url(#grid)">')
    bomb_art = pixels(BOMB, 1.7, {"#": "#2d333b", "o": "#c9d1d9", "s": t["gold"]})
    arm, core = PITCH * 1.5, CELL - 3
    for (c, r), w, _ in bombs:
        cx, cy = centre(c, r)
        drop, boom = when(w), when(w) + FUSE
        out.append(f'<g transform="translate({cx:.1f},{cy:.1f})" opacity="0" shape-rendering="crispEdges">{bomb_art}'
                   f'<animate attributeName="opacity" values="0;1;0" keyTimes="0;{k(drop)};{k(boom)}" '
                   f'calcMode="discrete" {loop}/></g>')
        out.append(
            f'<g transform="translate({cx:.1f},{cy:.1f})" opacity="0">'
            f'<rect x="{-arm - CELL / 2:.1f}" y="{-core / 2:.1f}" width="{2 * arm + CELL:.1f}" height="{core}" rx="4" fill="{t["gold"]}"/>'
            f'<rect x="{-core / 2:.1f}" y="{-arm - CELL / 2:.1f}" width="{core}" height="{2 * arm + CELL:.1f}" rx="4" fill="{t["gold"]}"/>'
            f'<rect x="{-arm - CELL / 2 + 3:.1f}" y="-2" width="{2 * arm + CELL - 6:.1f}" height="4" rx="2" fill="{t["key"]}"/>'
            f'<rect x="-2" y="{-arm - CELL / 2 + 3:.1f}" width="4" height="{2 * arm + CELL - 6:.1f}" rx="2" fill="{t["key"]}"/>'
            f'<animate attributeName="opacity" values="0;1;0" keyTimes="0;{k(boom)};{k(boom + FLAME)}" '
            f'calcMode="discrete" {loop}/></g>')
    out.append("</g>")

    # the worker walks the route at a steady pace, then waits at the end
    d_attr = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in path)
    out.append(f'<g>{worker(t)}<animateMotion path="{d_attr}" keyPoints="0;1;1" keyTimes="0;{k(move)};1" '
               f'calcMode="linear" {loop}/></g>')

    ly = gy + 7 * PITCH + 18
    out.append(mono(gx, ly + 9, f"brick = a day you shipped · {len(bombs)} bombs to clear them all", 10, t["dim"]))
    lx = gx + grid_w - 5 * (CELL + 3) - 34
    out.append(mono(lx - 6, ly + 9, "less", 10, t["dim"], anchor="end"))
    for i, c in enumerate(t["levels"]):
        out.append(f'<rect x="{lx + i * (CELL + 3)}" y="{ly}" width="{CELL}" height="{CELL}" rx="2" fill="{c}"/>')
    out.append(mono(lx + 5 * (CELL + 3) + 3, ly + 9, "more", 10, t["dim"]))
    out.append("</svg>")
    return "".join(out)


def main() -> None:
    days = calendar()
    write("bombrun", lambda t: render(days, t))


if __name__ == "__main__":
    main()
