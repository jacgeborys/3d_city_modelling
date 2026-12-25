"""City checker (py -3.8, under a minute, no Blender): looks for things that stand in the wrong place, prints counts and the worst spots.

Trees and cars against building footprints and asphalt, car headings against OSM one-way streets. Central 6 km sheet only. --fix drops the misplaced trees and parked cars from trees_v2.npz and traffic_v2.npz (run it after city_trees_data.py or city_traffic.py). Full list: output/diagnostics/city_check.json
"""
import json, sys, time
from pathlib import Path
import cv2
import numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0, str(Path(__file__).resolve().parent))
import city_traffic as T
D = T.D; t0 = time.time(); G = json.loads((D / "ground.json").read_text()); W, S, SIZE, N = G["sheets"]["core"]; K = N / SIZE
road = cv2.imdecode(np.fromfile(str(D / "ground_core.png"), np.uint8), cv2.IMREAD_UNCHANGED)[..., 2]
b = np.load(D / "buildings.npz"); xy, n = b["rv"][:, :2], b["rn"]; at = np.r_[0, np.cumsum(n)[:-1]]; house = np.zeros((N, N), np.uint8)
px = lambda p: np.c_[(p[:, 0] - W) * K, N - (p[:, 1] - S) * K]
q = px(xy)
for a, k in zip(at, n):
    c = q[a:a + k]
    if (c > 0).all() and (c < N).all(): cv2.fillPoly(house, [np.round(c * 16).astype(np.int32)], 1, shift=4)
deep = cv2.distanceTransform(house, cv2.DIST_L2, 3) / K                    # metres inside a footprint


def at_(im, p): i = px(p).astype(int); ok = ((i >= 0) & (i < N)).all(1); v = np.zeros(len(p), np.float32); v[ok] = im[i[ok, 1], i[ok, 0]]; return v, ok


def asphalt(p): v, ok = at_(road, p); return (v - 128) / G["steps"], ok


out = {}
def report(name, p, bad, ok):
    s = p[bad & ok]; out[name] = dict(checked=int(ok.sum()), wrong=len(s), where=np.round(s[:, :2], 1).tolist()); print(f"{name:34s} {len(s):6d} of {ok.sum():6d}  {100 * len(s) / max(ok.sum(), 1):5.1f} %   e.g.", np.round(s[:3, :2]).astype(int).tolist())


A = dict(np.load(D / "trees_v2.npz")); t = A["xyz"]; h, ok = at_(deep, t); tree_bad = ok & (h > .7); report("trees inside buildings", t, h > .7, ok); r, ok = asphalt(t); report("trees on asphalt", t, r > .7, ok)
C = dict(np.load(D / "traffic_v2.npz")); m = np.vstack([C[k][12] for k in ("car", "suv", "van", "bus")]); v = np.vstack([C[k][13] - C[k][12] for k in ("car", "suv", "van", "bus")])[:, :2]; p = C["parked"]
h, ok = at_(deep, m); report("moving cars inside buildings", m, h > 1., ok); r, ok = asphalt(m); report("moving cars off the asphalt", m, r < -.6, ok)
h, ok = at_(deep, p); park_bad = ok & (h > .6); report("parked cars inside buildings", p, h > .6, ok); r, ok = asphalt(p); park_bad |= ok & (r > 1.6); report("parked cars in a driving lane", p, r > 1.6, ok)
P, Tn, O = T.osm_points(); tree = cKDTree(P)
for name, a, h in (("moving cars against one-way", m, m[:, 3]), ("parked cars against one-way", p, p[:, 3])):
    d, i = tree.query(a[:, :2], distance_upper_bound=7); ok = np.isfinite(d); i = np.where(ok, i, 0); c = np.cos(h) * Tn[i, 0] + np.sin(h) * Tn[i, 1]; ok &= (O[i] != 0) & (abs(c) > .9); report(name, a, c * O[i] < 0, ok)
tr = cKDTree(m[:, :2]); pair = tr.query_pairs(1.6, output_type="ndarray"); bad = np.zeros(len(m), bool); bad[pair.ravel()] = True; report("moving cars in one another", m, bad, np.ones(len(m), bool))
if "--fix" in sys.argv:
    np.savez(D / "trees_v2.npz", **{k: v[~tree_bad] for k, v in A.items()}); C["parked"] = p[~park_bad]; np.savez(D / "traffic_v2.npz", **C); print("dropped", int(tree_bad.sum()), "trees,", int(park_bad.sum()), "parked cars")
f = T.ROOT / "output/diagnostics/city_check.json"; f.write_text(json.dumps(out)); print(f, round(time.time() - t0), "s")
