"""Cut the mouth open along the gape and add a mouth cavity, so the lower jaw can drop without stretching skin.

The gape was measured on this model (raycast on close-up renders, head -X / back +Y, length 1): the crease between
the lower-jaw plate and the upper jaw runs from the front corner of the lips (y about 0.047, just above the barbel
roots) down and back to the jaw joint (-0.368, -0.040), shallow at the front and steeper toward the joint
(reference: the user's side view, where the pink gape line runs the same way).

- Triangles crossing the gape (in front of the joint) are split along it; the cut points get two copies, one for the
  upper head (jaw 0) and one for the lower jaw (jaw 1). Barbels (part 6) belong to the jaw.
- Behind the joint nothing is cut: the throat skin there only stretches a little, as the jaw turns about the joint.
- Mouth cavity (part 7): from each cut point a wall runs inward to the midline a little further back along the gape,
  upper wall from the upper lip, lower wall from the lower lip; the inner line turns half as far as the jaw.
  w is 0 at the lips and 1 at the inner line (the page shades it from pale pink to dark).
  When the mouth is shut, the cavity lies inside the head on the cut surface and is not seen.
"""
import numpy as np

XJ = -0.368                      # jaw joint x (the joint is at (XJ, -0.040))
GX = np.array([-0.70, -0.455, -0.448, -0.439, -0.431, -0.423, -0.418, -0.410, -0.402, -0.394, -0.387, -0.380, -0.375, -0.370, -0.368])
GY = np.array([0.0475, 0.0475, 0.043, 0.039, 0.034, 0.029, 0.025, 0.016, 0.010, -0.001, -0.009, -0.017, -0.025, -0.033, -0.039])
DEPTH = 0.03                     # how far back along the gape the cavity's inner line lies


def gape_y(x):
    return np.interp(x, GX, GY)


def cut_mouth(P, N, UV, I, w, part):
    P = P.astype(float); N = N.astype(float); UV = UV.astype(float); w = w.astype(float); part = part.astype(int)
    f = gape_y(P[:, 0]) - P[:, 1]                       # > 0 below the gape (lower jaw side)
    body = part == 0
    jaw = np.where(part == 6, 1.0, np.where(body & (P[:, 0] < XJ) & (f > 0), 1.0, 0.0))
    # the skin ring round each barbel root (and any stray vertex in a barbel triangle) goes with the jaw;
    # for the split, count it as just below the gape so the cut passes right above it
    # (the mesh repeats vertices along texture seams: decide per position, so both copies go the same way)
    _, gid = np.unique(np.round(P / 1e-5).astype(np.int64), axis=0, return_inverse=True); gid = gid.ravel()
    ring = np.zeros(len(P), bool)
    for tri in I:
        if (part[tri] == 6).any(): ring[tri] = True
    ring_g = np.zeros(gid.max() + 1, bool); ring_g[gid[ring]] = True
    ring = ring_g[gid] & body & (jaw == 0)
    jaw[ring] = 1.0; f[ring] = 1e-4
    newP, newN, newUV, newW, newPart, newJaw = [], [], [], [], [], []
    n0 = len(P)

    def add(p, n, uv, ww, pt, j):
        newP.append(p); newN.append(n); newUV.append(uv); newW.append(ww); newPart.append(pt); newJaw.append(j)
        return n0 + len(newP) - 1

    cache = {}                                          # (a, b) -> (pos, normal, head copy, jaw copy)
    def cross(a, b):
        k = (min(a, b), max(a, b))
        if k not in cache:
            t = f[a] / (f[a] - f[b])
            p = P[a] + t * (P[b] - P[a]); n = N[a] + t * (N[b] - N[a]); n /= np.linalg.norm(n) + 1e-9
            uv = UV[a] + t * (UV[b] - UV[a]); ww = w[a] + t * (w[b] - w[a])
            cache[k] = (p, n, add(p, n, uv, ww, 0, 0.0), add(p, n, uv, ww, 0, 1.0))
        return cache[k]

    tris, segs = [], []
    for tri in I:
        J = jaw[tri]
        # split only where the sides really follow the gape (behind the joint the jaw flag ends at x = XJ instead)
        if J.min() == J.max() or not np.all(body[tri]) or np.any((J > 0) != (f[tri] > 0)):
            tris.append(tri); continue
        # the lone vertex (on its own side of the gape) first, keeping the winding
        for r in range(3):
            a, b, c = tri[r], tri[(r + 1) % 3], tri[(r + 2) % 3]
            if J[r] != J[(r + 1) % 3] and J[r] != J[(r + 2) % 3]:
                break
        side = jaw[a]
        pab, pac = cross(a, b), cross(a, c)
        own, other = (3 if side else 2), (2 if side else 3)   # index of the copy on a's side / on b, c's side
        tris.append([a, pab[own], pac[own]])
        tris.append([pab[other], b, c]); tris.append([pab[other], c, pac[other]])
        segs.append(((min(a, b), max(a, b)), (min(a, c), max(a, c))))

    # cavity: lip copies (part 7, w 0) and one inner point per cut point (part 7, w 1, turns half way)
    lip, inner = {}, {}
    for k, (p, n, _, _) in cache.items():
        xi = min(p[0] + DEPTH, XJ - 0.004)
        q = np.array([xi, gape_y(xi), 0.0])
        nin = np.array([0.0, 1.0, 0.0])
        lip[k] = (add(p, n, [0.0, 0.0], 0.0, 7, 0.0), add(p, n, [0.0, 0.0], 0.0, 7, 1.0))
        inner[k] = add(q, nin, [0.0, 0.0], 1.0, 7, 0.5)
    for ka, kb in segs:
        (ah, aj), (bh, bj), ai, bi = lip[ka], lip[kb], inner[ka], inner[kb]
        tris += [[ah, bh, bi], [ah, bi, ai], [ai, bi, bj], [ai, bj, aj]]

    P2 = np.vstack([P, np.array(newP)]); N2 = np.vstack([N, np.array(newN)]); UV2 = np.vstack([UV, np.array(newUV)])
    w2 = np.concatenate([w, newW]); part2 = np.concatenate([part, newPart]).astype(int); jaw2 = np.concatenate([jaw, newJaw])
    stats = {'cut_points': len(cache), 'split_triangles': len(segs), 'cavity_triangles': 4 * len(segs),
             'jaw_vertices': int((jaw2 == 1).sum())}
    return P2, N2, UV2, np.array(tris, dtype=np.int64), w2, part2, jaw2, stats
