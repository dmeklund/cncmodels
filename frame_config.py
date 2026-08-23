"""Dimensions and carving parameters for the railroad picture frame.

All units are inches. The frame is modeled face-up: Z=0 is the back of the
stock, Z=STOCK_THICKNESS is the uncarved face. The router removes material
downward from the face, so relief heights are measured down from the face.
"""

# ---------------------------------------------------------------------------
# Which relief design to build. Both read the dimensions below.
#   "loop"   - original: one continuous track border with a 4-4-0 on the
#              bottom rail and symbols in the corners.
#   "panels" - eight independent scenes (four edges + four corners), each
#              framed by a divider bead. See layout_panels.py.
# ---------------------------------------------------------------------------
DESIGN = "panels"

# ---------------------------------------------------------------------------
# Overall frame. Landscape: the opening is wider than it is tall.
# ---------------------------------------------------------------------------
OPENING_W = 10.0         # photo opening, X
OPENING_H = 8.0          # photo opening, Y
FACE_WIDTH = 2.0         # width of the flat face band around the opening
STOCK_THICKNESS = 0.75   # depth of the wood in Z

OUTER_W = OPENING_W + 2 * FACE_WIDTH   # 14.0
OUTER_H = OPENING_H + 2 * FACE_WIDTH   # 12.0

# ---------------------------------------------------------------------------
# Rabbet: the step cut into the BACK of the frame that the glass/photo/backer
# drop into. Standard practice is a 3/8" wide, 3/8" deep rebate.
# ---------------------------------------------------------------------------
RABBET_WIDTH = 0.375     # how far the rabbet extends inward over the opening
RABBET_DEPTH = 0.375     # how deep into the stock from the back

# The visible opening is the photo opening; the rabbet makes the actual
# through-hole smaller so the photo has something to sit against.
RABBET_W = OPENING_W - 2 * RABBET_WIDTH
RABBET_H = OPENING_H - 2 * RABBET_WIDTH

# ---------------------------------------------------------------------------
# Relief carving depths, measured DOWN from the face (positive = deeper).
# Keep total relief well under stock thickness so we never cut through.
# ---------------------------------------------------------------------------
# Set so the tallest motif detail comes up nearly flush with the frame face:
# the deeper the floor sits below the peaks, the flatter and more sunken the
# carving reads. Roughly 0.03" of headroom keeps the peaks just shy of the face.
RELIEF_DEPTH = 0.22      # depth of the recessed field the motifs sit in
BORDER_MARGIN = 0.16     # flat uncarved lip at the outer edge and opening edge

# ---------------------------------------------------------------------------
# Sampling resolution for the heightfield.
# 0.01" ~ 100 samples/inch gives crisp detail for a 1/16" ball mill without
# producing an unmanageably large mesh.
# ---------------------------------------------------------------------------
SAMPLE_PITCH = 0.010

# Smallest feature we allow, matched to a 1/16" ball nose cutter.
MIN_FEATURE = 0.0625

# ---------------------------------------------------------------------------
# Panel design ("panels"): the band is cut into eight scenes by straight
# divider lines dropped at the corners of the opening. Each corner zone is a
# FACE_WIDTH square; the edge zones are what is left between them.
# ---------------------------------------------------------------------------
DIVIDER_W = 0.11         # width of the raised bead between adjacent zones
DIVIDER_H = 0.185        # its height above the relief floor - the tallest
                         # thing in the carving, so it frames every scene
PANEL_PAD = 0.09         # extra clearance from a divider to the scene inside

# Depth layers for the scenes, as heights above the relief floor. Keeping
# background/midground/foreground on fixed steps is what gives the panels a
# consistent sense of depth instead of every motif fighting for the top.
# They are spread wide deliberately: neighbouring planes closer than about
# 0.04" apart stop reading as separate depths once the wood is finished.
LAYER_BG = 0.045         # distant hills, sky-side masses
LAYER_MID = 0.095        # ground planes, embankments, water
LAYER_FG = 0.150         # track, structures, the subject of each scene
LAYER_TOP = 0.178        # highlights: rails, roof peaks, signal blades

OUTPUT_STL = f"railroad_frame_{DESIGN}.stl"
