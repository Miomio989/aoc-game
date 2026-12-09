#!/usr/bin/env python3
"""
MBSE Texture Lab  --  vector master -> raster processing -> PBR set
====================================================================
Every material is authored as *vector art* (SVG paths, bezier strokes, Voronoi
cells, SVG filter primitives such as feTurbulence) by a seeded generator.
The same vector shape list is emitted three times (colour / height / roughness
channels) so all maps are perfectly coherent.  The SVGs are rasterised by
resvg (Rust, full SVG-filter support) and then pushed through a raster
processing stage (numpy / scipy): height smoothing, tangent-space normal map,
multi-scale cavity AO, painterly grading + unsharp mask, packing to ORM.

Outputs (dev/textures/pbr/):
    <mat>_albedo.png   sRGB (RGBA for alpha-cards)
    <mat>_normal.png   OpenGL tangent-space normal
    <mat>_orm.png      R = ambient occlusion, G = roughness, B = metallic
    <mat>_height.png   8-bit height
Vector masters: dev/textures/svg/<mat>_color.svg

Usage:  python3 gen_textures.py [material ...]
"""
import math, os, random, subprocess, sys
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.spatial import Voronoi

HERE = os.path.dirname(os.path.abspath(__file__))
SVG_DIR = os.path.join(HERE, 'svg')
PBR_DIR = os.path.join(HERE, 'pbr')
PREV_DIR = os.path.abspath(os.path.join(HERE, '..', '..', 'visual-preview', 'textures'))
N = 512

# ----------------------------------------------------------------- colour utils
def h2r(c):
    c = c.lstrip('#'); return [int(c[i:i + 2], 16) for i in (0, 2, 4)]
def r2h(rgb): return '#%02x%02x%02x' % tuple(max(0, min(255, int(round(v)))) for v in rgb)
def mix(a, b, t):
    A, B = h2r(a), h2r(b); return r2h([A[i] + (B[i] - A[i]) * t for i in range(3)])
def jit(c, rng, amt=14):
    d = rng.uniform(-amt, amt)  # mostly luminance jitter, tiny chroma jitter (keeps palettes coherent)
    return r2h([v + d + rng.uniform(-amt, amt) * .2 for v in h2r(c)])
def gray(v):
    g = int(max(0, min(1, v)) * 255 + .5); return 'rgb(%d,%d,%d)' % (g, g, g)
def pick(rng, pal): return pal[rng.randrange(len(pal))]

def smooth(pts, closed=False):
    """Catmull-Rom -> cubic bezier path through points."""
    n = len(pts)
    P = (lambda i: pts[i % n]) if closed else (lambda i: pts[max(0, min(n - 1, i))])
    d = 'M%.1f %.1f' % pts[0]
    for i in range(n if closed else n - 1):
        p0, p1, p2, p3 = P(i - 1), P(i), P(i + 1), P(i + 2)
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += 'C%.1f %.1f %.1f %.1f %.1f %.1f' % (c1 + c2 + p2)
    return d + ('Z' if closed else '')

def bbox(pts, m=0):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    return (min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m)

def poly_d(pts): return 'M' + 'L'.join('%.1f %.1f' % p for p in pts) + 'Z'

# ----------------------------------------------------------------- vector canvas
class Canvas:
    """Ordered list of items; each item holds the SVG fragment for 3 channels."""
    def __init__(s, w=N, h=N, base='#808080', hbase=.5, rbase=.8, tile=True, transparent=False):
        s.w, s.h, s.tile, s.transparent = w, h, tile, transparent
        s.base, s.hbase, s.rbase = base, hbase, rbase
        s.items, s.defs, s.nid = [], [[], [], []], 0

    # -- SVG filter based layers (raster-ish vector ops) -----------------------
    def noise(s, freq, octv, seed, color, hv=None, rv=None, gain=3.0, off=-1.2, op=1.0, kind='fractalNoise'):
        s.nid += 1; k = s.nid
        def one(col, ch):
            if col is None: return ''
            r, g, b = [v / 255 for v in (col if isinstance(col, list) else h2r(col))]
            fid = 'n%d_%d' % (k, ch)
            s.defs[ch].append('<filter id="%s" x="0" y="0" width="%d" height="%d" filterUnits="userSpaceOnUse" '
                              'color-interpolation-filters="sRGB"><feTurbulence type="%s" baseFrequency="%s" numOctaves="%d" '
                              'seed="%d" stitchTiles="stitch"/><feColorMatrix type="matrix" '
                              'values="0 0 0 0 %.4f 0 0 0 0 %.4f 0 0 0 0 %.4f %.3f 0 0 0 %.3f"/></filter>'
                              % (fid, s.w, s.h, kind, freq, octv, seed, r, g, b, gain, off))
            return '<rect width="%d" height="%d" filter="url(#%s)" opacity="%.3f"/>' % (s.w, s.h, fid, op)
        gv = lambda v: None if v is None else [int(max(0, min(1, v)) * 255)] * 3
        s.items.append((one(color, 0), one(gv(hv), 1), one(gv(rv), 2)))

    # -- vector shapes (auto wrapped for seamless tiling) ----------------------
    def add(s, tag, attrs, bb, fill=None, stroke=None, sw=1.0, h=.5, r=None, op=1.0, hop=None, cap='round'):
        offs = [(0, 0)]
        if s.tile:
            xs = [0] + ([s.w] if bb[0] < 0 else []) + ([-s.w] if bb[2] > s.w else [])
            ys = [0] + ([s.h] if bb[1] < 0 else []) + ([-s.h] if bb[3] > s.h else [])
            offs = [(x, y) for x in xs for y in ys]
        hop = op if hop is None else hop
        def el(f, st, o, t):
            a = 'fill="%s"' % f if f else 'fill="none"'
            if st: a += ' stroke="%s" stroke-width="%.2f" stroke-linecap="%s" stroke-linejoin="round"' % (st, sw, cap)
            return '<%s %s %s opacity="%.3f"%s/>' % (tag, attrs, a, o, t)
        for dx, dy in offs:
            t = ' transform="translate(%d %d)"' % (dx, dy) if (dx or dy) else ''
            if 'transform=' in attrs and t:  # wrap in a group instead of double transform
                wrap = lambda e: '<g%s>%s</g>' % (t, e.replace(t, ''))
            else:
                wrap = lambda e: e
            tt = '' if 'transform=' in attrs else t
            c = el(fill, stroke, op, tt)
            hh = el(gray(h) if fill else None, gray(h) if stroke else None, hop, tt)
            rr = el(gray(r) if fill else None, gray(r) if stroke else None, op, tt) if r is not None else ''
            if tt == '' and t:
                c, hh, rr = ['<g%s>%s</g>' % (t, e) if e else e for e in (c, hh, rr)]
            s.items.append((c, hh, rr))

    def path(s, pts, closed=False, **kw):
        s.add('path', 'd="%s"' % smooth(pts, closed), bbox(pts, kw.get('sw', 1) / 2 + 1), **kw)
    def poly(s, pts, **kw):
        s.add('path', 'd="%s"' % poly_d(pts), bbox(pts, kw.get('sw', 1) / 2 + 1), **kw)
    def ellipse(s, cx, cy, rx, ry, rot=0, **kw):
        m = max(rx, ry) + kw.get('sw', 1)
        s.add('ellipse', 'cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" transform="rotate(%.1f %.1f %.1f)"'
              % (cx, cy, rx, ry, rot, cx, cy), (cx - m, cy - m, cx + m, cy + m), **kw)
    def line(s, x1, y1, x2, y2, **kw):
        s.add('line', 'x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"' % (x1, y1, x2, y2),
              bbox([(x1, y1), (x2, y2)], kw.get('sw', 1)), **kw)
    def rect(s, x, y, rw, rh, **kw):
        s.add('rect', 'x="%.1f" y="%.1f" width="%.1f" height="%.1f"' % (x, y, rw, rh), (x, y, x + rw, y + rh), **kw)
    def gradient(s, gid, x1, y1, x2, y2, stops):
        st = ''.join('<stop offset="%.2f" stop-color="%s"/>' % (o, c) for o, c in stops)
        g = ('<linearGradient id="%s" gradientUnits="userSpaceOnUse" x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f">%s'
             '</linearGradient>' % (gid, x1, y1, x2, y2, st))
        for ch in range(3): s.defs[ch].append(g)

    def svg(s, which):
        base = [None if s.transparent else s.base, gray(s.hbase), gray(s.rbase)][which]
        defs = ''.join(s.defs[which])
        body = ''.join(it[which] for it in s.items)
        bg = '<rect width="%d" height="%d" fill="%s"/>' % (s.w, s.h, base) if base else ''
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
                '<defs>%s</defs>%s%s</svg>' % (s.w, s.h, s.w, s.h, defs, bg, body))

# ----------------------------------------------------------------- helpers
def periodic_wave(rng, y0, amp, ks=(2, 3, 4), step=16, w=N):
    ph = [rng.uniform(0, 6.283) for _ in ks]; am = [amp * rng.uniform(.4, 1) / (i + 1) for i in range(len(ks))]
    return [(x, y0 + sum(a * math.sin(2 * math.pi * k * x / w + p) for a, k, p in zip(am, ks, ph)))
            for x in range(0, w + 1, step)]

def voronoi_cells(rng, n, size=N, jitter=.8):
    g = int(math.sqrt(n)); pts = []
    for i in range(g):
        for j in range(g):
            pts.append(((i + .5 + rng.uniform(-jitter, jitter) / 2) * size / g, (j + .5 + rng.uniform(-jitter, jitter) / 2) * size / g))
    allp = []
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for p in pts: allp.append((p[0] + dx * size, p[1] + dy * size))
    vor = Voronoi(np.array(allp))
    base = 4 * len(pts)  # offset of the (0,0) copy
    cells = []
    for i, p in enumerate(pts):
        reg = vor.regions[vor.point_region[base + i]]
        if -1 in reg or not reg: continue
        poly_ = [tuple(vor.vertices[v]) for v in reg]
        cx = sum(q[0] for q in poly_) / len(poly_); cy = sum(q[1] for q in poly_) / len(poly_)
        poly_.sort(key=lambda q: math.atan2(q[1] - cy, q[0] - cx))
        cells.append(((cx, cy), poly_))
    return cells

def shrink(poly_, c, f): return [(c[0] + (x - c[0]) * f, c[1] + (y - c[1]) * f) for x, y in poly_]

# ================================================================= MATERIALS
def m_sand(rng):
    c = Canvas(base='#D9A46F', hbase=.5, rbase=.93)
    c.noise(.006, 5, 11, '#B2763F', .30, .95, gain=3.2, off=-1.15, op=.55)
    c.noise(.011, 4, 23, '#F3D29C', .75, .85, gain=3.0, off=-1.25, op=.55)
    c.noise(.045, 3, 17, '#8A5A2E', .4, .95, gain=3.4, off=-1.5, op=.5)     # packed-earth speckle
    c.noise(.07, 2, 19, '#FFE2B0', .7, .8, gain=3.4, off=-1.6, op=.45)
    for _ in range(26):  # very soft wind ripples (kept subtle so the ground never reads as planks)
        y0 = rng.uniform(0, N); pts = periodic_wave(rng, y0, rng.uniform(5, 14), ks=(1, 2, 3))
        w = rng.uniform(1.5, 3.2)
        c.path([(x, y + w * .9) for x, y in pts], stroke='#A66E3C', sw=w, h=.44, op=.14)
        c.path(pts, stroke='#F1CC96', sw=w, h=.57, op=.2)
    pal = ['#9C7A58', '#B59168', '#7E6247', '#C8A47C', '#8A8579', '#6E5A47']
    for _ in range(170):  # pebbles
        x, y = rng.uniform(0, N), rng.uniform(0, N); rx = rng.uniform(2, 6.5); ry = rx * rng.uniform(.55, .9)
        a = rng.uniform(0, 180); col = jit(pick(rng, pal), rng, 10)
        c.ellipse(x + 1.5, y + 2, rx, ry, a, fill='#5B3C22', h=.2, op=.45, hop=.01)
        c.ellipse(x, y, rx, ry, a, fill=col, h=.75, r=.7)
        c.ellipse(x - rx * .25, y - ry * .3, rx * .5, ry * .4, a, fill=mix(col, '#FFFFFF', .35), h=.9, op=.6)
    for _ in range(60):  # tiny shell / quartz glints
        x, y = rng.uniform(0, N), rng.uniform(0, N)
        c.ellipse(x, y, rng.uniform(1, 2.2), rng.uniform(.8, 1.4), rng.uniform(0, 180), fill='#FFF3DA', h=.85, r=.55, op=.8)
    c.noise(.9, 2, 5, '#6B4423', .5, .9, gain=4, off=-1.9, op=.22)
    return c, dict(nstr=5, sat=1.28, con=1.12, rough=1.0)

def m_grass(rng):
    c = Canvas(base='#4A8A27', hbase=.4, rbase=.85)
    c.noise(.008, 5, 31, '#2E6420', .2, .9, gain=3.2, off=-1.2, op=.7)
    c.noise(.013, 4, 41, '#86B83E', .8, .8, gain=3.0, off=-1.3, op=.55)
    pal_d = ['#2B5E1B', '#34701F', '#2F6A24', '#3B7A21']
    pal_m = ['#4E9A2A', '#5BA62E', '#46902A', '#67AE32']
    pal_l = ['#86C040', '#A3D14F', '#78B53A', '#B9DA62', '#C9D860']
    pal_dry = ['#B5A24A', '#C4A95A', '#9E8F3E']
    def blades(n, pal, hv, lmin, lmax, sw):
        for _ in range(n):
            x, y = rng.uniform(0, N), rng.uniform(0, N); L = rng.uniform(lmin, lmax)
            a = math.radians(rng.uniform(-62, 62)); bend = rng.uniform(-.5, .5)
            tx, ty = x + math.sin(a) * L, y - math.cos(a) * L
            cx, cy = x + math.sin(a + bend) * L * .55, y - math.cos(a + bend) * L * .55
            col = jit(pick(rng, pal), rng, 8)
            c.add('path', 'd="M%.1f %.1f Q%.1f %.1f %.1f %.1f"' % (x, y, cx, cy, tx, ty),
                  bbox([(x, y), (tx, ty), (cx, cy)], sw[1]), stroke=col, sw=rng.uniform(*sw), h=hv + rng.uniform(-.08, .08), r=.8)
    blades(2600, pal_d, .35, 10, 22, (1.6, 2.6))
    blades(2000, pal_m, .55, 10, 24, (1.4, 2.4))
    blades(1500, pal_l, .85, 8, 20, (1.2, 2.0))
    blades(160, pal_dry, .7, 10, 24, (1.2, 1.8))
    for _ in range(46):  # tiny clover / flower dots
        x, y = rng.uniform(0, N), rng.uniform(0, N)
        col = pick(rng, ['#F5F0D0', '#F2D24A', '#E58AA8', '#FFFFFF'])
        c.ellipse(x, y, 1.8, 1.5, 0, fill=col, h=.95, r=.5, op=.9)
    return c, dict(nstr=7, sat=1.10, con=1.08, rough=1.0, ao=1.3)

def m_rock(rng, pal=None, cells=30, name='rock'):
    pal = pal or ['#8B8176', '#7D746A', '#9A8F82', '#6F675E', '#A39787', '#857A6D']
    c = Canvas(base='#4A433D', hbase=.3, rbase=.82)
    c.noise(.012, 5, 51, '#2F2A26', .2, .9, gain=3.0, off=-1.1, op=.6)
    for ctr, poly_ in voronoi_cells(rng, cells, jitter=.9):
        col = jit(pick(rng, pal), rng, 10); hv = rng.uniform(.5, .8)
        c.poly(poly_, fill=mix(col, '#2A2420', .22), h=.3, r=.9)
        face = shrink(poly_, ctr, .95)
        c.poly(face, fill=col, h=hv, r=rng.uniform(.7, .88))
        hl = shrink(poly_, (ctr[0] + 8, ctr[1] + 8), .55)  # facet catching the light (top-left)
        c.poly([(x - 6, y - 7) for x, y in hl], fill=mix(col, '#FFF1D8', .30), h=hv + .1, op=.38)
        c.poly([(x + 7, y + 8) for x, y in shrink(poly_, ctr, .6)], fill='#241E1A', h=hv - .1, op=.16)
    for _ in range(26):  # fracture lines
        x, y = rng.uniform(0, N), rng.uniform(0, N); pts = [(x, y)]
        a = rng.uniform(0, 6.28)
        for _ in range(rng.randint(3, 6)):
            a += rng.uniform(-.7, .7); x += math.cos(a) * rng.uniform(14, 30); y += math.sin(a) * rng.uniform(14, 30); pts.append((x, y))
        c.path(pts, stroke='#1F1A17', sw=rng.uniform(1, 2.2), h=.05, op=.7, r=.95)
    if name == 'rock':
        for _ in range(16):  # lichen / moss
            x, y = rng.uniform(0, N), rng.uniform(0, N)
            for _ in range(rng.randint(5, 10)):
                c.ellipse(x + rng.uniform(-14, 14), y + rng.uniform(-14, 14), rng.uniform(2, 6), rng.uniform(2, 5), 0,
                          fill=pick(rng, ['#9DA14E', '#7E9142', '#B9B25A']), h=.8, r=.9, op=.6)
    # organic breakup so the cells never read as paving: strata + weathering + grain
    c.noise(.004, 5, 57, '#1d1815', .3, .9, gain=3.5, off=-1.35, op=.55)
    c.noise(.02, 5, 58, '#C9BBA3', .8, .75, gain=3.2, off=-1.45, op=.38)
    c.noise(.7, 3, 9, '#FFFFFF', .7, .7, gain=3, off=-1.5, op=.14)
    return c, dict(nstr=10, sat=1.05, con=1.12, rough=1.0, ao=1.6)

def m_flint(rng):
    c, cfg = m_rock(rng, pal=['#4E5560', '#3F4650', '#5C6572', '#343B45', '#6B7482'], cells=48, name='flint')
    cfg.update(rough=.45, sat=1.15, con=1.2); return c, cfg

def m_palm_trunk(rng):
    c = Canvas(base='#8A6C4C', hbase=.5, rbase=.85)
    c.noise(.02, 4, 61, '#4A3524', .3, .9, gain=3, off=-1.2, op=.5)
    for _ in range(260):  # fibres
        x = rng.uniform(0, N); y = rng.uniform(0, N); L = rng.uniform(40, 160)
        pts = [(x + math.sin(t * 2) * 2, y + t * L / 4) for t in range(5)]
        c.path(pts, stroke=jit(pick(rng, ['#6E543A', '#A98B63', '#5A432C', '#BFA27A']), rng, 8),
               sw=rng.uniform(1, 3.2), h=rng.uniform(.4, .7), op=.55)
    step = 32
    for i in range(N // step):  # leaf-scar rings
        y0 = i * step + rng.uniform(-3, 3); pts = periodic_wave(rng, y0, 3, ks=(3, 5, 7), step=16)
        c.path([(x, y + 9) for x, y in pts], stroke='#3A281A', sw=13, h=.12, op=.85, r=.95)
        c.path([(x, y + 3) for x, y in pts], stroke='#5A4129', sw=6, h=.2, op=.7)
        c.path([(x, y - 7) for x, y in pts], stroke='#C9AE84', sw=6, h=.95, op=.8, r=.7)
        for _ in range(26):  # little scar flecks
            x = rng.uniform(0, N); c.ellipse(x, y0 + rng.uniform(-2, 8), rng.uniform(3, 7), rng.uniform(1.5, 3), rng.uniform(-10, 10),
                                           fill='#33241A', h=.1, op=.6)
    c.noise(.5, 3, 7, '#000000', .5, .9, gain=3, off=-1.5, op=.18)
    return c, dict(nstr=9, sat=1.1, con=1.1, rough=1.0, ao=1.5)

def m_wood(rng):
    c = Canvas(base='#8E5F35', hbase=.5, rbase=.8)
    c.noise(.015, 4, 71, '#5A3517', .35, .9, gain=3, off=-1.1, op=.55)
    c.noise(.02, 3, 72, '#C99560', .65, .8, gain=3, off=-1.3, op=.35)
    for _ in range(150):  # grain
        x = rng.uniform(0, N); pts = []
        ph = rng.uniform(0, 6.28); k = rng.choice([1, 2, 3]); am = rng.uniform(2, 9)
        for yy in range(0, N + 1, 16): pts.append((x + am * math.sin(2 * math.pi * k * yy / N + ph), yy))
        dark = rng.random() < .55
        c.path(pts, stroke='#573415' if dark else '#B88553', sw=rng.uniform(1, 3.4), h=.25 if dark else .75, op=.5, r=.85)
    for _ in range(4):  # knots
        x, y = rng.uniform(40, N - 40), rng.uniform(40, N - 40)
        for i, (rx, ry) in enumerate([(26, 15), (20, 11), (14, 8), (8, 4.5), (4, 2.2)]):
            c.ellipse(x, y, rx, ry, 0, stroke='#4B2C12' if i % 2 == 0 else '#A87642', sw=2.2, fill='#7A4A24' if i == 4 else None,
                      h=.2 + .1 * i, op=.8)
    return c, dict(nstr=8, sat=1.08, con=1.1, rough=.95, ao=1.2)

def m_skin(rng):
    c = Canvas(base='#C98F61', hbase=.5, rbase=.52)
    c.noise(.012, 4, 81, '#E6AE7E', .55, .5, gain=3, off=-1.25, op=.6)
    c.noise(.02, 4, 82, '#9A6240', .45, .55, gain=3, off=-1.2, op=.5)
    c.noise(.015, 3, 83, '#D77B5F', .5, .5, gain=3, off=-1.5, op=.25)  # ruddy blush zones
    c.noise(.9, 2, 84, '#6B3F27', .35, .6, gain=4, off=-1.9, op=.20)   # pores
    for _ in range(60):
        x, y = rng.uniform(0, N), rng.uniform(0, N)
        c.ellipse(x, y, rng.uniform(1, 3), rng.uniform(1, 2.4), 0, fill='#7C4C30', h=.4, op=.3)
    for _ in range(14):  # healed scratches
        x, y = rng.uniform(0, N), rng.uniform(0, N); a = rng.uniform(0, 6.28); L = rng.uniform(12, 30)
        c.line(x, y, x + math.cos(a) * L, y + math.sin(a) * L, stroke='#E5BFA0', sw=1.4, h=.6, op=.45)
    return c, dict(nstr=2.5, sat=1.05, con=1.04, rough=1.0, ao=.7)

def m_cloth_blue(rng):
    c = Canvas(base='#2D5DB2', hbase=.5, rbase=.9)
    c.noise(.008, 4, 91, '#1B3F8C', .35, .95, gain=3, off=-1.1, op=.6)
    cell = 8
    for j in range(N // cell):  # weft
        col = jit('#2F63BE', rng, 9)
        c.rect(0, j * cell, N, cell - .8, fill=col, h=.45, op=.95)
        c.rect(0, j * cell + 1, N, 2, fill='#5D8DE0', h=.6, op=.35)
    for j in range(N // cell):  # warp, over/under
        for i in range(N // cell):
            if (i + j) % 2 == 0:
                col = jit('#3A74D6', rng, 9)
                c.rect(i * cell + .5, j * cell, cell - 1, cell, fill=col, h=.8, r=.85, op=.92)
                c.rect(i * cell + 1.2, j * cell, 2, cell, fill='#8DB5F2', h=.9, op=.28)
    for _ in range(36):  # slubs and frays
        x, y = rng.uniform(0, N), rng.uniform(0, N); L = rng.uniform(20, 70)
        c.line(x, y, x + L, y + rng.uniform(-1, 1), stroke=pick(rng, ['#AFC8F0', '#1C3F86']), sw=rng.uniform(2, 3.5), h=.9, op=.5)
    for y0 in (96, 416):  # woven border bands (white/ochre) -- tribal trim
        for t in range(0, N, 16):
            c.poly([(t, y0), (t + 8, y0 - 10), (t + 16, y0), (t + 8, y0 + 10)], fill='#E8D9A6', h=.85, op=.9)
        c.rect(0, y0 - 14, N, 3, fill='#E8D9A6', h=.8, op=.9); c.rect(0, y0 + 11, N, 3, fill='#E8D9A6', h=.8, op=.9)
    c.noise(.02, 3, 92, '#FFFFFF', .6, .9, gain=2.5, off=-1.2, op=.12)
    return c, dict(nstr=5, sat=1.18, con=1.08, rough=1.0, ao=.9)

def m_hide(rng):
    c = Canvas(base='#8D5B33', hbase=.5, rbase=.88)
    c.noise(.008, 4, 101, '#D9BE92', .7, .85, gain=3.4, off=-1.55, op=.8)
    c.noise(.009, 4, 102, '#4A2D18', .3, .95, gain=3.4, off=-1.5, op=.8)
    pal = ['#6E4224', '#9A6A3E', '#B98A58', '#51321C', '#C9A272', '#7E5230']
    for _ in range(3600):
        x, y = rng.uniform(0, N), rng.uniform(0, N); L = rng.uniform(8, 17); a = math.radians(rng.uniform(-30, 30))
        tx, ty = x + math.sin(a) * L * .6, y + math.cos(a) * L
        c.add('path', 'd="M%.1f %.1f Q%.1f %.1f %.1f %.1f"' % (x, y, x + 3, y + L * .5, tx, ty), bbox([(x, y), (tx, ty)], 6),
              stroke=jit(pick(rng, pal), rng, 8), sw=rng.uniform(1.1, 2), h=rng.uniform(.3, .9), op=.75, r=.9)
    return c, dict(nstr=6, sat=1.1, con=1.08, rough=1.0, ao=1.3)

def m_ivory(rng):
    c = Canvas(base='#E7DCBC', hbase=.5, rbase=.42)
    c.noise(.02, 4, 111, '#A99361', .35, .55, gain=3, off=-1.35, op=.55)
    c.noise(.012, 3, 112, '#FFF8E4', .7, .4, gain=3, off=-1.2, op=.5)
    for _ in range(300):
        x = rng.uniform(0, N); y = rng.uniform(0, N); L = rng.uniform(50, 200)
        pts = [(x + 2.5 * math.sin(t * 1.3 + x), y + t * L / 5) for t in range(6)]
        c.path(pts, stroke=pick(rng, ['#CFC09B', '#F6EEDA', '#B9A87E', '#D8CBA8']), sw=rng.uniform(.8, 2.6), h=rng.uniform(.4, .65), op=.5, r=.55)
    for i in range(8):  # growth rings
        y0 = i * 64 + rng.uniform(-6, 6); pts = periodic_wave(rng, y0, 4, ks=(2, 3), step=32)
        c.path(pts, stroke='#A08C5E', sw=1.6, h=.4, op=.22)
    for _ in range(34):  # hairline cracks
        x, y = rng.uniform(0, N), rng.uniform(0, N); pts = [(x, y)]
        for _ in range(4): x += rng.uniform(-3, 3); y += rng.uniform(8, 22); pts.append((x, y))
        c.path(pts, stroke='#6D5B35', sw=1.1, h=.05, op=.7)
    return c, dict(nstr=3.5, sat=1.05, con=1.06, rough=1.0, ao=.8)

def m_mud(rng):
    c = Canvas(base='#7D5434', hbase=.5, rbase=.92)
    c.noise(.01, 5, 121, '#4D2F18', .3, .95, gain=3, off=-1.1, op=.6)
    c.noise(.014, 4, 122, '#B58655', .7, .9, gain=3, off=-1.35, op=.5)
    for ctr, poly_ in voronoi_cells(rng, 36, jitter=.9):
        col = jit(pick(rng, ['#8A5E3A', '#7A5232', '#93663F', '#6F4A2D']), rng, 8)
        c.poly(poly_, fill='#5A3A20', h=.2, r=.95)
        c.poly(shrink(poly_, ctr, .97), fill=col, h=rng.uniform(.55, .75), r=.9)
        c.poly([(x - 5, y - 5) for x, y in shrink(poly_, ctr, .6)], fill='#C79B68', h=.8, op=.14)
    for _ in range(520):  # chopped straw temper
        x, y = rng.uniform(0, N), rng.uniform(0, N); L = rng.uniform(7, 20); a = rng.uniform(0, 6.28)
        c.line(x, y, x + math.cos(a) * L, y + math.sin(a) * L, stroke=jit(pick(rng, ['#D9B35A', '#B98B3A', '#E5C879', '#9C7428']), rng, 8),
               sw=rng.uniform(1, 1.9), h=.85, op=.85, r=.7)
    c.noise(.006, 5, 123, '#3b2210', .3, .95, gain=3.4, off=-1.3, op=.5)
    c.noise(.025, 4, 124, '#D9B27C', .8, .9, gain=3.2, off=-1.45, op=.35)
    return c, dict(nstr=9, sat=1.08, con=1.1, rough=1.0, ao=1.5)

def m_foliage(rng):
    c = Canvas(base='#25581E', hbase=.2, rbase=.62)
    c.noise(.015, 4, 131, '#173A12', .1, .7, gain=3, off=-1.1, op=.6)
    pal = ['#2E6F26', '#3A8230', '#2A6521', '#4A9638', '#5BA844', '#78B84A', '#8DC456']
    for layer, (n, hv) in enumerate([(380, .35), (420, .6), (260, .85)]):
        for _ in range(n):
            x, y = rng.uniform(0, N), rng.uniform(0, N); L = rng.uniform(22, 38) * (1 - layer * .1); W = L * rng.uniform(.34, .46)
            a = rng.uniform(0, 360); col = jit(pick(rng, pal[layer:layer + 4]), rng, 8)
            d = 'M%.1f %.1f C%.1f %.1f %.1f %.1f %.1f %.1f C%.1f %.1f %.1f %.1f %.1f %.1f Z' % (
                x - L / 2, y, x - L * .2, y - W, x + L * .2, y - W * .8, x + L / 2, y, x + L * .2, y + W * .8, x - L * .2, y + W, x - L / 2, y)
            m = L
            c.add('path', 'd="%s" transform="rotate(%.1f %.1f %.1f)"' % (d, a, x, y), (x - m, y - m, x + m, y + m), fill=col, h=hv, r=.55)
            c.add('line', 'x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" transform="rotate(%.1f %.1f %.1f)"' % (x - L / 2, y, x + L * .4, y, a, x, y),
                  (x - m, y - m, x + m, y + m), stroke=mix(col, '#E6F2A0', .45), sw=1.1, h=hv + .05, op=.6)
    c.noise(.02, 3, 132, '#0C2208', .2, .7, gain=3, off=-1.3, op=.35)
    return c, dict(nstr=8, sat=1.12, con=1.1, rough=1.0, ao=1.5)

def m_palm_frond(rng):
    W, H = 512, 256
    c = Canvas(W, H, base='#2D6E1F', hbase=.2, rbase=.55, tile=False, transparent=True)
    mid = H / 2
    c.gradient('rib', 0, 0, W, 0, [(0, '#5E7A2E'), (1, '#9ACB4C')])
    c.path([(8, mid), (W * .35, mid - 2), (W * .7, mid + 3), (W - 8, mid)], stroke='url(#rib)', sw=7, h=.9, r=.5)
    cnt = 64
    for i in range(cnt):
        t = i / (cnt - 1); x = 24 + t * (W - 60)
        L = 118 * math.sin(math.pi * min(1, t * .88 + .16)) ** .75 + 10
        for side in (-1, 1):
            ang = math.radians(52 + 8 * (1 - t))
            ex = x + math.cos(ang) * L * .85; ey = mid + side * (math.sin(ang) * L * .8)
            mx, my = x + math.cos(ang) * L * .45, mid + side * math.sin(ang) * L * .55 - side * 6
            wd = 15 + 7 * math.sin(math.pi * t)
            p1 = (x, mid + side * 2); tip = (ex, ey)
            n1 = (mx - wd * .4, my - side * wd); n2 = (mx + wd * .6, my + side * wd)
            d = 'M%.1f %.1f Q%.1f %.1f %.1f %.1f Q%.1f %.1f %.1f %.1f Z' % (p1[0], p1[1], n1[0], n1[1], tip[0], tip[1], n2[0], n2[1], p1[0] + 3, p1[1])
            gid = 'lf%d_%d' % (i, side)
            g0 = mix('#2A6A1D', '#3D8A28', rng.random()); g1 = mix('#6DB236', '#A7D95A', t * .6 + rng.random() * .4)
            c.gradient(gid, p1[0], p1[1], tip[0], tip[1], [(0, g0), (.55, mix(g0, g1, .55)), (1, g1)])
            c.add('path', 'd="%s"' % d, (0, 0, W, H), fill='url(#%s)' % gid, h=.45 + .1 * rng.random(), r=.5)
            c.add('path', 'd="M%.1f %.1f Q%.1f %.1f %.1f %.1f"' % (p1[0], p1[1], mx, my, tip[0], tip[1]), (0, 0, W, H),
                  stroke='#B6DE6C', sw=1.2, h=.8, op=.7)
    return c, dict(nstr=8, sat=1.15, con=1.1, rough=1.0, ao=1.0, tile=False)

MATERIALS = dict(sand=m_sand, grass=m_grass, rock=m_rock, flint=m_flint, palm_trunk=m_palm_trunk, wood=m_wood, skin=m_skin,
                 cloth_blue=m_cloth_blue, hide=m_hide, ivory=m_ivory, mud=m_mud, foliage=m_foliage, palm_frond=m_palm_frond)

# ================================================================= raster stage
def load(p): return np.asarray(Image.open(p).convert('RGBA')).astype(np.float32) / 255

def build(name):
    seed = sum(ord(ch) * (i + 7) for i, ch in enumerate(name))
    rng = random.Random(seed)
    canvas, cfg = MATERIALS[name](rng)
    os.makedirs(SVG_DIR, exist_ok=True); os.makedirs(PBR_DIR, exist_ok=True)
    paths = []
    for w, tag in enumerate(('color', 'height', 'rough')):
        p = os.path.join(SVG_DIR, '%s_%s.svg' % (name, tag)); open(p, 'w').write(canvas.svg(w)); paths.append(p)
    return canvas, cfg, paths

def process(name, canvas, cfg):
    tile = cfg.get('tile', True); mode = 'wrap' if tile else 'nearest'
    col = load(os.path.join(SVG_DIR, name + '_color.png'))
    hgt = load(os.path.join(SVG_DIR, name + '_height.png'))[..., 0]
    rgh = load(os.path.join(SVG_DIR, name + '_rough.png'))[..., 0]
    rgb, alpha = col[..., :3], col[..., 3]
    luma = rgb @ np.array([.299, .587, .114], np.float32)
    hs = gaussian_filter(hgt, .9, mode=mode) + .10 * (gaussian_filter(luma, .7, mode=mode) - luma.mean())  # micro relief from paint
    hs = np.clip(hs, 0, 1)
    k = cfg.get('nstr', 8)
    dx = (np.roll(hs, -1, 1) - np.roll(hs, 1, 1)) * .5 * k * 6; dy = (np.roll(hs, -1, 0) - np.roll(hs, 1, 0)) * .5 * k * 6
    if not tile:
        dx[:, [0, -1]] = 0; dy[[0, -1], :] = 0
    nrm = np.stack([-dx, dy, np.ones_like(dx)], -1); nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    cav = np.clip(gaussian_filter(hs, 4, mode=mode) - hs, 0, 1); cav2 = np.clip(gaussian_filter(hs, 16, mode=mode) - hs, 0, 1)
    ao = np.clip(1 - cfg.get('ao', 1.0) * (3.2 * cav + 1.4 * cav2), .12, 1)
    # painterly grade: bake a touch of cavity into albedo, saturate, contrast, unsharp
    rgb = rgb * (.72 + .28 * ao[..., None])
    l2 = (rgb @ np.array([.299, .587, .114], np.float32))[..., None]
    rgb = l2 + (rgb - l2) * cfg.get('sat', 1.1)
    rgb = (rgb - .5) * cfg.get('con', 1.05) + .5
    bl = np.stack([gaussian_filter(rgb[..., i], 1.4, mode=mode) for i in range(3)], -1)
    rgb = np.clip(rgb + .55 * (rgb - bl), 0, 1)
    rough = np.clip(rgh * cfg.get('rough', 1.0), .05, 1)
    orm = np.stack([ao, rough, np.full_like(ao, cfg.get('metal', 0.0))], -1)
    def save(a, suffix, rgba=False):
        arr = (np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)
        Image.fromarray(arr, 'RGBA' if rgba else None).save(os.path.join(PBR_DIR, '%s_%s.png' % (name, suffix)), optimize=True)
    if tile: save(rgb, 'albedo')
    else: save(np.concatenate([rgb, alpha[..., None]], -1), 'albedo', True)
    save(nrm * .5 + .5, 'normal'); save(orm, 'orm'); save(hs, 'height')
    return rgb, nrm, orm, hs, alpha

def preview(name, rgb, nrm, orm, hs, alpha, tile):
    os.makedirs(PREV_DIR, exist_ok=True)
    S = 300
    def rs(a): return Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).resize((S, S), Image.LANCZOS)
    if tile:
        first = rs(np.tile(rgb, (2, 2, 1))); second = rs(rgb)
    else:
        bg = np.full(rgb.shape, .16, np.float32); comp = rgb * alpha[..., None] + bg * (1 - alpha[..., None])
        first = rs(comp); second = rs(comp)
    parts = [first, second, rs(nrm * .5 + .5), rs(orm), rs(np.stack([hs] * 3, -1))]
    sheet = Image.new('RGB', (S * 5 + 24, S + 8), (14, 14, 18))
    for i, p in enumerate(parts): sheet.paste(p.convert('RGB'), (4 + i * (S + 4), 4))
    sheet.save(os.path.join(PREV_DIR, name + '.jpg'), quality=88)

def main():
    names = sys.argv[1:] or list(MATERIALS)
    built = {n: build(n) for n in names}
    svgs = [p for n in names for p in built[n][2]]
    subprocess.check_call(['node', os.path.join(HERE, 'render_svg.mjs')] + svgs, cwd=os.path.join(HERE, '..'))
    for n in names:
        canvas, cfg, _ = built[n]
        out = process(n, canvas, cfg); preview(n, *out, cfg.get('tile', True)); print('ok', n)

if __name__ == '__main__':
    main()
