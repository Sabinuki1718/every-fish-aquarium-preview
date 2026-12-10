"""User's Tripo GLB -> models/arowana.json (+ atlas JPGs) for the aquarium.

Geometry is re-axised to head -X, back +Y, length 1 (x = -0.5 snout .. 0.5 tail tip); the original GLB is kept as is.
Per vertex: w (0 at the fin root/body .. 1 at the fin edge) and part (0 body, 1 dorsal, 2 anal, 3 caudal,
4 pectoral, 5 pelvic, 6 barbel, 7 mouth cavity) and jaw (0 head, 1 lower jaw, 0.5 the cavity's inner line).
Pectoral/pelvic hinge lines are measured from the vertices at the fin roots. The mouth is cut open along the gape
(tools/mouth_cut.py) so the lower jaw can drop and show a mouth cavity.
usage: python make_fish.py   (writes ../models/)
"""
import io, json, sys
from pathlib import Path
import numpy as np
from PIL import Image
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from fish_analyze import load, reaxis, thickness
from fin_regions import classify
from mouth_cut import cut_mouth
import struct

GLB = ROOT / 'species/osteoglossum-bicirrhosum/model/original/silver-arowana.glb'

def atlas(glb):
    raw = Path(glb).read_bytes(); jl = struct.unpack_from('<I', raw, 12)[0]; doc = json.loads(raw[20:20 + jl])
    binary = raw[28 + jl:]; v = doc['bufferViews'][doc['images'][0]['bufferView']]
    return Image.open(io.BytesIO(binary[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']])).convert('RGB')

def main():
    out = ROOT / 'aquarium/models'; out.mkdir(parents=True, exist_ok=True)
    P0, N0, UV, I = load(GLB); I = I.reshape(-1, 3)
    P = reaxis(P0); N = np.stack([-N0[:, 1], N0[:, 2], -N0[:, 0]], 1)
    T = thickness(P, N, I)
    w, part = classify(P, T)
    hinge = {}
    for k, name in [(4, 'pectoral'), (5, 'pelvic')]:
        for side, s in [('L', 1), ('R', -1)]:
            m = (part == k) & (np.sign(P[:, 2]) == s)
            # distance out from the body: |z| for the pectorals (they spread sideways), depth below the belly for the pelvics
            out_d = np.abs(P[:, 2]) if k == 4 else -P[:, 1]
            q = out_d[m]
            c = P[m & (out_d <= np.percentile(q, 12))].mean(0)
            tip = P[m & (out_d >= np.percentile(q, 92))].mean(0)
            hinge[f'{name}{side}'] = {'root': c.round(4).tolist(), 'tip': tip.round(4).tolist()}
    P, N, UV, I, w, part, jaw, cut = cut_mouth(P, N, UV, I, w, part)
    geo = {'units': 'body length = 1', 'forward': '-X', 'up': '+Y',
           'p': P.round(5).ravel().tolist(), 'n': N.round(3).ravel().tolist(), 'uv': UV.astype(float).round(5).ravel().tolist(),
           'i': I.ravel().tolist(), 'w': w.round(3).tolist(), 'part': part.tolist(), 'jaw': jaw.tolist(), 'hinge': hinge,
           'mouth': {'joint': [-0.368, -0.040], 'gape': 'tools/mouth_cut.py', **cut},
           'source': 'species/osteoglossum-bicirrhosum/model/original/silver-arowana.glb (Tripo, user-provided)'}
    (out / 'arowana.json').write_text(json.dumps(geo, separators=(',', ':')))
    a = atlas(GLB)
    for s in (2048, 1024):
        a.resize((s, s), Image.LANCZOS).save(out / f'arowana-{s}.jpg', quality=86 if s == 2048 else 82)
    print(json.dumps(hinge), 'atlas', a.size, 'parts', np.bincount(part).tolist(), 'mouth', cut)

if __name__ == '__main__':
    main()
