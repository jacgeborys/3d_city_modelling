"""Trees standing in the LiDAR canopy but missing from trees_v2.npz (py -3.8, ~1 min) -> data/work/city/trees_extra.npy: x, y, height, crown radius.

Canopy = 0.5 m heights above ground (as in D:/QGIS/lidar/trees), 1 m grid; green or shaded on the 2025 photo, no building, no known tree. Example: the grove between Ilmet and Aleje Jerozolimskie.
"""
import sys, time
from pathlib import Path
import cv2
import numpy as np
import shapely
sys.path.insert(0, str(Path(__file__).resolve().parent))
import city_data as C
from city_fix_data import C0, D, R
t = time.time(); X0, Y0, X1, Y1 = -1790, -2480, 2210, 1840; G = np.load(D / "heights_1m.npy", mmap_mode="r"); a, b = int(X0 - (C0[0] - R - 200)), int(Y0 - (C0[1] - R - 200)); h = np.nan_to_num(np.array(G[b:b + Y1 - Y0, a:a + X1 - X0]))[::-1].copy()
px = lambda p: np.round((np.asarray(p)[:, :2] - (X0, Y1)) * (16, -16)).astype(np.int32); no = np.zeros(h.shape, np.uint8)
for g in shapely.get_parts(C.layer("BUBD_A")[0]):
    x0, y0, x1, y1 = g.bounds
    if x1 > X0 and x0 < X1 and y1 > Y0 and y0 < Y1: cv2.fillPoly(no, [px(g.exterior.coords)], 1, shift=4)
no = cv2.dilate(no, np.ones((5, 5), np.uint8)); T = np.load(D / "trees_v2.npz")
for (x, y, _), r in zip(T["xyz"], T["r"]):
    if X0 < x < X1 and Y0 < y < Y1: cv2.circle(no, (int(x - X0), int(Y1 - y)), int(round(r + 1.2)), 1, -1)
q = np.load(D / "green_1m.npy"); green = np.zeros(h.shape, np.uint8); K = np.load(D / "asphalt.npz"); top = float(K["y1"]); i = int(round(top - Y1)); v = q[max(i, 0):max(i, 0) + h.shape[0], :h.shape[1]]; green[:v.shape[0], :v.shape[1]] = v; green = cv2.dilate(green, np.ones((3, 3), np.uint8))
c = ((h > 3.5) & (h < 32) & (no == 0) & (green > 0)).astype(np.uint8); c = cv2.morphologyEx(c, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))); n, lab, st, _ = cv2.connectedComponentsWithStats(c); c[(st[:, 4] < 10)[lab]] = 0
s = cv2.GaussianBlur(np.where(c > 0, h, 0).astype(np.float32), (0, 0), 1.2); dt = cv2.distanceTransform(c, cv2.DIST_L2, 5); peak = (s >= cv2.dilate(s, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) - 1e-6) & (c > 0); y, x = np.nonzero(peak); o = np.argsort(-h[y, x]); keep = np.zeros(c.shape, np.uint8); out = []
for k in o:
    if keep[y[k], x[k]]: continue
    z = float(h[max(0, y[k] - 1):y[k] + 2, max(0, x[k] - 1):x[k] + 2].max()); r = float(np.clip(.16 * z + 1., 1.8, 4.2)); cv2.circle(keep, (int(x[k]), int(y[k])), int(round(r * 1.1)), 1, -1); out.append((X0 + x[k] + .5, Y1 - y[k] - .5, z, r))
out = np.array(out, np.float32); np.save(D / "trees_extra.npy", out); g = (out[:, 0] > -110) & (out[:, 0] < -10) & (out[:, 1] > -92) & (out[:, 1] < -46)
print("trees added", len(out), "of", int(((T["xyz"][:, 0] > X0) & (T["xyz"][:, 0] < X1) & (T["xyz"][:, 1] > Y0) & (T["xyz"][:, 1] < Y1)).sum()), "known here; canopy m2", int(c.sum()), "grove by Ilmet", int(g.sum()), "heights", np.percentile(out[:, 2], [10, 50, 90]).round(1), "s", round(time.time() - t))
