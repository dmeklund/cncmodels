"""Reports how much of each motif the face-band mask clips away.

A relief that looks fine in isolation can still get its top sliced off by the
band boundary. This measures that directly instead of relying on the eye.
"""

import numpy as np

import frame_config as cfg
import layout
import motifs
from build_frame import _make_grid


def _clip_fraction(placed, band):
    """Fraction of a motif's raised volume that falls outside the band."""
    total = placed.sum()
    if total <= 0:
        return 0.0, 0.0
    lost = placed[~band].sum()
    return lost / total, float(placed.max())


def main(pitch=0.008):
    cfg.SAMPLE_PITCH = pitch
    _, _, X, Y = _make_grid()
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

    print(f"{'motif':<16}{'clipped':>10}{'peak h':>10}")
    print("-" * 36)
    worst = 0.0
    for name, placed in checks.items():
        frac, peak = _clip_fraction(placed, band)
        worst = max(worst, frac)
        flag = "  <-- CLIPPED" if frac > 0.005 else ""
        print(f"{name:<16}{frac*100:>9.2f}%{peak:>10.3f}{flag}")

    # Relief must not exceed the recessed depth, or motifs would stand proud
    # of the frame face and the router would never cut them.
    relief, _ = layout.build_relief(X, Y)
    print(f"\nmax relief height : {relief.max():.4f}\"")
    print(f"relief depth      : {cfg.RELIEF_DEPTH:.4f}\"")
    if relief.max() > cfg.RELIEF_DEPTH:
        print("  WARNING: motifs exceed the recessed floor depth")
    else:
        head = cfg.RELIEF_DEPTH - relief.max()
        print(f"  OK - {head:.4f}\" below the frame face")

    print(f"\nworst clipping: {worst*100:.2f}%")


if __name__ == "__main__":
    main()
