"""
Stone-Age flora & resource nodes (Mediterranean island set): oak, aleppo pine, olive, cypress, dead tree, stump, reeds, stone mine, gold mine.
Shared mesh kit (noise displacement, logs, posts, boxes, thatch, jagged skirts) is reused by buildings.py.
World units: 1 unit = 1 tile edge.  Every builder returns SimpleNamespace(name, root, canvas, anchor, dirs, anims) for render_assets.py.
"""
import math, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'render'))
from types import SimpleNamespace
from mathutils import Vector, Matrix, Euler, noise
import bmesh
import bpyutil as U
from bpyutil import pbr, solid, blob, sweep, loft, finish, new_bm, empty

STATIC = {'static': (1, lambda f: None)}
S_DIR = Vector((math.sqrt(.5), -math.sqrt(.5), 0)); S_TAN = Vector((math.sqrt(.5), math.sqrt(.5), 0))
Z = Vector((0, 0, 1))

# ---------------------------------------------------------------- shared kit
def nz(rng, amp=.3, freq=1.6):
    off = Vector((rng.uniform(0, 50), rng.uniform(0, 50), rng.uniform(0, 50)))
    return lambda d: 1 + amp * noise.noise(d * freq + off)

def rock(bm, c, r, rng, squash=.75, amp=.34, seg=10, rings=7):
    blob(bm, c + Vector((0, 0, r * squash * .45)), r * rng.uniform(.9, 1.25), r * rng.uniform(.9, 1.25), r * squash,
         rot=(rng.uniform(-.3, .3), rng.uniform(-.3, .3), rng.uniform(0, 6.28)), seg=seg, rings=rings, noise=nz(rng, amp, 1.9))

def log(bm, a, b, r, sides=8, taper=.92): sweep(bm, [Vector(a), Vector(b)], [r, r * taper], sides=sides)

def post(bm, p, h, r, sides=7): sweep(bm, [Vector(p), Vector(p) + Vector((0, 0, h))], [r, r * .86], sides=sides)

def box(bm, c, sx, sy, sz, yaw=0.0, pitch=0.0):
    m = bmesh.ops.create_cube(bm, size=1.0)
    M = Matrix.Translation(Vector(c)) @ Euler((pitch, 0, yaw), 'XYZ').to_matrix().to_4x4() @ Matrix.Diagonal((sx, sy, sz, 1))
    bmesh.ops.transform(bm, matrix=M, verts=m['verts'])

def jag_ring(r, z, n, rng, amp=.0, phase=0.0, drop=0.0, cx=0.0, cy=0.0, sq=1.0):
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n; k = 1 + amp * math.sin(5 * a + phase) + amp * .5 * math.sin(11 * a + phase * 2)
        out.append(Vector((cx + r * k * math.cos(a), cy + r * sq * k * math.sin(a), z - drop * abs(math.sin(a * 6.5 + phase)))))
    return out

def thatch(bm, rng, R, z0, z1, layers=5, skirt=.12, sq=1.0, n=40):
    """overlapping shingled layers of straw: each layer is a cone with a ragged lower edge."""
    for j in range(layers):
        t0, t1 = j / layers, (j + 1.35) / layers; ra = R * (1 - t0 * .92); rb = R * (1 - min(1, t1) * .96)
        za, zb = z0 + (z1 - z0) * t0 * .96, z0 + (z1 - z0) * min(1, t1)
        loft(bm, [jag_ring(ra * 1.02, za - skirt * .6, n, rng, .05, j * 1.7, skirt, sq=sq), jag_ring(ra, za, n, rng, .02, j * 1.7, 0, sq=sq), jag_ring(rb, zb, n, rng, 0, 0, 0, sq=sq)][::-1], flip=True)
    loft(bm, [jag_ring(R * .1, z1 - .03, 14, rng, 0), jag_ring(.001, z1 + .04, 14, rng, 0)], cap=(False, False))

def flame(bm, c, rng, h=.28, n=5, r=.05):
    for i in range(n):
        a = 2 * math.pi * i / n; blob(bm, c + Vector((r * math.cos(a) * .8, r * math.sin(a) * .8, h * .38 + .03 * (i % 2))), r * .8, r * .8, h * (.55 + .25 * rng.random()), seg=8, rings=6)

def sheet(bm, grid):
    """open (non-wrapping) quad grid of Vectors"""
    vs = [[bm.verts.new(p) for p in row] for row in grid]
    for i in range(len(grid) - 1):
        for j in range(len(grid[0]) - 1):
            try: bm.faces.new([vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j]])
            except ValueError: pass

def tint_pbr(name, t): return pbr(name, tint=t)

# ---------------------------------------------------------------- trees
def limb(bm, p0, d, L, r0, rng, depth, ends, up=.18):
    pts, rad = [p0], [r0]; p = Vector(p0); d = Vector(d).normalized(); n = 5
    for i in range(n):
        d = (d + Vector((rng.uniform(-.22, .22), rng.uniform(-.22, .22), rng.uniform(-.04, up)))).normalized(); p = p + d * (L / n)
        pts.append(p.copy()); rad.append(max(.006, r0 * (1 - (i + 1) / (n + .8))))
    sweep(bm, pts, rad, sides=7)
    if depth > 0:
        for k in range(rng.randint(2, 3)):
            i = rng.randint(2, 4); a = rng.uniform(0, 6.28); side = Vector((math.cos(a), math.sin(a), 0))
            limb(bm, pts[i], (pts[i + 1] - pts[i]).normalized() * .6 + side * .8 + Z * .3, L * .55, rad[i] * .75, rng, depth - 1, ends, up)
    ends.append((p.copy(), d))

def trunk(bm, rng, H, r0, lean=.1, twist=0.0, roots=4):
    ld = rng.uniform(0, 6.28); pts, rad = [], []
    for i in range(9):
        t = i / 8; pts.append(Vector((lean * t * t * math.cos(ld) + twist * math.sin(t * 7) * .06, lean * t * t * math.sin(ld) + twist * math.cos(t * 7) * .06, H * t)))
        rad.append(r0 * (1 - .62 * t) * (1 + .5 * (1 - t) ** 6) * (1 + .05 * math.sin(t * 17)))
    sweep(bm, pts, rad, sides=11)
    for k in range(roots):                                          # buttress roots
        a = 2 * math.pi * k / roots + rng.uniform(-.4, .4); d = Vector((math.cos(a), math.sin(a), 0))
        sweep(bm, [d * r0 * .5 + Vector((0, 0, .18)), d * r0 * 1.5 + Vector((0, 0, .05)), d * r0 * 2.3 + Vector((0, 0, -.01))], [r0 * .45, r0 * .3, r0 * .08], sides=6)
    return pts

def canopy(bm, rng, c, r, n, amp=.22, flat=.75, spread=.6):
    for i in range(n):
        a = rng.uniform(0, 6.28); d = rng.uniform(0, spread) * r; rr = r * rng.uniform(.5, .85)
        blob(bm, c + Vector((d * math.cos(a), d * math.sin(a), rng.uniform(-.1, .15) * r)), rr, rr, rr * flat, seg=12, rings=8, noise=nz(rng, amp, 2.4))

def build_oak(variant=0):
    rng = random.Random(710 + variant); root = empty('oak'); H = rng.uniform(.8, 1.0)
    bark = pbr('palm_trunk', tint=(.62, .55, .5)); leaf = pbr('foliage', tint=(.55, .72, .42)); leaf2 = pbr('foliage', tint=(.40, .56, .34))
    bm = new_bm(); pts = trunk(bm, rng, H, .13, .12, 1.0, 5); ends = []
    for k in range(5):
        a = 2 * math.pi * k / 5 + rng.uniform(-.3, .3); i = rng.randint(4, 7)
        limb(bm, pts[i], Vector((math.cos(a), math.sin(a), .85)), rng.uniform(.5, .75), .06, rng, 1, ends, .22)
    finish(bm, 'trunk', bark, parent=root, smooth=True)
    bm = new_bm(); bm2 = new_bm()
    for p, d in ends[:: 1]: canopy(bm if rng.random() < .65 else bm2, rng, p + Vector((0, 0, .1)), rng.uniform(.28, .4), 2, .24)
    canopy(bm, rng, pts[-1] + Vector((0, 0, .5)), .5, 3, .2)
    finish(bm, 'leaves', leaf, parent=root); finish(bm2, 'leaves2', leaf2, parent=root)
    return SimpleNamespace(name='oak', root=root, canvas=(256, 224), anchor=(128, 176), dirs=1, anims=STATIC)

def build_pine(variant=0):
    rng = random.Random(720 + variant); root = empty('pine'); H = rng.uniform(1.7, 2.1)
    bark = pbr('palm_trunk', tint=(.7, .5, .42)); nee = pbr('foliage', tint=(.34, .50, .42)); nee2 = pbr('foliage', tint=(.25, .40, .34))
    bm = new_bm(); trunk(bm, rng, H, .09, .08, 0, 4); finish(bm, 'trunk', bark, parent=root)
    bm = new_bm(); bm2 = new_bm(); tiers = 7
    for j in range(tiers):
        t = j / (tiers - 1); z = .55 + (H - .6) * t; R = .62 * (1 - t) ** .9 + .1; tgt = bm if j % 2 else bm2; ph = rng.uniform(0, 6)
        rows = [jag_ring(R * 1.0, z - .14 - .08 * (1 - t), 30, rng, .12, ph, .12 + .06 * (1 - t)), jag_ring(R * .72, z - .02, 30, rng, .08, ph, 0), jag_ring(R * .28, z + .2, 30, rng, .05, ph, 0), jag_ring(.004, z + .32, 30, rng, 0, 0, 0)]
        loft(tgt, rows[::-1], flip=True)
        for q in range(9):                                       # drooping boughs
            a = rng.uniform(0, 6.28); p = Vector((R * .55 * math.cos(a), R * .55 * math.sin(a), z - .05))
            sweep(tgt, [p, p + Vector((R * .55 * math.cos(a), R * .55 * math.sin(a), -.1)), p + Vector((R * .8 * math.cos(a), R * .8 * math.sin(a), -.2))], [.02, .016, .004], sides=5)
    finish(bm, 'needles', nee, parent=root, smooth=True, closed=False); finish(bm2, 'needles2', nee2, parent=root, smooth=True, closed=False)
    return SimpleNamespace(name='pine', root=root, canvas=(192, 256), anchor=(96, 204), dirs=1, anims=STATIC)

def build_cypress(variant=0):
    rng = random.Random(730 + variant); root = empty('cypress'); H = rng.uniform(2.0, 2.4)
    leaf = pbr('foliage', tint=(.30, .44, .32)); bm = new_bm(); rows = []
    for i in range(16):
        t = i / 15; r = .26 * math.sin(math.pi * min(1, t * 1.05) ** .72) ** .8 + .012 + (.05 if t < .1 else 0)
        rows.append([Vector((r * (1 + .12 * noise.noise(Vector((math.cos(a) * 2, math.sin(a) * 2, t * 5 + variant)))) * math.cos(a), r * (1 + .12 * noise.noise(Vector((math.cos(a) * 2 + 9, math.sin(a) * 2, t * 5)))) * math.sin(a), .12 + (H - .12) * t))
                     for a in [2 * math.pi * k / 22 for k in range(22)]])
    loft(bm, rows, cap=(True, True)); finish(bm, 'crown', leaf, parent=root)
    bm = new_bm(); sweep(bm, [Vector((0, 0, 0)), Vector((0, 0, .3))], [.06, .05], sides=8); finish(bm, 'trunk', pbr('palm_trunk', tint=(.6, .5, .45)), parent=root)
    return SimpleNamespace(name='cypress', root=root, canvas=(128, 224), anchor=(64, 184), dirs=1, anims=STATIC)

def build_olive(variant=0):
    rng = random.Random(740 + variant); root = empty('olive')
    bark = pbr('palm_trunk', tint=(.75, .68, .62)); leaf = pbr('foliage', tint=(.62, .72, .58)); leaf2 = pbr('foliage', tint=(.78, .84, .72))
    bm = new_bm(); ends = []; base = []
    for k in range(3):                                          # gnarled, split, twisted trunk
        a = 2 * math.pi * k / 3 + rng.uniform(-.3, .3); pts = []; rad = []
        for i in range(8):
            t = i / 7; pts.append(Vector((.1 * t * math.cos(a + t * 3), .1 * t * math.sin(a + t * 3), .62 * t + .04))); rad.append(.1 * (1 - .65 * t) + .012)
        sweep(bm, [Vector((0, 0, -.02))] + pts, [.14] + rad, sides=9)
        limb(bm, pts[-1], Vector((math.cos(a), math.sin(a), 1.0)), .38, .035, rng, 1, ends, .25)
    for k in range(5):
        a = 2 * math.pi * k / 5; d = Vector((math.cos(a), math.sin(a), 0)); sweep(bm, [d * .08 + Vector((0, 0, .15)), d * .24 + Vector((0, 0, .02)), d * .32 + Vector((0, 0, -.01))], [.05, .03, .006], sides=6)
    finish(bm, 'trunk', bark, parent=root)
    bm = new_bm(); bm2 = new_bm()
    for p, d in ends: canopy(bm if rng.random() < .6 else bm2, rng, p + Vector((0, 0, .06)), rng.uniform(.2, .3), 2, .3, .55, .8)
    finish(bm, 'leaves', leaf, parent=root); finish(bm2, 'leaves2', leaf2, parent=root)
    return SimpleNamespace(name='olive', root=root, canvas=(192, 176), anchor=(96, 138), dirs=1, anims=STATIC)

def build_deadtree(variant=0):
    rng = random.Random(750 + variant); root = empty('deadtree'); bark = pbr('palm_trunk', tint=(.58, .55, .52)); bm = new_bm(); ends = []
    pts = trunk(bm, rng, 1.25, .11, .16, 1.4, 5)
    for k in range(6):
        a = 2 * math.pi * k / 6 + rng.uniform(-.4, .4); i = rng.randint(3, 7)
        limb(bm, pts[i], Vector((math.cos(a), math.sin(a), .6)), rng.uniform(.4, .7), .045, rng, 2, ends, .1)
    finish(bm, 'dead', bark, parent=root)
    return SimpleNamespace(name='deadtree', root=root, canvas=(192, 192), anchor=(96, 150), dirs=1, anims=STATIC)

def build_stump(variant=0):
    rng = random.Random(760 + variant); root = empty('stump'); bark = pbr('palm_trunk', tint=(.7, .6, .5)); cut = pbr('wood', tint=(.95, .8, .62))
    bm = new_bm(); sweep(bm, [Vector((0, 0, -.02)), Vector((0, 0, .1)), Vector((0, 0, .2))], [.16, .12, .105], sides=14, cap=False)
    for k in range(5):
        a = 2 * math.pi * k / 5 + rng.uniform(-.3, .3); d = Vector((math.cos(a), math.sin(a), 0)); sweep(bm, [d * .08 + Vector((0, 0, .1)), d * .2 + Vector((0, 0, .02)), d * .3], [.05, .03, .006], sides=6)
    finish(bm, 'stump', bark, parent=root)
    bm = new_bm(); loft(bm, [[Vector((.105 * math.cos(a) * (1 + .03 * math.sin(7 * a)), .105 * math.sin(a), .2)) for a in [2 * math.pi * k / 20 for k in range(20)]], [Vector((.0, 0, .205))] * 20], cap=(True, False))
    finish(bm, 'cut', cut, parent=root, smooth=False)
    return SimpleNamespace(name='stump', root=root, canvas=(64, 64), anchor=(32, 42), dirs=1, anims=STATIC)

def build_reeds(variant=0):
    rng = random.Random(770 + variant); root = empty('reeds'); g = pbr('foliage', tint=(.62, .66, .38)); bm = new_bm(); brown = new_bm()
    for i in range(46):
        a = rng.uniform(0, 6.28); d = rng.uniform(0, .38); p = Vector((d * math.cos(a), d * math.sin(a), 0)); h = rng.uniform(.5, 1.0); bend = Vector((rng.uniform(-.2, .2), rng.uniform(-.2, .2), 0))
        sweep(bm, [p, p + bend * .3 + Vector((0, 0, h * .55)), p + bend + Vector((0, 0, h))], [.012, .01, .003], sides=4)
        if rng.random() < .4: sweep(brown, [p + bend * .8 + Vector((0, 0, h * .9)), p + bend + Vector((0, 0, h + .13))], [.022, .016], sides=6)
    finish(bm, 'reeds', g, parent=root, smooth=True); finish(brown, 'heads', pbr('wood', tint=(.7, .45, .28)), parent=root)
    return SimpleNamespace(name='reeds', root=root, canvas=(96, 96), anchor=(48, 70), dirs=1, anims=STATIC)

def build_stonemine(variant=0):
    rng = random.Random(780 + variant); root = empty('stonemine'); st = pbr('rock', tint=(.78, .82, .88)); bm = new_bm()
    rock(bm, Vector((0, 0, 0)), .52, rng, .85, .38); rock(bm, Vector((.34, .18, 0)), .34, rng, .8, .36); rock(bm, Vector((-.3, .22, 0)), .38, rng, .78, .36); rock(bm, Vector((.05, -.36, 0)), .32, rng, .72, .4)
    rock(bm, Vector((-.12, .06, .3)), .3, rng, .75, .4)
    for i in range(8): a = rng.uniform(0, 6.28); d = rng.uniform(.5, .85); rock(bm, Vector((d * math.cos(a), d * math.sin(a), 0)), rng.uniform(.05, .1), rng, .6, .3, 7, 5)
    finish(bm, 'stone', st, smooth=False, parent=root)
    bm = new_bm()
    for i in range(7): a = rng.uniform(0, 6.28); d = rng.uniform(.0, .5); blob(bm, Vector((d * math.cos(a), d * math.sin(a), .2 + rng.uniform(0, .35))), .05, .05, .035, rot=(0, 0, a), seg=6, rings=4, noise=nz(rng, .3, 2))
    finish(bm, 'chips', pbr('flint', tint=(1.4, 1.4, 1.5)), smooth=False, parent=root)
    return SimpleNamespace(name='stonemine', root=root, canvas=(128, 112), anchor=(64, 78), dirs=1, anims=STATIC)

def build_goldmine(variant=0):
    rng = random.Random(790 + variant); root = empty('goldmine'); st = pbr('rock', tint=(.55, .5, .46)); bm = new_bm()
    rock(bm, Vector((0, 0, 0)), .5, rng, .85, .4); rock(bm, Vector((.32, .2, 0)), .33, rng, .8, .38); rock(bm, Vector((-.3, .2, 0)), .36, rng, .8, .38); rock(bm, Vector((.0, -.34, 0)), .3, rng, .7, .4)
    finish(bm, 'rock', st, smooth=False, parent=root)
    gold = solid('gold', (1.0, .62, .10), rough=.28, metal=1.0, spec=1.0, emit=(1, .55, .08, .35)); bm = new_bm()
    for i in range(26):
        a = rng.uniform(0, 6.28); el = rng.uniform(.15, 1.2); d = Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))) * rng.uniform(.38, .5)
        blob(bm, d * Vector((1, 1, .8)) + Vector((0, 0, .05)), rng.uniform(.035, .075), rng.uniform(.03, .06), rng.uniform(.03, .05), rot=(rng.random(), rng.random(), rng.random()), seg=6, rings=4, noise=nz(rng, .35, 2.5))
    finish(bm, 'nuggets', gold, smooth=False, parent=root)
    return SimpleNamespace(name='goldmine', root=root, canvas=(128, 112), anchor=(64, 78), dirs=1, anims=STATIC)
