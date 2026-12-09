// Asset loading + sprite blitting for the MBSE Stone Age client (sprites are pre-rendered from 3D, see dev/render).
import atlasJson from './atlas.json';
import mapJson from './lone_island.json';

const urls = import.meta.glob('./*.webp', { eager: true, query: '?url', import: 'default' }) as Record<string, string>;

export type Anim = { file: string; frames: number; fps: number };
export type Sprite = { frame: [number, number]; anchor: [number, number]; dirs: number; anims: Record<string, Anim> };
export const atlas = atlasJson as unknown as { sprites: Record<string, Sprite>; tile: { w: number; h: number }; dirs: string[] };
export const MAP = mapJson as unknown as {
  size: number; center: [number, number]; tiles: string[]; depth: string[];
  objects: { t: string; v?: number; x: number; y: number; role?: string; dir?: number; anim?: string }[];
};
export const images: Record<string, HTMLImageElement> = {};

function load(url: string) {
  return new Promise<HTMLImageElement>((res, rej) => { const im = new Image(); im.onload = () => res(im); im.onerror = rej; im.src = url; });
}
export async function loadAll(onProgress?: (p: number) => void) {
  const keys = Object.keys(urls); let n = 0;
  await Promise.all(keys.map(async (k) => { images[k.split('/').pop()!] = await load(urls[k]); onProgress?.(++n / keys.length); }));
}

export function drawSprite(ctx: CanvasRenderingContext2D, base: string, anim: string, frame: number, dir: number, x: number, y: number, scale = 1) {
  const s = atlas.sprites[base]; if (!s) return false;
  const a = s.anims[anim]; if (!a) return false;
  const im = images[a.file]; if (!im) return false;
  const [fw, fh] = s.frame; const f = ((Math.floor(frame) % a.frames) + a.frames) % a.frames; const d = s.dirs === 8 ? ((dir % 8) + 8) % 8 : 0;
  ctx.drawImage(im, f * fw, d * fh, fw, fh, x - s.anchor[0] * scale, y - s.anchor[1] * scale, fw * scale, fh * scale);
  return true;
}
export const DIR_NAMES = ['South', 'South-West', 'West', 'North-West', 'North', 'North-East', 'East', 'South-East'];
