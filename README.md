# Railroad Picture Frame — CNC Relief

A parametric railroad-themed relief carving for an 8x10 picture frame, output
as a watertight STL for 3-axis routing.

## Dimensions

| | |
|---|---|
| Photo opening | 8" x 10" |
| Face width | 2" all around |
| Outer size | 12" x 14" |
| Stock thickness | 0.75" |
| Rabbet (back) | 0.375" wide x 0.375" deep |
| Relief recess | 0.22" below the face |
| Minimum material | 0.375" (at the rabbet) |

The model is oriented face-up: `Z=0` is the back of the stock, `Z=0.75` is the
uncarved face. All units are inches.

## Motifs

- **Track border** — continuous rails and ties around all four sides, mitered
  at the corners. Ties are held back from each miter and from the corner blocks.
- **Steam locomotive** — a 4-4-0 "American" in side profile on the bottom rail:
  balloon smokestack, banded boiler, steam and sand domes, cab with a recessed
  window, spoked drivers with connecting rod, cowcatcher, and pilot truck.
  Ties are suppressed beneath it so it sits on clear ground.
- **Corners** — crossbucks top left and right; a brakeman's lantern bottom
  left and a semaphore signal bottom right, flanking the locomotive.
- **Spikes** — three per side rail, marking the long runs.

## Output files

| File | Faces | Size | Use |
|---|---|---|---|
| `railroad_frame.stl` | 4.0M | 194 MB | full resolution (0.010" sampling) |
| `railroad_frame_cam.stl` | 1.2M | 58 MB | **import this into CAM** |

The CAM version is decimated with a verified max surface deviation of
**0.0014"** and is watertight with zero boundary or non-manifold edges.

## Machining notes

Cut depths measured from the face (`Z=0.75`):

- Relief floor: **0.22"** deep
- Tallest motif detail: **0.028"** below the face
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

Grain should run the long way (14") on the stiles. Estimated finished weight:
about 1.2 lb in cherry, 1.5 lb in oak.

## Regenerating / customizing

```
uv venv .venv && uv pip install --python .venv/bin/python \
    numpy scipy trimesh pillow fast_simplification rtree

.venv/bin/python preview.py      # shaded PNG preview — fast, check this first
.venv/bin/python check_fit.py    # verify no motif is clipped by the band
.venv/bin/python build_frame.py  # full-resolution STL
.venv/bin/python decimate.py --faces 1200000   # CAM-ready STL
```

### Files

- `frame_config.py` — all dimensions and depths. **Start here to change sizes.**
- `motifs.py` — the railroad shapes as height functions.
- `layout.py` — where each motif is placed on the face band.
- `build_frame.py` — heightfield → watertight mesh.
- `check_fit.py` — reports motif clipping and relief headroom.
- `decimate.py` — mesh reduction with a deviation check.

### Changing the frame size

Edit `OPENING_W`, `OPENING_H`, `FACE_WIDTH`, and `STOCK_THICKNESS` in
`frame_config.py`, then re-run. The locomotive measures its own bounding box
and auto-scales to fit the new band height, so it will not get clipped. Run
`check_fit.py` afterwards to confirm — it reports the clipped fraction of every
motif and the headroom between the tallest detail and the frame face.

### A note on relief depth

`RELIEF_DEPTH` controls how sunken the carving looks. It should sit just above
the tallest motif peak (currently 0.189"), leaving ~0.03" of headroom. Making
it much deeper does **not** make the carving bolder — it just drops the whole
motif farther below the face and flattens the way it catches light.
