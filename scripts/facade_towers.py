"""Curtain-wall overlay data for the towers over 90 m that facade_auto.py skips (system Python).
The context tower mesh keeps its measured silhouette; this only measures, per BDOT wall, the LiDAR top
along the wall (0.8 m inside, every 1.5 m) so the builder can clip mullions and floor bands to it.
  python -I scripts/facade_towers.py TAG fid [fid ...]
  -> output/diagnostics/facade_towers_TAG.json
Floor pitch is (highest wall top - ground)/BDOT storeys, clipped to 3.2-4.4 m. Mullion spacing (1.5 m),
depths and glass tint are inferred.
"""
import json
import math
import sys

import numpy as np

import facade_auto as fa

STEP, INSET = 1.5, .8


def wall_tops(a, b, ground):
    L = math.dist(a, b)
    n = max(2, int(L/STEP)+1)
    t = np.linspace(0, 1, n)
    ux, uy = (b[0]-a[0])/L, (b[1]-a[1])/L
    nx, ny = -uy, ux                                   # ccw ring: inside is to the left
    x = a[0]+t*(b[0]-a[0])+nx*INSET
    y = a[1]+t*(b[1]-a[1])+ny*INSET
    z = fa.dsm(x, y)
    z = np.where(np.isfinite(z), z, ground)
    # A short median removes antennas and edge noise without flattening real steps.
    zm = np.array([np.median(z[max(0, i-1):i+2]) for i in range(n)])
    return [round(float(v), 2) for v in t*L], [round(float(v), 2) for v in zm]


def main():
    tag, fids = sys.argv[1], [int(a) for a in sys.argv[2:]]
    m = json.loads((fa.D/"Warsaw_visible_manifest.json").read_text())
    rows = {b[0]: b for b in m["buildings"]}
    out = []
    for fid in fids:
        b = rows[fid]
        ring = fa.ccw([tuple(p) for p in b[2][0][0]])
        if math.dist(ring[0], ring[-1]) < .01:
            ring = ring[:-1]
        ground, roof = fa.levels(ring)
        simple = fa.simplify(ring)
        walls, top = [], ground
        for i, (a, c) in enumerate(zip(simple, simple[1:]+simple[:1])):
            if math.dist(a, c) < 3:
                continue
            s, z = wall_tops(a, c, ground)
            top = max(top, max(z))
            walls.append(dict(index=i, a=list(a), b=list(c), s=s, z=z))
        floors = int(b[1])
        if floors < 15 or top-ground < 60:
            print(fid, "skipped: not a tower (floors %d, height %.0f)" % (floors, top-ground), flush=True)
            continue
        pitch = min(4.4, max(3.2, (top-ground)/floors))
        out.append(dict(fid=fid, floors=floors, ground=round(ground, 2), top=round(top, 2), pitch=round(pitch, 3),
                        ring=[list(p) for p in simple], bdot_ring=[list(p) for p in ring], walls=walls))
        print(fid, "floors", floors, "H %.1f" % (top-ground), "pitch %.2f" % pitch, "walls", len(walls), flush=True)
    (fa.D/f"facade_towers_{tag}.json").write_text(json.dumps(dict(towers=out)))
    print("towers", len(out), flush=True)


if __name__ == "__main__":
    main()
