"""Tile roofs of Karowa 31 and 31A for city_karowa.py: height grows with the distance from the eaves (py -3.8). Writes data/work/city/karowa.npz."""
import numpy as np, shapely
from scipy.spatial import Delaunay
import city_street_data as D

BOX = (1290, 1040, 1400, 1130)


def roof(poly, eave, slope, top):
    p = poly.buffer(.35, join_style=2); x0, y0, x1, y1 = p.bounds; X, Y = np.meshgrid(np.arange(x0, x1, .5), np.arange(y0, y1, .5)); q = np.c_[X.ravel(), Y.ravel()]; q = q[shapely.contains_xy(p.buffer(-.25), *q.T)]; e = p.exterior; rim = np.array([e.interpolate(d).coords[0] for d in np.arange(0, e.length, .5)] + list(e.coords)[:-1]); v = np.vstack([rim, q])
    t = Delaunay(v).simplices; c = v[t].mean(1); t = t[shapely.contains_xy(p.buffer(.01), *c.T)]; a, b, c = v[t].transpose(1, 0, 2); flip = (b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0] < 0; t[flip] = t[flip][:, ::-1]; d = np.array([e.distance(shapely.Point(s)) for s in v]); return np.c_[v, eave + np.minimum(d * slope, top)], t


if __name__ == "__main__":
    out = {}
    for g, a in D.osm(BOX):
        k = g.get("addr:housenumber")
        if g.get("building") and k in ("31", "31A"):
            p = D.polys(a)[0]
            if k == "31A": p = p.difference(shapely.LineString([(1345, 1069), (1351.8, 1066), (1371.1, 1058)]).buffer(1.5)); p = max(D.polys(p), key=lambda s: s.area)      # the white side wall stands 1.5 m inside the mapped line (LiDAR)
            p = p.simplify(.15); v, t = roof(p, .9, .62 if k == "31" else .85, 5.); r = np.array(shapely.geometry.polygon.orient(p).exterior.coords)[:-1]; out.update({f"P{k}": r, f"v{k}": v, f"t{k}": t}); print(k, len(r), "corners", len(t), "roof faces, top", round(v[:, 2].max(), 1))
    np.savez_compressed(D.D / "karowa.npz", **out)
