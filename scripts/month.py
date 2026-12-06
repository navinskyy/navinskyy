"""month_{dark,light}.svg: this month's contributions, one bar per day."""

import calendar as cal

from common import PAD, USER, W, calendar, heading, mono, pixels, svg_open, tiles, write

PLOT_H = 130
ARROW = ["..###..", "..###..", "#######", ".#####.", "..###..", "...#..."]


def render(days, t) -> str:
    today = days[-1][0]
    month = [(d, c) for d, c in days if (d.year, d.month) == (today.year, today.month)]
    counts = {d.day: c for d, c in month}
    n_days = cal.monthrange(today.year, today.month)[1]
    total = sum(counts.values())
    best_day, best = max(counts.items(), key=lambda kv: (kv[1], -kv[0])) if counts else (1, 0)
    active = sum(1 for c in counts.values() if c)
    avg = total / today.day

    top = max(5, best)
    step = 5 if top <= 25 else 10 if top <= 60 else 20
    top = -(-top // step) * step

    plot_x, plot_w = PAD + 30, W - 2 * PAD - 30
    plot_y = PAD + 34 + 44 + 52
    H = plot_y + PLOT_H + 48
    pitch = plot_w / n_days
    bar_w = min(16, pitch * 0.62)
    y_of = lambda v: plot_y + PLOT_H - v / top * PLOT_H

    out = [svg_open(W, H, f"Daily GitHub contributions for {USER} in {today:%B %Y}", t)]
    out.append(heading(PAD, PAD + 12, "THIS MONTH", f"daily · {today:%B %Y}", W - PAD, t))
    out.append(tiles(PAD, PAD + 34, W - 2 * PAD, [
        (total, "This month"), (best, f"Best day ({today:%b} {best_day:02d})"),
        (f"{avg:.1f}", "Daily average"), (active, "Active days"),
    ], t))

    for v in range(0, top + 1, step):
        y = y_of(v)
        out.append(f'<line x1="{plot_x}" y1="{y:.1f}" x2="{plot_x + plot_w}" y2="{y:.1f}" stroke="{t["line"]}" '
                   f'stroke-dasharray="{"0" if v == 0 else "2 4"}"/>')
        out.append(mono(plot_x - 10, y + 4, str(v), 10, t["dim"], anchor="end"))

    for day in range(1, n_days + 1):
        cx = plot_x + (day - 0.5) * pitch
        if day in (1, 5, 10, 15, 20, 25, n_days) or day == today.day:
            out.append(mono(cx, plot_y + PLOT_H + 18, str(day), 10,
                            t["gold"] if day == today.day else t["dim"], anchor="middle"))
        if day > today.day:
            out.append(f'<rect x="{cx - bar_w / 2:.1f}" y="{plot_y + PLOT_H - 2}" width="{bar_w:.1f}" height="2" '
                       f'fill="{t["line"]}"/>')
            continue
        c = counts.get(day, 0)
        if not c:
            continue
        h = PLOT_H - (y_of(c) - plot_y)
        colour = t["key"] if day == best_day else t["levels"][3]
        out.append(f'<rect x="{cx - bar_w / 2:.1f}" y="{y_of(c):.1f}" width="{bar_w:.1f}" height="{h:.1f}" rx="2" '
                   f'fill="{colour}"><title>{today:%b} {day}: {c}</title>'
                   f'<animate attributeName="height" values="0;{h:.1f}" dur="0.8s" begin="{day * 0.03:.2f}s" fill="freeze"/>'
                   f'<animate attributeName="y" values="{plot_y + PLOT_H};{y_of(c):.1f}" dur="0.8s" '
                   f'begin="{day * 0.03:.2f}s" fill="freeze"/></rect>')

    # bobbing "today" marker
    cx = plot_x + (today.day - 0.5) * pitch
    ay = y_of(counts.get(today.day, 0)) - 26
    out.append(f'<g transform="translate({cx:.1f},{ay:.1f})">'
               f'{mono(0, -10, "today", 10, t["gold"], anchor="middle")}'
               f'<g shape-rendering="crispEdges">{pixels(ARROW, 2, {"#": t["gold"]})}</g>'
               f'<animateTransform attributeName="transform" type="translate" additive="sum" '
               f'values="0,0;0,4;0,0" dur="1.2s" repeatCount="indefinite"/></g>')
    out.append("</svg>")
    return "".join(out)


def main() -> None:
    days = calendar()
    write("month", lambda t: render(days, t))


if __name__ == "__main__":
    main()
