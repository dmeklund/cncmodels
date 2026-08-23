"""Renders a shaded preview of the relief so the carving can be eyeballed
before committing to a full-resolution build or to actual stock.

`--zone NAME` crops to a single panel, which is how the individual scenes get
iterated on without re-reading a 14-inch render each time.
"""

import argparse

import numpy as np
from PIL import Image

import frame_config as cfg
import zones
from build_frame import _make_grid, _solid_mask, _top_surface
from relief import build_relief


def shade(X, Y, Z, solid, light=(-0.55, 0.62, 0.56)):
    """Lambert shading from the height gradient, plus a depth darkening."""
    gy, gx = np.gradient(Z, cfg.SAMPLE_PITCH, cfg.SAMPLE_PITCH)
    nx, ny, nz = -gx, -gy, np.ones_like(Z)
    norm = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx, ny, nz = nx / norm, ny / norm, nz / norm

    lx, ly, lz = light
    llen = np.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / llen, ly / llen, lz / llen

    lam = np.clip(nx * lx + ny * ly + nz * lz, 0.0, 1.0)
    sh = 0.26 + 0.74 * lam

    # Depth cue so recessed areas read darker, like shadowed wood.
    depth = (Z - Z[solid].min()) / max(np.ptp(Z[solid]), 1e-9)
    sh *= 0.62 + 0.38 * depth

    rgb = np.stack([sh * 0.86, sh * 0.63, sh * 0.37], axis=-1)
    rgb[~solid] = 0.10                       # background for the hole
    return rgb


def render(path="preview.png", pitch=0.008, zone=None):
    cfg.SAMPLE_PITCH = pitch
    xs, ys, X, Y = _make_grid()
    solid = _solid_mask(X, Y)
    _, band = build_relief(X, Y)
    Z = _top_surface(X, Y, band)

    rgb = shade(X, Y, Z, solid)

    if zone is not None:
        z = _find_zone(zone)
        pad = 0.08
        si = np.nonzero((xs >= z.x0 - pad) & (xs <= z.x1 + pad))[0]
        sj = np.nonzero((ys >= z.y0 - pad) & (ys <= z.y1 + pad))[0]
        rgb = rgb[si[0]:si[-1] + 1, sj[0]:sj[-1] + 1]

    img = (np.clip(rgb, 0, 1) * 255).astype(np.uint8)
    # Grid is indexed [x, y]; transpose to image row-major and flip Y up.
    img = np.transpose(img, (1, 0, 2))[::-1]
    Image.fromarray(img).save(path)
    print(f"Wrote {path}  ({img.shape[1]}x{img.shape[0]})")


def _find_zone(name):
    key = name.strip().lower()
    for z in zones.ALL:
        if z.name.lower() == key or z.name.lower().split()[-1] == key:
            return z
    known = ", ".join(z.name for z in zones.ALL)
    raise SystemExit(f"unknown zone {name!r}; expected one of: {known}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="preview.png")
    ap.add_argument("--pitch", type=float, default=0.008)
    ap.add_argument("--zone", default=None,
                    help="crop to one panel: top/bottom/left/right/tl/tr/bl/br")
    args = ap.parse_args()
    render(args.out, args.pitch, args.zone)


if __name__ == "__main__":
    main()
