"""Hipped roofs of the Presidential Palace for city_towers6.py (py -3.8). Writes data/work/city/towers6.npz."""
import numpy as np, shapely
import city_street_data as D
from city_karowa_data import roof

S = dict(main=([(1211.6, 1169.6), (1234.7, 1126.1), (1256.7, 1140.1), (1234.0, 1183.5)], 10., .55, 4.2), south=([(1150.1, 1084.7), (1155.6, 1074.7), (1236.3, 1111.8), (1231.5, 1124.5)], 4.8, .62, 3.6), north=([(1126.6, 1126.5), (1211.5, 1170.8), (1207., 1181.), (1121.5, 1137.0)], 4.8, .62, 3.6),
         se=([(1232.5, 1125.3), (1237.2, 1111.2), (1251.4, 1119.4), (1245., 1133.)], 9.2, .35, 1.6), nw=([(1211., 1170.), (1234., 1183.), (1231.5, 1188.), (1220.4, 1188.1), (1207., 1181.)], 7.2, .35, 1.6))
if __name__ == "__main__":
    out = {}
    for k, (p, *a) in S.items(): p = shapely.geometry.polygon.orient(shapely.Polygon(p)); v, t = roof(p, *a); out.update({"P" + k: np.array(p.exterior.coords)[:-1], "v" + k: v, "t" + k: t}); print(k, len(t), "faces, top", round(v[:, 2].max(), 1))
    np.savez_compressed(D.D / "towers6.npz", **out)
