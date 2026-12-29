"""Facade zones measured on the 2022 obliques (py -3.8): where the pattern of a wall changes, upwards and sideways, separately for every side of a building.

  py -3.8 -W ignore scripts/city_zones_data.py pick [n]           -> list of tall buildings that still have a generated facade and lie under the 4.6 cm photos
  py -3.8 -W ignore scripts/city_zones_data.py measure OUT fid...  -> OUT/FID_WALL.jpg (straightened wall, zones outlined and numbered) and OUT/walls.json
Walls come from walls_final.npz (city_aerials.py --dumpwalls), hand-made ones from buildings.npz. Per building and direction the height scale and sideways shift are found on the roof edges.
Hidden parts (other buildings, trees; LiDAR heights at 0.5 m along the line of sight) are left out. Splits: a regression tree on colour, contrast and edge direction of 1 m cells.
"""
import json, os, sys, time; os.environ.setdefault("OMP_NUM_THREADS", "1")
from multiprocessing import Pool
from pathlib import Path
import cv2
import numpy as np
cv2.setNumThreads(1); sys.path.insert(0, str(Path(__file__).resolve().parent))
import city_photo as P, oblique_area as O, city_bridges_data as B
D = P.ROOT / "data/work/city"; R, RES, CELL = .08, .10, 1.0
QUADS = {}; AREA = {}      # fid -> oblique_area name for buildings outside the 4.6 cm photos


def by_hand(fid):      # Warsaw Trade Tower: no generated walls, west and south front of the hand model
    if fid != 151099: return None
    q = lambda a, b, z: np.array([[*a, -4.2], [*b, -4.2], [*b, z], [*a, z]], float); return np.stack([q((-1081.4, 259.6), (-1070.2, 206.2), 155.8), q((-1070.2, 206.2), (-1045.2, 211.6), 145.)])


def load(f, *keys):
    with np.load(D / f) as z: return {k: z[k] for k in keys}


def walls(fid):
    """Plane pieces of one building: dict(a, b (outside on the right of a->b), z0, z1)."""
    q = QUADS[fid]
    e = q[:, 1, :2] - q[:, 0, :2]; L = np.hypot(*e.T); ok = L > .3; q, e, L = q[ok].astype(float), e[ok], L[ok]; t = e / L[:, None]; n = np.c_[t[:, 1], -t[:, 0]]; left = np.ones(len(q), bool); out = []
    for j in np.argsort(-L):
        if not left[j]: continue
        m = left & (n @ n[j] > .995) & (abs((q[:, 0, :2] - q[j, 0, :2]) @ n[j]) < .9) & (abs((q[:, 1, :2] - q[j, 0, :2]) @ n[j]) < .9); s = np.stack([(q[:, 0, :2] - q[j, 0, :2]) @ t[j], (q[:, 1, :2] - q[j, 0, :2]) @ t[j]], 1); lo, hi = s[j]; grow = True
        while grow: k = m & (s[:, 0] < hi + 1.5) & (s[:, 1] > lo - 1.5); a, c = s[k, 0].min(), s[k, 1].max(); grow = a < lo - .01 or c > hi + .01; lo, hi = min(lo, a), max(hi, c)
        left &= ~k; o = q[j, 0, :2]; out.append(dict(a=(o + t[j] * lo).tolist(), b=(o + t[j] * hi).tolist(), z0=float(q[k][..., 2].min()), z1=float(q[k][..., 2].max()), n=n[j].tolist(), quads=[[float(s[g, 0] - lo), float(s[g, 1] - lo), float(q[g, :, 2].min()), float(q[g, :, 2].max())] for g in np.flatnonzero(k)]))
    return out


def photo(fid, k, x, y, w, h, res): return O.view(AREA[fid], k, x, y, 0, w, h, res) if fid in AREA else P.view(k, x, y, 0, w, h, res)


def align(im, k, Z, off, d, r, s=1.03, q=.25, m=36):
    """Shift of the photo against the LiDAR surface around the building: height steps drawn in the geometry of the photo, compared with the edges of the photo. (score, s, dx, dv)"""
    n = len(Z); t = (np.arange(n) - n / 2) * .5; X, Y = np.meshgrid(t, t); u, a = X * r[0] + Y * r[1], X * d[0] + Y * d[1]; low = cv2.erode(Z.astype(np.float32), np.ones((3, 3), np.uint8)); W, H = int(im.shape[1] * R / q), int(im.shape[0] * R / q); T = np.full((H, W), -9., np.float32); U, A, V, L = [], [], [], []
    near = (abs(u - off @ r) < W * q / 2 + 1); u, a, z, low = u[near], a[near], Z[near], low[near]; steps = np.ceil((z - low) / .4).astype(int).clip(0, 500); i = np.repeat(np.arange(len(z)), steps + 1); j = np.arange(len(i)) - np.repeat(np.r_[0, np.cumsum(steps + 1)[:-1]], steps + 1); h = z[i] - j * .4
    for du in (-.12, .12):
        for da in (-.12, .12):
            x = ((u[i] + du - off @ r) / q + W / 2).astype(int); y = (H / 2 - (a[i] + da + s * h - off @ d) / q).astype(int); ok = (x >= 0) & (x < W) & (y >= 0) & (y < H); o = np.argsort(h[ok], kind="stable"); f = T[y[ok][o], x[ok][o]]; T[y[ok][o], x[ok][o]] = np.maximum(f, h[ok][o])
    T = cv2.medianBlur(T, 3); g = cv2.resize(cv2.cvtColor(im, 6), (W, H), interpolation=cv2.INTER_AREA).astype(np.float32); sc = 0; E = lambda q_, x, top: cv2.GaussianBlur(np.minimum(np.abs(cv2.Sobel(q_, 5, x, 1 - x)), top), (0, 0), 1.2)
    for x in (0, 1): sc = sc + cv2.matchTemplate(E(g, x, 90.), E(T, x, 12.)[m:-m, m:-m], cv2.TM_CCOEFF_NORMED)
    f = (np.arange(-m, m + 1) * q); f = np.hypot(f[:, None], f[None]) * .03; sc = sc - f[:sc.shape[0], :sc.shape[1]]; y, x = np.unravel_index(sc.argmax(), sc.shape); return float(sc[y, x]), s, (x - m) * q, -(y - m) * q


def split(F, ok, y0, y1, x0, x1, tot, out, top=0):
    """Regression tree with splits along rows and columns of the cell grid; keeps going while a split explains enough."""
    f, m = F[y0:y1, x0:x1], ok[y0:y1, x0:x1]; best = (0, None)
    if m.sum() > 24 and len(out) < 14:
        sse = lambda a, w: ((a ** 2).sum(0) - (a.sum(0) ** 2) / max(w, 1)).sum()
        for ax, small in ((0, 3), (1, 5)):
            c = (f * m[..., None]).sum(1 - ax).cumsum(0); c2 = (f ** 2 * m[..., None]).sum(1 - ax).cumsum(0).sum(1); w = m.sum(1 - ax).cumsum(); n = len(w)
            if n < 2 * small: continue
            i = np.arange(small - 1, n - small); w1, w2 = w[i], w[-1] - w[i]; good = (w1 > .12 * w[-1]) & (w2 > .12 * w[-1]) | (w1 > 25) & (w2 > 25)
            if not good.any(): continue
            e = c2[-1] - (c[i] ** 2).sum(1) / np.maximum(w1, 1) - ((c[-1] - c[i]) ** 2).sum(1) / np.maximum(w2, 1); d = ((c[i] / np.maximum(w1, 1)[:, None] - (c[-1] - c[i]) / np.maximum(w2, 1)[:, None]) ** 2).sum(1); g = np.where(good, (c2[-1] - (c[-1] ** 2).sum() / w[-1] - e), 0)
            j = int(g.argmax())
            if d[j] > 1.1 and g[j] > best[0]: best = (g[j], (ax, int(i[j]) + 1))
        ny, nx = m.shape                                                      # a patch in one corner: no single straight cut finds it
        if ny >= 12 and nx >= 10:
            I = np.zeros((ny + 1, nx + 1, f.shape[2] + 1)); I[1:, 1:] = np.dstack([f * m[..., None], m]).cumsum(0).cumsum(1); T = I[-1, -1]; a, b = np.arange(6, ny - 5), np.arange(5, nx - 4); g2 = I[a][:, b]; right = I[a][:, -1:] - g2; low = I[-1:, b] - g2; sides = {(0, 0): g2, (0, 1): right, (1, 0): low, (1, 1): T - g2 - right - low}
            for key, q in sides.items():
                w1, w2 = q[..., -1], T[-1] - q[..., -1]; A1, A2 = q[..., :-1] / np.maximum(w1, 1)[..., None], (T - q)[..., :-1] / np.maximum(w2, 1)[..., None]; d = ((A1 - A2) ** 2).sum(-1); g = np.where((w1 > 40) & (w2 > 40) & (w1 > .08 * T[-1]) & (d > 1.1), w1 * w2 / T[-1] * d, 0); j = np.unravel_index(g.argmax(), g.shape)
                if g[j] > 1.25 * best[0]: best = (g[j], (2, int(a[j[0]]), int(b[j[1]]), key))
    if best[1] is None: out.append((y0, y1, x0, x1)); return
    if best[1][0] == 2:
        _, i, j, (bot, rgt) = best[1]; ya, yb = (y0 + i, y1) if bot else (y0, y0 + i); yc, yd = (y0, y0 + i) if bot else (y0 + i, y1)
        for r in ((yc, yd, x0, x1), (ya, yb, x0, x0 + j), (ya, yb, x0 + j, x1)): split(F, ok, *r, tot, out)
        return
    ax, i = best[1]
    if ax == 0: split(F, ok, y0, y0 + i, x0, x1, tot, out); split(F, ok, y0 + i, y1, x0, x1, tot, out)
    else: split(F, ok, y0, y1, x0, x0 + i, tot, out); split(F, ok, y0, y1, x0 + i, x1, tot, out)


def pitch(p, lo, hi):
    """Strongest repeat of a profile between lo and hi metres."""
    p = p - cv2.GaussianBlur(p.reshape(-1, 1).astype(np.float32), (0, 0), hi / RES).ravel()[:len(p)]; n = len(p); s = np.arange(int(lo / RES), min(int(hi / RES), int(n * .6)))
    if len(s) < 3: return 0., 0.
    c = np.array([np.corrcoef(p[:-k], p[k:])[0, 1] for k in s]); c = np.nan_to_num(c); pk = [i for i in range(1, len(c) - 1) if c[i] >= c[i - 1] and c[i] >= c[i + 1]]
    if not pk: return 0., 0.
    m = max(c[i] for i in pk)
    if m < .08: return 0., 0.
    i = next(i for i in pk if c[i] > .85 * m); return round(float(s[i] * RES), 2), round(float(c[i]), 2)


def one(a):
    fid, out = a; t0 = time.time(); W = walls(fid); C0 = np.mean([w["a"] for w in W], 0); g = float(np.median(B.nmt(np.array([w["a"][0] for w in W]), np.array([w["a"][1] for w in W])))); top = max(w["z1"] for w in W); H = top - g
    big = [w for w in W if np.hypot(*np.subtract(w["b"], w["a"])) >= 8 and w["z1"] - max(w["z0"], g) >= 12]; big.sort(key=lambda w: -np.hypot(*np.subtract(w["b"], w["a"])) * (w["z1"] - w["z0"])); big = big[:6]
    if not big: return fid, [], "no big walls"
    span = max(np.abs(np.array([w[e] for w in W for e in "ab"]) - C0).max(), 10) + 8; gx = C0[0] - 160 + np.arange(640) * .5; gy = C0[1] - 160 + np.arange(640) * .5; X, Y = np.meshgrid(gx, gy); S_ = np.nan_to_num(B.surface(X, Y)) + B.nmt(X, Y); S_ = cv2.morphologyEx(S_.astype(np.float32), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    pics = {}
    for k, d in P.D.items():                                                 # align each direction on the roof edges
        d = np.array(d, float); r = np.array([d[1], -d[0]]); seen = [w for w in W if np.dot(w["n"], d) < -.35 and np.hypot(*np.subtract(w["b"], w["a"])) > 4]
        if not seen: continue
        hh = H * 1.1 + 2 * span + 8; c = C0 + d * (hh / 2 - span); im = photo(fid, k, c[0], c[1], 2 * span, hh, R)
        if (im.max(2) > 8).mean() < .5: continue
        best = align(im, k, S_ - g, c - C0, d, r)
        pics[k] = (im, c, d, r, best)
    res = []
    for wi, w in enumerate(big):
        a_, b_ = np.array(w["a"]), np.array(w["b"]); L = np.hypot(*(b_ - a_)); t = (b_ - a_) / L; n = np.array(w["n"]); z0 = max(w["z0"], g); h = w["z1"] - z0; nx, nz = int(L / RES), int(h / RES); best = None
        for k, (im, c, d, r, (sc, s, dx, dv)) in pics.items():
            f = -float(n @ d)
            if f < .35: continue
            sx, sz = np.meshgrid((np.arange(nx) + .5) * RES, h - (np.arange(nz) + .5) * RES); q = a_ + sx[..., None] * t; m1 = ((q - c) @ r + dx) / R + im.shape[1] / 2; m2 = im.shape[0] / 2 - ((q - c) @ d + s * (sz + z0 - g) + dv) / R; pic = cv2.remap(im, m1.astype(np.float32), m2.astype(np.float32), cv2.INTER_AREA)
            sub = (slice(None, None, 10), slice(None, None, 10)); qs = q[sub] + n * .4; zs = sz[sub] + z0; vis = np.ones(zs.shape, bool)
            for e in np.arange(2.5, 110, .5): p = qs - d * e; i = ((p[..., 1] - gy[0]) * 2).round().astype(int).clip(0, len(gy) - 1); j = ((p[..., 0] - gx[0]) * 2).round().astype(int).clip(0, len(gx) - 1); vis &= S_[i, j] < zs + e / s + .6
            vis = cv2.resize(vis.astype(np.uint8), (nx, nz), interpolation=0) > 0; vis &= pic.max(2) > 4; own = np.zeros((nz, nx), bool)
            for u0, u1, v0, v1 in w["quads"]: own[max(int((h - (v1 - z0)) / RES), 0):max(int((h - (v0 - z0)) / RES), 0), max(int(min(u0, u1) / RES), 0):int(max(u0, u1) / RES) + 1] = True
            vis &= own; q_ = (vis.sum() / max(own.sum(), 1)) * f ** .5
            if best is None or q_ > best[0]: best = (q_, k, pic, vis, (s, sc), (dx, dv), f, own)
        if best is None or best[3].sum() < .25 * best[7].sum(): res.append(dict(id=f"{fid}_{wi}", view=best and best[1], visible=round(float(best[3].sum() / max(best[7].sum(), 1)), 2) if best else 0, wall=w, zones=[])); continue
        _, k, pic, vis, (s, sc_), dx, f, own = best; lab = cv2.cvtColor(pic.astype(np.float32) / 255, cv2.COLOR_BGR2LAB); G = lab[..., 0]; ex, ey = np.abs(cv2.Sobel(G, 5, 1, 0)), np.abs(cv2.Sobel(G, 5, 0, 1)); cw, ch = max(int(round(L / CELL)), 1), max(int(round(h / CELL)), 1)
        mean = lambda q: cv2.resize((q * vis).astype(np.float32), (cw, ch), interpolation=cv2.INTER_AREA); v_ = mean(np.ones_like(G)); wt = cv2.blur(v_, (3, 4)) + 1e-6; bl = lambda q: cv2.blur(mean(q), (3, 4)) / wt; m0 = bl(G); sd = np.sqrt(np.maximum(bl(G * G) - m0 ** 2, 0)); A, B_ = bl(lab[..., 1]), bl(lab[..., 2]); dk = bl((G < 32).astype(np.float32))
        F = np.dstack([m0 / 13, A / 5, B_ / 6, sd / 9, bl(ex) / 14, bl(ey) / 14, dk * 2.2]); ok = v_ > .5; Z = []; split(F, ok, 0, ch, 0, cw, None, Z); zones = []
        for y0, y1, x0, x1 in sorted(Z, key=lambda q: (q[0], q[2])):
            Y0, Y1, X0, X1 = int(y0 * nz / ch), int(y1 * nz / ch), int(x0 * nx / cw), int(x1 * nx / cw); zv = vis[Y0:Y1, X0:X1]; zg = np.where(zv, G[Y0:Y1, X0:X1], np.nan); share = float(zv.mean()); zone = dict(x0=round(X0 * RES, 1), x1=round(X1 * RES, 1), z0=round(h - Y1 * RES, 1), z1=round(h - Y0 * RES, 1), seen=round(share, 2))
            if share > .15:
                rows, cols = np.nan_to_num(np.nanmean(zg, 1), nan=np.nanmean(zg)), np.nan_to_num(np.nanmean(zg, 0), nan=np.nanmean(zg)); px = pic[Y0:Y1, X0:X1][zv]; l = zg[zv]; th = np.median(l) if len(l) else 0; zone.update(storey=pitch(rows, 2.6, 5.2), bay=pitch(cols, 1.1, 8.), light=np.median(px[l >= np.percentile(l, 60)], 0)[::-1].round().tolist(), dark=np.median(px[l <= np.percentile(l, 30)], 0)[::-1].round().tolist(), dark_share=round(float((l < (np.percentile(l, 85) + np.percentile(l, 8)) / 2).mean()), 2))
            zone["own"] = round(float(own[Y0:Y1, X0:X1].mean()), 2)
            if zone["own"] > .1: zones.append(zone)
        show = pic.copy(); hid = own & ~vis; show[~own] = 235; show[hid] = (show[hid] * .35 + np.array([150, 60, 150]) * .4).astype(np.uint8); sc = min(1400 / nx, 1400 / nz, 2.2); show = cv2.resize(show, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA if sc < 1 else cv2.INTER_CUBIC)
        for i, z in enumerate(zones, 1): p, q = (int(z["x0"] / RES * sc), int((h - z["z1"]) / RES * sc)), (int(z["x1"] / RES * sc) - 1, int((h - z["z0"]) / RES * sc) - 1); cv2.rectangle(show, p, q, (0, 0, 255), 2); cv2.putText(show, str(i), (p[0] + 6, p[1] + 30), 0, 1., (0, 0, 0), 5); cv2.putText(show, str(i), (p[0] + 6, p[1] + 30), 0, 1., (0, 255, 255), 2)
        m = 46; pad = np.full((show.shape[0] + 24, show.shape[1] + m, 3), 255, np.uint8); pad[:show.shape[0], m:] = show
        for zt in range(0, int(h) + 1, 10): y = int((h - zt) / RES * sc); cv2.putText(pad, str(zt), (2, min(max(y + 5, 12), show.shape[0])), 0, .5, (0, 0, 0), 1); cv2.line(pad, (m - 8, y), (m, y), (0, 0, 0), 1)
        cv2.imwrite(str(out / f"{fid}_{wi}.jpg"), pad, [1, 88]); res.append(dict(id=f"{fid}_{wi}", view=k, visible=round(float(vis.sum() / max(own.sum(), 1)), 2), scale=[round(sc_, 2), *dx], facing=round(f, 2), ground=round(g, 2), width=round(L, 1), height=round(h, 1), wall=w, zones=zones))
    return fid, res, f"walls {len(W)} big {len(big)} measured {sum(bool(q['zones']) for q in res)} zones {sum(len(q['zones']) for q in res)} s {time.time() - t0:.0f}"


def setup(a, q): AREA.update(a); QUADS.update(q)


def pick(n):
    b = load("buildings.npz", "wv", "wb", "fid", "height", "centre"); w = load("walls_final.npz", "co", "b"); area = lambda q: np.hypot(*(q[:, 1, :2] - q[:, 0, :2]).T) * np.ptp(q[..., 2], 1); have = {k: set(os.listdir(P.ROOT / f"data/raw/ukosne_tiles/onz_z21_{k}")) for k in "NESW"}; N = len(b["fid"]); a0 = np.bincount(b["wb"], area(b["wv"].reshape(-1, 4, 3)), N); a1 = np.bincount(w["b"], area(w["co"]), N); K = []
    for i in np.flatnonzero((b["height"] >= 28) & (a1 > .85 * a0) & (a0 > 1500)):
        x, y = b["centre"][i]; ok = True
        for k in "NESW": X, Y = P.px(np.array([x]), np.array([y])); ok &= f"{int(X[0] // 256)}_{int(Y[0] // 256)}.jpg" in have[k]
        if ok: K.append((float(a0[i]), round(float(b["height"][i])), int(b["fid"][i]), (int(x), int(y))))
    K.sort(reverse=True); print("candidates", len(K)); print(K[:n]); return K


if __name__ == "__main__":
    if sys.argv[1] == "pick": pick(int((sys.argv + ["40"])[2])); sys.exit(0)
    out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True); fids = [int(f.split(":")[0]) for f in sys.argv[3:]]; AREA.update({int(f.split(":")[0]): f.split(":")[1] for f in sys.argv[3:] if ":" in f}); t0 = time.time(); allr = {}; b = load("buildings.npz", "wv", "wb", "fid"); w = load("walls_final.npz", "co", "b"); quads = {}
    for f in fids: i = int(np.flatnonzero(b["fid"] == f)[0]); q = w["co"][w["b"] == i]; h = by_hand(f); quads[f] = h if h is not None else q if len(q) > 3 else b["wv"].reshape(-1, 4, 3)[b["wb"] == i]
    del b, w; print("walls read", round(time.time() - t0), "s", flush=True)
    with Pool(min(6, len(fids)), initializer=setup, initargs=(dict(AREA), quads)) as e:
        for fid, r, msg in e.imap_unordered(one, [(f, out) for f in fids]): allr[fid] = r; print(fid, msg, flush=True)
    assert set(allr) == set(fids), f"not measured: {set(fids) - set(allr)}"
    old = json.loads((out / "walls.json").read_text()) if (out / "walls.json").exists() else {}; old.update({str(k): v for k, v in allr.items()}); (out / "walls.json").write_text(json.dumps(old)); print("done s", round(time.time() - t0))
