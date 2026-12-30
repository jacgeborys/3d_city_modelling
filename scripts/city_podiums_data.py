"""Outlines (OSM) and measured height levels (LiDAR 2025) of podiums and low wings that were missing (found by city_podium_check.py), for city_podiums.py (py -3.8). Writes data/work/city/podiums.json.

  py -3.8 -W ignore scripts/city_podiums_data.py
"""
import json, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np, shapely
import city_towers8_data as T
D = T.D
SITES = dict(wfc=[(238, 49)], lim=[(470, -585)], spektrum=[(80, 165)], studioa=[(-618, -139)], studiob=[(-630, -118)], cosmo=[(234, 285)], kroch=[(-520, 366)], ibc=[(1113, -1674)], grz3=[(272, 430)], zlota=[(320, -200)], barbary=[(763, -606)])
TOPS = dict(wfc=(29.5,), lim=(17., 22.5), spektrum=(21.4,), studioa=(27.8, 85.1, 93.2, 103., 106.3), studiob=(27.8, 46.2, 57.8, 66.3), cosmo=(16.3,), kroch=(27.8,), ibc=(39.2, 47.3, 54.8, 59.), grz3=(9.3, 27.9), zlota=(26.8, 31.), barbary=(74.7, 78.2))
HOLES = dict(lim=5., zlota=0.)                                                   # courtyards: open where the surface lies this much under the lowest roof


def one(k):
    T.SITES, T.TOPS, T.ROOFS = SITES, TOPS, {}; k, q = T.one(k)
    if HOLES.get(k):
        F = T.unary_union([shapely.Polygon(p[0], p[1:]) for p in q["levels"][0]["polys"]])
        X, Y = T.grid_(F.bounds, .5); h = T.cv2.medianBlur(T.height(X, Y).astype(np.float32), 5); m = (h < q["levels"][0]["z"] - HOLES[k]) & shapely.contains_xy(F.buffer(-4), X, Y); m = T.cv2.morphologyEx(m.astype(np.uint8), T.cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
        g = T.unary_union([p for p in D.polys(T.trace(m, F.bounds[0], F.bounds[1], .5)) if p.area > 60]).simplify(1.)
        for l in q["levels"]: l["polys"] = T.ring_(T.unary_union([shapely.Polygon(p[0], p[1:]) for p in l["polys"]]).difference(g))
    if k == "grz3":                                                             # only the low garden wing; the block itself stays
        f = lambda i: T.unary_union([shapely.Polygon(p[0], p[1:]) for p in q["levels"][i]["polys"]]); g = f(0).difference(f(1).buffer(.2, join_style=2)).buffer(-.8, join_style=2).buffer(.8, join_style=2); q["levels"] = [dict(q["levels"][0], polys=T.ring_(T.unary_union([p for p in D.polys(g) if p.area > 60])))]
        q["plant"] = []
    if k in ("zlota", "spektrum"): q["plant"] = []                               # a tree and the overhang of the tower, not equipment
    return k, q


if __name__ == "__main__":
    out = {}
    with ProcessPoolExecutor(6) as e:
        for k, q in e.map(one, SITES): out[k] = q; print(f"{k:9s} {q['area']:6.0f} m2 g {q['ground']:5.1f}", " ".join(f"{l['z']:.1f}/{sum(shapely.Polygon(p[0], p[1:]).area for p in l['polys']):.0f}" for l in q["levels"]), "plant", len(q["plant"]), flush=True)
    (D.D / "podiums.json").write_text(json.dumps(out))
