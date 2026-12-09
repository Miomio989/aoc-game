"""
Stone-Age buildings (generic Stone Age set, Blue player where team colour applies) + dugout fishing canoe.
House (2x2), Granary (3x3), Storage Pit (3x3), Barracks (3x3), Dock (3x3), Town Center (4x4), Canoe (8 directions).
Entrances face the camera (screen-down, world direction S_DIR).  Built on the shared kit in nature.py.
"""
import math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nature import *   # kit: nz, rock, log, post, box, jag_ring, thatch, flame, STATIC, S_DIR, S_TAN
import props

def mats():
    return dict(mud=pbr('mud', tint=(.78, .70, .62)), straw=pbr('wood', tint=(1.15, .95, .55)), wood=pbr('wood', tint=(.66, .56, .48)), dwood=pbr('wood', tint=(.42, .36, .32)),
                rock=pbr('rock', tint=(.8, .78, .76)), hide=pbr('hide', tint=(.78, .70, .62)), hide2=pbr('hide', tint=(.55, .46, .40)), ivory=pbr('ivory', tint=(.85, .8, .72)),
                cloth=pbr('cloth_blue', tint=(.6, .66, .9)), dark=solid('dark', (.018, .012, .01), rough=.9, spec=0), rope=solid('rope', (.30, .22, .13), rough=.8, spec=.1),
                ember=solid('ember', (1, .3, .05), rough=.6, emit=(1, .32, .06, 5)), flame=solid('flame', (1, .55, .1), rough=.6, emit=(1, .5, .08, 7)),
                clay=pbr('mud', tint=(1.0, .62, .45)), bluestone=solid('stone_blue', (.04, .20, .75), rough=.2, spec=.9, coat=.8, team=True))

def door(bm, c, w, h, depth=.05):
    blob(bm, c, w, depth, h, rot=(0, 0, math.radians(-135)), seg=14, rings=9)

# ================================================================ HOUSE
def build_house(variant=0):
    rng = random.Random(800 + variant); root = empty('house'); M = mats()
    bm = new_bm()
    for i in range(18): a = 2 * math.pi * i / 18; rock(bm, Vector((.74 * math.cos(a), .74 * math.sin(a), 0)), rng.uniform(.09, .14), rng, .65, .3, 8, 5)
    finish(bm, 'footing', M['rock'], smooth=False, parent=root)
    bm = new_bm(); loft(bm, [jag_ring(.71, 0, 36, rng, .03, 0), jag_ring(.69, .26, 36, rng, .04, 1), jag_ring(.67, .52, 36, rng, .03, 2)], cap=(True, False)); finish(bm, 'wall', M['mud'], parent=root)
    bm = new_bm()
    for i in range(14):
        a = 2 * math.pi * i / 14
        if abs(((a - math.radians(-45) + math.pi) % (2 * math.pi)) - math.pi) < .3: continue
        post(bm, Vector((.7 * math.cos(a), .7 * math.sin(a), 0)), .66, .026)
    for z in (.2, .45): loft(bm, [jag_ring(.715, z, 28, rng), jag_ring(.715, z + .028, 28, rng)], cap=(True, True))
    th = S_DIR * .7
    for sx in (-1, 1): post(bm, th + S_TAN * .2 * sx, .56, .03)
    log(bm, th - S_TAN * .24 + Vector((0, 0, .56)), th + S_TAN * .24 + Vector((0, 0, .56)), .03)
    finish(bm, 'frame', M['wood'], parent=root)
    bm = new_bm(); thatch(bm, rng, 1.02, .5, 1.46, 6, .13, n=44); finish(bm, 'thatch', M['straw'], parent=root, smooth=True, closed=False, uv_tile=.7)
    bm = new_bm(); door(bm, S_DIR * .665 + Vector((0, 0, .26)), .17, .27); finish(bm, 'door', M['dark'], parent=root)
    bm = new_bm()
    for i in range(6): a = 2 * math.pi * i / 6; log(bm, Vector((.12 * math.cos(a), .12 * math.sin(a), 1.4)), Vector((.0, 0, 1.78 + .04 * (i % 2))), .017, 6, .5)
    for i in range(7): a = rng.uniform(0, 6.28); log(bm, Vector((.95 * math.cos(a), .95 * math.sin(a), .08)), Vector((.95 * math.cos(a) + .3 * math.cos(a + 1.2), .95 * math.sin(a) + .3 * math.sin(a + 1.2), .08)), .035, 7, .9) if i < 4 else None
    finish(bm, 'poles', M['wood'], parent=root)
    bm = new_bm(); c = S_DIR * .98 - S_TAN * .55
    for sx in (-1, 1): post(bm, c + S_TAN * .22 * sx, .55, .02)
    log(bm, c - S_TAN * .22 + Vector((0, 0, .52)), c + S_TAN * .22 + Vector((0, 0, .52)), .02)
    finish(bm, 'rack', M['wood'], parent=root)
    bm = new_bm(); loft(bm, [[c + Vector((.2 * math.sin(2 * math.pi * k / 10) * (.3 + z), 0, 0)) * 0 + S_TAN * (-.2 + .4 * k / 9) + Vector((0, 0, .5 - .3 * z * (1 + .2 * math.sin(k)))) for k in range(10)] for z in (0, 1)][:1] * 2, cap=(False, False)) if False else None
    finish_hide = new_bm()
    for k in range(9): t = k / 8; finish_hide  # placeholder keeps layout simple
    return SimpleNamespace(name='house', root=root, canvas=(192, 176), anchor=(96, 118), dirs=1, anims=STATIC)

# ================================================================ GRANARY
def build_granary(variant=0):
    rng = random.Random(810); root = empty('granary'); M = mats(); H = .62
    bm = new_bm()
    for sx, sy in ((-1, -1), (-1, 1), (1, -1), (1, 1), (0, -1.2), (0, 1.2)): post(bm, Vector((sx * .95, sy * .8, -.04)), H + .06, .06, 8)
    for sy in (-.8, .8): log(bm, Vector((-1.0, sy, H - .06)), Vector((1.0, sy, H - .06)), .05)
    for sx in (-.95, .95): log(bm, Vector((sx, -.85, H - .12)), Vector((sx, .85, H - .12)), .045)
    for i in range(14): box(bm, Vector((-.9 + .14 * i, 0, H + .02)), .13, 1.9, .05, rng.uniform(-.02, .02))
    finish(bm, 'platform', M['wood'], parent=root, uv_tile=.6)
    bm = new_bm(); bt = new_bm()
    for k, (cx, cy, r, h) in enumerate(((-.5, .15, .46, .78), (.5, .35, .42, .7), (.05, -.45, .4, .66))):
        rows = [[Vector((cx + (r * (.9 + .12 * math.sin(math.pi * t)) * (1 + .04 * math.sin(16 * a + t * 20))) * math.cos(a), cy + (r * (.9 + .12 * math.sin(math.pi * t)) * (1 + .04 * math.sin(16 * a + t * 20))) * math.sin(a), H + .05 + h * t)) for a in [2 * math.pi * i / 30 for i in range(30)]] for t in [j / 6 for j in range(7)]]
        loft(bm, rows, cap=(True, False))
        thatch(bt, rng, r * 1.25, H + .05 + h - .05, H + .05 + h + .46, 4, .08, n=30) if False else None
        c = Vector((cx, cy, 0)); tb = new_bm(); thatch(tb, rng, r * 1.3, H + h - .02, H + h + .48, 4, .09, n=30); bmesh_copy = tb
        me_verts = [bt.verts.new(v.co + c) for v in tb.verts]; vmap = {v.index: me_verts[i] for i, v in enumerate(tb.verts)}
        for f in tb.faces:
            try: bt.faces.new([vmap[v.index] for v in f.verts])
            except ValueError: pass
        tb.free()
    finish(bm, 'silos', pbr('palm_trunk', tint=(1.15, .92, .55)), parent=root); finish(bt, 'caps', M['straw'], parent=root, closed=False, uv_tile=.7)
    bm = new_bm(); lad = S_DIR * 1.15 - S_TAN * .2
    for sx in (-1, 1): log(bm, lad + S_TAN * .13 * sx, lad + S_TAN * .13 * sx - S_DIR * -.0 + Vector((0, 0, H + .05)) + S_DIR * -.35, .025)
    for i in range(5): z = .1 + .11 * i; log(bm, lad - S_TAN * .13 + Vector((0, 0, z)) - S_DIR * .07 * i * 0, lad + S_TAN * .13 + Vector((0, 0, z)), .016, 6)
    finish(bm, 'ladder', M['wood'], parent=root)
    bm = new_bm()
    for i in range(5): a = rng.uniform(0, 6.28); blob(bm, S_DIR * 1.0 + S_TAN * (.5 + .12 * i) + Vector((0, 0, .11)), .16, .13, .15, rot=(0, 0, a), seg=9, rings=6, noise=nz(rng, .15))
    finish(bm, 'sacks', M['hide'], parent=root)
    return SimpleNamespace(name='granary', root=root, canvas=(288, 240), anchor=(144, 150), dirs=1, anims=STATIC)

# ================================================================ STORAGE PIT
def build_storagepit(variant=0):
    rng = random.Random(820); root = empty('storagepit'); M = mats()
    bm = new_bm(); loft(bm, [jag_ring(1.25, 0, 40, rng, .04), jag_ring(1.18, .06, 40, rng, .05), jag_ring(1.0, .02, 40, rng, .02), jag_ring(.92, -.2, 40, rng, 0), jag_ring(.001, -.2, 40, rng, 0)], cap=(True, False))
    finish(bm, 'pit', M['dark'], parent=root, box=False)
    bm = new_bm(); loft(bm, [jag_ring(1.3, 0, 40, rng, .03), jag_ring(1.26, .07, 40, rng, .04), jag_ring(1.1, .09, 40, rng, .03)], cap=(True, True)); finish(bm, 'rim', M['mud'], parent=root)
    bm = new_bm()
    for i in range(22): a = 2 * math.pi * i / 22; rock(bm, Vector((1.16 * math.cos(a), 1.16 * math.sin(a), 0)), rng.uniform(.11, .17), rng, .6, .3, 8, 5)
    finish(bm, 'stones', M['rock'], smooth=False, parent=root)
    bm = new_bm()
    for sx, sy in ((-.9, .55), (.9, .55), (-.9, -.35), (.9, -.35)): post(bm, Vector((sx * .78, sy * 1.0, .0)), 1.0 + .08 * rng.random(), .05, 8)
    finish(bm, 'poles', M['wood'], parent=root)
    bm = new_bm(); hh = new_bm()
    pts = [(-.7, .55, .98), (.7, .55, .98), (.7, -.35, .78), (-.7, -.35, .78)]
    for r in range(8):
        pass
    sheet(bm, [[Vector((-.95 + 1.9 * k / 12, .62 - .35 * t, 1.04 - .34 * t + .03 * math.sin(k * 1.7 + t * 4))) for k in range(13)] for t in [j / 6 for j in range(7)]])
    finish(bm, 'roof', M['hide2'], parent=root, closed=False, smooth=True, uv_tile=.5)
    bm = new_bm()
    for i in range(3):
        prof = [(.0, .1), (.07, .17), (.17, .22), (.28, .19), (.34, .12), (.37, .09)]
        c = Vector((-.5 + .5 * i, -.55 + .1 * (i % 2), 0)); loft(bm, [[c + Vector((r * math.cos(a), r * math.sin(a), z)) for a in [2 * math.pi * k / 16 for k in range(16)]] for z, r in prof], cap=(True, False))
    finish(bm, 'jars', M['clay'], parent=root)
    bm = new_bm()
    for i in range(9): blob(bm, Vector((rng.uniform(-.5, .5), rng.uniform(-.55, .3), -.05 + .07 * rng.random())), rng.uniform(.14, .22), rng.uniform(.12, .2), .09, rot=(0, 0, rng.uniform(0, 6)), seg=9, rings=6, noise=nz(rng, .2))
    finish(bm, 'bundles', M['hide'], parent=root)
    bm = new_bm()
    for i in range(14): a = rng.uniform(0, 6.28); p = Vector((rng.uniform(-.7, .7), rng.uniform(-.6, .3), .05)); log(bm, p, p + Vector((.2 * math.cos(a), .2 * math.sin(a), .02)), .018, 6)
    finish(bm, 'bones', M['ivory'], parent=root)
    return SimpleNamespace(name='storagepit', root=root, canvas=(288, 224), anchor=(144, 140), dirs=1, anims=STATIC)

# ================================================================ BARRACKS
def build_barracks(variant=0):
    rng = random.Random(830); root = empty('barracks'); M = mats()
    bm = new_bm(); loft(bm, [jag_ring(1.7, 0, 44, rng, .03), jag_ring(1.62, .04, 44, rng, .03), jag_ring(1.0, .05, 44, rng, .02)], cap=(True, True)); finish(bm, 'yard', pbr('mud', tint=(.62, .54, .48)), parent=root)
    bm = new_bm(); sk = new_bm(); gap = math.radians(-45)
    n = 40
    for i in range(n):
        a = 2 * math.pi * i / n + rng.uniform(-.02, .02)
        if abs(((a - gap + math.pi) % (2 * math.pi)) - math.pi) < .42: continue
        r = 1.52 + rng.uniform(-.03, .03); h = rng.uniform(.95, 1.35); p = Vector((r * math.cos(a), r * math.sin(a), -.04)); w = .055
        sweep(bm, [p, p + Vector((0, 0, h * .85)), p + Vector((0, 0, h))], [w, w * .92, w * .12], sides=7)
    for z in (.35, .75): loft(bm, [jag_ring(1.52, z, 44, rng), jag_ring(1.52, z + .03, 44, rng)], cap=(True, True)) if False else None
    finish(bm, 'palisade', M['dwood'], parent=root, uv_tile=.5)
    bm = new_bm()
    for sx in (-1, 1):                                       # gate posts + skull totems
        c = S_DIR * 1.52 + S_TAN * .52 * sx; post(bm, c, 1.55, .075, 8)
    log(bm, S_DIR * 1.52 - S_TAN * .52 + Vector((0, 0, 1.3)), S_DIR * 1.52 + S_TAN * .52 + Vector((0, 0, 1.3)), .05, 8)
    finish(bm, 'gate', M['wood'], parent=root)
    bm = new_bm()
    for sx in (-1, 1): blob(bm, S_DIR * 1.5 + S_TAN * .52 * sx + Vector((0, 0, 1.62)), .075, .09, .07, seg=12, rings=8)
    blob(bm, S_DIR * 1.5 + Vector((0, 0, 1.44)), .07, .085, .065, seg=12, rings=8)
    finish(bm, 'skulls', M['ivory'], parent=root)
    bm = new_bm(); tc = Vector((-.55, .55, 0))                  # long hide shelter
    for k in range(2):
        c = tc + Vector((.5 * k, -.5 * k, 0)); loft(bm, [[c + Vector((r * math.cos(a), r * .85 * math.sin(a), z)) for a in [2 * math.pi * i / 16 for i in range(16)]] for z, r in ((0, .62), (.3, .5), (.65, .3), (.92, .12), (1.05, .01))], cap=(True, False))
    finish(bm, 'tents', M['hide2'], parent=root)
    bm = new_bm()
    for k in range(2):
        c = tc + Vector((.5 * k, -.5 * k, 0))
        for i in range(6): a = 2 * math.pi * i / 6 + .3; log(bm, c + Vector((.55 * math.cos(a), .5 * math.sin(a), 0)), c + Vector((0, 0, 1.18)), .018, 6, .6)
    finish(bm, 'tentpoles', M['wood'], parent=root)
    bm = new_bm(); rk = Vector((.7, .6, 0))                     # weapon rack with clubs + spears
    for sx in (-1, 1): post(bm, rk + S_TAN * (.4 * sx), .62, .03)
    for i in range(6): p = rk + S_TAN * (-.3 + .12 * i); sweep(bm, [p + Vector((0, 0, .08)), p + Vector((0, 0, .45)), p + Vector((0, 0, .66))], [.018, .028, .04 if i % 2 else .006], sides=7)
    finish(bm, 'rack', M['wood'], parent=root)
    bm = new_bm(); dm = Vector((-.2, -.9, 0)); post(bm, dm, 1.0, .045, 8); log(bm, dm + S_TAN * -.3 + Vector((0, 0, .8)), dm + S_TAN * .3 + Vector((0, 0, .8)), .03)
    finish(bm, 'dummy', M['wood'], parent=root)
    bm = new_bm(); blob(bm, dm + Vector((0, 0, .66)), .17, .14, .26, seg=10, rings=7, noise=nz(rng, .12)); blob(bm, dm + Vector((0, 0, 1.0)), .1, .1, .1, seg=9, rings=6); finish(bm, 'dummy_body', M['hide'], parent=root)
    bm = new_bm(); fp = Vector((.1, .0, 0))
    for i in range(10): a = 2 * math.pi * i / 10; rock(bm, fp + Vector((.2 * math.cos(a), .2 * math.sin(a), 0)), .06, rng, .7, .3, 7, 5)
    finish(bm, 'firering', M['rock'], smooth=False, parent=root)
    bm = new_bm(); blob(bm, fp + Vector((0, 0, .03)), .17, .17, .03, seg=12, rings=5); finish(bm, 'embers', M['ember'], parent=root)
    bm = new_bm(); flame(bm, fp, rng, .26, 5, .055); finish(bm, 'flames', M['flame'], parent=root)
    bm = new_bm(); bp = S_DIR * 1.9 + S_TAN * 1.1; post(bm, bp, 2.0, .04, 8); finish(bm, 'bannerpole', M['wood'], parent=root)
    bm = new_bm(); grid = []
    for i in range(9):
        s = i / 8; row = []
        for j in range(5):
            w = j / 4; wave = .03 * math.sin(s * 5 + w * 2.2) * (.4 + w); row.append((bp + Vector((0, 0, 1.9 - .8 * s)) + S_TAN * (.04 + .44 * w * (1 - .2 * s)) + S_DIR * wave, (w, 1 - s)))
        grid.append(row)
    props.card(bm, grid); finish(bm, 'banner', M['cloth'], closed=False, parent=root, box=False)
    return SimpleNamespace(name='barracks', root=root, canvas=(352, 288), anchor=(176, 176), dirs=1, anims=STATIC)

# ================================================================ DOCK (pier extends toward world -Y, i.e. screen lower-left)
def build_dock(variant=0):
    rng = random.Random(840); root = empty('dock'); M = mats(); H = .22
    bm = new_bm(); pw = .5
    for i in range(22): y = .8 - .15 * i; box(bm, Vector((0, y, H)), pw * 2, .13, .045, rng.uniform(-.015, .015) * 0)
    for i in range(10): box(bm, Vector((-.55 + .0, 0, H)), 0, 0, 0) if False else None
    for i in range(7): box(bm, Vector((.75 + .0 * i, -2.2 + .0, H)), 0, 0, 0) if False else None
    for i in range(8): box(bm, Vector((-.9 + .15 * i, -2.35, H)), .13, 1.0, .045)            # T-head
    finish(bm, 'deck', M['wood'], parent=root, uv_tile=.5)
    bm = new_bm()
    for y in (.7, -.2, -1.1, -2.0, -2.8):
        for sx in (-1, 1): post(bm, Vector((sx * .5, y, -.55)), H + .75 + (.12 if y < -2 else 0), .06, 8)
    for sx in (-.85, .85): post(bm, Vector((sx, -2.35, -.55)), H + .6, .06, 8)
    for y in (.7, -.2, -1.1, -2.0): log(bm, Vector((-.5, y, H - .06)), Vector((.5, y, H - .06)), .045)
    for sx in (-.5, .5): log(bm, Vector((sx, .8, H - .1)), Vector((sx, -2.85, H - .1)), .04)
    finish(bm, 'piles', M['dwood'], parent=root)
    bm = new_bm()
    for i in range(3): c = Vector((.28, -.9 - .5 * i, H + .04)); loft(bm, [[c + Vector((r * math.cos(a), r * math.sin(a), z)) for a in [2 * math.pi * k / 12 for k in range(12)]] for z, r in ((0, .08), (.04, .095), (.09, .08))], cap=(True, False))
    finish(bm, 'ropes', M['rope'], parent=root)
    bm = new_bm()
    for i in range(3): a = rng.uniform(0, 6); blob(bm, Vector((-.25, -.4 - .55 * i, H + .12)), .17, .14, .1, rot=(0, 0, a), seg=9, rings=6, noise=nz(rng, .16))
    finish(bm, 'baskets', pbr('palm_trunk', tint=(1.15, .92, .55)), parent=root)
    bm = new_bm(); fs = solid('fish', (.55, .62, .66), rough=.25, spec=.9, metal=.5)
    for i in range(5): p = Vector((-.22 + .08 * (i % 2), -.4 - .55 * (i // 2) * 0 - .12 * i, H + .2)); sweep(bm, [p, p + Vector((.1, 0, .0))], [.03, .02], sides=7)
    finish(bm, 'fish', fs, parent=root)
    bm = new_bm(); p0 = Vector((-.5, -1.55, H)); post(bm, p0, .7, .03); post(bm, p0 + Vector((0, -.8, 0)), .7, .03); log(bm, p0 + Vector((0, 0, .66)), p0 + Vector((0, -.8, .66)), .022)
    finish(bm, 'netrack', M['wood'], parent=root)
    bm = new_bm(); sheet(bm, [[p0 + Vector((.03 * math.sin(k * 2.2 + t * 3), -.8 * k / 9, .66 - .42 * t * (1 + .15 * math.sin(k * 1.3)))) for k in range(10)] for t in [j / 5 for j in range(6)]])
    finish(bm, 'net', M['rope'], parent=root, closed=False, box=False)
    return SimpleNamespace(name='dock', root=root, canvas=(288, 256), anchor=(144, 120), dirs=1, anims=STATIC)

# ================================================================ TOWN CENTER (4x4, Blue player)
def build_towncenter(variant=0):
    rng = random.Random(850); root = empty('towncenter'); M = mats()
    bm = new_bm(); loft(bm, [jag_ring(2.15, 0, 56, rng, .02), jag_ring(2.08, .05, 56, rng, .02), jag_ring(1.8, .07, 56, rng, .02), jag_ring(.01, .07, 56, rng, 0)], cap=(True, False)); finish(bm, 'plaza', pbr('mud', tint=(.66, .58, .5)), parent=root)
    bm = new_bm()
    for i in range(26): a = 2 * math.pi * i / 26; r = 1.92; s = rng.uniform(.09, .13); blob(bm, Vector((r * math.cos(a), r * math.sin(a), s * .45)), s * 1.2, s, s * .7, rot=(0, 0, rng.uniform(0, 6)), seg=10, rings=6)
    finish(bm, 'bluestones', M['bluestone'], parent=root)
    # great hide hall (elongated dome, patchwork panels)
    hc = Vector((-.25, .35, 0)); bm = new_bm(); rows = []
    for z, r in ((0, 1.18), (.12, 1.2), (.4, 1.08), (.75, .84), (1.08, .52), (1.32, .22), (1.42, .0)):
        rows.append([hc + Vector((r * 1.12 * (1 + .03 * math.sin(7 * a + z * 5)) * math.cos(a), r * .94 * (1 + .03 * math.sin(7 * a + z * 5)) * math.sin(a), z)) for a in [2 * math.pi * i / 44 for i in range(44)]])
    loft(bm, rows, cap=(True, True)); finish(bm, 'hall', M['hide'], parent=root)
    bm = new_bm()                                               # patchwork overlays
    for k in range(9):
        a = 2 * math.pi * k / 9 + .2; t0, t1 = .18, 1.0
        rowsp = [[hc + Vector(((r * 1.12 + .018) * math.cos(a + w * .6), (r * .94 + .018) * math.sin(a + w * .6), z)) for w in (0, .5, 1)] for z, r in ((.04, 1.19), (.4, 1.09), (.75, .85), (1.08, .53))]
        sheet(bm, [list(r) for r in rowsp])
    finish(bm, 'patches', M['hide2'], parent=root, closed=False, uv_tile=.4)
    bm = new_bm()                                               # rib poles
    for i in range(9):
        a = 2 * math.pi * i / 9; log(bm, hc + Vector((1.2 * 1.12 * math.cos(a), 1.2 * .94 * math.sin(a), 0)), hc + Vector((0, 0, 1.62)), .028, 6, .5)
    finish(bm, 'ribs', M['wood'], parent=root)
    bm = new_bm(); door(bm, hc + S_DIR * 1.1 + Vector((0, 0, .38)), .3, .4); finish(bm, 'door', M['dark'], parent=root)
    # mammoth tusk arch over the door
    bm = new_bm()
    for sx in (-1, 1):
        pts = []; rads = []; base = hc + S_DIR * 1.12 + S_TAN * .42 * sx
        for i in range(11):
            t = i / 10; th = 1.45 * t; p = base + S_TAN * (-sx * .42 * (1 - math.cos(th)) * 1.1) + Vector((0, 0, .95 * math.sin(th))) + S_DIR * (.18 * math.sin(th * 2))
            pts.append(p); rads.append(.075 * (1 - t) ** .8 + .014)
        sweep(bm, pts, rads, sides=10)
    finish(bm, 'tusks', M['ivory'], parent=root)
    # palisade of stakes (north half) + totem + braziers
    bm = new_bm(); gap = math.radians(-45)
    for i in range(34):
        a = math.radians(40 + 280 * i / 34 + rng.uniform(-2, 2))
        if abs(((a - gap + math.pi) % (2 * math.pi)) - math.pi) < .9: continue
        p = Vector((1.95 * math.cos(a), 1.95 * math.sin(a), -.04)); h = rng.uniform(.65, .95); sweep(bm, [p, p + Vector((0, 0, h * .85)), p + Vector((0, 0, h))], [.05, .045, .008], sides=7)
    finish(bm, 'stakes', M['dwood'], parent=root, uv_tile=.5)
    bm = new_bm(); bp = S_DIR * 1.5 + S_TAN * .95; post(bm, bp, 2.1, .055, 8); finish(bm, 'totem', M['wood'], parent=root)
    bm = new_bm()
    for z, s in ((1.9, .1), (1.58, .085)): blob(bm, bp + Vector((0, 0, z)), s, s * 1.1, s * .9, seg=12, rings=8)
    finish(bm, 'skulls', M['ivory'], parent=root)
    bm = new_bm(); grid = []
    for i in range(9):
        s = i / 8; row = []
        for j in range(5):
            w = j / 4; wave = .035 * math.sin(s * 5 + w * 2.2) * (.4 + w); row.append((bp + Vector((0, 0, 1.78 - .9 * s)) + S_TAN * (.05 + .52 * w * (1 - .22 * s)) + S_DIR * wave, (w, 1 - s)))
        grid.append(row)
    props.card(bm, grid); finish(bm, 'banner', M['cloth'], closed=False, parent=root, box=False)
    for k, sx in enumerate((-1, 1)):                            # braziers flanking the entrance
        bc = hc + S_DIR * 1.75 + S_TAN * .85 * sx; bm = new_bm(); post(bm, bc, .5, .035, 7)
        sweep(bm, [bc + Vector((0, 0, .5)), bc + Vector((0, 0, .56))], [.12, .1], sides=10); finish(bm, 'brazier%d' % k, M['dwood'], parent=root)
        bm = new_bm(); blob(bm, bc + Vector((0, 0, .58)), .1, .1, .03, seg=10, rings=5); finish(bm, 'bemb%d' % k, M['ember'], parent=root)
        bm = new_bm(); flame(bm, bc + Vector((0, 0, .56)), rng, .3, 5, .06); finish(bm, 'bfl%d' % k, M['flame'], parent=root)
    bm = new_bm()
    for i in range(7): a = rng.uniform(0, 6.28); d = rng.uniform(1.4, 1.75); rock(bm, Vector((d * math.cos(a), d * math.sin(a), 0)), rng.uniform(.1, .2), rng, .7, .32, 8, 5)
    finish(bm, 'rocks', M['rock'], smooth=False, parent=root)
    return SimpleNamespace(name='towncenter', root=root, canvas=(448, 384), anchor=(224, 232), dirs=1, anims=STATIC)

# ================================================================ DUGOUT CANOE (fishing boat), 8 directions
def build_canoe(variant=0):
    rng = random.Random(860); root = empty('canoe'); M = mats()
    L = 1.5; bm = new_bm(); rows = []
    for i in range(15):
        t = i / 14; x = -L / 2 + L * t; w = .21 * math.sin(math.pi * (.06 + .88 * t)) ** .7 + .01; zb = .0 + .1 * (2 * t - 1) ** 4
        rows.append([Vector((x, w * math.cos(a) * 1.0, zb + .13 + .1 * math.sin(a) * (1 if math.sin(a) > 0 else .9) * 1.0 - (.0 if math.sin(a) > 0 else .02))) for a in [2 * math.pi * k / 14 + .0 for k in range(14)]])
    loft(bm, rows, cap=(True, True)); finish(bm, 'hull', pbr('wood', tint=(.55, .45, .38)), parent=root, uv_tile=.5)
    bm = new_bm(); loft(bm, [[Vector((-L / 2 + L * t, .165 * math.sin(math.pi * (.1 + .8 * t)) ** .7 * math.cos(a), .2 + .01)) for a in [2 * math.pi * k / 14 for k in range(14)]] for t in (.18, .5, .82)][:1] * 0 or [[Vector((0, 0, 0))] * 3], cap=(False, False)) if False else None
    bm = new_bm(); blob(bm, Vector((0, 0, .21)), .62, .12, .035, seg=16, rings=5); finish(bm, 'interior', M['dark'], parent=root)
    bm = new_bm()
    sweep(bm, [Vector((.05, .04, .25)), Vector((.45, .5, .5)), Vector((.8, .9, .22))], [.012, .012, .016], sides=6); blob(bm, Vector((.8, .9, .2)), .02, .1, .05, rot=(0, 0, .5), seg=8, rings=5)
    finish(bm, 'paddle', M['wood'], parent=root)
    bm = new_bm(); blob(bm, Vector((-.22, .0, .27)), .15, .09, .06, seg=10, rings=6, noise=nz(rng, .3, 2.5)); finish(bm, 'net', M['rope'], parent=root)
    bm = new_bm()
    for i in range(3): blob(bm, Vector((.2 + .1 * i, .02 * (i - 1), .26)), .07, .02, .022, rot=(0, 0, rng.uniform(-.4, .4)), seg=8, rings=5)
    finish(bm, 'fish', solid('fish', (.55, .62, .66), rough=.25, spec=.9, metal=.5), parent=root)
    return SimpleNamespace(name='canoe', root=root, canvas=(160, 128), anchor=(80, 78), dirs=8, anims={'idle': (1, lambda f: None)})
