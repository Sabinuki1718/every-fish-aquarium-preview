"""Read the user's Tripo GLB, re-axis it (head -X, back +Y, length 1 = -0.5..0.5) and measure per-vertex
thickness through the mesh (ray along -normal) to find the thin fin sheets. Writes an analysis .npz."""
import sys, json, struct, io
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
SK = ROOT.parents[1] / '.agents/skills'
sys.path.insert(0, str(SK / 'publish-aquarium-web/scripts'))

def load(glb):
    raw = Path(glb).read_bytes(); jl = struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:20 + jl]); binary = raw[28 + jl + 0:]
    binary = raw[20 + jl + 8:]
    def arr(i):
        a = doc['accessors'][i]; v = doc['bufferViews'][a['bufferView']]
        dt = {5126: '<f4', 5125: '<u4', 5123: '<u2'}[a['componentType']]; n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']]
        x = np.frombuffer(binary, dtype=dt, count=a['count'] * n, offset=v.get('byteOffset', 0) + a.get('byteOffset', 0))
        return x.reshape(-1, n) if n > 1 else x
    pr = doc['meshes'][0]['primitives'][0]
    return arr(pr['attributes']['POSITION']).astype(np.float64), arr(pr['attributes']['NORMAL']).astype(np.float64), arr(pr['attributes']['TEXCOORD_0']), arr(pr['indices']).astype(np.int64)

def reaxis(P):
    # model: head +Y (0..1), back +Z, side X  ->  head -X, back +Y, side Z (right-handed: Z' = -x)
    return np.stack([0.5 - P[:, 1], P[:, 2], -P[:, 0]], 1)

def thickness(P, N, I):
    A, B, C = P[I[:, 0]], P[I[:, 1]], P[I[:, 2]]; e1 = B - A; e2 = C - A
    out = np.full(len(P), 9.0)
    for s in range(0, len(P), 256):
        o = P[s:s + 256] - N[s:s + 256] * 1e-5; d = -N[s:s + 256]
        h = np.cross(d[:, None, :], e2[None]); a = (e1[None] * h).sum(-1)
        f = 1 / np.where(np.abs(a) < 1e-12, 1e-12, a); sv = o[:, None, :] - A[None]
        u = f * (sv * h).sum(-1); q = np.cross(sv, e1[None]); v = f * (d[:, None, :] * q).sum(-1)
        t = f * (e2[None] * q).sum(-1)
        ok = (np.abs(a) > 1e-12) & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 2e-5)
        t = np.where(ok, t, 9.0); out[s:s + 256] = t.min(1)
    return out

if __name__ == '__main__':
    P, N, UV, I = load(sys.argv[1]); I = I.reshape(-1, 3)
    P2, N2 = reaxis(P), reaxis(N) * [1, 1, 1]
    N2 = np.stack([-N[:, 1], N[:, 2], -N[:, 0]], 1)
    T = thickness(P2, N2, I)
    np.savez(sys.argv[2], P=P2, N=N2, UV=UV, I=I, T=T)
    print('verts', len(P2), 'bounds', P2.min(0).round(4), P2.max(0).round(4))
    print('thickness pct', np.percentile(np.minimum(T, 1), [5, 10, 20, 30, 50, 70]).round(4))
