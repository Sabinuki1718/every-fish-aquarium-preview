"""Assemble the 3D aquarium (step 5) from the provided fish GLBs and the approved layout v2.

Outputs in aquarium/:
  index.html             page for the Artifact viewer / a web server (three.js r170 from jsDelivr, files next to it)
  aquarium-offline.html  one self-contained file (three.js, scripts, light models, textures inlined)
  app.js, lib.js, fish-loader.js, models/*.json + images, textures/*.jpg
usage: python aquarium/build_aquarium.py
The source GLBs (source-models/, not in git) are the user's private files; only derived web files are written here.
"""
import importlib.util, json, re, shutil, sys
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]                       # projects/ヤッコ大型水槽
AQ = ROOT / 'aquarium'
SK = ROOT.parents[1] / '.agents/skills'
sys.path.insert(0, str(SK / 'publish-aquarium-web/scripts'))
sys.path.insert(0, str(AQ))
from web_bundle import online_three_loader, offline_document, data_uri
from convert_fish import convert


def lib_js():
    parts = []
    for f in ['build-aquarium-from-fish-model/assets/aquarium-state.mjs', 'build-aquarium-from-fish-model/assets/mobile-quality.mjs']:
        parts.append(re.sub(r'^export ', '', (SK / f).read_text(encoding='utf8'), flags=re.M))
    return ('/* From .agents/skills/build-aquarium-from-fish-model/assets (aquarium-state.mjs, mobile-quality.mjs). */\n'
            '(() => {\n' + '\n'.join(parts) +
            '\nwindow.AquariumLib = { createAquariumState, chooseAquariumQuality, aquariumDrawingSize };\n})();\n')


def make_sand(out):
    """White coral sand: the generator from the 共生ハゼ水槽 project (same material, approved there)."""
    src = ROOT.parent / '共生ハゼ水槽/aquarium/build_aquarium.py'
    spec = importlib.util.spec_from_file_location('goby_build', src); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    mod.make_sand(out)


def normal_from_height(h, k):
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k; gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    n = np.stack([-gx, gy, np.ones_like(h)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8))


def rock_textures(out, sources):
    """Rock skin per colour: albedo (2048/1024 tiles) + normal map from the albedo's luminance (as a height).
    sources: colour id -> image path (seamless square). Missing ones fall back to the procedural stand-in."""
    urls = {}
    for cid, path in sources.items():
        img = Image.open(path).convert('RGB')
        s = min(img.size); img = img.crop(((img.width - s) // 2, (img.height - s) // 2, (img.width + s) // 2, (img.height + s) // 2))
        a2 = img.resize((1024, 1024), Image.LANCZOS); a2.save(out / f'rock-{cid}.jpg', quality=86)
        img.resize((512, 512), Image.LANCZOS).save(out / f'rock-{cid}-512.jpg', quality=82)
        lum = np.asarray(a2.convert('L'), np.float32) / 255
        blur = lum.copy()
        for _ in range(2):
            blur = sum(np.roll(blur, k, 0) for k in range(-2, 3)) / 5; blur = sum(np.roll(blur, k, 1) for k in range(-2, 3)) / 5
        normal_from_height(blur * 40, 0.5).save(out / f'rock-{cid}-normal.jpg', quality=90)
        urls[cid] = {'map': f'textures/rock-{cid}.jpg', 'mapLight': f'textures/rock-{cid}-512.jpg', 'normal': f'textures/rock-{cid}-normal.jpg'}
    return urls


def stand_in_rock(path, cid, size=1024, seed=5):
    """Procedural stand-in used only until the user's generated rock images arrive (004/005/006 in MetaAI画像)."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size]
    def vnoise(cells):
        g = rng.random((cells, cells)).astype(np.float32)
        u = xx * cells / size; v = yy * cells / size
        i0 = np.floor(u).astype(int) % cells; j0 = np.floor(v).astype(int) % cells; i1 = (i0 + 1) % cells; j1 = (j0 + 1) % cells
        fu = u - np.floor(u); fv = v - np.floor(v); fu = fu * fu * (3 - 2 * fu); fv = fv * fv * (3 - 2 * fv)
        return (g[j0, i0] * (1 - fu) + g[j0, i1] * fu) * (1 - fv) + (g[j1, i0] * (1 - fu) + g[j1, i1] * fu) * fv
    h = 0.4 * vnoise(8) + 0.3 * vnoise(24) + 0.2 * vnoise(64) + 0.1 * vnoise(200)
    patch = np.clip((vnoise(12) * 0.6 + vnoise(40) * 0.4 - 0.45) * 4, 0, 1)
    base = {'purple': ((150, 132, 118), (176, 104, 150)), 'bluegrey': ((112, 124, 136), (138, 152, 170)), 'red': ((140, 92, 72), (170, 98, 84))}[cid]
    c = np.array(base[0], np.float32) * (1 - patch[..., None]) + np.array(base[1], np.float32) * patch[..., None]
    c *= (0.7 + 0.6 * h)[..., None]
    Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).save(path, quality=90)


def main():
    L = json.load(open(AQ / 'src' / 'aquarium.json'))
    models_dir = AQ / 'models'; tex_dir = AQ / 'textures'; src_tex = tex_dir / 'source'
    for d in (models_dir, tex_dir, src_tex):
        d.mkdir(exist_ok=True)
    models = {}
    for f in L['fish']:
        key = f['model']; glb = ROOT / 'source-models' / f'{key}.glb'
        if key in models: continue
        std = convert(glb, models_dir, key, step=2, max_tex=2048)
        lt = convert(glb, models_dir, key + '-light', step=3, max_tex=1024)
        models[key] = {'standard': {'json': 'models/' + std['json'], 'images': [[n, 'models/' + n] for n in std['images']]},
                       'light': {'json': 'models/' + lt['json'], 'images': [[n, 'models/' + n] for n in lt['images']]}}
    if not (tex_dir / 'sand-albedo.jpg').exists():
        make_sand(tex_dir)
    textures = {'sand': 'textures/sand-albedo.jpg', 'sandNormal': 'textures/sand-normal.jpg', 'sandLight': 'textures/sand-albedo-512.jpg'}
    sources = {}
    for cid in L['palette']:
        user = src_tex / f'rock-{cid}.jpg'                       # the user's generated image, once it arrives
        if not user.exists():
            user = src_tex / f'standin-rock-{cid}.jpg'; stand_in_rock(user, cid)
        sources[cid] = user
    textures['rock'] = rock_textures(tex_dir, sources)
    (AQ / 'lib.js').write_text(lib_js(), encoding='utf8')
    for f in ('app.js', 'fish-loader.js'):
        shutil.copy(AQ / 'src' / f, AQ / f)
    page = (AQ / 'src' / 'page.html').read_text(encoding='utf8')
    assets = {'layout': L, 'models': models, 'textures': textures}
    online = page.replace('__SCRIPTS__', '<script>window.AQUARIUM_ASSETS=' + json.dumps(assets, ensure_ascii=False) + ';</script>\n'
                          + online_three_loader(['lib.js', 'fish-loader.js', 'app.js'], addons=('controls/OrbitControls.js:OrbitControls', 'loaders/GLTFLoader.js:GLTFLoader')))
    (AQ / 'index.html').write_text(online, encoding='utf8')
    # offline: the light models and small textures only, so the single file stays manageable
    def du(rel, mime=None): return data_uri(AQ / rel, mime)
    off_models = {}
    for k, v in models.items():
        lt = {'json': du(v['light']['json'], 'application/json'), 'images': [[n, du(u)] for n, u in v['light']['images']]}
        off_models[k] = {'light': lt}
    off_tex = {'sand': du(textures['sandLight']), 'sandNormal': du(textures['sandNormal']), 'sandLight': du(textures['sandLight']),
               'rock': {c: {'map': du(v['mapLight']), 'mapLight': du(v['mapLight']), 'normal': du(v['normal'])} for c, v in textures['rock'].items()}}
    # no web font offline: the system fonts in the font-family list take over
    page_off = re.sub(r'<link[^>]*fonts\.(googleapis|gstatic)\.com[^>]*>\n?', '', page)
    (AQ / 'aquarium-offline.html').write_text(offline_document(page_off, 'AQUARIUM_ASSETS', {'layout': L, 'models': off_models, 'textures': off_tex},
                                                               [AQ / 'lib.js', AQ / 'fish-loader.js', AQ / 'app.js']), encoding='utf8')
    for p in ['index.html', 'aquarium-offline.html']:
        print(p, f"{(AQ / p).stat().st_size / 1e6:.2f} MB")
    tot = sum(f.stat().st_size for f in models_dir.iterdir()) / 1e6
    print('models', f'{tot:.1f} MB')


if __name__ == '__main__':
    main()
