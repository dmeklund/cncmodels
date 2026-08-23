"""Builds the railroad picture frame as a watertight STL.

Construction: the top surface is a heightfield sampled on a regular grid over
the frame's footprint (an annulus - outer rectangle minus the photo opening).
The bottom surface is the back of the stock, stepped up where the rabbet is
cut. Vertical walls close the outer boundary and the opening boundary, giving
a closed manifold solid.
"""

import numpy as np
import trimesh

import frame_config as cfg
from relief import build_relief


def _make_grid():
    """Sample grid covering the full outer footprint, snapped to the pitch."""
    nx = int(round(cfg.OUTER_W / cfg.SAMPLE_PITCH)) + 1
    ny = int(round(cfg.OUTER_H / cfg.SAMPLE_PITCH)) + 1
    xs = np.linspace(-cfg.OUTER_W / 2, cfg.OUTER_W / 2, nx)
    ys = np.linspace(-cfg.OUTER_H / 2, cfg.OUTER_H / 2, ny)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    return xs, ys, X, Y


def _top_surface(X, Y, band):
    """Z of the carved face. Starts at the stock face, drops into the relief."""
    face_z = cfg.STOCK_THICKNESS
    relief, _ = build_relief(X, Y)

    # Inside the band the floor is recessed by RELIEF_DEPTH; motifs rise back
    # up from that floor. Outside the band (the flat lips) stay at the face.
    floor_z = face_z - cfg.RELIEF_DEPTH
    carved = floor_z + relief

    # Motifs must never poke above the original face plane.
    carved = np.minimum(carved, face_z)
    return np.where(band, carved, face_z)


def _bottom_surface(X, Y):
    """Z of the back. The rabbet is a step up from the back face."""
    in_rabbet = ((np.abs(X) < cfg.OPENING_W / 2) &
                 (np.abs(Y) < cfg.OPENING_H / 2))
    return np.where(in_rabbet, cfg.RABBET_DEPTH, 0.0)


def _solid_mask(X, Y):
    """True where the frame has material: outer rect minus the through-hole."""
    outer = ((np.abs(X) <= cfg.OUTER_W / 2 + 1e-9) &
             (np.abs(Y) <= cfg.OUTER_H / 2 + 1e-9))
    hole = ((np.abs(X) < cfg.RABBET_W / 2) & (np.abs(Y) < cfg.RABBET_H / 2))
    return outer & ~hole


def _grid_faces(nx, ny, cell_ok, index_of, flip=False):
    """Two triangles per valid cell, indexed into a vertex table."""
    faces = []
    for i in range(nx - 1):
        for j in range(ny - 1):
            if not cell_ok[i, j]:
                continue
            a = index_of[i, j]
            b = index_of[i + 1, j]
            c = index_of[i + 1, j + 1]
            d = index_of[i, j + 1]
            if flip:
                faces.append((a, c, b))
                faces.append((a, d, c))
            else:
                faces.append((a, b, c))
                faces.append((a, c, d))
    return faces


def build():
    xs, ys, X, Y = _make_grid()
    nx, ny = X.shape

    solid = _solid_mask(X, Y)
    _, band = build_relief(X, Y)

    top_z = _top_surface(X, Y, band)
    bot_z = _bottom_surface(X, Y)

    # A cell contributes geometry only if all four of its corners are solid.
    cell_ok = (solid[:-1, :-1] & solid[1:, :-1] &
               solid[1:, 1:] & solid[:-1, 1:])

    verts = []
    top_idx = np.full((nx, ny), -1, dtype=np.int64)
    bot_idx = np.full((nx, ny), -1, dtype=np.int64)

    # Only emit vertices actually touched by a kept cell.
    used = np.zeros((nx, ny), dtype=bool)
    ii, jj = np.nonzero(cell_ok)
    for di in (0, 1):
        for dj in (0, 1):
            used[ii + di, jj + dj] = True

    for i in range(nx):
        for j in range(ny):
            if not used[i, j]:
                continue
            top_idx[i, j] = len(verts)
            verts.append((X[i, j], Y[i, j], top_z[i, j]))
            bot_idx[i, j] = len(verts)
            verts.append((X[i, j], Y[i, j], bot_z[i, j]))

    faces = []
    faces += _grid_faces(nx, ny, cell_ok, top_idx, flip=False)
    faces += _grid_faces(nx, ny, cell_ok, bot_idx, flip=True)
    faces += _boundary_walls(cell_ok, top_idx, bot_idx, nx, ny)

    mesh = trimesh.Trimesh(vertices=np.array(verts, dtype=np.float64),
                           faces=np.array(faces, dtype=np.int64),
                           process=True)
    mesh.remove_unreferenced_vertices()
    mesh.fix_normals()
    return mesh


def _boundary_walls(cell_ok, top_idx, bot_idx, nx, ny):
    """Stitch vertical walls wherever a kept cell borders empty space.

    Walking every boundary edge of the kept-cell region - the outer rectangle
    and the opening alike - and bridging top to bottom is what makes the result
    manifold without special-casing the frame's hole.
    """
    faces = []

    def wall(p, q):
        """Quad from edge p->q on the top down to the same edge on the bottom."""
        t0, t1 = top_idx[p], top_idx[q]
        b0, b1 = bot_idx[p], bot_idx[q]
        faces.append((t0, b0, b1))
        faces.append((t0, b1, t1))

    for i in range(nx - 1):
        for j in range(ny - 1):
            if not cell_ok[i, j]:
                continue
            # Cell corners, counter-clockwise seen from +Z.
            #   (i,j) -> (i+1,j) -> (i+1,j+1) -> (i,j+1)
            # An edge is on the boundary if the neighbouring cell is absent.
            if j == 0 or not cell_ok[i, j - 1]:
                wall((i, j), (i + 1, j))
            if i == nx - 2 or not cell_ok[i + 1, j]:
                wall((i + 1, j), (i + 1, j + 1))
            if j == ny - 2 or not cell_ok[i, j + 1]:
                wall((i + 1, j + 1), (i, j + 1))
            if i == 0 or not cell_ok[i - 1, j]:
                wall((i, j + 1), (i, j))

    return faces


def main():
    print("Building railroad frame relief...")
    print(f"  Design:  {cfg.DESIGN}")
    print(f"  Outer:   {cfg.OUTER_W}\" x {cfg.OUTER_H}\"")
    print(f"  Opening: {cfg.OPENING_W}\" x {cfg.OPENING_H}\"")
    print(f"  Face band: {cfg.FACE_WIDTH}\"  Stock: {cfg.STOCK_THICKNESS}\"")
    print(f"  Sample pitch: {cfg.SAMPLE_PITCH}\"")

    mesh = build()

    print(f"\n  Vertices: {len(mesh.vertices):,}")
    print(f"  Faces:    {len(mesh.faces):,}")
    print(f"  Watertight: {mesh.is_watertight}")
    print(f"  Winding consistent: {mesh.is_winding_consistent}")
    print(f"  Euler number: {mesh.euler_number}  (expect 0 for a torus)")
    print(f"  Volume: {mesh.volume:.3f} in^3")
    bounds = mesh.bounds
    print(f"  Bounds: {bounds[0].round(3)} -> {bounds[1].round(3)}")

    mesh.export(cfg.OUTPUT_STL)
    print(f"\n  Wrote {cfg.OUTPUT_STL}")


if __name__ == "__main__":
    main()
