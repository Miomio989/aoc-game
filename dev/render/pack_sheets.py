#!/usr/bin/env python3
"""
Pack raw 2x renders into game spritesheets (v2: metadata-driven, "Ashen Dusk" grade).

For every asset animation three sheets are written to assets/sprites/:
    <asset>_<anim>.png          colour (RGBA, premultiplied Lanczos downsample, cinematic grade, soft edge definition)
    <asset>_<anim>_shadow.png   black RGBA, alpha = baked shadow (opacity 0.6) -> blit UNDER the sprite
    <asset>_<anim>_mask.png     8-bit team-colour mask (255 = player colour)
Layout: rows = 8 directions (S, SW, W, NW, N, NE, E, SE), columns = animation frames.  Static props: 1x1.
Canvas/anchor/frame counts come from <render_dir>/<asset>/meta.json (written by render_assets.py).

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
FPS = dict(idle=4, walk=12, attack=10, build=8, chop=8, gather=7, hunt=9, fish=8)
SHADOW_OPACITY = .60

def down(path, size, premult=True):
    im = Image.open(path).convert('RGBA')
    return im.convert('RGBa').resize(size, Image.LANCZOS).convert('RGBA') if premult else im.resize(size, Image.LANCZOS)

def grade(im):
    """Ashen Dusk: restrained saturation, firm contrast, cool shadows / warm highlights, soft dark edge definition."""
    a = np.asarray(im).astype(np.float32) / 255; rgb, al = a[..., :3], a[..., 3]
    luma = (rgb @ np.array([.299, .587, .114], np.float32))[..., None]
    rgb = luma + (rgb - luma) * .94; rgb = (rgb - .5) * 1.12 + .5
    sh = np.clip(1 - luma * 2.4, 0, 1); hi = np.clip(luma * 2.0 - .7, 0, 1)
    rgb = rgb + sh * np.array([-.012, .010, .030], np.float32) + hi * np.array([.035, .014, -.02], np.float32)
    rgb = rgb * .93
    bl = np.stack([gaussian_filter(rgb[..., i], .8) for i in range(3)], -1); rgb = rgb + .5 * (rgb - bl)
    solid = al > .5; edge = solid & ~binary_erosion(solid, iterations=1); rgb[edge] *= .74
    rgb = np.clip(rgb, 0, 1) * (al[..., None] > .02)
    return Image.fromarray((np.dstack([rgb, al]) * 255 + .5).astype(np.uint8), 'RGBA')

def pack_anim(rdir, base, anim, canvas, ndirs, nf):
    cw, ch = canvas; col = Image.new('RGBA', (cw * nf, ch * ndirs)); shd = Image.new('RGBA', col.size); msk = Image.new('L', col.size)
    for d in range(ndirs):
        for f in range(nf):
            p = os.path.join(rdir, '%s_d%d_f%02d_' % (anim, d, f))
            if not os.path.exists(p + 'mask.png'): continue
            col.paste(grade(down(p + 'color.png', canvas)), (f * cw, d * ch))
            s = down(p + 'shadow.png', canvas, False).getchannel('A').point(lambda v: int(v * SHADOW_OPACITY))
            sh = Image.new('RGBA', canvas, (0, 0, 0, 0)); sh.putalpha(s); shd.paste(sh, (f * cw, d * ch))
            m = np.asarray(down(p + 'mask.png', canvas, False)).astype(np.float32)
            msk.paste(Image.fromarray((m[..., 0] * m[..., 3] / 255).clip(0, 255).astype(np.uint8)), (f * cw, d * ch))
    os.makedirs(OUT, exist_ok=True)
    names = {k: '%s_%s%s.png' % (base, anim, k) for k in ('', '_shadow', '_mask')}
    col.save(os.path.join(OUT, names['']), optimize=True); shd.save(os.path.join(OUT, names['_shadow']), optimize=True); msk.save(os.path.join(OUT, names['_mask']), optimize=True)
    bg = Image.new('RGBA', col.size, (74, 70, 64, 255)); bg = Image.alpha_composite(bg, shd); bg = Image.alpha_composite(bg, col)
    os.makedirs(PREV, exist_ok=True)
    bg.convert('RGB').save(os.path.join(PREV, '%s_%s.png' % (base, anim)), optimize=True)
    return dict(frames=nf, sheet=names[''], shadow=names['_shadow'], mask=names['_mask'])

def main():
    man_path = os.path.join(OUT, 'manifest.json'); man = {}
    man.update(dict(version=2, tile=dict(w=96, h=48), projection='2:1 dimetric, ortho 30deg elevation, 45deg azimuth, world->screen: sx=(x+y)*48, sy=(x-y)*24',
                    dir_order=DIRS, light="'Ashen Dusk' rig: low cold-amber key (40deg, north/upper-right), dim slate sky, cold fill, cyan rim; shadows in separate *_shadow sheets (opacity 0.6)",
                    team_color='*_mask sheets: 255 = player-colour pixels (Blue player baked into colour sheets)'))
    sp = man.setdefault('sprites', {})
    for rd in sorted(os.listdir(SRC)):
        mp = os.path.join(SRC, rd, 'meta.json')
        if not os.path.exists(mp) or (ONLY and re.sub(r'_v\d+$', '', rd) not in ONLY and rd not in ONLY): continue
        meta = json.load(open(mp)); base = re.sub(r'_v\d+$', '', rd); rdir = os.path.join(SRC, rd)
        entry = sp.setdefault(base, dict(frame=meta['canvas'], anchor=meta['anchor'], directions=meta['dirs'], anims={}, variants={}))
        for anim, nf in meta['anims'].items():
            if not glob.glob(os.path.join(rdir, '%s_d%d_f%02d_mask.png' % (anim, (meta['dirs'] - 1) if meta['dirs'] > 1 else 0, nf - 1))): print('skip incomplete', rd, anim); continue
            info = pack_anim(rdir, rd, anim, tuple(meta['canvas']), meta['dirs'], nf)
            if anim != 'static': info['fps'] = FPS.get(anim, 10); entry['anims'][anim] = info
            else: entry['variants'][rd] = info
            print('packed', rd, anim, nf, flush=True)
    json.dump(man, open(man_path, 'w'), indent=1)

if __name__ == '__main__': main()
