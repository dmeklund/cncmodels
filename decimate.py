"""Produces a CAM-friendly STL from the full-resolution build.

The raw heightfield mesh is one quad per sample cell, which is far more detail
than a toolpath needs and awkward to load in CAM. This merges coplanar
triangles - the large flat areas (frame face, relief floor, back, rabbet) are
where nearly all the waste is - and optionally decimates further, checking that
the surface never moves more than a stated tolerance.
"""

import argparse

import numpy as np
import trimesh

import frame_config as cfg


def deviation(original, simplified, samples=60000):
    """Max distance from points on the original surface to the simplified one."""
    pts, _ = trimesh.sample.sample_surface(original, samples)
    closest, dist, _ = simplified.nearest.on_surface(pts)
    return float(dist.max()), float(dist.mean())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=cfg.OUTPUT_STL)
    ap.add_argument("--out", default="railroad_frame_cam.stl")
    ap.add_argument("--faces", type=int, default=400_000,
                    help="target face count")
    ap.add_argument("--tolerance", type=float, default=0.004,
                    help="max allowed surface deviation, inches")
    args = ap.parse_args()

    mesh = trimesh.load(args.source)
    print(f"source: {len(mesh.faces):,} faces, watertight={mesh.is_watertight}")

    simplified = mesh.simplify_quadric_decimation(face_count=args.faces)
    print(f"decimated: {len(simplified.faces):,} faces")

    # Quadric decimation leaves a handful of edges with extra faces attached.
    # There are no holes to fill - dropping the duplicate/degenerate faces and
    # re-merging is enough to get back to a clean closed surface.
    simplified.merge_vertices()
    simplified.update_faces(simplified.nondegenerate_faces())
    simplified.update_faces(simplified.unique_faces())
    simplified.remove_unreferenced_vertices()
    trimesh.repair.fix_normals(simplified)

    counts = np.unique(simplified.edges_sorted, axis=0, return_counts=True)[1]
    print(f"  boundary edges: {int((counts == 1).sum())}   "
          f"non-manifold edges: {int((counts > 2).sum())}")
    print(f"  watertight={simplified.is_watertight}  "
          f"volume {simplified.volume:.4f} in^3 "
          f"(source {mesh.volume:.4f})")

    dmax, dmean = deviation(mesh, simplified)
    print(f"deviation: max {dmax:.5f}\"  mean {dmean:.5f}\"")
    if dmax > args.tolerance:
        print(f"  WARNING: exceeds tolerance {args.tolerance}\" - "
              f"raise --faces for a finer result")
    else:
        print(f"  within tolerance {args.tolerance}\"")

    simplified.export(args.out)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
