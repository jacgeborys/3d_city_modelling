"""Pick the buildings the automatic facades may replace (Blender, on the verified base scene).

  blender -b output/Warsaw_PZU.blend --python scripts/facade_auto_select.py -- OUT.json
A building qualifies when it has 3+ BDOT storeys, is not a reviewed block, and rays cast down at three interior
points reach only the plain BDOT context, inferred relief, terrain or trees, and no hand-built object's centre lies
inside it: reviewed blocks, onz_blocks windows, Q22, PZU, Twarda 4, the Palace and the ONZ survey models stay.
"""
import json
import os
import sys
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(bpy.data.filepath).resolve().parents[1]
PLAIN = ("Context | BDOT10k footprints", "Context | Aerial terrain", "ONZ | terrain, roads and tramways",
         "Warsaw | Architectural relief")   # relief is inferred (onz_relief.py); measured facades replace it


def inside(ring, x, y):
    hit = False
    for (ax, ay), (bx, by) in zip(ring, ring[1:]+ring[:1]):
        if (ay > y) != (by > y) and x < ax+(y-ay)*(bx-ax)/(by-ay):
            hit = not hit
    return hit


def interior_points(ring):
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    cx, cy = sum(xs)/len(xs), sum(ys)/len(ys)
    out = []
    for t in (0, .35, -.35):
        # Points on the horizontal line through the centroid, nudged towards the widest interior span.
        y = cy+t*(max(ys)-min(ys))*.5
        hits = sorted(ax+(y-ay)*(bx-ax)/(by-ay) for (ax, ay), (bx, by) in zip(ring, ring[1:]+ring[:1])
                      if (ay > y) != (by > y))
        spans = [(hits[i+1]-hits[i], (hits[i]+hits[i+1])/2) for i in range(0, len(hits)-1, 2)]
        if spans:
            out.append((max(spans)[1], y))
    return out or [(cx, cy)]


def first_solid(scene, dg, x, y):
    o, z = Vector((x, y, 600)), 0
    for _ in range(12):
        hit, loc, _, _, ob, _ = scene.ray_cast(dg, o, Vector((0, 0, -1)))
        if not hit:
            return None
        if ob.name.startswith("Canopy") or any(c.name.endswith("trees") for c in ob.users_collection):
            o = loc-Vector((0, 0, .05))
            continue
        return ob.name
    return None


def main():
    out = Path(sys.argv[sys.argv.index("--")+1])
    m = json.loads((ROOT/"output/diagnostics"/os.environ.get("FACADE_MANIFEST", "Warsaw_visible_manifest.json")).read_text())
    reviewed = set(m["reviewed_block_ids"])
    scene = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    # Centres of hand-built objects: a footprint containing one is hand-built even where rays slip past it.
    centres = []
    for o in scene.objects:
        if o.type == "MESH" and len(o.data.polygons) >= 300 and o.name not in PLAIN and not o.name.startswith(("Canopy", "Warsaw | Architectural relief")):
            pts = [o.matrix_world@Vector(c) for c in o.bound_box]
            centres.append((sum(p.x for p in pts)/8, sum(p.y for p in pts)/8, o.name))
    keep, why, notes = [], {}, {}
    for fid, floors, rings, *_ in m["buildings"]:
        ring = [tuple(p) for p in rings[0][0]]
        if ring[0] == ring[-1]:
            ring = ring[:-1]
        reason = None
        if fid in reviewed:
            reason = "reviewed"
        elif floors < 3:
            reason = "under 3 storeys"
        else:
            for x, y in interior_points(ring):
                name = first_solid(scene, dg, x, y)
                if name is not None and name not in PLAIN:
                    reason = "hand-built: "+name
                    break
        if not reason:
            for x, y, name in centres:
                if inside(ring, x, y):
                    reason = "hand-built: "+name
                    break
        if reason:
            why[reason] = why.get(reason, 0)+1
            notes[fid] = reason
        else:
            keep.append(fid)
    out.write_text(json.dumps(dict(fids=keep, skipped=why, reasons=notes), indent=1))
    print("SELECT", len(keep), "of", len(m["buildings"]), sorted(why.items(), key=lambda r: -r[1])[:12], flush=True)


main()
