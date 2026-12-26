"""Wall colour of every Old Town building, plus three blocks of the centre, from the local 2022 obliques (py -3.8): one tone per building, no photo texture.

  py -3.8 -W ignore scripts/city_wall_colours.py [workers]        -> data/work/city/wall_colours.npz (fid, rgb = median sRGB of the best lit wall, light = its brightness, n = pixels)
Walls and roofs of buildings.npz are painted far to near in the geometry of the photo, so only pixels where a wall is really in view count.
Windows (darker half of each wall), trees and missing tiles are left out.
"""
import sys, time
from multiprocessing import Pool
import cv2
import numpy as np
import city_photo as P, oblique_area as O
ROOT = P.ROOT; D = ROOT / "data/work/city"; S = 1.05; B, RES = 160., .20; TOWN = (760, 1400, 1300, 2050)
G = {}


def load():
    z = np.load(D / "buildings.npz"); w = z["wv"].reshape(-1, 4, 3); rn = z["rn"]; at = np.r_[0, np.cumsum(rn)]; rv = z["rv"]
    G["quad"] = w; G["qb"] = z["wb"]; G["tri"] = [rv[at[i]:at[i + 1]] for i in range(len(rn))]; G["rm"] = np.add.reduceat(rv, at[:-1]) / rn[:, None]; G["qm"] = w.mean(1); G["fid"] = z["fid"]


def small(a):
    k, X, Y = a
    for d in (f"onz_z21_{k}", f"u2022_pop_{k}_wymaskowane"):
        try: b = np.fromfile(str(ROOT / f"data/raw/ukosne_tiles/{d}/{X}_{Y}.jpg"), np.uint8)
        except OSError: continue
        im = cv2.imdecode(b, cv2.IMREAD_REDUCED_COLOR_4) if len(b) else None
        if im is not None: return cv2.resize(im, (64, 64)) if im.shape[0] != 64 else im
    return np.zeros((64, 64, 3), np.uint8)


def photo(k, x, y, z, w, res):
    """city_photo.view from tiles decoded at a quarter of their size (15 cm a pixel)."""
    d = np.array(P.D[k], float); r = np.array([d[1], -d[0]]); c = np.array([x, y]) + d * S * z; n = round(w / res); u, v = np.meshgrid((np.arange(n) + .5) * res - w / 2, w / 2 - (np.arange(n) + .5) * res)
    q = c + u[..., None] * r + v[..., None] * d; X, Y = P.px(q[..., 0], q[..., 1]); x0, y0, x1, y1 = (int(a // 256) for a in (X.min(), Y.min(), X.max(), Y.max()))
    m = np.vstack([np.hstack([small((k, i, j)) for i in range(x0, x1 + 1)]) for j in range(y0, y1 + 1)]); return cv2.remap(m, ((X - x0 * 256) / 4).astype(np.float32), ((Y - y0 * 256) / 4).astype(np.float32), cv2.INTER_LINEAR)


def block(a):
    x, y = a; cv2.setNumThreads(1); out = []; town = TOWN[0] < x < TOWN[2] and TOWN[1] < y < TOWN[3]; n = round(B / RES)
    q = np.flatnonzero((abs(G["qm"][:, 0] - x) < B) & (abs(G["qm"][:, 1] - y) < B)); r = np.flatnonzero((abs(G["rm"][:, 0] - x) < B) & (abs(G["rm"][:, 1] - y) < B))
    if not len(q): return out
    z0 = float(G["quad"][q][..., 2].mean())
    for k, d in P.D.items():
        if k == "S": continue      # north walls are in shade
        im = O.view("oldtown", k, x, y, z0, B, B, RES) if town else photo(k, x, y, z0, B, RES)
        if (im.max(2) > 8).mean() < .3: continue
        d = np.array(d, float); e = np.array([d[1], -d[0]]); ids = np.full((n, n), -1, np.int32); polys = [(p, int(i)) for p, i in zip(G["quad"][q], q)] + [(G["tri"][i], -2) for i in r]
        polys.sort(key=lambda p: -(S * (p[0][:, :2] @ d).mean() - p[0][:, 2].mean()))
        for p, i in polys:
            c = p[:, :2] - (x, y); u = c @ e / RES + n / 2; v = n / 2 - (c @ d + S * (p[:, 2] - z0)) / RES; cv2.fillPoly(ids, [np.round(np.c_[u, v]).astype(np.int32)], i)
        ok = cv2.erode((ids >= 0).astype(np.uint8), np.ones((3, 3))) > 0; f = im.astype(np.float32)[..., ::-1]; ok &= (im.max(2) > 8) & ~((f[..., 1] > f[..., 0] * 1.03) & (f[..., 1] > f[..., 2] * 1.18)); i = ids[ok]; c = f[ok]
        order = np.argsort(i, kind="stable"); i, c = i[order], c[order]; u, s, m = np.unique(i, return_index=True, return_counts=True)
        for w, a0, m_ in zip(u, s, m):
            if m_ < 60: continue
            t = c[a0:a0 + m_]; l = t.sum(1); t = t[(l >= np.percentile(l, 55)) & (l <= np.percentile(l, 95))]; out.append((G["qb"][w], *np.median(t, 0), m_))
    return out


if __name__ == "__main__":
    t = time.time(); load(); c = G["qm"]; sheet = [(x, y) for x in np.arange(TOWN[0] + 60, TOWN[2], B) for y in np.arange(TOWN[1] + 60, TOWN[3], B)] + [(260., 300.), (420., 460.), (100., -340.)]      # the centre has measured tones already (city_data.py); three blocks to compare
    jobs = [a for a in sheet if (abs(c[:, 0] - a[0]) < B / 2).any()]
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 4, load) as p: R = np.array([q for o in p.imap_unordered(block, jobs, 4) for q in o], np.float64)
    ub = np.unique(R[:, 0]); fid, rgb, li, n = [], [], [], []
    for b in ub:
        q = R[R[:, 0] == b]; l = q[:, 1:4].max(1); best = q[l >= .82 * np.percentile(l, 90)]; w = best[:, 4] / best[:, 4].sum(); m = (best[:, 1:4] * w[:, None]).sum(0) / 255
        if q[:, 4].sum() > 150: fid.append(G["fid"][int(b)]); rgb.append(m); li.append(m.max()); n.append(q[:, 4].sum())
    np.savez(D / "wall_colours.npz", fid=np.array(fid), rgb=np.array(rgb, np.float32), light=np.array(li, np.float32), n=np.array(n, np.int64)); rgb = np.array(rgb); s = 1 - rgb.min(1) / rgb.max(1)
    print("buildings", len(fid), "of", len(G["fid"]), "saturation p10/50/90", np.percentile(s, [10, 50, 90]).round(2), "brightness", np.percentile(li, [10, 50, 90]).round(2), round(time.time() - t), "s")
