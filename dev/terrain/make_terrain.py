#!/usr/bin/env python3
"""
Terrain tiles (96x48 diamonds, 2:1 isometric) lit with the same sun as the sprites.
grass / sand: 16 variants (a 4x4 world block, continuous inside the block) from the vector-derived PBR sets
              (albedo + normal + AO -> uniform sun shading, like the pre-rendered AoE ground).
water:        8-frame seamless loop x 16 variants, procedural periodic wave field + sun glints.
Outputs: assets/terrain/{grass,sand,water}.png + terrain.json ; preview in visual-preview/terrain/
"""
import json, math, os
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates

HERE = os.path.dirname(os.path.abspath(__file__))
PBR = os.path.abspath(os.path.join(HERE, '..', 'textures', 'pbr'))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
TW, TH = 96, 48
LIGHT = np.array([0, .616, .788], np.float32)           # towards the sun (north, 52 deg elevation)
WSCALE = {'grass': 2.4, 'sand': 2.8}
_c = {}

def tex(name):
    if name not in _c:
        def ld(s, mode='RGB'):
            im = Image.open(os.path.join(PBR, '%s_%s.png' % (name, s))).convert(mode)
            return np.asarray(im.resize((256, 256), Image.LANCZOS), dtype=np.float32) / 255   # pre-filtered for minification
        _c[name] = (ld('albedo'), ld('normal') * 2 - 1, ld('orm'))
    return _c[name]

def samp(img, wx, wy, T):
    H, W = img.shape[:2]
    tx = (wx / T) % 1.0 * W; ty = (1 - ((wy / T) % 1.0)) * H
    co = np.stack([ty.ravel(), tx.ravel()])
    out = np.stack([map_coordinates(img[..., c], co, order=1, mode='wrap') for c in range(img.shape[2])], -1)
    return out.reshape(wx.shape + (img.shape[2],))

def land(kind, wx, wy):
    a, n, o = tex(kind); T = WSCALE[kind]
    al, nm, orm = samp(a, wx, wy, T), samp(n, wx, wy, T), samp(o, wx, wy, T)
    nm /= np.linalg.norm(nm, axis=-1, keepdims=True) + 1e-6
    s = np.einsum('...c,c->...', nm, LIGHT) / LIGHT[2]
    lit = al * np.clip(.93 + .8 * (s - 1), .6, 1.3)[..., None] * (.78 + .22 * orm[..., :1])
    l = lit.mean(-1, keepdims=True); lit = l + (lit - l) * 1.12
    return np.clip(lit, 0, 1)

_rng = np.random.RandomState(7)
WAVES = [(int(_rng.randint(-9, 10)), int(_rng.randint(-9, 10)), int(_rng.choice([-2, -1, 1, 2])), float(_rng.uniform(0, 6.28))) for _ in range(22)]
WAVES = [(kx, ky, m, ph) for kx, ky, m, ph in WAVES if 3 <= math.hypot(kx, ky) <= 11]   # fine ripples, no big blobs
P = 4.0  # world period (tiles)

def water(wx, wy, t, shallow=None):
    h = np.zeros_like(wx); gx = np.zeros_like(wx); gy = np.zeros_like(wx)
    for i, (kx, ky, m, ph) in enumerate(WAVES):
        amp = 1.0 / (1 + .08 * math.hypot(kx, ky)); th = 2 * math.pi * ((kx * wx + ky * wy) / P + m * t) + ph
        h += amp * np.sin(th); c = amp * np.cos(th) * 2 * math.pi / P; gx += c * kx; gy += c * ky
    n = np.stack([-gx * .16, -gy * .16, np.ones_like(h)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    Hh = LIGHT + np.array([0, 0, 1], np.float32); Hh /= np.linalg.norm(Hh)
    spec = np.clip(np.einsum('...c,c->...', n, Hh), 0, 1) ** 140
    k = np.clip(.5 + .13 * h, 0, 1)[..., None]
    deep, mid, lite = np.array([10, 34, 132]) / 255, np.array([26, 84, 192]) / 255, np.array([64, 142, 232]) / 255
    col = np.where(k < .5, deep + (mid - deep) * (k * 2), mid + (lite - mid) * ((k - .5) * 2))
    if shallow is not None:  # turquoise shallows near the coast
        col = col + (np.array([70, 175, 205]) / 255 - col) * shallow[..., None] * .75
    col = col + spec[..., None] * np.array([.75, .85, 1.0]) * 1.1
    return np.clip(col, 0, 1)

def render_tile(fn, i, j, ss=2):
    px = (np.arange(TW * ss) + .5) / ss; py = (np.arange(TH * ss) + .5) / ss
    PX, PY = np.meshgrid(px, py); dsx, dsy = PX - TW / 2, PY - TH / 2
    A = (i + j + 1) + dsx / 48; B = (i - j) + dsy / 24
    wx, wy = (A + B) / 2, (A - B) / 2
    rgb = fn(wx, wy); inside = (np.abs(dsx) / 48 + np.abs(dsy) / 24 <= 1).astype(np.float32)
    def box(a): return a.reshape(TH, ss, TW, ss, *a.shape[2:]).mean((1, 3))
    al = box(inside); col = box(rgb * inside[..., None]) / np.maximum(al[..., None], 1e-4)
    return np.dstack([np.clip(col, 0, 1), al])

def to_img(a): return Image.fromarray((a * 255 + .5).astype(np.uint8), 'RGBA')

def main():
    out = os.path.join(REPO, 'assets', 'terrain'); os.makedirs(out, exist_ok=True)
    prev = os.path.join(REPO, 'visual-preview', 'terrain'); os.makedirs(prev, exist_ok=True)
    for kind in ('grass', 'sand'):
        sheet = Image.new('RGBA', (TW * 4, TH * 4))
        for v in range(16): sheet.paste(to_img(render_tile(lambda x, y: land(kind, x, y), v % 4, v // 4)), ((v % 4) * TW, (v // 4) * TH))
        sheet.save(os.path.join(out, kind + '.png'), optimize=True)
    wsheet = Image.new('RGBA', (TW * 8, TH * 16))
    for v in range(16):
        for f in range(8):
            wsheet.paste(to_img(render_tile(lambda x, y, f=f: water(x, y, f / 8), v % 4, v // 4)), (f * TW, v * TH))
    wsheet.save(os.path.join(out, 'water.png'), optimize=True)
    json.dump(dict(tile=[TW, TH], grass=dict(sheet='grass.png', variants=16, layout='4x4 block'), sand=dict(sheet='sand.png', variants=16, layout='4x4 block'),
                   water=dict(sheet='water.png', frames=8, variants=16, fps=6, layout='columns = frames, rows = variants'),
                   note='Coast/transition tiles are not part of this graphics pass.'), open(os.path.join(out, 'terrain.json'), 'w'), indent=1)
    # preview: the three sheets on black
    pv = Image.new('RGB', (TW * 4 * 2 + TW * 8 + 40, TH * 16), (0, 0, 0)); x = 10
    for nm_ in ('grass', 'sand'):
        im = Image.open(os.path.join(out, nm_ + '.png')); pv.paste(im, (x, 10), im); x += TW * 4 + 10
    im = Image.open(os.path.join(out, 'water.png')); pv.paste(im, (x, 0), im)
    pv.crop((0, 0, pv.width, TH * 9)).save(os.path.join(prev, 'terrain_sheets.png'))
    print('terrain done')

if __name__ == '__main__': main()
