#!/usr/bin/env python3
"""
Export a compact web build of the game assets for the browser client (dev/webview):
  sprites: colour + baked shadow merged into ONE lossy-alpha WebP per animation;  terrain sheets -> WebP;  map JSON + manifest copied.
  python3 export_web.py <dest_dir>      (dest = dev/webview/src/game)
"""
import json, os, shutil, sys
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
dest = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, 'dev', 'webview', 'src', 'game')
os.makedirs(dest, exist_ok=True)
man = json.load(open(os.path.join(REPO, 'assets', 'sprites', 'manifest.json'))); out = dict(sprites={}, tile=man['tile'], dirs=man['dir_order'])
tot = 0
def save(im, name, q=80):
    global tot
    p = os.path.join(dest, name); im.save(p, 'WEBP', quality=q, method=6, alpha_quality=90); tot += os.path.getsize(p)
for base, e in man['sprites'].items():
    ent = dict(frame=e['frame'], anchor=e['anchor'], dirs=e['directions'], anims={})
    items = [(a, i, i.get('fps', 1)) for a, i in e['anims'].items()] + [(k, i, 1) for k, i in e['variants'].items()]
    for name, info, fps in items:
        col = Image.open(os.path.join(REPO, 'assets', 'sprites', info['sheet'])).convert('RGBA'); sh = Image.open(os.path.join(REPO, 'assets', 'sprites', info['shadow'])).convert('RGBA')
        im = Image.alpha_composite(sh, col); fn = info['sheet'].replace('.png', '.webp'); save(im, fn, 82)
        ent['anims'][name] = dict(file=fn, frames=info['frames'], fps=fps)
    out['sprites'][base] = ent
for n in ('grass', 'sand', 'dirt', 'water_deep', 'water_mid', 'water_shallow', 'foam', 'wet', 'fringe'):
    save(Image.open(os.path.join(REPO, 'assets', 'terrain', n + '.png')).convert('RGBA'), 't_' + n + '.webp', 85)
shutil.copy(os.path.join(REPO, 'assets', 'maps', 'lone_island.json'), os.path.join(dest, 'lone_island.json'))
json.dump(out, open(os.path.join(dest, 'atlas.json'), 'w'), separators=(',', ':'))
print('web export: %.2f MB webp' % (tot / 1e6), len(out['sprites']), 'sprite sets')
