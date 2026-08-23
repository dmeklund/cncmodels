"""The eight-panel design: one scene per zone, separated by divider beads.

Each zone is carved independently. Rather than evaluating every scene over the
whole frame grid, the grid is sliced to the zone's own rectangle first - the
panels touch nothing outside themselves, so there is no reason to pay for it,
and the slicing is what keeps a 100-samples-per-inch build tractable.
"""

import numpy as np

import frame_config as cfg
import motifs
import scenes
import zones
from canvas import Canvas, _span

# Which scene goes where. Edge scenes are handed their usable half-extents;
# the corner symbols are all drawn for the same square, so they take none.
EDGE_SCENES = {
    "top": scenes.bridge,
    "bottom": scenes.landscape_h,
    "left": scenes.train_plan,
    "right": scenes.landscape_v,
}


def _corner_crossbuck(c):
    scenes.crossing_sign(c)


def _corner_water_tower(c):
    scenes.water_tower(c, scale=0.92)


def _corner_lantern(c):
    scenes.brakeman_lantern(c)


def _corner_semaphore(c):
    scenes.semaphore_signal(c)


CORNER_SCENES = {
    "corner TL": _corner_crossbuck,
    "corner TR": _corner_water_tower,
    "corner BL": _corner_lantern,
    "corner BR": _corner_semaphore,
}


def _zone_slice(X, Y, zone):
    """Index slices covering the zone's rectangle in the frame grid."""
    si = _span(X[:, 0], zone.x0, zone.x1)
    sj = _span(Y[0, :], zone.y0, zone.y1)
    if si is None or sj is None:
        return None
    return (si, sj)


def zone_canvas(X, Y, zone):
    """Draw one zone's scene. Returns (slice, canvas, keep-mask), unclipped.

    Handing back the raw canvas as well as the mask is what lets check_fit
    measure how much of a scene the zone boundary is eating.
    """
    sl = _zone_slice(X, Y, zone)
    if sl is None:
        return None, None, None

    Xs, Ys = X[sl], Y[sl]
    U, V = zone.local(Xs, Ys)
    c = Canvas(U, V)

    pad = zone.inner_pad()
    hu = zone.width / 2 - pad
    hv = zone.height / 2 - pad

    if zone.name in EDGE_SCENES:
        EDGE_SCENES[zone.name](c, hu, hv)
    else:
        CORNER_SCENES[zone.name](c)

    return sl, c, zone.mask(Xs, Ys, pad=pad)


def zone_height(X, Y, zone):
    """Relief for one zone, as a full-grid array (zero everywhere else)."""
    out = np.zeros_like(X)
    sl, c, keep = zone_canvas(X, Y, zone)
    if sl is None:
        return out
    # Clip to the zone's own rectangle so no scene bleeds across a divider.
    out[sl] = np.where(keep, c.H, 0.0)
    return out


def dividers(X, Y):
    """The raised beads separating the eight zones."""
    h = np.zeros_like(X)
    for p0, p1 in zones.divider_lines():
        h = np.maximum(h, motifs.rounded_bar(
            X, Y, p0, p1, cfg.DIVIDER_W, cfg.DIVIDER_H, flat_top=True))
    return h


def build_relief(X, Y):
    """Return (relief height above the floor, carveable band mask)."""
    band = zones.band_mask(X, Y)
    height = np.zeros_like(X)

    for zone in zones.ALL:
        height = np.maximum(height, zone_height(X, Y, zone))

    height = np.maximum(height, dividers(X, Y))
    return np.where(band, height, 0.0), band
