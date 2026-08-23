"""Railroad relief motifs, expressed as height functions over a 2D grid.

Every motif takes meshgrid arrays (X, Y) in inches and returns a height array
in inches measured UP from the recessed relief floor. Zero means "floor here",
larger means "leave material here". Composition is by np.maximum, so motifs
stack without needing boolean geometry.

Shapes are built from smooth distance falloffs rather than hard steps: a
vertical wall forces the router to leave a scallop anyway, and a domed profile
both cuts faster and catches light better in wood.
"""

import numpy as np

from frame_config import MIN_FEATURE


# ---------------------------------------------------------------------------
# Primitive helpers
# ---------------------------------------------------------------------------

def _dist_to_segment(X, Y, p0, p1):
    """Perpendicular distance from every grid point to the segment p0->p1."""
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    seg_len_sq = dx * dx + dy * dy
    if seg_len_sq < 1e-12:
        return np.hypot(X - x0, Y - y0)
    # Projection parameter, clamped to the segment.
    t = ((X - x0) * dx + (Y - y0) * dy) / seg_len_sq
    t = np.clip(t, 0.0, 1.0)
    return np.hypot(X - (x0 + t * dx), Y - (y0 + t * dy))


def _dome(dist, radius, height):
    """Rounded half-ellipse profile: full height at dist=0, 0 at dist=radius.

    This is the workhorse profile. It gives the router a continuously varying
    surface with no vertical walls, which is what makes a relief read as carved
    rather than stamped.
    """
    # np.maximum, not max: swept shapes (a conifer, a conical roof) vary their
    # radius across the grid and pass an array here.
    r = np.clip(dist / np.maximum(radius, 1e-9), 0.0, 1.0)
    return height * np.sqrt(np.clip(1.0 - r * r, 0.0, 1.0))


def _ridge(dist, radius, height):
    """Flat-topped profile with rounded shoulders: a plateau with soft edges."""
    shoulder = radius * 0.35
    inner = radius - shoulder
    h = np.where(dist <= inner, height, 0.0)
    in_shoulder = (dist > inner) & (dist < radius)
    t = np.clip((radius - dist) / max(shoulder, 1e-9), 0.0, 1.0)
    # Smoothstep down the shoulder.
    h = np.where(in_shoulder, height * (t * t * (3.0 - 2.0 * t)), h)
    return h


def rounded_bar(X, Y, p0, p1, width, height, flat_top=False):
    """A capsule (rounded-end bar) along p0->p1."""
    d = _dist_to_segment(X, Y, p0, p1)
    r = max(width * 0.5, MIN_FEATURE * 0.5)
    return _ridge(d, r, height) if flat_top else _dome(d, r, height)


def rounded_box(X, Y, cx, cy, w, h, height, corner=0.03, flat_top=True):
    """Axis-aligned rounded rectangle centered at (cx, cy)."""
    # Distance to the rectangle's inner "core", then round it off. The final
    # `- corner` is what puts the zero crossing on the requested w x h
    # boundary; without it the shape comes out 2*corner too small in each
    # direction and every stated dimension quietly lies.
    dx = np.abs(X - cx) - (w * 0.5 - corner)
    dy = np.abs(Y - cy) - (h * 0.5 - corner)
    outside = np.hypot(np.maximum(dx, 0.0), np.maximum(dy, 0.0))
    inside = np.minimum(np.maximum(dx, dy), 0.0)
    sdf = outside + inside - corner   # negative inside the shape
    depth = np.clip(-sdf, 0.0, corner)
    if flat_top:
        t = depth / max(corner, 1e-9)
        return height * (t * t * (3.0 - 2.0 * t))
    return _dome(np.maximum(sdf, 0.0) + (corner - depth), corner, height)


def disc(X, Y, cx, cy, radius, height, flat_top=False):
    """A circular boss."""
    d = np.hypot(X - cx, Y - cy)
    return _ridge(d, radius, height) if flat_top else _dome(d, radius, height)


def ring(X, Y, cx, cy, radius, thickness, height):
    """An annulus - used for wheel rims and boiler bands."""
    d = np.abs(np.hypot(X - cx, Y - cy) - radius)
    return _dome(d, thickness * 0.5, height)


# ---------------------------------------------------------------------------
# Railroad track: the border motif
# ---------------------------------------------------------------------------

def track_band(X, Y, path, tie_spacing=0.34, gauge=0.52,
               rail_h=0.10, tie_h=0.085, tie_len=0.76, tie_w=0.14,
               skip=None):
    """Lay continuous railroad track along a closed polyline `path`.

    Ties are placed first (lower), then the two rails ride on top of them, so
    the classic stacked cross-section reads correctly in relief. Rails are
    domed; ties are flat-topped with rounded ends like real timber.

    `skip` is an optional predicate taking a tie's center point; ties there are
    omitted, which is how the locomotive gets clear ground to stand on while
    the rails still run continuously beneath it.
    """
    height = np.zeros_like(X)

    # --- Ties, distributed by arc length so spacing stays even round corners.
    for (p0, p1) in _iter_segments(path):
        seg_vec = np.array(p1) - np.array(p0)
        seg_len = float(np.hypot(*seg_vec))
        if seg_len < 1e-9:
            continue
        direction = seg_vec / seg_len
        normal = np.array([-direction[1], direction[0]])

        # Keep ties clear of both ends of the segment: a tie is perpendicular
        # to one edge only, so one placed at a corner juts out diagonally past
        # the rail miter and reads as a broken-off stub.
        end_clear = tie_len * 0.5 + tie_w
        usable = seg_len - 2 * end_clear
        if usable <= 0:
            continue
        n_ties = max(int(round(usable / tie_spacing)), 1)
        for i in range(n_ties):
            t = (end_clear + usable * (i / max(n_ties - 1, 1))) / seg_len \
                if n_ties > 1 else 0.5
            center = np.array(p0) + seg_vec * t
            if skip is not None and skip(center):
                continue
            a = center + normal * (tie_len * 0.5)
            b = center - normal * (tie_len * 0.5)
            height = np.maximum(
                height, rounded_bar(X, Y, a, b, tie_w, tie_h, flat_top=True)
            )

    # --- Rails: two continuous lines offset either side of the path centerline.
    for side in (+1.0, -1.0):
        offset_path = _offset_polyline(path, side * gauge * 0.5)
        for (p0, p1) in _iter_segments(offset_path):
            height = np.maximum(
                height, rounded_bar(X, Y, p0, p1, 0.085, tie_h + rail_h)
            )

    return height


def _iter_segments(path):
    """Yield consecutive point pairs, closing the loop."""
    for i in range(len(path)):
        yield path[i], path[(i + 1) % len(path)]


def _offset_polyline(path, dist):
    """Offset a closed polyline sideways by `dist`, mitering the corners.

    Each edge is shifted along its own normal, then consecutive shifted edges
    are intersected to find the new vertex. That is what makes the two rails
    meet cleanly at a corner instead of overshooting or cutting it - a bisector
    approximation leaves visible stubs at a 90-degree turn.
    """
    pts = [np.asarray(p, dtype=float) for p in path]
    n = len(pts)

    # Shift every edge along its left normal.
    shifted = []
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        d = _unit(b - a)
        nor = np.array([-d[1], d[0]])
        shifted.append((a + nor * dist, d))

    # New vertex i is where edge (i-1) and edge i cross.
    out = []
    for i in range(n):
        p0, d0 = shifted[i - 1]
        p1, d1 = shifted[i]
        cross = d0[0] * d1[1] - d0[1] * d1[0]
        if abs(cross) < 1e-9:
            # Collinear edges: no corner to miter.
            out.append(p1)
            continue
        diff = p1 - p0
        t = (diff[0] * d1[1] - diff[1] * d1[0]) / cross
        out.append(p0 + d0 * t)
    return out


def _unit(v):
    norm = float(np.hypot(*v))
    return v / norm if norm > 1e-9 else np.array([1.0, 0.0])


# ---------------------------------------------------------------------------
# Steam locomotive: 4-4-0 "American" profile, side elevation
# ---------------------------------------------------------------------------

def locomotive(X, Y, cx, cy, scale=1.0, facing=+1.0):
    """A side-profile 4-4-0 American steam locomotive.

    Drawn in a local coordinate frame roughly 3.6 x 1.5 units, then scaled.
    `facing` of -1 mirrors it to point left. Body masses are domed so the
    boiler actually looks cylindrical under raking light.
    """
    # Work in local coords so the layout numbers stay readable.
    U = (X - cx) / scale * facing
    V = (Y - cy) / scale

    h = np.zeros_like(X)
    H = 0.155   # base relief height for the main masses

    # --- Boiler: the big horizontal cylinder. Domed across its width so it
    #     reads as round rather than as a flat slab.
    boiler_y = 0.28
    boiler_r = 0.30
    boiler = _dome(np.abs(V - boiler_y), boiler_r, H * 1.05)
    boiler = np.where((U > -1.30) & (U < 0.62), boiler, 0.0)
    h = np.maximum(h, boiler)

    # Boiler bands - shallow raised rings around the barrel.
    for band_u in (-1.05, -0.62, -0.18):
        band = _dome(np.abs(U - band_u), 0.035, H * 1.16)
        band = np.where(np.abs(V - boiler_y) < boiler_r * 0.92, band, 0.0)
        h = np.maximum(h, band)

    # --- Smokebox front: a raised disc at the nose, ringed so its edge shows
    #     against the boiler rather than blending into it.
    h = np.maximum(h, disc(U, V, -1.30, boiler_y, 0.33, H * 1.02))
    h = np.maximum(h, ring(U, V, -1.30, boiler_y, 0.30, 0.06, H * 1.18))
    # Headlamp box, raised above the smokebox ring so it stays legible.
    h = np.maximum(h, rounded_box(U, V, -1.30, boiler_y + 0.50,
                                  0.28, 0.26, H * 1.22, corner=0.04))

    # --- Smokestack: the classic flared "balloon" stack. Drawn as a continuous
    #     taper - a swept half-width that grows with height - rather than
    #     stacked boxes, which would leave visible steps down the flare.
    stack_u = -0.98
    s_lo, s_hi = boiler_y + 0.30, boiler_y + 0.80
    t = np.clip((V - s_lo) / (s_hi - s_lo), 0.0, 1.0)
    half_w = 0.085 + 0.105 * t * t          # quadratic flare, narrow at base
    inside = (V >= s_lo) & (V <= s_hi)
    edge = half_w - np.abs(U - stack_u)     # >0 inside the stack walls
    # Full height in the middle, easing down over a short shoulder at the wall.
    wall = np.clip(edge / 0.045, 0.0, 1.0)
    stack = np.where(inside & (edge > 0),
                     H * 1.02 * (0.72 + 0.28 * wall), 0.0)
    h = np.maximum(h, stack)
    # Flared cap and lip at the top.
    h = np.maximum(h, rounded_box(U, V, stack_u, s_hi + 0.045, 0.44, 0.095,
                                  H * 1.14, corner=0.035))

    # --- Steam dome and sand dome on top of the boiler.
    h = np.maximum(h, disc(U, V, -0.40, boiler_y + 0.30, 0.16, H * 1.0))
    h = np.maximum(h, disc(U, V, 0.02, boiler_y + 0.28, 0.14, H * 1.0))

    # --- Cab: tall box at the rear with a window sunk into it. The window is
    #     cut only partway down so it reads as a recess with a sill, not a hole.
    cab = rounded_box(U, V, 0.95, boiler_y + 0.26, 0.78, 0.92, H * 0.95)
    h = np.maximum(h, cab)
    window = rounded_box(U, V, 0.95, boiler_y + 0.44, 0.40, 0.36, 1.0,
                         corner=0.04)
    h = np.where(window > 0.5, np.minimum(h, H * 0.42), h)

    # --- Cab roof overhang.
    h = np.maximum(h, rounded_box(U, V, 0.95, boiler_y + 0.76, 0.96, 0.11,
                                  H * 1.05))

    # --- Running board / frame deck under the boiler.
    h = np.maximum(h, rounded_box(U, V, -0.28, -0.10, 2.10, 0.10, H * 0.80))

    # --- Cowcatcher (pilot): the angled prow, drawn as separated slats fanning
    #     down to the rail. Slats are kept thin and well spaced so the router
    #     leaves visible grooves between them instead of one solid wedge.
    for i in range(5):
        t = i / 4.0
        h = np.maximum(h, rounded_bar(
            U, V,
            (-1.42 - t * 0.06, -0.02),          # top, along the frame deck
            (-1.66 - t * 0.24, -0.40),          # bottom, fanned toward the rail
            0.042, H * 0.70))
    # Pilot beam across the bottom of the fan.
    h = np.maximum(h, rounded_bar(U, V, (-1.92, -0.44), (-1.38, -0.44),
                                  0.075, H * 0.80, flat_top=True))

    # --- Drive wheels: two large wheels, the "4-4-0"'s driving pair.
    for wu in (-0.30, 0.52):
        h = np.maximum(h, disc(U, V, wu, -0.32, 0.30, H * 0.62))
        h = np.maximum(h, ring(U, V, wu, -0.32, 0.27, 0.07, H * 0.92))
        h = np.maximum(h, disc(U, V, wu, -0.32, 0.07, H * 0.95))
        # Spokes.
        for k in range(6):
            ang = k * np.pi / 6.0 + 0.2
            dx, dy = np.cos(ang) * 0.25, np.sin(ang) * 0.25
            h = np.maximum(h, rounded_bar(
                U, V, (wu - dx, -0.32 - dy), (wu + dx, -0.32 + dy),
                0.045, H * 0.72))

    # --- Leading truck: four small pilot wheels under the smokebox.
    for wu in (-1.52, -1.06):
        h = np.maximum(h, disc(U, V, wu, -0.42, 0.17, H * 0.60))
        h = np.maximum(h, ring(U, V, wu, -0.42, 0.145, 0.05, H * 0.88))

    # --- Connecting rod tying the drivers together.
    h = np.maximum(h, rounded_bar(U, V, (-0.30, -0.44), (0.52, -0.44),
                                  0.06, H * 1.02))

    return h


# ---------------------------------------------------------------------------
# Corner details
# ---------------------------------------------------------------------------

def crossbuck(X, Y, cx, cy, size=0.62, height=0.15):
    """Railroad crossing crossbuck - two crossed boards on a post."""
    h = np.zeros_like(X)
    arm = size * 0.5
    for sign in (+1.0, -1.0):
        h = np.maximum(h, rounded_bar(
            X, Y,
            (cx - arm, cy - arm * sign), (cx + arm, cy + arm * sign),
            size * 0.20, height, flat_top=True))
    return h


def railroad_spike(X, Y, cx, cy, length=0.44, height=0.13, angle=0.0):
    """A driven rail spike: square shank with a flared, offset head."""
    ca, sa = np.cos(angle), np.sin(angle)
    tip = (cx + ca * length * 0.5, cy + sa * length * 0.5)
    head = (cx - ca * length * 0.5, cy - sa * length * 0.5)
    h = rounded_bar(X, Y, head, tip, 0.085, height, flat_top=True)
    # Hooked head, offset perpendicular to the shank like the real thing.
    h = np.maximum(h, rounded_box(X, Y, head[0] - sa * 0.03,
                                  head[1] + ca * 0.03,
                                  0.16, 0.16, height * 1.20, corner=0.04))
    return h


def lantern(X, Y, cx, cy, scale=1.0, height=0.15):
    """A brakeman's hand lantern - body, cage bars, and bail handle."""
    h = np.zeros_like(X)
    s = scale
    # Globe.
    h = np.maximum(h, disc(X, Y, cx, cy, 0.17 * s, height))
    # Top and bottom caps.
    h = np.maximum(h, rounded_box(X, Y, cx, cy + 0.22 * s,
                                  0.30 * s, 0.09 * s, height * 0.92))
    h = np.maximum(h, rounded_box(X, Y, cx, cy - 0.22 * s,
                                  0.30 * s, 0.09 * s, height * 0.92))
    # Vertical cage bars flanking the globe.
    for dx in (-0.15 * s, 0.15 * s):
        h = np.maximum(h, rounded_bar(
            X, Y, (cx + dx, cy - 0.20 * s), (cx + dx, cy + 0.20 * s),
            0.05 * s, height * 0.85))
    # Bail handle arcing over the top.
    for k in range(9):
        t = k / 8.0
        ang = np.pi * t
        hx = cx - np.cos(ang) * 0.16 * s
        hy = cy + 0.27 * s + np.sin(ang) * 0.13 * s
        h = np.maximum(h, disc(X, Y, hx, hy, 0.035 * s, height * 0.80))
    return h


def semaphore(X, Y, cx, cy, scale=1.0, height=0.15):
    """A semaphore signal: post, angled blade, and finial."""
    h = np.zeros_like(X)
    s = scale
    top = cy + 0.46 * s
    # Post.
    h = np.maximum(h, rounded_bar(X, Y, (cx, cy - 0.46 * s), (cx, top),
                                  0.085 * s, height * 0.88, flat_top=True))
    # Finial cap.
    h = np.maximum(h, disc(X, Y, cx, top + 0.05 * s, 0.07 * s, height))
    # Blade, dropped to the 45-degree "approach" indication.
    blade_end = (cx + 0.40 * s, cy + 0.14 * s)
    h = np.maximum(h, rounded_bar(X, Y, (cx + 0.04 * s, top - 0.06 * s),
                                  blade_end, 0.115 * s, height, flat_top=True))
    # Base.
    h = np.maximum(h, rounded_box(X, Y, cx, cy - 0.48 * s,
                                  0.30 * s, 0.10 * s, height * 0.9))
    return h
