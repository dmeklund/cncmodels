"""A bounded drawing surface for scene motifs.

Every motif in `motifs.py` evaluates over the whole grid it is handed. That is
fine for a handful of large shapes, but the panel scenes are built from
hundreds of small members - trestle legs, rail segments, tree tiers - and
evaluating each one across a full panel wastes almost all of the work.

`Canvas` fixes that: each primitive declares the box it can possibly affect,
and only that sub-grid is evaluated and composited. The scene code reads the
same as if it were drawing on the whole panel.
"""

import numpy as np

import motifs
from frame_config import MIN_FEATURE


def _span(vals, lo, hi):
    """Index slice covering every sample of a monotonic axis inside [lo, hi]."""
    idx = np.nonzero((vals >= lo) & (vals <= hi))[0]
    if idx.size == 0:
        return None
    return slice(idx[0], idx[-1] + 1)


class Canvas:
    """Height accumulator over a zone's local (u, v) grid."""

    def __init__(self, U, V):
        self.U, self.V = U, V
        self.H = np.zeros_like(U)
        # A quarter-turn zone hands us arrays whose u varies down axis 1
        # rather than axis 0, and whose v may run backwards. Work out the
        # layout once here so every draw call can slice without caring.
        self.u_axis = 0 if abs(U[-1, 0] - U[0, 0]) > abs(U[0, -1] - U[0, 0]) else 1
        if self.u_axis == 0:
            self.us, self.vs = U[:, 0], V[0, :]
        else:
            self.us, self.vs = U[0, :], V[:, 0]

    def _slice(self, bbox):
        u0, u1, v0, v1 = bbox
        su = _span(self.us, u0, u1)
        sv = _span(self.vs, v0, v1)
        if su is None or sv is None:
            return None
        return (su, sv) if self.u_axis == 0 else (sv, su)

    def add(self, bbox, fn):
        """Raise the surface to fn(u, v) inside bbox. Composition is by max."""
        sl = self._slice(bbox)
        if sl is None:
            return
        self.H[sl] = np.maximum(self.H[sl], fn(self.U[sl], self.V[sl]))

    def carve(self, bbox, fn, ceiling):
        """Push the surface down to `ceiling` wherever fn(u, v) > 0.5.

        Used for openings that have to read as recesses - a tunnel mouth, a
        cab window - which max-composition alone cannot express.
        """
        sl = self._slice(bbox)
        if sl is None:
            return
        cut = fn(self.U[sl], self.V[sl]) > 0.5
        self.H[sl] = np.where(cut, np.minimum(self.H[sl], ceiling), self.H[sl])


# ---------------------------------------------------------------------------
# Primitive wrappers: same shapes as motifs.py, but bounded.
# ---------------------------------------------------------------------------

def _bar_pad(width):
    # rounded_bar floors its radius at half MIN_FEATURE, so a hairline bar is
    # still wider than `width` suggests. Pad for the real radius, not the ask.
    return max(width * 0.5, MIN_FEATURE * 0.5) + 0.02


def bar(c, p0, p1, width, height, flat_top=False):
    pad = _bar_pad(width)
    c.add((min(p0[0], p1[0]) - pad, max(p0[0], p1[0]) + pad,
           min(p0[1], p1[1]) - pad, max(p0[1], p1[1]) + pad),
          lambda U, V: motifs.rounded_bar(U, V, p0, p1, width, height, flat_top))


def box(c, cx, cy, w, h, height, corner=0.03, flat_top=True):
    pad = corner + 0.02
    c.add((cx - w / 2 - pad, cx + w / 2 + pad, cy - h / 2 - pad, cy + h / 2 + pad),
          lambda U, V: motifs.rounded_box(U, V, cx, cy, w, h, height,
                                          corner, flat_top))


def dot(c, cx, cy, radius, height, flat_top=False):
    c.add((cx - radius - 0.02, cx + radius + 0.02,
           cy - radius - 0.02, cy + radius + 0.02),
          lambda U, V: motifs.disc(U, V, cx, cy, radius, height, flat_top))


def annulus(c, cx, cy, radius, thickness, height):
    r = radius + thickness * 0.5 + 0.02
    c.add((cx - r, cx + r, cy - r, cy + r),
          lambda U, V: motifs.ring(U, V, cx, cy, radius, thickness, height))
