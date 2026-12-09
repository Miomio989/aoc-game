#!/usr/bin/env python3
"""
Hard-coded large map: 'Lone Island' -- 240x240 tiles (AoE 'Huge/Gigantic' scale), empty sea, one small island in the middle.
Writes assets/maps/lone_island.json  (tile layer + depth levels + objects + start units) and a minimap PNG.
World coordinates: tile (i,j) spans [i,i+1]x[j,j+1];  screen: sx=(x+y)*48, sy=(x-y)*24  (+x lower-right, +y upper-right).
tile kinds: 0 water, 1 sand, 2 grass, 3 dirt
"""
import json, math, os, random
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
N = 240; C = N // 2; rng = random.Random(1994); nrng = np.random.RandomState(5)
ph = [rng.uniform(0, 6.28) for _ in range(6)]
ii, jj = np.meshgrid(np.arange(N) + .5, np.arange(N) + .5, indexing='ij')
dx, dy = ii - C, jj - C; dist = np.hypot(dx, dy); ang = np.arctan2(dy, dx)
rad = 14.5 + 2.6 * np.sin(2 * ang + ph[0]) + 1.9 * np.sin(3 * ang + ph[1]) + 1.1 * np.sin(5 * ang + ph[2]) + .6 * np.sin(8 * ang + ph[3])
rad = rad + gaussian_filter(nrng.randn(N, N), 2.2) * 5.5                      # ragged coast
land = dist < rad
kind = np.zeros((N, N), np.uint8)
d_in = distance_transform_edt(land)                                           # tiles to the sea
kind[land] = 1
kind[land & (d_in > 2.6 + gaussian_filter(nrng.randn(N, N), 1.5) * 1.6)] = 2    # grass interior, sand rim
kind[(np.hypot(dx - .5, dy - .5) < 5.6) & (kind == 2)] = 3                    # packed earth around the Town Center
d_sea = distance_transform_edt(~land)
depth = np.where(d_sea <= 2, 2, np.where(d_sea <= 6, 1, 0)).astype(np.uint8)  # 2 shallow, 1 mid, 0 deep

objs = []; used = []
def free(x, y, r):
    return all(math.hypot(x - ux, y - uy) >= r + ur for ux, uy, ur in used)
def on(x, y, kinds): 
    i, j = int(x), int(y); return 0 <= i < N and 0 <= j < N and kind[i, j] in kinds
def put(t, x, y, r, v=0, **kw):
    objs.append(dict(t=t, v=v, x=round(x, 2), y=round(y, 2), **kw)); used.append((x, y, r))
def scatter(t, n, kinds, rmin, rmax, r, variants=(0,), zone=None, tries=4000, **kw):
    k = 0
    for _ in range(tries):
        if k >= n: break
        a = rng.uniform(0, 6.28); d = rng.uniform(rmin, rmax); x, y = C + d * math.cos(a), C + d * math.sin(a)
        if zone and not zone(x, y): continue
        if on(x, y, kinds) and (d_in[int(x), int(y)] >= kw.pop('min_in', 0) if False else True) and free(x, y, r): put(t, x, y, r, rng.choice(variants)); k += 1

# --- Blue player base ------------------------------------------------------------------------
put('towncenter', C, C, 2.9)
put('house', C - 7.5, C + 4.0, 1.5); put('house', C - 8.2, C - 0.5, 1.5); put('house', C + 6.8, C + 5.5, 1.5)
put('granary', C + 8.0, C - 4.5, 2.2); put('storagepit', C + 1.0, C + 8.8, 2.2); put('barracks', C - 3.5, C - 8.8, 2.4)
# dock on the south-west (screen lower-left, world -y) coast with the pier pointing out to sea
dxw = C - 4.0; yy = C
while on(dxw, yy, (1, 2, 3)): yy -= .25
put('dock', dxw, yy + 1.15, 2.4); put('canoe', dxw - 3.0, yy - 1.6, .8, 0, dir=1); put('canoe', dxw + 2.8, yy - 3.6, .8, 0, dir=7)
# resources
for cx, cy, n in ((C + 6.0, C - 9.5, 7), (C - 10.5, C + 8.0, 6)):                  # berry patches
    for _ in range(n): put('bush', cx + rng.uniform(-1.6, 1.6), cy + rng.uniform(-1.6, 1.6), .45, rng.choice((0, 1)))
put('stonemine', C + 11.5, C + 7.5, 1.0); put('stonemine', C + 12.5, C + 9.5, 1.0); put('goldmine', C - 12.5, C - 5.5, 1.0); put('goldmine', C - 11.0, C - 7.8, 1.0)
for _ in range(4): put('rocks', C + rng.uniform(-13, 13), C + rng.uniform(-13, 13), .6, rng.randrange(3)) if False else None
scatter('rocks', 9, (1, 2), 6, 15, .7, (0, 1, 2))
# forests: palms on the sand rim, mixed woods inland
scatter('palm', 26, (1,), 8, 18, .8, (0, 1, 2))
for cx, cy, kinds in ((C - 3, C + 13, ('oak', 'olive')), (C + 12, C + 11.5, ('pine', 'cypress')), (C - 13, C + 1, ('pine', 'oak')), (C + 2, C - 13, ('oak', 'cypress', 'olive')), (C + 13, C - 3, ('pine',))):
    for _ in range(22):
        a = rng.uniform(0, 6.28); d = abs(rng.gauss(0, 3.0)); x, y = cx + d * math.cos(a), cy + d * math.sin(a); t = rng.choice(kinds)
        if on(x, y, (2,)) and free(x, y, .85): put(t, x, y, .85, rng.choice((0, 1)) if t in ('oak', 'pine', 'deadtree') else 0)
scatter('deadtree', 4, (1, 2), 10, 17, .9, (0, 1)); scatter('stump', 6, (2,), 4, 14, .35)
for _ in range(14):                                                              # reeds on the shore
    a = rng.uniform(0, 6.28)
    for d in np.arange(10, 24, .5):
        x, y = C + d * math.cos(a), C + d * math.sin(a)
        if on(x, y, (1,)) and d_sea[int(x), int(y)] < 1.9 and free(x, y, .5): put('reeds', x, y, .5); break
# --- start units ---------------------------------------------------------------------------------
def unit(role, x, y, dr, anim='idle'): objs.append(dict(t='unit', role=role, x=x, y=y, dir=dr, anim=anim))
unit('villager', C - 3.2, C + 3.8, 1); unit('villager', C + 3.8, C + 3.1, 7); unit('villager', C - 4.2, C + 5.0, 2, 'attack')
unit('builder', C - 6.0, C + 6.8, 5, 'build'); unit('lumberjack', C - 3.4, C + 11.2, 6, 'chop'); unit('lumberjack', C + 10.5, C + 10.4, 2, 'walk')
unit('forager', C + 5.8, C - 8.0, 3, 'gather'); unit('forager', C + 7.4, C - 10.4, 0, 'walk'); unit('hunter', C + 9.5, C - 1.0, 6, 'hunt'); unit('hunter', C - 9.5, C + 4.6, 4, 'idle')
unit('fisher', dxw + 1.2, yy + 1.6, 3, 'fish'); unit('villager', C + 2.0, C - 5.8, 4, 'walk')
for k in range(4): unit('clubman', C - 1.5 + k * 1.15, C - 4.8 + k * -.15, 0, 'idle' if k != 2 else 'attack')
unit('clubman', C + 5.2, C - 3.0, 5, 'walk')

out = os.path.join(REPO, 'assets', 'maps'); os.makedirs(out, exist_ok=True)
json.dump(dict(name='Lone Island', size=N, center=[C, C], players=1, kinds=['water', 'sand', 'grass', 'dirt'],
               tiles=[''.join(str(v) for v in row) for row in kind], depth=[''.join(str(v) for v in row) for row in depth], objects=objs),
          open(os.path.join(out, 'lone_island.json'), 'w'), separators=(',', ':'))
pal = np.array([[10, 28, 38], [118, 108, 96], [52, 72, 40], [86, 66, 50]], np.uint8); img = pal[kind]
for o in objs:
    if o['t'] in ('towncenter', 'house', 'granary', 'storagepit', 'barracks', 'dock'): img[max(0, int(o['x']) - 1):int(o['x']) + 2, max(0, int(o['y']) - 1):int(o['y']) + 2] = (70, 120, 220)
Image.fromarray(img.transpose(1, 0, 2)).resize((N * 2, N * 2), Image.NEAREST).save(os.path.join(out, 'lone_island_minimap.png'))
print('map', N, 'land tiles', int(land.sum()), 'objects', len(objs), 'island radius ~', round(float(np.sqrt(land.sum() / math.pi)), 1))
