"""bomber_{dark,light}.svg: the contribution grid as a pixel bomb-maze.

Days with contributions are crates. Stone pillars stand on every other quiet
cell, giving the knight corridors to run through. Goblins hunt the knight by the
shortest path. There are no checkpoints: when the knight dies it is GAME OVER,
the whole stage resets (every crate comes back) and it starts again from the
beginning, a little smarter each time (IQ 1 -> 5), until it clears the stage:

  IQ 1  bombs crates, runs from bombs, only notices goblins right next to it
  IQ 2  keeps 2 cells from goblins, and bombs a goblin that lines up with it
  IQ 3  keeps 3 cells away and avoids dead ends when it picks a hiding spot
  IQ 4  keeps 3 cells away and only bombs where it can still escape goblins
  IQ 5  keeps 4 cells away and goes after goblins that wander into range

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
TICK = 0.12          # seconds per game step (the knight moves one cell per step)
FUSE = 6             # steps before a bomb goes off
FLAME = 3            # steps the blast stays on screen
RANGE = 2            # blast reach in each direction
ENEMIES = 4
ENEMY_EVERY = 2      # goblins move every 2nd step, so a careful knight can outrun them
GAMEOVER = 36        # steps from a death to the full reset (the GAME OVER animation)
READY = 10           # steps everything holds still at the start of each try
SLIME_RESPAWN = 90
VICTORY = 40         # steps "STAGE CLEAR" stays up before the loop restarts
CALM_AFTER = 3       # from this try on, goblins slow down so the knight always wins in the end
MAX_TICKS = 6000
MAX_LOOP = 200.0     # seconds; very long games run a little faster to fit
FEAR = {1: 1, 2: 2, 3: 3, 4: 3, 5: 4}

DIRS = [(1, 0), (0, 1), (-1, 0), (0, -1)]

# ------------------------------------------------------------------ sprites (8x8)
# The knight is drawn at 16x16 (twice the detail of the other sprites) and shown a little
# larger than a cell. It faces where it walks, with two walking frames per direction.
KNIGHT_FRONT = [
    ["......PPPP......",
     ".....PPQQPP.....",
     ".....OOQQOO.....",
     "....OOOOOOOO....",
     "...OOOOOOOOOO...",
     "...OGGGGGGGGO...",
     "...ODDDDDDDDO...",
     "...ODEDDDDEDO..B",
     "...OSSSSSSSSO..B",
     "....OSSSSSSO...B",
     "..SSOOOGGOOOSS.B",
     ".SOOOOOGGOOOOOSH",
     ".S.OOOOGGOOOO.HH",
     "...OOGGGGGGOO...",
     "...FFF....FFF...",
     "..FFFF....FFFF.."],
    ["......PPPP......",
     ".....PPQQPP.....",
     ".....OOQQOO.....",
     "....OOOOOOOO....",
     "...OOOOOOOOOO...",
     "...OGGGGGGGGO...",
     "...ODDDDDDDDO...",
     "...ODEDDDDEDO..B",
     "...OSSSSSSSSO..B",
     "....OSSSSSSO...B",
     "..SSOOOGGOOOSS.B",
     ".SOOOOOGGOOOOOSH",
     ".S.OOOOGGOOOO.HH",
     "...OOGGGGGGOO...",
     "....FFF..FFF....",
     "....FFF..FFF...."],
]
KNIGHT_BACK = [
    ["......PPPP......",
     ".....PPQQPP.....",
     ".....OOQQOO.....",
     "....OOOQQOOO....",
     "...OOOOQQOOOO...",
     "...OGGGGGGGGO...",
     "...OOOOOOOOOO...",
     "B..OSSSSSSSSO...",
     "B..OSSSSSSSSO...",
     "B...OSSSSSSO....",
     "B.SSRRRRRRRRSS..",
     "HSORRRRRRRRRROS.",
     "HH.RRRRRRRRRR.S.",
     "...RRRRRRRRRR...",
     "...FFF....FFF...",
     "..FFFF....FFFF.."],
    ["......PPPP......",
     ".....PPQQPP.....",
     ".....OOQQOO.....",
     "....OOOQQOOO....",
     "...OOOOQQOOOO...",
     "...OGGGGGGGGO...",
     "...OOOOOOOOOO...",
     "B..OSSSSSSSSO...",
     "B..OSSSSSSSSO...",
     "B...OSSSSSSO....",
     "B.SSRRRRRRRRSS..",
     "HSORRRRRRRRRROS.",
     "HH.RRRRRRRRRR.S.",
     "...RRRRRRRRRR...",
     "....FFF..FFF....",
     "....FFF..FFF...."],
]
KNIGHT_RIGHT = [
    ["...PPPP.........",
     "..PPQQPP........",
     "...OOOQQO.......",
     "..OOOOOOOO......",
     ".OOOOOOOOOO.....",
     ".OOOOGGGGGG.....",
     ".OOOODDDDDD.....",
     ".OOOODDDEDD.....",
     ".OOOOSSSSSS.....",
     "..OOSSSSSS......",
     "..RROOOOOO......",
     ".RRROOOOOOHBBBBB",
     ".RRROOGGOOH.....",
     "..RROOOOOO......",
     "...FFF..FFF.....",
     "..FFF....FFF...."],
    ["...PPPP.........",
     "..PPQQPP........",
     "...OOOQQO.......",
     "..OOOOOOOO......",
     ".OOOOOOOOOO.....",
     ".OOOOGGGGGG.....",
     ".OOOODDDDDD.....",
     ".OOOODDDEDD.....",
     ".OOOOSSSSSS.....",
     "..OOSSSSSS......",
     "..RROOOOOO......",
     ".RRROOOOOOHBBBBB",
     ".RRROOGGOOH.....",
     "..RROOOOOO......",
     "....FFFFF.......",
     "....FFFFF......."],
]
KNIGHT_LEFT = [[row[::-1] for row in f] for f in KNIGHT_RIGHT]
KNIGHT_WIN = ["......PPPP....B.",
              ".....PPQQPP...B.",
              ".....OOQQOO...B.",
              "....OOOOOOOO..B.",
              "...OOOOOOOOOO.B.",
              "...OGGGGGGGGOHHH",
              "...ODDDDDDDDO.S.",
              "...ODEDDDDEDO.S.",
              ".S.OSSSSSSSSOS..",
              ".S..OSSSSSSOS...",
              "..SSOOOGGOOOO...",
              "...OOOOGGOOOO...",
              "...OOOOGGOOOO...",
              "...OOGGGGGGOO...",
              "...FFF....FFF...",
              "..FFFF....FFFF.."]
KNIGHT_DEAD = ["................",
               "................",
               "............PP..",
               ".....OOOOOOPQQ..",
               "....OOOOOOOOQ...",
               "...OOOOOOOOOO...",
               "...OGGGGGGGGO...",
               "...OXDXDDXDXO...",
               "...ODXDDDDXDO...",
               "...OXSXSSXSXO...",
               "..SSOSSSSSSOSS..",
               ".SOOOOOGGOOOOOS.",
               ".S.OOOOGGOOOO.S.",
               "...OOGGGGGGOO...",
               "..FFF......FFF..",
               ".FFF........FFF."]
KNIGHT_SIZE = 20     # px on screen (a cell is 16), so the knight stands a little taller than a crate
# The knight's armour is white on the dark theme and black on the light theme.
HERO_COLOURS = {
    "dark": dict(P="#ff7b72", Q="#da3633", R="#b62324", O="#f0f6fc", S="#b1bac4", G="#e3b341",
                 D="#0d1117", E="#79c0ff", F="#6e7681", B="#c9d1d9", H="#e3b341", X="#ff7b72"),
    "light": dict(P="#cf222e", Q="#a40e26", R="#cf222e", O="#1f2328", S="#424a53", G="#9a6700",
                  D="#d0d7de", E="#0969da", F="#57606a", B="#8c959f", H="#9a6700", X="#cf222e"),
}
GOBLIN = [  # 16x16 like the knight: pointy ears, yellow eyes, a grin, a club; two stomping frames
    ["................",
     "................",
     ".....GGGGGG.....",
     "L..GGGGGGGGGG..L",
     "LL.GGGGGGGGGG.LL",
     ".LLGWKGGGGWKGLL.",
     "...GGGGGGGGGG...",
     "....GDTDTDTDG...",
     ".....GGGGGG..N..",
     "....CCCCCCCC.NN.",
     "...GCCCCCCCCGNN.",
     "...GCCCCCCCCGN..",
     "....CCBBBBCC....",
     "....CCCCCCCC....",
     "....GG....GG....",
     "...FFF....FFF..."],
    ["................",
     ".....GGGGGG.....",
     "L..GGGGGGGGGG..L",
     "LL.GGGGGGGGGG.LL",
     ".LLGWKGGGGWKGLL.",
     "...GGGGGGGGGG...",
     "....GDTDTDTDG.N.",
     ".....GGGGGG..NN.",
     "....CCCCCCCC.NN.",
     "...GCCCCCCCCGN..",
     "...GCCCCCCCCG...",
     "....CCCCCCCC....",
     "....CCBBBBCC....",
     "....CCCCCCCC....",
     ".....GG..GG.....",
     ".....FF..FF....."],
]
GOBLIN_SIZE = 18
GOBLIN_PARTS = dict(G="#56d364", L="#2ea043", W="#ffd33d", K="#0d1117", D="#0d1117", T="#ffffff",
                    C="currentColor", B="#6e4b1f", N="#9e6a03", F="#6e4b1f")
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
GOBLIN_COLOURS = ["#a371f7", "#db61a2", "#3fb9c7", "#f0883e"]  # tunics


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


def pixel_art(rows: list[str], colours: dict[str, str]) -> str:
    """16x16 pixel art at 1px per pixel, as merged horizontal runs."""
    out = []
    for y, row in enumerate(rows):
        x = 0
        while x < len(row):
            ch, run = row[x], 1
            while x + run < len(row) and row[x + run] == ch:
                run += 1
            if ch in colours:
                out.append(f'<rect x="{x}" y="{y}" width="{run}" height="1" fill="{colours[ch]}"/>')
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
        dist0, _, _ = self.bfs([self.start], lambda k: True)
        self.spawn = [k for k in floors if dist0.get(k, 99) >= 12 and k[0] >= left - 8] or floors
        self.iq = 1
        self.enemy_every = ENEMY_EVERY
        self.log = log = dict(player=[], enemies=[[] for _ in range(ENEMIES)], bombs=[], explosions=[],
                              deaths=[], kills=0, tries=[])
        self.clear_t = None
        while True:
            self.reset(len(log["tries"]))
            tr = dict(start=len(log["player"]), iq=self.iq, gone={}, died=None, end=None)
            log["tries"].append(tr)
            self.snap()
            for _ in range(READY):
                self.snap()
            while len(log["player"]) < MAX_TICKS:
                t = self.t = len(log["player"])
                self.flames = {k: u for k, u in self.flames.items() if u >= t}
                prev_p, prev_e = self.player["k"], [e["k"] for e in self.enemies]
                self.player_turn()
                if t % self.enemy_every == 0:
                    self.enemy_turn()
                self.explode(tr)
                self.resolve(prev_p, prev_e, tr)
                self.snap()
                if tr["died"] is not None or (self.crates == 0 and not self.bombs):
                    break
            if tr["died"] is None:  # stage clear (or out of time): goblins keep wandering under the banner
                if self.crates == 0:
                    self.clear_t = len(log["player"]) - 1
                    for _ in range(VICTORY):
                        self.t = len(log["player"])
                        self.flames = {}
                        if self.t % self.enemy_every == 0:
                            self.enemy_turn()
                        self.snap()
                tr["end"] = len(log["player"])
                break
            for _ in range(GAMEOVER):  # GAME OVER: the world freezes, then everything resets
                self.snap()
            tr["end"] = len(log["player"])
            for b in self.bombs:  # bombs still ticking when the knight died stay frozen until the reset
                log["bombs"].append((b["k"], b["placed"], tr["end"]))
            log["explosions"] = [(tt, cells, cen, tr["end"] if tt <= tr["died"] < end else end)
                                 for tt, cells, cen, end in log["explosions"]]
            self.iq = min(5, self.iq + 1)
            if len(log["tries"]) + 1 >= CALM_AFTER:
                self.enemy_every = ENEMY_EVERY + 1
        self.ticks = len(log["player"]) - 1
        return self

    def reset(self, try_no):
        """Back to the very start of the stage: every crate, goblins and the knight."""
        self.grid = [col[:] for col in self.initial]
        self.crates = self.total_crates
        self.player = dict(k=self.start, alive=True)
        self.bombs, self.flames = [], {}
        self.enemies = []
        lo = self.spawn[0][0]
        for i in range(ENEMIES):
            seg = [k for k in self.spawn if int((k[0] - lo) * ENEMIES / (self.cols - lo + 1)) == i] or self.spawn
            self.enemies.append(dict(k=self.rand.choice(seg), alive=True, back=0, dir=self.rand.randrange(4),
                                     colour=GOBLIN_COLOURS[i % len(GOBLIN_COLOURS)]))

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
        """Is there a cell outside the blast, reachable before the fuse, that goblins can't reach?"""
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

        # smarter knights fight back: bomb a goblin that lines up with us, if we can get away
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

    def explode(self, tr):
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
                tr["gone"][x] = self.t
            self.flames[x] = self.t + FLAME - 1
        self.log["explosions"].append((self.t, sorted(cells), [b["k"] for b in boom], self.t + FLAME))

    def resolve(self, prev_p, prev_e, tr):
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
            p["alive"] = False
            tr["died"] = self.t
            self.log["deaths"].append((self.t, p["k"], min(5, self.iq + 1)))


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
    hero_cols = HERO_COLOURS[theme]
    ks = KNIGHT_SIZE
    knight = lambda name, rows: (f'<symbol id="{name}" viewBox="0 0 16 16" width="{ks}" height="{ks}">'
                                 f'{pixel_art(rows, hero_cols)}</symbol>')
    defs = []
    for d, frames in dict(down=KNIGHT_FRONT, up=KNIGHT_BACK, left=KNIGHT_LEFT, right=KNIGHT_RIGHT).items():
        defs += [knight(f"k{d}{i}", f) for i, f in enumerate(frames)]
    defs += [knight("kwin", KNIGHT_WIN), knight("herodead", KNIGHT_DEAD)]
    kx, ky = -(ks - CELL) / 2, -(ks - CELL)  # centred on the cell, feet on its bottom edge
    gs = GOBLIN_SIZE
    defs += [f'<symbol id="goblin{i}" viewBox="0 0 16 16" width="{gs}" height="{gs}">{pixel_art(f, GOBLIN_PARTS)}</symbol>'
             for i, f in enumerate(GOBLIN)]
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
    body.append(f'<use href="#kdown0" x="{gx0 - 2:.0f}" y="{hud_y - 15}" width="18" height="18"/>')
    hud = (f"CRATES {g.total_crates} · BOMBS {len(g.log['bombs'])} · DEATHS {len(deaths)} · "
           f"GOBLINS BOMBED {g.log['kills']}")
    body.append(mono(gx0 + 22, hud_y, hud, 10.5, t["text"], extra='font-weight="700"'))
    mx = gx0 + grid_w - 5 * 10
    for i, tr in enumerate(g.log["tries"]):
        body.append(f'<g opacity="0" {vis(f"try{i}", [(tr["start"], tr["end"] if tr["end"] < n else n + 1)])}>'
                    f'{mono(mx - 40, hud_y, f"TRY {i + 1}", 10.5, t["text"], anchor="end", extra='font-weight="700"')}</g>')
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

    # every crate comes back at each reset, so it is shown once per try until it is blown up
    groups = {}
    for c in range(g.cols):
        for r in range(g.rows):
            v = g.initial[c][r]
            if v > 0:
                life = tuple((tr["start"], tr["gone"].get((c, r), tr["end"] if tr["end"] < n else n + 1))
                             for tr in g.log["tries"])
                groups.setdefault(life, []).append(
                    f'<use href="#c{v}" x="{gx(c):.0f}" y="{gy(r)}"><title>{g.dates[(c, r)]:%b %d, %Y}</title></use>')
    for j, (life, items) in enumerate(groups.items()):
        if life == ((0, n + 1),):
            body.append(f'<g>{"".join(items)}</g>')
        else:
            body.append(f'<g {vis(f"k{j}", list(life))}>{"".join(items)}</g>')

    for i, (k, placed, boom) in enumerate(g.log["bombs"]):
        body.append(f'<g opacity="0" {vis(f"b{i}", [(placed, boom)])}><use href="#bomb" x="{gx(k[0]):.0f}" y="{gy(k[1])}"/></g>')
    for i, (tt, cells, centres, end) in enumerate(g.log["explosions"]):
        parts = "".join(f'<use href="#{"core" if k in centres else "fire"}" x="{gx(k[0]):.0f}" y="{gy(k[1])}"/>'
                        for k in cells)
        body.append(f'<g opacity="0" {vis(f"f{i}", [(tt, end)])}>{parts}</g>')

    for i, e in enumerate(g.enemies):
        track = g.log["enemies"][i]
        body.append(f'<g {moves(f"em{i}", track, ENEMY_EVERY)}><g {vis(f"ev{i}", alive_spans(track))}>'
                    f'<g color="{e["colour"]}"><use class="fa" href="#goblin0" x="{-(gs - CELL) / 2}" y="{-(gs - CELL)}"/>'
                    f'<use class="fb" href="#goblin1" x="{-(gs - CELL) / 2}" y="{-(gs - CELL)}"/></g></g></g>')

    # which way the knight faces and whether it is walking, step by step
    ptrack = g.log["player"]
    state, face = [], "down"
    starts = {tr["start"] for tr in g.log["tries"]}
    for i in range(len(ptrack)):
        k, alive = ptrack[i]
        nxt = ptrack[i + 1][0] if i + 1 < len(ptrack) else k
        if i in starts:
            face = "down"
        if g.clear_t is not None and i >= g.clear_t:
            state.append("win" if alive else None)
            continue
        step = (nxt[0] - k[0], nxt[1] - k[1])
        walking = abs(step[0]) + abs(step[1]) == 1 and (i + 1) not in starts
        if walking:
            face = {(1, 0): "right", (-1, 0): "left", (0, 1): "down", (0, -1): "up"}[step]
        state.append((face, walking) if alive else None)
    pose_spans = {}
    for i, st in enumerate(state):
        if st is None:
            continue
        sp = pose_spans.setdefault(st, [])
        if sp and sp[-1][1] == i:
            sp[-1][1] = i + 1
        else:
            sp.append([i, i + 1])
    poses = []
    for j, (st, sp) in enumerate(pose_spans.items()):
        sp = [(a, n + 1 if b >= len(state) else b) for a, b in sp]
        if st == "win":
            inner = f'<g class="cheer"><use href="#kwin" x="{kx}" y="{ky}"/></g>'
        elif st[1]:
            inner = (f'<use class="fa" href="#k{st[0]}0" x="{kx}" y="{ky}"/>'
                     f'<use class="fb" href="#k{st[0]}1" x="{kx}" y="{ky}"/>')
        else:
            inner = f'<use href="#k{st[0]}0" x="{kx}" y="{ky}"/>'
        poses.append(f'<g opacity="0" {vis(f"kp{j}", sp)}>{inner}</g>')
    body.append(f'<g {moves("pm", g.log["player"])}>{"".join(poses)}</g>')

    # GAME OVER: the knight flashes and floats away, the board goes dark, the words type in,
    # then a curtain covers the board while every crate and goblins is put back for the next try.
    cx, cy = gx0 + grid_w / 2, gy0 + g.rows * CELL / 2
    bw, bh = grid_w + 6, g.rows * CELL + 6
    for i, tr in enumerate(g.log["tries"]):
        d, end = tr["died"], tr["end"]
        if d is not None:
            k = next(dk for dt, dk, _ in g.log["deaths"] if dt == d)
            css.append(f"@keyframes dh{i}{{0%,{float(pct(d)) - eps:.4f}%{{opacity:0;transform:translateY(0)}}"
                       f"{pct(d)}%,{pct(d + 8)}%{{opacity:1;transform:translateY(0)}}"
                       f"{pct(d + 16)}%,100%{{opacity:0;transform:translateY(-14px)}}}}")
            body.append(f'<g opacity="0" style="animation:dh{i} {dur}s linear infinite"><g class="blink">'
                        f'<use href="#herodead" x="{gx(k[0]) + kx:.0f}" y="{gy(k[1]) + ky:.0f}"/></g></g>')
            css.append(f"@keyframes sh{i}{{0%,{pct(d + 4)}%{{opacity:0}}{pct(d + 10)}%,{pct(end - 8)}%{{opacity:.78}}"
                       f"{pct(end - 4)}%,{pct(end + 1)}%{{opacity:1}}{pct(end + 4)}%,100%{{opacity:0}}}}")
            body.append(f'<rect x="{gx0 - 3:.0f}" y="{gy0 - 3}" width="{bw}" height="{bh}" fill="{t["panel"]}" '
                        f'opacity="0" style="animation:sh{i} {dur}s linear infinite"/>')
            word, size = "GAME OVER", 26
            x0 = cx - len(word) * size * 0.6 / 2
            for j, ch in enumerate(word):
                if ch == " ":
                    continue
                a0 = d + 11 + j
                css.append(f"@keyframes go{i}_{j}{{0%,{float(pct(a0)) - eps:.4f}%{{opacity:0;transform:translateY(-10px)}}"
                           f"{pct(a0)}%{{opacity:1;transform:translateY(-10px)}}{pct(a0 + 2)}%,{pct(end - 5)}%"
                           f"{{opacity:1;transform:translateY(0)}}{pct(end - 4)}%,100%{{opacity:0;transform:translateY(0)}}}}")
                body.append(f'<g opacity="0" style="animation:go{i}_{j} {dur}s linear infinite">'
                            f'{mono(x0 + j * size * 0.6, cy + 4, ch, size, t["key"], extra='font-weight="700"')}</g>')
            sub = f"IQ {min(5, tr['iq'] + 1)}  ·  NO CHECKPOINTS  ·  TRY AGAIN"
            body.append(f'<g opacity="0" {vis(f"gs{i}", [(d + 23, end - 4)])}><g class="blink2">'
                        f'{mono(cx, cy + 24, sub, 10.5, t["gold"], anchor="middle", extra='font-weight="700"')}</g></g>')
        # READY at the start of every try
        s0 = tr["start"]
        label = "READY!" if i == 0 else f"TRY {i + 1} · READY!"
        rx = cx  # keep the banner off the knight's start cell
        if abs(gx(g.start[0]) + CELL / 2 - cx) < 100:
            rx = gx0 + grid_w * (0.2 if gx(g.start[0]) > cx else 0.8)
        body.append(f'<g opacity="0" {vis(f"rd{i}", [(s0 + (0 if i == 0 else 3), s0 + READY)])}>'
                    f'<rect x="{rx - 70:.0f}" y="{cy - 13:.0f}" width="140" height="24" fill="{t["panel"]}" stroke="{t["gold"]}" stroke-width="2"/>'
                    f'{mono(rx, cy + 4, label, 12, t["gold"], anchor="middle", extra='font-weight="700"')}</g>')

    if g.clear_t is not None:
        body.append(f'<g opacity="0" {vis("win", [(g.clear_t + 4, n + 1)])}>'
                    f'<rect x="{cx - 80:.0f}" y="{cy - 14:.0f}" width="160" height="28" fill="{t["panel"]}" '
                    f'stroke="{t["gold"]}" stroke-width="2"/>'
                    f'{mono(cx, cy + 5, "STAGE CLEAR!", 13, t["gold"], anchor="middle", extra='font-weight="700"')}</g>')

    seen = set()
    for (c, r), d in sorted(g.dates.items()):
        if d.day <= 7 and d.month not in seen and c < g.cols - 2:
            seen.add(d.month)
            body.append(mono(gx(c), gy0 + g.rows * CELL + 18, d.strftime("%b"), 10, t["dim"]))
    body.append(mono(gx0, H - 14, "crate = a day you shipped · goblins hunt the knight · no checkpoints: "
                     "every death is GAME OVER and a full restart, one IQ smarter", 9.5, t["dim"]))

    style = (".fa{animation:fa .36s steps(1) infinite}.fb{animation:fb .36s steps(1) infinite}"
             "@keyframes fa{0%{opacity:1}50%{opacity:0}}@keyframes fb{0%{opacity:0}50%{opacity:1}}"
             ".cheer{animation:ch .3s ease-in-out infinite alternate}@keyframes ch{from{transform:translateY(0)}to{transform:translateY(-3px)}}"
             ".blink{animation:bl .16s steps(1) infinite}@keyframes bl{50%{opacity:.2}}"
             ".blink2{animation:b2 .6s steps(1) infinite}@keyframes b2{50%{opacity:.35}}"
             ".spark{animation:sp .2s steps(1) infinite}@keyframes sp{50%{fill:#ff7b72}}"
             + "".join(css))
    return (svg_open(W, H, f"Bomber contribution grid for {USER}: a pixel knight bombs the crates on every day "
                           "with contributions while goblins hunt it", t)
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
          f"bombs {len(g.log['bombs'])}, tries {len(g.log['tries'])}, deaths {len(g.log['deaths'])} (IQ {g.iq}), goblins bombed {g.log['kills']}, "
          f"cleared={g.clear_t is not None}")


if __name__ == "__main__":
    main()
