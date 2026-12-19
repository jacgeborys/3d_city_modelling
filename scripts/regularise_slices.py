"""Regularise stacked LiDAR slices against BDOT10k footprints (official outlines).
Per slice polygon P:
  1. footprints mostly inside P (>=60 % of their area) -> union U; if P ~ U (sym.diff < 12 % of P) -> use U exactly.
  2. else clip P to the union of touching footprints (+0.3 m) and snap edges to the dominant building directions
     (edges within 20 deg of theta / theta+90 are rotated to it, vertices recomputed as line intersections).
Usage: python -I regularise_slices.py NAME [footprints.shp] -> data/work/NAME/slices_reg.json (same format as slices.json)"""
import sys, json, math, numpy as np, geopandas as gpd
from shapely.geometry import Polygon, MultiPolygon, box as sbox
from shapely.ops import unary_union
from shapely.strtree import STRtree
name = sys.argv[1]; shp = sys.argv[2] if len(sys.argv) > 2 else "D:/QGIS/BODT10k/budynki.shp"
W = f"D:/QGIS/flight_animation/data/work/{name}/"; B = json.load(open(W + "box.json")); X, Y = B["X"], B["Y"]; h = 360
fp = gpd.read_file(shp, bbox=(X - h, Y - h, X + h, Y + h)).geometry
FP = [g.buffer(0) for g in fp.translate(-X, -Y) if g is not None and g.area > 4]
tree = STRtree(FP); MARG = 2.0

def dom_angle(polys):
    """length-weighted dominant edge direction modulo 90 deg"""
    s = c = 0.0
    for p in polys:
        for ring in [p.exterior] + list(p.interiors):
            xy = np.asarray(ring.coords)
            d = np.diff(xy, axis=0); L = np.hypot(d[:, 0], d[:, 1]); a = np.arctan2(d[:, 1], d[:, 0]) * 4
            s += float((L * np.sin(a)).sum()); c += float((L * np.cos(a)).sum())
    return math.atan2(s, c) / 4

def snap_ring(xy, th, tol=math.radians(20)):
    xy = np.asarray(xy)[:-1]; n = len(xy)
    if n < 4: return None
    lines = []
    for i in range(n):
        p, q = xy[i], xy[(i + 1) % n]; d = q - p; L = math.hypot(*d)
        if L < 1e-6: continue
        a = math.atan2(d[1], d[0]); m = (p + q) / 2
        rel = (a - th) % (math.pi / 2)
        if rel < tol: a = a - rel
        elif rel > math.pi / 2 - tol: a = a + (math.pi / 2 - rel)
        lines.append((m, np.array([math.cos(a), math.sin(a)]), L))
    out = []
    k = len(lines)
    for i in range(k):
        (m1, d1, _), (m2, d2, _) = lines[i - 1], lines[i]
        cr = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(cr) < 0.17:  # nearly parallel consecutive edges: keep midpoint between them
            out.append(tuple(m2 - d2 * lines[i][2] / 2))   # start point of edge i
            continue
        t = ((m2[0] - m1[0]) * d2[1] - (m2[1] - m1[1]) * d2[0]) / cr
        out.append(tuple(m1 + d1 * t))
    return out if len(out) >= 3 else None

def snap(p, th):
    if p.geom_type == "MultiPolygon": return unary_union([snap(q, th) for q in p.geoms])
    ext = snap_ring(p.exterior.coords, th)
    if ext is None: return p
    holes = [r for r in (snap_ring(i.coords, th) for i in p.interiors) if r]
    q = Polygon(ext, holes).buffer(0)
    # reject snaps that move the outline too much (self-intersections / spikes)
    if q.is_empty or abs(q.area - p.area) > 0.08 * p.area + 2 or q.symmetric_difference(p).area > 0.6 * p.length + 4: return p
    return q

def to_list(g):
    return [g] if g.geom_type == "Polygon" else [q for q in getattr(g, "geoms", []) if q.geom_type == "Polygon"]

S = json.load(open(W + "slices.json")); stat = dict(exact=0, snapped=0, raw=0, nofp=0)
cache = {}
for sl in S["slices"]:
    newp = []
    for P in sl["polys"]:
        poly = Polygon(P["ext"], P["holes"]).buffer(0)
        if poly.is_empty: continue
        idx = tree.query(poly)
        touch = [FP[i] for i in idx if FP[i].intersection(poly).area > 1.0]
        if not touch:
            g = poly.simplify(0.5); stat["nofp"] += 1
        else:
            # LiDAR outlines are ~1-1.5 m wider than BDOT (balconies, eaves): match within a 2 m band
            pb = poly.buffer(MARG, join_style=2)
            inside = [f for f in touch if f.intersection(pb).area >= 0.85 * f.area]
            U = unary_union(inside) if inside else None
            # one-sided: the slice may be WIDER than BDOT (balconies) but not narrower (else roof steps become walls)
            if U is not None and poly.difference(U.buffer(MARG, join_style=2)).area < 0.04 * poly.area and U.difference(poly.buffer(0.6, join_style=2)).area < 0.03 * U.area:
                g = U; stat["exact"] += 1
            else:
                Ut = unary_union(touch)
                th = dom_angle(to_list(Ut))
                c = poly.intersection(Ut.buffer(0.3, join_style=2)).buffer(0)
                c = c.buffer(0.6, join_style=2).buffer(-0.6, join_style=2).simplify(0.6)
                g2 = snap(c, th) if not c.is_empty else c
                stat["snapped" if g2 is not c else "raw"] += 1; g = g2
        for q in to_list(g.buffer(0)):
            if q.area < 6: continue
            f = lambda cs: [[round(x, 2), round(y, 2)] for x, y in cs][:-1]
            newp.append(dict(ext=f(q.exterior.coords), holes=[f(r.coords) for r in q.interiors if Polygon(r).area > 8]))
    sl["polys"] = newp
json.dump(S, open(W + "slices_reg.json", "w"))
print("footprints", len(FP), "slices", len(S["slices"]), stat, "polys", sum(len(s["polys"]) for s in S["slices"]))
