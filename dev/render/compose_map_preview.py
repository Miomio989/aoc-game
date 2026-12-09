#!/usr/bin/env python3
"""Compose a dev preview of the island from the packed assets + map JSON (same drawing rules as the web client).
   python3 compose_map_preview.py [out.png] [half_width_tiles]"""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
A = lambda *p: os.path.join(REPO, 'assets', *p)
mp = json.load(open(A('maps', 'lone_island.json'))); man = json.load(open(A('sprites', 'manifest.json')))
N = mp['size']; C = mp['center'][0]; R = int(sys.argv[2]) if len(sys.argv) > 2 else 24
tiles = [[int(c) for c in r] for r in mp['tiles']]; depth = [[int(c) for c in r] for r in mp['depth']]
TW, TH = 96, 48
def sheet(n): return Image.open(A('terrain', n + '.png')).convert('RGBA')
S = {k: sheet(k) for k in ('grass', 'sand', 'dirt', 'water_deep', 'water_mid', 'water_shallow', 'foam', 'wet', 'fringe')}
def cell(im, c, r, w=TW, h=TH): return im.crop((c * w, r * h, c * w + w, r * h + h))
def mask(i, j, pred):
    m = 0
    for b, (di, dj) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1))):
        if pred(i + di, j + dj): m |= 1 << b
    if m == 0:
        for k, (di, dj) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            if pred(i + di, j + dj): m = 16 + k; break
    return m
g = lambda i, j: tiles[i][j] if 0 <= i < N and 0 <= j < N else 0
W_, H_ = (2 * R + 2) * 96, (2 * R + 2) * 48 + 420
ox, oy = W_ // 2, 300
def scr(x, y): return ((x - C + y - C) * 48 + ox, (x - C - (y - C)) * 24 + oy + 24 * 0)
img = Image.new('RGBA', (W_, H_), (7, 16, 22, 255))
for i in range(C - R, C + R):
    for j in range(C - R, C + R):
        k = g(i, j); sx, sy = scr(i + .5, j + .5); pos = (int(sx - 48), int(sy - 24)); v = (i % 4) + 4 * (j % 4)
        if k == 0:
            lv = depth[i][j]; t = cell(S['water_' + ('deep', 'mid', 'shallow')[lv]], 0, v); img.alpha_composite(t, pos)
            m = mask(i, j, lambda a, b: g(a, b) != 0)
            if m: img.alpha_composite(cell(S['foam'], 0, m), pos)
        else:
            img.alpha_composite(cell(S[('', 'sand', 'grass', 'dirt')[k]], v % 4, v // 4), pos)
            if k == 1:
                m = mask(i, j, lambda a, b: g(a, b) == 0)
                if m: img.alpha_composite(cell(S['wet'], 0, m), pos)
                m = mask(i, j, lambda a, b: g(a, b) in (2, 3))
                if m: img.alpha_composite(cell(S['fringe'], 0, m), pos)
sprites = {}
def spr(base, anim):
    key = (base, anim)
    if key not in sprites:
        e = man['sprites'][base]; info = e['anims'].get(anim) or e['variants'].get(anim)
        sprites[key] = (Image.open(A('sprites', info['sheet'])).convert('RGBA'), Image.open(A('sprites', info['shadow'])).convert('RGBA'), e)
    return sprites[key]
items = []
for o in mp['objects']:
    if abs(o['x'] - C) > R or abs(o['y'] - C) > R: continue
    t = o['t']
    if t == 'unit': base, anim, fr, d = o['role'], o['anim'], 0, o['dir']
    elif t in ('oak', 'pine', 'palm', 'rocks', 'bush', 'deadtree'): base = t; anim = t + ('' if o['v'] == 0 else '_v%d' % o['v']); fr = 0; d = 0
    elif t == 'canoe': base, anim, fr, d = 'canoe', 'idle', 0, o.get('dir', 1)
    else: base, anim, fr, d = t, t, 0, 0
    if base not in man['sprites']: continue
    try: items.append(((o['x'] - o['y']) * 100 + o['x'], base, anim, fr, d, o))
    except KeyError: pass
items.sort(key=lambda r: r[0])
for _, base, anim, fr, d, o in items:
    try: col, sh, e = spr(base, anim)
    except Exception: continue
    fw, fh = e['frame']; fr = min(fr, col.width // fw - 1); box_ = (fr * fw, d * fh, fr * fw + fw, d * fh + fh)
    sx, sy = scr(o['x'], o['y']); pos = (int(sx - e['anchor'][0]), int(sy - e['anchor'][1]))
    img.alpha_composite(sh.crop(box_), pos); img.alpha_composite(col.crop(box_), pos)
# atmosphere: vignette + cold haze + faint grain
a = np.asarray(img.convert('RGB')).astype(np.float32) / 255; h, w = a.shape[:2]
yy, xx = np.mgrid[0:h, 0:w]; r = np.hypot((xx - w / 2) / (w / 2), (yy - h * .48) / (h / 2)); vig = np.clip(1 - .55 * r ** 2.2, .25, 1)[..., None]
a = a * vig + np.array([.01, .03, .05]) * (1 - vig) * .7
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, 'visual-preview', 'scene_mock_start.png')
im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)); bb = im.getbbox(); im.save(out, optimize=True); print('saved', out, im.size)
