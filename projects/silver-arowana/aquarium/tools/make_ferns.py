"""Cut the user's Microsorum (Java fern) model into portions and choose where to tie them onto the driftwood.

- props/microsorum/fern-plant.glb (Tripo, Drive 'fern plant 3d model.glb') is kept as is.
- Portions: the clump is cut into 4 fan-shaped sectors around its rhizome (by triangle centroid angle). Each portion is
  re-based so its piece of rhizome sits at the origin (y up), with 'out' = the direction its leaves fan toward.
- Attachments: on each driftwood piece (same scaling as the aquarium: centred, root on y=0, height_cm) pick upward- and
  front-facing surface points 8-30 cm high, spread apart, and store them in the layout (wood-local coordinates).
Writes aquarium/models/microsorum.json + microsorum-1024.jpg and layout/v4/layout.json (from v2 + ferns).
v3 had 3 portions per piece of wood; v4 doubles it to 6 (user: "ミクロソリウム　あと2倍増やしてください").
v5 turns the left driftwood front to back (rot_y 10 -> 190; user: "左側の流木 前後逆にしてください"), so its portions are
picked again on the side that now faces the front. Writes layout/v5/layout.json.
"""
import io, json, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from fish_analyze import load

GLB = ROOT / 'props/microsorum/fern-plant.glb'

def atlas(glb):
    raw = Path(glb).read_bytes(); jl = struct.unpack_from('<I', raw, 12)[0]; doc = json.loads(raw[20:20 + jl])
    binary = raw[28 + jl:]; v = doc['bufferViews'][doc['images'][0]['bufferView']]
    return Image.open(io.BytesIO(binary[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']])).convert('RGB')

def drop_fragments(p, tri, max_tris=80, near=0.25):
    """Cutting by sector slices some leaves in two; the cut-off tips would float in the water. Weld the mesh by position,
    find its connected parts, and drop small parts (< max_tris triangles) that come no closer than 'near' to the rhizome."""
    key = np.round(p / 0.004).astype(np.int64); _, wid = np.unique(key, axis=0, return_inverse=True); wid = wid.ravel()
    par = np.arange(wid.max() + 1)
    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    for t in tri:
        a = find(wid[t[0]]); par[find(wid[t[1]])] = a; par[find(wid[t[2]])] = a
    comp = np.array([find(wid[t[0]]) for t in tri])
    keep = np.ones(len(tri), bool)
    for cid in np.unique(comp):
        m = comp == cid; q = p[tri[m].ravel()]
        d = np.min(np.hypot(np.hypot(q[:, 0], q[:, 2]), np.maximum(q[:, 1], 0)))
        if m.sum() < max_tris and d > near: keep[m] = False
    return tri[keep]

def pieces(n_sectors=4, rot0=0.4):
    P, N, UV, I = load(GLB); I = I.reshape(-1, 3)
    rh = P[P[:, 1] < 0.2]; c = np.array([rh[:, 0].mean(), 0, rh[:, 2].mean()])
    C = P[I].mean(1)
    ang = (np.arctan2(C[:, 2] - c[2], C[:, 0] - c[0]) - rot0) % (2 * np.pi)
    sec = (ang / (2 * np.pi / n_sectors)).astype(int)
    out = []
    for s in range(n_sectors):
        tri = I[sec == s]; used = np.unique(tri); remap = -np.ones(len(P), int); remap[used] = np.arange(len(used))
        p = P[used].copy(); low = p[:, 1] < 0.2
        base = np.array([p[low, 0].mean(), p[low, 1].min() + 0.06, p[low, 2].mean()])
        p -= base
        tri = drop_fragments(p, remap[tri])                 # (indices now local to the piece)
        used2 = np.unique(tri); re2 = -np.ones(len(p), int); re2[used2] = np.arange(len(used2))
        p = p[used2]; nrm = N[used][used2]; uvs = UV[used][used2]; tri = re2[tri]
        leaf = p[p[:, 1] > 0.25]; d = leaf[:, [0, 2]].mean(0); d /= np.linalg.norm(d) + 1e-9
        out.append({'p': p.round(5).ravel().tolist(), 'n': nrm.round(3).ravel().tolist(), 'uv': uvs.astype(float).round(5).ravel().tolist(),
                    'i': tri.ravel().tolist(), 'h': round(float(p[:, 1].max()), 4), 'out': d.round(3).tolist()})
    return out

def wood_points(js, height_cm, rot_deg, seed, count=6, gap=0.075, glass_side=0):
    d = json.loads(Path(js).read_text()); P = np.array(d['p']).reshape(-1, 3); N = np.array(d['n']).reshape(-1, 3)
    lo, hi = P.min(0), P.max(0); s = height_cm / 100 / (hi[1] - lo[1])
    P = (P - [(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2]) * s
    a = np.radians(rot_deg); wz = -np.sin(a) * N[:, 0] + np.cos(a) * N[:, 2]       # world z of the normal (front = +z)
    ok = (P[:, 1] > 0.06) & (P[:, 1] < 0.32) & (N[:, 1] > 0.3) & (wz > -0.25)
    if glass_side:      # keep the clumps off the side toward the end glass (-1 left, +1 right), so their leaves don't overhang it
        px = np.cos(a) * P[:, 0] + np.sin(a) * P[:, 2]; wx = np.cos(a) * N[:, 0] + np.sin(a) * N[:, 2]
        ok &= (glass_side * px < 0.06) & (glass_side * wx < 0.35)
    idx = np.where(ok)[0]; rng = np.random.default_rng(seed); rng.shuffle(idx)
    # prefer points with more wood around them (crotches, thick parts): count neighbours within 3 cm
    dens = np.array([(np.linalg.norm(P - P[k], axis=1) < 0.03).sum() for k in idx])
    idx = idx[np.argsort(-dens, kind='stable')]
    chosen = []
    for k in idx:
        if all(np.linalg.norm(P[k] - P[j]) > gap for j in chosen):
            chosen.append(k)
        if len(chosen) == count: break
    return [(P[k], N[k] / np.linalg.norm(N[k])) for k in chosen]

def main():
    out = ROOT / 'aquarium/models'
    ps = pieces()
    (out / 'microsorum.json').write_text(json.dumps({'source': 'props/microsorum/fern-plant.glb (Tripo, user-provided)', 'pieces': ps}, separators=(',', ':')))
    atlas(GLB).resize((1024, 1024), Image.LANCZOS).save(out / 'microsorum-1024.jpg', quality=84)
    L = json.load(open(ROOT / 'layout/v2/layout.json', encoding='utf8'))
    L['version'] = 5
    TURN = {'wood-left': 190}                       # v5: left wood front to back
    for o in L['objects']:
        if o['id'] in TURN:
            o['rot_y_deg'] = TURN[o['id']]
            # turned round, its long roots now reach further back and to the left: as close to the old spot as the glass allows
            o['pos'] = [-53.5, 0, -3.5]
    L['based_on'] = ('layout v4 (v3 wood approved: "流木の配置はOK"; ferns doubled: "ミクロソリウム　あと2倍増やしてください") '
                     'with the left driftwood turned front to back (user: "左側の流木 前後逆にしてください")')
    rng = np.random.default_rng(7)
    for o, seed in zip(L['objects'], (3, 5)):
        pts = wood_points(out / f"{Path(o['model']).stem}.json", o['height_cm'], o['rot_y_deg'], seed,
                          glass_side=-1 if o['id'] in TURN else 0)
        o['epiphytes'] = []
        for k, (p, n) in enumerate(pts):
            o['epiphytes'].append({'plant': 'microsorum', 'piece': int((k + seed) % len(ps)), 'at': p.round(4).tolist(), 'normal': n.round(3).tolist(),
                                   'yaw_deg': int(rng.integers(0, 360)), 'height_cm': round(float(rng.uniform(11, 17)), 1)})
    L['plants'] = {'microsorum': {'name_ja': 'ミクロソリウム（ウィンデロフ型）', 'scientific_name': 'Microsorum pteropus',
                                  'model': 'props/microsorum/fern-plant.glb', 'how': 'rhizome tied onto the wood, roots on the surface; leaves sway slowly'}}
    (ROOT / 'layout/v5').mkdir(parents=True, exist_ok=True)
    (ROOT / 'layout/v5/layout.json').write_text(json.dumps(L, ensure_ascii=False, indent=1), encoding='utf8')
    for o in L['objects']:
        print(o['id'], [(e['piece'], e['at'], e['normal']) for e in o['epiphytes']])
    print('pieces', [(len(p['i']) // 3, p['h'], p['out']) for p in ps])

if __name__ == '__main__':
    main()
