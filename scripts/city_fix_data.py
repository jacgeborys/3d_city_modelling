"""Buildings whose generated block disagrees with the 2025 surface model (py -3.8).

  py -3.8 -W ignore scripts/city_fix_data.py      -> data/work/city/fixes.json, applied by city_fix.py
courts: parts of a roof that are open to the ground in reality (courtyards, gaps between two slabs): 8 m or more below the generated roof, 60 m2 or more
blocks: parts of a building that stand 9 m or more above the generated roof, 110 m2 or more, flat enough to be a roof and not a tree
Inside the area of shape_base.npz (the scene without these fixes: city_aerials.py ... --shapecheck --nofix) a fix must also be visible in the finished scene, so hand models and LiDAR roofs are never touched. Buildings younger or older than the flight stay as BDOT10k has them.
"""
import json, sys, time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
import cv2, numpy as np, shapely
from rasterio.features import shapes
from rasterio.transform import from_origin
from scipy.ndimage import binary_closing, binary_opening, median_filter
sys.path.insert(0, str(Path(__file__).resolve().parent))
from city_bridges_data import nmt, _S, D, OX, OY
R = 5000.; C0 = (300., 600.)
z = np.load(D / "buildings.npz"); st = np.r_[0, np.cumsum(z["rn"])[:-1]]; rv, rn, rb = z["rv"], z["rn"], z["rb"]; H = json.loads((D / "holes.json").read_text()); SH = np.load(D / "shape_base.npz")["z"]; TI = json.loads((D / "tiers.json").read_text())


def grid():
    """Height above ground on one 1 m grid for the whole area, each sheet read once: G[row from south, column]."""
    import rasterio
    x0, y0, n = int(C0[0] - R - 200), int(C0[1] - R - 200), int(2 * R + 400); G = np.full((n, n), np.nan, np.float32); S = [(b, f) for b, f in _S if b.right > x0 + OX and b.left < x0 + n + OX and b.top > y0 + OY and b.bottom < y0 + n + OY]
    def read(a):
        b, f = a
        with rasterio.open(f) as r: v = r.read(1)[1::2, 1::2]
        return b, v
    with ThreadPoolExecutor(6) as e:
        for b, v in e.map(read, S):                                              # newest first, older sheets only fill
            v = np.where(v < -3000, np.nan, v / 100.).astype(np.float32)[::-1]; j, i = int(round(b.left - OX - x0)), int(round(b.bottom - OY - y0)); a, c = max(0, -i), max(0, -j); w = v[a:n - i, c:n - j]; q = G[i + a:i + a + w.shape[0], j + c:j + c + w.shape[1]]; q[...] = np.where(np.isnan(q), w, q)
    return G, x0, y0


def scene(X, Y):
    j, i = ((X + 2600) / 3).astype(int), ((Y + 2600) / 3).astype(int); ok = (i >= 0) & (j >= 0) & (i < SH.shape[0]) & (j < SH.shape[1]); o = np.full(X.shape, np.nan); o[ok] = SH[i[ok], j[ok]]; return o


def outlines(k, x0, y1, s, a, holes):
    out = []
    for g, v in shapes(k.astype(np.uint8), mask=k, transform=from_origin(x0, y1, s, s)):
        p = shapely.Polygon(g["coordinates"][0], [r for r in g["coordinates"][1:] if holes and shapely.Polygon(r).area > 60]).buffer(0)
        if p.area >= a: p = p.simplify(1.3).buffer(.9, join_style=2, mitre_limit=1.6).buffer(-.9, join_style=2, mitre_limit=1.6); p = max(getattr(p, "geoms", [p]), key=lambda q: q.area); out.append(shapely.geometry.polygon.orient(p.simplify(.6)))
    return [p for p in out if p.area >= a * .8 and p.is_valid]


def many(a):
    """Worker: a batch of buildings, with the shared grid opened read-only."""
    global GR
    GR = (np.load(D / "heights_1m.npy", mmap_mode="r"), *a[0]); return [one(k, P) for k, P in a[1]]


def one(k, P):
    b = np.array([shapely.bounds(p) for p, _ in P]); x0, y0 = np.floor(b[:, :2].min(0)) - 2; x1, y1 = np.ceil(b[:, 2:].max(0)) + 2; s = 1.; nx, ny = int(x1 - x0), int(y1 - y0); m = np.full((ny, nx), -999.); X, Y = np.meshgrid(x0 + (np.arange(nx) + .5) * s, y1 - (np.arange(ny) + .5) * s)
    for p, h in sorted(P, key=lambda q: q[1]): shapely.prepare(p); m[shapely.contains_xy(p, X, Y)] = h
    g = nmt(X, Y); j, i = int(x0 - GR[1]), int(y0 - GR[2]); h = GR[0][i:i + ny, j:j + nx][::-1] + g; on = (m > -900) & np.isfinite(h); h0 = np.where(np.isfinite(h), h, m); f = median_filter(h0, 5); top = scene(X, Y); C, B = [], []
    low = binary_opening(binary_closing(on & (m - f > 8), iterations=2) & on, iterations=2)
    if low.any() and low.sum() < .8 * on.sum():
        for p in outlines(low, x0, y1, s, 60, True):
            q = shapely.contains_xy(p.buffer(-1), X, Y) & on; t = top[q]
            if q.sum() < 20 or (np.isfinite(t).any() and np.nanmedian(t - f[q]) < 6): continue
            rings, tops = [], []
            for l in (p.exterior, *p.interiors):                                 # roof height just outside each edge
                e = np.array(l.coords); d_ = np.diff(e, axis=0); o_ = (e[1:] + e[:-1]) / 2 + np.c_[d_[:, 1], -d_[:, 0]] / np.maximum(np.hypot(*d_.T), 1e-6)[:, None] * 1.6; jj, ii = ((o_[:, 0] - x0) / s).astype(int).clip(0, nx - 1), ((y1 - o_[:, 1]) / s).astype(int).clip(0, ny - 1)
                rings.append(np.round(e[:-1], 2).tolist()); tops.append(np.round(np.where((m[ii, jj] > -900) & ~low[ii, jj], m[ii, jj], -999.), 2).tolist())
            C.append(dict(b=int(k), rings=rings, tops=tops, floor=round(float(np.percentile(f[q], 25)), 2), ground=round(float(np.median(g[q])), 2), area=round(p.area)))
    rough = cv2.blur(np.abs(h0 - f), (7, 7)); high = binary_opening(on & (f - m > 9) & ((rough < .9) | (f - g > 45)), iterations=3)
    if high.any():
        for p in outlines(binary_closing(high, iterations=2), x0, y1, s, 110, True):
            q = shapely.contains_xy(p.buffer(-1), X, Y) & on; t = top[q]
            if q.sum() < 40 or (np.isfinite(t).any() and np.nanmedian(f[q] - t) < 6): continue
            B.append(dict(b=int(k), fid=int(z["fid"][k]), rings=[np.round(np.array(r.coords)[:-1], 2).tolist() for r in (p.exterior, *p.interiors)], z0=round(float(np.median(m[q])), 2), z1=round(float(np.median(f[q])), 2), ground=round(float(np.median(g[q])), 2), area=round(p.area), slope=round(float(np.ptp(np.percentile(f[q], (15, 85)))), 1)))
    return C, B


def missing():
    """Roofs in the 2025 surface where the finished scene shows bare ground: buildings younger than BDOT10k or dropped with a neighbour. Crowns are excluded."""
    from city_shape_check import canopy, X0, X1, Y0, Y1
    s = 2.; xs, ys = np.arange(X0 + 1, X1, 2), np.arange(Y1 - 1, Y0, -2); X, Y = np.meshgrid(xs, ys); G = np.load(D / "heights_1m.npy", mmap_mode="r"); j, i = int(X0 - (C0[0] - R - 200)), int(Y0 - (C0[1] - R - 200)); h = np.nan_to_num(np.array(G[i:i + 2 * len(ys):2, j:j + 2 * len(xs):2])[::-1]); g = nmt(X, Y).astype(np.float32); t = scene(X, Y); f = cv2.medianBlur(h.astype(np.float32), 3); rough = cv2.blur(np.abs(h - f), (3, 3)); k = (h > 9) & (np.nan_to_num(t, nan=99.) - g < 2) & ((rough < .8) & ~canopy(X, Y) | (h > 45)); k = binary_closing(binary_opening(k, iterations=2), iterations=1); c = z["centre"]; out = []
    for p in outlines(k, X0, Y1, s, 180, True):
        a, b, c_, d_ = [int(v) for v in p.bounds]; w = np.s_[max(int((Y1 - d_) / 2) - 1, 0):int((Y1 - b) / 2) + 2, max(int((a - X0) / 2) - 1, 0):int((c_ - X0) / 2) + 2]; q = shapely.contains_xy(p.buffer(-1), X[w], Y[w]); v = f[w][q]
        if q.sum() < 25 or p.area < .45 * p.minimum_rotated_rectangle.area: continue
        e = np.hypot(*(c - p.centroid.coords[0]).T); n = int(e.argmin()); lv = float(np.median(v)); gr = float(np.median(g[w][q])); hero = lv > 140      # Q22 stands there but its survey model has no roof: cap only; the platform roof of Warszawa Zachodnia is open below
        out.append(dict(b=n, fid=int(z["fid"][n]) if e[n] < 25 else 0, rings=[np.round(np.array(r.coords)[:-1], 2).tolist() for r in (p.exterior, *p.interiors)], z0=round(gr + lv - (1 if hero else 1.6) if hero or p.area > 10000 else gr, 2), z1=round(gr + lv, 2), ground=round(gr, 2), area=round(p.area), slope=round(float(np.ptp(np.percentile(v, (15, 85)))), 1)))
    return out


if __name__ == "__main__":
    t = time.time(); GR = grid(); np.save(D / "heights_1m.npy", GR[0]); print("grid", GR[0].shape, "empty", round(float(np.isnan(GR[0]).mean()), 4), "s", round(time.time() - t), flush=True); PO = {}; skip = set(np.flatnonzero(np.isin(z["fid"], [i for d in TI.values() for i in d["ids"]] + [147551])).tolist())      # rebuilt by hand: towers, National Stadium
    cen = np.add.reduceat(rv, st) / rn[:, None]; near = np.hypot(*(z["centre"] - C0).T) < R
    for i in np.flatnonzero(near[rb]):
        k = int(rb[i])
        if k not in skip:
            v = rv[st[i]:st[i] + rn[i]]; p = shapely.Polygon(v[:, :2]).buffer(0)
            if p.area > 5: PO.setdefault(k, []).append((p, float(v[:, 2].max())))
    for h in H:
        if near[h["b"]] and h["b"] not in skip: PO.setdefault(h["b"], []).append((shapely.Polygon(h["rings"][0], h["rings"][1:]).buffer(0), h["z"]))
    K = [k for k, P in PO.items() if sum(p.area for p, _ in P) > 200 and z["height"][k] > 7]; print("buildings tested", len(K), "of", len(PO), "s", round(time.time() - t), flush=True)
    J = [(GR[1:], [(k, PO[k]) for k in K[i:i + 150]]) for i in range(0, len(K), 150)]; del GR
    with ProcessPoolExecutor(6) as e: M = e.submit(missing); Q = [q for c in e.map(many, J) for q in c]; M.result()
    C, B = [c for q in Q for c in q[0]], [b for q in Q for b in q[1]]; N = M.result(); B += N; print("missing buildings raised", len(N), "m2", sum(b["area"] for b in N), [(np.mean(b["rings"][0], 0).round().astype(int).tolist(), round(b["z1"] - b["ground"]), b["area"], b["fid"]) for b in sorted(N, key=lambda b: -b["area"])[:14]]); use = {q["b"] for q in C + B}; ref = {}; wv = z["wv"]; L = np.hypot(*(wv[:, 1] - wv[:, 0])[:, :2].T) * np.minimum(wv[:, 3, 2] - wv[:, 0, 2], 12) * np.where(z["p1"][:, 0] > 0, 1, .01); order = np.argsort(z["wb"], kind="stable"); s0 = np.searchsorted(z["wb"][order], np.arange(len(z["fid"]) + 1))
    for b in use:                                                                # a typical wall of the building: the new walls copy its look
        q = order[s0[b]:s0[b + 1]]
        if len(q): w = q[L[q].argmax()]; u = z["uv"][w]; ref[b] = dict(xy=wv[w, :2, :2].round(3).ravel().tolist(), bay=float(np.clip(np.hypot(*(wv[w, 1] - wv[w, 0])[:2]) / max(np.ptp(u[:, 0]), .01), 1.2, 9)), storey=float(np.clip((wv[w, 3, 2] - wv[w, 0, 2]) / max(np.ptp(u[:, 1]), .01), 2.4, 6)))
    (D / "fixes.json").write_text(json.dumps(dict(courts=C, blocks=B, ref=ref, colour={b: np.maximum(np.median(z["rc"][rb == b], 0) if (rb == b).any() else np.full(3, .55), .44).round(3).tolist() for b in use})))
    print("courts", len(C), "m2", sum(c["area"] for c in C), "blocks", len(B), "m2", sum(b["area"] for b in B), "s", round(time.time() - t))
    for b in sorted(B, key=lambda b: -(b["z1"] - b["z0"]) * b["area"])[:16]: print("  block fid", b["fid"], np.mean(b["rings"][0], 0).round().astype(int).tolist(), "m2", b["area"], "from", round(b["z0"] - b["ground"]), "to", round(b["z1"] - b["ground"]), "slope", b["slope"], "corners", [len(r) for r in b["rings"]])
