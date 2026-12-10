"""User's Tripo GLB -> models/arowana.json (+ atlas JPGs) for the aquarium.

Geometry is re-axised to head -X, back +Y, length 1 (x = -0.5 snout .. 0.5 tail tip); the original GLB is kept as is.
Per vertex: w (0 at the fin root/body .. 1 at the fin edge) and part (0 body, 1 dorsal, 2 anal, 3 caudal,
4 pectoral, 5 pelvic, 6 barbel, 7 mouth cavity), jaw (0 head, 1 lower jaw, 0.5 the cavity's inner line) and
fin = (h, d) for the dorsal/anal/caudal fins (h 0 at the fin base .. 1 at its margin, d = distance from the base).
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

def fin_heights(P, part):
    """Per vertex of the dorsal (1), anal (2) and caudal (3) fins: (h, d) with d the distance out from the fin base
    (model units) and h = d / the fin's height there (0 at the base .. 1 at the margin). The dorsal/anal base is the
    body's back/belly line at that x; the caudal base is the peduncle (rays fan out from about (0.36, 0.033))."""
    body = part == 0; out = np.zeros((len(P), 2))
    bins = np.arange(-0.02, 0.52, 0.02); cx = (bins[:-1] + bins[1:]) / 2
    def line(mask, fn):
        v = np.array([fn(P[mask & (P[:, 0] >= a) & (P[:, 0] < b), 1]) if (mask & (P[:, 0] >= a) & (P[:, 0] < b)).any() else np.nan
                      for a, b in zip(bins[:-1], bins[1:])])
        ok = ~np.isnan(v); return lambda x: np.interp(x, cx[ok], v[ok])
    back, belly = line(body, np.max), line(body, np.min)
    for k, base, edge, sgn in [(1, back, line(part == 1, np.max), 1), (2, belly, line(part == 2, np.min), -1)]:
        m = part == k; x = P[m, 0]
        d = np.maximum(sgn * (P[m, 1] - base(x)), 0); H = np.maximum(sgn * (edge(x) - base(x)), 1e-3)
        out[m] = np.c_[np.clip(d / H, 0, 1), d]
    m = part == 3; c = np.array([0.36, 0.033])
    q = P[m, :2] - c; r = np.hypot(q[:, 0], q[:, 1]); th = np.arctan2(q[:, 1], q[:, 0])
    tb = np.linspace(th.min() - 1e-6, th.max() + 1e-6, 13); idx = np.clip(np.digitize(th, tb) - 1, 0, 11)
    rmax = np.array([r[idx == i].max() if (idx == i).any() else r.max() for i in range(12)])
    r0 = 0.018; d = np.maximum(r - r0, 0)
    out[m] = np.c_[np.clip(d / (rmax[idx] - r0), 0, 1), d]
    return out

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
    fin = fin_heights(P, part)
    geo = {'units': 'body length = 1', 'forward': '-X', 'up': '+Y',
           'p': P.round(5).ravel().tolist(), 'n': N.round(3).ravel().tolist(), 'uv': UV.astype(float).round(5).ravel().tolist(),
           'i': I.ravel().tolist(), 'w': w.round(3).tolist(), 'part': part.tolist(), 'jaw': jaw.tolist(), 'fin': fin.round(4).ravel().tolist(), 'hinge': hinge,
           'mouth': {'joint': [-0.368, -0.040], 'gape': 'tools/mouth_cut.py', **cut},
           'source': 'species/osteoglossum-bicirrhosum/model/original/silver-arowana.glb (Tripo, user-provided)'}
    (out / 'arowana.json').write_text(json.dumps(geo, separators=(',', ':')))
    a = atlas(GLB)
    for s in (2048, 1024):
        a.resize((s, s), Image.LANCZOS).save(out / f'arowana-{s}.jpg', quality=86 if s == 2048 else 82)
    print(json.dumps(hinge), 'atlas', a.size, 'parts', np.bincount(part).tolist(), 'mouth', cut)

if __name__ == '__main__':
    main()
