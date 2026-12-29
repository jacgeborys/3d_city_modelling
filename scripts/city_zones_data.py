"""Facade zones measured on the 2022 obliques (py -3.8): where the pattern of a wall changes, upwards and sideways, separately for every side of a building.

  py -3.8 -W ignore scripts/city_zones_data.py pick [n]           -> list of tall buildings that still have a generated facade and lie under the 4.6 cm photos
  py -3.8 -W ignore scripts/city_zones_data.py merge OUT names.json... fid...  -> data/work/city/zones.json (names.json: what each zone is, by readers following OUT/FORM.md)
  py -3.8 -W ignore scripts/city_zones_data.py compare OUT a.json b.json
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
        np.savez_compressed(out / f"{fid}_{wi}.npz", pic=pic, vis=vis)
        for i, z in enumerate(zones, 1): p, q = (int(z["x0"] / RES * sc), int((h - z["z1"]) / RES * sc)), (int(z["x1"] / RES * sc) - 1, int((h - z["z0"]) / RES * sc) - 1); cv2.rectangle(show, p, q, (0, 0, 255), 2); cv2.putText(show, str(i), (p[0] + 6, p[1] + 30), 0, 1., (0, 0, 0), 5); cv2.putText(show, str(i), (p[0] + 6, p[1] + 30), 0, 1., (0, 255, 255), 2)
        m = 46; pad = np.full((show.shape[0] + 24, show.shape[1] + m, 3), 255, np.uint8); pad[:show.shape[0], m:] = show
        for zt in range(0, int(h) + 1, 10): y = int((h - zt) / RES * sc); cv2.putText(pad, str(zt), (2, min(max(y + 5, 12), show.shape[0])), 0, .5, (0, 0, 0), 1); cv2.line(pad, (m - 8, y), (m, y), (0, 0, 0), 1)
        cv2.imwrite(str(out / f"{fid}_{wi}.jpg"), pad, [1, 88]); res.append(dict(id=f"{fid}_{wi}", view=k, visible=round(float(vis.sum() / max(own.sum(), 1)), 2), scale=[round(sc_, 2), *dx], facing=round(f, 2), ground=round(g, 2), width=round(L, 1), height=round(h, 1), wall=w, zones=zones))
    return fid, res, f"walls {len(W)} big {len(big)} measured {sum(bool(q['zones']) for q in res)} zones {sum(len(q['zones']) for q in res)} s {time.time() - t0:.0f}"


def spacing(prof, lo, hi):
    """Repeat length of a profile (m) by its strongest comb of three harmonics, and how clear it is (0-1)."""
    x = np.arange(len(prof)) * RES; L = len(prof) * RES; y = prof - cv2.GaussianBlur(prof.astype(np.float32).reshape(-1, 1), (0, 0), 1.2 * hi / RES).ravel(); y = y * np.hanning(len(y)); e = (y ** 2).sum() * len(y) / 2 + 1e-9
    if L < 2.2 * lo: return None, 0.
    p = np.exp(np.linspace(np.log(lo), np.log(min(hi, L / 2)), 260)); amp = lambda f: np.abs(np.exp(-2j * np.pi * np.outer(f, x)) @ y) ** 2 / e; c = amp(1 / p) + .6 * amp(2 / p) + .4 * amp(3 / p) - .5 * amp(.5 / p); i = int(c.argmax()); return float(p[i]), float(min(c[i], 1))


def shares(G, ok, bay, storey):
    """Width and height share of the dark openings in one folded cell."""
    out = []
    for ax, p in ((0, bay), (1, storey)):
        if not p: out.append(None); continue
        w = ok.sum(ax); m = np.where(w > 0, (G * ok).sum(ax) / np.maximum(w, 1), np.nan); k = ((np.arange(len(m)) * RES) % p / p * 24).astype(int); c = np.array([np.nanmedian(m[k == j]) if (k == j).any() else np.nan for j in range(24)]); c = np.where(np.isfinite(c), c, np.nanmean(c)); out.append(float((c < (c.max() + c.min()) / 2).mean()))
    return out


GLASS = (("dark teal", "petrol"), ("dark green", "petrol"), ("dark blue", "ink"), ("dark navy", "ink"), ("bronze", "umber"), ("brown", "umber"), ("gold", "umber"), ("green", "petrol"), ("teal", "petrol"), ("turquoise", "jade"), ("light blue", "blue"), ("pale", "steel"), ("blue", "steel"), ("grey", "smoke"), ("gray", "smoke"), ("black", "coal"), ("dark", "coal"))      # words -> glass kinds of city_landmarks.py
def tint(word): return next((k for w, k in GLASS if w in (word or "").lower()), "smoke")


def merge(out, names, fids):
    """zones.json: every wall of a building cut into rectangles with one pattern each. Hidden parts take the pattern above them; walls too small or hidden to measure take the levels of the measured side that faces most nearly the same way (marked inferred)."""
    from collections import Counter, defaultdict
    W = json.loads((out / "walls.json").read_text()); N = {}; [N.update(json.loads((out / f).read_text(encoding="utf8"))) for f in names]; res = {}
    for fid in fids:
        sides, params, st_all = [], {}, []
        for q in W[str(fid)]:
            m = N.get(q["id"])
            if not q["zones"] or not m or not m.get("wall_visible", True) or m.get("sure") == "low": continue
            z = np.load(out / f"{q['id']}.npz"); G = cv2.cvtColor(z["pic"], 6).astype(np.float32); vis = z["vis"]; h, w = q["height"], q["width"]; cells = []
            for i, zn in enumerate(q["zones"], 1):
                g = m["zones"].get(str(i), "hidden"); parts = [(zn["x0"], zn["x1"], zn["z0"], zn["z1"], g)]
                for c in m.get("missed", []):
                    if c.get("zone") != i or "at_m" not in c: continue
                    a = float(c["at_m"])
                    if c.get("cut") == "height" and zn["z0"] + 2 < a < zn["z1"] - 2: parts = [(zn["x0"], zn["x1"], zn["z0"], a, c.get("below", g)), (zn["x0"], zn["x1"], a, zn["z1"], c.get("above", g))]
                    elif c.get("cut") == "side" and zn["x0"] + 2 < a * w < zn["x1"] - 2: parts = [(zn["x0"], a * w, zn["z0"], zn["z1"], c.get("left", g)), (a * w, zn["x1"], zn["z0"], zn["z1"], c.get("right", g))]
                cells += [(*c[:4], c[4] if c[4] in m["groups"] else None) for c in parts]
            area = Counter()
            for x0, x1, z0, z1, g in cells:
                if g: area[g] += (x1 - x0) * (z1 - z0)
            if not area: continue
            for g in area:
                mk = np.zeros_like(vis); big = max((c for c in cells if c[4] == g), key=lambda c: (c[1] - c[0]) * (c[3] - c[2])); x0, x1, z0, z1 = big[:4]; sl = (slice(int((h - z1) / RES), int((h - z0) / RES)), slice(int(x0 / RES), int(x1 / RES))); g_, v_ = G[sl], vis[sl]; col = lambda ax: np.where(v_.sum(ax) > 0, (g_ * v_).sum(ax) / np.maximum(v_.sum(ax), 1), np.nan)
                fill = lambda a: np.where(np.isfinite(a), a, np.nanmean(a)) if np.isfinite(a).any() else np.zeros_like(a); st, cs = spacing(fill(col(1)), 2.7, 5.) if g_.size else (None, 0.); bay, cb = spacing(fill(col(0)), 1.1, 7.5) if g_.size else (None, 0.); st = st if cs > .2 else None; bay = bay if cb > .2 else None; sh = shares(g_, v_, bay, st) if g_.size else [None, None]
                params[q["id"], g] = {**{k: m["groups"][g].get(k) for k in ("pattern", "wall", "wall_rgb", "glass", "balconies")}, "storey": st, "bay": bay, "open_w": sh[0], "open_h": sh[1], "clear": [round(cs, 2), round(cb, 2)]}; st_all += [st] * int(area[g] > 60 and st is not None)
                ad = " ".join(str(m["groups"][g].get(k, "")) for k in ("wall", "note")).lower()
                if any(t in ad for t in ("billboard", "banner", "advert", "mesh cover")): params[q["id"], g]["pattern"] = None      # hoarding on the wall: takes the pattern of the building
            sides.append(dict(q=q, cells=cells, main=area.most_common(1)[0][0], n=np.array(q["wall"]["n"])))
        if not sides: print(fid, "no readable side"); continue
        vote = {t: Counter() for t in ("glass", "main")}; mine = {k: v for k, v in params.items() if k[0].startswith(f"{fid}_")}      # one glass for the whole building, the word most of its surface got; light and reflections differ per side
        for q in sides:
            for x0, x1, z0, z1, g in q["cells"]:
                if g and mine[q["q"]["id"], g]["pattern"]: v = mine[q["q"]["id"], g]; a = (x1 - x0) * (z1 - z0) * q["q"]["visible"]; vote["main"][q["q"]["id"], g] += a; vote["glass"][tint(v["glass"])] += a * (v["pattern"] not in ("blank", "louvre"))
        if not vote["main"]: print(fid, "no readable side"); continue
        lead = mine[vote["main"].most_common(1)[0][0]]
        for k, v in mine.items(): params[k] = {**(v if v["pattern"] else lead), "glass": vote["glass"].most_common(1)[0][0] or "smoke"}
        storey = float(np.median(st_all)) if st_all else 3.5; ps = [p for w in walls(fid) for p in [w]]; rects = []; got = {q["q"]["id"]: q for q in sides}; ids = {tuple(np.round(q["wall"]["a"] + q["wall"]["b"], 1)): q["id"] for q in W[str(fid)]}
        for w in ps:
            L = float(np.hypot(*np.subtract(w["b"], w["a"]))); me = got.get(ids.get(tuple(np.round(w["a"] + w["b"], 1)))); s = me or max(sides, key=lambda q: float(q["n"] @ np.array(w["n"]))); base = max(s["q"]["wall"]["z0"], s["q"]["ground"]); cells = s["cells"]
            def group(x, z):
                """Pattern at a point; x is dropped for walls that only borrow levels."""
                hits = [c for c in cells if c[4] and c[2] <= z - base < c[3] and (not me or c[0] <= x < c[1])]
                if not me and hits: hits = [max(hits, key=lambda c: c[1] - c[0])]
                if hits: return hits[0][4]
                up = sorted((c for c in cells if c[4] and c[2] >= z - base and (not me or c[0] <= x < c[1])), key=lambda c: c[2]); return up[0][4] if up and up[0][2] - (z - base) < 40 else s["main"]
            xs = sorted({round(v, 1) for q in w["quads"] for v in q[:2]} | ({round(v, 1) for c in cells for v in c[:2] if 0 < v < L} if me else set())); zs = sorted({round(v, 1) for q in w["quads"] for v in q[2:]} | {round(base + v, 1) for c in cells for v in c[2:4] if w["z0"] < base + v < w["z1"]}); g = {}
            for i, (a, b) in enumerate(zip(xs[:-1], xs[1:])):
                for j, (c, d) in enumerate(zip(zs[:-1], zs[1:])):
                    x, z = (a + b) / 2, (c + d) / 2
                    if any(min(q[:2]) - .06 <= x <= max(q[:2]) + .06 and q[2] <= z <= q[3] for q in w["quads"]): g[i, j] = group(x, z)
            while g:                                                         # largest rectangles of one pattern
                (i, j), k = min(g.items()); i1, j1 = i, j
                while g.get((i, j1 + 1)) == k: j1 += 1
                while all(g.get((i1 + 1, t)) == k for t in range(j, j1 + 1)): i1 += 1
                for a in range(i, i1 + 1):
                    for b in range(j, j1 + 1): del g[a, b]
                u = lambda x: (np.array(w["a"]) + (np.array(w["b"]) - np.array(w["a"])) * x / L).round(2).tolist(); rects.append(dict(a=u(xs[i]), b=u(xs[i1 + 1]), z0=zs[j], z1=zs[j1 + 1], inferred=me is None, **{**params[s["q"]["id"], k], "storey": params[s["q"]["id"], k]["storey"] or storey}))
        res[str(fid)] = rects; c = Counter(r["pattern"] for r in rects); print(fid, "sides read", len(sides), "pieces", len(rects), dict(c), "storey", round(storey, 2), flush=True)
    (D / "zones.json").write_text(json.dumps(res)); print("zones.json", len(res), "buildings", sum(map(len, res.values())), "pieces")


def compare(out, a, b):
    """How far two readers of the same pictures agree."""
    A, B_ = (json.loads((out / f).read_text(encoding="utf8")) for f in (a, b)); W = {q["id"]: q for r in json.loads((out / "walls.json").read_text()).values() for q in r}; tot = same = pat = 0.; rgb = []
    for k in A:
        if k not in B_: print("missing", k); continue
        for i, z in enumerate(W[k]["zones"], 1):
            s = (z["x1"] - z["x0"]) * (z["z1"] - z["z0"]) * z["own"]; x, y = (q[k]["groups"].get(q[k]["zones"].get(str(i))) for q in (A, B_)); tot += s; same += s * ((x is None) == (y is None)); pat += s * ((x or {}).get("pattern") == (y or {}).get("pattern"))
            if x and y: rgb.append(np.abs(np.subtract(x["wall_rgb"], y["wall_rgb"])).mean())
    print(f"agree on wall or not {same / tot:.0%}, on the pattern {pat / tot:.0%} of the area; wall colour differs by {np.median(rgb):.0f} of 255 (median)")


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
    out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == "compare": compare(out, *sys.argv[3:5]); sys.exit(0)
    if sys.argv[1] == "merge":
        names = [a for a in sys.argv[3:] if a.endswith(".json")]; fids = [int(a) for a in sys.argv[3:] if not a.endswith(".json")]; b = load("buildings.npz", "fid"); w = load("walls_final.npz", "co", "b")
        for f in fids: QUADS[f] = w["co"][w["b"] == int(np.flatnonzero(b["fid"] == f)[0])]
        merge(out, names, fids); sys.exit(0)
    fids = [int(f.split(":")[0]) for f in sys.argv[3:]]; AREA.update({int(f.split(":")[0]): f.split(":")[1] for f in sys.argv[3:] if ":" in f}); t0 = time.time(); allr = {}; b = load("buildings.npz", "wv", "wb", "fid"); w = load("walls_final.npz", "co", "b"); quads = {}
    for f in fids: i = int(np.flatnonzero(b["fid"] == f)[0]); q = w["co"][w["b"] == i]; h = by_hand(f); quads[f] = h if h is not None else q if len(q) > 3 else b["wv"].reshape(-1, 4, 3)[b["wb"] == i]
    del b, w; print("walls read", round(time.time() - t0), "s", flush=True)
    with Pool(min(6, len(fids)), initializer=setup, initargs=(dict(AREA), quads)) as e:
        for fid, r, msg in e.imap_unordered(one, [(f, out) for f in fids]): allr[fid] = r; print(fid, msg, flush=True)
    assert set(allr) == set(fids), f"not measured: {set(fids) - set(allr)}"
    old = json.loads((out / "walls.json").read_text()) if (out / "walls.json").exists() else {}; old.update({str(k): v for k, v in allr.items()}); (out / "walls.json").write_text(json.dumps(old)); print("done s", round(time.time() - t0))
