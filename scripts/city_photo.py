"""Real oblique views (Warsaw 2022, z21 mosaics) cut in the same geometry a model render can use (py -3.8, imported by city_match.py).

view(k, x, y, z, w, h, res): photo looking towards k (N/E/S/W), centred on local point x, y, z, w x h metres on the picture, res metres a pixel.
Picture up = k; a point rises S metres on the picture for every metre of height, so the camera looks down at atan(1 / S).
"""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2
import numpy as np
ROOT = Path(__file__).resolve().parents[1]; S = 1.05; C = 40075016.68557849; N = 256 * 2 ** 21
P = json.loads((ROOT / "data/work/auto/prep.json").read_text())["merc"]; U, V = np.array(P["u"]), np.array(P["v"])
D = {"N": (0, 1), "E": (1, 0), "S": (0, -1), "W": (-1, 0)}


def px(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float); A = np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], -1); return (.5 + A @ U / C) * N, (.5 - A @ V / C) * N


def tile(a):
    k, X, Y = a
    for d in (f"onz_z21_{k}", f"u2022_pop_{k}_wymaskowane"):
        try: b = np.fromfile(str(ROOT / f"data/raw/ukosne_tiles/{d}/{X}_{Y}.jpg"), np.uint8)
        except OSError: continue
        if len(b):
            im = cv2.imdecode(b, cv2.IMREAD_COLOR)
            if im is not None: return cv2.resize(im, (256, 256)) if im.shape[0] != 256 else im
    return np.zeros((256, 256, 3), np.uint8)


def view(k, x, y, z, w, h, res):
    d = np.array(D[k], float); r = np.array([d[1], -d[0]]); c = np.array([x, y]) + d * S * z; W, H = round(w / res), round(h / res)
    u, v = np.meshgrid((np.arange(W) + .5) * res - w / 2, h / 2 - (np.arange(H) + .5) * res); q = c + u[..., None] * r + v[..., None] * d; X, Y = px(q[..., 0], q[..., 1])
    x0, y0, x1, y1 = int(X.min() // 256), int(Y.min() // 256), int(X.max() // 256), int(Y.max() // 256); jobs = [(k, i, j) for j in range(y0, y1 + 1) for i in range(x0, x1 + 1)]
    with ThreadPoolExecutor(16) as ex: t = list(ex.map(tile, jobs))
    n = x1 - x0 + 1; m = np.vstack([np.hstack(t[i:i + n]) for i in range(0, len(t), n)]); f = max(1, res / .0365 / 1.0); m = cv2.GaussianBlur(m, (0, 0), f * .35) if f > 1.5 else m
    return cv2.remap(m, (X - x0 * 256).astype(np.float32), (Y - y0 * 256).astype(np.float32), cv2.INTER_LINEAR)
