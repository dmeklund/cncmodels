"""Selects which relief design the build pipeline carves.

Both designs expose the same `build_relief(X, Y) -> (height, band)` contract,
so build_frame/preview/check_fit never need to know which one is active. Flip
`DESIGN` in frame_config.py to switch.
"""

import frame_config as cfg


def _module():
    if cfg.DESIGN == "panels":
        import layout_panels
        return layout_panels
    if cfg.DESIGN == "loop":
        import layout
        return layout
    raise ValueError(f"unknown DESIGN {cfg.DESIGN!r}; expected 'panels' or 'loop'")


def build_relief(X, Y):
    return _module().build_relief(X, Y)
