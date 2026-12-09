import { useEffect, useMemo, useRef, useState } from 'react';
import { atlas, drawSprite, images, DIR_NAMES } from './game/assets';
import { ROLE_ACTION } from './game/world';
import { LORE } from './game/lore';

type Cell = { label: string; sub: string; base: string; anim: string; fixed?: number };
const dirOf = (c: Cell, dir: number, t: number) => (c.fixed ?? (dir >= 0 ? dir : Math.floor(t * 0.8) % 8));

function Grid({ cells, cw, ch, cols, dir, unitScale }: { cells: Cell[]; cw: number; ch: number; cols: number; dir: number; unitScale?: number }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const c = ref.current!; const dpr = Math.min(2, window.devicePixelRatio || 1); const rows = Math.ceil(cells.length / cols);
    c.width = cw * cols * dpr; c.height = ch * rows * dpr; c.style.width = cw * cols + 'px'; c.style.height = ch * rows + 'px';
    const ctx = c.getContext('2d')!; let raf = 0; const t0 = performance.now();
    const loop = () => {
      const t = (performance.now() - t0) / 1000; ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, cw * cols, ch * rows);
      cells.forEach((cell, i) => {
        const x = (i % cols) * cw, y = Math.floor(i / cols) * ch;
        const g = ctx.createLinearGradient(0, y, 0, y + ch); g.addColorStop(0, '#1b2126'); g.addColorStop(1, '#0d1013');
        ctx.fillStyle = g; ctx.strokeStyle = '#4a3d28'; ctx.lineWidth = 1; ctx.beginPath(); ctx.roundRect(x + 5, y + 5, cw - 10, ch - 10, 6); ctx.fill(); ctx.stroke();
        ctx.fillStyle = '#d8c9a3'; ctx.font = '600 13px Georgia, serif'; ctx.textAlign = 'center'; ctx.fillText(cell.label, x + cw / 2, y + 24);
        ctx.fillStyle = '#7f8a8f'; ctx.font = '11px system-ui'; ctx.fillText(cell.sub, x + cw / 2, y + ch - 14);
        const s = atlas.sprites[cell.base]; const a = s?.anims[cell.anim];
        if (!s || !a || !images[a.file]) { ctx.fillStyle = '#6b5a3a'; ctx.fillText('render pending', x + cw / 2, y + ch / 2); return; }
        const [fw, fh] = s.frame; const availW = cw - 24, availH = ch - 66;
        const sc = s.dirs === 8 && unitScale ? unitScale : Math.min(availW / fw, availH / fh, 2.2);
        const ax = x + cw / 2 - (fw * sc) / 2 + s.anchor[0] * sc, ay = y + 34 + (availH - fh * sc) / 2 + s.anchor[1] * sc;
        ctx.fillStyle = 'rgba(0,0,0,.35)'; ctx.beginPath(); ctx.ellipse(ax, ay, 26 * sc, 12 * sc, 0, 0, 7); ctx.fill();
        drawSprite(ctx, cell.base, cell.anim, t * a.fps, dirOf(cell, dir, t), ax, ay, sc);
      });
      raf = requestAnimationFrame(loop);
    };
    loop(); return () => cancelAnimationFrame(raf);
  }, [cells, cw, ch, cols, dir, unitScale]);
  return <canvas ref={ref} />;
}

const ROLES = ['villager', 'builder', 'lumberjack', 'forager', 'hunter', 'fisher', 'clubman'];
const BUILD = ['towncenter', 'house', 'granary', 'storagepit', 'barracks', 'dock', 'canoe'];
const NATURE = ['palm', 'palm_v1', 'palm_v2', 'oak', 'oak_v1', 'pine', 'pine_v1', 'olive', 'cypress', 'deadtree', 'stump', 'reeds', 'bush', 'bush_v1', 'rocks', 'rocks_v1', 'rocks_v2', 'stonemine', 'goldmine'];

export default function Gallery({ onClose }: { onClose: () => void }) {
  const [tab, setTab] = useState<'units' | 'buildings' | 'nature' | 'terrain'>('units'); const [dir, setDir] = useState(-1);
  const cells = useMemo<Cell[]>(() => {
    if (tab === 'units') return ROLES.flatMap((r) => ['idle', 'walk', ROLE_ACTION[r]].map((a) => ({ label: `${LORE[r].name} · ${a}`, sub: LORE[r].sub, base: r, anim: a })));
    if (tab === 'buildings') return BUILD.map((b) => ({ label: LORE[b].name, sub: LORE[b].sub, base: b, anim: b === 'canoe' ? 'idle' : b }));
    return NATURE.map((n) => { const b = n.replace(/_v\d+$/, ''); return { label: LORE[b].name + (n.includes('_v') ? ' ' + (+n.split('_v')[1] + 1) : ''), sub: LORE[b].sub, base: b, anim: n }; });
  }, [tab]);
  const tabs: [typeof tab, string][] = [['units', 'Villagers & Infantry'], ['buildings', 'Buildings'], ['nature', 'Flora & Resources'], ['terrain', 'Terrain']];
  const terr = ['t_grass', 't_sand', 't_dirt', 't_water_deep', 't_water_mid', 't_water_shallow', 't_foam', 't_wet', 't_fringe'];
  return (
    <div className="fixed inset-0 z-50 flex flex-col bg-black/90 text-stone-200 backdrop-blur-sm">
      <div className="flex items-center gap-3 border-b border-amber-900/50 bg-gradient-to-b from-[#241d14] to-[#14110c] px-5 py-3">
        <h2 className="font-serif text-lg tracking-[0.25em] text-amber-200/90">ASSET GALLERY</h2>
        <span className="text-xs text-stone-500">pre-rendered from 3D (Blender/Cycles) · 8 directions · Ashen Dusk lighting</span>
        <div className="ml-6 flex gap-1">{tabs.map(([k, l]) => <button key={k} onClick={() => setTab(k)} className={`rounded px-3 py-1 text-sm ${tab === k ? 'bg-amber-800/70 text-amber-50' : 'bg-stone-800/70 text-stone-400 hover:bg-stone-700'}`}>{l}</button>)}</div>
        {(tab === 'units' || tab === 'buildings') && (
          <div className="ml-4 flex items-center gap-1 text-xs"><span className="text-stone-500">Facing</span>
            <button onClick={() => setDir(-1)} className={`rounded px-2 py-1 ${dir < 0 ? 'bg-sky-800 text-white' : 'bg-stone-800 text-stone-400'}`}>Auto</button>
            {DIR_NAMES.map((n, i) => <button key={n} title={n} onClick={() => setDir(i)} className={`h-6 w-7 rounded ${dir === i ? 'bg-sky-800 text-white' : 'bg-stone-800 text-stone-400 hover:bg-stone-700'}`}>{['S', 'SW', 'W', 'NW', 'N', 'NE', 'E', 'SE'][i]}</button>)}
          </div>)}
        <button onClick={onClose} className="ml-auto rounded bg-red-900/70 px-3 py-1 text-sm hover:bg-red-800">Close (Esc)</button>
      </div>
      <div className="flex-1 overflow-auto p-4">
        {tab === 'terrain' ? (
          <div className="flex flex-wrap gap-4">{terr.map((n) => <figure key={n} className="rounded border border-amber-900/40 bg-black/50 p-2"><img src={images[n + '.webp']?.src} className="max-w-[420px]" style={{ imageRendering: 'auto' }} /><figcaption className="pt-1 text-center text-xs text-stone-400">{n.slice(2)}</figcaption></figure>)}</div>
        ) : tab === 'units' ? <Grid cells={cells} cw={210} ch={250} cols={6} dir={dir} unitScale={1.55} />
          : tab === 'buildings' ? <Grid cells={cells} cw={330} ch={300} cols={4} dir={dir} /> : <Grid cells={cells} cw={220} ch={220} cols={6} dir={dir} />}
      </div>
    </div>
  );
}
