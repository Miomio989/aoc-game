// Rasterise SVG masters with resvg (Rust vector renderer, full SVG filter support: feTurbulence etc.)
import { Resvg } from '@resvg/resvg-js';
import fs from 'fs';
for (const f of process.argv.slice(2)) {
  const svg = fs.readFileSync(f, 'utf8');
  const r = new Resvg(svg, { fitTo: { mode: 'original' }, shapeRendering: 2, font: { loadSystemFonts: false } });
  fs.writeFileSync(f.replace(/\.svg$/, '.png'), r.render().asPng());
}
