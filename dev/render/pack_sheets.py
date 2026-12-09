#!/usr/bin/env python3
"""
Pack raw 2x renders into game spritesheets.

For every asset animation three sheets are written to assets/sprites/:
    <asset>_<anim>.png          colour (RGBA, premultiplied-safe Lanczos downsample, painterly grade, edge definition)
    <asset>_<anim>_shadow.png   black RGBA, alpha = baked shadow (opacity 0.55) -> blit UNDER the sprite
    <asset>_<anim>_mask.png     8-bit team-colour mask (255 = player colour area), for runtime recolouring
Layout: rows = 8 directions (S, SW, W, NW, N, NE, E, SE), columns = animation frames.  Static props: 1x1.
A manifest.json describes frame size, pivot, animations and fps.

  python3 pack_sheets.py [render_dir] [asset ...]
"""
import json, os, re, sys, glob
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, binary_erosion

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(REPO, 'assets', 'sprites'); PREV = os.path.join(REPO, 'visual-preview', 'sprites')
SRC = sys.argv[1] if len(sys.argv) > 1 else '/tmp/work/render'
ONLY = sys.argv[2:]
DIRS = ['S', 'SW', 'W', 'NW', 'N', 'NE', 'E', 'SE']
META = {  # canvas, anchor (world origin in the frame), fps per anim
    'villager': dict(canvas=(112, 112), anchor=(56, 82), dirs=8, fps=dict(idle=5, walk=14, work=10)),
    'palm': dict(canvas=(224, 192), anchor=(128, 150), dirs=1), 'rocks': dict(canvas=(128, 112), anchor=(64, 80), dirs=1),
    'bush': dict(canvas=(96, 96), anchor=(48, 64), dirs=1), 'hut': dict(canvas=(128, 112), anchor=(64, 78), dirs=1),
    'towncenter': dict(canvas=(320, 288), anchor=(160, 190), dirs=1),
}
SHADOW_OPACITY = .55

def down(path, size, premult=True):
    im = Image.open(path).convert('RGBA')
    return im.convert('RGBa').resize(size, Image.LANCZOS).convert('RGBA') if premult else im.resize(size, Image.LANCZOS)

def grade(im):
    """MBSE look: vivid colour, crisp detail, 1px dark edge definition (never a flat outline)."""
    a = np.asarray(im).astype(np.float32) / 255; rgb, al = a[..., :3], a[..., 3]
    luma = (rgb @ np.array([.299, .587, .114], np.float32))[..., None]
    rgb = luma + (rgb - luma) * 1.16; rgb = (rgb - .5) * 1.08 + .5
    bl = np.stack([gaussian_filter(rgb[..., i], .8) for i in range(3)], -1); rgb = rgb + .55 * (rgb - bl)
    solid = al > .5; edge = solid & ~binary_erosion(solid, iterations=1)
    rgb[edge] *= .78
    rgb = np.clip(rgb, 0, 1) * (al[..., None] > .02)
    return Image.fromarray((np.dstack([rgb, al]) * 255 + .5).astype(np.uint8), 'RGBA')

def pack_anim(rdir, base, anim, canvas, ndirs):
    files = glob.glob(os.path.join(rdir, '%s_d*_f*_color.png' % anim))
    nf = 1 + max(int(re.search(r'_f(\d+)_', f).group(1)) for f in files)
    cw, ch = canvas; col = Image.new('RGBA', (cw * nf, ch * ndirs)); shd = Image.new('RGBA', col.size); msk = Image.new('L', col.size)
    for d in range(ndirs):
        for f in range(nf):
            p = os.path.join(rdir, '%s_d%d_f%02d_' % (anim, d, f))
            if not os.path.exists(p + 'color.png'): continue
            col.paste(grade(down(p + 'color.png', canvas)), (f * cw, d * ch))
            s = down(p + 'shadow.png', canvas, False).getchannel('A').point(lambda v: int(v * SHADOW_OPACITY))
            sh = Image.new('RGBA', canvas, (0, 0, 0, 0)); sh.putalpha(s); shd.paste(sh, (f * cw, d * ch))
            m = np.asarray(down(p + 'mask.png', canvas, False)).astype(np.float32)
            msk.paste(Image.fromarray((m[..., 0] * m[..., 3] / 255).clip(0, 255).astype(np.uint8)), (f * cw, d * ch))
    os.makedirs(OUT, exist_ok=True)
    names = {k: '%s_%s%s.png' % (base, anim, k) for k in ('', '_shadow', '_mask')}
    col.save(os.path.join(OUT, names['']), optimize=True); shd.save(os.path.join(OUT, names['_shadow']), optimize=True)
    msk.save(os.path.join(OUT, names['_mask']), optimize=True)
    # dev preview: sprite over sand, 2x
    bg = Image.new('RGBA', col.size, (217, 164, 111, 255)); bg = Image.alpha_composite(bg, shd); bg = Image.alpha_composite(bg, col)
    os.makedirs(PREV, exist_ok=True)
    bg.convert('RGB').resize((bg.width * 3 // 2, bg.height * 3 // 2) if bg.width < 900 else bg.size, Image.LANCZOS).save(
        os.path.join(PREV, '%s_%s.png' % (base, anim)))
    return dict(frames=nf, sheet=names[''], shadow=names['_shadow'], mask=names['_mask'])

def main():
    man_path = os.path.join(OUT, 'manifest.json')
    man = json.load(open(man_path)) if os.path.exists(man_path) else {}
    man.update(dict(tile=dict(w=96, h=48), projection='2:1 dimetric, ortho 30deg elevation, 45deg azimuth, world->screen: sx=(x+y)*48, sy=(x-y)*24',
                    dir_order=DIRS, light='sun from upper-right (north, 52deg elevation); shadows baked in separate *_shadow sheets (opacity 0.55)',
                    team_color='*_mask sheets: 255 = player-colour pixels (Blue player baked into colour sheets)'))
    sp = man.setdefault('sprites', {})
    for rd in sorted(os.listdir(SRC)):
        base = re.sub(r'_v\d+$', '', rd)
        if base not in META or (ONLY and base not in ONLY): continue
        m = META[base]; rdir = os.path.join(SRC, rd)
        entry = sp.setdefault(base, dict(frame=list(m['canvas']), anchor=list(m['anchor']), directions=m['dirs'], anims={}, variants={}))
        anims = sorted({re.match(r'(.+?)_d\d+_f', os.path.basename(f)).group(1) for f in glob.glob(os.path.join(rdir, '*_color.png')) if '_d' in f and 'hero' not in f})
        for anim in anims:
            name = rd if anim == 'static' else rd
            info = pack_anim(rdir, rd, anim, m['canvas'], m['dirs'])
            if anim != 'static': info['fps'] = m.get('fps', {}).get(anim, 10); entry['anims'][anim] = info
            else: entry['variants'][rd] = info
            print('packed', rd, anim, info['frames'])
    json.dump(man, open(man_path, 'w'), indent=1)

if __name__ == '__main__': main()
