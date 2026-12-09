"""
Stone-Age props & buildings (generic Stone Age set, Blue player where team colour applies).
All builders return SimpleNamespace(name, root, canvas, anchor, dirs, anims) for render_assets.py
World units: 1 unit = 1 tile edge.  Door / front of buildings faces the camera (screen-down).
"""
import math, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'render'))
from types import SimpleNamespace
from mathutils import Vector
import bmesh
import bpyutil as U
from bpyutil import pbr, solid, blob, sweep, loft, finish, new_bm, empty

STATIC = {'static': (1, lambda f: None)}
S_DIR = Vector((math.sqrt(.5), -math.sqrt(.5), 0))   # world direction pointing at the camera (screen "S")
S_TAN = Vector((math.sqrt(.5), math.sqrt(.5), 0))    # screen-right on the ground plane

def rotz(v, a):
    c, s = math.cos(a), math.sin(a); return Vector((v.x * c - v.y * s, v.x * s + v.y * c, v.z))

def card(bm, grid):
    uv = bm.loops.layers.uv.verify(); vs = [[bm.verts.new(p) for p, _ in row] for row in grid]
    for i in range(len(grid) - 1):
        for j in range(len(grid[0]) - 1):
            f = bm.faces.new([vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j]])
            for l, (a, b) in zip(f.loops, [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]): l[uv].uv = grid[a][b][1]

def rock_noise(rng, amp=.3):
    vs = [(Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized() * rng.uniform(1.5, 3.4), rng.uniform(0, 6.28)) for _ in range(4)]
    return lambda d: 1 + amp * sum(math.sin(v.dot(d) + ph) for v, ph in vs) / 2

# ============================================================== PALM
def build_palm(variant=0):
    rng = random.Random(100 + variant); root = empty('palm')
    H = rng.uniform(1.3, 1.7); lean = rng.uniform(.1, .3); ld = rng.uniform(0, 6.28)
    pts = [Vector((lean * (t ** 1.8) * math.cos(ld), lean * (t ** 1.8) * math.sin(ld), H * t)) for t in [i / 9 for i in range(10)]]
    rad = [.062 + .05 * (1 - t) ** 3 - .02 * t for t in [i / 9 for i in range(10)]]
    bm = new_bm(); sweep(bm, pts, rad, sides=12); finish(bm, 'trunk', pbr('palm_trunk'), parent=root)
    top = pts[-1]; fr = pbr('palm_frond'); bm = new_bm()
    n = rng.randint(10, 12)
    for i in range(n):
        yaw = 2 * math.pi * i / n + rng.uniform(-.2, .2); el = math.radians(rng.choice([-25, -10, 5, 22, 40, 58]) + rng.uniform(-6, 6))
        L = rng.uniform(.66, .8); W = L * .46; dr = rng.uniform(.45, 1.0)
        dh = Vector((math.cos(yaw), math.sin(yaw), 0)); side = Vector((-math.sin(yaw), math.cos(yaw), 0)); Z = Vector((0, 0, 1))
        grid = []
        for si in range(9):
            s = si / 8; P = top + dh * (L * s * math.cos(el)) + Z * (L * s * math.sin(el) - dr * L * s * s * .6)
            grid.append([(P + side * W * w - Z * (.55 * abs(w) * W * (.3 + s)), (s, .5 + w)) for w in (-.5, -.17, .17, .5)])
        card(bm, grid)
    finish(bm, 'fronds', fr, smooth=True, closed=False, parent=root, box=False)
    bm = new_bm(); coco = solid('coconut', (.23, .13, .06), rough=.5)
    for k in range(3):
        a = rng.uniform(0, 6.28); blob(bm, top + Vector((.05 * math.cos(a), .05 * math.sin(a), -.05 - .02 * k)), .04, .04, .045, seg=8, rings=6)
    finish(bm, 'coconuts', coco, parent=root)
    return SimpleNamespace(name='palm', root=root, canvas=(224, 192), anchor=(128, 150), dirs=1, anims=STATIC)

# ============================================================== ROCKS
def build_rocks(variant=0):
    rng = random.Random(200 + variant); root = empty('rocks'); rock = pbr('rock'); bm = new_bm()
    n = rng.randint(4, 6)
    for i in range(n):
        a = rng.uniform(0, 6.28); d = rng.uniform(0, .42) if i else 0; r = rng.uniform(.13, .3) if i else .32
        c = Vector((d * math.cos(a), d * math.sin(a), 0)); sq = rng.uniform(.6, .85)
        blob(bm, c + Vector((0, 0, r * sq * .5)), r * rng.uniform(.9, 1.2), r * rng.uniform(.9, 1.2), r * sq,
             rot=(rng.uniform(-.3, .3), rng.uniform(-.3, .3), rng.uniform(0, 6.28)), seg=8, rings=5, noise=rock_noise(rng, .32))
    for i in range(10):  # loose pebbles
        a = rng.uniform(0, 6.28); d = rng.uniform(.35, .7); r = rng.uniform(.03, .06)
        blob(bm, Vector((d * math.cos(a), d * math.sin(a), r * .4)), r * 1.3, r, r * .7, rot=(0, 0, rng.uniform(0, 6)), seg=6, rings=4, noise=rock_noise(rng, .25))
    finish(bm, 'rocks', rock, smooth=False, parent=root)
    return SimpleNamespace(name='rocks', root=root, canvas=(128, 112), anchor=(64, 80), dirs=1, anims=STATIC)

# ============================================================== BERRY BUSH
def build_bush(variant=0):
    rng = random.Random(300 + variant); root = empty('bush'); fol = pbr('foliage'); berry = solid('berry', (.72, .03, .07), rough=.22, spec=.8, coat=.6)
    bm = new_bm(); bb = new_bm(); blobs = []
    for i in range(8):
        a = 2 * math.pi * i / 7 + rng.uniform(-.3, .3) if i < 7 else 0; d = .2 if i < 7 else 0; r = rng.uniform(.14, .2) if i < 7 else .2
        c = Vector((d * math.cos(a), d * math.sin(a), r * .85 + (.07 if i == 7 else 0))); blobs.append((c, r))
        blob(bm, c, r, r, r * .88, seg=14, rings=9, noise=rock_noise(rng, .09))
    finish(bm, 'leaves', fol, parent=root)
    for _ in range(26):
        c, r = blobs[rng.randrange(len(blobs))]; d = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(.0, 1))).normalized()
        blob(bb, c + d * r * .98, .027, .027, .027, seg=8, rings=6)
    finish(bb, 'berries', berry, parent=root)
    bm = new_bm(); wood = pbr('wood')
    for i in range(5):
        a = rng.uniform(0, 6.28); sweep(bm, [Vector((0, 0, 0)), Vector((.12 * math.cos(a), .12 * math.sin(a), .1))], [.02, .014], sides=6)
    finish(bm, 'twigs', wood, parent=root)
    return SimpleNamespace(name='bush', root=root, canvas=(96, 96), anchor=(48, 64), dirs=1, anims=STATIC)

# ============================================================== MUD HUT (House, generic Stone Age)
def build_hut(variant=0):
    rng = random.Random(400 + variant); root = empty('hut'); mud = pbr('mud'); wood = pbr('wood'); dark = solid('doorway', (.025, .015, .01), rough=.9, spec=0)
    prof = [(0, .64, 0), (.05, .66, .02), (.2, .64, .03), (.34, .56, .04), (.46, .43, .05), (.56, .27, .05), (.63, .1, .04), (.66, .0, 0)]
    rings = []
    for z, r, amp in prof:
        rings.append([Vector((r * (1 + amp * math.sin(5 * a + z * 9) + amp * .6 * math.sin(11 * a)) * math.cos(a),
                              r * (1 + amp * math.sin(5 * a + z * 9) + amp * .6 * math.sin(11 * a)) * math.sin(a), z))
                      for a in [2 * math.pi * i / 36 for i in range(36)]])
    bm = new_bm(); loft(bm, rings, cap=(True, False)); finish(bm, 'dome', mud, parent=root)
    th = math.atan2(-S_DIR.x, S_DIR.y) if False else math.radians(-135)
    c = S_DIR * .585 + Vector((0, 0, .22)); bm = new_bm()
    blob(bm, c, .17, .05, .25, rot=(0, 0, th), seg=14, rings=9); finish(bm, 'door', dark, parent=root)
    bm = new_bm()
    for sx in (-1, 1): sweep(bm, [S_DIR * .62 + S_TAN * .2 * sx, S_DIR * .62 + S_TAN * .2 * sx + Vector((0, 0, .52))], [.026, .024], sides=8)
    sweep(bm, [S_DIR * .62 - S_TAN * .24 + Vector((0, 0, .5)), S_DIR * .62 + S_TAN * .24 + Vector((0, 0, .5))], [.026, .026], sides=8)
    for i in range(8):  # pole crown
        a = 2 * math.pi * i / 8 + rng.uniform(-.1, .1)
        sweep(bm, [Vector((.34 * math.cos(a), .34 * math.sin(a), .5)), Vector((.15 * math.cos(a + .3), .15 * math.sin(a + .3), .78)),
                   Vector((.03 * math.cos(a + .6), .03 * math.sin(a + .6), 1.0))], [.02, .017, .011], sides=6)
    finish(bm, 'poles', wood, parent=root)
    return SimpleNamespace(name='hut', root=root, canvas=(128, 112), anchor=(64, 78), dirs=1, anims=STATIC)

# ============================================================== TOWN CENTER (Stone Age, Blue player)
def build_towncenter(variant=0):
    rng = random.Random(500); root = empty('towncenter')
    ivory = pbr('ivory'); wood = pbr('wood'); hide = pbr('hide'); rock = pbr('rock'); cloth = pbr('cloth_blue')
    plaza = pbr('mud', tint=(1, .93, .82)); bluestone = solid('stone_blue', (.04, .22, .85), rough=.2, spec=.9, coat=.8, team=True)
    ember = solid('ember', (1, .3, .05), rough=.6, emit=(1, .35, .06, 7)); flame = solid('flame', (1, .6, .1), rough=.6, emit=(1, .55, .08, 9))
    # packed-earth plaza disc
    def disc(r, z): return [Vector((r * math.cos(a), r * math.sin(a), z)) for a in [2 * math.pi * i / 48 for i in range(48)]]
    bm = new_bm(); loft(bm, [disc(1.55, 0), disc(1.5, .035), disc(1.3, .055), disc(0.0001 + .02, .06)], cap=(True, False)); finish(bm, 'plaza', plaza, parent=root)
    # ring of polished blue stones
    bm = new_bm()
    for i in range(18):
        a = 2 * math.pi * i / 18; r = 1.12 + rng.uniform(-.03, .03); s = rng.uniform(.09, .13)
        blob(bm, Vector((r * math.cos(a), r * math.sin(a), s * .45)), s * 1.2, s, s * .7, rot=(0, 0, rng.uniform(0, 6)), seg=10, rings=6)
    finish(bm, 'bluestones', bluestone, parent=root)
    # mammoth-tusk rib arches (three crossing arches around the hearth)
    bm = new_bm()
    for k in range(3):
        al = k * math.pi / 3 + .15
        for sx in (-1, 1):
            pts = []; rads = []
            for i in range(11):
                t = i / 10; th = 1.42 * t
                p = Vector((sx * .78 * math.cos(th) * (1 - .08 * t), .12 * math.sin(2 * th) * sx, 1.18 * math.sin(th) + .01))
                pts.append(rotz(p, al)); rads.append(.1 * (1 - t) ** .8 + .018)
            sweep(bm, pts, rads, sides=10, up=(0, 0, 1))
    finish(bm, 'tusks', ivory, parent=root)
    # hearth: rock ring + embers + flames
    bm = new_bm()
    for i in range(11):
        a = 2 * math.pi * i / 11; blob(bm, Vector((.24 * math.cos(a), .24 * math.sin(a), .04)), .065, .06, .05, rot=(0, 0, a), seg=7, rings=5, noise=rock_noise(rng, .25))
    finish(bm, 'hearth', rock, smooth=False, parent=root)
    bm = new_bm(); blob(bm, Vector((0, 0, .03)), .2, .2, .035, seg=12, rings=6); finish(bm, 'embers', ember, parent=root)
    bm = new_bm()
    for i in range(5):
        a = 2 * math.pi * i / 5; blob(bm, Vector((.07 * math.cos(a), .07 * math.sin(a), .13 + .03 * (i % 2))), .035, .035, .12, seg=8, rings=6)
    finish(bm, 'flames', flame, parent=root)
    # hide tent (north-west) with crossing poles
    tc = Vector((-.78, .72, 0)); bm = new_bm()
    rr = [[tc + Vector((r * math.cos(a), r * math.sin(a) * .9, z)) for a in [2 * math.pi * i / 14 for i in range(14)]]
          for z, r in ((0, .5), (.18, .43), (.4, .29), (.62, .13), (.74, .01))]
    loft(bm, rr, cap=(True, False)); finish(bm, 'tent', hide, parent=root)
    bm = new_bm()
    for i in range(5):
        a = 2 * math.pi * i / 5 + .3; sweep(bm, [tc + Vector((.42 * math.cos(a), .38 * math.sin(a), 0)), tc + Vector((0, 0, .98))], [.02, .012], sides=6)
    finish(bm, 'tentpoles', wood, parent=root)
    # banner pole with skull, blue cloth banner (team colour)
    bp = S_DIR * 1.28 + S_TAN * .15; bm = new_bm()
    sweep(bm, [bp, bp + Vector((0, 0, 1.75))], [.045, .035], sides=8); finish(bm, 'pole', wood, parent=root)
    bm = new_bm(); blob(bm, bp + Vector((0, 0, 1.83)), .085, .1, .075, seg=12, rings=8); blob(bm, bp + Vector((0, 0, 1.78)) + S_DIR * -.01, .06, .08, .045, seg=10, rings=6)
    for sx in (-1, 1): blob(bm, bp + Vector((0, 0, 1.85)) + S_DIR * .075 + S_TAN * .035 * sx, .02, .015, .022, seg=6, rings=4)
    finish(bm, 'skull', ivory, parent=root)
    bm = new_bm(); grid = []
    bw, bh = .46, .8
    for i in range(9):
        s = i / 8; row = []
        for j in range(5):
            w = j / 4; wave = .035 * math.sin(s * 5 + w * 2.2) * (.4 + w)
            row.append((bp + Vector((0, 0, 1.68 - bh * s)) + S_TAN * (.04 + bw * w * (1 - .22 * s)) + S_DIR * wave, (w, 1 - s)))
        grid.append(row)
    card(bm, grid); finish(bm, 'banner', cloth, closed=False, parent=root, box=False)
    # firewood + bone pile + hide drying rack props for density
    bm = new_bm()
    for i in range(5):
        base = Vector((.95, .35, .06 + .08 * (i // 3))) + Vector((0, .13 * (i % 3), 0)); sweep(bm, [base, base + Vector((.2, -.45, 0))], [.045, .04], sides=8)
    finish(bm, 'logs', wood, parent=root)
    bm = new_bm()
    for i in range(7):
        p = Vector((.55 + .12 * rng.random(), -.6 + .2 * rng.random(), .03)); a = rng.uniform(0, 6.28)
        sweep(bm, [p, p + Vector((.2 * math.cos(a), .2 * math.sin(a), .02))], [.02, .014], sides=6)
    finish(bm, 'bones', ivory, parent=root)
    return SimpleNamespace(name='towncenter', root=root, canvas=(320, 288), anchor=(160, 190), dirs=1, anims=STATIC)
