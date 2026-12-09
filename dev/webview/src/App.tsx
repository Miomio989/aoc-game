import { useCallback, useEffect, useRef, useState } from 'react';
import { loadAll, atlas, drawSprite, DIR_NAMES } from './game/assets';
import { createWorld, updateWorld, render, makeMini, screenToWorld, toScreen, ROLE_ACTION, N, FOOT, setUnitAnim, type Cam } from './game/world';
import { LORE } from './game/lore';
import Gallery from './Gallery';

const world = createWorld(); const C = N / 2;
const BUILD_MENU = ['house', 'granary', 'storagepit', 'barracks', 'dock', 'towncenter'];

function Thumb({ base, size = 56 }: { base: string; size?: number }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const c = ref.current!, ctx = c.getContext('2d')!, s = atlas.sprites[base]; if (!s) return;
    const [fw, fh] = s.frame; const sc = Math.min((size * 2) / fw, (size * 2) / fh) * 1.0; c.width = size * 2; c.height = size * 2; ctx.clearRect(0, 0, c.width, c.height);
    const a = Object.keys(s.anims)[0]; drawSprite(ctx, base, s.anims[base] ? base : a, 0, 0, size - (fw * sc) / 2 + s.anchor[0] * sc, size - (fh * sc) / 2 + s.anchor[1] * sc, sc);
  }, [base, size]);
  return <canvas ref={ref} style={{ width: size, height: size }} />;
}

export default function App() {
  const cvs = useRef<HTMLCanvasElement>(null), mini = useRef<HTMLCanvasElement>(null);
  const cam = useRef<Cam>({ x: C * 2 * 48, y: -30, zoom: 0.95 }); const keys = useRef(new Set<string>());
  const [prog, setProg] = useState(0); const [ready, setReady] = useState(false); const [sel, setSel] = useState<{ kind: 'unit' | 'prop'; id: number } | null>(null);
  const [gallery, setGallery] = useState(false); const [, bump] = useState(0); const [fps, setFps] = useState(0); const [lights, setLights] = useState(true);
  const selRef = useRef(sel); selRef.current = sel; const fxRef = useRef({ lights }); fxRef.current.lights = lights;

  useEffect(() => { loadAll(setProg).then(() => setReady(true)); }, []);

  const pick = useCallback((px: number, py: number) => {
    const W = cvs.current!.clientWidth, H = cvs.current!.clientHeight, z = cam.current.zoom; let best: typeof sel = null, bd = 1e9;
    const test = (id: number, kind: 'unit' | 'prop', x: number, y: number, r: number, up: number) => {
      const [sx, sy] = toScreen(x, y); const cx = (sx - cam.current.x) * z + W / 2, cy = (sy - cam.current.y) * z + H / 2 - up * z; const d = Math.hypot(cx - px, cy - py);
      if (d < r * z && d < bd) { bd = d; best = { kind, id }; }
    };
    for (const p of world.props) if (p.t !== 'reeds' && p.t !== 'stump') test(p.id, 'prop', p.x, p.y, (FOOT[p.t] ?? 0.55) * 46 + 14, (FOOT[p.t] ?? 0.55) * 22 + 10);
    for (const u of world.units) test(u.id, 'unit', u.x, u.y, 26, 28);
    setSel(best);
  }, []);

  useEffect(() => {
    if (!ready) return; const c = cvs.current!, ctx = c.getContext('2d')!, m = mini.current!, mctx = m.getContext('2d')!, mm = makeMini();
    let raf = 0, last = performance.now(), t0 = last, fc = 0, fa = last, W = 0, H = 0, dpr = 1;
    const resize = () => { dpr = Math.min(2, window.devicePixelRatio || 1); W = c.clientWidth; H = c.clientHeight; c.width = W * dpr; c.height = H * dpr; };
    resize(); window.addEventListener('resize', resize);
    const MK = 0.5, MO = 62;
    const loop = (now: number) => {
      const dt = Math.min(.05, (now - last) / 1000); last = now; const cm = cam.current, k = keys.current;
      const sp = 1000 / cm.zoom * dt; if (k.has('w') || k.has('arrowup')) cm.y -= sp * .6; if (k.has('s') || k.has('arrowdown')) cm.y += sp * .6; if (k.has('a') || k.has('arrowleft')) cm.x -= sp; if (k.has('d') || k.has('arrowright')) cm.x += sp;
      if (k.has('+') || k.has('=')) cm.zoom = Math.min(1.8, cm.zoom * (1 + dt * 1.2)); if (k.has('-')) cm.zoom = Math.max(.4, cm.zoom / (1 + dt * 1.2));
      const A = cm.x / 48, B = cm.y / 24; let wx = (A + B) / 2, wy = (A - B) / 2; wx = Math.max(0, Math.min(N, wx)); wy = Math.max(0, Math.min(N, wy)); cm.x = (wx + wy) * 48; cm.y = (wx - wy) * 24;
      updateWorld(world, dt);
      render(ctx, W * dpr, H * dpr, { x: cm.x, y: cm.y, zoom: cm.zoom * dpr }, (now - t0) / 1000, world, selRef.current?.id ?? null, fxRef.current);
      // minimap
      mctx.setTransform(1, 0, 0, 1, 0, 0); mctx.fillStyle = '#04080c'; mctx.fillRect(0, 0, m.width, m.height); mctx.imageSmoothingEnabled = false;
      mctx.setTransform(MK, MK / 2, MK, -MK / 2, 0, MO); mctx.drawImage(mm, 0, 0); mctx.setTransform(1, 0, 0, 1, 0, 0);
      mctx.strokeStyle = 'rgba(255,255,255,.85)'; mctx.lineWidth = 1; mctx.beginPath();
      [[0, 0], [W, 0], [W, H], [0, H]].forEach(([px, py], i) => { const [x, y] = screenToWorld(px, py, cm, W, H); const u = (x + y) * MK, v = (x - y) * MK / 2 + MO; i ? mctx.lineTo(u, v) : mctx.moveTo(u, v); });
      mctx.closePath(); mctx.stroke();
      world.props.forEach((p) => { if (FOOT[p.t]) { mctx.fillStyle = '#5aa2ff'; mctx.fillRect((p.x + p.y) * MK - 1.5, (p.x - p.y) * MK / 2 + MO - 1.5, 3, 3); } });
      world.units.forEach((u) => { mctx.fillStyle = '#7cc4ff'; mctx.fillRect((u.x + u.y) * MK - 1, (u.x - u.y) * MK / 2 + MO - 1, 2, 2); });
      fc++; if (now - fa > 700) { setFps(Math.round(fc * 1000 / (now - fa))); fc = 0; fa = now; }
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    const kd = (e: KeyboardEvent) => { const kk = e.key.toLowerCase(); if (kk === 'g') setGallery((g) => !g); else if (kk === 'escape') setGallery(false); else if (kk === 'l') setLights((l) => !l); keys.current.add(kk); };
    const ku = (e: KeyboardEvent) => keys.current.delete(e.key.toLowerCase());
    window.addEventListener('keydown', kd); window.addEventListener('keyup', ku);
    return () => { cancelAnimationFrame(raf); window.removeEventListener('resize', resize); window.removeEventListener('keydown', kd); window.removeEventListener('keyup', ku); };
  }, [ready]);

  const drag = useRef<{ x: number; y: number; moved: boolean } | null>(null);
  const onDown = (e: React.PointerEvent) => { drag.current = { x: e.clientX, y: e.clientY, moved: false }; (e.target as HTMLElement).setPointerCapture(e.pointerId); };
  const onMove = (e: React.PointerEvent) => { const d = drag.current; if (!d) return; const dx = e.clientX - d.x, dy = e.clientY - d.y; if (Math.abs(dx) + Math.abs(dy) > 3) d.moved = true; if (d.moved) { cam.current.x -= dx / cam.current.zoom; cam.current.y -= dy / cam.current.zoom; d.x = e.clientX; d.y = e.clientY; } };
  const onUp = (e: React.PointerEvent) => { const d = drag.current; drag.current = null; if (d && !d.moved) { const r = cvs.current!.getBoundingClientRect(); pick(e.clientX - r.left, e.clientY - r.top); } };
  const onWheel = (e: React.WheelEvent) => { const cm = cam.current, r = cvs.current!.getBoundingClientRect(); const W = r.width, H = r.height, px = e.clientX - r.left, py = e.clientY - r.top;
    const bx = cm.x + (px - W / 2) / cm.zoom, by = cm.y + (py - H / 2) / cm.zoom; cm.zoom = Math.max(.4, Math.min(1.8, cm.zoom * Math.exp(-e.deltaY * .0012))); cm.x = bx - (px - W / 2) / cm.zoom; cm.y = by - (py - H / 2) / cm.zoom; };
  const onMini = (e: React.PointerEvent) => { if (e.buttons !== 1 && e.type !== 'pointerdown') return; const r = mini.current!.getBoundingClientRect(); const u = (e.clientX - r.left) * (240 / r.width), v = (e.clientY - r.top) * (124 / r.height);
    const s = u / .5, d = (v - 62) * 2 / .5; const x = (s + d) / 2, y = (s - d) / 2; cam.current.x = (x + y) * 48; cam.current.y = (x - y) * 24; };

  const unit = sel?.kind === 'unit' ? world.units.find((u) => u.id === sel.id) : undefined; const prop = sel?.kind === 'prop' ? world.props.find((p) => p.id === sel.id) : undefined;
  const info = unit ? LORE[unit.role] : prop ? LORE[prop.t] : undefined; const pop = world.units.length;

  return (
    <div className="relative h-screen w-screen overflow-hidden bg-black text-stone-200 select-none" style={{ fontFamily: 'system-ui, sans-serif' }}>
      <canvas ref={cvs} className="absolute inset-0 h-full w-full touch-none" style={{ cursor: drag.current?.moved ? 'grabbing' : 'crosshair' }} onPointerDown={onDown} onPointerMove={onMove} onPointerUp={onUp} onWheel={onWheel} />
      {!ready && (
        <div className="absolute inset-0 z-40 flex flex-col items-center justify-center gap-4 bg-[#05080b]">
          <div className="font-serif text-3xl tracking-[0.4em] text-amber-200/90">AoC</div><div className="text-xs tracking-[0.3em] text-stone-500">STONE AGE · LONE ISLAND</div>
          <div className="h-1.5 w-72 overflow-hidden rounded bg-stone-800"><div className="h-full bg-amber-700 transition-all" style={{ width: `${prog * 100}%` }} /></div>
        </div>)}
      {ready && (<>
        {/* top bar */}
        <div className="pointer-events-none absolute left-0 right-0 top-0 flex items-center gap-2 border-b border-[#5b4a2f] bg-gradient-to-b from-[#1d1a15]/95 to-[#0c0b09]/90 px-3 py-1.5 text-sm shadow-lg">
          {[['Food', '200', '#c9582f'], ['Wood', '200', '#a9834a'], ['Gold', '0', '#e0b030'], ['Stone', '100', '#9aa4ab']].map(([n, v, c]) => (
            <div key={n} className="flex items-center gap-2 rounded border border-[#3d3323] bg-black/50 px-3 py-0.5"><span className="inline-block h-2.5 w-2.5 rotate-45" style={{ background: c }} /><span className="text-stone-400">{n}</span><b className="w-8 text-right text-amber-100">{v}</b></div>))}
          <div className="ml-3 rounded border border-[#3d3323] bg-black/50 px-3 py-0.5 text-stone-400">Pop <b className="text-amber-100">{pop}</b> / 30</div>
          <div className="mx-auto font-serif tracking-[0.35em] text-amber-200/80">STONE AGE</div>
          <div className="text-xs text-stone-500">{fps} fps</div>
          <div className="pointer-events-auto flex gap-1.5">
            <button onClick={() => setLights((l) => !l)} className={`rounded border px-2.5 py-0.5 text-xs ${lights ? 'border-amber-700 bg-amber-900/50 text-amber-100' : 'border-stone-700 bg-stone-900 text-stone-400'}`}>Firelight (L)</button>
            <button onClick={() => setGallery(true)} className="rounded border border-sky-700 bg-sky-900/50 px-2.5 py-0.5 text-xs text-sky-100 hover:bg-sky-800/70">Asset Gallery (G)</button>
          </div>
        </div>
        <div className="pointer-events-none absolute right-3 top-12 rounded bg-black/55 px-3 py-1.5 text-[11px] leading-5 text-stone-400">Drag · pan &nbsp; Wheel · zoom &nbsp; WASD · scroll<br />Click a unit or building · inspect</div>
        {/* bottom panel */}
        <div className="absolute bottom-0 left-0 right-0 flex h-[178px] items-stretch gap-3 border-t-2 border-[#6a5632] bg-gradient-to-b from-[#1c1915] to-[#0a0908] px-3 py-2 shadow-[0_-8px_30px_rgba(0,0,0,.7)]">
          <div className="rounded border-2 border-[#5b4a2f] bg-black p-0.5"><canvas ref={mini} width={240} height={124} className="block h-[124px] w-[240px] cursor-pointer" onPointerDown={onMini} onPointerMove={onMini} /><div className="px-1 pt-0.5 text-center text-[10px] tracking-widest text-stone-500">LONE ISLAND · {N}×{N}</div></div>
          <div className="flex min-w-0 flex-1 gap-3 rounded border border-[#3d3323] bg-black/40 p-3">
            {info ? (<>
              <div className="flex h-24 w-24 shrink-0 items-center justify-center rounded border border-[#5b4a2f] bg-gradient-to-b from-[#2a323a] to-[#10151a]"><Thumb base={unit ? unit.role : prop!.t} size={88} /></div>
              <div className="min-w-0 flex-1">
                <div className="font-serif text-lg text-amber-100">{info.name} <span className="ml-2 text-xs text-stone-500">{info.sub}</span></div>
                <p className="mt-1 text-sm leading-snug text-stone-400">{info.text}</p>
                {unit && (<div className="mt-2 flex flex-wrap items-center gap-1.5 text-xs">
                  {Object.keys(atlas.sprites[unit.role]?.anims ?? {}).map((a) => <button key={a} onClick={() => { setUnitAnim(unit, a); bump((n) => n + 1); }} className={`rounded px-2 py-0.5 ${unit.anim === a ? 'bg-amber-800 text-white' : 'bg-stone-800 text-stone-300 hover:bg-stone-700'}`}>{a}{a === ROLE_ACTION[unit.role] ? ' ★' : ''}</button>)}
                  <span className="ml-2 text-stone-500">facing</span>
                  <button onClick={() => { unit.dir = (unit.dir + 7) % 8; bump((n) => n + 1); }} className="rounded bg-stone-800 px-2 py-0.5 hover:bg-stone-700">⟲</button><span className="w-20 text-center text-stone-300">{DIR_NAMES[unit.dir]}</span>
                  <button onClick={() => { unit.dir = (unit.dir + 1) % 8; bump((n) => n + 1); }} className="rounded bg-stone-800 px-2 py-0.5 hover:bg-stone-700">⟳</button></div>)}
              </div></>) : (<div className="m-auto text-center text-sm text-stone-500"><div className="font-serif text-base tracking-[0.3em] text-amber-200/70">NOTHING SELECTED</div><div className="mt-1">Graphics build · no game mechanics yet. Click a villager, clubman or building.</div></div>)}
          </div>
          <div className="grid w-[262px] shrink-0 grid-cols-3 gap-1.5 rounded border border-[#3d3323] bg-black/40 p-2">
            {BUILD_MENU.map((b) => (<button key={b} title={`${LORE[b].name} (${LORE[b].sub})`} onClick={() => { const p = world.props.find((q) => q.t === b); if (p) { const [sx, sy] = toScreen(p.x, p.y); cam.current.x = sx; cam.current.y = sy - 60; setSel({ kind: 'prop', id: p.id }); } }}
              className="flex flex-col items-center justify-center rounded border border-[#4a3d28] bg-gradient-to-b from-[#252b31] to-[#0f1317] p-0.5 hover:border-amber-600"><Thumb base={b} size={46} /><span className="text-[10px] text-stone-400">{LORE[b].name}</span></button>))}
          </div>
        </div>
      </>)}
      {gallery && <Gallery onClose={() => setGallery(false)} />}
    </div>
  );
}
