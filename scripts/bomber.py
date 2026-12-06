"""bomber_{dark,light}.svg: the contribution grid as a pixel bomb-maze.

Days with contributions are crates. Stone pillars stand on every other quiet
cell, giving the robot corridors to run through. Slimes hunt the robot by the
shortest path. Each time the robot dies it gets smarter (IQ 1 -> 5):

  IQ 1  bombs crates, runs from bombs, only notices slimes right next to it
  IQ 2  keeps 2 cells from slimes, and bombs a slime that lines up with it
  IQ 3  keeps 3 cells away and avoids dead ends when it picks a hiding spot
  IQ 4  keeps 3 cells away and only bombs where it can still escape slimes
  IQ 5  keeps 4 cells away and goes after slimes that wander into range

The whole game is simulated here, then drawn as one looping SVG (CSS keyframes).
"""

import json
import os
import random
from collections import deque
from datetime import date, timedelta

from common import PAD, ROOT, THEMES, USER, W, calendar, heading, mono, streaks, svg_open, tiles

# ------------------------------------------------------------------ settings
CELL = 16            # px per grid cell; sprites are 8x8 pixels at 2px
TICK = 0.16          # seconds per game step (the robot moves one cell per step)
FUSE = 6             # steps before a bomb goes off
FLAME = 3            # steps the blast stays on screen
RANGE = 2            # blast reach in each direction
ENEMIES = 4
ENEMY_EVERY = 2      # slimes move every 2nd step, so a careful robot can outrun them
RESPAWN = 16         # steps the robot is gone after a death
SLIME_RESPAWN = 90
VICTORY = 40         # steps "STAGE CLEAR" stays up before the loop restarts
MAX_TICKS = 3000
MAX_LOOP = 210.0     # seconds; very long games run a little faster to fit
FEAR = {1: 1, 2: 2, 3: 3, 4: 3, 5: 4}

DIRS = [(1, 0), (0, 1), (-1, 0), (0, -1)]

# ------------------------------------------------------------------ sprites (8x8)
HERO = [
    ["......Y.",
     ".....A..",
     ".OOOOOO.",
     "ODDDDDDO",
     "ODEDDEDO",
     "OOOOOOOO",
     ".OOOOOO.",
     ".FF..FF."],
    ["......Y.",
     ".....A..",
     ".OOOOOO.",
     "ODDDDDDO",
     "ODEDDEDO",
     "OOOOOOOO",
     ".OOOOOO.",
     "..FFFF.."],
]
SLIME = [
    ["........",
     "..CCCC..",
     ".CCCCCC.",
     "CWKCCWKC",
     "CCCCCCCC",
     "CCCCCCCC",
     "CCCCCCCC",
     "C.CC.CC."],
    ["........",
     "........",
     "..CCCC..",
     ".CWKCWKC",
     "CCCCCCCC",
     "CCCCCCCC",
     "CCCCCCCC",
     ".CC.CC.C"],
]
BOMB = [".....S..",
        "....U...",
        "..BBBB..",
        ".BHBBBB.",
        ".BHBBBB.",
        ".BBBBBB.",
        "..BBBB..",
        "........"]
CRATE = ["DDDDDDDD",
         "DDLLLLLD",
         "DLDLLLLD",
         "DLLDLLLD",
         "DLLLDLLD",
         "DLLLLDLD",
         "DLLLLLDD",
         "DDDDDDDD"]
PILLAR = ["HHHHHHHG",
          "HMMMMMMG",
          "HMMMMMMG",
          "HMMGMMMG",
          "HMMMMMMG",
          "HMMMMGMG",
          "HMMMMMMG",
          "GGGGGGGG"]
FIRE = ["..YYYY..",
        ".YRRRRY.",
        "YRROORRY",
        "YROOOORY",
        "YROOOORY",
        "YRROORRY",
        ".YRRRRY.",
        "..YYYY.."]
CORE = ["..YYYY..",
        ".YOOOOY.",
        "YOOWWOOY",
        "YOWWWWOY",
        "YOWWWWOY",
        "YOOWWOOY",
        ".YOOOOY.",
        "..YYYY.."]

STONE = {"dark": dict(H="#484f58", M="#30363d", G="#21262d"),
         "light": dict(H="#f6f8fa", M="#d0d7de", G="#afb8c1")}
SLIME_COLOURS = ["#a371f7", "#db61a2", "#3fb9c7", "#56d364"]


def shade(hex_colour: str, f: float) -> str:
    r, g, b = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % (int(r * f), int(g * f), int(b * f))


def sprite(rows: list[str], colours: dict[str, str]) -> str:
    """8x8 pixel art as merged horizontal runs, in a 16x16 box."""
    out = []
    for y, row in enumerate(rows):
        x = 0
        while x < len(row):
            ch = row[x]
            run = 1
            while x + run < len(row) and row[x + run] == ch:
                run += 1
            if ch in colours:
                out.append(f'<rect x="{x * 2}" y="{y * 2}" width="{run * 2}" height="2" fill="{colours[ch]}"/>')
            x += run
    return "".join(out)


# ------------------------------------------------------------------ simulation

class Game:
    def __init__(self, days: list[tuple[date, int]]):
        self.rand = random.Random(1337)
        first_sunday = days[0][0] - timedelta(days=(days[0][0].weekday() + 1) % 7)
        self.cols = (days[-1][0] - first_sunday).days // 7 + 1
        self.rows = 7
        nz = sorted(c for _, c in days if c)
        q = lambda f: nz[min(len(nz) - 1, int(len(nz) * f))] if nz else 1
        level = lambda n: 0 if not n else 1 if n <= q(.25) else 2 if n <= q(.5) else 3 if n <= q(.75) else 4
        # -2 void (outside the calendar), -1 pillar, 0 floor, 1-4 crate
        self.grid = [[-2] * self.rows for _ in range(self.cols)]
        self.dates = {}
        for d, n in days:
            c, r = (d - first_sunday).days // 7, (d.weekday() + 1) % 7
            self.grid[c][r] = level(n)
            self.dates[(c, r)] = d
        for c in range(1, self.cols, 2):
            for r in (1, 3, 5):
                if self.grid[c][r] == 0:
                    self.grid[c][r] = -1
        self.initial = [col[:] for col in self.grid]
        self.crates = sum(v > 0 for col in self.grid for v in col)
        self.total_crates = self.crates

    # --- grid helpers
    def inb(self, c, r):
        return 0 <= c < self.cols and 0 <= r < self.rows

    def nbrs(self, k):
        c, r = k
        for dc, dr in DIRS:
            n = (c + dc, r + dr)
            if self.inb(*n) and self.grid[n[0]][n[1]] >= 0:
                yield n

    def floor(self, k):
        return self.grid[k[0]][k[1]] == 0

    def bfs(self, starts, passable, depth=10 ** 6):
        dist, prev, order = {}, {}, []
        dq = deque()
        for s in starts:
            dist[s] = 0
            order.append(s)
            dq.append(s)
        while dq:
            k = dq.popleft()
            if dist[k] >= depth:
                continue
            for n in self.nbrs(k):
                if n not in dist and passable(n):
                    dist[n] = dist[k] + 1
                    prev[n] = k
                    order.append(n)
                    dq.append(n)
        return dist, prev, order

    @staticmethod
    def first_step(prev, origin, target):
        k = target
        while prev.get(k) != origin:
            k = prev[k]
        return k

    def blast(self, k, rng, bombset):
        out = [k]
        for dc, dr in DIRS:
            for i in range(1, rng + 1):
                n = (k[0] + dc * i, k[1] + dr * i)
                if not self.inb(*n) or self.grid[n[0]][n[1]] < 0:
                    break
                out.append(n)
                if self.grid[n[0]][n[1]] > 0 or n in bombset:
                    break
        return out

    # --- the game
    def run(self):
        crates = [k for k, d in self.dates.items() if self.grid[k[0]][k[1]] > 0]
        left = min(c for c, _ in crates) if crates else 0
        floors = [(c, r) for c in range(self.cols) for r in range(self.rows) if self.grid[c][r] == 0]
        self.start = min(floors, key=lambda k: (abs(k[0] - (left - 2)) + abs(k[1] - 3) * 0.5))
        self.iq = 1
        self.player = dict(k=self.start, alive=True, back=0)
        self.bombs, self.flames = [], {}
        dist0, _, _ = self.bfs([self.start], lambda k: True)
        spawn = [k for k in floors if dist0.get(k, 99) >= 12 and k[0] >= left - 8] or floors
        self.enemies = []
        for i in range(ENEMIES):
            seg = [k for k in spawn if int((k[0] - spawn[0][0]) * ENEMIES / (self.cols - spawn[0][0] + 1)) == i] or spawn
            k = self.rand.choice(seg)
            self.enemies.append(dict(k=k, alive=True, back=0, dir=self.rand.randrange(4),
                                     colour=SLIME_COLOURS[i % len(SLIME_COLOURS)]))
        log = dict(player=[], enemies=[[] for _ in self.enemies], bombs=[], explosions=[], gone={},
                   deaths=[], kills=0)
        self.log = log
        clear_t = None
        self.snap()
        t = 0
        for t in range(1, MAX_TICKS):
            self.t = t
            self.flames = {k: u for k, u in self.flames.items() if u >= t}
            prev_p, prev_e = self.player["k"], [e["k"] for e in self.enemies]
            if clear_t is None:
                self.player_turn()
            if t % ENEMY_EVERY == 0:
                self.enemy_turn()
            self.explode()
            self.resolve(prev_p, prev_e)
            self.snap()
            if clear_t is None and self.crates == 0 and not self.bombs:
                clear_t = t
            if clear_t is not None and t - clear_t >= VICTORY:
                break
        self.ticks, self.clear_t = t, clear_t
        return self

    def snap(self):
        self.log["player"].append((self.player["k"], self.player["alive"]))
        for i, e in enumerate(self.enemies):
            self.log["enemies"][i].append((e["k"], e["alive"]))

    def bombset(self):
        return {b["k"] for b in self.bombs}

    def walkable(self, k, bset):
        return self.floor(k) and k not in bset

    def enemy_dist(self, bset):
        live = [e["k"] for e in self.enemies if e["alive"]]
        if not live:
            return {}
        d, _, _ = self.bfs(live, lambda k: self.walkable(k, bset), depth=8)
        return d

    def escape_ok(self, spot, cells, bset, edist, fear):
        """Is there a cell outside the blast, reachable before the fuse, that slimes can't reach?"""
        blocked = bset | {spot}
        d, _, order = self.bfs([spot], lambda n: self.walkable(n, blocked) and n not in self.flames, depth=FUSE - 1)
        safe = [n for n in order if n not in cells and edist.get(n, 99) > (fear if self.iq >= 4 else 0)]
        if not safe:
            return False
        if self.iq >= 3:  # no dead ends: the hiding spot needs room to keep running
            room = sum(1 for n in order if n not in cells)
            return room >= 3
        return True

    def player_turn(self):
        p = self.player
        if not p["alive"]:
            if self.t >= p["back"]:
                p["alive"], p["k"] = True, self.start
                for e in self.enemies:  # fair restart: slimes near the start get pushed away
                    if e["alive"] and abs(e["k"][0] - self.start[0]) + abs(e["k"][1] - self.start[1]) < 6:
                        e["alive"], e["back"] = False, self.t + 20
            return
        bset = self.bombset()
        fear = FEAR[self.iq]
        danger = set(self.flames)
        for b in self.bombs:
            danger.update(self.blast(b["k"], b["range"], bset))
        edist = self.enemy_dist(bset)
        enemy_cells = {e["k"] for e in self.enemies if e["alive"]}
        threatened = lambda k: edist.get(k, 99) <= fear
        here = p["k"]

        # smarter robots fight back: bomb a slime that lines up with us, if we can get away
        if self.iq >= 2 and here not in bset and len(self.bombs) < 2:
            cells = self.blast(here, RANGE, bset)
            in_line = any(k in enemy_cells for k in cells)
            if self.iq >= 5:
                in_line = in_line or any(edist.get(k, 99) <= 1 for k in cells[1:])
            if in_line and self.escape_ok(here, set(cells), bset, edist, fear):
                self.bombs.append(dict(k=here, placed=self.t, boom=self.t + FUSE, range=RANGE))
                return

        if here in danger or threatened(here):
            passable = lambda k: self.walkable(k, bset) and k not in self.flames and k not in enemy_cells
            dist, prev, order = self.bfs([here], passable, depth=8)

            def score(k):
                s = (-100 if k in danger else 0) + min(edist.get(k, 9), 9) * 3 - dist[k]
                if self.iq >= 3:
                    s += 2 * sum(1 for n in self.nbrs(k) if self.floor(n))
                return s
            best = max(order, key=score)
            if best != here:
                p["k"] = self.first_step(prev, here, best)
            return
        if self.bombs or self.crates == 0:
            return

        def find(passable, rng, need_escape):
            dist, prev, order = self.bfs([here], passable)
            pick, best = None, None
            for k in order:
                cells = self.blast(k, rng, bset)
                hits = sum(1 for x in cells if self.grid[x[0]][x[1]] > 0)
                if not hits or (need_escape and not self.escape_ok(k, set(cells), bset, edist, fear)):
                    continue
                s = hits * 4 - dist[k]
                if best is None or s > best:
                    pick, best = k, s
            return (pick, prev) if pick is not None else None

        safe = lambda k: self.walkable(k, bset) and k not in danger and not threatened(k) and k not in enemy_cells
        loose = lambda k: self.walkable(k, bset) and k not in self.flames and k not in enemy_cells
        spot = find(safe, RANGE, True) or find(safe, 1, True) or find(loose, 1, False)
        if not spot:
            return
        k, prev = spot
        if k == here:
            self.bombs.append(dict(k=here, placed=self.t, boom=self.t + FUSE, range=RANGE))
        else:
            p["k"] = self.first_step(prev, here, k)

    def enemy_turn(self):
        bset = self.bombset()
        p = self.player
        target = None
        if p["alive"]:
            target, _, _ = self.bfs([p["k"]], lambda k: self.walkable(k, bset) and k not in self.flames)
        for e in self.enemies:
            if not e["alive"]:
                if self.t >= e["back"]:
                    d, _, _ = self.bfs([p["k"]], lambda k: True)
                    opts = [(c, r) for c in range(self.cols) for r in range(self.rows)
                            if self.grid[c][r] == 0 and (c, r) not in self.flames and (c, r) not in bset
                            and d.get((c, r), 99) >= 10]
                    if opts:
                        e["k"], e["alive"] = self.rand.choice(opts), True
                continue
            options = [n for n in self.nbrs(e["k"]) if self.walkable(n, bset) and n not in self.flames]
            if not options:
                continue
            if target and e["k"] in target and self.rand.random() < 0.8:  # hunt: step closer
                e["k"] = min(options, key=lambda n: (target.get(n, 999), self.rand.random()))
            else:  # wander
                fwd = (e["k"][0] + DIRS[e["dir"]][0], e["k"][1] + DIRS[e["dir"]][1])
                if fwd not in options or self.rand.random() < 0.3:
                    fwd = self.rand.choice(options)
                    e["dir"] = DIRS.index((fwd[0] - e["k"][0], fwd[1] - e["k"][1]))
                e["k"] = fwd

    def explode(self):
        boom = [b for b in self.bombs if b["boom"] <= self.t]
        if not boom:
            return
        bset = self.bombset()
        cells = set()
        i = 0
        while i < len(boom):
            for x in self.blast(boom[i]["k"], boom[i]["range"], bset):
                cells.add(x)
                chained = next((b for b in self.bombs if b["k"] == x and b not in boom), None)
                if chained:
                    boom.append(chained)
            i += 1
        for b in boom:
            self.bombs.remove(b)
            self.log["bombs"].append((b["k"], b["placed"], self.t))
        for x in cells:
            if self.grid[x[0]][x[1]] > 0:
                self.grid[x[0]][x[1]] = 0
                self.crates -= 1
                self.log["gone"][x] = self.t
            self.flames[x] = self.t + FLAME - 1
        self.log["explosions"].append((self.t, sorted(cells), [b["k"] for b in boom]))

    def resolve(self, prev_p, prev_e):
        for e in self.enemies:
            if e["alive"] and e["k"] in self.flames:
                e["alive"], e["back"] = False, self.t + SLIME_RESPAWN
                self.log["kills"] += 1
        p = self.player
        if not p["alive"]:
            return
        dead = p["k"] in self.flames
        for i, e in enumerate(self.enemies):
            if e["alive"] and (e["k"] == p["k"] or (e["k"] == prev_p and prev_e[i] == p["k"])):
                dead = True
        if dead:
            p["alive"], p["back"] = False, self.t + RESPAWN
            self.iq = min(5, self.iq + 1)
            self.log["deaths"].append((self.t, p["k"], self.iq))


# ------------------------------------------------------------------ drawing

def render(days, g: Game, t: dict, theme: str) -> str:
    n = g.ticks
    tick = min(TICK, MAX_LOOP / n)
    dur = round(n * tick, 2)
    pct = lambda x: f"{max(0, min(100, x / n * 100)):.4f}"
    eps = 0.0005
    css, body = [], []

    cur, longest = streaks(days)
    total = sum(c for _, c in days)
    last = lambda k: sum(c for _, c in days[-k:])

    grid_w = g.cols * CELL
    gx0 = (W - grid_w) / 2
    hud_y = PAD + 34 + 44 + 34
    gy0 = hud_y + 14
    H = int(gy0 + g.rows * CELL + 50)
    gx = lambda c: gx0 + c * CELL
    gy = lambda r: gy0 + r * CELL

    def vis(name, spans):
        """Keyframes that show an element during [a, b) step intervals."""
        pts = [f"0%{{opacity:{1 if any(a <= 0 for a, _ in spans) else 0}}}"]
        for a, b in spans:
            if a > 0:
                pts += [f"{float(pct(a)) - eps:.4f}%{{opacity:0}}", f"{pct(a)}%{{opacity:1}}"]
            if b < n:
                pts += [f"{float(pct(b)) - eps:.4f}%{{opacity:1}}", f"{pct(b)}%{{opacity:0}}"]
        pts.append(f"100%{{opacity:{1 if any(b >= n for _, b in spans) else 0}}}")
        css.append(f"@keyframes {name}{{{''.join(pts)}}}")
        return f'style="animation:{name} {dur}s linear infinite"'

    def moves(name, track, step=1):
        idx = list(range(0, n + 1, step))
        if idx[-1] != n:
            idx.append(n)
        pos = [track[min(i, len(track) - 1)][0] for i in idx]
        out = []
        for i, p in enumerate(pos):
            a = pos[i - 1] if i else None
            b = pos[i + 1] if i + 1 < len(pos) else None
            if a is None or b is None or (p[0] - a[0], p[1] - a[1]) != (b[0] - p[0], b[1] - p[1]):
                out.append(f"{pct(idx[i])}%{{transform:translate({gx(p[0]):.0f}px,{gy(p[1]):.0f}px)}}")
        css.append(f"@keyframes {name}{{{''.join(out)}}}")
        return f'style="animation:{name} {dur}s linear infinite"'

    def alive_spans(track):
        spans, s = [], None
        for i, (_, alive) in enumerate(track):
            if alive and s is None:
                s = i
            if not alive and s is not None:
                spans.append((s, i))
                s = None
        if s is not None:
            spans.append((s, n + 1))
        return spans

    stone = STONE[theme]
    dark = theme == "dark"
    crate_cols = [None] + [dict(L=t["levels"][l], D=shade(t["levels"][l], 0.62 if dark else 0.78)) for l in (1, 2, 3, 4)]
    fire_cols = dict(Y=t["gold"], R=t["key"], O="#ffa657", W="#fff7d6")
    defs = [f'<symbol id="hero{i}" viewBox="0 0 16 16" width="16" height="16">'
            f'{sprite(f, dict(Y="#ffd33d", A="#8b949e", O="#f0883e", D="#0d1117", E="#79c0ff", F="#9e4a12"))}</symbol>'
            for i, f in enumerate(HERO)]
    defs += [f'<symbol id="slime{i}" viewBox="0 0 16 16" width="16" height="16">'
             f'{sprite(f, dict(C="currentColor", W="#ffffff", K="#0d1117"))}</symbol>' for i, f in enumerate(SLIME)]
    defs.append(f'<symbol id="bomb" viewBox="0 0 16 16" width="16" height="16">'
                f'{sprite(BOMB, dict(B="#2d333b", H="#8b949e", U="#d29922"))}'
                f'<rect class="spark" x="10" y="0" width="2" height="2" fill="#ffd33d"/></symbol>')
    defs += [f'<symbol id="c{l}" viewBox="0 0 16 16" width="16" height="16">{sprite(CRATE, crate_cols[l])}</symbol>'
             for l in (1, 2, 3, 4)]
    defs.append(f'<symbol id="wall" viewBox="0 0 16 16" width="16" height="16">{sprite(PILLAR, stone)}</symbol>')
    defs.append(f'<symbol id="fire" viewBox="0 0 16 16" width="16" height="16">{sprite(FIRE, fire_cols)}</symbol>')
    defs.append(f'<symbol id="core" viewBox="0 0 16 16" width="16" height="16">{sprite(CORE, fire_cols)}</symbol>')

    stage = 1 + total // 365
    body.append(heading(PAD, PAD + 12, "BOMBER", f"stage {stage} · last 12 months · {total:,} contributions", W - PAD, t))
    body.append(tiles(PAD, PAD + 34, W - 2 * PAD, [
        (days[-1][1], "Today"), (days[-2][1], "Yesterday"), (last(7), "Last 7 days"),
        (last(30), "Last 30 days"), (f"{cur}d", "Current streak"), (f"{longest}d", "Longest streak"),
    ], t))

    # HUD: counts + an IQ meter that fills up at each death
    deaths = g.log["deaths"]
    body.append(f'<use href="#hero0" x="{gx0:.0f}" y="{hud_y - 13}"/>')
    hud = (f"CRATES {g.total_crates} · BOMBS {len(g.log['bombs'])} · DEATHS {len(deaths)} · "
           f"SLIMES BOMBED {g.log['kills']}")
    body.append(mono(gx0 + 22, hud_y, hud, 10.5, t["text"], extra='font-weight="700"'))
    mx = gx0 + grid_w - 5 * 10
    body.append(mono(mx - 8, hud_y, "IQ", 10.5, t["gold"], anchor="end", extra='font-weight="700"'))
    level_at = [0] + [d[0] for d in deaths]
    for i in range(5):
        body.append(f'<rect x="{mx + i * 10:.0f}" y="{hud_y - 9}" width="8" height="8" fill="{t["levels"][0]}"/>')
        if i < len(level_at):
            body.append(f'<rect x="{mx + i * 10:.0f}" y="{hud_y - 9}" width="8" height="8" fill="{t["gold"]}" '
                        f'{vis(f"iq{i}", [(level_at[i], n + 1)])}/>')

    # board
    body.append(f'<rect x="{gx0 - 3:.0f}" y="{gy0 - 3}" width="{grid_w + 6}" height="{g.rows * CELL + 6}" '
                f'fill="none" stroke="{t["line"]}" stroke-width="2"/>')
    for c in range(g.cols):
        for r in range(g.rows):
            v = g.initial[c][r]
            if v == -2:
                continue
            body.append(f'<rect x="{gx(c) + 1:.0f}" y="{gy(r) + 1}" width="{CELL - 2}" height="{CELL - 2}" '
                        f'fill="{t["levels"][0]}"/>')
            if v == -1:
                body.append(f'<use href="#wall" x="{gx(c):.0f}" y="{gy(r)}"/>')

    groups = {}
    for c in range(g.cols):
        for r in range(g.rows):
            v = g.initial[c][r]
            if v > 0:
                groups.setdefault(g.log["gone"].get((c, r), "keep"), []).append(
                    f'<use href="#c{v}" x="{gx(c):.0f}" y="{gy(r)}"><title>{g.dates[(c, r)]:%b %d, %Y}</title></use>')
    for key, items in groups.items():
        if key == "keep":
            body.append(f'<g>{"".join(items)}</g>')
        else:
            body.append(f'<g {vis(f"k{key}", [(0, key)])}>{"".join(items)}</g>')

    for i, (k, placed, boom) in enumerate(g.log["bombs"]):
        body.append(f'<g opacity="0" {vis(f"b{i}", [(placed, boom)])}><use href="#bomb" x="{gx(k[0]):.0f}" y="{gy(k[1])}"/></g>')
    for i, (tt, cells, centres) in enumerate(g.log["explosions"]):
        parts = "".join(f'<use href="#{"core" if k in centres else "fire"}" x="{gx(k[0]):.0f}" y="{gy(k[1])}"/>'
                        for k in cells)
        body.append(f'<g opacity="0" {vis(f"f{i}", [(tt, tt + FLAME)])}>{parts}</g>')

    for i, e in enumerate(g.enemies):
        track = g.log["enemies"][i]
        body.append(f'<g {moves(f"em{i}", track, ENEMY_EVERY)}><g {vis(f"ev{i}", alive_spans(track))}>'
                    f'<g color="{e["colour"]}"><use class="fa" href="#slime0"/><use class="fb" href="#slime1"/></g></g></g>')

    body.append(f'<g {moves("pm", g.log["player"])}><g {vis("pv", alive_spans(g.log["player"]))}>'
                f'<use class="fa" href="#hero0"/><use class="fb" href="#hero1"/></g></g>')

    # "IQ +1" pops up where the robot died
    for i, (tt, k, iq) in enumerate(deaths):
        x, y = gx(k[0]) + CELL / 2, gy(k[1]) - 2
        body.append(f'<g opacity="0" {vis(f"d{i}", [(tt, tt + 14)])}>'
                    f'<rect x="{x - 24:.0f}" y="{y - 11:.0f}" width="48" height="13" fill="{t["panel"]}" stroke="{t["gold"]}"/>'
                    f'{mono(x, y - 1, f"IQ {iq}!", 9.5, t["gold"], anchor="middle", extra='font-weight="700"')}</g>')

    if g.clear_t is not None:
        cx, cy = gx0 + grid_w / 2, gy0 + g.rows * CELL / 2
        body.append(f'<g opacity="0" {vis("win", [(g.clear_t + 4, n + 1)])}>'
                    f'<rect x="{cx - 80:.0f}" y="{cy - 14:.0f}" width="160" height="28" fill="{t["panel"]}" '
                    f'stroke="{t["gold"]}" stroke-width="2"/>'
                    f'{mono(cx, cy + 5, "STAGE CLEAR!", 13, t["gold"], anchor="middle", extra='font-weight="700"')}</g>')

    seen = set()
    for (c, r), d in sorted(g.dates.items()):
        if d.day <= 7 and d.month not in seen and c < g.cols - 2:
            seen.add(d.month)
            body.append(mono(gx(c), gy0 + g.rows * CELL + 18, d.strftime("%b"), 10, t["dim"]))
    body.append(mono(gx0, H - 14, "crate = a day you shipped · pillars give the robot room to run · "
                     "slimes hunt it, and every death raises its IQ", 9.5, t["dim"]))

    style = (".fa{animation:fa .36s steps(1) infinite}.fb{animation:fb .36s steps(1) infinite}"
             "@keyframes fa{0%{opacity:1}50%{opacity:0}}@keyframes fb{0%{opacity:0}50%{opacity:1}}"
             ".spark{animation:sp .2s steps(1) infinite}@keyframes sp{50%{fill:#ff7b72}}"
             + "".join(css))
    return (svg_open(W, H, f"Bomber contribution grid for {USER}: a pixel robot bombs the crates on every day "
                           "with contributions while slimes hunt it", t)
            + f'<style>{style}</style><defs>{"".join(defs)}</defs>'
            + f'<g shape-rendering="crispEdges">{"".join(body)}</g></svg>')


def load_days():
    path = os.environ.get("BOMBER_INPUT")
    if path:
        return [(date.fromisoformat(d), n) for d, n in json.load(open(path))]
    return calendar()


def main() -> None:
    days = load_days()
    g = Game(days).run()
    for theme, t in THEMES.items():
        (ROOT / f"bomber_{theme}.svg").write_text(render(days, g, t, theme), encoding="utf-8")
    secs = g.ticks * min(TICK, MAX_LOOP / g.ticks)
    print(f"wrote bomber_dark.svg / bomber_light.svg: {g.ticks} steps ({secs:.0f}s), crates {g.total_crates}, "
          f"bombs {len(g.log['bombs'])}, deaths {len(g.log['deaths'])} (IQ {g.iq}), slimes bombed {g.log['kills']}, "
          f"cleared={g.clear_t is not None}")


if __name__ == "__main__":
    main()
