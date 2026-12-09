#!/usr/bin/env python3
"""
Render an asset to raw per-frame passes.

  python3 render_assets.py villager [--dirs 0,1,2] [--anims walk,idle] [--frames 0,3] [--samples 28]
  python3 render_assets.py palm --variant 1
  python3 render_assets.py villager --hero 3.2 --hero-dirs 0,1 --hero-anim walk --hero-frame 3   (3D preview shots)
Output: <out>/<asset>[_vN]/<anim>_d<dir>_f<frame>_<color|shadow|mask>.png  (2x supersampled; packed by pack_sheets.py)
"""
import argparse, importlib, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..', 'models'))
import bpyutil as U

ap = argparse.ArgumentParser()
ap.add_argument('asset'); ap.add_argument('--variant', type=int, default=0)
ap.add_argument('--dirs', default=''); ap.add_argument('--anims', default=''); ap.add_argument('--frames', default='')
ap.add_argument('--samples', type=int, default=28); ap.add_argument('--out', default='/tmp/work/render')
ap.add_argument('--hero', type=float, default=0); ap.add_argument('--hero-dirs', default='0'); ap.add_argument('--hero-anim', default='')
ap.add_argument('--hero-frame', type=int, default=0); ap.add_argument('--save-blend', action='store_true')
a = ap.parse_args()

if '.' in a.asset:   # e.g. props.palm -> module props, builder build_palm(variant)
    _m, _f = a.asset.split('.'); mod = importlib.import_module(_m); builder = getattr(mod, 'build_' + _f)
else:
    mod = importlib.import_module(a.asset); builder = mod.build
U.reset()
A = builder(a.variant) if 'variant' in builder.__code__.co_varnames else builder()
zoom = a.hero or 1.0
if a.hero: U.PX_PER_UNIT *= zoom
cw, ch = int(A.canvas[0] * zoom), int(A.canvas[1] * zoom)
sc = U.setup_scene(cw, ch, (A.anchor[0] * zoom, A.anchor[1] * zoom), a.samples)
sc['spr_samples'] = a.samples if not a.hero else max(a.samples, 48)
name = A.name + ('_v%d' % a.variant if a.variant else '')
outdir = os.path.join(a.out, name); os.makedirs(outdir, exist_ok=True)
t0 = time.time()
import json
json.dump(dict(name=name, base=A.name, canvas=list(A.canvas), anchor=list(A.anchor), dirs=A.dirs, anims={k: v[0] for k, v in A.anims.items()}), open(os.path.join(outdir, 'meta.json'), 'w'))

if a.save_blend:
    bd = os.path.abspath(os.path.join(HERE, '..', 'models', 'blend')); os.makedirs(bd, exist_ok=True)
    import bpy
    bpy.ops.file.make_paths_relative() if bpy.data.filepath else None
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(bd, name + '.blend'), compress=True, relative_remap=True)
    print('saved blend'); 

if a.hero:
    from PIL import Image, ImageDraw
    import numpy as np
    anim = a.hero_anim or list(A.anims)[0]; nf, fn = A.anims[anim]; fn(a.hero_frame % nf)
    dirs = [int(x) for x in a.hero_dirs.split(',')]
    prevdir = os.path.abspath(os.path.join(HERE, '..', '..', 'visual-preview', 'models')); os.makedirs(prevdir, exist_ok=True)
    for d in dirs:
        yaw = U.DIR_YAW[d] if A.dirs == 8 else 0
        pc, ps = os.path.join(outdir, 'hero_c.png'), os.path.join(outdir, 'hero_s.png')
        U.render(pc, 'color', A.root, yaw); U.render(ps, 'shadow', A.root, yaw)
        col = Image.open(pc).convert('RGBA'); sh = Image.open(ps).convert('RGBA')
        W, H = col.size
        yy, xx = np.mgrid[0:H, 0:W]; g = np.clip(1 - np.hypot((xx - W * .5) / W, (yy - H * .6) / H) * 1.3, 0, 1)
        bg = np.stack([22 + 50 * g, 24 + 44 * g, 30 + 40 * g], -1).astype(np.uint8)
        img = Image.fromarray(bg).convert('RGBA')
        shadow = Image.new('RGBA', (W, H), (0, 0, 0, 0)); shadow.putalpha(sh.getchannel('A').point(lambda v: int(v * .6)))
        img = Image.alpha_composite(img, shadow); img = Image.alpha_composite(img, col)
        img.convert('RGB').resize((W // 2, H // 2) if W > 1400 else (W, H), Image.LANCZOS).save(
            os.path.join(prevdir, '%s_%s.png' % (name, U.DIRS[d] if A.dirs == 8 else 'view')))
    print('hero done %.1fs' % (time.time() - t0)); sys.exit(0)

dirs = [int(x) for x in a.dirs.split(',')] if a.dirs else (range(8) if A.dirs == 8 else [0])
want = a.anims.split(',') if a.anims else list(A.anims)
frames = [int(x) for x in a.frames.split(',')] if a.frames else None
n = 0
for anim in want:
    nf, fn = A.anims[anim]
    for d in dirs:
        yaw = U.DIR_YAW[d] if A.dirs == 8 else 0
        for f in (frames if frames else range(nf)):
            if f >= nf: continue
            fn(f)
            for mode in ('color', 'shadow', 'mask'):
                U.render(os.path.join(outdir, '%s_d%d_f%02d_%s.png' % (anim, d, f, mode)), mode, A.root, yaw)
            n += 1
    print('anim', anim, 'done; frames so far', n, '%.1fs' % (time.time() - t0), flush=True)
print('rendered', n, 'frames in %.1fs' % (time.time() - t0))
