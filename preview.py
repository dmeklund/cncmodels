"""Renders a shaded preview of the relief so the carving can be eyeballed
before committing to a full-resolution build or to actual stock."""

import numpy as np
from PIL import Image

import frame_config as cfg
from build_frame import _make_grid, _solid_mask, _top_surface
from layout import build_relief


def render(path="preview.png", pitch=0.008, light=(-0.55, 0.62, 0.56)):
    cfg.SAMPLE_PITCH = pitch
    _, _, X, Y = _make_grid()
    solid = _solid_mask(X, Y)
    _, band = build_relief(X, Y)
    Z = _top_surface(X, Y, band)

    # Surface normals from the height gradient, then simple Lambert shading.
    gy, gx = np.gradient(Z, cfg.SAMPLE_PITCH, cfg.SAMPLE_PITCH)
    nx, ny, nz = -gx, -gy, np.ones_like(Z)
    norm = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx, ny, nz = nx / norm, ny / norm, nz / norm

    lx, ly, lz = light
    llen = np.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / llen, ly / llen, lz / llen

    lam = np.clip(nx * lx + ny * ly + nz * lz, 0.0, 1.0)
    shade = 0.26 + 0.74 * lam

    # Depth cue so recessed areas read darker, like shadowed wood.
    depth = (Z - Z[solid].min()) / max(np.ptp(Z[solid]), 1e-9)
    shade *= 0.62 + 0.38 * depth

    # Warm wood tone.
    rgb = np.stack([shade * 0.86, shade * 0.63, shade * 0.37], axis=-1)
    rgb[~solid] = 0.10                       # background for the hole

    img = (np.clip(rgb, 0, 1) * 255).astype(np.uint8)
    # Grid is indexed [x, y]; transpose to image row-major and flip Y up.
    img = np.transpose(img, (1, 0, 2))[::-1]
    Image.fromarray(img).save(path)
    print(f"Wrote {path}  ({img.shape[1]}x{img.shape[0]})")


if __name__ == "__main__":
    render()
