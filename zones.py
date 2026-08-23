"""Cuts the face band into eight independent scene areas.

The band is divided by extending the four corners of the photo opening
straight out to the outer edge. That leaves four FACE_WIDTH squares at the
corners and four long panels along the edges:

        +-------+-------------------+-------+
        |  TL   |        TOP        |  TR   |
        +-------+-------------------+-------+
        |       |                   |       |
        | LEFT  |     (opening)     | RIGHT |
        |       |                   |       |
        +-------+-------------------+-------+
        |  BL   |       BOTTOM      |  BR   |
        +-------+-------------------+-------+

Each zone gets a local coordinate frame with its origin at the zone center,
`u` running along the zone's LONG axis and `v` across it. The rotations are
picked so every scene reads upright on the hanging frame: the horizontal
panels keep frame axes, and both vertical panels put local +u along frame +y
so a scene drawn "left to right" runs bottom to top up the side of the frame.
"""

import numpy as np

import frame_config as cfg

# Half-extents of the opening: the divider lines live on these coordinates.
_HX = cfg.OPENING_W / 2          # 5.0
_HY = cfg.OPENING_H / 2          # 4.0
_OX = cfg.OUTER_W / 2            # 7.0
_OY = cfg.OUTER_H / 2            # 6.0


class Zone:
    """One scene area: its rectangle, and the map into local scene coords.

    `rotation` is how many quarter-turns take frame axes to local axes. It is
    the single place the four-way symmetry is handled - every scene is then
    written once, in local coords, facing "up".
    """

    def __init__(self, name, x0, x1, y0, y1, rotation):
        self.name = name
        self.x0, self.x1, self.y0, self.y1 = x0, x1, y0, y1
        self.rotation = rotation
        self.cx = 0.5 * (x0 + x1)
        self.cy = 0.5 * (y0 + y1)

    @property
    def width(self):
        """Extent along the local u axis."""
        return (self.x1 - self.x0) if self.rotation % 2 == 0 else (self.y1 - self.y0)

    @property
    def height(self):
        """Extent along the local v axis."""
        return (self.y1 - self.y0) if self.rotation % 2 == 0 else (self.x1 - self.x0)

    def local(self, X, Y):
        """Frame coords -> (u, v) scene coords centered on this zone."""
        u, v = X - self.cx, Y - self.cy
        # Quarter-turn CCW, applied `rotation` times, which is what carries
        # this zone's outward direction onto local +v.
        for _ in range(self.rotation % 4):
            u, v = -v, u
        return u, v

    def mask(self, X, Y, pad=0.0):
        """True strictly inside the zone, shrunk by `pad` on every side."""
        return ((X > self.x0 + pad) & (X < self.x1 - pad) &
                (Y > self.y0 + pad) & (Y < self.y1 - pad))

    def inner_pad(self):
        """Clearance from the zone rectangle to usable scene area.

        Half a divider plus the scene pad on sides that abut another zone;
        the outer edge and the opening edge instead get the band's flat lip.
        """
        return max(cfg.BORDER_MARGIN, cfg.DIVIDER_W / 2 + cfg.PANEL_PAD)


# The horizontal panels are already long-axis-along-x, so they take frame axes
# unchanged. Both vertical panels take rotation 3, which maps local +u onto
# frame +y - the scenes then run up the sides instead of one of them reading
# upside down, which is what happens if the two sides are mirrored instead.
TOP = Zone("top", -_HX, _HX, _HY, _OY, rotation=0)
BOTTOM = Zone("bottom", -_HX, _HX, -_OY, -_HY, rotation=0)
RIGHT = Zone("right", _HX, _OX, -_HY, _HY, rotation=3)
LEFT = Zone("left", -_OX, -_HX, -_HY, _HY, rotation=3)

TL = Zone("corner TL", -_OX, -_HX, _HY, _OY, rotation=0)
TR = Zone("corner TR", _HX, _OX, _HY, _OY, rotation=0)
BL = Zone("corner BL", -_OX, -_HX, -_OY, -_HY, rotation=0)
BR = Zone("corner BR", _HX, _OX, -_OY, -_HY, rotation=0)

EDGES = (TOP, RIGHT, BOTTOM, LEFT)
CORNERS = (TL, TR, BR, BL)
ALL = EDGES + CORNERS


def band_mask(X, Y):
    """The carveable face band: inside the outer lip, outside the opening lip."""
    m = cfg.BORDER_MARGIN
    outer = ((X > -_OX + m) & (X < _OX - m) &
             (Y > -_OY + m) & (Y < _OY - m))
    inner = ((X > -_HX - m) & (X < _HX + m) &
             (Y > -_HY - m) & (Y < _HY + m))
    return outer & ~inner


def divider_lines():
    """The eight segments separating corner zones from edge zones.

    Each is the piece of an opening-corner projection that crosses the band:
    two vertical at x = +/-_HX (through the top and bottom bands) and two
    horizontal at y = +/-_HY (through the left and right bands).
    """
    segs = []
    for sx in (-_HX, _HX):
        segs.append(((sx, _HY), (sx, _OY)))       # up through the top band
        segs.append(((sx, -_OY), (sx, -_HY)))     # down through the bottom band
    for sy in (-_HY, _HY):
        segs.append(((-_OX, sy), (-_HX, sy)))     # out through the left band
        segs.append(((_HX, sy), (_OX, sy)))       # out through the right band
    return segs
