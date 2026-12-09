#!/usr/bin/env python3
"""
Dev contact sheets (visual-preview only, NOT shipped):  rows = animations, columns = frames, one direction, over a dark ground.

  python3 preview_anim.py human.villager --dir 0 --zoom 2 [--anims idle,walk] [--samples 10] [--tag name]
"""
import argparse, importlib, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..', 'models'))
import bpyutil as U
from PIL import Image
import numpy as np

ap = argparse.ArgumentParser(); ap.add_argument('asset'); ap.add_argument('--dir', type=int, default=0); ap.add_argument('--zoom', type=float, default=2.0)
ap.add_argument('--anims', default=''); ap.add_argument('--samples', type=int, default=10); ap.add_argument('--tag', default=''); ap.add_argument('--frames', type=int, default=0)
a = ap.parse_args()
m, f = a.asset.split('.'); builder = getattr(importlib.import_module(m), 'build_' + f)
U.reset(); A = builder() if 'variant' not in builder.__code__.co_varnames else builder(0)
z = a.zoom; U.PX_PER_UNIT *= z; U.SS = 1
cw, ch = int(A.canvas[0] * z), int(A.canvas[1] * z)
sc = U.setup_scene(cw, ch, (A.anchor[0] * z, A.anchor[1] * z), a.samples); sc['spr_samples'] = a.samples
out = '/tmp/work/prev'; os.makedirs(out, exist_ok=True)
anims = [x for x in a.anims.split(',') if x] or list(A.anims)
yaw = U.DIR_YAW[a.dir] if A.dirs == 8 else 0
rows = []
for an in anims:
    nf, fn = A.anims[an]; sel = list(range(nf)) if not a.frames else [int(i * nf / a.frames) for i in range(a.frames)]; imgs = []
    for i in sel:
        fn(i); pc, ps = os.path.join(out, 'c.png'), os.path.join(out, 's.png')
        U.render(pc, 'color', A.root, yaw); U.render(ps, 'shadow', A.root, yaw)
        col = Image.open(pc).convert('RGBA'); sh = Image.open(ps).convert('RGBA'); W, H = col.size
        yy, xx = np.mgrid[0:H, 0:W]; g = np.clip(1 - np.hypot((xx - W * .5) / W, (yy - H * .62) / H) * 1.5, 0, 1)
        bg = Image.fromarray(np.stack([40 + 44 * g, 44 + 40 * g, 46 + 30 * g], -1).astype(np.uint8)).convert('RGBA')
        shd = Image.new('RGBA', (W, H), (0, 0, 0, 0)); shd.putalpha(sh.getchannel('A').point(lambda v: int(v * .7)))
        imgs.append(Image.alpha_composite(Image.alpha_composite(bg, shd), col).convert('RGB'))
    row = Image.new('RGB', (cw * len(imgs), ch))
    for i, im in enumerate(imgs): row.paste(im, (i * cw, 0))
    rows.append(row); print('rendered', an, len(imgs), flush=True)
sheet = Image.new('RGB', (max(r.width for r in rows), sum(r.height for r in rows)))
y = 0
for r in rows: sheet.paste(r, (0, y)); y += r.height
dst = os.path.abspath(os.path.join(HERE, '..', '..', 'visual-preview', 'anim')); os.makedirs(dst, exist_ok=True)
name = '%s_d%d%s.png' % (A.name, a.dir, ('_' + a.tag) if a.tag else ''); sheet.save(os.path.join(dst, name)); print('saved', os.path.join(dst, name))
