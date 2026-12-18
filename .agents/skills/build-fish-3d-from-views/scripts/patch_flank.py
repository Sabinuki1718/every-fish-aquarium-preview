"""Blend only authorized pixels from a registered, clean reference into a body atlas source."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps


def patch_flank(side, clean, blend_mask, clean_body, anchors=None, max_error=2.0):
    """Return a new RGBA image without modifying geometry, source files or body alpha.

    blend_mask: L, in side coordinates; 0 keeps the original, 255 replaces its RGB.
    clean_body: L, valid body region in clean-image coordinates, excluding fins/background.
    anchors: optional rows [side_x, side_y, clean_x, clean_y], all 0-based pixel centers.
    Without anchors, the two inputs must already have the same dimensions and registration.
    """
    if blend_mask.mode != 'L' or blend_mask.size != side.size:
        raise ValueError('blend mask must be an L image at original side dimensions')
    if clean_body.mode != 'L' or clean_body.size != clean.size:
        raise ValueError('clean body mask must be an L image at clean image dimensions')
    if not np.isfinite(max_error) or max_error < 0:
        raise ValueError('max_error must be finite and nonnegative')
    alpha = np.asarray(blend_mask)
    y, x = np.nonzero(alpha)
    if not len(x):
        raise ValueError('empty blend mask')
    src = np.array(side.convert('RGBA'))
    ref = np.asarray(clean.convert('RGBA'))
    if np.any(src[y, x, 3] != 255):
        raise ValueError('patch touches the original alpha edge; keep it inside the body')
    xy = np.column_stack((x, y)).astype(float)
    if anchors is not None:
        a = np.asarray(anchors, dtype=float)
        if a.ndim != 2 or a.shape[1] != 4 or len(a) < 3 or not np.isfinite(a).all():
            raise ValueError('need three or more finite, non-collinear anchor pairs')
        limits = np.array([*side.size, *clean.size]) - 1
        if (a < 0).any() or (a > limits).any():
            raise ValueError('anchors outside the corresponding image')
        a0 = a[:, :2].mean(axis=0)
        left = np.column_stack((a[:, :2] - a0, np.ones(len(a))))
        coef, _, rank, sing = np.linalg.lstsq(left, a[:, 2:], rcond=None)
        if rank != 3 or sing[-1] < 1e-6 * sing[0] or np.linalg.det(coef[:2]) <= 0:
            raise ValueError('unstable or mirrored registration; re-check anchors')
        if np.linalg.norm(left @ coef - a[:, 2:], axis=1).max() > max_error:
            raise ValueError('anchor residual too large; re-check the corresponding landmarks')
        xy = np.column_stack((xy - a0, np.ones(len(x)))) @ coef
    elif side.size != clean.size:
        raise ValueError('supply image-alignment anchors for different resolutions')
    uv = xy.copy()
    hi = np.array(clean.size) - 1
    if np.any(uv < -1e-7) or np.any(uv > hi + 1e-7):
        raise ValueError('registered patch extends outside clean image')
    uv = np.clip(uv, 0, hi)
    near = np.rint(uv)
    uv = np.where(abs(uv - near) < 1e-7, near, uv)
    lower = np.floor(uv).astype(int)
    upper = np.ceil(uv).astype(int)
    fx, fy = (uv - lower).T
    x0, y0 = lower.T
    x1, y1 = upper.T
    rgb = np.zeros((len(x), 3), float)
    mask = np.asarray(clean_body)
    for a, b, w in ((x0, y0, (1-fx)*(1-fy)), (x1, y0, fx*(1-fy)),
                    (x0, y1, (1-fx)*fy), (x1, y1, fx*fy)):
        if np.any((w > 0) & ((mask[b, a] != 255) | (ref[b, a, 3] != 255))):
            raise ValueError('registered patch samples background, a fin, or a transparent edge')
        rgb += ref[b, a, :3] * w[:, None]
    w = alpha[y, x, None].astype(float) / 255
    src[y, x, :3] = np.rint(src[y, x, :3]*(1-w) + rgb*w).astype(np.uint8)
    return Image.fromarray(src)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('side', 'clean', 'blend_mask', 'clean_body', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--anchors', type=Path, help='optional JSON array of coordinate pairs')
    args = parser.parse_args()
    if args.output.suffix.lower() != '.png':
        parser.error('output must be PNG to preserve pixels outside the patch')
    try:
        anchors = json.loads(args.anchors.read_text(encoding='utf-8')) if args.anchors else None
        with (Image.open(args.side) as side, Image.open(args.clean) as clean,
              Image.open(args.blend_mask) as blend, Image.open(args.clean_body) as body):
            out = patch_flank(ImageOps.exif_transpose(side), ImageOps.exif_transpose(clean),
                              blend, body, anchors)
        with args.output.open('xb') as stream:
            out.save(stream, format='PNG')
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
