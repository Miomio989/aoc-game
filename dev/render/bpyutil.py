"""
MBSE sprite-render toolkit (Blender / Cycles, headless via the `bpy` wheel)
===========================================================================
* AoE-style 2:1 dimetric view: orthographic camera, 30 deg elevation, 45 deg azimuth.
* One shared lighting rig (sun upper-right + sky dome + warm bounce) so every sprite is lit uniformly,
  shadows fall to the lower left like the in-game mock-ups.
* PBR materials are built from the vector-derived texture sets in dev/textures/pbr.
* Three render passes per frame: COLOR (no ground), SHADOW (shadow catcher only), MASK (team colour).
"""
import math, os, sys
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
PBR = os.path.abspath(os.path.join(HERE, '..', 'textures', 'pbr'))
TILE_W = 96.0                              # on-screen width of a 1x1 world tile (diamond), in px
PX_PER_UNIT = TILE_W / math.sqrt(2)        # px per world unit along the screen X axis
SS = 2                                     # supersampling factor (render 2x, Lanczos down)
CAM_ROT = (math.radians(60), 0, math.radians(45))
DIRS = ['S', 'SW', 'W', 'NW', 'N', 'NE', 'E', 'SE']   # clockwise on screen, starting facing the viewer
DIR_YAW = [math.radians(45 - 45 * k) for k in range(8)]  # model faces -Y at yaw 0; yaw 45deg = facing the camera

# ------------------------------------------------------------------ scene
MOOD = dict(sky=(.30, .39, .52, 1), sky_k=.62, sun=(1.0, .80, .60), sun_k=3.3, sun_el=40,
            bounce=(.62, .50, .38), bounce_k=.45, fill=(.40, .58, .82), fill_k=.55, rim=(.55, .78, 1.0), rim_k=1.3)
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for m in list(bpy.data.materials): bpy.data.materials.remove(m)
    _cache.clear(); _mm.clear()

def setup_scene(fw, fh, anchor, samples=28):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    cy = sc.cycles
    cy.device = 'CPU'; cy.samples = samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = .02
    cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'
    cy.max_bounces = 4; cy.diffuse_bounces = 3; cy.glossy_bounces = 3; cy.transmission_bounces = 2; cy.transparent_max_bounces = 8
    cy.sample_clamp_indirect = 6
    sc.render.film_transparent = True
    sc.render.resolution_x = fw * SS; sc.render.resolution_y = fh * SS; sc.render.resolution_percentage = 100
    sc.render.threads_mode = 'AUTO'
    sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
    sc.view_settings.exposure = 0.0; sc.view_settings.gamma = 1.0
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'
    sc.render.image_settings.color_depth = '8'; sc.render.image_settings.compression = 15
    # camera (origin of the world lands on pixel `anchor` of the frame)
    cd = bpy.data.cameras.new('cam'); cd.type = 'ORTHO'; cd.ortho_scale = max(fw, fh) / PX_PER_UNIT
    cd.clip_start = .1; cd.clip_end = 200
    cam = bpy.data.objects.new('cam', cd); sc.collection.objects.link(cam); sc.camera = cam
    R = Euler(CAM_ROT, 'XYZ').to_matrix().to_4x4()
    up = R.to_3x3() @ Vector((0, 1, 0))
    target = up * ((anchor[1] - fh / 2) / PX_PER_UNIT) + (R.to_3x3() @ Vector((1, 0, 0))) * ((fw / 2 - anchor[0]) / PX_PER_UNIT)
    cam.rotation_euler = CAM_ROT; cam.location = target + R.to_3x3() @ Vector((0, 0, 40))
    # ---- MBSE "Ashen Dusk" rig (v2): dark, serious, Brood-War-like mood -> low overcast sun, cold ambient, rim light.
    #      Still ONE shared rig for every sprite (uniform lighting); shadows fall to the lower left.
    w = bpy.data.worlds.new('W'); sc.world = w
    try: w.use_nodes = True
    except Exception: pass
    bg = w.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = MOOD['sky']; bg.inputs['Strength'].default_value = MOOD['sky_k']
    sd = bpy.data.lights.new('sun', 'SUN'); sd.energy = MOOD['sun_k']; sd.angle = math.radians(3.5); sd.color = MOOD['sun']
    sun = bpy.data.objects.new('sun', sd); sun.rotation_euler = (math.radians(MOOD['sun_el'] - 90), 0, 0); sc.collection.objects.link(sun)
    bd = bpy.data.lights.new('bounce', 'SUN'); bd.energy = MOOD['bounce_k']; bd.angle = math.radians(40); bd.color = MOOD['bounce']
    b = bpy.data.objects.new('bounce', bd); b.rotation_euler = (math.radians(150), 0, 0); sc.collection.objects.link(b)
    fd = bpy.data.lights.new('fill', 'SUN'); fd.energy = MOOD['fill_k']; fd.angle = math.radians(30); fd.color = MOOD['fill']
    f = bpy.data.objects.new('fill', fd); f.rotation_euler = (math.radians(55), 0, math.radians(-60)); sc.collection.objects.link(f)
    rd = bpy.data.lights.new('rim', 'SUN'); rd.energy = MOOD['rim_k']; rd.angle = math.radians(8); rd.color = MOOD['rim']   # cold back/rim light
    r = bpy.data.objects.new('rim', rd); r.rotation_euler = (math.radians(118), 0, math.radians(150)); sc.collection.objects.link(r)
    # ground / shadow catcher
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=60)
    me = bpy.data.meshes.new('ground'); bm.to_mesh(me); bm.free()
    g = bpy.data.objects.new('GROUND', me); sc.collection.objects.link(g)
    gm = bpy.data.materials.new('ground'); gm.use_nodes = True
    gm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.5, .5, .5, 1)
    me.materials.append(gm)
    return sc

# ------------------------------------------------------------------ materials
SPEC = {
    'skin': dict(tile=.35, sss=.22), 'cloth_blue': dict(tile=.36, team=True, sheen=.6), 'rock': dict(tile=.9),
    'flint': dict(tile=.5), 'palm_trunk': dict(tile=.66), 'wood': dict(tile=.6), 'hide': dict(tile=.45),
    'ivory': dict(tile=.85), 'mud': dict(tile=.9), 'foliage': dict(tile=.45), 'sand': dict(tile=1.6), 'grass': dict(tile=1.6),
    'palm_frond': dict(tile=1.0, leaf=True),
}
_cache = {}

def _img(path, nc=False):
    im = bpy.data.images.load(path, check_existing=True)
    if nc: im.colorspace_settings.name = 'Non-Color'
    return im

def _tex(nt, path, nc, loc):
    n = nt.nodes.new('ShaderNodeTexImage'); n.image = _img(path, nc); n.interpolation = 'Cubic'; n.extension = 'REPEAT'
    n.location = loc; return n

def _set(node, name, val):
    s = node.inputs.get(name)
    if s is not None: s.default_value = val

def pbr(name, tint=None, rough_mul=1.0, normal=1.0, emit=None):
    key = (name, tint, rough_mul, normal)
    if key in _cache: return _cache[key]
    sp = SPEC.get(name, {})
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial'); bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    a = _tex(nt, os.path.join(PBR, name + '_albedo.png'), False, (-700, 300))
    nrm = _tex(nt, os.path.join(PBR, name + '_normal.png'), True, (-700, 0))
    orm = _tex(nt, os.path.join(PBR, name + '_orm.png'), True, (-700, -300))
    col = a.outputs['Color']
    if tint:
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1
        mx.inputs['B'].default_value = (*tint, 1); nt.links.new(col, mx.inputs['A']); col = mx.outputs['Result']
    nt.links.new(col, bsdf.inputs['Base Color'])
    nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = normal
    nt.links.new(nrm.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(orm.outputs['Color'], sep.inputs['Color'])
    mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = rough_mul
    nt.links.new(sep.outputs['Green'], mul.inputs[0]); nt.links.new(mul.outputs['Value'], bsdf.inputs['Roughness'])
    nt.links.new(sep.outputs['Blue'], bsdf.inputs['Metallic'])
    if sp.get('sss'):
        _set(bsdf, 'Subsurface Weight', sp['sss']); _set(bsdf, 'Subsurface Scale', .06); _set(bsdf, 'Subsurface Radius', (1, .35, .2))
    if sp.get('sheen'): _set(bsdf, 'Sheen Weight', sp['sheen']); _set(bsdf, 'Sheen Roughness', .5)
    _set(bsdf, 'Specular IOR Level', .35)
    final = bsdf.outputs['BSDF']
    if sp.get('leaf'):  # alpha-card + translucency (sun glowing through palm leaves)
        nt.links.new(a.outputs['Alpha'], bsdf.inputs['Alpha'])
        tr = nt.nodes.new('ShaderNodeBsdfTranslucent'); nt.links.new(col, tr.inputs['Color'])
        ms = nt.nodes.new('ShaderNodeMixShader'); ms.inputs['Fac'].default_value = .38
        nt.links.new(bsdf.outputs['BSDF'], ms.inputs[1]); nt.links.new(tr.outputs['BSDF'], ms.inputs[2]); final = ms.outputs['Shader']
    nt.links.new(final, out.inputs['Surface'])
    m['tile'] = sp.get('tile', 1.0); m['team'] = bool(sp.get('team', False))
    _cache[key] = m; return m

def solid(name, color, rough=.5, metal=0, spec=.5, emit=None, team=False, coat=0):
    if name in _cache: return _cache[name]
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal; _set(b, 'Specular IOR Level', spec); _set(b, 'Coat Weight', coat)
    if emit: _set(b, 'Emission Color', (*emit[:3], 1)); _set(b, 'Emission Strength', emit[3])
    m['tile'] = 1.0; m['team'] = team; _cache[name] = m; return m

def emission_mat(name, color):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial'); e = nt.nodes.new('ShaderNodeEmission')
    e.inputs['Color'].default_value = (*color, 1); e.inputs['Strength'].default_value = 1
    nt.links.new(e.outputs['Emission'], out.inputs['Surface']); return m

# ------------------------------------------------------------------ mesh builders (world-space bmesh)
def new_bm(): return bmesh.new()

def loft(bm, rings, cap=(False, False), flip=False):
    """rings: list of rings (lists of Vector, equal length), ascending along the sweep, CCW about the sweep direction."""
    n = len(rings[0]); vr = [[bm.verts.new(p) for p in r] for r in rings]
    for i in range(len(vr) - 1):
        for k in range(n):
            f = [vr[i][k], vr[i][(k + 1) % n], vr[i + 1][(k + 1) % n], vr[i + 1][k]]
            try: bm.faces.new(f[::-1] if flip else f)
            except ValueError: pass
    if cap[0]:
        try: bm.faces.new(vr[0][::-1])
        except ValueError: pass
    if cap[1]:
        try: bm.faces.new(vr[-1])
        except ValueError: pass
    return vr

def sweep(bm, pts, radii, sides=10, cap=True, up=(0, 0, 1), twist=0.0):
    """Tapered elliptical tube along a polyline. radii: float or (rx, ry) per point."""
    pts = [Vector(p) for p in pts]; rings = []; nprev = None
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        if nprev is None:
            ref = Vector(up)
            if abs(ref.dot(t)) > .95: ref = Vector((1, 0, 0))
            nn = ref.cross(t).normalized()
        else:
            nn = (nprev - t * nprev.dot(t)).normalized()
        nprev = nn; bb = t.cross(nn)
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        rx, ry = (r if isinstance(r, (list, tuple)) else (r, r))
        ring = [p + nn * rx * math.cos(2 * math.pi * k / sides + twist * i) + bb * ry * math.sin(2 * math.pi * k / sides + twist * i) for k in range(sides)]
        rings.append(ring)
    return loft(bm, rings, cap=(cap, cap))

def blob(bm, c, rx, ry, rz, rot=(0, 0, 0), seg=14, rings=9, noise=None):
    c = Vector(c); M = Euler(rot, 'XYZ').to_matrix(); rr = []
    for j in range(rings + 1):
        ph = -math.pi / 2 + math.pi * j / rings; cz = math.sin(ph); cr = math.cos(ph)
        ring = []
        for k in range(seg):
            a = 2 * math.pi * k / seg; d = Vector((cr * math.cos(a), cr * math.sin(a), cz))
            s = 1.0 if noise is None else noise(d)
            ring.append(c + M @ Vector((d.x * rx * s, d.y * ry * s, d.z * rz * s)))
        rr.append(ring)
    vr = loft(bm, rr); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); return vr

def box_uv(bm, tile):
    uv = bm.loops.layers.uv.verify(); bm.normal_update()
    for f in bm.faces:
        n = f.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        for l in f.loops:
            co = l.vert.co
            u, v = ((co.y, co.z) if ax == 0 else (co.x, co.z) if ax == 1 else (co.x, co.y))
            l[uv].uv = (u / tile, v / tile)

def finish(bm, name, mat, smooth=True, closed=True, parent=None, uv_tile=None, box=True):
    if closed: bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if box: box_uv(bm, uv_tile or float(mat.get('tile', 1.0)))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = smooth
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); me.materials.append(mat)
    if parent is not None: ob.parent = parent
    return ob

def empty(name='root'):
    e = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(e); return e

# ------------------------------------------------------------------ armature
def make_armature(name, bones):
    """bones: list of (name, head, tail, parent_name|None)"""
    ad = bpy.data.armatures.new(name); ob = bpy.data.objects.new(name, ad); bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for n, h, t, p in bones:
        eb = ad.edit_bones.new(n); eb.head = Vector(h); eb.tail = Vector(t)
        if p: eb.parent = ad.edit_bones[p]
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in ob.pose.bones: pb.rotation_mode = 'QUATERNION'
    return ob

def bind(obj, arm, bone):
    vg = obj.vertex_groups.new(name=bone); vg.add(list(range(len(obj.data.vertices))), 1.0, 'REPLACE')
    obj.parent = arm; md = obj.modifiers.new('arm', 'ARMATURE'); md.object = arm

def pose_bone(arm, name, rx=0, ry=0, rz=0, loc=(0, 0, 0), scale=None):
    """Rotate bone about world-aligned axes (degrees), expressed relative to the parent's posed frame."""
    pb = arm.pose.bones[name]; B = pb.bone.matrix_local.to_3x3()
    Rw = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), 'XYZ').to_matrix()
    pb.rotation_quaternion = (B.inverted() @ Rw @ B).to_quaternion()
    pb.location = B.inverted() @ Vector(loc)
    if scale: pb.scale = scale

# ------------------------------------------------------------------ render passes
def _meshes(): return [o for o in bpy.data.objects if o.type == 'MESH' and o.name != 'GROUND']

def render(path, mode, yaw_root=None, yaw=0.0):
    sc = bpy.context.scene; cy = sc.cycles; g = bpy.data.objects['GROUND']
    if yaw_root is not None: yaw_root.rotation_euler.z = yaw
    meshes = _meshes()
    saved = [(o, [s.material for s in o.material_slots]) for o in meshes]
    world_bg = sc.world.node_tree.nodes['Background']
    if mode == 'color':
        g.visible_camera = False; g.is_shadow_catcher = False; cy.samples = int(sc.get('spr_samples', 28)); cy.use_denoising = True
        for o in meshes: o.visible_camera = True
    elif mode == 'shadow':
        g.visible_camera = True; g.is_shadow_catcher = True; cy.samples = 8; cy.use_denoising = False; cy.use_adaptive_sampling = False
        for o in meshes: o.visible_camera = False
    elif mode == 'mask':
        g.visible_camera = False; g.is_shadow_catcher = False; cy.samples = 6; cy.use_denoising = False
        for o in meshes:
            o.visible_camera = True
            for s in o.material_slots:
                s.material = _mask_mat(bool(s.material and s.material.get('team')))
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    for o, mats in saved:
        for s, m in zip(o.material_slots, mats): s.material = m
    for o in meshes: o.visible_camera = True

_mm = {}
def _mask_mat(team):
    if team not in _mm: _mm[team] = emission_mat('mask_%s' % team, (1, 1, 1) if team else (0, 0, 0))
    return _mm[team]

def smoothstep(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def keyed(t, keys):
    """piece-wise smooth interpolation of [(t, v), ...] (t in 0..1)"""
    if t <= keys[0][0]: return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1: return v0 + (v1 - v0) * smoothstep((t - t0) / max(1e-6, t1 - t0))
    return keys[-1][1]
