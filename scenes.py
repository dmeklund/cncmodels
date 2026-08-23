"""The eight panel scenes, drawn in zone-local (u, v) inches.

Each scene function receives a `Canvas` plus the half-extents of the usable
area, and draws with u along the panel's long axis and v across it, +v up as
the frame hangs. Heights come from the LAYER_* steps in frame_config so that
background, ground, structure, and highlights stay on consistent planes across
all eight panels - that shared depth grammar is what makes independent scenes
read as one carving.
"""

import numpy as np

import frame_config as cfg
import motifs
from canvas import annulus, bar, box, dot


def _smoothstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _call(p, t, u, v):
    """Size parameters may be constants or functions of (t, u, v)."""
    return p(t, u, v) if callable(p) else p


# ---------------------------------------------------------------------------
# Terrain and scenery
# ---------------------------------------------------------------------------

def terrain(c, u0, u1, v_floor, top_fn, height, soften=0.09, swell=0.0,
            swell_period=3.0, phase=0.0, bottom_fn=None):
    """Solid ground filling from `v_floor` up to the curve `top_fn(u)`.

    `soften` rounds the crest over that distance, and `swell` lets the whole
    mass breathe by a fraction of its height along u. Without the swell a
    filled region carves as a dead flat plateau - technically ground, but it
    reads as a slab rather than as land.

    `bottom_fn` cuts the mass off from below as well. That matters wherever
    something lower has to show through - a river in a gorge is otherwise
    buried under the ground plane that was only ever meant to be its banks,
    and max-composition gives no way to dig it back out.
    """
    probe = top_fn(np.linspace(u0, u1, 256))
    v_top = float(np.max(probe)) + soften + 0.02

    def fn(U, V):
        roll = 1.0 + swell * np.sin(2 * np.pi * U / swell_period + phase)
        h = height * roll * _smoothstep((top_fn(U) - V) / soften)
        if bottom_fn is not None:
            h = h * _smoothstep((V - bottom_fn(U)) / soften)
        return h

    c.add((u0, u1, v_floor, v_top), fn)


def hills(c, u0, u1, v_floor, peaks, height, soften=0.11):
    """A range of rounded mounds, drawn back to front.

    Each peak is filled as its own mass at a slightly different height rather
    than merged into one silhouette: the small steps where masses overlap are
    exactly what makes a range of hills read as receding in a flat relief.
    Peaks are given nearest-last so the front ones stand highest.
    """
    peaks = [(float(a), float(b), float(d)) for a, b, d in peaks]
    n = max(len(peaks) - 1, 1)

    for i, (cu, half_w, top_v) in enumerate(peaks):
        h = height * (0.74 + 0.26 * i / n)

        def top_fn(U, cu=cu, half_w=half_w, top_v=top_v):
            r = np.clip((U - cu) / half_w, -1.0, 1.0)
            return v_floor + (top_v - v_floor) * (1.0 - r * r)

        terrain(c, max(u0, cu - half_w - 0.1), min(u1, cu + half_w + 0.1),
                v_floor, top_fn, h, soften,
                swell=0.10, swell_period=2.2, phase=0.7 * i)


def conifer(c, base, size, height, axis=(0.0, 1.0)):
    """A pine: tapered canopy on a short trunk, pointing along `axis`."""
    ax = np.asarray(axis, dtype=float)
    ax = ax / max(float(np.hypot(*ax)), 1e-9)
    per = np.array([-ax[1], ax[0]])
    b = np.asarray(base, dtype=float)

    tip = b + ax * size
    trunk_top = b + ax * (size * 0.20)
    bar(c, tuple(b), tuple(trunk_top), size * 0.10, height * 0.70)

    lo, hi = size * 0.13, size
    half_w = size * 0.31

    def fn(U, V):
        du, dv = U - b[0], V - b[1]
        s = du * ax[0] + dv * ax[1]          # along the trunk
        r = np.abs(du * per[0] + dv * per[1])  # out from the axis
        t = np.clip((s - lo) / (hi - lo), 0.0, 1.0)
        w = np.maximum(half_w * (1.0 - t) ** 0.85, 1e-6)
        canopy = motifs._dome(r, w, height)
        return np.where((s >= lo) & (s <= hi), canopy, 0.0)

    pad = half_w + 0.03
    c.add((min(b[0], tip[0]) - pad, max(b[0], tip[0]) + pad,
           min(b[1], tip[1]) - pad, max(b[1], tip[1]) + pad), fn)


def telegraph_pole(c, base, size, height, axis=(0.0, 1.0)):
    """A line pole with two crossarms - cheap, and instantly reads railroad."""
    ax = np.asarray(axis, dtype=float)
    ax = ax / max(float(np.hypot(*ax)), 1e-9)
    per = np.array([-ax[1], ax[0]])
    b = np.asarray(base, dtype=float)

    top = b + ax * size
    bar(c, tuple(b), tuple(top), size * 0.10, height)
    for frac, arm in ((0.86, 0.30), (0.66, 0.22)):
        mid = b + ax * (size * frac)
        bar(c, tuple(mid - per * size * arm), tuple(mid + per * size * arm),
            size * 0.075, height * 0.92)


# ---------------------------------------------------------------------------
# Track laid along an arbitrary curve
# ---------------------------------------------------------------------------

def track_curve(c, pts, gauge=0.50, tie_len=0.78, tie_spacing=0.30,
                tie_w=0.10, rail_w=0.06, tie_h=None, rail_h=None,
                rail_step=0.10):
    """Rails and ties following an open centerline.

    Unlike `motifs.track_band`, every size may be a function of (t, u, v) -
    which is what buys the perspective in the landscape panels: gauge, tie
    length and tie spacing all shrink together as the track recedes, and that
    convergence is most of what sells depth in a flat relief.
    """
    tie_h = cfg.LAYER_MID if tie_h is None else tie_h
    rail_h = cfg.LAYER_FG if rail_h is None else rail_h

    pts = np.asarray(pts, dtype=float)
    steps = np.hypot(*np.diff(pts, axis=0).T)
    s = np.concatenate([[0.0], np.cumsum(steps)])
    total = float(s[-1])
    if total <= 0:
        return

    tan = np.gradient(pts, axis=0)
    tan /= np.maximum(np.hypot(tan[:, 0], tan[:, 1]), 1e-9)[:, None]
    nor = np.stack([-tan[:, 1], tan[:, 0]], axis=1)

    def at(d):
        """Centerline point and unit normal at arc length d."""
        p = np.array([np.interp(d, s, pts[:, 0]), np.interp(d, s, pts[:, 1])])
        n = np.array([np.interp(d, s, nor[:, 0]), np.interp(d, s, nor[:, 1])])
        return p, n / max(float(np.hypot(*n)), 1e-9)

    # --- Ties first; the rails ride over them.
    d = 0.0
    guard = 0
    while d <= total and guard < 4000:
        guard += 1
        p, n = at(d)
        t = d / total
        half = _call(tie_len, t, p[0], p[1]) * 0.5
        bar(c, tuple(p + n * half), tuple(p - n * half),
            _call(tie_w, t, p[0], p[1]), tie_h, flat_top=True)
        d += max(_call(tie_spacing, t, p[0], p[1]), 0.05)

    # --- Rails: resample fine enough that the curve stays smooth.
    n_seg = max(int(total / rail_step), 2)
    ds = np.linspace(0.0, total, n_seg + 1)
    for side in (+1.0, -1.0):
        pts_side, widths = [], []
        for d in ds:
            p, n = at(d)
            t = d / total
            g = _call(gauge, t, p[0], p[1])
            pts_side.append(p + n * side * g * 0.5)
            widths.append(_call(rail_w, t, p[0], p[1]))
        for i in range(n_seg):
            bar(c, tuple(pts_side[i]), tuple(pts_side[i + 1]),
                widths[i], rail_h)


# ---------------------------------------------------------------------------
# TOP panel: a timber trestle over a valley
# ---------------------------------------------------------------------------

def bridge(c, hu, hv):
    # The deck sits low enough that the ridge behind it clears the rail. A
    # bridge drawn higher leaves a dead band of empty sky the width of the
    # whole panel, which is the one thing this composition cannot carry.
    deck_v = 0.26          # underside of the deck stringer
    rail_v = 0.44
    water_v = -0.44        # the river surface, and where the bents' feet land

    def ground_top(U):
        # River in the middle, banks climbing to just under deck level.
        return water_v + 0.82 * _smoothstep((np.abs(U) - 1.20) / 3.10)

    # --- Distant ridge, drawn to show above the rail right across the panel.
    hills(c, -hu, hu, -hv, [(-1.1, 2.4, 0.62), (1.9, 2.6, 0.66),
                            (-4.1, 3.2, 0.74), (4.3, 3.2, 0.70)],
          cfg.LAYER_BG, soften=0.15)
    # Banks only: the ground stops at the waterline instead of continuing on
    # under the river as one solid mass. The cut has to ease in with the rise
    # of the bank - switch it on a threshold and the riverbed ends on a hard
    # vertical edge that reads as a crate sitting in the gorge.
    def bank_bottom(U):
        onto_bank = _smoothstep((ground_top(U) - water_v) / 0.30)
        return water_v + (-hv - 0.2 - water_v) * onto_bank

    terrain(c, -hu, hu, -hv, ground_top, cfg.LAYER_MID, soften=0.09,
            swell=0.09, swell_period=3.4, bottom_fn=bank_bottom)

    # --- The river itself: a plane below the banks, lower than the ground so
    #     it reads as water rather than as more valley floor. The shoreline
    #     fades out as the bank climbs, rather than ending on a ruled edge.
    def water(U, V):
        shore = _smoothstep((water_v + 0.20 - ground_top(U)) / 0.20)
        return (cfg.LAYER_BG * 0.55 * shore
                * _smoothstep((water_v - V) / 0.07))

    c.add((-hu, hu, -hv, water_v + 0.06), water)
    # Ripples as broken dashes rather than full-width lines: continuous bars
    # across the gorge read as planking, not as moving water.
    for vv, dashes in ((-0.55, ((-1.75, 0.70), (-0.72, 0.44), (0.42, 0.66))),
                       (-0.64, ((-1.22, 0.50), (0.05, 0.78))),
                       (-0.73, ((-1.58, 0.42), (-0.40, 0.72), (0.85, 0.38))),
                       (-0.80, ((-0.90, 0.60), (0.36, 0.44)))):
        for du, length in dashes:
            bar(c, (du, vv), (du + length, vv), 0.048, cfg.LAYER_BG * 1.35)

    # --- Trestle bents, tallest where the valley is deepest.
    us = np.arange(-4.32, 4.33, 0.96)
    bases = [float(ground_top(np.array([u]))[0]) for u in us]
    for u0, base in zip(us, bases):
        span = deck_v - base
        if span < 0.14:
            continue                      # on the bank: no bent needed here
        splay = 0.20 * span
        for off, foot in ((0.105, 0.105 + splay), (0.042, 0.042 + splay * 0.4)):
            for sgn in (+1.0, -1.0):
                bar(c, (u0 + sgn * foot, base), (u0 + sgn * off, deck_v),
                    0.070, cfg.LAYER_MID * 1.12)
        # Cap beam and a sway brace partway down.
        bar(c, (u0 - 0.15, deck_v - 0.02), (u0 + 0.15, deck_v - 0.02),
            0.070, cfg.LAYER_MID * 1.2, flat_top=True)
        if span > 0.34:
            mv = base + span * 0.45
            w = 0.105 + splay * 0.55
            bar(c, (u0 - w, mv), (u0 + w, mv), 0.060, cfg.LAYER_MID)
            # X across the bent - the detail that makes it read as timber.
            bar(c, (u0 - w, base + 0.02), (u0 + 0.105, deck_v - 0.04),
                0.050, cfg.LAYER_MID * 0.92)
            bar(c, (u0 + w, base + 0.02), (u0 - 0.105, deck_v - 0.04),
                0.050, cfg.LAYER_MID * 0.92)

    # --- Longitudinal bracing between neighbouring bents.
    for i in range(len(us) - 1):
        a, b = us[i], us[i + 1]
        sa, sb = deck_v - bases[i], deck_v - bases[i + 1]
        if min(sa, sb) < 0.40:
            continue
        lo = max(bases[i], bases[i + 1]) + 0.05
        bar(c, (a + 0.12, lo), (b - 0.12, deck_v - 0.06), 0.045,
            cfg.LAYER_MID * 0.8)
        bar(c, (b - 0.12, lo), (a + 0.12, deck_v - 0.06), 0.045,
            cfg.LAYER_MID * 0.8)

    # --- Deck, ties, and the rail line running the full width.
    bar(c, (-hu, deck_v + 0.06), (hu, deck_v + 0.06), 0.135, cfg.LAYER_FG,
        flat_top=True)
    for u0 in np.arange(-hu + 0.05, hu, 0.17):
        bar(c, (u0, deck_v + 0.13), (u0, deck_v + 0.23), 0.062,
            cfg.LAYER_FG * 1.02, flat_top=True)
    bar(c, (-hu, rail_v), (hu, rail_v), 0.075, cfg.LAYER_TOP)

    # --- Planting high on the banks, where it shows above the deck line and
    #     gives the span something to be tall against.
    for u0, sz in ((-4.62, 0.34), (-4.18, 0.26), (-3.78, 0.30),
                   (4.55, 0.32), (4.12, 0.25), (3.70, 0.29)):
        base = float(ground_top(np.array([u0]))[0])
        conifer(c, (u0, base - 0.03), sz, cfg.LAYER_MID * 1.15)


# ---------------------------------------------------------------------------
# BOTTOM panel: track curving through rolling country
# ---------------------------------------------------------------------------

def landscape_h(c, hu, hv):
    # Three ranges on three planes. Two would read as "hills and ground"; the
    # third is what turns it into distance.
    hills(c, -hu, hu, -hv, [(0.2, 3.2, 0.78), (-3.3, 2.8, 0.64),
                            (3.6, 2.6, 0.58)],
          cfg.LAYER_BG * 0.95, soften=0.15)
    hills(c, -hu, hu, -hv, [(-2.2, 2.4, 0.44), (2.6, 2.2, 0.40),
                            (0.1, 1.6, 0.30)],
          cfg.LAYER_BG * 1.75, soften=0.13)

    def ground_top(U):
        return 0.08 + 0.10 * np.sin(U * 0.85) + 0.045 * np.sin(U * 2.3 + 1.1)

    terrain(c, -hu, hu, -hv, ground_top, cfg.LAYER_MID * 1.15, soften=0.10,
            swell=0.11, swell_period=4.1, phase=0.5)

    # --- The track: one long S sweeping toward the viewer and back. The
    #     swing is bounded by the near-end tie length, or the sleepers hang
    #     off the bottom of the panel at the low point of the S.
    uu = np.linspace(-hu, hu, 400)
    vv = -0.22 + 0.25 * np.sin(uu * 0.78 + 0.40)
    path = np.stack([uu, vv], axis=1)

    # Everything about the track shrinks as it climbs the panel - "farther".
    def near(v):
        return np.clip((0.02 - v) / 0.62, 0.0, 1.0)

    # Ties are kept only a little longer than the gauge, and the rails are
    # both thicker and higher than the ties. Get that balance wrong and the
    # sleepers read as a picket fence with two wires strung along it.
    track_curve(
        c, path,
        gauge=lambda t, u, v: 0.26 + 0.20 * near(v),
        tie_len=lambda t, u, v: 0.36 + 0.26 * near(v),
        tie_spacing=lambda t, u, v: 0.19 + 0.10 * near(v),
        tie_w=lambda t, u, v: 0.055 + 0.030 * near(v),
        rail_w=lambda t, u, v: 0.058 + 0.028 * near(v),
        # Ties have to clear the ground plane they are bedded in, not just the
        # relief floor, or only the half above the horizon line shows.
        tie_h=cfg.LAYER_FG, rail_h=cfg.LAYER_TOP)

    # --- Telegraph line following the track on its uphill side.
    for u0 in np.arange(-4.05, 4.4, 1.62):
        v_track = -0.22 + 0.25 * np.sin(u0 * 0.78 + 0.40)
        v0 = v_track + 0.26
        telegraph_pole(c, (u0, v0), 0.22 + 0.09 * float(near(v0)),
                       cfg.LAYER_FG * 0.9)

    # --- Trees: bigger and lower at the front, smaller up the hillsides.
    front = ((-4.50, -0.46, 0.40), (-2.45, -0.52, 0.34), (0.85, -0.54, 0.42),
             (3.25, -0.44, 0.31), (4.55, -0.50, 0.37))
    for u0, v0, sz in front:
        conifer(c, (u0, v0), sz, cfg.LAYER_FG)
    back = ((-3.90, 0.24, 0.28), (-1.60, 0.18, 0.23), (1.40, 0.28, 0.25),
            (2.50, 0.16, 0.21), (4.10, 0.22, 0.24))
    for u0, v0, sz in back:
        conifer(c, (u0, v0), sz, cfg.LAYER_MID * 1.3)


# ---------------------------------------------------------------------------
# LEFT panel: a train seen from directly above
# ---------------------------------------------------------------------------

def _coupler(c, u0, u1):
    bar(c, (u0, 0.0), (u1, 0.0), 0.070, cfg.LAYER_MID * 1.15, flat_top=True)


# Where the equipment sits, so ties can be held back from under it. Ties
# running the full length turn the panel into a ladder and the train stops
# being the thing you see first.
_TRAIN_BODIES = ((-3.22, -2.20), (-2.10, -1.08), (-0.98, 0.04),
                 (0.14, 1.04), (1.10, 3.72))


def train_plan(c, hu, hv):
    # --- Track: tie ends showing only where no car covers them.
    for u0 in np.arange(-hu + 0.07, hu, 0.31):
        if any(a - 0.03 < u0 < b + 0.03 for a, b in _TRAIN_BODIES):
            continue
        bar(c, (u0, -0.70), (u0, 0.70), 0.085, cfg.LAYER_MID * 0.6,
            flat_top=True)
    for sgn in (+1.0, -1.0):
        bar(c, (-hu, sgn * 0.34), (hu, sgn * 0.34), 0.065,
            cfg.LAYER_MID * 0.95)

    # --- Caboose, with its cupola standing above the roof.
    box(c, -2.71, 0.0, 1.02, 0.94, cfg.LAYER_FG, corner=0.07)
    box(c, -2.71, 0.0, 0.44, 0.62, cfg.LAYER_TOP, corner=0.05)
    for cu in (-3.14, -2.28):     # end platforms
        box(c, cu, 0.0, 0.15, 0.80, cfg.LAYER_MID * 1.2, corner=0.03)

    # --- Boxcar: roofwalk down the spine, ribs across.
    box(c, -1.59, 0.0, 1.02, 0.94, cfg.LAYER_FG, corner=0.07)
    bar(c, (-2.02, 0.0), (-1.16, 0.0), 0.17, cfg.LAYER_TOP, flat_top=True)
    for cu in np.arange(-1.94, -1.17, 0.19):
        bar(c, (cu, -0.42), (cu, 0.42), 0.052, cfg.LAYER_FG * 1.10,
            flat_top=True)

    # --- Gondola: sides left standing, the middle carved out.
    box(c, -0.47, 0.0, 1.02, 0.94, cfg.LAYER_FG, corner=0.07)
    c.carve((-1.00, 0.06, -0.42, 0.42),
            lambda U, V: motifs.rounded_box(U, V, -0.47, 0.0, 0.82, 0.72,
                                            1.0, corner=0.05),
            cfg.LAYER_MID * 0.7)
    for cu in np.arange(-0.83, -0.10, 0.24):
        bar(c, (cu, -0.36), (cu, 0.36), 0.050, cfg.LAYER_MID * 1.1,
            flat_top=True)

    # --- Tender: a coal load sunk into the top.
    box(c, 0.59, 0.0, 0.90, 0.90, cfg.LAYER_FG, corner=0.07)
    c.carve((0.16, 1.02, -0.40, 0.40),
            lambda U, V: motifs.rounded_box(U, V, 0.59, 0.0, 0.70, 0.66,
                                            1.0, corner=0.05),
            cfg.LAYER_MID * 0.7)
    for cu, cv, r in ((0.40, 0.13, 0.080), (0.60, -0.11, 0.090),
                      (0.79, 0.09, 0.070), (0.56, 0.18, 0.060),
                      (0.72, -0.16, 0.065)):
        dot(c, cu, cv, r, cfg.LAYER_FG * 0.90)

    for a, b in zip((-2.20, -1.08, 0.04, 1.04), (-2.10, -0.98, 0.14, 1.10)):
        _coupler(c, a, b)

    # --- Locomotive: cab, boiler, and the pilot at the head end.
    box(c, 1.52, 0.0, 0.84, 1.08, cfg.LAYER_FG, corner=0.08)
    bar(c, (1.18, 0.0), (1.86, 0.0), 0.19, cfg.LAYER_TOP, flat_top=True)

    # Running boards first: the boiler then sits proud between them.
    for sgn in (+1.0, -1.0):
        bar(c, (2.00, sgn * 0.46), (3.24, sgn * 0.46), 0.135,
            cfg.LAYER_MID * 1.3, flat_top=True)

    # Boiler: one domed capsule, so it is round across its width and its
    # smokebox end is round too - no separate nose piece to line up.
    bar(c, (1.98, 0.0), (3.30, 0.0), 0.68, cfg.LAYER_FG * 1.08)
    for cu in (2.20, 2.88):       # boiler bands
        bar(c, (cu, -0.30), (cu, 0.30), 0.052, cfg.LAYER_FG * 1.18)

    # Domes stay under LAYER_TOP so the divider bead remains the high point
    # of the carving and the panels keep reading as framed.
    dot(c, 2.38, 0.0, 0.125, cfg.LAYER_FG * 1.12)      # sand dome
    dot(c, 2.66, 0.0, 0.145, cfg.LAYER_TOP * 0.97)     # steam dome
    dot(c, 3.04, 0.0, 0.165, cfg.LAYER_TOP)            # stack
    annulus(c, 3.04, 0.0, 0.160, 0.055, cfg.LAYER_TOP)
    dot(c, 3.32, 0.0, 0.105, cfg.LAYER_TOP * 0.96)     # headlamp

    # Pilot: a wedge fanning out from the smokebox to the pilot beam.
    c.add((3.32, 3.78, -0.44, 0.44),
          lambda U, V: np.where(
              (U > 3.36) & (U < 3.74) &
              (np.abs(V) < 0.34 * (3.74 - U) / 0.38 + 0.05),
              cfg.LAYER_MID * 1.35, 0.0))
    bar(c, (3.40, -0.34), (3.40, 0.34), 0.075, cfg.LAYER_FG, flat_top=True)


# ---------------------------------------------------------------------------
# RIGHT panel: the same railroad running away into the hills
# ---------------------------------------------------------------------------

def landscape_v(c, hu, hv):
    span = 2.0 * hu

    def far(u):
        """0 at the near end of the panel, 1 at the far end."""
        return np.clip((u + hu) / span, 0.0, 1.0)

    # The far end of the panel is closed off by a tunnel portal; the track
    # runs up to its mouth and everything else is sized off that.
    portal_base = hu - 0.86
    arch_cu = portal_base + 0.34
    mouth_r = 0.150

    # --- Hillsides closing in from both edges as the valley narrows.
    def side_top(U, sgn):
        """Inner edge of the hillside on side `sgn`, as a v coordinate."""
        return sgn * (hv - 0.15 - 0.42 * far(U) - 0.07 * np.sin(U * 1.7))

    for sgn in (+1.0, -1.0):
        c.add((-hu, hu, -hv, hv),
              lambda U, V, s=sgn: cfg.LAYER_BG * 1.3 *
              _smoothstep(s * (V - side_top(U, s)) / 0.10))

    # --- Track receding. The curve amplitude has to stay small: the panel is
    #     only 1.7" across and the near-end ties are nearly half of that, so
    #     a wide swing puts the sleepers through the divider.
    uu = np.linspace(-hu, portal_base + 0.06, 360)
    tt = far(uu)
    vv = 0.26 * (1.0 - tt) ** 0.8 * np.cos(4.2 * tt + 0.30)
    path = np.stack([uu, vv], axis=1)

    track_curve(
        c, path,
        gauge=lambda t, u, v: 0.12 + 0.36 * (1.0 - far(u)) ** 1.2,
        tie_len=lambda t, u, v: 0.21 + 0.55 * (1.0 - far(u)) ** 1.2,
        tie_spacing=lambda t, u, v: 0.10 + 0.21 * (1.0 - far(u)),
        tie_w=lambda t, u, v: 0.042 + 0.052 * (1.0 - far(u)),
        rail_w=lambda t, u, v: 0.034 + 0.034 * (1.0 - far(u)),
        tie_h=cfg.LAYER_MID * 1.15, rail_h=cfg.LAYER_FG)

    # --- Tunnel portal closing the far end of the valley. The hillside rises
    #     into a solid face, and the mouth is cut back out of it: max
    #     composition alone cannot make a hole, so this one is carved.
    #     The hill's near face bulges toward the viewer in the middle, so the
    #     portal reads as cut into the nose of a hill rather than sitting
    #     behind a ruled line drawn across the panel.
    def front(V):
        # Cosine, not a linear taper: a straight taper meets itself at v=0 in
        # a visible chevron instead of the rounded nose of a hill.
        return portal_base - 0.06 - 0.34 * np.cos(0.5 * np.pi * V / hv)

    c.add((portal_base - 0.52, hu, -hv, hv),
          lambda U, V: cfg.LAYER_MID * 1.15 *
          _smoothstep((U - front(V)) / 0.13))

    def mouth(U, V):
        """Arched opening: a semicircular head on straight jambs."""
        head = np.hypot(U - arch_cu, V) <= mouth_r
        jambs = ((U >= portal_base) & (U <= arch_cu) & (np.abs(V) <= mouth_r))
        return np.where(head | jambs, 1.0, 0.0)

    c.carve((portal_base - 0.04, arch_cu + mouth_r + 0.04, -0.26, 0.26),
            mouth, 0.0)
    ring_r = mouth_r + 0.055
    annulus(c, arch_cu, 0.0, ring_r, 0.075, cfg.LAYER_FG * 1.05)
    for sgn in (+1.0, -1.0):     # jamb stones down each side of the opening
        bar(c, (portal_base - 0.02, sgn * ring_r), (arch_cu, sgn * ring_r),
            0.075, cfg.LAYER_FG * 1.05)
    # Coping course capping the facade.
    box(c, arch_cu + ring_r + 0.10, 0.0, 0.13, 0.74, cfg.LAYER_FG,
        corner=0.035)

    # --- Trees down both hillsides, shrinking with distance. They grow along
    #     +u, which is up the hanging frame, not out of the hillside.
    for u0, sgn in ((-3.40, -1), (-2.70, 1), (-2.00, -1), (-1.30, 1),
                    (-0.55, -1), (0.20, 1), (0.90, -1), (1.55, 1),
                    (2.15, -1), (2.70, 1)):
        t = float(far(u0))
        sz = 0.52 * (1.0 - t) ** 0.85 + 0.10
        v0 = float(side_top(np.array([u0]), sgn)[0])
        conifer(c, (u0, v0 - sgn * 0.06), sz, cfg.LAYER_MID * 1.3,
                axis=(1.0, 0.0))

    # --- A pole line marching up the valley beside the track.
    for u0 in (-3.35, -2.30, -1.35, -0.50, 0.25, 0.95):
        t = float(far(u0))
        v_track = 0.19 * (1.0 - t) * np.cos(3.4 * t)
        sz = 0.40 * (1.0 - t) + 0.09
        telegraph_pole(c, (u0, v_track - 0.24 * (1.0 - t) - 0.16), sz,
                       cfg.LAYER_FG * 0.95, axis=(1.0, 0.0))


# ---------------------------------------------------------------------------
# Corner symbols. These are drawn for a roughly 1.6" square and are their own
# motifs rather than scaled-up copies of the ones in motifs.py: at four times
# the area the small versions stop reading - the lantern turns into a window
# and the semaphore into a mallet - and they need detail the loop design's
# thumbnail-sized corners never had room for.
# ---------------------------------------------------------------------------

def _arc(c, cu, cv, rx, ry, a0, a1, width, height, steps=16):
    """A smooth arc, stamped as overlapping capsules."""
    angs = np.linspace(a0, a1, steps)
    pts = [(cu + rx * np.cos(a), cv + ry * np.sin(a)) for a in angs]
    for p, q in zip(pts, pts[1:]):
        bar(c, p, q, width, height)


def ground_line(c, half_w, v=-0.80):
    """A short ground line so a corner symbol is planted, not floating."""
    bar(c, (-half_w, v), (half_w, v), 0.10, cfg.LAYER_MID, flat_top=True)


def crossing_sign(c):
    """Crossbuck on a post, with a round target plate below the boards."""
    h = cfg.LAYER_FG
    bar(c, (0.0, -0.74), (0.0, 0.24), 0.15, cfg.LAYER_MID * 1.3,
        flat_top=True)
    # Arm reach is set by the diagonal: the boards run at 45 degrees, so the
    # tips travel `arm` in both u and v and clip on the short side first.
    arm = 0.50
    for sign in (+1.0, -1.0):
        bar(c, (-arm, 0.14 - arm * sign), (arm, 0.14 + arm * sign),
            0.23, h, flat_top=True)
    dot(c, 0.0, -0.32, 0.19, h * 0.95)
    annulus(c, 0.0, -0.32, 0.19, 0.07, cfg.LAYER_TOP * 0.92)
    ground_line(c, 0.54)


def brakeman_lantern(c):
    """An oil hand lantern: font, caged globe, vented top, and a bail."""
    h = cfg.LAYER_FG

    box(c, 0.0, -0.68, 0.60, 0.13, cfg.LAYER_MID * 1.25, corner=0.04)
    box(c, 0.0, -0.53, 0.48, 0.20, h * 0.95, corner=0.05)   # oil font

    # Globe: a domed capsule, deliberately narrower than the cage so the
    # guard bars stand in front of the glass instead of sinking into it.
    bar(c, (0.0, -0.32), (0.0, 0.16), 0.42, h * 0.80)

    for du in (-0.25, 0.25):                                # guard bars
        bar(c, (du, -0.40), (du, 0.26), 0.080, cfg.LAYER_TOP, flat_top=True)
    for dv in (-0.40, 0.26):                                # top/bottom rings
        bar(c, (-0.30, dv), (0.30, dv), 0.115, cfg.LAYER_TOP * 0.96,
            flat_top=True)

    # Vented chimney top, tapering like the real pressed-tin cap.
    lo, hi = 0.30, 0.52

    def cap(U, V):
        t = np.clip((V - lo) / (hi - lo), 0.0, 1.0)
        w = np.maximum(0.27 * (1.0 - 0.55 * t), 1e-6)
        return np.where((V >= lo) & (V <= hi),
                        motifs._dome(np.abs(U), w, h), 0.0)

    c.add((-0.30, 0.30, lo - 0.02, hi + 0.02), cap)
    box(c, 0.0, 0.56, 0.22, 0.07, h * 1.02, corner=0.025)

    _arc(c, 0.0, 0.30, 0.30, 0.30, 0.15 * np.pi, 0.85 * np.pi,
         0.075, cfg.LAYER_TOP * 0.92)                       # bail handle
    ground_line(c, 0.46)


def semaphore_signal(c):
    """A lower-quadrant semaphore: mast, ladder, blade and spectacle."""
    h = cfg.LAYER_FG
    mast_u = -0.30
    top = 0.58

    box(c, mast_u, -0.70, 0.40, 0.15, cfg.LAYER_MID * 1.3, corner=0.04)
    bar(c, (mast_u, -0.68), (mast_u, top), 0.135, h * 0.9, flat_top=True)
    for v in np.arange(-0.52, 0.30, 0.135):                 # ladder rungs
        bar(c, (mast_u, v), (mast_u + 0.26, v), 0.050,
            cfg.LAYER_MID * 1.25, flat_top=True)
    dot(c, mast_u, top + 0.06, 0.085, cfg.LAYER_TOP)        # finial

    # Blade dropped to the 45-degree approach indication, with the notched
    # fishtail end that says "distant signal" at a glance.
    root, tip = (mast_u + 0.02, 0.42), (0.44, 0.22)
    bar(c, root, tip, 0.19, cfg.LAYER_TOP, flat_top=True)
    bar(c, (0.38, 0.29), (0.52, 0.32), 0.070, cfg.LAYER_TOP, flat_top=True)
    bar(c, (0.38, 0.16), (0.52, 0.13), 0.070, cfg.LAYER_TOP, flat_top=True)

    # Spectacle casting: the two lenses sunk into the blade root. They have to
    # be carved - drawn on top they would just be lost under the blade, which
    # is already at the highest layer in the panel.
    for du, dv in ((-0.10, 0.40), (0.06, 0.36)):
        c.carve((du - 0.09, du + 0.09, dv - 0.09, dv + 0.09),
                lambda U, V, a=du, b=dv: np.where(
                    np.hypot(U - a, V - b) < 0.065, 1.0, 0.0),
                cfg.LAYER_MID)
    ground_line(c, 0.56)

def water_tower(c, scale=1.0, height=None):
    """A tank on splayed timber legs, with a swing spout."""
    h = cfg.LAYER_FG if height is None else height
    s = scale

    # Legs and their cross-bracing.
    for sgn in (+1.0, -1.0):
        bar(c, (sgn * 0.44 * s, -0.72 * s), (sgn * 0.27 * s, -0.06 * s),
            0.085 * s, h * 0.82)
        bar(c, (sgn * 0.20 * s, -0.72 * s), (sgn * 0.13 * s, -0.06 * s),
            0.070 * s, h * 0.76)
    for vv in (-0.56, -0.30):
        bar(c, (-0.40 * s, vv * s), (0.40 * s, vv * s), 0.055 * s, h * 0.70)
    bar(c, (-0.42 * s, -0.66 * s), (0.42 * s, -0.18 * s), 0.050 * s, h * 0.62)
    bar(c, (0.42 * s, -0.66 * s), (-0.42 * s, -0.18 * s), 0.050 * s, h * 0.62)

    # Tank, banded with iron hoops.
    box(c, 0.0, 0.20 * s, 0.92 * s, 0.60 * s, h, corner=0.10 * s)
    for vv in (0.02, 0.20, 0.38):
        bar(c, (-0.44 * s, vv * s), (0.44 * s, vv * s), 0.055 * s, h * 1.08)

    # Conical roof, swept so there are no steps down the slope.
    lo, hi = 0.50 * s, 0.82 * s

    def roof(U, V):
        t = np.clip((V - lo) / (hi - lo), 0.0, 1.0)
        w = np.maximum(0.52 * s * (1.0 - t * 0.92), 1e-6)
        return np.where((V >= lo) & (V <= hi),
                        motifs._dome(np.abs(U), w, h * 1.05), 0.0)

    c.add((-0.56 * s, 0.56 * s, lo - 0.02, hi + 0.02), roof)
    dot(c, 0.0, hi + 0.03 * s, 0.055 * s, h * 1.05)

    # Spout swung down over where the tender would stand.
    bar(c, (0.42 * s, 0.04 * s), (0.70 * s, -0.26 * s), 0.085 * s, h * 1.02)
    dot(c, 0.72 * s, -0.29 * s, 0.075 * s, h)

    ground_line(c, 0.62 * s, -0.76 * s)
