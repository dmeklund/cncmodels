"""Reports how much of each motif its boundary clips away.

A relief that looks fine in isolation can still get its top sliced off by the
band boundary - or, in the panel design, by the divider it sits next to. This
measures that directly instead of relying on the eye.
"""

import numpy as np

import frame_config as cfg
from build_frame import _make_grid
from relief import build_relief


def _clip_fraction(placed, keep):
    """Fraction of a motif's raised volume that falls outside `keep`."""
    total = placed.sum()
    if total <= 0:
        return 0.0, 0.0
    return placed[~keep].sum() / total, float(placed.max())


def _report(rows):
    print(f"{'area':<16}{'clipped':>10}{'peak h':>10}")
    print("-" * 36)
    worst = 0.0
    for name, frac, peak in rows:
        worst = max(worst, frac)
        flag = "  <-- CLIPPED" if frac > 0.005 else ""
        print(f"{name:<16}{frac * 100:>9.2f}%{peak:>10.3f}{flag}")
    return worst


def _panel_rows(X, Y):
    import layout_panels
    import zones

    rows = []
    for zone in zones.ALL:
        sl, c, keep = layout_panels.zone_canvas(X, Y, zone)
        if sl is None:
            continue
        frac, peak = _clip_fraction(c.H, keep)
        rows.append((zone.name, frac, peak))
    return rows


def _loop_rows(X, Y):
    import layout
    import motifs

    band = layout._face_band_mask(X, Y)
    bcx, bcy = layout.BAND_CX, layout.BAND_CY
    checks = {
        "locomotive": motifs.locomotive(
            X, Y, layout.LOCO_CX, layout.LOCO_CY, layout.LOCO_SCALE, +1.0),
        "crossbuck TL": motifs.crossbuck(X, Y, -bcx, bcy, 0.86, 0.17),
        "crossbuck TR": motifs.crossbuck(X, Y, bcx, bcy, 0.86, 0.17),
        "lantern BL": motifs.lantern(X, Y, -bcx, -bcy, 1.15, 0.17),
        "semaphore BR": motifs.semaphore(X, Y, bcx, -bcy, 1.15, 0.17),
        "track": motifs.track_band(X, Y, layout._track_path(),
                                   skip=layout._skip_tie),
    }
    return [(name, *_clip_fraction(placed, band))
            for name, placed in checks.items()]


def main(pitch=0.008):
    cfg.SAMPLE_PITCH = pitch
    _, _, X, Y = _make_grid()

    print(f"design: {cfg.DESIGN}\n")
    rows = _panel_rows(X, Y) if cfg.DESIGN == "panels" else _loop_rows(X, Y)
    worst = _report(rows)

    # Relief must not exceed the recessed depth, or motifs would stand proud
    # of the frame face and the router would never cut them.
    relief, _ = build_relief(X, Y)
    print(f"\nmax relief height : {relief.max():.4f}\"")
    print(f"relief depth      : {cfg.RELIEF_DEPTH:.4f}\"")
    if relief.max() > cfg.RELIEF_DEPTH:
        print("  WARNING: motifs exceed the recessed floor depth")
    else:
        print(f"  OK - {cfg.RELIEF_DEPTH - relief.max():.4f}\" below the face")

    print(f"\nworst clipping: {worst * 100:.2f}%")


if __name__ == "__main__":
    main()
