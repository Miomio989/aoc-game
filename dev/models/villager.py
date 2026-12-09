"""
Stone-Age villager (male, Blue player).  Rigged FK armature, rigid muscular body parts with overlapping joint blobs,
woven blue loincloth (team colour), fur shin-wraps, flint hand-axe.  Animations: idle / walk / work.
Model space: metres * S, character faces -Y, +X = character's left.
"""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'render'))
from types import SimpleNamespace
from mathutils import Vector
import bpyutil as U
from bpyutil import pbr, solid, blob, sweep, loft, finish, new_bm, bind, pose_bone, keyed

S = 0.9 / 1.75
def V(x, y, z): return Vector((x * S, y * S, z * S))

def build():
    skin = pbr('skin'); cloth = pbr('cloth_blue'); hide = pbr('hide'); wood = pbr('wood'); flint = pbr('flint')
    hair = solid('hair', (.055, .033, .02), rough=.55, spec=.6)
    eye = solid('eye', (.02, .015, .012), rough=.2, spec=1)
    J = lambda n, h, t, p=None: (n, tuple(Vector(h) * S), tuple(Vector(t) * S), p)
    bones = [J('pelvis', (0, 0, .95), (0, 0, 1.1)), J('spine', (0, 0, 1.1), (0, 0, 1.4), 'pelvis'),
             J('neck', (0, 0, 1.46), (0, 0, 1.56), 'spine'), J('head', (0, 0, 1.56), (0, 0, 1.78), 'neck')]
    for sd, sx in (('L', 1), ('R', -1)):
        bones += [J('upper_arm.' + sd, (sx * .2, 0, 1.43), (sx * .27, 0, 1.17), 'spine'),
                  J('forearm.' + sd, (sx * .27, 0, 1.17), (sx * .31, -.02, .93), 'upper_arm.' + sd),
                  J('hand.' + sd, (sx * .31, -.02, .93), (sx * .32, -.03, .80), 'forearm.' + sd),
                  J('thigh.' + sd, (sx * .10, 0, .92), (sx * .11, -.01, .50), 'pelvis'),
                  J('shin.' + sd, (sx * .11, -.01, .50), (sx * .11, 0, .09), 'thigh.' + sd),
                  J('foot.' + sd, (sx * .11, 0, .09), (sx * .11, -.14, .03), 'shin.' + sd)]
    arm = U.make_armature('villager_rig', bones)
    parts = []  # (bm, name, mat, bone, smooth)
    def part(name, mat, bone, build_fn, smooth=True, closed=True):
        bm = new_bm(); build_fn(bm); ob = finish(bm, name, mat, smooth=smooth, closed=closed); bind(ob, arm, bone); return ob
    ell = lambda rx, ry, z, k=14: [V(rx * math.cos(2 * math.pi * i / k), ry * math.sin(2 * math.pi * i / k), z) for i in range(k)]

    # --- torso -------------------------------------------------------------------
    def hips(bm): loft(bm, [ell(.155, .105, .86), ell(.158, .105, .98), ell(.14, .095, 1.12)], cap=(True, False))
    def chest(bm):
        loft(bm, [ell(.14, .095, 1.12), ell(.175, .112, 1.25), ell(.2, .12, 1.36), ell(.205, .105, 1.43), ell(.09, .07, 1.49)], cap=(False, True))
        blob(bm, V(.085, -.075, 1.33), .075 * S, .05 * S, .062 * S, seg=10, rings=7)   # pecs
        blob(bm, V(-.085, -.075, 1.33), .075 * S, .05 * S, .062 * S, seg=10, rings=7)
        for z in (1.12, 1.20):  # abs hint
            blob(bm, V(.04, -.098, z), .036 * S, .02 * S, .04 * S, seg=8, rings=5); blob(bm, V(-.04, -.098, z), .036 * S, .02 * S, .04 * S, seg=8, rings=5)
    part('hips', skin, 'pelvis', hips); part('chest', skin, 'spine', chest)
    part('neck', skin, 'neck', lambda bm: sweep(bm, [V(0, 0, 1.44), V(0, 0, 1.6)], [.056 * S, .05 * S], sides=10))
    def head(bm):
        blob(bm, V(0, .005, 1.67), .084 * S, .098 * S, .108 * S, seg=14, rings=10)
        blob(bm, V(0, -.035, 1.60), .062 * S, .062 * S, .05 * S, seg=12, rings=8)          # jaw
        blob(bm, V(0, -.098, 1.655), .014 * S, .024 * S, .026 * S, seg=8, rings=6)          # nose
        blob(bm, V(0, -.082, 1.705), .068 * S, .03 * S, .014 * S, seg=10, rings=6)          # brow
        for sx in (1, -1): blob(bm, V(sx * .088, .005, 1.665), .012 * S, .018 * S, .03 * S, seg=8, rings=6)  # ears
    part('head', skin, 'head', head)
    part('eyes', eye, 'head', lambda bm: [blob(bm, V(sx * .033, -.086, 1.68), .011 * S, .008 * S, .011 * S, seg=8, rings=6) for sx in (1, -1)])
    def hairmesh(bm):
        blob(bm, V(0, .018, 1.715), .092 * S, .105 * S, .088 * S, seg=14, rings=9)
        blob(bm, V(0, .055, 1.64), .08 * S, .07 * S, .105 * S, seg=12, rings=8)
        sweep(bm, [V(0, .07, 1.72), V(0, .15, 1.69), V(0, .19, 1.60), V(0, .2, 1.50)], [.038 * S, .032 * S, .024 * S, .01 * S], sides=8)  # tied pony-tail
        blob(bm, V(0, -.058, 1.585), .056 * S, .046 * S, .052 * S, seg=12, rings=8)         # beard
    part('hair', hair, 'head', hairmesh)

    # --- limbs -------------------------------------------------------------------
    for sd, sx in (('L', 1), ('R', -1)):
        part('ua_' + sd, skin, 'upper_arm.' + sd, lambda bm, sx=sx: (sweep(bm, [V(sx * .2, 0, 1.43), V(sx * .235, 0, 1.30), V(sx * .27, 0, 1.17)], [.058 * S, .056 * S, .043 * S], sides=10),
                                                       blob(bm, V(sx * .205, 0, 1.43), .068 * S, .066 * S, .066 * S, seg=12, rings=8)))
        part('fa_' + sd, skin, 'forearm.' + sd, lambda bm, sx=sx: (blob(bm, V(sx * .27, 0, 1.17), .045 * S, .045 * S, .045 * S, seg=10, rings=7),
                                                      sweep(bm, [V(sx * .27, 0, 1.17), V(sx * .29, -.01, 1.05), V(sx * .31, -.02, .93)], [.043 * S, .04 * S, .031 * S], sides=10)))
        part('hd_' + sd, skin, 'hand.' + sd, lambda bm, sx=sx: (blob(bm, V(sx * .315, -.025, .86), .034 * S, .026 * S, .05 * S, seg=10, rings=7),
                                                  blob(bm, V(sx * .31, -.035, .90), .036 * S, .034 * S, .034 * S, seg=10, rings=7)))
        part('wrap_' + sd, hide, 'forearm.' + sd, lambda bm, sx=sx: sweep(bm, [V(sx * .30, -.015, 1.0), V(sx * .31, -.02, .93)], [.046 * S, .045 * S], sides=12), closed=True)
        part('th_' + sd, skin, 'thigh.' + sd, lambda bm, sx=sx: (blob(bm, V(sx * .10, 0, .92), .09 * S, .09 * S, .09 * S, seg=12, rings=8),
                                                   sweep(bm, [V(sx * .10, 0, .92), V(sx * .105, -.005, .72), V(sx * .11, -.01, .50)], [.092 * S, .08 * S, .06 * S], sides=12)))
        part('sh_' + sd, skin, 'shin.' + sd, lambda bm, sx=sx: (blob(bm, V(sx * .11, -.01, .50), .062 * S, .062 * S, .062 * S, seg=10, rings=7),
                                                  sweep(bm, [V(sx * .11, -.01, .50), V(sx * .11, -.012, .30), V(sx * .11, 0, .09)], [.057 * S, .052 * S, .038 * S], sides=10)))
        part('fw_' + sd, hide, 'shin.' + sd, lambda bm, sx=sx: sweep(bm, [V(sx * .11, -.011, .40), V(sx * .11, -.006, .24), V(sx * .11, 0, .10)], [.066 * S, .062 * S, .054 * S], sides=14))
        part('ft_' + sd, skin, 'foot.' + sd, lambda bm, sx=sx: (blob(bm, V(sx * .11, -.07, .045), .042 * S, .105 * S, .036 * S, seg=10, rings=7),
                                                  blob(bm, V(sx * .11, 0, .07), .042 * S, .05 * S, .05 * S, seg=10, rings=7)))

    # --- loincloth (team colour) + belt ---------------------------------------------
    def skirt(bm):
        rings = []
        for z, rx, ry, amp in ((1.05, .172, .122, 0), (.97, .185, .135, .02), (.86, .205, .165, .04), (.74, .222, .19, .07)):
            ring = []
            for i in range(28):
                a = 2 * math.pi * i / 28; k = 1 + amp * math.sin(5 * a + 1.3) + amp * .5 * math.sin(9 * a)
                zz = z + (amp * .35 * math.sin(7 * a) if amp else 0)
                ring.append(V(rx * k * math.cos(a), ry * k * math.sin(a), zz))
            rings.append(ring)
        loft(bm, rings[::-1], flip=True)
    part('loincloth', cloth, 'pelvis', skirt, closed=False)
    part('belt', hide, 'pelvis', lambda bm: loft(bm, [ell(.178, .128, 1.0), ell(.182, .131, 1.045), ell(.178, .128, 1.09)], cap=(True, True)))
    part('knot', hide, 'pelvis', lambda bm: blob(bm, V(.03, -.13, 1.03), .035 * S, .025 * S, .04 * S, seg=8, rings=6))

    # --- stone hand-axe (right hand) -----------------------------------------------
    def axe(bm):
        sweep(bm, [V(-.315, -.03, .93), V(-.315, -.03, .66), V(-.315, -.03, .42)], [.021 * S, .019 * S, .017 * S], sides=8)
    part('axe_haft', wood, 'hand.R', axe)
    part('axe_head', flint, 'hand.R', lambda bm: blob(bm, V(-.315, -.03, .45), .016 * S, .085 * S, .062 * S, rot=(0.25, 0, 0), seg=8, rings=5), smooth=False)
    part('axe_bind', hide, 'hand.R', lambda bm: sweep(bm, [V(-.315, -.03, .50), V(-.315, -.03, .43)], [.03 * S, .03 * S], sides=10))

    arm.rotation_euler = (0, 0, 0)
    return SimpleNamespace(name='villager', root=arm, canvas=(112, 112), anchor=(56, 82), dirs=8,
                           anims={'idle': (8, lambda f: pose(arm, 'idle', f / 8)), 'walk': (12, lambda f: pose(arm, 'walk', f / 12)),
                                  'work': (10, lambda f: pose(arm, 'work', f / 10))})

def pose(arm, anim, t):
    for pb in arm.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0); pb.scale = (1, 1, 1)
    P = lambda n, **k: pose_bone(arm, n, **k)
    ph = 2 * math.pi * t; s = math.sin
    if anim == 'idle':
        P('pelvis', rz=1.8 * s(ph), loc=(0, 0, -.004 * S * (1 - math.cos(ph))))
        P('spine', rx=1.5 * s(ph + .6), rz=-1.2 * s(ph), scale=(1, 1, 1 + .012 * s(ph)))
        P('head', rx=-1.2 * s(ph + 1.2), rz=2.5 * s(ph + .4))
        P('upper_arm.L', rx=2 * s(ph + .5), ry=-4); P('upper_arm.R', rx=-2 * s(ph + .5) - 6, ry=4)
        P('forearm.L', rx=-8 - 1.5 * s(ph)); P('forearm.R', rx=-12 + 2 * s(ph + 1))
        P('thigh.L', rx=0); P('thigh.R', rx=-2); P('shin.R', rx=3)
    elif anim == 'walk':
        A, B = 33, 46
        for sd, off in (('L', 0), ('R', math.pi)):
            p = ph + off; th = A * s(p)
            P('thigh.' + sd, rx=-th); P('shin.' + sd, rx=8 + B * max(0, math.cos(p)) ** 1.3)
            P('foot.' + sd, rx=-(8 + B * max(0, math.cos(p)) ** 1.3) * .45 + th * .55 + (14 if s(p) < -.6 else 0))
            q = ph + math.pi - off; fwd = s(q)  # arm swings opposite to the same-side leg
            P('upper_arm.' + sd, rx=-27 * s(q), ry=(-4 if sd == 'L' else 4))
            P('forearm.' + sd, rx=-(18 + 14 * max(0, s(q))) - (10 if sd == 'R' else 0))
        P('pelvis', rz=7 * s(ph), loc=(0, 0, .018 * S * (math.cos(2 * ph) - 1)))
        P('spine', rx=4, rz=-5 * s(ph)); P('head', rx=-3, rz=-2 * s(ph))
    elif anim == 'work':  # chopping swing with the right arm: wind-up -> strike -> recover
        w = lambda keys: keyed(t, keys)
        up = w([(0, 15), (.30, 150), (.42, 158), (.54, 25), (.62, 30), (1.0, 15)])      # right shoulder (forward/up)
        el = w([(0, 18), (.30, 58), (.42, 62), (.54, 14), (.70, 22), (1.0, 18)])
        P('upper_arm.R', rx=-up, ry=w([(0, 4), (.4, 12), (1, 4)])); P('forearm.R', rx=-el)
        P('upper_arm.L', rx=-w([(0, 8), (.42, 38), (.54, 18), (1, 8)]), ry=-6); P('forearm.L', rx=-w([(0, 20), (.42, 42), (.54, 30), (1, 20)]))
        P('spine', rx=w([(0, 3), (.30, -5), (.42, -7), (.54, 22), (.66, 16), (1, 3)]), rz=w([(0, 0), (.4, 8), (.54, -9), (1, 0)]))
        P('head', rx=w([(0, 0), (.42, 4), (.54, -10), (1, 0)]))
        dip = w([(0, 0), (.30, .01), (.42, .01), (.54, -.05), (.66, -.035), (1, 0)])
        P('pelvis', rz=w([(0, 0), (.4, -6), (.54, 5), (1, 0)]), loc=(0, 0, dip * S))
        P('thigh.L', rx=-w([(0, 6), (.54, 22), (1, 6)])); P('thigh.R', rx=w([(0, 4), (.54, -10), (1, 4)]))
        P('shin.L', rx=w([(0, 8), (.54, 30), (1, 8)])); P('shin.R', rx=w([(0, 6), (.54, 12), (1, 6)]))
        P('foot.L', rx=w([(0, 0), (.54, -12), (1, 0)]))
