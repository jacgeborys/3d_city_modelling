"""Old Town roofs as clean planes with measured dormers and chimneys (py -3.8 -W ignore scripts/city_oldtown_roofs.py, about a minute).

The LiDAR step of city_lidar_roofs.py keeps a bumpy surface where dormers cover much of a roof. Here the planes are fitted with looser limits; what stands out of them becomes boxes at the measured place, size and height (shape simplified). Each roof gets one tile or metal colour from the 2025 orthophoto.
Input: buildings.npz, lidar_roofs.npz, roof_photo.jpg. Output: data/work/city/lidar_roofs_v2.npz (same content as lidar_roofs.npz outside the Old Town, plus `tint` per triangle; 0 = use the photo).
"""
import json
from concurrent.futures import ProcessPoolExecutor
import cv2
import numpy as np
from scipy.ndimage import label
import city_lidar_roofs as L
BOX = (730., 1560., 1060., 2130.); inside = lambda c: (c[:, 0] > BOX[0]) & (c[:, 1] > BOX[1]) & (c[:, 0] < BOX[2]) & (c[:, 1] < BOX[3])
fit, facets = L.planes, L.faceted


def planes(*a): L.last = fit(*a); return L.last


def faceted(poly, core, f, gx, gy, lo, rng):
    r = facets(poly, core, f, gx, gy, lo, rng)
    if r is None: return None
    lab, co = L.last; i = L.distance_transform_edt(lab < 0, return_indices=True)[1]; g = lab[i[0], i[1]]; a, b, d = co[g].transpose(2, 0, 1); over = f - (a * gx + b * gy + d); V, T, W = [r[0]], [r[1]], [r[2]]; n = len(r[0])
    blob, m = label((over > .7) & core)
    for j in range(1, m + 1):
        s = blob == j; area = s.sum() * L.CELL ** 2
        if not 1. <= area <= 16: continue
        k = np.bincount(g[s]).argmax(); u = co[k][:2]; h = np.hypot(*u); u = u / h if h > .15 else np.array([1., 0.]); w = np.array([-u[1], u[0]]); p = np.c_[gx[s], gy[s]]; pu, pw = p @ u, p @ w; q = (pu.min() - .2, pu.max() + .2, pw.min() - .2, pw.max() + .2)
        if (q[1] - q[0]) * (q[3] - q[2]) > 2.6 * area + 2: continue
        top = float(np.percentile(f[s], 75)); chim = area < 4.5 and np.percentile(over[s], 80) > 1.3; c = np.array([u * x + w * y for x, y in ((q[0], q[2]), (q[1], q[2]), (q[1], q[3]), (q[0], q[3]))]); low = (c @ co[k][:2] + co[k][2]).min() - .4; tilt = 0 if chim or h < .15 else min(.25, h / 3); z = top + tilt * (c @ u - (q[0] + q[1]) / 2)
        if top - low < .5: continue
        V.append(np.c_[c, z]); T.append(np.array([[0, 1, 2], [0, 2, 3]]) + n); n += 4; e = np.roll(c, -1, 0); W.append(np.stack([np.c_[c, np.full(4, low)], np.c_[e, np.full(4, low)], np.c_[e, np.roll(z, -1)], np.c_[c, z]], 1))
    return np.vstack(V).astype(np.float32), np.vstack(T).astype(np.int32), np.vstack(W).astype(np.float32)


def job(J): L.LOOSE, L.SHARE, L.planes, L.faceted = 1.7, .30, planes, faceted; return L.job(J)


def main():
    b = np.load(L.D / "buildings.npz"); rn, rv, rb, rk = b["rn"], b["rv"], b["rb"], b["rk"]; st = np.r_[0, np.cumsum(rn)[:-1]]; cen = np.add.reduceat(rv, st) / rn[:, None]; lo, hi = np.minimum.reduceat(rv[:, 2], st), np.maximum.reduceat(rv[:, 2], st)
    import city_data as C
    fid, wb = b["fid"], b["wb"]; use = inside(b["centre"]) & ~np.isin(fid, list(C.LANDMARKS | L.SKIP)) & (b["height"] < 70); tone = np.zeros((len(fid), 3)); tone[wb] = b["wc"]; base = np.full(len(fid), 1e9); np.minimum.at(base, wb, b["wv"][..., 2].min(1)); J = []
    for k in np.flatnonzero(use):
        i = np.flatnonzero(rb == k)
        if len(i): J.append((k, [rv[st[q]:st[q] + rn[q]] for q in i], lo[i], hi[i], rk[i, 0] > .5, cen[i], base[k], tone[k]))
    with ProcessPoolExecutor(5) as ex: R = [q for c in ex.map(job, [J[i:i + 20] for i in range(0, len(J), 20)]) for q in c]
    Z = np.load(L.D / "lidar_roofs.npz"); G = Z["gi"].max() + 1; old = np.zeros(G, bool); new = {tuple(q) for r in R for q in np.round(r[0] * 20).astype(int).tolist()}; old[Z["gi"][[tuple(q) in new for q in np.round(Z["gone"] * 20).astype(int).tolist()]]] = True      # only roofs refitted here are replaced
    P = json.loads((L.D / "roof_photo.json").read_text()); im = cv2.imread(str(L.D / "roof_photo.jpg")); res = P["w"] / im.shape[1]; rng = np.random.default_rng(5); tint = []; kinds = [0, 0]
    for r in R:
        c = r[1][r[2]].mean(1); i = ((c[:, 0] - P["x0"]) / res).astype(int).clip(0, im.shape[1] - 1); j = ((P["y1"] - c[:, 1]) / res).astype(int).clip(0, im.shape[0] - 1); q = ((np.median(im[j, i], 0)[::-1] / 255) ** 2.2); red = q[0] > 1.25 * q[1]; kinds[int(red)] += 1; t = np.clip((q[0] - .08) / .25, 0, 1)
        tint.append((1 - t) * np.array([.205, .090, .056]) + t * np.array([.33, .145, .072]) if red else np.clip(q * .6, .02, .30)); tint[-1] = np.maximum(tint[-1] * rng.uniform(.85, 1.12), .004)
    kt, kw = ~old[Z["ti"]], ~old[Z["wi"]]; n = np.cumsum([len(Z["v"])] + [len(r[1]) for r in R]); eave = np.full(len(fid), 1e9)
    for r in R:
        if r[5] >= 0: eave[r[5]] = r[6]
    part = lambda c, i: c[c[:, 2] > eave[i] + .15]; parts = np.vstack([Z["parts"], part(b["wv"].mean(1), wb), part(b["tv"].mean(1), b["tb"]), part(b["ex"][:, :3], b["eb"])]).astype(np.float32); rep = lambda k: G + np.repeat(np.arange(len(R)), [len(r[k]) for r in R])
    np.savez(L.D / "lidar_roofs_v2.npz", parts=parts, gone=np.vstack([Z["gone"][~old[Z["gi"]]]] + [r[0] for r in R]).astype(np.float32), gi=np.r_[Z["gi"][~old[Z["gi"]]], rep(0)], ti=np.r_[Z["ti"][kt], rep(2)], wi=np.r_[Z["wi"][kw], rep(3)], v=np.vstack([Z["v"]] + [r[1] for r in R]), t=np.vstack([Z["t"][kt]] + [r[2] + k for r, k in zip(R, n)]), w=np.vstack([Z["w"][kw]] + [r[3] for r in R]), wc=np.vstack([Z["wc"][kw]] + [np.tile(r[4], (len(r[3]), 1)) for r in R]).astype(np.float32), tint=np.vstack([np.zeros((kt.sum(), 3))] + [np.tile(t, (len(r[2]), 1)) for t, r in zip(tint, R)]).astype(np.float32))
    L.log("roofs", len(J), "buildings,", len(R), "refitted, crisp", sum(bool(r[7]) for r in R), "| old groups replaced", int(old.sum()), "| metal, tile", kinds)


if __name__ == "__main__": main()
