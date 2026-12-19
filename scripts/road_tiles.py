"""Local Warsaw SKJZ_L queries and strip geometry. EPSG:2180, metres.

Run standalone with a new JSON path for the two 500 m mesh checks.
Coordinates returned by read_links are relative to the requested centre.
"""
import json
import os
from pathlib import Path
import sqlite3
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DB = Path(os.getenv("WARSAW_BDOT", "D:/QGIS/bdot_basemap/Warszawa"))


def read_links(centre, size=500, padding=40):
    x, y = centre
    r = size/2 + padding
    path = next(DB.glob("*__OT_SKJZ_L.gpkg"))
    db = sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)
    try:
        if db.execute("SELECT srs_id FROM gpkg_contents WHERE table_name='OT_SKJZ_L'").fetchone() != (2180,):
            raise ValueError("Expected EPSG:2180")
        query = """SELECT a.id, geometria, SZEROKOSCNAWIERZCHNI, POLOZENIE, ULICANAZWA1
                   FROM rtree_OT_SKJZ_L_geometria b CROSS JOIN OT_SKJZ_L a ON a.id=b.id
                   WHERE b.maxx>=? AND b.minx<=? AND b.maxy>=? AND b.miny<=?
                   ORDER BY a.id"""
        for fid, blob, width, level, name in db.execute(query, (x-r, x+r, y-r, y+r)):
            if blob[:4] != b'GP\x00\x03' or blob[40:45] != b'\x01\x02\x00\x00\x00':
                raise ValueError(f"Unexpected SKJZ_L geometry {fid}")
            pts = np.frombuffer(blob, "<d", offset=49).reshape(-1, 2) - centre
            yield fid, pts, width, level, name
    finally:
        db.close()


def terrain(area):
    folder = ROOT/"data/work"/area
    box = json.loads((folder/"box.json").read_text())
    grid = np.load(folder/"dtm_1m.npy", mmap_mode="r")
    if grid.shape != (701, 701):
        raise ValueError("Expected a 700 m DTM sampled at 1 m")

    def height(xy):
        uv = np.asarray(xy)+350
        if np.any((uv < 0) | (uv > 700)):
            raise ValueError("Outside local DTM")
        i, j = np.minimum(uv.astype(int), 699).T
        a, b = uv.T - [i, j]
        return (1-b)*((1-a)*grid[j,i]+a*grid[j,i+1])+b*((1-a)*grid[j+1,i]+a*grid[j+1,i+1])

    return (box["X"], box["Y"]), height


def corridor(links, origin, axis, height, start, stop):
    """Sample a connected run in a local frame, for blocks without switchbacks.
    Split at sharp bends or junctions before calling. Refuse gaps in the source.
    """
    normal = np.array([-axis[1], axis[0]])
    chunks = []
    for _, pts, width, level, _ in links:
        if not width or level != "na powierzchni gruntu":
            raise ValueError("Missing width or non-surface road")
        local = (pts-origin) @ np.column_stack((axis, normal))
        if local[0,0] > local[-1,0]:
            local = local[::-1]
        if np.any(np.diff(local[:,0]) <= 0):
            raise ValueError("Split at bend")
        chunks.append((local, width))
    chunks.sort(key=lambda c:c[0][0,0])
    for (a,_),(b,_) in zip(chunks,chunks[1:]):
        if np.linalg.norm(a[-1]-b[0]) > .01:
            raise ValueError("Disconnected road geometry")
    t,d = np.vstack([p for p,w in chunks]).T
    if start < t.min() or stop > t.max():
        raise ValueError("Road does not span requested stations")
    stations = np.linspace(start,stop,1+int(np.ceil(stop-start)))
    offsets = np.interp(stations,t,d)
    widths = np.interp(stations,t,np.concatenate([np.full(len(p),w) for p,w in chunks]))
    xy = origin+np.outer(stations,axis)+np.outer(offsets,normal)
    z = np.median([height(xy+shift*normal) for shift in (-1,0,1)],axis=0)
    grade = np.convolve(np.pad(z,4,mode="edge"),np.ones(9)/9,mode="valid")
    return stations, offsets, widths, grade


def strip(points, faces, left, right, slot=0):
    """Share each cross section between adjacent quads, with upward normals."""
    if len(left) != len(right):
        raise ValueError("Unpaired edges")
    start = len(points)
    for i, (a, b) in enumerate(zip(left, right)):
        k = start + 2*i
        points.extend((a, b))
        if i:
            faces.append(((k-2, k, k+1, k-1), slot))


def clip(poly, radius):
    # Clip after widening. Adjacent tiles meet on the same border, including
    # for centre lines outside a tile whose parking-side edge enters it.
    for axis, sign in ((0,1), (0,-1), (1,1), (1,-1)):
        if not poly:
            break
        out = []
        a = poly[-1]
        for b in poly:
            u, v = sign*a[axis]-radius, sign*b[axis]-radius
            if u*v < 0:
                out.append(a+(b-a)*u/(u-v))
            if v <= 0:
                out.append(b)
            a = b
        poly = out
    return poly


def context_tile(centre, height, size=500):
    """Coarse surface-only mesh. Keep grade-separated links out of the DTM."""
    points, faces, used, skipped = [], [], set(), []
    for fid, pts, width, level, _ in read_links(centre, size):
        if level != "na powierzchni gruntu" or not width:
            skipped.append(fid)
            continue
        for a, b in zip(pts, pts[1:]):
            delta = b-a
            length = np.linalg.norm(delta)
            if length < .01:
                continue
            n = np.array([-delta[1],delta[0]]) * (.5*width/length)
            # Subdivide before clipping so spacing is independent of tile origin.
            centres = np.linspace(a,b,1+int(np.ceil(length/8)))
            verts, quads = [], []
            strip(verts,quads,centres-n,centres+n)
            for idx, _ in quads:
                poly = clip([verts[i] for i in idx], size/2)
                if len(poly) >= 3:
                    used.add(fid)
                    faces.append(tuple(range(len(points), len(points)+len(poly))))
                    points.extend(poly)
    if not points:
        return np.empty((0,3)), [], used, skipped
    xy = np.array(points)
    return np.column_stack((xy,height(xy))), faces, used, skipped


def check(area):
    centre, height = terrain(area)
    xyz, faces, used, skipped = context_tile(centre, height)
    assert used and np.isfinite(xyz).all() and np.abs(xyz[:,:2]).max() <= 250.00001
    for face in faces:
        x,y = xyz[list(face),:2].T
        assert x@np.roll(y,-1) > y@np.roll(x,-1)
    # Rebuild two pairs of adjacent half-size tiles against the same DTM.
    seams = []
    for axis in (0,1):
        borders = []
        for sign in (-1,1):
            offset = np.zeros(2)
            offset[axis] = sign*125
            mesh,_,_,_ = context_tile(np.array(centre)+offset,lambda p:height(p+offset),250)
            mesh[:,:2] += offset
            borders.append(np.unique(mesh[abs(mesh[:,axis])<1e-6].round(5),axis=0))
        assert len(borders[0]) and np.array_equal(*borders), (area,axis)
        seams.append(len(borders[0]))
    return dict(centre=centre, tile_m=500, surface_links=len(used),
                vertices=len(xyz), faces=len(faces), matched_seam_vertices_xy=seams,
                excluded_in_padded_query=skipped)


if __name__ == "__main__":
    report = {name:check(name) for name in ("zol","onz")}
    with Path(sys.argv[1]).open("x") as file:
        json.dump(report, file, indent=2)
    print(report)
