#!/usr/bin/env python3
"""
Dev preview: assemble a 1366x768 mock of the Stone Age start island from the PACKED spritesheets + terrain shader.
Used to check scale, lighting consistency, shadows and palette against the reference mock-ups (not part of the game).
Output: visual-preview/scene_mock_start.png
"""
import json, math, os, sys
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(HERE, '..', 'terrain'))
import make_terrain as T

SPR = os.path.join(REPO, 'assets', 'sprites'); _mp = os.path.join(SPR, 'manifest.json'); man = json.load(open(_mp))['sprites'] if os.path.exists(_mp) else {}
W, H, OX, OY, C = 1366, 768, 11, 394, 7.0
DIRS = ['S', 'SW', 'W', 'NW', 'N', 'NE', 'E', 'SE']
_img = {}
def img(n):
    if n not in _img: _img[n] = Image.open(os.path.join(SPR, n))
    return _img[n]
def to_world(sx, sy):  # inverse of sx=(x+y)*48+OX, sy=(x-y)*24+OY
    a = (sx - OX) / 48; b = (sy - OY) / 24; return (a + b) / 2, (a - b) / 2
def to_screen(x, y): return OX + (x + y) * 48, OY + (x - y) * 24

def field(x, y):
    n = (np.sin(x * .9 + 1) + np.sin(y * 1.1 + 2) + .6 * np.sin((x + y) * 1.7) + .5 * np.sin((x - y) * 2.1 + 1)) / 3.1
    return np.hypot(x - C, y - C) * (1 + .13 * n) + .35 * n

def ground():
    sx, sy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32)); x, y = to_world(sx + .5, sy + .5)
    d = field(x, y); ss = lambda e0, e1, v: np.clip((v - e0) / (e1 - e0), 0, 1)
    w_water = ss(5.42, 5.58, d); w_sand = ss(3.7, 4.4, d)
    n2 = (np.sin(x * 2.3) * np.sin(y * 2.9) + np.sin(x * 4.1 + y * 3.3)) * .08
    w_sand = np.clip(w_sand + n2 + ss(1.0, .3, np.hypot(x - C, y - C)) * .0, 0, 1)
    g, s_ = T.land('grass', x, y), T.land('sand', x, y)
    land = g * (1 - w_sand[..., None]) + s_ * w_sand[..., None]
    shallow = np.clip(1 - np.abs(d - 5.45) / .75, 0, 1) * (d > 5.2)
    wat = T.water(x, y, 0, shallow=shallow)
    shore = np.clip(1 - np.abs(d - 5.5) / .09, 0, 1) * .55   # wet sand / foam line
    col = land * (1 - w_water[..., None]) + wat * w_water[..., None]
    col = col + (np.array([.95, .97, 1.0]) - col) * shore[..., None] * (1 - ss(5.5, 5.62, d))[..., None] * 0
    inside = (np.abs(x - C) <= C) & (np.abs(y - C) <= C)
    col = col * inside[..., None]
    return Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8)), d

def frame(sheet, d, f, size): return img(sheet).crop((f * size[0], d * size[1], (f + 1) * size[0], (f + 1) * size[1])).convert('RGBA') if True else None

def main():
    canvas, d = ground(); items = []
    vil = man['villager']; fw = tuple(vil['frame']); an = vil['anchor']
    def add(kind, x, y, variant='', d=0, anim='static', f=0): items.append((x - y, kind, x, y, variant, d, anim, f))
    add('towncenter', 7, 7)
    for (x, y, dr, an_, f) in [(5.7, 6.4, 0, 'idle', 2), (8.5, 7.7, 6, 'walk', 3), (6.1, 8.9, 1, 'walk', 8), (9.7, 5.4, 2, 'work', 4), (4.6, 4.9, 3, 'idle', 5)]:
        add('villager', x, y, d=dr, anim=an_, f=f)
    import random; rnd = random.Random(5)
    for k in range(14):
        a = 2 * math.pi * k / 14 + rnd.uniform(-.2, .2); r = rnd.uniform(4.0, 5.0)
        x, y = C + r * math.cos(a), C + r * math.sin(a)
        if field(np.array(x), np.array(y)) < 5.0: add('palm', x, y, variant='palm' + ('' if k % 3 == 0 else '_v%d' % (k % 3)))
    for (x, y, v) in [(4.2, 9.6, ''), (10.2, 3.9, '_v1'), (3.8, 5.2, '_v2'), (9.4, 10.1, '')]: add('rocks', x, y, variant='rocks' + v)
    for (x, y, v) in [(9.9, 5.0, ''), (10.45, 5.5, '_v1'), (9.6, 5.75, ''), (8.6, 4.5, '_v1')]: add('bush', x, y, variant='bush' + v)
    add('hut', 10.0, 8.9, variant='hut'); add('hut', 4.5, 8.3, variant='hut')
    for k in range(10):  # a few extra grass-sand scatter rocks
        a = rnd.uniform(0, 6.28); r = rnd.uniform(2.6, 4.6); x, y = C + r * math.cos(a), C + r * math.sin(a)
        if field(np.array(x), np.array(y)) < 5.0 and rnd.random() < .5: add('rocks', x, y, variant='rocks_v2')
    items.sort(key=lambda t: t[0])
    def spec(kind, variant, d, anim, f):
        s = man[kind]
        if anim == 'static': v = s['variants'][variant or kind]; return v, 0, 0
        a = s['anims'][anim]; return a, d, f
    layers = []
    for _, kind, x, y, variant, d_, anim, f in items:
        info, dd, ff = spec(kind, variant, d_, anim, f); s = man[kind]; size = tuple(s['frame']); anc = s['anchor']
        sx, sy = to_screen(x, y); pos = (int(round(sx - anc[0])), int(round(sy - anc[1])))
        cr = lambda n: img(n).crop((ff * size[0], dd * size[1], (ff + 1) * size[0], (dd + 1) * size[1])).convert('RGBA')
        layers.append((pos, cr(info['shadow']), cr(info['sheet'])))
    black = Image.new('RGB', (W, H))
    for pos, sh, _ in layers: canvas.paste((0, 0, 0), pos, sh.getchannel('A'))   # all shadows first (ground layer)
    for pos, _, col in layers: canvas.paste(col.convert('RGB'), pos, col.getchannel('A'))
    out = os.path.join(REPO, 'visual-preview', 'scene_mock_start.png'); canvas.save(out); print('saved', out)

if __name__ == '__main__': main()
