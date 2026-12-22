"""Real shapes of the skyline towers from the raw 2025 LiDAR (py -3.8): curves, lean, slanted crowns -> data/work/city/lofts.json.

  py -3.8 scripts/city_lofts.py        (needs data/work/city/tower_points.npz, wall and roof returns cropped around each tower)

Per tower: one outline topology (K corners) followed through the height, the rim height at every corner, and the roof as a 1 m height grid.
Walls come from wall returns where the glass gave any, otherwise from the DSM seen from above. city_data.py turns this into facades.
"""
import json
from pathlib import Path
import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d, map_coordinates, median_filter
from shapely.geometry import LinearRing, Polygon

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data/work/city"
GROUPS = [[91041], [27164], [155435], [147421], [141019], [150677], [95400, 68509, 151099], [136468], [53423], [145958, 15387], [107306, 107307],
          [120813], [28258], [122547], [40206], [151809], [146817]]
CURVED = {91041: 3, 27164: 3, 120813: 2, 95400: 1}      # towers whose sides really bend: degree of the curve through the height
STEP, NT = 4.0, 180
TH = (np.arange(NT) + .5) * 2 * np.pi / NT; DIR = np.stack([np.cos(TH), np.sin(TH)], 1)


def line(p):
    """Total least squares line with one outlier pass: (point, direction)."""
    for _ in range(2):
        c = np.median(p, 0) if len(p) < 6 else p.mean(0); u = np.linalg.svd(p - c)[2][0]; e = np.abs((p - c) @ [-u[1], u[0]])
        keep = e <= max(.15, np.percentile(e, 75)); p = p[keep] if keep.sum() > 2 else p
    return c, u


def fit(ids, pts, dsm, prep, towers):
    t = [towers[i] for i in ids if i in towers]; h0 = max(q[5] for q in t); base = min(q[0] - q[5] for q in t); q0 = max(t, key=lambda q: q[0])
    x0, y0 = pts[:, :2].min(0); x1, y1 = pts[:, :2].max(0); s = .5
    nx, ny = int((x1 - x0) / s), int((y1 - y0) / s); gx, gy = np.meshgrid(x0 + (np.arange(nx) + .5) * s, y0 + (np.arange(ny) + .5) * s)
    z = map_coordinates(dsm, [(prep["y1"] - gy) / .5 - .5, (gx - prep["x0"]) / .5 - .5], order=0, cval=np.nan)
    z = cv2.medianBlur(np.nan_to_num(z, nan=base).astype(np.float32), 3); top = float(np.percentile(z[z > base + .8 * h0], 90)); H = top - base
    lab, l = cv2.connectedComponents((z > base + .82 * H).astype(np.uint8)); near = [np.hypot(gx[l == k].mean() - q0[1], gy[l == k].mean() - q0[2]) - .02 * (l == k).sum() for k in range(1, lab)]
    core = l == 1 + int(np.argmin(near)); c = np.array([gx[core].mean(), gy[core].mean()])
    zs = np.arange(base, top - .5, STEP); rr = np.arange(0, 70, .25); ray = c + rr[:, None, None] * DIR[None]
    zray = map_coordinates(z, [(ray[..., 1] - y0) / s - .5, (ray[..., 0] - x0) / s - .5], order=1, cval=base)
    R = np.zeros((len(zs), NT))
    for i, v in enumerate(zs):
        on = zray > v; gap = np.cumsum(~on, 0); R[i] = rr[np.maximum((on & (gap <= 3)).cumsum(0).argmax(0), 0)]
    mid = int(.45 * len(zs)); up = np.median(R[mid:mid + 5], 0); R[:mid] = np.minimum(R[:mid], up * 1.0)
    # wall returns refine the outline level by level
    d = pts[:, :2] - c; r = np.hypot(*d.T); a = (np.arctan2(d[:, 1], d[:, 0]) % (2 * np.pi) / (2 * np.pi) * NT).astype(int) % NT; seen = np.zeros_like(R, bool)
    lev = np.round((pts[:, 2] - base) / STEP).astype(int)
    ok = (lev >= 0) & (lev < len(zs)); key = lev[ok] * NT + a[ok]; order = np.argsort(key); key, rad = key[order], r[ok][order]
    for k in np.split(np.arange(len(key)), np.flatnonzero(np.diff(key)) + 1):
        i, j = divmod(int(key[k[0]]), NT); ref = R[i, j]; v = rad[k]; v = v[(v > ref - 5) & (v < ref + 4)]
        if len(v) >= 3 and zs[i] < top - 6: R[i, j] = np.percentile(v, 75); seen[i, j] = True
    for j in range(NT):                                                       # fill unseen levels from the seen ones in the same direction
        k = np.flatnonzero(seen[:, j])
        if len(k) > .3 * len(zs):
            miss = np.setdiff1d(np.arange(min(k[-1] + 1, len(zs))), k); R[miss, j] = np.interp(miss, k, R[k, j])
    R = median_filter(R, (5, 1), mode="nearest")
    # one topology: corners of the typical outline
    ref = np.median(R[mid - 3:mid + 6], 0); ref = median_filter(ref, 3, mode="wrap"); P = c + ref[:, None] * DIR
    k0 = int(np.argmax(ref)); ring = LinearRing(np.roll(P, -k0, 0)); S = np.array(ring.simplify(.8).coords)[:-1]
    idx = np.array(sorted({(int(np.argmin(np.hypot(*(P - v).T)))) for v in S})); K = len(idx)
    A = {i: float(Polygon(c + R[i][:, None] * DIR).buffer(0).area) for i in range(len(zs))}; am = A[mid]
    rim = len(zs) - 1
    for i in range(mid, len(zs) - 1):
        if A[i + 1] < .90 * A[i] or A[i + 1] < .4 * am: rim = i; break
    V = np.zeros((rim + 1, K, 2))
    for i in range(rim + 1):
        Q = c + R[i][:, None] * DIR; L = []
        for a_, b_ in zip(idx, np.roll(idx, -1)):
            n = (b_ - a_) % NT; m = max(1, int(n * .12)); j = (a_ + np.arange(m, max(n - m + 1, m + 1))) % NT
            L.append(line(Q[j]) if len(j) > 3 else None)
        for k in range(K):
            A_, B_ = L[k - 1], L[k]; v = Q[idx[k]]
            if A_ and B_:
                x = A_[1][0] * B_[1][1] - A_[1][1] * B_[1][0]
                if abs(x) > .22:
                    w = B_[0] - A_[0]; p = A_[0] + A_[1] * (w[0] * B_[1][1] - w[1] * B_[1][0]) / x
                    if np.hypot(*(p - v)) < 5: v = p
            V[i, k] = v
    V = median_filter(V, (7, 1, 1), mode="nearest"); V = gaussian_filter1d(V, 1.2, axis=0, mode="nearest")
    foot = int((.10 if CURVED.get(ids[0], 1) > 1 else .24) * len(zs)); V[:foot] = V[foot]                               # podiums spoil the lowest levels
    f = np.arange(rim + 1) / max(rim, 1); free = slice(foot, None)
    for k in range(K):                                                        # corners are upright or lean evenly unless clearly curved
        w = V[free, k]; m = np.median(w, 0)
        if np.abs(w - m).max() < 1.1: V[:, k] = m; continue
        bend = CURVED.get(ids[0], 1)
        g = np.stack([np.polyval(np.polyfit(f[free], w[:, q], bend), f) for q in (0, 1)], 1); g[:foot] = g[foot]
        V[:, k] = g if bend > 1 or np.hypot(*(g[-1] - g[0])) < 9 else m
    if ids[0] == 27164:                                                       # an even waist: share the bend between neighbouring facets
        m = V.mean(0); e = (m - c) / np.hypot(*(m - c).T)[:, None]; push = ((V - m) * e).sum(2); V = m + gaussian_filter1d(push, 5, axis=1, mode="wrap")[..., None] * e
    keep = [0]                                                               # drop levels that lie on a straight line
    while keep[-1] < rim:
        n = keep[-1] + 1
        while n < rim:
            f = np.linspace(0, 1, n + 2 - keep[-1])[:, None, None]; E = V[keep[-1]] * (1 - f) + V[n + 1] * f
            if np.abs(E - V[keep[-1]:n + 2]).max() > .22: break
            n += 1
        keep.append(n)
    last = V[rim]; inn = Polygon(last).buffer(0); cc = np.array(inn.centroid.coords[0]); H_k = []
    for v in last:
        p = v + (cc - v) / np.hypot(*(cc - v)) * np.array([1.2, 2., 2.8])[:, None]
        H_k.append(float(np.max(map_coordinates(z, [(p[:, 1] - y0) / s - .5, (p[:, 0] - x0) / s - .5], order=0))))
    zr = float(zs[rim]); H_k = np.maximum(np.array(H_k), zr)
    if len(H_k) > 6: H_k = median_filter(H_k, 3, mode="wrap")
    G = np.c_[last - cc, np.ones(len(last))]; w = np.ones(len(last), bool)       # a level or evenly slanted rim, if most corners agree
    for _ in range(4):
        q = np.linalg.lstsq(G[w], H_k[w], rcond=None)[0]; e = np.abs(G @ q - H_k); w = e <= max(1., np.percentile(e, 65))
    if np.median(e) < 1.6: H_k = np.maximum(G @ q, zr)
    if np.ptp(H_k) < 2.5: H_k[:] = np.median(H_k)
    m = np.zeros(z.shape, np.uint8); cv2.fillPoly(m, [np.round((last - (x0, y0)) / s - .5).astype(np.int32)], 1)
    k = np.ones((7, 7), np.uint8); flat = cv2.dilate(cv2.erode(cv2.medianBlur(z, 5), k), k)      # masts and railings would become fat spikes
    roof = np.where(m > 0, np.maximum(np.minimum(z, flat + .4), zr - 1), np.nan)
    return dict(ids=ids, base=float(base), top=top, levels=[float(zs[i]) for i in keep], rings=V[keep].round(2).tolist(), rim=H_k.round(2).tolist(),
                roof=dict(x0=float(x0), y0=float(y0), step=s, z=[[None if np.isnan(q) else round(float(q), 1) for q in row] for row in roof]), wall_share=round(float(seen.mean()), 2))


def main():
    pts = np.load(D / "tower_points.npz"); prep = json.loads((ROOT / "data/work/auto/prep.json").read_text())["dsm"]
    dsm = np.load(ROOT / "data/work/auto/dsm_050.npy", mmap_mode="r"); towers = {q[4]: q for q in json.loads((D / "towers.json").read_text())}
    out, view = [], []
    x = np.asarray(dsm, np.float32)
    for ids in GROUPS:
        f = fit(ids, np.unique(np.vstack([pts[str(i)] for i in ids]), axis=0), x, prep, towers); out.append(f)
        print(ids, "K", len(f["rim"]), "levels", len(f["levels"]), "rim", f["levels"][-1], "corners", min(f["rim"]), max(f["rim"]), "top", round(f["top"]), "walls seen", f["wall_share"])
        im = np.full((300, 230, 3), 255, np.uint8); V = np.array(f["rings"]); c = V.mean((0, 1)); k = 150 / max(np.ptp(V[..., 0]), np.ptp(V[..., 1]), (f["top"] - f["base"]) * .8)
        p = lambda v, z: tuple(np.int32((115 + ((v[0] - c[0]) * .85 + (v[1] - c[1]) * .5) * k, 285 - (z - f["base"]) * k * .95 - ((v[1] - c[1]) * .35 - (v[0] - c[0]) * .2) * k - 25)).tolist())
        for lv, r in zip(f["levels"], V): cv2.polylines(im, [np.array([p(v, lv) for v in r])], True, (190, 120, 40), 1, cv2.LINE_AA)
        for a, b in zip(V[:-1], V[1:]):
            i = next(i for i in range(len(V)) if V[i] is a or (V[i] == a).all())
            for u, v in zip(a, b): cv2.line(im, p(u, f["levels"][i]), p(v, f["levels"][i + 1]), (120, 120, 120), 1, cv2.LINE_AA)
        cv2.polylines(im, [np.array([p(v, q) for v, q in zip(V[-1], f["rim"])])], True, (0, 0, 220), 1, cv2.LINE_AA)
        for v, q in zip(V[-1], f["rim"]): cv2.line(im, p(v, f["levels"][-1]), p(v, q), (0, 0, 220), 1, cv2.LINE_AA)
        cv2.putText(im, str(ids[0]), (4, 14), 0, .45, (0, 0, 0), 1); view.append(im)
    while len(view) % 9: view.append(view[0] * 0 + 255)
    cv2.imwrite(str(ROOT / "output/diagnostics/city_lofts.png"), np.vstack([np.hstack(view[i:i + 9]) for i in range(0, len(view), 9)]))
    (D / "lofts.json").write_text(json.dumps(out))


if __name__ == "__main__":
    main()
