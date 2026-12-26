"""Ground along the W-Z route from the 2025 LiDAR (py -3.8, QGIS pdal.exe): the 20 m terrain grid smears the cuttings at both tunnel mouths.

  py -3.8 -W ignore scripts/city_wz_data.py        -> data/work/city/wz.npz: 1 m heights (z) over whole 20 m terrain cells (cells), blended into the old terrain at the rim
"""
import glob, json, os, struct, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import shapely, shapely.wkt
from scipy.ndimage import distance_transform_edt, map_coordinates, median_filter
from shapely.geometry import LineString
ROOT = Path(__file__).resolve().parents[1]; D = ROOT / "data/work/city"; OX, OY, Z0 = 636409., 487105., 113.961
AXIS = np.array([[770, 1503], [850, 1519], [996, 1540], [1043, 1547], [1056, 1549], [1171, 1564], [1221, 1584], [1266, 1614], [1356, 1681], [1385, 1702]], float)      # BDOT10k road axis
BANK = np.array([[1665, 1478], [1568, 1568], [1470, 1678], [1377, 1796], [1292, 1919]], float)      # left bank of the Vistula: quay and boulevards

if __name__ == "__main__":
    line = LineString(AXIS); bank = LineString(BANK); area = line.buffer(80).union(bank.buffer(95)).simplify(2); river = shapely.intersection(shapely.box(*area.bounds), shapely.union_all([shapely.Polygon(q["rings"][0]).buffer(0) for q in json.loads((D / "water.json").read_text())["water"] if shapely.Polygon(q["rings"][0]).buffer(0).area > 1e6])); W = shapely.wkt.dumps(shapely.transform(area, lambda a: a + (OX, OY)), rounding_precision=1); b = area.bounds; F = []
    for f in sorted(glob.glob(str(ROOT / "data/raw/lidar_2025*/*.laz"))):
        x1, x0, y1, y0 = struct.unpack("<4d", open(f, "rb").read(240)[179:211])
        if x1 - OX > b[0] and x0 - OX < b[2] and y1 - OY > b[1] and y0 - OY < b[3]: F.append(f)
    P = []
    with tempfile.TemporaryDirectory() as t:
        def cut(f):
            o = os.path.join(t, os.path.basename(f)[:-4] + ".las"); p = [{"type": "readers.las", "filename": f}, {"type": "filters.crop", "polygon": W}, {"type": "writers.las", "filename": o, "minor_version": 2, "dataformat_id": 0, "scale_x": .01, "scale_y": .01, "scale_z": .01, "offset_x": OX, "offset_y": OY, "offset_z": 0}]
            r = subprocess.run([r"C:\Program Files\QGIS 3.28.3\bin\pdal.exe", "pipeline", "--stdin", "--stream"], input=json.dumps(p).encode(), capture_output=True); assert r.returncode == 0, r.stderr.decode()[:300]
            d = open(o, "rb").read(); s, = struct.unpack("<I", d[96:100]); n, = struct.unpack("<I", d[107:111]); a = np.frombuffer(d, np.dtype([("x", "<i4"), ("y", "<i4"), ("z", "<i4"), ("i", "<u2"), ("f", "u1"), ("c", "u1"), ("r", "V4")]), n, s); a = a[np.isin(a["c"] & 31, (2,))]
            return np.c_[a["x"] * .01, a["y"] * .01, a["z"] * .01 - Z0]
        with ThreadPoolExecutor(4) as e: P = np.concatenate(list(e.map(cut, F)))
    T = np.load(D / "terrain.npz"); dem, st, h, c = T["dem"], float(T["step"]), float(T["half"]), T["centre"]; west, south = c[0] - h, c[1] - h; n = int(st)
    i0, i1 = int((b[0] - west) // st), int((b[2] - west) // st) + 1; j0, j1 = int((b[1] - south) // st), int((b[3] - south) // st) + 1
    cells = np.array([(i, j) for i in range(i0, i1) for j in range(j0, j1) if line.distance(shapely.box(west + i * st, south + j * st, west + (i + 1) * st, south + (j + 1) * st)) < 32 and west + i * st > 770 and west + (i + 1) * st < 1400 or bank.distance(shapely.box(west + i * st, south + j * st, west + (i + 1) * st, south + (j + 1) * st)) < 55 and west + (i + 1) * st < 1685 and south + (j + 1) * st < 1922])
    gx, gy = np.meshgrid(west + i0 * st + np.arange((i1 - i0) * n + 1), south + j0 * st + np.arange((j1 - j0) * n + 1)); g = np.full(gx.shape, np.nan); k = np.round(P[:, :2] - (gx[0, 0], gy[0, 0])).astype(int); ok = (k >= 0).all(1) & (k[:, 0] < g.shape[1]) & (k[:, 1] < g.shape[0]); k, z = k[ok], P[ok, 2]
    o = np.lexsort((z, k[:, 0], k[:, 1])); k, z = k[o], z[o]; key = k[:, 1] * g.shape[1] + k[:, 0]; u, s, m = np.unique(key, return_index=True, return_counts=True); g.ravel()[u] = z[s + m // 2]                    # median height of each metre
    near = np.isfinite(g); old = map_coordinates(dem, [(gy - south) / st, (gx - west) / st], order=1) - .15; hole, (a, e) = distance_transform_edt(~near, return_indices=True); g = g[a, e]; shapely.prepare(river); wet = shapely.contains_xy(river, gx, gy); g[wet & (hole > 1.5)] = -40.; hole[wet] = 0      # river bed: no returns there
    mask = np.zeros(((j1 - j0) * n, (i1 - i0) * n), bool); [mask.__setitem__((slice((j - j0) * n, (j - j0 + 1) * n), slice((i - i0) * n, (i - i0 + 1) * n)), True) for i, j in cells]
    out = np.ones(g.shape, bool); inside = np.zeros(g.shape, bool); inside[:-1, :-1] |= mask; inside[1:, :-1] |= mask; inside[:-1, 1:] |= mask; inside[1:, 1:] |= mask; core = np.ones(g.shape, bool); core[:-1, :-1] &= mask; core[1:, :-1] &= mask; core[:-1, 1:] &= mask; core[1:, 1:] &= mask; core[0] = core[-1] = False; core[:, 0] = core[:, -1] = False
    r = np.clip(distance_transform_edt(core) / 9., 0, 1); r = r * r * (3 - 2 * r); g = old + (np.clip(median_filter(g, 3), -40, 0) - old) * r
    # quay steps run along the bank: averaging 14 m along it removes the stair pattern of the 1 m grid and keeps the edges across it
    d = np.full(g.shape, 1e9); tx, ty = np.zeros(g.shape), np.zeros(g.shape)
    for a, b in zip(BANK[:-1], BANK[1:]):
        t = (b - a) / np.hypot(*(b - a)); s = np.clip((gx - a[0]) * t[0] + (gy - a[1]) * t[1], 0, np.hypot(*(b - a))); e = np.hypot(gx - a[0] - s * t[0], gy - a[1] - s * t[1]); n_ = e < d; d[n_] = e[n_]; tx[n_], ty[n_] = t
    k = np.arange(-9, 10); wk = np.exp(-(k / 5.) ** 2 / 2); wk /= wk.sum(); m = sum(w * map_coordinates(g, [gy - gy[0, 0] + ty * j, gx - gx[0, 0] + tx * j], order=1, mode="nearest") for j, w in zip(k, wk)); road = np.full(g.shape, 1e9)
    for a, b in zip(AXIS[:-1], AXIS[1:]): t = b - a; s = np.clip(((gx - a[0]) * t[0] + (gy - a[1]) * t[1]) / (t @ t), 0, 1); road = np.minimum(road, np.hypot(gx - a[0] - s * t[0], gy - a[1] - s * t[1]))
    f = np.clip((62 - d) / 10, 0, 1) * np.clip((road - 16) / 8, 0, 1) * r; g = g + (m - g) * f
    np.savez(D / "wz.npz", z=g.astype(np.float32), x0=gx[0, 0], y0=gy[0, 0], mask=mask, cells=cells, step=st, west=west, south=south); print("WZ sheets", len(F), "ground points", len(P), "cells", len(cells), "largest gap m", round(float(hole[inside].max()), 1), "old minus LiDAR on the road p5/p95", np.percentile((old - g)[inside], [5, 95]).round(1))
