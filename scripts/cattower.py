"""The cat tree in the Activity panel's left gutter.

A pixel cat tree (wooden trunk, sisal rope wraps, a round shelf for every month,
a perch at the top with a feather toy) and a white cat that climbs it: she
clings to the trunk, hops up onto each month's shelf and sits there while that
month lights up, bats the feather at the top, then falls back down to the base.
"""

from common import mono, pixels

PX = 2            # size of one art pixel
SPEED = 55.0      # climbing speed, px per second
HOP = 0.3         # seconds to hop onto a shelf
SIT_TIME = 0.8    # seconds sitting on each shelf
PLAY = 1.6        # seconds batting the toy
FALL = 0.8        # seconds falling to the base
REST = 1.4        # seconds sitting at the base before climbing again

# ---- the cat. O outline, W fur, S shade, P ear pink, E eye, K pupil, N nose.
CAT_PX = 1.5      # the cat is drawn finer than the tree, so she reads as a cat
CAT_COLOURS = {"O": "#6e7681", "W": "#ffffff", "S": "#d0d7de", "P": "#ffb3c1",
               "E": "#c3d250", "K": "#24292f", "N": "#f47a96"}

# Seen from behind, hugging the trunk: one front paw reaches up past her head
# while the opposite back leg pushes; the second frame is the mirror image.
_CLIMB = [".OO.............",
          "OWWO.O....O.....",
          "OWWOOPO..OPO....",
          ".OWOOWWOOWWO....",
          ".OWOOWWWWWWO....",
          "..OW.OWWWWO.OWO.",
          "...OOWWWWWWOOWWO",
          "....OWWSSWWO.OO.",
          "....OWWSSWWOOO..",
          "..OOOWWSSWWOWWO.",
          ".OWWOWWWWWWOOO..",
          ".OWO.OWWWWO.....",
          ".OO...OWO.......",
          "......OWO.......",
          ".......OWO......",
          "........OWO.....",
          ".........OO....."]
CLIMB = [_CLIMB, [row[::-1] for row in _CLIMB]]

SIT = [  # facing you, like the photo: pale green-gold eyes, pink nose, tail curled round
    "..O........O..",
    ".OPO......OPO.",
    ".OPWOOOOOOWPO.",
    ".OWWWWWWWWWWO.",
    "OWWEKWWWWKEWWO",
    "OWWEEWWWWEEWWO",
    "OWWWWWNNWWWWWO",
    ".OWWWWOOWWWWO.",
    "..OOWWWWWWOO..",
    "..OWWWWWWWWO..",
    ".OWWWSWWSWWWO.",
    ".OWWWSWWSWWWOO",
    "OWWWWSWWSWWWOW",
    "OWWWWWWWWWWWOW",
    "OWWOWWWWOWWWOO",
    ".OOOOOOOOOOOO.",
]


def _with_paw(art, paw):
    rows = [r + ".." for r in art]
    for (x, y), ch in paw.items():
        rows[y] = rows[y][:x] + ch + rows[y][x + 1:]
    return rows


# Batting the toy: her right paw swipes up, then out.
BAT = [
    _with_paw(SIT, {(13, 0): "O", (14, 0): "O", (12, 1): "O", (13, 1): "W", (14, 1): "W", (15, 1): "O",
                    (12, 2): "O", (13, 2): "W", (14, 2): "O", (12, 3): "O", (13, 3): "W", (14, 3): "O",
                    (13, 4): "O", (13, 5): "O"}),
    _with_paw(SIT, {(13, 5): "O", (14, 5): "O", (15, 5): "O", (13, 6): "W", (14, 6): "W", (15, 6): "O",
                    (13, 7): "O", (14, 7): "O", (15, 7): "O"}),
]
FALL_ART = [  # legs out, eyes wide, tumbling down
    "..O........O..",
    ".OPO......OPO.",
    ".OPWOOOOOOWPO.",
    ".OWWWWWWWWWWO.",
    "OWWKKWWWWKKWWO",
    "OWWKKWWWWKKWWO",
    "OWWWWWNNWWWWWO",
    "WOWWWWOOWWWWOW",
    "WW.OWWWWWWO.WW",
    "...OWWWWWWO...",
    "...OWWSSWWO...",
    "WW.OWWSSWWO.WW",
    "WOOOWWWWWWOOOW",
    "......OWO.....",
    ".......OO.....",
]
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
           "...Q..."]

WOOD = dict(D="#6b4423", M="#8b5a2b", L="#a87240", T="#c98a4b")
ROPE = dict(R="#d8c39a", r="#a68b5b")


def rows_h(art) -> float:
    return len(art) * CAT_PX


def shelf(cx: float, top: float, half: int, cushion: bool = False) -> str:
    """A round wooden shelf seen from the side, centred on the trunk: light top, darker rounded rim."""
    rows = [(half - 4, WOOD["T"]), (half - 1, WOOD["T"]), (half, WOOD["L"]),
            (half, WOOD["M"]), (half - 1, WOOD["M"]), (half - 4, WOOD["D"])]
    out = [f'<rect x="{cx - w:.0f}" y="{top + i * PX:.0f}" width="{2 * w}" height="{PX}" fill="{c}"/>'
           for i, (w, c) in enumerate(rows)]
    # wood grain: a couple of darker flecks on the rim
    out += [f'<rect x="{cx + dx:.0f}" y="{top + 3 * PX:.0f}" width="{PX * 2}" height="{PX}" fill="{WOOD["D"]}"/>'
            for dx in (-half + 4, half - 10)]
    if cushion:  # a soft pad on the top perch
        out.append(f'<rect x="{cx - half + 6:.0f}" y="{top - PX * 2:.0f}" width="{2 * half - 12}" height="{PX * 2}" '
                   f'fill="#e6e1d6"/><rect x="{cx - half + 6:.0f}" y="{top - PX * 2:.0f}" width="{2 * half - 12}" '
                   f'height="1" fill="#ffffff"/>')
    return "".join(out)


def bracket(cx: float, top: float, side: int) -> str:
    """A branch growing out of the trunk up to the shelf's underside, like the photo's tree."""
    out = []
    for i in range(5):
        x = cx + side * (4 + i * PX) - (PX if side < 0 else 0)
        out.append(f'<rect x="{x:.0f}" y="{top + 22 - i * PX * 1.6:.0f}" width="{PX}" height="{PX * 2}" fill="{WOOD["M"]}"/>')
    return "".join(out)


def trunk(cx: float, y0: float, y1: float, ropes: list[tuple[float, float]]) -> str:
    out = [f'<rect x="{cx - 4:.0f}" y="{y0:.0f}" width="8" height="{y1 - y0:.0f}" fill="{WOOD["M"]}"/>',
           f'<rect x="{cx - 4:.0f}" y="{y0:.0f}" width="2" height="{y1 - y0:.0f}" fill="{WOOD["D"]}"/>',
           f'<rect x="{cx + 2:.0f}" y="{y0:.0f}" width="2" height="{y1 - y0:.0f}" fill="{WOOD["L"]}"/>']
    # knots in the grain
    y = y0 + 18
    while y < y1 - 10:
        out.append(f'<rect x="{cx - 2:.0f}" y="{y:.0f}" width="2" height="4" fill="{WOOD["D"]}"/>')
        y += 46
    # sisal rope wraps: a little wider than the trunk, striped
    for a, b in ropes:
        out.append(f'<rect x="{cx - 5:.0f}" y="{a:.0f}" width="10" height="{b - a:.0f}" fill="{ROPE["R"]}"/>')
        yy = a + 1
        while yy < b - 1:
            out.append(f'<rect x="{cx - 5:.0f}" y="{yy:.0f}" width="10" height="1" fill="{ROPE["r"]}"/>')
            yy += 3
    return "".join(out)


def cat_tower(marks, rail_x, rail_top, rail_bot, text_x, right, t) -> list[str]:
    """marks: [(header baseline y, label)] newest first. Returns SVG pieces for the gutter."""
    cx = rail_x
    perch = rail_top                       # top surface of the perch
    base = rail_bot                        # top surface of the base
    shelves = [(y + 2, label) for y, label in marks]           # shelf top under each header row
    sit_h = rows_h(SIT)

    # ---- the cat's timeline: (seconds, x, y of the cat's centre, pose, spline)
    keys = []
    t_now = 0.0
    pos = base - sit_h / 2

    def go(y, seconds, pose, spline="0 0 1 1"):
        nonlocal t_now, pos
        keys.append((t_now, pos, pose, spline))
        t_now += seconds
        pos = y

    lit = {}
    for top, label in reversed(shelves):                     # oldest month first, from the bottom
        below = top + rows_h(CLIMB[0]) / 2 + 8
        go(below, abs(pos - below) / SPEED, "climb")
        go(top - sit_h / 2, HOP, "climb", "0.2 0 0.4 1")
        lit[label] = t_now
        go(top - sit_h / 2, SIT_TIME, "sit")
    below = perch + rows_h(CLIMB[0]) / 2 + 8
    go(below, abs(pos - below) / SPEED, "climb")
    seat = perch - PX * 2 - sit_h / 2       # on the cushion
    go(seat, HOP, "climb", "0.2 0 0.4 1")
    play_at = t_now
    go(seat, 0.4, "sit")
    go(seat, PLAY, "bat")
    land = t_now + FALL
    go(base - sit_h / 2, FALL, "fall", "0.55 0 1 0.7")
    go(base - sit_h / 2, REST, "sit")
    dur = t_now
    keys.append((dur, pos, "sit", ""))
    k = lambda s: f"{s / dur:.4f}"
    loop = f'dur="{dur:.2f}s" repeatCount="indefinite"'

    out = ['<g shape-rendering="crispEdges">']

    # ---- the tree
    ropes = []
    stops = [perch] + [s for s, _ in shelves] + [base]
    for a, b in zip(stops, stops[1:]):
        gap = b - a
        if gap > 60:
            ropes.append((a + gap * 0.35, a + gap * 0.65))
    out.append(trunk(cx, perch - 28, base, ropes))
    # base: a wide plank
    out.append(f'<rect x="{cx - 18:.0f}" y="{base:.0f}" width="36" height="4" fill="{WOOD["L"]}"/>'
               f'<rect x="{cx - 18:.0f}" y="{base + 4:.0f}" width="36" height="2" fill="{WOOD["D"]}"/>')
    # perch, with a branch arching out to hold the toy
    out.append(shelf(cx, perch, 17, cushion=True))
    branch = [(cx + 4 + i * PX, perch - 28 - min(i, 6 - i if i < 6 else 0) * PX) for i in range(12)]
    for x, y in branch:
        out.append(f'<rect x="{x:.0f}" y="{y:.0f}" width="{PX}" height="{PX * 2}" fill="{WOOD["M"]}"/>')
    tip_x, tip_y = branch[-1][0] + 1, branch[-1][1] + 4

    # shelves, one per month; each lights up when the cat sits on it, until she lands again
    for i, (top, label) in enumerate(shelves):
        steps = f'keyTimes="0;{k(lit[label])};{k(land)}" calcMode="discrete" {loop}'
        out.append(bracket(cx, top, -1 if i % 2 else 1))
        out.append(shelf(cx, top, 16))
        out.append(f'<rect x="{cx - 15:.0f}" y="{top:.0f}" width="30" height="{PX * 2}" fill="{t["gold"]}" opacity="0">'
                   f'<animate attributeName="opacity" values="0;1;0" {steps}/></rect>')
    out.append("</g>")

    # month rows and labels light up with their shelf
    for (y, label), (top, _) in zip(marks, shelves):
        steps = f'keyTimes="0;{k(lit[label])};{k(land)}" calcMode="discrete" {loop}'
        out.append(f'<rect x="{text_x - 8}" y="{y - 17}" width="{right - text_x + 8}" height="24" fill="{t["gold"]}" '
                   f'opacity="0"><animate attributeName="opacity" values="0;0.10;0" {steps}/></rect>')
        text = mono(text_x, y, label, 12, t["dim"], extra='font-weight="700"')
        glow = f'<animate attributeName="fill" values="{t["dim"]};{t["gold"]};{t["dim"]}" {steps}/>'
        out.append(text.replace("</text>", glow + "</text>"))

    # ---- the feather toy on a string; swings, and swings hard while she bats it
    feather = pixels(FEATHER, PX, {"Q": t["dim"], "F": t["key"], "G": t["gold"]})
    out.append(f'<g transform="translate({tip_x:.0f},{tip_y:.0f})"><g>'
               f'<line x1="0" y1="0" x2="0" y2="14" stroke="{t["dim"]}"/>'
               f'<g transform="translate(0,26)" shape-rendering="crispEdges">{feather}</g>'
               f'<animateTransform attributeName="transform" type="rotate" values="-8;8;-8" dur="2.2s" repeatCount="indefinite"/>'
               f'<animateTransform attributeName="transform" type="rotate" additive="sum" '
               f'values="0;0;30;-20;26;-12;0;0" keyTimes="0;{k(play_at)};{k(play_at + PLAY * .25)};{k(play_at + PLAY * .45)};'
               f'{k(play_at + PLAY * .65)};{k(play_at + PLAY * .85)};{k(play_at + PLAY + 0.4)};1" {loop}/></g></g>')

    # ---- the cat
    flip = lambda d: f'dur="{d}s" repeatCount="indefinite" calcMode="discrete"'
    two = lambda a, b, d: (f'<g>{a}<animate attributeName="opacity" values="1;0" {flip(d)}/></g>'
                           f'<g opacity="0">{b}<animate attributeName="opacity" values="0;1" {flip(d)}/></g>')
    art = dict(
        climb=two(pixels(CLIMB[0], CAT_PX, CAT_COLOURS), pixels(CLIMB[1], CAT_PX, CAT_COLOURS), 0.36),
        sit=pixels(SIT, CAT_PX, CAT_COLOURS),
        bat=two(pixels(BAT[0], CAT_PX, CAT_COLOURS), pixels(BAT[1], CAT_PX, CAT_COLOURS), 0.3),
        fall=pixels(FALL_ART, CAT_PX, CAT_COLOURS),
    )
    times = ";".join(k(s) for s, *_ in keys[:-1])
    poses = []
    for name, body in art.items():
        vals = ";".join("1" if p == name else "0" for _, _, p, _ in keys[:-1])
        poses.append(f'<g opacity="{1 if keys[0][2] == name else 0}">{body}'
                     f'<animate attributeName="opacity" values="{vals}" keyTimes="{times}" calcMode="discrete" {loop}/></g>')
    values = ";".join(f"{cx:.0f},{y:.1f}" for _, y, _, _ in keys)
    splines = ";".join(s for *_, s in keys[:-1])
    out.append(f'<g transform="translate({cx:.0f},{keys[0][1]:.1f})"><g shape-rendering="crispEdges">{"".join(poses)}</g>'
               f'<animateTransform attributeName="transform" type="translate" calcMode="spline" values="{values}" '
               f'keyTimes="{";".join(k(s) for s, *_ in keys)}" keySplines="{splines}" {loop}/></g>')
    return out
