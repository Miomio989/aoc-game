"""
Stone-Age humans v2 -- villager roles + clubman.  (MBSE dev resource, Blender/bpy)
===============================================================================
* ONE continuous anatomical body mesh per character: a stick-figure skeleton with per-joint radii (muscle bulges for
  deltoid / biceps / forearm / quad / calf, hands, feet with heel + toes) is grown with Blender's Skin modifier,
  Catmull-Clark subdivided and then weighted to the armature with heat-map (automatic) weights.  No detached limbs,
  no sphere-and-cylinder puppets: elbows, knees, shoulders and hips deform like a real production base mesh.
* Face detail (brow ridge, nose, cheekbones, lips, ears, eyes), strand hair + beard, fur / cloth garments with
  ragged hems that follow the thighs (hand-painted weights), bracers, boots, bone necklace, pelts, baskets ...
* Roles: villager (empty-handed, club only in the attack anim), builder (maul), lumberjack (flint axe),
  forager (reed basket), hunter (spear + pelt), fisher (leister + fish), clubman (infantry).
* Animations (8 directions rendered by render_assets.py): idle / walk / one action each.
Model space: metres * S, character faces -Y, +X is the character's left, hand grips along the bone axis (-Z at rest).
"""
import math, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'render'))
from types import SimpleNamespace
from mathutils import Vector
import bpy, bmesh
import bpyutil as U
from bpyutil import pbr, solid, blob, sweep, loft, finish, new_bm, bind, pose_bone, keyed

S = 0.9 / 1.75
def V(x, y, z): return Vector((x * S, y * S, z * S))
def ring(rx, ry, z, k=16, cx=0.0, cy=0.0): return [V(cx + rx * math.cos(2 * math.pi * i / k), cy + ry * math.sin(2 * math.pi * i / k), z) for i in range(k)]
def blob_s(bm, c, rx, ry, rz, **k): return blob(bm, c, rx * S, ry * S, rz * S, **k)
def rnoise(rng, amp=.3):
    vs = [(Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized() * rng.uniform(1.5, 3.4), rng.uniform(0, 6.28)) for _ in range(4)]
    return lambda d: 1 + amp * sum(math.sin(v.dot(d) + ph) for v, ph in vs) / 2

# ---------------------------------------------------------------- body (skin modifier)
def body_graph(bulk=1.0, sx_list=(1, -1)):
    """returns verts [(pos, (rx, ry))], edges.  radii in metres (x lateral, y front-back)."""
    P, E = [], []
    def add(p, r, par=None, k=1.0):
        P.append((V(*p), (r[0] * S * k, r[1] * S * k)))
        if par is not None: E.append((par, len(P) - 1))
        return len(P) - 1
    b = bulk
    pel = add((0, 0, .95), (.150, .104), None, b)
    bel = add((0, 0, 1.07), (.142, .100), pel, b)
    rib = add((0, -.003, 1.20), (.168, .112), bel, b)
    che = add((0, -.006, 1.33), (.190, .120), rib, b)
    nbs = add((0, .004, 1.455), (.082, .074), che, b)
    nck = add((0, .010, 1.545), (.056, .056), nbs)
    skl = add((0, .012, 1.625), (.066, .076), nck)
    hed = add((0, .010, 1.70), (.083, .099), skl)
    add((0, -.040, 1.628), (.060, .052), skl)          # jaw / chin
    for sx in sx_list:
        add((sx * .088, -.074, 1.335), (.078, .050), che, b)             # pectoral
        add((sx * .105, .062, 1.295), (.068, .050), che, b)              # latissimus
        add((sx * .075, .008, 1.478), (.052, .046), nbs, b)              # trapezius
        cla = add((sx * .115, -.004, 1.430), (.048, .050), che, b)
        sho = add((sx * .205, 0, 1.405), (.066, .066), cla, b)           # deltoid
        ua1 = add((sx * .232, .002, 1.30), (.056, .058), sho, b)         # biceps / triceps
        elb = add((sx * .262, .004, 1.165), (.042, .044), ua1, b)
        fa1 = add((sx * .282, -.008, 1.07), (.047, .047), elb, b)        # forearm belly
        wri = add((sx * .303, -.020, .935), (.029, .024), fa1)
        pal = add((sx * .313, -.030, .875), (.038, .030), wri)           # palm / fist
        add((sx * .318, -.054, .828), (.034, .027), pal)                  # fingers / curled knuckles
        add((sx * .292, -.058, .862), (.011, .011), pal)                  # thumb
        hip = add((sx * .092, 0, .925), (.088, .092), pel, b)
        th1 = add((sx * .100, -.002, .800), (.090, .092), hip, b)        # quadriceps
        th2 = add((sx * .105, -.004, .655), (.075, .078), th1, b)
        kne = add((sx * .110, -.008, .505), (.058, .060), th2)
        clf = add((sx * .112, .012, .405), (.057, .064), kne)            # gastrocnemius
        shn = add((sx * .112, .002, .250), (.044, .044), clf)
        ank = add((sx * .112, 0, .105), (.034, .034), shn)
        hl = add((sx * .112, .030, .048), (.036, .042), ank)               # heel
        bal = add((sx * .112, -.115, .034), (.044, .030), ank)           # ball of foot
        add((sx * .112, -.185, .024), (.038, .020), bal)                  # toes
    return P, E

def build_body_mesh(mat, bulk=1.0):
    P, E = body_graph(bulk)
    me = bpy.data.meshes.new('skin_ctrl'); me.from_pydata([p for p, _ in P], E, [])
    ob = bpy.data.objects.new('skin_ctrl', me); bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    md = ob.modifiers.new('skin', 'SKIN'); md.branch_smoothing = 0.9; md.use_smooth_shade = True
    ob.modifiers.new('sub', 'SUBSURF').levels = 2; ob.modifiers['sub'].render_levels = 2
    sv = me.skin_vertices[0].data
    for i, (_, r) in enumerate(P): sv[i].radius = r
    sv[0].use_root = True
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg)
    me2 = bpy.data.meshes.new_from_object(ev, depsgraph=dg)
    bpy.data.objects.remove(ob); bpy.data.meshes.remove(me)
    bm = bmesh.new(); bm.from_mesh(me2); bpy.data.meshes.remove(me2)
    return finish(bm, 'body', mat, uv_tile=.45)

def auto_weight(ob, arm):
    for o in bpy.data.objects: o.select_set(False)
    ob.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    print('auto-weight groups:', len(ob.vertex_groups), 'verts', len(ob.data.vertices))

BONE_R = {'pelvis': .17, 'spine': .20, 'neck': .06, 'head': .115, 'upper_arm': .062, 'forearm': .05, 'hand': .042, 'thigh': .105, 'shin': .066, 'foot': .05}

def dist_weight(ob, arm, bones, power=5.0, smooth=4):
    """Volume-aware skinning: a vertex belongs to the bone whose *tube* (distance / bone radius) it sits in, soft-blended at the joints,
    then Laplacian-smoothed over the mesh graph.  Deterministic replacement for heat-map weights (which fail on thin limbs)."""
    segs = []
    for n, h, t, _ in bones:
        h = Vector(h); t = Vector(t)
        if n == 'spine': t = t + Vector((0, 0, .07 * S))
        segs.append((n, h, t, BONE_R[n.split('.')[0]] * S))
    me = ob.data; W = []
    for v in me.vertices:
        w = {}
        for n, h, t, R in segs:
            d = t - h; u = max(0.0, min(1.0, (v.co - h).dot(d) / d.length_squared)); w[n] = max((v.co - (h + d * u)).length / R, .06) ** -power
        top = sorted(w.items(), key=lambda kv: -kv[1])[:4]; tot = sum(x for _, x in top); W.append({k: x / tot for k, x in top})
    nb = [[] for _ in me.vertices]
    for e in me.edges: nb[e.vertices[0]].append(e.vertices[1]); nb[e.vertices[1]].append(e.vertices[0])
    for _ in range(smooth):
        N = []
        for i, w in enumerate(W):
            acc = {k: x * .5 for k, x in w.items()}
            for j in nb[i]:
                for k, x in W[j].items(): acc[k] = acc.get(k, 0) + .5 * x / len(nb[i])
            top = sorted(acc.items(), key=lambda kv: -kv[1])[:4]; tot = sum(x for _, x in top); N.append({k: x / tot for k, x in top})
        W = N
    groups = {}
    for i, w in enumerate(W):
        for k, x in w.items():
            if x > .01: (groups.get(k) or groups.setdefault(k, ob.vertex_groups.new(name=k))).add([i], x, 'REPLACE')
    ob.parent = arm; md = ob.modifiers.new('arm', 'ARMATURE'); md.object = arm
    print('dist-weight groups:', len(groups), 'verts', len(W))

def weight_by(ob, arm, fn):
    """fn(vertex_co) -> {bone: weight}"""
    groups = {}
    for v in ob.data.vertices:
        for b, w in fn(v.co).items():
            if w <= 1e-4: continue
            g = groups.get(b) or groups.setdefault(b, ob.vertex_groups.new(name=b)); g.add([v.index], w, 'REPLACE')
    ob.parent = arm; md = ob.modifiers.new('arm', 'ARMATURE'); md.object = arm

# ---------------------------------------------------------------- the character
def build_role(role):
    rng = random.Random({'villager': 1, 'builder': 2, 'lumberjack': 3, 'forager': 4, 'hunter': 5, 'fisher': 6, 'clubman': 7}[role])
    clubman = role == 'clubman'; bulk = 1.13 if clubman else 1.0
    skin = pbr('skin', tint=(.86, .70, .58) if clubman else (.95, .80, .68), rough_mul=1.15); cloth = pbr('cloth_blue', tint=(.55, .62, .85))
    hide = pbr('hide', tint=(.8, .72, .66)); wood = pbr('wood', tint=(.8, .72, .66)); flint = pbr('flint'); ivory = pbr('ivory', tint=(.85, .8, .7))
    hairm = solid('hair', (.045, .028, .018), rough=.5, spec=.6); eyew = solid('eyew', (.75, .72, .66), rough=.3, spec=.6); eyed = solid('eyed', (.012, .01, .008), rough=.15, spec=1)
    rope = solid('rope', (.30, .22, .13), rough=.8, spec=.1); wick = pbr('palm_trunk', tint=(1.15, .95, .6)); fur = pbr('hide', tint=(.55, .45, .38))
    paint = solid('warpaint', (.02, .03, .05), rough=.6, spec=.2, team=True)
    J = lambda n, h, t, p=None: (n, tuple(Vector(h) * S), tuple(Vector(t) * S), p)
    bones = [J('pelvis', (0, 0, .95), (0, 0, 1.1)), J('spine', (0, 0, 1.1), (0, 0, 1.4), 'pelvis'),
             J('neck', (0, 0, 1.46), (0, 0, 1.56), 'spine'), J('head', (0, 0, 1.56), (0, 0, 1.78), 'neck')]
    for sd, sx in (('L', 1), ('R', -1)):
        bones += [J('upper_arm.' + sd, (sx * .2, 0, 1.41), (sx * .262, 0, 1.165), 'spine'), J('forearm.' + sd, (sx * .262, 0, 1.165), (sx * .303, -.02, .935), 'upper_arm.' + sd),
                  J('hand.' + sd, (sx * .303, -.02, .935), (sx * .318, -.05, .80), 'forearm.' + sd),
                  J('thigh.' + sd, (sx * .10, 0, .92), (sx * .11, -.008, .505), 'pelvis'), J('shin.' + sd, (sx * .11, -.008, .505), (sx * .112, 0, .105), 'thigh.' + sd),
                  J('foot.' + sd, (sx * .112, 0, .105), (sx * .112, -.18, .03), 'shin.' + sd)]
    arm = U.make_armature(role + '_rig', bones)
    def rigid(name, mat, bone, fn, smooth=True, closed=True):
        bm = new_bm(); fn(bm); ob = finish(bm, name, mat, smooth=smooth, closed=closed); bind(ob, arm, bone); return ob

    # --- anatomy ---------------------------------------------------------------
    body = build_body_mesh(skin, bulk); dist_weight(body, arm, bones)
    # --- face (all merged into head bone) --------------------------------------
    def face(bm):
        blob_s(bm, V(0, -.082, 1.712), .072, .030, .016, seg=12, rings=6)                              # brow ridge (heavy, prehistoric)
        blob_s(bm, V(0, -.093, 1.668), .015, .027, .030, rot=(.25, 0, 0), seg=8, rings=6)                # nose bridge
        blob_s(bm, V(0, -.108, 1.645), .020, .020, .016, seg=8, rings=6)                                  # nose tip
        for sx in (1, -1):
            blob_s(bm, V(sx * .054, -.066, 1.640), .026, .022, .022, seg=8, rings=6)                      # cheekbone
            blob_s(bm, V(sx * .089, .012, 1.680), .011, .019, .031, seg=8, rings=6)                       # ear
            blob_s(bm, V(sx * .017, -.108, 1.644), .009, .008, .009, seg=6, rings=4)                      # nostril wing
        blob_s(bm, V(0, -.082, 1.594), .030, .016, .011, seg=10, rings=5)                                   # lips
        blob_s(bm, V(0, -.068, 1.569), .026, .022, .018, seg=8, rings=5)                                    # chin pad
    rigid('face', skin, 'head', face)
    for sx in (1, -1):
        rigid('eye', eyew, 'head', lambda bm, sx=sx: blob_s(bm, V(sx * .033, -.083, 1.683), .0125, .008, .0085, seg=8, rings=6))
        rigid('pupil', eyed, 'head', lambda bm, sx=sx: blob_s(bm, V(sx * .033, -.0905, 1.683), .0062, .0035, .0062, seg=6, rings=4))
    # --- hair / beard -----------------------------------------------------------
    style = {'clubman': 'wild', 'hunter': 'long', 'fisher': 'tied', 'lumberjack': 'tied'}.get(role, 'tied' if role != 'forager' else 'long')
    def hair(bm):
        hc = V(0, .012, 1.70); blob(bm, V(0, .020, 1.742), .088 * S, .100 * S, .062 * S, seg=14, rings=8)  # skull cap
        n = 90 if style != 'tied' else 54
        for i in range(n):
            a = rng.uniform(0, 2 * math.pi); el = rng.uniform(.12, 1.25)
            d = Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el) * 1.08, math.sin(el)))
            if d.y < -.2 and d.z < .85: continue                                      # keep the face open
            p0 = hc + Vector((d.x * .088, d.y * .100, d.z * .105 * 1.0)) * S * 1.0
            L = {'tied': rng.uniform(.04, .08), 'long': rng.uniform(.12, .26), 'wild': rng.uniform(.10, .30)}[style]
            pts = [p0, p0 + Vector((d.x, d.y, 0)) * .02 * S + Vector((0, 0, -.02)) * S]
            k = 1
            while k < 6:
                prev = pts[-1]; pts.append(prev + Vector((d.x * .15 + rng.uniform(-.2, .2), d.y * .15 + .1, -1.0)) * (L / 5) * S * 1.0); k += 1
            sweep(bm, pts, [(.011 - .0016 * j) * S * (1.3 if style == 'wild' else 1) for j in range(len(pts))], sides=5, cap=True)
        if style == 'tied':
            sweep(bm, [V(0, .070, 1.74), V(0, .13, 1.71), V(0, .165, 1.63), V(0, .175, 1.53), V(.01, .17, 1.45)], [.034 * S, .030 * S, .024 * S, .016 * S, .004 * S], sides=8)
    rigid('hair', hairm, 'head', hair)
    if role in ('lumberjack', 'hunter', 'clubman', 'fisher'):
        def beard(bm):
            for i in range(70 if clubman else 46):
                a = rng.uniform(-1.3, 1.3); y = -.062 - .02 * math.cos(a); x = .058 * math.sin(a); z0 = 1.60 + rng.uniform(-.015, .035)
                L = rng.uniform(.04, .09) * (1.3 if clubman else 1)
                sweep(bm, [V(x, y, z0), V(x * 1.05, y - .006, z0 - L * .5), V(x * .9, y - .012 - .008 * rng.random(), z0 - L)], [.010 * S, .008 * S, .002 * S], sides=5)
        rigid('beard', hairm, 'head', beard)

    # --- garments ----------------------------------------------------------------
    def kilt(bm):
        rows = []
        for z, rx, ry, amp, k in ((1.07, .165, .118, 0, 32), (.99, .180, .132, .015, 32), (.86, .202, .160, .035, 32), (.70, .222, .186, .060, 32)):
            r = []
            for i in range(k):
                a = 2 * math.pi * i / k; kk = 1 + amp * math.sin(5 * a + 1.3) + amp * .5 * math.sin(9 * a)
                zz = z + (-.045 * abs(math.sin(3.5 * a + .7)) - .02 * abs(math.sin(8 * a)) if amp else 0)    # ragged hem
                r.append(V(rx * kk * math.cos(a), ry * kk * math.sin(a), zz))
            rows.append(r)
        loft(bm, rows[::-1], flip=True)
    k_ob = rigid('kilt', cloth, 'pelvis', kilt, closed=False)
    k_ob.modifiers.clear(); [k_ob.vertex_groups.remove(g) for g in list(k_ob.vertex_groups)]
    def kw(co):   # kilt follows the thighs below the hip line
        z = co.z / S; t = max(0.0, min(1.0, (1.0 - z) / .30)) * .72; side = max(0.0, min(1.0, .5 + co.x / S / .09))
        return {'pelvis': 1 - t, 'thigh.L': t * side, 'thigh.R': t * (1 - side)}
    weight_by(k_ob, arm, kw)
    rigid('belt', hide, 'pelvis', lambda bm: loft(bm, [ring(.176, .126, 1.00), ring(.182, .131, 1.045), ring(.178, .128, 1.09)], cap=(True, True)))
    rigid('knot', hide, 'pelvis', lambda bm: blob_s(bm, V(.05, -.131, 1.03), .02, .014, .035, rot=(0, 0, .3), seg=8, rings=6))
    for sd, sx in (('L', 1), ('R', -1)):
        rigid('boot_' + sd, fur, 'shin.' + sd, lambda bm, sx=sx: loft(bm, [ring(.060, .062, .09, 14, sx * .112, 0), ring(.064, .068, .22, 14, sx * .112, .002), ring(.070, .076, .38, 14, sx * .112, .008),
                                                                    ring(.076, .081, .43, 14, sx * .112, .010)], cap=(True, True)))
        rigid('bracer_' + sd, hide, 'forearm.' + sd, lambda bm, sx=sx: loft(bm, [ring(.036, .036, 1.0, 12, sx * .298, -.017), ring(.039, .039, .96, 12, sx * .300, -.02), ring(.036, .036, .94, 12, sx * .303, -.02)], cap=(True, True)))
        rigid('shinbind_' + sd, rope, 'shin.' + sd, lambda bm, sx=sx: [loft(bm, [ring(.066, .068, z, 12, sx * .112, .004), ring(.067, .069, z + .012, 12, sx * .112, .004)], cap=(True, True)) for z in (.14, .20, .27)])
    if role in ('hunter', 'clubman'):                                                         # bone-tooth necklace
        def neck(bm):
            for i in range(14):
                a = math.pi * (.15 + .7 * i / 13) ; p = V(.085 * math.cos(a + math.pi / 2 * 0) * 0 + .09 * math.cos(a * 2 - math.pi), -.075 * math.sin(a) - .02, 1.50 - .035 * math.sin(a))
                blob(bm, p, .009 * S, .009 * S, .02 * S, rot=(.4, 0, 0), seg=6, rings=4)
        rigid('necklace', ivory, 'spine', neck)
    if role in ('hunter', 'clubman', 'lumberjack'):                                           # shoulder pelt
        def pelt(bm):
            loft(bm, [ring(.07, .08, 1.50, 14, .19, 0), ring(.105, .10, 1.46, 14, .205, 0), ring(.118, .108, 1.385, 14, .21, 0), ring(.108, .102, 1.325, 14, .212, 0)], cap=(True, True))
            for i in range(18):
                a = rng.uniform(0, 6.28); p = V(.212 + .1 * math.cos(a), .1 * math.sin(a), 1.33 + rng.uniform(-.01, .02))
                sweep(bm, [p, p + V(0, 0, -.08 * rng.uniform(.7, 1.3))], [.016 * S, .003 * S], sides=5)
        rigid('pelt', fur, 'spine', pelt)

    # --- tools (grip = centre of the right fist; tool axis = hand bone axis, tip toward -Z at rest) ---------------------
    G = V(-.314, -.036, .868); tools = {}
    def at(x, y, z): return G + V(x, y, z)
    def haft(bm, z0, z1, r0, r1, wob=0.0): sweep(bm, [at(0, 0, z0), at(wob, 0, (z0 + z1) / 2), at(0, 0, z1)], [r0 * S, (r0 + r1) / 2 * S, r1 * S], sides=9)
    if role == 'villager' or clubman:
        L1 = .70 if clubman else .56
        def club(bm):
            pts = [at(0, 0, .14), at(0, 0, 0), at(0, 0, -L1 * .35), at(0.0, 0, -L1 * .72), at(0, 0, -L1 * .93), at(0, 0, -L1 - .02)]
            rad = [.020, .021, .027, .042 if clubman else .036, .056 if clubman else .048, .020]
            sweep(bm, pts, [r * S for r in rad], sides=10)
            if clubman:
                for i in range(7):
                    a = rng.uniform(0, 6.28); z = -L1 * rng.uniform(.62, .97); blob(bm, at(.055 * math.cos(a), .055 * math.sin(a), z), .012 * S, .012 * S, .018 * S, seg=5, rings=4)
        o = rigid('club', wood, 'hand.R', club); tools['club'] = [o]
        o2 = rigid('club_wrap', rope, 'hand.R', lambda bm: [sweep(bm, [at(0, 0, z), at(0, 0, z - .02)], [.027 * S, .027 * S], sides=9) for z in (.06, .03, .0)]); tools['club'].append(o2)
    if role == 'builder':
        def maul(bm): haft(bm, .12, -.50, .020, .022)
        tools['tool'] = [rigid('maul_haft', wood, 'hand.R', maul),
                         rigid('maul_head', flint, 'hand.R', lambda bm: blob_s(bm, at(0, 0, -.50), .060, .052, .056, rot=(0, 0, .2), seg=9, rings=6, noise=rnoise(rng, .22)), smooth=False),
                         rigid('maul_lash', rope, 'hand.R', lambda bm: [sweep(bm, [at(0, 0, -.40 - .02 * i), at(0, 0, -.42 - .02 * i)], [.03 * S, .03 * S], sides=10) for i in range(4)])]
    if role == 'lumberjack':
        tools['tool'] = [rigid('axe_haft', wood, 'hand.R', lambda bm: haft(bm, .13, -.64, .019, .023, .01)),
                         rigid('axe_head', flint, 'hand.R', lambda bm: blob_s(bm, at(0, -.052, -.60), .017, .095, .066, rot=(.25, 0, 0), seg=10, rings=7, noise=rnoise(rng, .12)), smooth=False),
                         rigid('axe_bind', rope, 'hand.R', lambda bm: [sweep(bm, [at(0, 0, -.55 - .02 * i), at(0, 0, -.57 - .02 * i)], [.032 * S, .032 * S], sides=10) for i in range(4)])]
    if role == 'hunter':
        tools['tool'] = [rigid('spear', wood, 'hand.R', lambda bm: haft(bm, .55, -1.48, .017, .015)),
                         rigid('spear_tip', flint, 'hand.R', lambda bm: loft(bm, [ring(.014, .006, -1.42, 8, G.x / S, G.y / S), ring(.024, .008, -1.50, 8, G.x / S, G.y / S), ring(.016, .006, -1.62, 8, G.x / S, G.y / S), ring(.002, .002, -1.72, 8, G.x / S, G.y / S)], cap=(True, True)), smooth=False),
                         rigid('spear_bind', rope, 'hand.R', lambda bm: [sweep(bm, [at(0, 0, -1.40 - .018 * i), at(0, 0, -1.415 - .018 * i)], [.026 * S, .026 * S], sides=8) for i in range(4)])]
    if role == 'fisher':
        def leister(bm):
            haft(bm, .5, -1.30, .017, .014)
            for sx in (-1, 0, 1): sweep(bm, [at(sx * .035, 0, -1.28), at(sx * .045, 0, -1.40), at(sx * .035, 0, -1.58 + abs(sx) * .03)], [.009 * S, .008 * S, .002 * S], sides=6)
        tools['tool'] = [rigid('leister', wood, 'hand.R', leister), rigid('leister_bind', rope, 'hand.R', lambda bm: [sweep(bm, [at(0, 0, -1.24 - .018 * i), at(0, 0, -1.255 - .018 * i)], [.024 * S, .024 * S], sides=8) for i in range(4)])]
        def fish(bm):
            c = V(.15, -.10, .88)
            pts = [c + V(0, 0, -.00), c + V(0, 0, -.06), c + V(0, 0, -.13), c + V(0, 0, -.19), c + V(0, 0, -.25)]
            sweep(bm, pts, [.004 * S, .028 * S, .033 * S, .018 * S, .003 * S], sides=8)
            sweep(bm, [c + V(0, 0, -.24), c + V(0, 0, -.30)], [.004 * S, .024 * S], sides=6)
        tools['fish'] = [rigid('fish', solid('fish', (.55, .62, .66), rough=.25, spec=.9, metal=.5), 'pelvis', fish)]
    if role == 'forager':
        def basket(bm):
            rows = []
            for z, r in ((1.02, .13), (1.10, .17), (1.24, .20), (1.36, .20), (1.40, .18)):
                rows.append([V(r * math.cos(a) * (1 + .03 * math.sin(14 * a + 40 * z)), .185 + r * .9 * math.sin(a) * (1 + .03 * math.sin(14 * a + 40 * z)), z) for a in [2 * math.pi * i / 28 for i in range(28)]])
            loft(bm, rows, cap=(True, False))
            for z in (1.40,): loft(bm, [ring(.185, .165, z, 28, 0, .185), ring(.19, .17, z + .02, 28, 0, .185)], cap=(True, True))
        rigid('basket', wick, 'spine', basket)
        def straps(bm):
            for sx in (1, -1): sweep(bm, [V(sx * .12, .09, 1.40), V(sx * .13, 0, 1.46), V(sx * .11, -.085, 1.38), V(sx * .06, -.10, 1.25), V(sx * .06, -.10, 1.1)], [.012 * S] * 5, sides=6)
        rigid('straps', rope, 'spine', straps)
        def berries(bm):
            for i in range(8): blob(bm, V(rng.uniform(-.12, .12), .185 + rng.uniform(-.1, .1), 1.40 + rng.uniform(0, .05)), .022 * S, .022 * S, .02 * S, seg=7, rings=5)
        rigid('berries', solid('berry', (.55, .03, .06), rough=.25, spec=.8, coat=.5), 'spine', berries)

    arm.rotation_euler = (0, 0, 0)
    ACT = {'villager': 'attack', 'builder': 'build', 'lumberjack': 'chop', 'forager': 'gather', 'hunter': 'hunt', 'fisher': 'fish', 'clubman': 'attack'}[role]
    def setvis(anim):
        for o in tools.get('club', []): o.hide_render = not (anim == 'attack')
    def go(anim, nf): return lambda f: (setvis(anim), pose(arm, role, anim, f / nf))
    setvis('idle')
    return SimpleNamespace(name=role, root=arm, canvas=(128, 128), anchor=(64, 96), dirs=8,
                           anims={'idle': (4, go('idle', 4)), 'walk': (8, go('walk', 8)), ACT: (8, go(ACT, 8))})

for _r in ('villager', 'builder', 'lumberjack', 'forager', 'hunter', 'fisher', 'clubman'):
    globals()['build_' + _r] = (lambda r: (lambda: build_role(r)))(_r)

# ---------------------------------------------------------------- animation
CARRY = {  # right arm carry pose (upper_arm rx, forearm rx, hand rx) in idle / walk
    'villager': (-5, -14, 0), 'builder': (-8, -28, 0), 'lumberjack': (-10, -30, 0), 'forager': (-4, -14, 0), 'hunter': (-28, -62, None), 'fisher': (-26, -58, None), 'clubman': (-10, -34, 0)}

def pose(arm, role, anim, t):
    for pb in arm.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0); pb.scale = (1, 1, 1)
    P = lambda n, **k: pose_bone(arm, n, **k)
    ph = 2 * math.pi * t; s = math.sin; c = math.cos
    ua, fa, hd = CARRY[role]
    if hd is None: hd = -180 - (ua + fa)                      # spear/leister held upright, tip to the sky
    bulky = role == 'clubman'
    if anim == 'idle':
        br = s(ph)
        P('pelvis', rz=1.6 * s(ph), loc=(0, 0, -.004 * S * (1 - c(ph))))
        P('spine', rx=1.5 * s(ph + .6) + (-4 if bulky else 0), rz=-1.2 * s(ph), scale=(1 + .006 * br, 1, 1 + .014 * br))
        P('neck', rx=1.0 * s(ph + 1)); P('head', rx=-1.5 * s(ph + 1.2) + (3 if bulky else 0), rz=2.5 * s(ph + .4))
        P('upper_arm.L', rx=2 * s(ph + .5), ry=-5 - (5 if bulky else 0)); P('forearm.L', rx=-9 - 1.5 * s(ph), ry=0); P('hand.L', rx=-6)
        P('upper_arm.R', rx=ua + 1.5 * s(ph + .5), ry=5 + (5 if bulky else 0)); P('forearm.R', rx=fa + 2 * s(ph + 1)); P('hand.R', rx=hd)
        P('thigh.L', rx=-1.5, ry=-2 if bulky else 0); P('thigh.R', rx=-1.5, ry=2 if bulky else 0); P('shin.L', rx=2); P('shin.R', rx=2)
        P('foot.L', rx=-1); P('foot.R', rx=-1)
        if role == 'forager': P('spine', rx=5 + 1.5 * s(ph))
    elif anim == 'walk':
        A, B = 33, 46
        for sd, off in (('L', 0), ('R', math.pi)):
            p = ph + off; th = A * s(p); kn = 8 + B * max(0, c(p)) ** 1.3
            P('thigh.' + sd, rx=-th, ry=(-1.5 if sd == 'L' else 1.5) * (2 if bulky else 1)); P('shin.' + sd, rx=kn)
            P('foot.' + sd, rx=-kn * .45 + th * .55 + (14 if s(p) < -.6 else 0))
            q = ph + math.pi - off
            if sd == 'L': P('upper_arm.L', rx=-26 * s(q), ry=-4 - (5 if bulky else 0)); P('forearm.L', rx=-(16 + 14 * max(0, s(q)))); P('hand.L', rx=-6)
            else: P('upper_arm.R', rx=ua - 10 * s(q), ry=4 + (5 if bulky else 0)); P('forearm.R', rx=fa - 6 * max(0, s(q))); P('hand.R', rx=hd)
        P('pelvis', rz=7 * s(ph), loc=(0, 0, .018 * S * (c(2 * ph) - 1))); P('spine', rx=4 + (-3 if bulky else 0), rz=-5 * s(ph))
        P('head', rx=-3, rz=-2 * s(ph))
        if role == 'forager': P('spine', rx=9, rz=-5 * s(ph))
    else:
        ACTION[anim](P, t, ph, role, ua, fa, hd)
    return arm

def _swing(P, t, role, wind, strike, fa_w, fa_s, bend, step, reps=1, hd0=0, hd1=0):
    """overhead club / axe / leister-style swing: ready -> wind-up -> strike -> recover (t in 0..1, tool tip toward -Z)."""
    tt = (t * reps) % 1.0
    k = lambda v0, v1, v2, v3: keyed(tt, [(0, v0), (.24, v1), (.42, v1), (.56, v2), (.78, v3), (1, v0)])
    ua = k(-30, wind, strike, strike * .7 - 8); fa = k(-40, fa_w, fa_s, -36); hd = k(hd0, hd0 - 18, hd1, hd0)
    lean = k(0, -8, bend, bend * .35)
    P('upper_arm.R', rx=ua, ry=6 + 0.0); P('forearm.R', rx=fa); P('hand.R', rx=hd)
    P('upper_arm.L', rx=k(-10, -45, -30, -20), ry=-8); P('forearm.L', rx=k(-20, -60, -50, -30)); P('hand.L', rx=-6)
    P('spine', rx=lean, rz=k(0, 13, -9, -3)); P('pelvis', rz=k(0, -9, 7, 2), loc=(0, 0, -step * .012 * S * (1 - abs(2 * tt - 1)) * 0 - .02 * S * k(0, 0, 1, .4)))
    P('head', rx=-lean * .6, rz=k(0, -6, 4, 0))
    st = k(0, 0, 1, .3); P('thigh.L', rx=-step * st); P('shin.L', rx=step * .45 * st); P('foot.L', rx=step * .3 * st)
    P('thigh.R', rx=step * .5 * st); P('shin.R', rx=step * .55 * st + 4 * st); P('foot.R', rx=-step * .2 * st)

def _a_attack(P, t, ph, role, ua, fa, hd): _swing(P, t, role, -158 if role != 'clubman' else -165, -52, -35, -14, 20, 30 if role == 'clubman' else 24)
def _a_chop(P, t, ph, role, ua, fa, hd): _swing(P, t, role, -140, -48, -45, -18, 24, 18, reps=1)

def _fishpose(P, t, ph, role):
    tt = t; k = lambda v0, v1, v2, v3: keyed(tt, [(0, v0), (.3, v1), (.48, v1), (.6, v2), (.82, v3), (1, v0)])
    P('upper_arm.R', rx=k(-30, -150, -62, -50), ry=6); P('forearm.R', rx=k(-50, -35, -12, -28)); P('hand.R', rx=k(-100, -20, 0, -20))
    P('upper_arm.L', rx=k(-12, -50, -35, -25), ry=-8); P('forearm.L', rx=k(-20, -50, -40, -30)); P('hand.L', rx=-6)
    P('spine', rx=k(2, -6, 32, 14), rz=k(0, 10, -6, 0)); P('pelvis', rz=k(0, -7, 5, 0), loc=(0, 0, -.025 * S * k(0, 0, 1, .5)))
    P('head', rx=k(0, 0, -16, -8)); P('thigh.L', rx=k(0, -4, -30, -14)); P('shin.L', rx=k(0, 4, 22, 10)); P('thigh.R', rx=k(0, 4, 14, 6)); P('shin.R', rx=k(0, 8, 24, 12))

def _a_build(P, t, ph, role, ua, fa, hd):
    k = lambda keys: keyed(t, keys)
    ua_r = k([(0, -60), (.2, -105), (.34, -50), (.5, -105), (.64, -50), (.82, -90), (1, -60)]); fa_r = k([(0, -70), (.2, -55), (.34, -20), (.5, -55), (.64, -20), (.82, -60), (1, -70)])
    lean = k([(0, 14), (.2, 10), (.34, 22), (.5, 10), (.64, 22), (.82, 12), (1, 14)])
    P('upper_arm.R', rx=ua_r, ry=6); P('forearm.R', rx=fa_r); P('hand.R', rx=k([(0, -10), (.2, -25), (.34, 5), (.5, -25), (.64, 5), (1, -10)]))
    P('upper_arm.L', rx=-48 + 5 * math.sin(ph * 2), ry=-6); P('forearm.L', rx=-62); P('hand.L', rx=-10)     # steadies the post
    P('spine', rx=lean, rz=-3); P('pelvis', loc=(0, 0, -.07 * S), rz=2); P('head', rx=-lean * .5)
    P('thigh.L', rx=-62); P('shin.L', rx=78); P('foot.L', rx=-10); P('thigh.R', rx=8); P('shin.R', rx=96); P('foot.R', rx=-30)   # kneeling work stance

def _a_gather(P, t, ph, role, ua, fa, hd):
    k = lambda keys: keyed(t, keys)
    bend = k([(0, 38), (.25, 58), (.45, 38), (.7, 18), (.85, 28), (1, 38)])
    P('spine', rx=bend, rz=k([(0, 0), (.25, -6), (.5, 4), (1, 0)])); P('pelvis', loc=(0, .02 * S * bend / 50, -.06 * S), rx=10); P('head', rx=-bend * .45)
    P('upper_arm.R', rx=k([(0, -48), (.25, -62), (.45, -40), (.7, -52), (1, -48)]), ry=8); P('forearm.R', rx=k([(0, -18), (.25, -6), (.45, -42), (.7, -26), (1, -18)])); P('hand.R', rx=-6)
    P('upper_arm.L', rx=k([(0, -60), (.25, -75), (.45, -48), (.7, -64), (1, -60)]), ry=-8); P('forearm.L', rx=k([(0, -24), (.25, -10), (.45, -50), (.7, -32), (1, -24)])); P('hand.L', rx=-10)
    P('thigh.L', rx=-36); P('shin.L', rx=48); P('foot.L', rx=-10); P('thigh.R', rx=-22); P('shin.R', rx=44); P('foot.R', rx=-12)

def _a_hunt(P, t, ph, role, ua, fa, hd):
    k = lambda v0, v1, v2, v3: keyed(t, [(0, v0), (.3, v1), (.45, v1), (.56, v2), (.8, v3), (1, v0)])
    ua_r = k(-28, -62, -84, -52); fa_r = k(-62, -118, -6, -40); tip = -180 - (ua_r + fa_r)
    P('upper_arm.R', rx=ua_r, ry=k(5, 12, 4, 6)); P('forearm.R', rx=fa_r); P('hand.R', rx=k(hd, tip + 90 * 0 - 50, 0, hd * .6))
    P('upper_arm.L', rx=k(-10, -75, -88, -40), ry=-10); P('forearm.L', rx=k(-20, -20, -8, -20)); P('hand.L', rx=-6)
    P('spine', rx=k(2, -9, 14, 6), rz=k(0, 17, -12, -2)); P('pelvis', rz=k(0, -12, 9, 2)); P('head', rx=k(0, -3, 3, 0), rz=k(0, -8, 6, 0))
    P('thigh.L', rx=k(0, 8, -32, -10)); P('shin.L', rx=k(0, 8, 24, 8)); P('foot.L', rx=k(0, 0, 8, 0)); P('thigh.R', rx=k(0, 14, 14, 5)); P('shin.R', rx=k(0, 20, 26, 12))

ACTION = {'attack': _a_attack, 'chop': _a_chop, 'fish': lambda P, t, ph, role, ua, fa, hd: _fishpose(P, t, ph, role), 'build': _a_build, 'gather': _a_gather, 'hunt': _a_hunt}
