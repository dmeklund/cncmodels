# Railroad Picture Frame — CNC Relief

A parametric railroad-themed relief carving for a 10x8 landscape picture
frame, output as a watertight STL for 3-axis routing.

Two designs share the same dimensions, mesh builder and toolpath story. Pick
one with `DESIGN` in `frame_config.py`:

| `DESIGN` | What it carves |
|---|---|
| `"panels"` | **default** — eight independent scenes, one per edge and corner |
| `"loop"` | the original: one continuous track border with a 4-4-0 on it |

## Dimensions

| | |
|---|---|
| Photo opening | 10" x 8" (landscape) |
| Face width | 2" all around |
| Outer size | 14" x 12" |
| Stock thickness | 0.75" |
| Rabbet (back) | 0.375" wide x 0.375" deep |
| Relief recess | 0.22" below the face |
| Minimum material | 0.375" (at the rabbet) |

The model is oriented face-up: `Z=0` is the back of the stock, `Z=0.75` is the
uncarved face. All units are inches.

## The panel design

The face band is cut into eight areas by extending the four corners of the
photo opening straight out to the outer edge. That leaves four 2" corner
squares and four long edge panels, each carved as its own scene and separated
by a raised divider bead.

```
+-------+-------------------+-------+
|  TL   |        TOP        |  TR   |
+-------+-------------------+-------+
|       |                   |       |
| LEFT  |     (opening)     | RIGHT |
|       |                   |       |
+-------+-------------------+-------+
|  BL   |      BOTTOM       |  BR   |
+-------+-------------------+-------+
```

| Area | Size | Scene |
|---|---|---|
| Top | 10" x 2" | **Timber trestle** over a river gorge — ten braced bents, deck and rail running the full width, ridge line behind |
| Bottom | 10" x 2" | **Track curving through rolling country** — an S-curve in perspective, three ranges of hills, conifers and a telegraph line |
| Left | 2" x 8" | **Train from directly above** — 4-4-0, tender, gondola, boxcar and a cupola caboose on open track |
| Right | 2" x 8" | **The line running away into the hills** — track converging into a tunnel portal, trees and poles shrinking with distance |
| TL | 2" x 2" | Crossbuck on a post, with target plate |
| TR | 2" x 2" | Water tower on braced timber legs |
| BL | 2" x 2" | Brakeman's hand lantern |
| BR | 2" x 2" | Semaphore signal at approach |

Every scene is drawn in its zone's own local coordinates, with `u` along the
panel's long axis and `v` across it, so a scene never has to know where on the
frame it ended up. All eight sit on a shared set of depth planes
(`LAYER_BG` … `LAYER_TOP` in `frame_config.py`) — that common depth grammar is
what makes eight independent scenes read as one carving.

## Output files

| File | Faces | Size | Use |
|---|---|---|---|
| `railroad_frame_panels.stl` | 4.0M | 202 MB | full resolution (0.010" sampling) |
| `railroad_frame_cam.stl` | 1.2M | 60 MB | **import this into CAM** |

The CAM version is decimated with a verified max surface deviation of
**0.0019"** and is watertight with zero boundary or non-manifold edges.

## Machining notes

Cut depths measured from the face (`Z=0.75`):

- Relief floor: **0.22"** deep
- Tallest detail (the divider beads): **0.035"** below the face
- Rabbet: **0.375"** deep, cut from the back in a separate op

Suggested toolpathing:

1. **Roughing** — 1/8" flat end mill, clear the recessed field to within
   ~0.02" of the model.
2. **Finishing** — 1/16" ball nose, ~0.008–0.010" stepover. The smallest
   modeled feature (`MIN_FEATURE` in `frame_config.py`) is matched to this
   cutter, so nothing in the relief is too fine to reach.
3. **Rabbet** — flip the stock, cut the 3/8" x 3/8" rebate with a straight bit
   or rabbeting bit.
4. **Profile** — cut the outer perimeter and the opening last, with tabs.

Grain should run the long way (14") on the rails. Estimated finished weight:
about 1.2 lb in cherry, 1.5 lb in oak.

## Regenerating / customizing

Dependencies are declared in `pyproject.toml`; `uv run` creates and syncs the
environment on first use.

```
uv run preview.py                  # shaded PNG of the whole frame
uv run preview.py --zone top       # crop to one panel while iterating
uv run check_fit.py                # clipping and relief-headroom report
uv run build_frame.py              # full-resolution STL
uv run decimate.py --faces 1200000 # CAM-ready STL
```

`--zone` takes `top`, `bottom`, `left`, `right`, `tl`, `tr`, `bl`, `br`, and
is much faster to look at than a full 14-inch render.

### Files

Shared by both designs:

- `frame_config.py` — all dimensions, depths and depth layers. **Start here.**
- `motifs.py` — primitive shapes and the original railroad motifs.
- `build_frame.py` — heightfield → watertight mesh.
- `relief.py` — picks the design named by `DESIGN`.
- `preview.py`, `check_fit.py`, `decimate.py` — tooling.

The panel design:

- `zones.py` — the eight areas and their local coordinate frames.
- `canvas.py` — bounded drawing surface; each primitive only evaluates over
  the box it can affect, which is what keeps eight detailed scenes tractable.
- `scenes.py` — the four panel scenes and the four corner symbols.
- `layout_panels.py` — assigns scenes to zones and draws the dividers.

The loop design:

- `layout.py` — the continuous track border and the 4-4-0's placement.

### Changing the frame size

Edit `OPENING_W`, `OPENING_H`, `FACE_WIDTH` and `STOCK_THICKNESS` in
`frame_config.py`, then re-run. The zones and dividers follow automatically.
The scenes themselves are drawn at fixed inch sizes for the 2" band, so a
large change to `FACE_WIDTH` will need the scene coordinates revisited — run
`check_fit.py` afterwards, which reports the clipped fraction of every panel.

### A note on relief depth

`RELIEF_DEPTH` controls how sunken the carving looks. It should sit just above
the tallest detail (currently the 0.185" divider beads), leaving ~0.035" of
headroom. Making it much deeper does **not** make the carving bolder — it just
drops everything farther below the face and flattens the way it catches light.
