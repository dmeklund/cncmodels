"""Composes the railroad motifs onto the frame's 2-inch face band."""

import numpy as np

import frame_config as cfg
import motifs

# Centerline of the face band: midway between the opening and the outer edge.
BAND_CX = (cfg.OPENING_W / 2 + cfg.OUTER_W / 2) / 2   # 5.0
BAND_CY = (cfg.OPENING_H / 2 + cfg.OUTER_H / 2) / 2   # 6.0

# The locomotive occupies the middle of the bottom rail. Ties are suppressed
# under it so the engine reads as sitting on the rails, not on top of clutter.
# Scale and Y are chosen to fit the engine's full height (cowcatcher bottom to
# smokestack cap) inside the band with a small pad, so nothing gets clipped.
LOCO_PAD = 0.12


def _measure_locomotive():
    """Find the engine's own bounding box in its local frame.

    Measuring beats hardcoding here: the loco is assembled from a few dozen
    overlapping primitives, so hand-written extents go stale the moment a
    detail moves and the engine silently starts getting clipped by the band.
    """
    xs = np.linspace(-3.0, 3.0, 1200)
    ys = np.linspace(-2.0, 2.0, 800)
    U, V = np.meshgrid(xs, ys, indexing="ij")
    h = motifs.locomotive(U, V, 0.0, 0.0, 1.0, +1.0)
    m = h > 1e-6
    return (float(U[m].min()), float(U[m].max()),
            float(V[m].min()), float(V[m].max()))


LOCO_U_LO, LOCO_U_HI, LOCO_V_LO, LOCO_V_HI = _measure_locomotive()

_BAND_LO = -cfg.OUTER_H / 2 + cfg.BORDER_MARGIN
_BAND_HI = -cfg.OPENING_H / 2 - cfg.BORDER_MARGIN

# Scale to fill the band height minus a pad, then center vertically. X is
# shifted too, since the local frame is not symmetric about u=0.
LOCO_SCALE = ((_BAND_HI - _BAND_LO) - 2 * LOCO_PAD) / (LOCO_V_HI - LOCO_V_LO)
LOCO_CY = ((_BAND_LO + _BAND_HI) / 2
           - (LOCO_V_LO + LOCO_V_HI) / 2 * LOCO_SCALE)
LOCO_CX = -(LOCO_U_LO + LOCO_U_HI) / 2 * LOCO_SCALE

# Tie suppression must cover the engine's full width plus a little clearance.
LOCO_HALF_SPAN = (LOCO_U_HI - LOCO_U_LO) / 2 * LOCO_SCALE + 0.18


def _face_band_mask(X, Y):
    """True where the carveable face band is: inside the outer edge, outside
    the photo opening, and inset by the flat lip margin on both boundaries."""
    m = cfg.BORDER_MARGIN
    outer = ((X > -cfg.OUTER_W / 2 + m) & (X < cfg.OUTER_W / 2 - m) &
             (Y > -cfg.OUTER_H / 2 + m) & (Y < cfg.OUTER_H / 2 - m))
    inner = ((X > -cfg.OPENING_W / 2 - m) & (X < cfg.OPENING_W / 2 + m) &
             (Y > -cfg.OPENING_H / 2 - m) & (Y < cfg.OPENING_H / 2 + m))
    return outer & ~inner


def _track_path():
    """Centerline for the track loop: a rectangle centered in the face band."""
    return [(-BAND_CX, -BAND_CY), (BAND_CX, -BAND_CY),
            (BAND_CX, BAND_CY), (-BAND_CX, BAND_CY)]


# Ties are also suppressed near the four corners so the crossbucks, lantern,
# and semaphore sit on clear ground instead of on a bed of timber. (The track
# itself already holds ties back from the miter; this is just motif spacing.)
CORNER_CLEAR = 0.60


def _skip_tie(pt):
    """Tie-suppression zones: under the engine, and inside the corner blocks."""
    x, y = float(pt[0]), float(pt[1])
    if y < -BAND_CY + 0.5 and abs(x) < LOCO_HALF_SPAN:
        return True
    near_x = abs(abs(x) - BAND_CX) < CORNER_CLEAR
    near_y = abs(abs(y) - BAND_CY) < CORNER_CLEAR
    return near_x and near_y


def build_relief(X, Y):
    """Return relief height (inches above the recessed floor) over the grid."""
    band = _face_band_mask(X, Y)
    height = np.zeros_like(X)

    # --- Track border around the whole frame, broken under the engine.
    height = np.maximum(height, motifs.track_band(
        X, Y, _track_path(), skip=_skip_tie))

    # --- Locomotive centered on the bottom rail, running left-to-right.
    height = np.maximum(height, motifs.locomotive(
        X, Y, cx=LOCO_CX, cy=LOCO_CY, scale=LOCO_SCALE, facing=+1.0))

    # --- Top corners: crossbucks, the most recognizable railroad sign.
    height = np.maximum(height, motifs.crossbuck(
        X, Y, -BAND_CX, BAND_CY, size=0.86, height=0.17))
    height = np.maximum(height, motifs.crossbuck(
        X, Y, BAND_CX, BAND_CY, size=0.86, height=0.17))

    # --- Bottom corners: a lantern and a semaphore flanking the locomotive.
    # Both are taller than they are wide, so they get a smaller scale than the
    # crossbucks to stay inside the band.
    height = np.maximum(height, motifs.lantern(
        X, Y, -BAND_CX, -BAND_CY, scale=1.15, height=0.17))
    height = np.maximum(height, motifs.semaphore(
        X, Y, BAND_CX, -BAND_CY, scale=1.15, height=0.17))

    # --- Spikes marking the side rails, clear of the corner motifs.
    for sx in (-BAND_CX, BAND_CX):
        for sy in (-2.6, 0.0, 2.6):
            height = np.maximum(height, motifs.railroad_spike(
                X, Y, sx, sy, length=0.60, height=0.16, angle=np.pi / 2))

    # Everything outside the band gets clipped flush to the floor; the flat
    # lips at the outer edge and the opening are left uncarved.
    return np.where(band, height, 0.0), band
