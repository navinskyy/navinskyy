#!/usr/bin/env node
// Bomber contribution graph — turns a GitHub contribution calendar into an
// animated SVG where your contribution squares are crates that get blown up.
//
// Usage:
//   GITHUB_TOKEN=... node generate.mjs --user <login> --out dist/bomber-contribution.svg
//   node generate.mjs --sample --out preview.svg        (offline demo data)
//   node generate.mjs --input calendar.json --out x.svg (weeks JSON from the GraphQL API)

import fs from 'node:fs';
import path from 'node:path';

// ---------------------------------------------------------------- settings
const CELL = 13;          // px per grid cell
const PAD = 16;           // outer padding
let TICK = 0.085;         // seconds per game tick (sped up for very busy graphs)
const FUSE = 5;           // ticks before a bomb explodes
const FLAME = 2;          // ticks the flames stay on screen
const RANGE = 2;          // blast reach in each direction
const ENEMIES = 4;
const VICTORY = 30;       // ticks to show "STAGE CLEAR" before looping
const MAX_TICKS = 5000;

const COLORS = {
  bg: '#0d1117', border: '#30363d', text: '#e6edf3', muted: '#8b949e', dim: '#6e7681',
  floor: '#161b22', frame: '#388bfd',
  crate: ['#0e4429', '#006d32', '#26a641', '#39d353'],
  crateDark: ['#072d1b', '#004a22', '#1a7a30', '#25a03c'],
  enemy: ['#a371f7', '#db61a2', '#56d4dd', '#ff7b72'],
};

// ---------------------------------------------------------------- args
const args = {};
for (let i = 2; i < process.argv.length; i++) {
  const a = process.argv[i];
  if (a.startsWith('--')) {
    const k = a.slice(2);
    const v = process.argv[i + 1] && !process.argv[i + 1].startsWith('--') ? process.argv[++i] : true;
    args[k] = v;
  }
}
const OUT = args.out || 'dist/bomber-contribution.svg';

// ---------------------------------------------------------------- data
const LEVEL = { NONE: 0, FIRST_QUARTILE: 1, SECOND_QUARTILE: 2, THIRD_QUARTILE: 3, FOURTH_QUARTILE: 4 };

async function fetchWeeks(login, token) {
  const query = `query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
    weeks{contributionDays{date contributionCount contributionLevel weekday}}}}}}`;
  const res = await fetch('https://api.github.com/graphql', {
    method: 'POST',
    headers: { Authorization: `bearer ${token}`, 'Content-Type': 'application/json', 'User-Agent': 'bomber-contribution' },
    body: JSON.stringify({ query, variables: { login } }),
  });
  if (!res.ok) throw new Error(`GitHub API ${res.status}: ${await res.text()}`);
  const json = await res.json();
  if (json.errors) throw new Error(JSON.stringify(json.errors));
  return normalize(json.data.user.contributionsCollection.contributionCalendar.weeks);
}

function normalize(weeks) {
  return weeks.map(w => (w.contributionDays || w).map(d => ({
    date: d.date,
    count: d.contributionCount ?? d.count ?? 0,
    level: typeof d.contributionLevel === 'string' ? LEVEL[d.contributionLevel] : (d.level ?? 0),
    weekday: d.weekday ?? new Date(d.date + 'T00:00:00Z').getUTCDay(),
  })));
}

function rng(seed) { // mulberry32
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6D2B79F5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function sampleWeeks() {
  const r = rng(708);
  const today = new Date(Date.UTC(2026, 11, 6));
  const start = new Date(today); start.setUTCDate(start.getUTCDate() - 364 - today.getUTCDay());
  const pByMonth = [0.08, 0.06, 0.1, 0.15, 0.12, 0.1, 0.12, 0.18, 0.45, 0.8, 0.85, 0.9];
  const days = [];
  for (let d = new Date(start); d <= today; d.setUTCDate(d.getUTCDate() + 1)) {
    const m = d.getUTCMonth();
    const active = r() < pByMonth[m];
    const count = active ? 1 + Math.floor(r() * r() * (m >= 8 ? 18 : 6)) : 0;
    days.push({ date: d.toISOString().slice(0, 10), count, weekday: d.getUTCDay() });
  }
  const nz = days.filter(d => d.count).map(d => d.count).sort((a, b) => a - b);
  const q = f => nz[Math.floor(nz.length * f)] || 1;
  for (const d of days) d.level = !d.count ? 0 : d.count <= q(0.25) ? 1 : d.count <= q(0.5) ? 2 : d.count <= q(0.75) ? 3 : 4;
  const weeks = [];
  for (const d of days) { if (d.weekday === 0 || !weeks.length) weeks.push([]); weeks[weeks.length - 1].push(d); }
  return weeks;
}

// ---------------------------------------------------------------- stats
function computeStats(weeks) {
  const days = weeks.flat();
  const byDate = new Map(days.map(d => [d.date, d.count]));
  const last = days[days.length - 1];
  const T = new Date(last.date + 'T00:00:00Z');
  const iso = d => d.toISOString().slice(0, 10);
  const shift = n => { const d = new Date(T); d.setUTCDate(d.getUTCDate() + n); return iso(d); };
  const sumFrom = from => days.filter(d => d.date >= from).reduce((s, d) => s + d.count, 0);
  const ym = last.date.slice(0, 7);
  const pm = new Date(Date.UTC(T.getUTCFullYear(), T.getUTCMonth() - 1, 1));
  const prevYm = iso(pm).slice(0, 7);
  const threeMonths = new Date(Date.UTC(T.getUTCFullYear(), T.getUTCMonth() - 3, T.getUTCDate()));
  let streak = 0;
  let i = (byDate.get(last.date) || 0) > 0 ? 0 : -1;
  while ((byDate.get(shift(i)) || 0) > 0) { streak++; i--; }
  return [
    ['Today', last.count],
    ['Yesterday', byDate.get(shift(-1)) || 0],
    ['This Week', sumFrom(shift(-T.getUTCDay()))],
    ['Last 7 Days', sumFrom(shift(-6))],
    ['Current Streak', `${streak}d`],
    ['This Month', days.filter(d => d.date.startsWith(ym)).reduce((s, d) => s + d.count, 0)],
    ['Last Month', days.filter(d => d.date.startsWith(prevYm)).reduce((s, d) => s + d.count, 0)],
    ['Last 30 Days', sumFrom(shift(-29))],
    ['Last 3 Months', days.filter(d => d.date > iso(threeMonths)).reduce((s, d) => s + d.count, 0)],
    ['Last Year', days.reduce((s, d) => s + d.count, 0)],
  ];
}

// ---------------------------------------------------------------- game
const DIRS = [[1, 0], [0, 1], [-1, 0], [0, -1]];

function simulate(weeks) {
  const COLS = weeks.length, ROWS = 7;
  const rand = rng(1337);
  const grid = Array.from({ length: COLS }, () => Array(ROWS).fill(-1)); // -1 wall, 0 floor, 1-4 crate
  weeks.forEach((w, c) => w.forEach(d => { grid[c][d.weekday] = d.count > 0 ? Math.max(1, d.level || 1) : 0; }));
  const K = (c, r) => c * ROWS + r;
  const C = k => [Math.floor(k / ROWS), k % ROWS];
  const inb = (c, r) => c >= 0 && c < COLS && r >= 0 && r < ROWS;
  const nbrs = k => { const [c, r] = C(k); return DIRS.map(([dc, dr]) => [c + dc, r + dr]).filter(([x, y]) => inb(x, y) && grid[x][y] >= 0).map(([x, y]) => K(x, y)); };

  // --- choose a start cell: leftmost cell of the biggest empty area
  const seen = new Set(); let best = null;
  for (let c = 0; c < COLS; c++) for (let r = 0; r < ROWS; r++) {
    if (grid[c][r] !== 0 || seen.has(K(c, r))) continue;
    const comp = [K(c, r)]; seen.add(K(c, r));
    for (let i = 0; i < comp.length; i++) for (const n of nbrs(comp[i])) {
      const [x, y] = C(n); if (grid[x][y] === 0 && !seen.has(n)) { seen.add(n); comp.push(n); }
    }
    if (!best || comp.length > best.length) best = comp;
  }
  const precleared = new Set();
  const clear = k => { const [c, r] = C(k); if (grid[c][r] > 0) { grid[c][r] = 0; precleared.add(k); } };
  let start = best ? best[0] : K(0, 3);
  clear(start);
  if (!best || best.length < 3) { for (const n of nbrs(start)) clear(n); }
  const initial = grid.map(col => col.slice());
  let crates = 0; for (const col of grid) for (const v of col) if (v > 0) crates++;
  const totalCrates = crates;

  // --- entities
  const player = { k: start, alive: true, respawnAt: 0 };
  const bombs = []; // {k, explodeT, range, placeT}
  const flames = new Map(); // k -> until tick
  const bombAt = () => new Set(bombs.map(b => b.k));
  const walkable = (k, bset) => { const [c, r] = C(k); return grid[c][r] === 0 && !bset.has(k); };

  // enemies start far from the player, spread across the board
  const distFromStart = bfs(start, k => { const [c, r] = C(k); return grid[c][r] >= 0; }).dist;
  const floor = [];
  for (let c = 0; c < COLS; c++) for (let r = 0; r < ROWS; r++) if (grid[c][r] === 0 && (distFromStart.get(K(c, r)) ?? 99) >= 10) floor.push(K(c, r));
  const enemies = [];
  for (let i = 0; i < ENEMIES && floor.length; i++) {
    const seg = floor.filter(k => Math.floor(C(k)[0] / (COLS / ENEMIES)) === i);
    const pool = seg.length ? seg : floor;
    const k = pool[Math.floor(rand() * pool.length)];
    enemies.push({ k, dir: Math.floor(rand() * 4), alive: true, respawnAt: 0, color: COLORS.enemy[i % COLORS.enemy.length] });
  }

  function bfs(from, pass, maxDepth = Infinity) {
    const dist = new Map([[from, 0]]), prev = new Map(), order = [from];
    for (let i = 0; i < order.length; i++) {
      const k = order[i], d = dist.get(k);
      if (d >= maxDepth) continue;
      for (const n of nbrs(k)) if (!dist.has(n) && pass(n)) { dist.set(n, d + 1); prev.set(n, k); order.push(n); }
    }
    return { dist, prev, order };
  }
  const firstStep = (prev, from, to) => { let k = to; while (prev.get(k) !== from) k = prev.get(k); return k; };

  function blast(k, range, bset) {
    const out = [k]; const [bc, br] = C(k);
    for (const [dc, dr] of DIRS) for (let i = 1; i <= range; i++) {
      const c = bc + dc * i, r = br + dr * i;
      if (!inb(c, r) || grid[c][r] < 0) break;
      out.push(K(c, r));
      if (grid[c][r] > 0 || bset.has(K(c, r))) break;
    }
    return out;
  }

  // --- logs for rendering
  const log = { player: [], enemies: enemies.map(() => []), bombs: [], explosions: [], crateGone: new Map(), deaths: 0, kills: 0 };
  let t = 0, clearT = null;

  function findSpot(pass, range, needEscape, hazard) {
    const { dist, prev, order } = bfs(player.k, pass);
    const bset = bombAt();
    let pick = null, score = -Infinity;
    for (const k of order) {
      const cells = blast(k, range, bset);
      const hits = cells.filter(x => { const [c, r] = C(x); return grid[c][r] > 0; }).length;
      if (!hits) continue;
      if (needEscape) {
        const bl = new Set(cells);
        const esc = bfs(k, n => walkable(n, bset) && !flames.has(n), FUSE - 1);
        if (!esc.order.some(n => !bl.has(n) && !hazard(n))) continue;
      }
      const s = hits * 4 - dist.get(k);
      if (s > score) { score = s; pick = k; }
    }
    return pick == null ? null : { k: pick, prev, range };
  }

  function playerTurn() {
    if (!player.alive) {
      if (t >= player.respawnAt) { player.alive = true; player.k = start; }
      return;
    }
    const bset = bombAt();
    const danger = new Set();
    for (const b of bombs) for (const x of blast(b.k, b.range, bset)) danger.add(x);
    for (const k of flames.keys()) danger.add(k);
    const eCells = new Set(enemies.filter(e => e.alive).map(e => e.k));
    const eNear = new Set([...eCells].flatMap(k => nbrs(k)));
    const hazard = k => danger.has(k) || eCells.has(k) || eNear.has(k);
    const pass = k => walkable(k, bset) && !flames.has(k) && !eCells.has(k);

    if (hazard(player.k)) { // run!
      const { prev, order } = bfs(player.k, pass);
      const safe = order.find(k => !hazard(k));
      if (safe != null && safe !== player.k) player.k = firstStep(prev, player.k, safe);
      return;
    }
    if (bombs.length || crates === 0) return; // wait for the boom
    const passSafe = k => pass(k) && !hazard(k);
    const spot = findSpot(passSafe, RANGE, true, hazard) || findSpot(passSafe, 1, true, hazard) || findSpot(pass, 1, false, hazard);
    if (!spot) return;
    if (spot.k === player.k) {
      bombs.push({ k: player.k, placeT: t, explodeT: t + FUSE, range: spot.range ?? RANGE });
    } else {
      player.k = firstStep(spot.prev, player.k, spot.k);
    }
  }

  function enemyTurn() {
    if (t % 2) return;
    const bset = bombAt();
    for (const e of enemies) {
      if (!e.alive) {
        if (t >= e.respawnAt) {
          const d = bfs(player.k, k => { const [c, r] = C(k); return grid[c][r] >= 0; }).dist;
          const opts = [];
          for (let c = 0; c < COLS; c++) for (let r = 0; r < ROWS; r++) {
            const k = K(c, r); if (grid[c][r] === 0 && !flames.has(k) && !bset.has(k) && (d.get(k) ?? 99) >= 8) opts.push(k);
          }
          if (opts.length) { e.k = opts[Math.floor(rand() * opts.length)]; e.alive = true; }
        }
        continue;
      }
      const [c, r] = C(e.k);
      const options = [0, 1, 2, 3].filter(d => {
        const x = c + DIRS[d][0], y = r + DIRS[d][1];
        return inb(x, y) && walkable(K(x, y), bset);
      });
      if (!options.length) continue;
      const fwd = options.includes(e.dir);
      const notBack = options.filter(d => d !== (e.dir + 2) % 4);
      if (!(fwd && rand() < 0.65)) e.dir = (notBack.length ? notBack : options)[Math.floor(rand() * (notBack.length || options.length))];
      if (options.includes(e.dir)) e.k = K(c + DIRS[e.dir][0], r + DIRS[e.dir][1]);
    }
  }

  function explode() {
    let boom = bombs.filter(b => b.explodeT <= t);
    if (!boom.length) return;
    const bset = bombAt(); const cells = new Set();
    for (let i = 0; i < boom.length; i++) {
      for (const x of blast(boom[i].k, boom[i].range, bset)) {
        cells.add(x);
        const chained = bombs.find(b => b.k === x && !boom.includes(b));
        if (chained) boom.push(chained);
      }
    }
    for (const b of boom) { bombs.splice(bombs.indexOf(b), 1); log.bombs.push({ k: b.k, placeT: b.placeT, explodeT: t }); }
    for (const x of cells) {
      const [c, r] = C(x);
      if (grid[c][r] > 0) { grid[c][r] = 0; crates--; log.crateGone.set(x, t); }
      flames.set(x, t + FLAME - 1);
    }
    log.explosions.push({ t, cells: [...cells], centers: boom.map(b => b.k) });
  }

  function resolve(prevPlayer, prevEnemies) {
    for (const e of enemies) if (e.alive && flames.has(e.k)) { e.alive = false; e.respawnAt = t + 70; log.kills++; }
    if (!player.alive) return;
    let dead = flames.has(player.k);
    enemies.forEach((e, i) => {
      if (!e.alive) return;
      if (e.k === player.k || (e.k === prevPlayer && prevEnemies[i] === player.k)) dead = true;
    });
    if (dead) { player.alive = false; player.respawnAt = t + 14; log.deaths++; }
  }

  const snap = () => {
    log.player.push({ k: player.k, alive: player.alive });
    enemies.forEach((e, i) => log.enemies[i].push({ k: e.k, alive: e.alive }));
  };

  snap();
  for (t = 1; t < MAX_TICKS; t++) {
    for (const [k, until] of flames) if (until < t) flames.delete(k);
    const prevPlayer = player.k, prevEnemies = enemies.map(e => e.k);
    if (clearT == null) playerTurn();
    enemyTurn();
    explode();
    resolve(prevPlayer, prevEnemies);
    snap();
    if (clearT == null && crates === 0 && !bombs.length) clearT = t;
    if (clearT != null && t - clearT >= VICTORY) break;
  }

  return { COLS, ROWS, K, C, initial, precleared, log, ticks: t, clearT, totalCrates, enemies };
}

// ---------------------------------------------------------------- render
function render(weeks, stats, sim, meta) {
  const { COLS, ROWS, C, initial, log, ticks } = sim;
  const N = ticks;
  const DUR = +(N * TICK).toFixed(2);
  const pct = t => +((t / N) * 100).toFixed(4);
  const EPS = 0.001;
  const W = PAD * 2 + COLS * CELL;
  const statsH = 2 * 42;
  const gridY = PAD + statsH + 30;
  const gridH = ROWS * CELL;
  const H = gridY + gridH + 34;
  const gx = c => PAD + c * CELL, gy = r => gridY + r * CELL;
  const css = [];
  const body = [];

  // ---- visibility keyframes helper: on = array of [fromTick, toTick) intervals
  const visKF = (name, on, fade = 0) => {
    const pts = [];
    let state = 0;
    const push = (p, v) => pts.push(`${Math.max(0, Math.min(100, p)).toFixed(4)}%{opacity:${v}}`);
    push(0, on.some(([a]) => a <= 0) ? 1 : 0);
    for (const [a, b] of on) {
      if (a > 0) { push(pct(a) - EPS, 0); push(pct(a), 1); }
      if (b < N) { push(pct(b) - (fade ? pct(fade) : EPS), 1); push(pct(b), 0); }
    }
    push(100, on.some(([, b]) => b >= N) ? 1 : 0);
    css.push(`@keyframes ${name}{${pts.join('')}}`);
    void state;
  };

  // ---- stats header
  const colW = (W - PAD * 2) / 5;
  stats.forEach(([label, value], i) => {
    const x = PAD + (i % 5) * colW, y = PAD + Math.floor(i / 5) * 42;
    for (let a = 0; a < 2; a++) for (let b = 0; b < 8; b++)
      body.push(`<rect x="${x + a * 3}" y="${y + 2 + b * 4}" width="2" height="2.4" fill="${COLORS.dim}" opacity="${0.55 + 0.45 * ((b + a) % 2)}"/>`);
    body.push(`<text x="${x + 12}" y="${y + 20}" class="num">${value}</text>`);
    body.push(`<text x="${x + 12}" y="${y + 34}" class="lbl">${label}</text>`);
  });

  // ---- game header
  const hy = gridY - 10;
  body.push(`<use href="#hero" x="${PAD - 1}" y="${hy - 10}"/>`);
  body.push(`<text x="${PAD + 16}" y="${hy}" class="hud">CRATES ${sim.totalCrates} · BOMBS ${log.bombs.length} · DEATHS ${log.deaths} · SLIMES ${log.kills}</text>`);
  body.push(`<text x="${W - PAD}" y="${hy}" class="hud" text-anchor="end" fill="#3fb950">STAGE ${meta.stage}</text>`);

  // ---- board
  body.push(`<rect x="${PAD - 3}" y="${gridY - 3}" width="${COLS * CELL + 6}" height="${gridH + 6}" rx="4" fill="none" stroke="${COLORS.frame}" stroke-opacity=".7"/>`);
  for (let c = 0; c < COLS; c++) for (let r = 0; r < ROWS; r++)
    if (initial[c][r] >= 0) body.push(`<rect x="${gx(c) + 1}" y="${gy(r) + 1}" width="${CELL - 2}" height="${CELL - 2}" rx="2" fill="${COLORS.floor}"/>`);

  // crates, grouped by the tick they are destroyed
  const groups = new Map();
  for (let c = 0; c < COLS; c++) for (let r = 0; r < ROWS; r++) {
    const lv = initial[c][r]; if (lv <= 0) continue;
    const gone = log.crateGone.get(sim.K(c, r));
    const key = gone ?? 'keep';
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(`<use href="#c${lv}" x="${gx(c)}" y="${gy(r)}"/>`);
  }
  for (const [key, items] of groups) {
    if (key === 'keep') { body.push(`<g>${items.join('')}</g>`); continue; }
    css.push(`@keyframes k${key}{0%,${pct(key)}%{opacity:1;transform:scale(1)}${pct(key + FLAME)}%{opacity:0}100%{opacity:0}}`);
    body.push(`<g style="animation:k${key} ${DUR}s linear infinite">${items.join('')}</g>`);
  }

  // bombs
  log.bombs.forEach((b, i) => {
    const [c, r] = C(b.k);
    visKF(`b${i}`, [[b.placeT, b.explodeT]]);
    body.push(`<g style="animation:b${i} ${DUR}s linear infinite" opacity="0"><use href="#bomb" x="${gx(c)}" y="${gy(r)}"/></g>`);
  });

  // flames
  log.explosions.forEach((ex, i) => {
    visKF(`f${i}`, [[ex.t, ex.t + FLAME]]);
    const centers = new Set(ex.centers);
    const parts = ex.cells.map(k => { const [c, r] = C(k); return `<use href="#${centers.has(k) ? 'core' : 'fire'}" x="${gx(c)}" y="${gy(r)}"/>`; });
    body.push(`<g style="animation:f${i} ${DUR}s linear infinite" opacity="0">${parts.join('')}</g>`);
  });

  // movement keyframes (only where velocity changes)
  const moveKF = (name, track, step = 1) => {
    const idx = []; for (let t = 0; t <= N; t += step) idx.push(t); if (idx[idx.length - 1] !== N) idx.push(N);
    const pos = idx.map(t => C(track[Math.min(t, track.length - 1)].k));
    const out = [];
    for (let i = 0; i < idx.length; i++) {
      const p = pos[i], a = pos[i - 1], b = pos[i + 1];
      const keep = !a || !b || (p[0] - a[0] !== b[0] - p[0]) || (p[1] - a[1] !== b[1] - p[1]);
      if (keep) out.push(`${pct(idx[i])}%{transform:translate(${gx(p[0])}px,${gy(p[1])}px)}`);
    }
    css.push(`@keyframes ${name}{${out.join('')}}`);
  };
  const aliveIntervals = track => {
    const iv = []; let s = null;
    track.forEach((s0, t) => { if (s0.alive && s == null) s = t; if (!s0.alive && s != null) { iv.push([s, t]); s = null; } });
    if (s != null) iv.push([s, N + 1]);
    return iv;
  };

  sim.enemies.forEach((e, i) => {
    moveKF(`em${i}`, log.enemies[i], 2);
    visKF(`ev${i}`, aliveIntervals(log.enemies[i]), 2);
    body.push(`<g style="animation:em${i} ${DUR}s linear infinite"><g style="animation:ev${i} ${DUR}s linear infinite"><g class="bob" style="animation-delay:-${(i * 0.17).toFixed(2)}s"><use href="#slime" color="${e.color}"/></g></g></g>`);
  });

  moveKF('pm', log.player);
  visKF('pv', aliveIntervals(log.player));
  body.push(`<g style="animation:pm ${DUR}s linear infinite"><g style="animation:pv ${DUR}s linear infinite"><use href="#hero"/></g></g>`);

  // stage clear banner
  if (sim.clearT != null) {
    visKF('win', [[sim.clearT + 4, N + 1]]);
    const cx = PAD + (COLS * CELL) / 2, cy = gridY + gridH / 2;
    body.push(`<g style="animation:win ${DUR}s linear infinite" opacity="0"><rect x="${cx - 70}" y="${cy - 13}" width="140" height="26" rx="4" fill="${COLORS.bg}" stroke="#3fb950"/><text x="${cx}" y="${cy + 4}" class="hud" text-anchor="middle" fill="#3fb950" style="font-size:12px">STAGE CLEAR!</text></g>`);
  }

  // month labels
  let lastM = null;
  weeks.forEach((w, c) => {
    const m = w[0].date.slice(5, 7);
    if (m !== lastM && (c > 0 || w[0].weekday === 0 || w.length >= 4)) {
      if (c < COLS - 2) body.push(`<text x="${gx(c)}" y="${gridY + gridH + 18}" class="lbl">${new Date(w[0].date + 'T00:00:00Z').toLocaleString('en-US', { month: 'short', timeZone: 'UTC' })}</text>`);
    }
    lastM = m;
  });

  const defs = `
  <symbol id="hero" viewBox="0 0 13 13" width="13" height="13" overflow="visible">
    <path d="M6.5 3 L8.6 0.6" stroke="#8b949e" stroke-width=".8"/><circle cx="8.8" cy="0.4" r="1.1" fill="#ffd33d"/>
    <rect x="2" y="2.6" width="9" height="8" rx="2.6" fill="#f0883e"/>
    <rect x="3.2" y="4.3" width="6.6" height="3.2" rx="1.3" fill="#0d1117"/>
    <rect x="4.2" y="5.2" width="1.4" height="1.4" fill="#79c0ff"/><rect x="7.4" y="5.2" width="1.4" height="1.4" fill="#79c0ff"/>
    <rect x="2.8" y="10.2" width="2.6" height="1.6" rx=".5" fill="#9e4a12"/><rect x="7.6" y="10.2" width="2.6" height="1.6" rx=".5" fill="#9e4a12"/>
  </symbol>
  <symbol id="slime" viewBox="0 0 13 13" width="13" height="13" overflow="visible">
    <path d="M1.8 11.6 C1.8 4 4 2.4 6.5 2.4 C9 2.4 11.2 4 11.2 11.6 Q10 10.6 8.8 11.6 Q7.6 10.6 6.5 11.6 Q5.4 10.6 4.2 11.6 Q3 10.6 1.8 11.6Z" fill="currentColor"/>
    <circle cx="6.5" cy="6.4" r="2" fill="#fff"/><circle cx="6.9" cy="6.6" r="1" fill="#0d1117"/>
  </symbol>
  <symbol id="bomb" viewBox="0 0 13 13" width="13" height="13" overflow="visible">
    <g class="pulse"><circle cx="6.3" cy="7.4" r="4.2" fill="#1f2328" stroke="#8b949e" stroke-width=".7"/>
    <circle cx="5" cy="6" r="1" fill="#8b949e" opacity=".6"/>
    <path d="M8.6 4.2 Q9.6 2.4 11 2.2" stroke="#d29922" stroke-width=".9" fill="none"/>
    <circle class="spark" cx="11.1" cy="2.1" r="1.2" fill="#ffd33d"/></g>
  </symbol>
  <symbol id="fire" viewBox="0 0 13 13" width="13" height="13"><rect x=".5" y=".5" width="12" height="12" rx="3" fill="#f78166"/><rect x="3" y="3" width="7" height="7" rx="2" fill="#ffd33d"/></symbol>
  <symbol id="core" viewBox="0 0 13 13" width="13" height="13"><rect x=".5" y=".5" width="12" height="12" rx="3" fill="#ffa657"/><circle cx="6.5" cy="6.5" r="4" fill="#fff7d6"/></symbol>
  ${[1, 2, 3, 4].map(l => `<symbol id="c${l}" viewBox="0 0 13 13" width="13" height="13"><rect x="1" y="1" width="11" height="11" rx="1.6" fill="${COLORS.crate[l - 1]}"/><path d="M2.6 2.6h7.8v7.8h-7.8z M2.6 2.6l7.8 7.8" fill="none" stroke="${COLORS.crateDark[l - 1]}" stroke-width="1"/></symbol>`).join('')}`;

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Bomber contribution graph for ${meta.user}">
<title>Bomber contribution graph — ${meta.user}</title>
<style>
.num{font:600 20px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;fill:${COLORS.text}}
.lbl{font:9px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;fill:${COLORS.muted}}
.hud{font:700 8.5px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;fill:${COLORS.text};letter-spacing:.5px}
.bob{animation:bob .5s ease-in-out infinite alternate}
@keyframes bob{from{transform:translateY(0)}to{transform:translateY(-1px)}}
.pulse{transform-box:fill-box;transform-origin:center;animation:pulse .25s ease-in-out infinite alternate}
@keyframes pulse{from{transform:scale(.9)}to{transform:scale(1.08)}}
.spark{animation:spark .12s steps(2) infinite}
@keyframes spark{50%{fill:#ff7b72}}
${css.join('\n')}
</style>
<defs>${defs}</defs>
<rect x=".5" y=".5" width="${W - 1}" height="${H - 1}" rx="8" fill="${COLORS.bg}" stroke="${COLORS.border}"/>
${body.join('\n')}
</svg>`;
}

// ---------------------------------------------------------------- main
const user = args.user || process.env.GITHUB_USER || process.env.GITHUB_REPOSITORY_OWNER || 'sample';
let weeks;
if (args.sample) weeks = sampleWeeks();
else if (args.input) weeks = normalize(JSON.parse(fs.readFileSync(args.input, 'utf8')));
else {
  const token = process.env.GITHUB_TOKEN;
  if (!token) { console.error('Set GITHUB_TOKEN (or use --sample / --input).'); process.exit(1); }
  weeks = await fetchWeeks(user, token);
}
weeks = weeks.filter(w => w.length);

const stats = computeStats(weeks);
const sim = simulate(weeks);
TICK = Math.max(0.06, Math.min(TICK, 90 / sim.ticks));
const total = weeks.flat().reduce((s, d) => s + d.count, 0);
const svg = render(weeks, stats, sim, { user, stage: 1 + Math.floor(total / 365) });
fs.mkdirSync(path.dirname(path.resolve(OUT)), { recursive: true });
fs.writeFileSync(OUT, svg);
console.log(`wrote ${OUT}: ${(svg.length / 1024).toFixed(0)} KB, ${sim.ticks} ticks (${(sim.ticks * TICK).toFixed(1)}s), ` +
  `crates ${sim.totalCrates}, bombs ${sim.log.bombs.length}, deaths ${sim.log.deaths}, slimes ${sim.log.kills}, cleared=${sim.clearT != null}`);
