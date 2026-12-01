"""Assemble the 3D aquarium (step 5) from the approved models, props and layout v3.

Outputs in aquarium/:
  index.html             page for the Artifact viewer / a web server (three.js r170 from jsDelivr, files next to it)
  aquarium-offline.html  one self-contained file (three.js, scripts, models, textures inlined)
  app.js, lib.js, models/*.json + *.jpg, textures/*.jpg
usage: python aquarium/build_aquarium.py
"""
import io, json, re, shutil, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]                       # projects/共生ハゼ水槽
AQ = ROOT / 'aquarium'
SK = ROOT.parents[1] / '.agents/skills'
sys.path.insert(0, str(SK / 'publish-aquarium-web/scripts'))
from web_bundle import write_fish_assets, online_three_loader, offline_document, data_uri


def lib_js():
    parts = []
    for f in ['build-aquarium-from-fish-model/assets/aquarium-state.mjs', 'build-aquarium-from-fish-model/assets/mobile-quality.mjs']:
        parts.append(re.sub(r'^export ', '', (SK / f).read_text(encoding='utf8'), flags=re.M))
    return ('/* From .agents/skills/build-aquarium-from-fish-model/assets (aquarium-state.mjs, mobile-quality.mjs). */\n'
            '(() => {\n' + '\n'.join(parts) +
            '\nwindow.AquariumLib = { createAquariumState, chooseAquariumQuality, aquariumDrawingSize };\n})();\n')


# ---------- props (user-made Tripo GLBs): geometry JSON + albedo / normal JPGs ----------
def read_glb(path):
    raw = Path(path).read_bytes()
    jl = struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:20 + jl])
    bl = struct.unpack_from('<I', raw, 20 + jl)[0]
    binary = raw[28 + jl:28 + jl + bl]

    def arr(i):
        a = doc['accessors'][i]; v = doc['bufferViews'][a['bufferView']]
        dt = {5126: '<f4', 5125: '<u4', 5123: '<u2'}[a['componentType']]
        n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']]
        return np.frombuffer(binary, dtype=dt, count=a['count'] * n, offset=v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, n) if n > 1 else \
            np.frombuffer(binary, dtype=dt, count=a['count'], offset=v.get('byteOffset', 0) + a.get('byteOffset', 0))

    def image(tex_index):
        src = doc['textures'][tex_index]['source']; v = doc['bufferViews'][doc['images'][src]['bufferView']]
        return Image.open(io.BytesIO(binary[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]))
    return doc, arr, image


def bubble_marks(P):
    """Per-vertex 0..1: the tips of the vesicles (higher than their surroundings) and the oral disc at the centre."""
    xz = P[:, [0, 2]]; y = P[:, 1]; w = np.ptp(xz[:, 0])
    d2 = ((xz[:, None, :] - xz[None, :, :]) ** 2).sum(-1)
    wgt = np.exp(-d2 / (2 * (w * 0.045) ** 2))
    avg = (wgt * y[None, :]).sum(1) / wgt.sum(1)
    prom = y - avg
    tip = np.clip((prom - np.percentile(prom, 70)) / (np.percentile(prom, 97) - np.percentile(prom, 70) + 1e-9), 0, 1)
    r = np.hypot(xz[:, 0], xz[:, 1]) / (w / 2)
    mouth = np.clip(1 - r / 0.16, 0, 1) ** 0.7
    return [round(float(v), 2) for v in np.maximum(tip, mouth)]


def write_prop(glb, name, out, width_m):
    """Scale so the x extent is width_m (Y up, base at y=0, centred in x/z)."""
    doc, arr, image = read_glb(glb)
    pr = doc['meshes'][0]['primitives'][0]
    P = arr(pr['attributes']['POSITION']).astype(np.float64)
    N = arr(pr['attributes']['NORMAL']); UV = arr(pr['attributes']['TEXCOORD_0']); I = arr(pr['indices'])
    lo, hi = P.min(0), P.max(0); s = width_m / (hi[0] - lo[0])
    P = (P - [(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2]) * s
    geo = {'p': [round(float(x), 5) for x in P.ravel()], 'n': [round(float(x), 3) for x in N.ravel()],
           'uv': [round(float(x), 4) for x in UV.ravel()], 'i': I.astype(int).tolist(),
           'size': [round(float(v), 4) for v in (P.max(0) - P.min(0))]}
    if name == 'bubble':
        geo['mark'] = bubble_marks(P)
    (out / f'{name}.json').write_text(json.dumps(geo, separators=(',', ':')), encoding='utf8')
    mat = doc['materials'][pr['material']]
    urls = {'geometry': f'{name}.json'}
    alb = image(mat['pbrMetallicRoughness']['baseColorTexture']['index']).convert('RGB')
    for sz in (2048, 1024):
        alb.resize((sz, sz), Image.LANCZOS).save(out / f'{name}-{sz}.jpg', quality=86 if sz == 2048 else 82)
        urls[str(sz)] = f'{name}-{sz}.jpg'
    if 'normalTexture' in mat:
        image(mat['normalTexture']['index']).convert('RGB').resize((1024, 1024), Image.LANCZOS).save(out / f'{name}-normal.jpg', quality=90)
        urls['normal'] = f'{name}-normal.jpg'
    return urls


# ---------- coral sand: tileable albedo + matching normal map (one tile = 8 cm) ----------
def make_sand(out, size=1024, seed=11):
    """Coral sand, one tile = 8 cm (1 px = 0.08 mm): a bed of fine sand (0.2-0.6 mm) with coarser grains,
    broken coral bits and shell flakes scattered over it. Irregular grains; albedo + matching normal map."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size]
    # fine sand: value noise at several scales gives the speckled base
    def vnoise(cells):
        g = rng.random((cells, cells)).astype(np.float32)
        u = xx * cells / size; v = yy * cells / size
        i0 = np.floor(u).astype(int) % cells; j0 = np.floor(v).astype(int) % cells; i1 = (i0 + 1) % cells; j1 = (j0 + 1) % cells
        fu = u - np.floor(u); fv = v - np.floor(v); fu = fu * fu * (3 - 2 * fu); fv = fv * fv * (3 - 2 * fv)
        return (g[j0, i0] * (1 - fu) + g[j0, i1] * fu) * (1 - fv) + (g[j1, i0] * (1 - fu) + g[j1, i1] * fu) * fv
    fine = 0.5 * vnoise(512) + 0.3 * vnoise(256) + 0.2 * vnoise(64)
    H = fine * 2.0
    base = np.array([214, 204, 186], np.float32)
    C = base * (0.86 + 0.22 * fine[..., None])
    tint = vnoise(16)[..., None]
    C = C * (1 + 0.05 * (tint - 0.5) * np.array([1.0, 0.4, -0.6]))
    palette = np.array([(240, 236, 226), (226, 216, 198), (204, 190, 166), (236, 214, 208), (184, 172, 152), (248, 246, 240), (218, 200, 172), (150, 140, 124)], np.float32)
    weights = np.array([0.24, 0.22, 0.16, 0.08, 0.08, 0.12, 0.06, 0.04])
    pad = 40
    def grain(cx, cy, r, ex, ang, col, flat, rough):
        R = int(np.ceil(r * 1.4)) + 2
        sy, sx = np.mgrid[-R:R + 1, -R:R + 1]
        ca, sa = np.cos(ang), np.sin(ang)
        u = (sx * ca + sy * sa) / r; v = (-sx * sa + sy * ca) / (r * ex)
        th = np.arctan2(v, u)
        edge = 1 + rough[0] * np.sin(3 * th + rough[1]) + rough[2] * np.sin(5 * th + rough[3])     # irregular outline
        d = (u * u + v * v) / (edge * edge)
        m = d < 1
        if not m.any(): return
        h = (np.sqrt(np.clip(1 - d, 0, 1)) ** flat) * r * 0.5
        ys = (cy + sy[m]) % size; xs = (cx + sx[m]) % size
        top = h[m] + 0.6 > H[ys, xs]
        H[ys[top], xs[top]] = np.maximum(H[ys[top], xs[top]], h[m][top] + 0.6)
        shade = (0.86 + 0.14 * np.sqrt(np.clip(1 - d[m][top], 0, 1)))[:, None]
        speck = 1 + 0.06 * (rng.random((int(top.sum()), 1)) - 0.5)
        C[ys[top], xs[top]] = col * shade * speck
    # coarse sand, grit, a few larger coral bits and shell flakes (sparser as they get larger)
    for count, rmin, rmax, flat in ((9000, 2.5, 5, 0.7), (1800, 5, 9, 0.6), (260, 9, 16, 0.5), (36, 16, 30, 0.35)):
        for k in range(count):
            col = palette[rng.choice(len(palette), p=weights)] * rng.uniform(0.92, 1.06)
            grain(rng.integers(0, size), rng.integers(0, size), rng.uniform(rmin, rmax), rng.uniform(0.45, 1.0), rng.uniform(0, np.pi),
                  col, flat, (rng.uniform(0.05, 0.2), rng.uniform(0, 6.3), rng.uniform(0.03, 0.12), rng.uniform(0, 6.3)))
    Hb = H.copy()
    for _ in range(3):
        Hb = sum(np.roll(Hb, k, 0) for k in range(-5, 6)) / 11; Hb = sum(np.roll(Hb, k, 1) for k in range(-5, 6)) / 11
    ao = np.clip(0.8 + (H - Hb) * 0.07, 0.68, 1.06)[..., None]
    alb = np.clip(C * ao, 0, 255).astype(np.uint8)
    Image.fromarray(alb).save(out / 'sand-albedo.jpg', quality=88)
    k = 0.32
    gx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * k; gy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) * k
    n = np.stack([-gx, gy, np.ones_like(H)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8)).save(out / 'sand-normal.jpg', quality=92)
    Image.fromarray(alb).resize((512, 512), Image.LANCZOS).save(out / 'sand-albedo-512.jpg', quality=84)


def main():
    P = json.load(open(ROOT / 'project.json'))
    L = json.load(open(AQ / 'src' / 'aquarium.json'))
    models_dir = AQ / 'models'; tex_dir = AQ / 'textures'
    for d in (models_dir, tex_dir):
        d.mkdir(exist_ok=True)
    goby = P['species'][0]['stages']['model']['files'][0]; shrimp = P['species'][1]['stages']['model']['files'][0]
    models = {}
    for key, rel in (('goby', goby), ('shrimp', shrimp)):
        u = write_fish_assets(ROOT / rel, models_dir, key)
        models[key] = {'geometry': 'models/' + u['geometry'], 'standard': 'models/' + u['2048'], 'light': 'models/' + u['1024'], 'source': rel}
    props = {}
    for key, (rel, w) in L['props'].items():
        u = write_prop(ROOT / rel, key, models_dir, w)
        props[key] = {k: 'models/' + v for k, v in u.items()}
        props[key]['source'] = rel
    make_sand(tex_dir)
    textures = {'sand': 'textures/sand-albedo.jpg', 'sandNormal': 'textures/sand-normal.jpg', 'sandLight': 'textures/sand-albedo-512.jpg'}
    (AQ / 'lib.js').write_text(lib_js(), encoding='utf8')
    shutil.copy(AQ / 'src' / 'app.js', AQ / 'app.js')
    page = (AQ / 'src' / 'page.html').read_text(encoding='utf8')
    assets = {'layout': L, 'models': models, 'props': props, 'textures': textures}
    online = page.replace('__SCRIPTS__', '<script>window.AQUARIUM_ASSETS=' + json.dumps(assets, ensure_ascii=False) + ';</script>\n'
                          + online_three_loader(['lib.js', 'app.js']))
    (AQ / 'index.html').write_text(online, encoding='utf8')
    # offline: one 1024 copy of every image keeps the single file small enough
    def du(rel, mime=None): return data_uri(AQ / rel, mime)
    off = {'layout': L,
           'models': {k: {'geometry': du(v['geometry'], 'application/json'), 'standard': du(v['light']), 'light': None} for k, v in models.items()},
           'props': {k: {kk: (du(vv, 'application/json') if kk == 'geometry' else du(vv)) for kk, vv in v.items() if kk not in ('2048', 'source')} for k, v in props.items()},
           'textures': {k: du(v) for k, v in textures.items()}}
    for v in off['models'].values(): v['light'] = v['standard']
    for v in off['props'].values(): v['2048'] = v['1024']
    (AQ / 'aquarium-offline.html').write_text(offline_document(page, 'AQUARIUM_ASSETS', off, [AQ / 'lib.js', AQ / 'app.js']), encoding='utf8')
    for p in ['index.html', 'aquarium-offline.html']:
        print(p, f"{(AQ / p).stat().st_size / 1e6:.2f} MB")


if __name__ == '__main__':
    main()
