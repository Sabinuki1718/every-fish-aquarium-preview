"""Rigged fish GLB (Skin.L/R grid body, fins, eyes, 29 joints, Swim/Breathe clips) -> web files.

The Artifact viewer does not serve .glb, so each model becomes
  <name>.json  : the glTF document (no binary) + every accessor as a plain list of integers (quantised)
  <name>-<image>.jpg|png : the textures
and the page rebuilds the binary buffer in the browser and hands the glTF to THREE.GLTFLoader.parse.
The body halves (Skin.L / Skin.R) are regular grids (394 columns); every `step`-th row/column is kept.
Tangents are dropped (three.js derives the normal-map frame from screen-space derivatives).
usage: python convert_fish.py <model.glb> <out_dir> <name> [step] [max_tex]
"""
import io, json, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image

CT = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def read(path):
    raw = Path(path).read_bytes()
    jl = struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:20 + jl])
    bl = struct.unpack_from('<I', raw, 20 + jl)[0]
    binary = raw[28 + jl:28 + jl + bl]

    def arr(i):
        a = doc['accessors'][i]; v = doc['bufferViews'][a['bufferView']]
        n = NC[a['type']]
        return np.frombuffer(binary, dtype=CT[a['componentType']], count=a['count'] * n,
                             offset=v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(a['count'], n).copy()

    def image(i):
        v = doc['bufferViews'][doc['images'][i]['bufferView']]
        return Image.open(io.BytesIO(binary[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]))
    return doc, arr, image


def decimate_grid(attrs, idx, cols, step):
    """attrs: dict name->array (n,k); idx (m,3). Keep rows/cols that are multiples of step (and the last ones)."""
    n = len(attrs['POSITION']); rows = n // cols
    extra = n - rows * cols                                     # vertices after the grid (poles), kept as they are
    keep_r = sorted(set(range(0, rows, step)) | {rows - 1}); keep_c = sorted(set(range(0, cols, step)) | {cols - 1})
    rmap = np.full(rows, -1); cmap = np.full(cols, -1)
    rmap[keep_r] = np.arange(len(keep_r)); cmap[keep_c] = np.arange(len(keep_c))
    # nearest kept row/col for every original row/col (to remap the irregular triangles)
    near_r = np.array([min(keep_r, key=lambda k: abs(k - r)) for r in range(rows)])
    near_c = np.array([min(keep_c, key=lambda k: abs(k - c)) for c in range(cols)])
    NC2 = len(keep_c)
    old_to_new = np.empty(n, dtype=np.int64)
    r_all = np.arange(rows * cols) // cols; c_all = np.arange(rows * cols) % cols
    old_to_new[:rows * cols] = rmap[near_r[r_all]] * NC2 + cmap[near_c[c_all]]
    base = len(keep_r) * NC2
    old_to_new[rows * cols:] = base + np.arange(extra)
    sel = np.concatenate([(np.array(keep_r)[:, None] * cols + np.array(keep_c)[None, :]).ravel(), rows * cols + np.arange(extra)])
    new_attrs = {k: v[sel] for k, v in attrs.items()}
    # regular triangles: rebuild the coarse grid where the fine grid had a quad
    fine_quad = set()
    for t in idx:
        s = sorted(int(x) for x in t)
        if s[0] < rows * cols and s[2] < rows * cols:
            r, c = divmod(s[0], cols)
            if s[1] == s[0] + 1 and s[2] in (s[0] + cols, s[0] + cols + 1):
                fine_quad.add((r, c))
    kr, kc = np.array(keep_r), np.array(keep_c)
    mask = np.zeros((len(kr) - 1, len(kc) - 1), dtype=np.uint8)
    for i in range(len(kr) - 1):
        for j in range(len(kc) - 1):
            if any((r, c) in fine_quad for r in range(kr[i], kr[i + 1]) for c in range(kc[j], kc[j + 1])):
                mask[i, j] = 1
    P = new_attrs['POSITION'].astype(np.float64); N = new_attrs['NORMAL'].astype(np.float64)
    def grid_tris(flip):
        t = []
        for i, j in zip(*np.nonzero(mask)):
            a = i * NC2 + j; b = a + 1; c2 = a + NC2; d = c2 + 1
            t += [(a, b, c2), (b, d, c2)] if flip else [(a, c2, b), (b, c2, d)]
        return np.array(t, dtype=np.int64)
    def agree(t):
        fn = np.cross(P[t[:, 1]] - P[t[:, 0]], P[t[:, 2]] - P[t[:, 0]]); vn = N[t[:, 0]] + N[t[:, 1]] + N[t[:, 2]]
        return (fn * vn).sum(1) >= 0
    g0 = grid_tris(False); flip = agree(g0).mean() < 0.5
    tris = grid_tris(flip)
    seen = set(tuple(sorted(t)) for t in tris.tolist())
    extra_t = []
    for t in idx:
        s_ = sorted(int(x) for x in t)
        regular = s_[2] < rows * cols and s_[1] == s_[0] + 1 and s_[2] in (s_[0] + cols, s_[0] + cols + 1)
        if regular: continue
        m = tuple(int(old_to_new[x]) for x in t)
        if len(set(m)) < 3 or tuple(sorted(m)) in seen: continue
        seen.add(tuple(sorted(m))); extra_t.append(m)
    extra_t = np.array(extra_t, dtype=np.int64).reshape(-1, 3)
    if len(extra_t):
        bad = ~agree(extra_t); extra_t[bad] = extra_t[bad][:, [0, 2, 1]]
    grid = {'cols': int(NC2), 'rows': int(len(kr)), 'flip': bool(flip), 'mask': ''.join(map(str, mask.ravel().tolist()))}
    tris = np.concatenate([tris, extra_t]) if len(extra_t) else tris
    return new_attrs, tris, grid, extra_t


def q(values, scale):
    return np.round(values.astype(np.float64) * scale).astype(np.int64)


def convert(glb, out, name, step=2, max_tex=2048):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    doc, arr, image = read(glb)
    data = []                      # list of {type, ct, count, scale?, d}
    newdoc = {k: v for k, v in doc.items() if k not in ('buffers', 'bufferViews', 'accessors')}
    newdoc['accessors'] = []

    def add(values, ctype, atype, scale=None, minmax=False, target=None):
        values = np.asarray(values)
        n = NC[atype]; values = values.reshape(-1, n)
        acc = {'componentType': ctype, 'count': int(len(values)), 'type': atype}
        if minmax:
            acc['min'] = [float(x) for x in values.min(0)]; acc['max'] = [float(x) for x in values.max(0)]
        if ctype == 5126:
            ints = q(values, scale); enc = {'s': scale}
        else:
            ints = values.astype(np.int64); enc = {}
        flat = ints.ravel()
        if atype == 'SCALAR' and ctype != 5126:          # indices: delta-encode
            flat = np.diff(flat, prepend=0); enc['delta'] = 1
        enc['d'] = flat.tolist()
        acc['_data'] = len(data); data.append(enc)
        if target: acc['_target'] = target
        newdoc['accessors'].append(acc)
        return len(newdoc['accessors']) - 1

    scales = {'POSITION': 1e5, 'NORMAL': 100, 'TEXCOORD_0': 1e4, 'WEIGHTS_0': 255}
    stats = 0
    newdoc['meshes'] = []
    built = {}                                       # mesh name -> (attrs, idx, accessor ids)
    jnames = [doc['nodes'][j]['name'] for j in doc['skins'][0]['joints']]
    def derive(src, op, extra=None):
        a = dict(newdoc['accessors'][src]); a.pop('_data', None); a['_derive'] = {'from': src, 'op': op, **(extra or {})}
        if op == 'mirrorZ' and 'min' in a:
            a['min'], a['max'] = [a['min'][0], a['min'][1], -a['max'][2]], [a['max'][0], a['max'][1], -a['min'][2]]
        newdoc['accessors'].append(a); return len(newdoc['accessors']) - 1
    for m in doc['meshes']:
        pr = m['primitives'][0]
        attrs = {k: arr(v) for k, v in pr['attributes'].items() if k != 'TANGENT'}
        idx = arr(pr['indices']).reshape(-1, 3).astype(np.int64)
        grid = None
        if m['name'].startswith('Skin.') and step > 1:
            attrs, idx, grid, extra_t = decimate_grid(attrs, idx, 394, step)
        W = attrs['WEIGHTS_0'].astype(np.float64); W /= W.sum(1, keepdims=True)
        attrs['WEIGHTS_0'] = W
        stats += len(attrs['POSITION'])
        npr = {k: v for k, v in pr.items() if k not in ('attributes', 'indices')}
        npr['attributes'] = {}
        twin = m['name'][:-2] + '.L' if m['name'].endswith('.R') else None
        if twin in built:
            LA, LI, LAcc = built[twin]
            ok = np.allclose(LA['POSITION'] * [1, 1, -1], attrs['POSITION'], atol=1e-7) and np.allclose(LA['WEIGHTS_0'], attrs['WEIGHTS_0'], atol=2e-3)
            jm = {}
            for x, y in zip(LA['JOINTS_0'].ravel(), attrs['JOINTS_0'].ravel()):
                if jm.setdefault(int(x), int(y)) != int(y): ok = False
            ok = ok and np.array_equal(np.sort(LI, 1), np.sort(idx, 1))
            if ok:
                npr['attributes']['POSITION'] = derive(LAcc['POSITION'], 'mirrorZ')
                npr['attributes']['NORMAL'] = derive(LAcc['NORMAL'], 'mirrorZ')
                npr['attributes']['WEIGHTS_0'] = LAcc['WEIGHTS_0']
                npr['attributes']['JOINTS_0'] = derive(LAcc['JOINTS_0'], 'jmap', {'map': {str(k): v for k, v in jm.items() if k != v}}) if any(k != v for k, v in jm.items()) else LAcc['JOINTS_0']
                npr['attributes']['TEXCOORD_0'] = LAcc['TEXCOORD_0'] if np.allclose(LA['TEXCOORD_0'], attrs['TEXCOORD_0']) else add(attrs['TEXCOORD_0'], 5126, 'VEC2', scales['TEXCOORD_0'])
                npr['indices'] = derive(LAcc['indices'], 'flip')
                newdoc['meshes'].append({**{k: v for k, v in m.items() if k != 'primitives'}, 'primitives': [npr]})
                continue
            print('mirror check failed for', m['name'], file=sys.stderr)
        acc = {}
        for k, v in attrs.items():
            if k == 'JOINTS_0':
                acc[k] = add(v, 5121, 'VEC4')
            else:
                acc[k] = add(v, 5126, {1: 'SCALAR', 2: 'VEC2', 3: 'VEC3', 4: 'VEC4'}[v.shape[1]], scales[k], minmax=(k == 'POSITION'))
        ct = 5125 if len(attrs['POSITION']) > 65535 else 5123
        if grid:
            ent = {'componentType': ct, 'count': int(idx.size), 'type': 'SCALAR', '_data': len(data)}
            data.append({'grid': grid, 'd': extra_t.ravel().tolist()})
            newdoc['accessors'].append(ent); acc['indices'] = len(newdoc['accessors']) - 1
        else:
            acc['indices'] = add(idx.ravel(), ct, 'SCALAR')
        npr['attributes'] = {k: v for k, v in acc.items() if k != 'indices'}; npr['indices'] = acc['indices']
        built[m['name']] = (attrs, idx, acc)
        newdoc['meshes'].append({**{k: v for k, v in m.items() if k != 'primitives'}, 'primitives': [npr]})
    for sk in newdoc.get('skins', []):
        sk['inverseBindMatrices'] = add(arr(doc['skins'][0]['inverseBindMatrices']), 5126, 'MAT4', 1e7)
    for an in newdoc.get('animations', []):
        cache = {}
        for smp in an['samplers']:
            for key in ('input', 'output'):
                src = smp[key]
                if src not in cache:
                    a = doc['accessors'][src]
                    cache[src] = add(arr(src), 5126, a['type'], 1e4 if key == 'input' else (1e4 if a['type'] == 'VEC4' else 1e6), minmax=(key == 'input'))
                smp[key] = cache[src]
    # images -> files
    newdoc['images'] = []
    for i, im in enumerate(doc['images']):
        img = image(i)
        nm = im.get('name', f'img{i}')
        w, h = img.size
        if max(w, h) > max_tex:
            k = max_tex / max(w, h); img = img.resize((round(w * k), round(h * k)), Image.LANCZOS)
        if img.mode in ('RGBA', 'LA', 'P') or im.get('mimeType') == 'image/png' and img.mode != 'RGB':
            fn = f'{name}-{nm}.png'; img.convert('RGBA').save(out / fn, optimize=True)
        else:
            fn = f'{name}-{nm}.jpg'; img.convert('RGB').save(out / fn, quality=90 if nm == 'relief' else 86)
        newdoc['images'].append({'name': nm, 'uri': fn})
    payload = {'gltf': newdoc, 'data': data}
    (out / f'{name}.json').write_text(json.dumps(payload, separators=(',', ':')), encoding='utf8')
    return {'json': f'{name}.json', 'images': [x['uri'] for x in newdoc['images']], 'vertices': stats}


if __name__ == '__main__':
    a = sys.argv
    print(json.dumps(convert(a[1], a[2], a[3], int(a[4]) if len(a) > 4 else 2, int(a[5]) if len(a) > 5 else 2048)))
