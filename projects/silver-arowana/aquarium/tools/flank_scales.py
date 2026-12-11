"""Flank scales from the approved side view (species/.../views/side.jpg) onto the fish atlas.

The user found the scales on parts of the flank disordered in Tripo's texture (2026-12-10) and asked for them to be
corrected with the side view. Each atlas texel of the body is traced back to its point on the model (through the
GLB's own UVs), that point is projected onto the side view (registration fitted to the model's side silhouette, the
right side uses the same view mirrored), and the scale pattern found there replaces the texel's own. Only the
scale-sized detail comes from the side view: the broad colour and shading stay the atlas's own (each side's atlas
colours are gathered in the side-view frame and blurred by about a scale), so the fish keeps its colour and the
seams to the head, back and belly do not show. The texture is changed only where the surface faces sideways, behind
the gill cover and in front of the caudal fin; under the pectoral and pelvic fins in the side view the scale rows
are continued from the rows above them (copied by a shift that lines up with the rows around the fin, chosen
along the fin and kept smooth so the rows bend instead of breaking). The GLB itself is not changed.
usage: from flank_scales import correct; atlas = correct(atlas, P, N, UV, T, part)   (P, N in the re-axised frame)
       python flank_scales.py  -> writes a before/after sheet next to the atlas (checks only)
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
SIDE = ROOT / 'species/osteoglossum-bicirrhosum/views/side.jpg'
# side view pixel = (cx, cy) + s * R(th) (x, k*y): fitted to the model's side silhouette (overlap 95.9 %)
REG = dict(s=1180.0, k=0.925, cx=687.0, cy=397.125, th=0.0025)
PECTORAL = [(335, 424), (380, 427), (450, 429), (520, 431), (590, 438), (590, 454), (500, 457), (440, 466), (400, 477), (360, 474), (330, 462)]
PELVIC = [(516, 468), (574, 468), (580, 499), (514, 501)]
# the lateral line's pores in the side view (px): kept where they are, but not copied under the fins
LATERAL = [(380, 318), (420, 332), (460, 348), (500, 361), (540, 372), (580, 382), (620, 385), (660, 386), (700, 388), (740, 387), (820, 382), (900, 376), (940, 373), (1000, 370)]
SIGMA = 28.0              # px in the side view: about one scale, the split between broad colour and scale detail


def side_px(x, y):
    s, k, cx, cy, th = (REG[n] for n in ('s', 'k', 'cx', 'cy', 'th'))
    c, sn = np.cos(th), np.sin(th)
    return cx + s * (c * x - sn * y), cy - s * k * (sn * x + c * y)


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def blur(a, sigma):
    """Separable Gaussian blur of an (H, W[, C]) float array, edges by reflection."""
    r = int(3 * sigma); k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2); k /= k.sum()
    out = a.astype(np.float64)
    for ax in (0, 1):
        pad = [(0, 0)] * out.ndim; pad[ax] = (r, r)
        p = np.pad(out, pad, mode='reflect')
        out = np.apply_along_axis(lambda v: np.convolve(v, k, mode='valid'), ax, p)
    return out


def fill_hole(det, fish, hole, src=None, half=16, step=8, guide=14):
    """Fill the scale detail under a fin (hole) from the rows above it. Each column is copied from above by a shift
    (dx, dy) that lines the copied pattern up with the detail just above the hole and just below it. The scale
    lattice drifts along the flank, so the shift is chosen per window of columns, kept smooth from window to window
    (a shortest path over the windows) and interpolated per column, so the copy bends with the rows instead of
    breaking into blocks. src: what is copied (default det)."""
    src = det if src is None else src
    H, W = hole.shape; cols = np.nonzero(hole.any(0))[0]; x0, x1 = cols.min(), cols.max() + 1
    known = fish & ~hole
    top = np.array([np.nonzero(hole[:, c])[0].min() if hole[:, c].any() else -1 for c in range(W)])
    bot = np.array([np.nonzero(hole[:, c])[0].max() if hole[:, c].any() else -1 for c in range(W)])
    hgt = int((bot - top)[x0:x1].max()) + 1
    DY = np.arange(hgt + 2, hgt + 48); DX = np.arange(-26, 27)
    centres = list(range(x0, x1, step)) + [x1 - 1]; cost = []
    for cc in centres:
        gy, gx, gw = [], [], []
        for c in range(max(cc - half, x0), min(cc + half, x1)):
            if top[c] < 0: continue
            for y in range(top[c] - guide, top[c]):
                if known[y, c]: gy.append(y); gx.append(c); gw.append(1.0)
            for y in range(bot[c] + 1, min(bot[c] + 1 + guide // 2, H)):
                if known[y, c]: gy.append(y); gx.append(c); gw.append(0.5)
        gy, gx, gw = map(np.array, (gy, gx, gw))
        E = np.full((len(DY), len(DX)), 1e9)
        for i, dy in enumerate(DY):
            for j, dx in enumerate(DX):
                sy, sx = gy - dy, gx - dx
                if sy.min() < 0 or sx.min() < 0 or sx.max() >= W: continue
                ok = known[sy, sx]
                if ok.mean() < 0.9: continue
                E[i, j] = float((gw[ok, None] * (det[gy[ok], gx[ok]] - src[sy[ok], sx[ok]]) ** 2).sum() / gw[ok].sum())
        cost.append(E)
    # shortest path over the windows: the shift may move by at most 2 px per window, with a small cost for moving
    acc = cost[0].copy(); back = []
    for E in cost[1:]:
        best = np.full_like(acc, np.inf); arg = np.zeros(acc.shape + (2,), int)
        for di in range(-2, 3):
            for dj in range(-2, 3):
                sh = np.full_like(acc, np.inf)
                sh[max(di, 0):acc.shape[0] + min(di, 0), max(dj, 0):acc.shape[1] + min(dj, 0)] = \
                    acc[max(-di, 0):acc.shape[0] + min(-di, 0), max(-dj, 0):acc.shape[1] + min(-dj, 0)]
                sh = sh + 4.0 * (di * di + dj * dj)
                m = sh < best; best[m] = sh[m]; arg[m] = (di, dj)
        back.append(arg); acc = best + E
    i, j = np.unravel_index(np.argmin(acc), acc.shape); path = [(i, j)]
    for arg in reversed(back):
        di, dj = arg[i, j]; i, j = i - di, j - dj; path.append((i, j))
    path = path[::-1]
    sdy = np.interp(np.arange(W), centres, [DY[i] for i, _ in path]); sdx = np.interp(np.arange(W), centres, [DX[j] for _, j in path])
    # copy (bilinear), inside the hole alone and fading into the detail around it over 4 px
    d = np.zeros((H, W)); d[hole] = 1
    for _ in range(4):
        d = np.maximum(d, 0.8 * np.maximum.reduce([np.roll(d, 1, 0), np.roll(d, -1, 0), np.roll(d, 1, 1), np.roll(d, -1, 1)]))
    d *= (fish | hole)
    ys, xs = np.nonzero(d > 0)
    out = det.copy(); a = d[ys, xs][:, None]
    out[ys, xs] = det[ys, xs] * (1 - a) + sample(src, xs - sdx[xs], ys - sdy[xs]) * a
    return out, [(int(c), int(DX[j]), int(DY[i])) for c, (i, j) in zip(centres, path)]


def side_detail():
    """The side view's scale detail (the view minus its blur over about a scale, taken inside the fish only) with the
    pectoral and pelvic fins replaced by the scale rows around them, and the mask of the fish."""
    im = np.asarray(Image.open(SIDE).convert('RGB')).astype(np.float64)
    fish = np.linalg.norm(255 - im, axis=2) > 28
    masks = []
    for poly in (PECTORAL, PELVIC):
        m = Image.new('L', (im.shape[1], im.shape[0]), 0); ImageDraw.Draw(m).polygon(poly, fill=255); masks.append(np.asarray(m) > 127)
    fins = masks[0] | masks[1]; valid = (fish & ~fins).astype(np.float64)
    lp = blur(im * valid[..., None], SIGMA) / np.maximum(blur(valid, SIGMA), 1e-6)[..., None]
    det = (im - lp) * valid[..., None]
    # what may be copied under the fins: the detail with the lateral line's pores smoothed away (one lateral line only)
    L = im @ [0.3, 0.59, 0.11]; hp = L - blur(L, 4)
    ll = np.interp(np.arange(im.shape[1]), *zip(*LATERAL)); yy = np.arange(im.shape[0])[:, None]
    pore = (np.abs(yy - ll[None, :]) < 11) & (hp > 10)
    for _ in range(2): pore = pore | np.roll(pore, 1, 0) | np.roll(pore, -1, 0) | np.roll(pore, 1, 1) | np.roll(pore, -1, 1)
    keep = (valid * ~pore)[..., None]
    src = np.where(pore[..., None], blur(det * keep, 4) / np.maximum(blur(keep[..., 0], 4), 1e-6)[..., None], det)
    seen = fish & ~fins
    for m in masks:
        det, _ = fill_hole(det, seen, m, src); src = np.where(m[..., None], det, src); seen = seen | m
    return det, fish | fins, lp


def rasterize(UV, T, size):
    """Per texel (texel centres): the triangle covering it and its barycentric weights (-1 where none)."""
    tri = np.full((size, size), -1, np.int32); bar = np.zeros((size, size, 2), np.float32)
    U = UV[:, 0] * size - 0.5; V = UV[:, 1] * size - 0.5
    for t, (a, b, c) in enumerate(T):
        xa, xb, xc, ya, yb, yc = U[a], U[b], U[c], V[a], V[b], V[c]
        x0, x1 = max(int(np.floor(min(xa, xb, xc))), 0), min(int(np.ceil(max(xa, xb, xc))), size - 1)
        y0, y1 = max(int(np.floor(min(ya, yb, yc))), 0), min(int(np.ceil(max(ya, yb, yc))), size - 1)
        if x1 < x0 or y1 < y0: continue
        det = (yb - yc) * (xa - xc) + (xc - xb) * (ya - yc)
        if abs(det) < 1e-12: continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        l1 = ((yb - yc) * (gx - xc) + (xc - xb) * (gy - yc)) / det
        l2 = ((yc - ya) * (gx - xc) + (xa - xc) * (gy - yc)) / det
        inside = (l1 >= -1e-4) & (l2 >= -1e-4) & (l1 + l2 <= 1 + 1e-4)
        tri[gy[inside], gx[inside]] = t; bar[gy[inside], gx[inside]] = np.c_[l1[inside], l2[inside]]
    return tri, bar


def sample(img, u, v):
    """Bilinear sample of an (H, W, C) array at float pixel coordinates."""
    H, W = img.shape[:2]; u = np.clip(u, 0, W - 1.001); v = np.clip(v, 0, H - 1.001)
    x0 = np.floor(u).astype(int); y0 = np.floor(v).astype(int); fx = (u - x0)[:, None]; fy = (v - y0)[:, None]
    return (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy) + img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy)


def correct(atlas, P, N, UV, T, part, info=None):
    A = np.asarray(atlas.convert('RGB')).astype(np.float64); size = A.shape[0]
    tri, bar = rasterize(UV, T, size)
    yy, xx = np.nonzero(tri >= 0); t = tri[yy, xx]; l1 = bar[yy, xx, 0].astype(np.float64); l2 = bar[yy, xx, 1].astype(np.float64)
    l3 = 1 - l1 - l2; a, b, c = T[t, 0], T[t, 1], T[t, 2]
    Pt = P[a] * l1[:, None] + P[b] * l2[:, None] + P[c] * l3[:, None]
    Nt = N[a] * l1[:, None] + N[b] * l2[:, None] + N[c] * l3[:, None]; Nt /= np.linalg.norm(Nt, axis=1, keepdims=True) + 1e-12
    body = (part[a] == 0) & (part[b] == 0) & (part[c] == 0)
    # where the flank is: facing sideways, behind the gill cover (its rear edge x -0.25), in front of the caudal fin
    wgt = body * ss(0.3, 0.6, np.abs(Nt[:, 2])) * ss(-0.255, -0.215, Pt[:, 0]) * (1 - ss(0.38, 0.42, Pt[:, 0]))
    u, v = side_px(Pt[:, 0], Pt[:, 1])
    detail, fish, _ = side_detail(); H, W = fish.shape
    inside = (u >= 0) & (u < W - 1) & (v >= 0) & (v < H - 1)
    ui, vi = np.clip(u.round().astype(int), 0, W - 1), np.clip(v.round().astype(int), 0, H - 1)
    wgt *= inside * fish[vi, ui]
    old = A[yy, xx]; new = old.copy()
    for side in (1, -1):
        m = (np.sign(Pt[:, 2]) == side) & (wgt > 0)
        # this side's own atlas colours gathered in the side-view frame, blurred the same way
        acc = np.zeros((H, W, 3)); cnt = np.zeros((H, W)); f = (np.abs(Nt[:, 2]) > 0.3) & body & (np.sign(Pt[:, 2]) == side) & inside
        np.add.at(acc, (vi[f], ui[f]), old[f]); np.add.at(cnt, (vi[f], ui[f]), 1)
        base = blur(acc, SIGMA) / np.maximum(blur(cnt, SIGMA), 1e-6)[..., None]
        # how strong the scale detail is: as strong as the atlas's own on this side, so the contrast stays the same
        own = old[f] - sample(base, u[f], v[f]); ref = sample(detail, u[f], v[f])
        gain = float(np.clip(own.std() / max(ref.std(), 1e-6), 0.7, 1.6))
        new[m] = sample(base, u[m], v[m]) + gain * sample(detail, u[m], v[m])
        if info is not None: info[f'gain_{"L" if side > 0 else "R"}'] = round(gain, 3)
    w3 = wgt[:, None]; out = A.copy(); out[yy, xx] = old * (1 - w3) + np.clip(new, 0, 255) * w3
    # carry the change a few texels into the padding around the charts (bilinear and mipmap sampling reach there)
    delta = np.zeros_like(A); have = np.zeros(A.shape[:2], bool)
    delta[yy, xx] = out[yy, xx] - A[yy, xx]; have[yy, xx] = True
    for _ in range(6):
        s = np.zeros_like(A); n = np.zeros(A.shape[:2])
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            s += np.roll(np.roll(delta * have[..., None], dy, 0), dx, 1); n += np.roll(np.roll(have, dy, 0), dx, 1)
        grow = ~have & (n > 0); delta[grow] = s[grow] / n[grow][:, None]; have |= grow
    pad = tri < 0; out[pad] = A[pad] + delta[pad]
    if info is not None:
        info['texels_changed'] = int((wgt > 0.01).sum()); info['texels_full'] = int((wgt > 0.99).sum())
    return Image.fromarray(np.clip(out, 0, 255).round().astype(np.uint8))


if __name__ == '__main__':
    import sys, json
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from make_fish import GLB, atlas as glb_atlas
    from fish_analyze import load, reaxis, thickness
    from fin_regions import classify
    P0, N0, UV, I = load(GLB); T = I.reshape(-1, 3)
    P = reaxis(P0); N = np.stack([-N0[:, 1], N0[:, 2], -N0[:, 0]], 1)
    w, part = classify(P, thickness(P, N, T))
    info = {}; a = glb_atlas(GLB); b = correct(a, P, N, UV, T, part, info)
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('.')
    b.save(out / 'atlas-corrected.png'); print(json.dumps(info))
