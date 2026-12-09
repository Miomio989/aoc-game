// World state + renderer (isometric 2:1, sx=(x+y)*48, sy=(x-y)*24).  No game mechanics: only a visual demo (idle / patrol / action loops).
import { MAP, atlas, images, drawSprite } from './assets';

export const N = MAP.size; const TW = 96, TH = 48;
export type Unit = { id: number; role: string; x: number; y: number; dir: number; anim: string; phase: number; patrol?: { ax: number; ay: number; bx: number; by: number; t: number } };
export type Prop = { id: number; t: string; x: number; y: number; sprite: string; anim: string; dir: number };
export type Cam = { x: number; y: number; zoom: number };

const tiles = new Uint8Array(N * N), depth = new Uint8Array(N * N), foamM = new Uint8Array(N * N), wetM = new Uint8Array(N * N), fringeM = new Uint8Array(N * N);
for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) { tiles[i * N + j] = +MAP.tiles[i][j]; depth[i * N + j] = +MAP.depth[i][j]; }
const T = (i: number, j: number) => (i < 0 || j < 0 || i >= N || j >= N ? 0 : tiles[i * N + j]);
function mask(i: number, j: number, pred: (k: number) => boolean) {
  let m = 0; [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(([a, b], bit) => { if (pred(T(i + a, j + b))) m |= 1 << bit; });
  if (!m) { const c = [[1, 1], [-1, 1], [-1, -1], [1, -1]]; for (let k = 0; k < 4; k++) if (pred(T(i + c[k][0], j + c[k][1]))) { m = 16 + k; break; } }
  return m;
}
for (let i = 1; i < N - 1; i++) for (let j = 1; j < N - 1; j++) {
  const k = T(i, j);
  if (k === 0) foamM[i * N + j] = mask(i, j, (q) => q !== 0);
  else if (k === 1) { wetM[i * N + j] = mask(i, j, (q) => q === 0); fringeM[i * N + j] = mask(i, j, (q) => q === 2 || q === 3); }
}

export const ROLE_ACTION: Record<string, string> = { villager: 'attack', builder: 'build', lumberjack: 'chop', forager: 'gather', hunter: 'hunt', fisher: 'fish', clubman: 'attack' };
const STATIC_BASE = new Set(['oak', 'pine', 'palm', 'rocks', 'bush', 'deadtree', 'olive', 'cypress', 'stump', 'reeds', 'stonemine', 'goldmine']);
export const FOOT: Record<string, number> = { towncenter: 4, house: 2, granary: 3, storagepit: 3, barracks: 3, dock: 3 };

export function dirIndexFromWorld(dx: number, dy: number) {
  const sx = (dx + dy) * 48, sy = (dx - dy) * 24; const th = Math.atan2(sx, sy);
  return (((Math.round(-th / (Math.PI / 4)) % 8) + 8) % 8);
}
export function headingFor(dir: number) {
  const th = -dir * Math.PI / 4, sx = Math.sin(th), sy = Math.cos(th); const dx = (sx / 48 + sy / 24) / 2, dy = (sx / 48 - sy / 24) / 2; const l = Math.hypot(dx, dy); return [dx / l, dy / l];
}

export function createWorld() {
  const units: Unit[] = []; const props: Prop[] = []; let id = 1;
  for (const o of MAP.objects) {
    if (o.t === 'unit') {
      const u: Unit = { id: id++, role: o.role!, x: o.x, y: o.y, dir: o.dir ?? 0, anim: o.anim ?? 'idle', phase: Math.random() * 5 };
      if (u.anim === 'walk') { const [hx, hy] = headingFor(u.dir); u.patrol = { ax: u.x - hx * 2.2, ay: u.y - hy * 2.2, bx: u.x + hx * 2.2, by: u.y + hy * 2.2, t: Math.random() }; u.x = u.patrol.ax; u.y = u.patrol.ay; }
      units.push(u);
    } else {
      let sprite = o.t, anim = o.t; const v = o.v ?? 0;
      if (STATIC_BASE.has(o.t) && v > 0) anim = o.t + '_v' + v;
      if (o.t === 'canoe') anim = 'idle';
      props.push({ id: id++, t: o.t, x: o.x, y: o.y, sprite, anim, dir: o.dir ?? 0 });
    }
  }
  return { units, props };
}
export type World = ReturnType<typeof createWorld>;

export function updateWorld(w: World, dt: number) {
  for (const u of w.units) if (u.patrol && u.anim === 'walk') {
    const p = u.patrol; const L = Math.hypot(p.bx - p.ax, p.by - p.ay); p.t += dt * 0.95 / L; const ph = p.t % 2; const f = ph < 1 ? ph : 2 - ph;
    const nx = p.ax + (p.bx - p.ax) * f, ny = p.ay + (p.by - p.ay) * f; const mv = ph < 1 ? 1 : -1;
    u.dir = dirIndexFromWorld((p.bx - p.ax) * mv, (p.by - p.ay) * mv); u.x = nx; u.y = ny;
  }
}

export const toScreen = (x: number, y: number) => [(x + y) * 48, (x - y) * 24];
export function screenToWorld(px: number, py: number, cam: Cam, W: number, H: number) {
  const sx = cam.x + (px - W / 2) / cam.zoom, sy = cam.y + (py - H / 2) / cam.zoom; const A = sx / 48, B = sy / 24; return [(A + B) / 2, (A - B) / 2];
}

// light sources (world space) = braziers / fires baked into the building sprites
function lights(w: World) {
  const L: { x: number; y: number; z: number; r: number; k: number }[] = [];
  for (const p of w.props) {
    if (p.t === 'towncenter') { L.push({ x: p.x + 1.59, y: p.y - 0.29, z: 0.62, r: 130, k: 1 }, { x: p.x + 0.39, y: p.y - 1.49, z: 0.62, r: 130, k: 1 }); }
    if (p.t === 'barracks') L.push({ x: p.x + 0.1, y: p.y, z: 0.2, r: 120, k: .9 });
  }
  return L;
}

export function render(ctx: CanvasRenderingContext2D, W: number, H: number, cam: Cam, time: number, w: World, selId: number | null, fx: { lights: boolean }) {
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.fillStyle = '#04080c'; ctx.fillRect(0, 0, W, H);
  const z = cam.zoom; ctx.setTransform(z, 0, 0, z, W / 2 - cam.x * z, H / 2 - cam.y * z); ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
  const vw = W / z, vh = H / z, x0 = cam.x - vw / 2, y0 = cam.y - vh / 2, x1 = x0 + vw, y1 = y0 + vh;
  const cs = [[x0, y0], [x1, y0], [x0, y1], [x1, y1]].map(([sx, sy]) => [(sx / 48 + sy / 24) / 2, (sx / 48 - sy / 24) / 2]);
  const imin = Math.max(0, Math.floor(Math.min(...cs.map((c) => c[0])) - 1)), imax = Math.min(N - 1, Math.ceil(Math.max(...cs.map((c) => c[0])) + 1));
  const jmin = Math.max(0, Math.floor(Math.min(...cs.map((c) => c[1])) - 1)), jmax = Math.min(N - 1, Math.ceil(Math.max(...cs.map((c) => c[1])) + 1));
  const im = images; const wf = Math.floor(time * 6) % 8, ff = Math.floor(time * 3) % 4;
  const wsheets = [im['t_water_deep.webp'], im['t_water_mid.webp'], im['t_water_shallow.webp']];
  for (let i = imin; i <= imax; i++) for (let j = jmin; j <= jmax; j++) {
    const sx = (i + j + 1) * 48 - 48, sy = (i - j) * 24 - 24; if (sx > x1 || sx + TW < x0 || sy > y1 || sy + TH < y0) continue;
    const k = tiles[i * N + j], v = (i % 4) + 4 * (j % 4), q = i * N + j;
    if (k === 0) {
      ctx.drawImage(wsheets[depth[q]], wf * TW, v * TH, TW, TH, sx, sy, TW + .5, TH + .5);
      if (foamM[q]) ctx.drawImage(im['t_foam.webp'], ff * TW, foamM[q] * TH, TW, TH, sx, sy, TW + .5, TH + .5);
    } else {
      const sh = im[k === 1 ? 't_sand.webp' : k === 2 ? 't_grass.webp' : 't_dirt.webp'];
      ctx.drawImage(sh, (v % 4) * TW, Math.floor(v / 4) * TH, TW, TH, sx, sy, TW + .5, TH + .5);
      if (wetM[q]) ctx.drawImage(im['t_wet.webp'], 0, wetM[q] * TH, TW, TH, sx, sy, TW + .5, TH + .5);
      if (fringeM[q]) ctx.drawImage(im['t_fringe.webp'], 0, fringeM[q] * TH, TW, TH, sx, sy, TW + .5, TH + .5);
    }
  }
  // objects, depth sorted
  type D = { key: number; x: number; y: number; sprite: string; anim: string; frame: number; dir: number; id: number };
  const draw: D[] = [];
  for (const p of w.props) draw.push({ key: (p.x - p.y) * 100 + p.x, x: p.x, y: p.y, sprite: p.sprite, anim: p.anim, frame: 0, dir: p.t === 'canoe' ? p.dir : 0, id: p.id });
  for (const u of w.units) {
    const a = atlas.sprites[u.role]?.anims[u.anim]; const fr = a ? (time + u.phase) * a.fps : 0;
    draw.push({ key: (u.x - u.y) * 100 + u.x, x: u.x, y: u.y, sprite: u.role, anim: u.anim, frame: fr, dir: u.dir, id: u.id });
  }
  draw.sort((a, b) => a.key - b.key);
  const lt = fx.lights ? lights(w) : [];
  for (const d of draw) {
    const [sx, sy] = toScreen(d.x, d.y); if (sx < x0 - 260 || sx > x1 + 260 || sy < y0 - 260 || sy > y1 + 380) continue;
    if (d.id === selId) {
      ctx.save(); ctx.translate(sx, sy); ctx.scale(1, .5); ctx.lineWidth = 2.5; ctx.strokeStyle = 'rgba(120,220,255,.9)'; ctx.shadowColor = '#4cf'; ctx.shadowBlur = 10;
      ctx.beginPath(); ctx.arc(0, 0, atlas.sprites[d.sprite]?.frame[0] > 200 ? 90 : 26, 0, 7); ctx.stroke(); ctx.restore();
    }
    drawSprite(ctx, d.sprite, d.anim, d.frame, d.dir, sx, sy, 1);
  }
  // firelight (additive) + embers
  if (fx.lights) {
    ctx.globalCompositeOperation = 'lighter';
    lt.forEach((l, n) => {
      const [sx, sy] = toScreen(l.x, l.y); const fy = sy - l.z * 58.8; const fl = .72 + .28 * Math.sin(time * 9 + n * 2.1) * Math.sin(time * 5.3 + n) + .06 * Math.sin(time * 23 + n);
      const g = ctx.createRadialGradient(sx, fy, 2, sx, fy, l.r * fl); g.addColorStop(0, `rgba(255,170,70,${.42 * l.k * fl})`); g.addColorStop(.35, `rgba(220,95,30,${.16 * l.k})`); g.addColorStop(1, 'rgba(120,40,10,0)');
      ctx.fillStyle = g; ctx.fillRect(sx - l.r * 1.3, fy - l.r * 1.3, l.r * 2.6, l.r * 2.6);
      for (let e = 0; e < 7; e++) { const ph = (time * .35 + e / 7 + n * .13) % 1; const ex = sx + Math.sin(e * 12.9 + n + time * .8) * 12 * ph; const ey = fy - ph * 70; ctx.fillStyle = `rgba(255,${150 + e * 12},60,${(1 - ph) * .85})`; ctx.fillRect(ex, ey, 1.6, 1.6); }
    });
    ctx.globalCompositeOperation = 'source-over';
  }
  // drifting mist banks (world anchored)
  ctx.globalCompositeOperation = 'screen';
  for (let m = 0; m < 16; m++) {
    const bx = ((m * 977 + time * (3 + (m % 3))) % 2600) - 600 + (cam.x - 1300 + 1300) * 0, by = (m * 523) % 1300 - 300;
    const wx = (Math.floor((cam.x - 1300) / 2600) * 2600) + ((m * 977 + time * (3 + (m % 3))) % 2600), wy = cam.y - 650 + ((m * 523) % 1300);
    const g = ctx.createRadialGradient(wx, wy, 10, wx, wy, 340); g.addColorStop(0, 'rgba(120,150,170,.055)'); g.addColorStop(1, 'rgba(120,150,170,0)'); ctx.fillStyle = g; ctx.fillRect(wx - 340, wy - 340, 680, 680); void bx; void by;
  }
  ctx.globalCompositeOperation = 'source-over';
  // grade: cold multiply + vignette (screen space)
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalCompositeOperation = 'multiply'; ctx.fillStyle = 'rgba(176,196,226,1)'; ctx.fillRect(0, 0, W, H); ctx.globalCompositeOperation = 'source-over';
  const vg = ctx.createRadialGradient(W / 2, H / 2, Math.min(W, H) * .35, W / 2, H / 2, Math.hypot(W, H) * .62); vg.addColorStop(0, 'rgba(0,0,0,0)'); vg.addColorStop(1, 'rgba(2,5,9,.78)');
  ctx.fillStyle = vg; ctx.fillRect(0, 0, W, H);
  return { imin, imax, jmin, jmax };
}

// minimap (diamond)
export function makeMini() {
  const c = document.createElement('canvas'); c.width = N; c.height = N; const g = c.getContext('2d')!; const id = g.createImageData(N, N);
  const pal = [[10, 30, 40], [128, 118, 104], [62, 86, 48], [96, 74, 58]];
  for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) { const p = pal[tiles[i * N + j]], o = (j * N + i) * 4; const d = depth[i * N + j]; const sh = tiles[i * N + j] === 0 ? (d === 2 ? 1.5 : d === 1 ? 1.15 : .9) : 1; id.data[o] = p[0] * sh; id.data[o + 1] = p[1] * sh; id.data[o + 2] = p[2] * sh; id.data[o + 3] = 255; }
  g.putImageData(id, 0, 0); return c;
}

export function setUnitAnim(u: Unit, a: string) {
  u.anim = a;
  if (a === 'walk') { const [hx, hy] = headingFor(u.dir); u.patrol = { ax: u.x - hx * 2.2, ay: u.y - hy * 2.2, bx: u.x + hx * 2.2, by: u.y + hy * 2.2, t: 0 }; u.x = u.patrol.ax; u.y = u.patrol.ay; } else u.patrol = undefined;
}
