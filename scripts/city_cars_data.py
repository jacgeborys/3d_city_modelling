"""Every vehicle on the 2025 aerial photo of the centre (py -3.8, GPU): YOLOv8 aerial detector on 10 cm tiles.

  py -3.8 -W ignore scripts/city_cars_data.py      -> data/work/city/cars_2025.npy: x, y, length, width, heading (rad), large 0/1, confidence, r, g, b
  py -3.8 -W ignore scripts/city_cars_data.py fleet      -> cars_real.npy: x, y, yaw, kind (0 car, 1 suv, 2 van, buses are hardly found: they stay simulated), r, g, b, for the still pictures
The box does not tell front from back: driving direction comes from OSM one-way tags, on two-way streets from keeping to the right; parked cars off the road stay as they are.
"""
import sys, time
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import city_paint_data as P
S, OV = 100., 10.


def load(a):
    import cv2
    im = P.ortho(a[0], a[1], a[0] + S + OV, a[1] + S + OV, .1); return a, im[..., ::-1].copy()


def fleet():
    import shapely, city_traffic as T, city_data as C
    from scipy.spatial import cKDTree
    T.CX0, T.CY0, T.R = 100., -400., 2600.; v = np.load(P.D / "cars_2025.npy").astype(float); v = v[v[:, 6] > .32]; pt = shapely.points(v[:, :2]); inside = np.zeros(len(v), bool); inside[np.unique(shapely.STRtree(pt).query(C.layer("BUBD_A")[0], predicate="contains")[1])] = True; v = v[~inside & ~shapely.contains(shapely.Polygon(P.SITE), pt[:])]
    p, t, one = T.osm_points(); tree = cKDTree(p); yaw = v[:, 4].copy(); u = np.c_[np.cos(yaw), np.sin(yaw)]; n = [0, 0]
    for i, near in enumerate(tree.query_ball_point(v[:, :2], 14)):
        near = [j for j in near if abs(u[i] @ t[j]) > .88]
        if not near: continue
        j = min(near, key=lambda j: np.hypot(*(p[j] - v[i, :2]))); d = v[i, :2] - p[j]; side = t[j][0] * d[1] - t[j][1] * d[0]; way = one[j] if one[j] else (-1 if side > 0 else 1); n[one[j] != 0] += 1
        if (u[i] @ t[j]) * way < 0: yaw[i] += np.pi
    L = v[:, 2]; kind = np.where((L > 5.8) | (v[:, 5] > 0) & (L > 5.2), 2, np.where(v[:, 3] > 2.24, 1, 0)); c = (v[:, 7:10] / 255) ** 2.2; m = c.mean(1, keepdims=True); c = np.clip(m + (c - m) * 1.25, .012, .82); np.save(P.D / "cars_real.npy", np.c_[v[:, :2], yaw, kind, c].astype(np.float32)); print("vehicles", len(v), "kinds", np.bincount(kind).tolist(), "direction from two-way / one-way streets", n)


if __name__ == "__main__" and sys.argv[1:] == ["fleet"]: fleet(); sys.exit()

if __name__ == "__main__":
    from ultralytics import YOLO
    from scipy.spatial import cKDTree
    import shapely
    t = time.time(); A, tr = P.roads(); x0, y0, x1, y1 = P.BOX; jobs = [(x, y) for x in np.arange(x0, x1, S) for y in np.arange(y0, y1, S) if len(tr.query(shapely.box(x, y, x + S + OV, y + S + OV)))]; m = YOLO(str(P.ROOT / "yolov8s-obb.pt")); keep = [i for i, s in m.names.items() if s in ("small vehicle", "large vehicle")]; big = [i for i, s in m.names.items() if s == "large vehicle"]; out = []
    with ProcessPoolExecutor(5) as ex:
        it = iter(ex.map(load, jobs, chunksize=4)); batch = []
        while True:
            q = next(it, None)
            if q is not None and q[1].any(): batch.append(q)
            if batch and (len(batch) == 4 or q is None):
                for (a, im), r in zip(batch, m.predict([b[1] for b in batch], conf=.25, imgsz=1120, verbose=False, half=True)):
                    if r.obb is None: continue
                    for (cx, cy, w, h, an), c, p in zip(r.obb.xywhr.cpu().numpy(), r.obb.cls.cpu().numpy().astype(int), r.obb.conf.cpu().numpy()):
                        if c not in keep: continue
                        if w < h: w, h, an = h, w, an + np.pi / 2
                        L, W = w * .1, h * .1
                        if not (2.6 < L < 34 and 1.1 < W < 4): continue
                        k = np.linspace(-.28, .28, 7) * w; ij = np.clip(np.c_[cy + np.sin(an) * k, cx + np.cos(an) * k].astype(int), 0, len(im) - 1); z = im[ij[:, 0], ij[:, 1]][:, ::-1]; col = np.median(z[z.mean(1) >= np.median(z.mean(1))], 0); out.append((a[0] + cx * .1, a[1] + S + OV - cy * .1, L, W, -an, float(c in big), p, *col))
                batch = []
            if q is None: break
    o = np.array(out); o = o[np.argsort(-o[:, 6])]; k = np.ones(len(o), bool); T = cKDTree(o[:, :2])
    for i, j in T.query_pairs(1.6): k[max(i, j)] = False
    o = o[k]; np.save(P.D / "cars_2025.npy", o.astype(np.float32)); print("tiles", len(jobs), "vehicles", len(o), "large", int(o[:, 5].sum()), "s", round(time.time() - t))
