#!/usr/bin/env python3
"""
Terrain tiles v2 (96x48 diamonds, 2:1 isometric), "Ashen Dusk" grade, lit with the same sun as the sprites.

  grass / sand / dirt : 16 variants (a 4x4 world block, continuous inside the block, periodic mottling) from the PBR sets.
  water_{deep,mid,shallow}: 8-frame seamless loop x 16 variants, cold slate-teal sea with dim moon-like glints.
  foam   : animated shoreline foam overlay on WATER tiles that touch land      (20 masks x 4 frames)
  wet    : wet-sand darkening overlay on SAND tiles that touch water           (20 masks)
  fringe : ragged grass fringe overlay on SAND tiles that touch grass          (20 masks)
Overlay mask index: bits 0..3 = land/grass/water neighbour at +x (lower-right), -x (upper-left), +y (upper-right), -y (lower-left)
                    -> 0..15;  16..19 = single diagonal neighbours (+x+y east, -x+y north, -x-y west, +x-y south) for isolated corners.
Outputs: assets/terrain/*.png + terrain.json ; preview in visual-preview/terrain/
"""
import json, math, os
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates

HERE = os.path.dirname(os.path.abspath(__file__))
PBR = os.path.abspath(os.path.join(HERE, '..', 'textures', 'pbr'))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
TW, TH = 96, 48
LIGHT = np.array([0, .616, .788], np.float32)
WSCALE = {'grass': 2.4, 'sand': 2.8, 'mud': 2.6}
GRADE = {'grass': dict(tint=(.74, .84, .62), k=.66, sat=.70), 'sand': dict(tint=(.86, .84, .82), k=.62, sat=.42), 'mud': dict(tint=(.82, .72, .64), k=.60, sat=.66)}
_c = {}

def tex(name):
    if name not in _c:
        def ld(s, mode='RGB'):
            im = Image.open(os.path.join(PBR, '%s_%s.png' % (name, s))).convert(mode)
            return np.asarray(im.resize((256, 256), Image.LANCZOS), dtype=np.float32) / 255
        _c[name] = (ld('albedo'), ld('normal') * 2 - 1, ld('orm'))
    return _c[name]

def samp(img, wx, wy, T):
    H, W = img.shape[:2]
    tx = (wx / T) % 1.0 * W; ty = (1 - ((wy / T) % 1.0)) * H
    co = np.stack([ty.ravel(), tx.ravel()])
    return np.stack([map_coordinates(img[..., c], co, order=1, mode='wrap') for c in range(img.shape[2])], -1).reshape(wx.shape + (img.shape[2],))

_r = np.random.RandomState(11)
MOT = [(int(_r.randint(-3, 4)), int(_r.randint(-3, 4)), float(_r.uniform(0, 6.28))) for _ in range(7)]
MOT = [m for m in MOT if (m[0], m[1]) != (0, 0)]
def mottle(wx, wy):   # periodic over 4 tiles -> seamless between 4x4 variant blocks
    return sum(np.sin(2 * math.pi * (kx * wx + ky * wy) / 4.0 + ph) for kx, ky, ph in MOT) / max(1, len(MOT))

def land(kind, wx, wy):
    a, n, o = tex(kind); T = WSCALE[kind]; g = GRADE[kind]
    al, nm, orm = samp(a, wx, wy, T), samp(n, wx, wy, T), samp(o, wx, wy, T)
    nm /= np.linalg.norm(nm, axis=-1, keepdims=True) + 1e-6
    s = np.einsum('...c,c->...', nm, LIGHT) / LIGHT[2]
    lit = al * np.clip(.92 + .9 * (s - 1), .5, 1.25)[..., None] * (.70 + .30 * orm[..., :1])
    m = mottle(wx, wy)[..., None]; lit = lit * (1 + .20 * m)                        # large-scale mottling / dry patches
    l = lit.mean(-1, keepdims=True); lit = l + (lit - l) * g['sat']
    lit = lit * np.array(g['tint'], np.float32) * g['k']
    lit = lit + np.array([.0, .012, .022], np.float32) * (1 - np.clip(l * 2.2, 0, 1))    # cool shadows
    return np.clip(lit, 0, 1)

_rng = np.random.RandomState(7)
WAVES = [(int(_rng.randint(-9, 10)), int(_rng.randint(-9, 10)), int(_rng.choice([-2, -1, 1, 2])), float(_rng.uniform(0, 6.28))) for _ in range(22)]
WAVES = [(kx, ky, m, ph) for kx, ky, m, ph in WAVES if 3 <= math.hypot(kx, ky) <= 11]
P = 4.0
WPAL = [  # deep, mid, lite per depth level (deep sea .. shallows)
    (np.array([5, 15, 22]) / 255, np.array([11, 33, 44]) / 255, np.array([27, 62, 76]) / 255),
    (np.array([10, 30, 40]) / 255, np.array([20, 55, 68]) / 255, np.array([44, 88, 100]) / 255),
    (np.array([22, 52, 58]) / 255, np.array([42, 82, 86]) / 255, np.array([76, 118, 118]) / 255)]

def water(wx, wy, t, level=0):
    h = np.zeros_like(wx); gx = np.zeros_like(wx); gy = np.zeros_like(wx)
    for kx, ky, m, ph in WAVES:
        amp = 1.0 / (1 + .08 * math.hypot(kx, ky)); th = 2 * math.pi * ((kx * wx + ky * wy) / P + m * t) + ph
        h += amp * np.sin(th); c = amp * np.cos(th) * 2 * math.pi / P; gx += c * kx; gy += c * ky
    n = np.stack([-gx * .15, -gy * .15, np.ones_like(h)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    Hh = LIGHT + np.array([0, 0, 1], np.float32); Hh /= np.linalg.norm(Hh)
    spec = np.clip(np.einsum('...c,c->...', n, Hh), 0, 1) ** 190
    k = np.clip(.5 + .13 * h, 0, 1)[..., None]; deep, mid, lite = WPAL[level]
    col = np.where(k < .5, deep + (mid - deep) * (k * 2), mid + (lite - mid) * ((k - .5) * 2))
    col = col * (1 + .12 * mottle(wx, wy)[..., None])
    col = col + spec[..., None] * np.array([.55, .70, .78]) * (.55 + .2 * level)
    return np.clip(col, 0, 1)

def frac(i, j, ss=2):
    px = (np.arange(TW * ss) + .5) / ss; py = (np.arange(TH * ss) + .5) / ss
    PX, PY = np.meshgrid(px, py); dsx, dsy = PX - TW / 2, PY - TH / 2
    A = (i + j + 1) + dsx / 48; B = (i - j) + dsy / 24
    wx, wy = (A + B) / 2, (A - B) / 2
    inside = (np.abs(dsx) / 48 + np.abs(dsy) / 24 <= 1).astype(np.float32)
    return wx, wy, inside

def box(a, ss): return a.reshape(TH, ss, TW, ss, *a.shape[2:]).mean((1, 3))

def render_tile(fn, i, j, ss=2):
    wx, wy, inside = frac(i, j, ss); rgb = fn(wx, wy)
    al = box(inside, ss); col = box(rgb * inside[..., None], ss) / np.maximum(al[..., None], 1e-4)
    return np.dstack([np.clip(col, 0, 1), al])

def to_img(a): return Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA')

# ------------------------------------------------------------------ overlays
def sm(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)
def edge_alpha(mask, fx, fy, width, wob, seed):
    r = np.random.RandomState(seed); a = np.zeros_like(fx)
    def wob1(s):   # periodic (integer k) along-edge wobble -> continuous across neighbouring tiles
        return sum(wob * np.sin(2 * math.pi * k * s + ph) / k for k, ph in ((1, r.uniform(0, 6)), (2, r.uniform(0, 6)), (3, r.uniform(0, 6)), (5, r.uniform(0, 6))))
    for bit, (d, s) in enumerate(((1 - fx, fy), (fx, fy), (1 - fy, fx), (fy, fx))):
        if mask >> bit & 1:
            w = width * (1 + wob1(s)); a = np.maximum(a, sm(1 - d / np.maximum(w, 1e-3)))
    if mask >= 16:
        cx, cy = ((1, 1), (0, 1), (0, 0), (1, 0))[mask - 16]; d = np.hypot(fx - cx, fy - cy); a = np.maximum(a, sm(1 - d / (width * 1.15)))
    return a

def overlay_tile(mask, i0, color_fn, alpha_fn, ss=2):
    wx, wy, inside = frac(0, 0, ss); fx, fy = wx, wy          # tile (0,0): fx,fy in 0..1
    a = alpha_fn(mask, fx, fy) * inside; rgb = color_fn(fx, fy, mask)
    al = box(a, ss); col = box(rgb * a[..., None], ss) / np.maximum(al[..., None], 1e-4)
    return np.dstack([np.clip(col, 0, 1), al])

def main():
    out = os.path.join(REPO, 'assets', 'terrain'); os.makedirs(out, exist_ok=True)
    prev = os.path.join(REPO, 'visual-preview', 'terrain'); os.makedirs(prev, exist_ok=True)
    for kind, name in (('grass', 'grass'), ('sand', 'sand'), ('mud', 'dirt')):
        sheet = Image.new('RGBA', (TW * 4, TH * 4))
        for v in range(16): sheet.paste(to_img(render_tile(lambda x, y: land(kind, x, y), v % 4, v // 4)), ((v % 4) * TW, (v // 4) * TH))
        sheet.save(os.path.join(out, name + '.png'), optimize=True)
    for lv, nm in enumerate(('deep', 'mid', 'shallow')):
        ws = Image.new('RGBA', (TW * 8, TH * 16))
        for v in range(16):
            for f in range(8): ws.paste(to_img(render_tile(lambda x, y, f=f: water(x, y, f / 8, lv), v % 4, v // 4)), (f * TW, v * TH))
        ws.save(os.path.join(out, 'water_%s.png' % nm), optimize=True)
    # overlays
    grass_ref = land('grass', *frac(0, 0)[:2])
    foam = Image.new('RGBA', (TW * 4, TH * 20)); wet = Image.new('RGBA', (TW, TH * 20)); fringe = Image.new('RGBA', (TW, TH * 20))
    for m in range(1, 20):
        for f in range(4):
            def fa(mask, fx, fy, f=f):
                band = edge_alpha(mask, fx, fy, .30, .22, 100 + m); core = edge_alpha(mask, fx, fy, .12, .3, 200 + m)
                d = 1 - band; streak = .55 + .45 * np.sin(2 * math.pi * (d * 5.0 - f / 4.0))
                return np.clip(core * .85 + band * .38 * streak, 0, .92)
            foam.paste(to_img(overlay_tile(m, 0, lambda fx, fy, mk: np.dstack([np.full_like(fx, .62), np.full_like(fx, .76), np.full_like(fx, .80)]), fa)), (f * TW, m * TH))
        wet.paste(to_img(overlay_tile(m, 0, lambda fx, fy, mk: np.dstack([np.full_like(fx, .11), np.full_like(fx, .09), np.full_like(fx, .08)]),
                                      lambda mask, fx, fy: edge_alpha(mask, fx, fy, .32, .2, 300 + m) * .62)), (0, m * TH))
        def gcol(fx, fy, mk): return grass_ref[::1, ::1][:TH * 2, :TW * 2] if False else np.dstack([np.full_like(fx, .20), np.full_like(fx, .27), np.full_like(fx, .15)]) * (.85 + .3 * mottle(fx * 4, fy * 4)[..., None])
        fringe.paste(to_img(overlay_tile(m, 0, gcol, lambda mask, fx, fy: edge_alpha(mask, fx, fy, .36, .45, 400 + m) * (.55 + .45 * np.clip(np.sin(fx * 61 + fy * 47) * np.sin(fx * 37 - fy * 71) + .6, 0, 1)))), (0, m * TH))
    foam.save(os.path.join(out, 'foam.png'), optimize=True); wet.save(os.path.join(out, 'wet.png'), optimize=True); fringe.save(os.path.join(out, 'fringe.png'), optimize=True)
    json.dump(dict(tile=[TW, TH], grass=dict(sheet='grass.png', variants=16, layout='4x4 block (variant = (i%4) + 4*(j%4))'), sand=dict(sheet='sand.png', variants=16, layout='4x4 block'),
                   dirt=dict(sheet='dirt.png', variants=16, layout='4x4 block'),
                   water=dict(levels=['water_deep.png', 'water_mid.png', 'water_shallow.png'], frames=8, variants=16, fps=6, layout='columns = frames, rows = variants',
                              rule='level = 2 if distance to land <= 2 tiles, 1 if <= 6, else 0'),
                   foam=dict(sheet='foam.png', frames=4, fps=3, masks=20, layout='rows = mask, columns = frames', use='on water tiles touching land'),
                   wet=dict(sheet='wet.png', masks=20, use='on sand tiles touching water'), fringe=dict(sheet='fringe.png', masks=20, use='on sand tiles touching grass'),
                   mask_bits='bit0 +x(lower-right) bit1 -x(upper-left) bit2 +y(upper-right) bit3 -y(lower-left); 16..19 diagonal-only corners E,N,W,S'),
              open(os.path.join(out, 'terrain.json'), 'w'), indent=1)
    # preview: tile sheets + a shoreline strip built from the overlays
    pv = Image.new('RGB', (TW * 4 * 2 + 40, TH * 4 * 2 + 20), (8, 10, 12)); x = 8
    for nm in ('grass', 'sand', 'dirt'):
        pv.paste(Image.open(os.path.join(out, nm + '.png')), (8 + 0, 8)) if False else None
    sheets = [Image.open(os.path.join(out, n + '.png')) for n in ('grass', 'sand', 'dirt', 'water_deep', 'water_mid', 'water_shallow')]
    W = sum(s.width // (2 if s.width > 400 else 1) for s in sheets[:3]) + 60
    pv = Image.new('RGBA', (TW * 4 * 3 + 40, TH * 4 + TH * 4 + 20), (8, 10, 12, 255))
    for k, s in enumerate(sheets[:3]): pv.alpha_composite(s, (8 + k * (TW * 4 + 10), 8))
    for k, s in enumerate(sheets[3:]): pv.alpha_composite(s.crop((0, 0, TW * 4, TH * 4)), (8 + k * (TW * 4 + 10), TH * 4 + 16))
    pv.convert('RGB').save(os.path.join(prev, 'terrain_sheets.png'))
    ov = Image.new('RGBA', (TW * 8 + 20, TH * 4 + 10), (8, 10, 12, 255))
    for k, m in enumerate((1, 2, 4, 8, 5, 10, 15, 16)):
        base = Image.open(os.path.join(out, 'water_mid.png')).crop((0, 0, TW, TH)); ov.alpha_composite(base, (k * TW + 10, 5))
        ov.alpha_composite(foam.crop((0, m * TH, TW, m * TH + TH)), (k * TW + 10, 5))
        s = Image.open(os.path.join(out, 'sand.png')).crop((0, 0, TW, TH)); ov.alpha_composite(s, (k * TW + 10, TH + 5)); ov.alpha_composite(wet.crop((0, m * TH, TW, m * TH + TH)), (k * TW + 10, TH + 5))
        ov.alpha_composite(fringe.crop((0, m * TH, TW, m * TH + TH)), (k * TW + 10, TH * 2 + 5))
    ov.convert('RGB').resize((ov.width * 2, ov.height * 2), Image.NEAREST).save(os.path.join(prev, 'terrain_overlays.png'))
    print('terrain done')

if __name__ == '__main__': main()
