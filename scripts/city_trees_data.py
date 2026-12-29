"""Tree list with realistic crowns (py -3.8, ~20 s): data/work/city/trees_v2.npz from scatter.npz and trees_keep.npy.

The old list has a point every 6 m, so tall trees became narrow columns. Here the tallest trees claim room for a full crown and drop the points under it.
Positions, heights and colours are measured; crown widths and species are invented.
"""
import time
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
D = Path(__file__).resolve().parents[1] / "data/work/city"; t0 = time.time(); rng = np.random.default_rng(21)
t = np.load(D / "scatter.npz")["trees"][np.load(D / "trees_keep.npy")]; h = t[:, 3]
r = np.clip(h * .34, 1.6, 7.4) * rng.uniform(.80, 1.18, len(t)); tree = cKDTree(t[:, :2]); alive = np.ones(len(t), bool)
for i in np.argsort(-h * rng.uniform(.85, 1.15, len(t))):
    if alive[i]:
        n = np.array(tree.query_ball_point(t[i, :2], r[i] * 1.12)); alive[n[n != i]] = False
q = t[alive]; r = r[alive]; h = h[alive]; dark = q[:, 4:7].mean(1)
near = cKDTree(q[:, :2]); crowd = np.array([len(x) for x in near.query_ball_point(q[:, :2], 14)])
kind = np.where((rng.random(len(q)) < np.where(dark < .27, .16, .04)) & (h > 6), 3, rng.choice(3, len(q), p=[.45, .35, .20]))      # 0 lime / maple, 1 loose, 2 upright, 3 conifer
r = np.where(kind == 3, np.minimum(r, h * .20), np.where(kind == 2, r * .80, r))
np.savez(D / "trees_v2.npz", xyz=q[:, :3], h=h, r=r.astype(np.float32), rgb=q[:, 4:7], kind=kind.astype(np.int8))
print(len(t), "->", len(q), "trees; crown width / height", np.percentile(2 * r / h, [10, 50, 90]).round(2), "neighbours in 14 m", np.median(crowd), "kinds", np.bincount(kind), round(time.time() - t0), "s")
