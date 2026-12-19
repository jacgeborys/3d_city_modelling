"""Simplified facade model per wall (no photo stickers): colour bands, windows, balconies.
usage: python -I facade_model.py NAME [slices_reg] [debugdir]  -> data/work/NAME/facades.json
- colour: oblique photo pixels that are VISIBLE from the oblique camera (DSM ray test), not windows, not vegetation;
  per-row-band medians merged into bands (plinth etc.); lightness/chroma normalised per BDOT building.
- windows: detected grid (facade_windows.detect on the visibility-masked photo) if it passes the gate ('det'),
  else GENERIC grid: floors from BDOT LICZ_KONDY, column period from the photo's rhythm if clear, else 3.0 m ('gen').
- balconies: LiDAR building cells protruding >= 0.9 m beyond the BDOT wall line (bld_max_050), per wall segment.
All z are metres above the wall's ground zb."""
import sys, os, json, numpy as np, cv2, rasterio, geopandas as gpd
from shapely.geometry import Point
from scipy.ndimage import map_coordinates
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import facade_common as F
name = sys.argv[1]; sl = sys.argv[2] if len(sys.argv) > 2 else "slices_reg"; dbg = sys.argv[3] if len(sys.argv) > 3 else None
import facade_windows as FW   # reuse detect()
b = F.Box(name, sl); RES = 0.05; Bx = json.load(open(b.W + "box.json")); X0, Y0, Z0 = Bx["X"], Bx["Y"], Bx["z0"]
fp = gpd.read_file("D:/QGIS/BODT10k/budynki.shp", bbox=(X0 - 360, Y0 - 360, X0 + 360, Y0 + 360))
FPG = list(fp.geometry.translate(-X0, -Y0)); FL = [float(v) if v == v and v else 0.0 for v in fp["LICZ_KONDY"]]
r = rasterio.open(b.W + "bld_max_050.tif"); BM = r.read(1).astype(np.float32); BM[BM == -9999] = np.nan; BM = np.nan_to_num(BM - Z0, nan=-99); bt = r.transform
import shapely
from shapely.ops import unary_union
FPU = unary_union(FPG); FPB = FPU.boundary
def bld_h(x, y):  # building max height (local z) at local x,y
    return map_coordinates(BM, [((bt.f - Y0) - y) / -bt.e, (x - (bt.c - X0)) / bt.a], order=0, mode='nearest')

def building_of(w):
    (x1, y1), (x2, y2) = w["p"]; m = Point((x1 + x2) / 2 - 0.6 * w["n"][0], (y1 + y2) / 2 - 0.6 * w["n"][1])
    for i, g in enumerate(FPG):
        if g.contains(m): return i
    return -1

def col_period(dev_cols):
    """autocorrelation of the window-column profile -> (period_m, phase_m, strength)"""
    p = dev_cols - dev_cols.mean(); n = len(p)
    if n < int(8 / RES) or p.std() < 1e-6: return None
    ac = np.correlate(p, p, 'full')[n - 1:] / (p.var() * n)
    lo, hi = int(2.4 / RES), int(4.6 / RES)
    if hi >= n // 2: return None
    k = lo + int(np.argmax(ac[lo:hi])); s = ac[k]
    if s < 0.3: return None
    ph = int(np.argmax([p[o::k].mean() for o in range(k)]))
    return k * RES, ph * RES, float(s)

def lab2rgb(l):
    return [float(v) for v in cv2.cvtColor(np.uint8([[np.clip(l, 0, 255)]]), cv2.COLOR_LAB2RGB)[0, 0] / 255.0]

from scipy.spatial import cKDTree
PTS = np.load(b.W + "bld_pts.npy"); PT = cKDTree(PTS[:, :2])
def balconies(w, zb, top):
    """balconies from RAW LiDAR points (building+unclassified): clusters protruding 0.5-2 m beyond the wall's own
    facade-point plane, above 2 m and below the eaves. Returns [t0, t1, depth, zlow, ztop] (z above zb)."""
    (x1, y1), (x2, y2) = w["p"]; L = w["L"]; d = np.array([(x2 - x1) / L, (y2 - y1) / L]); n = np.array(w["n"])
    if FPB.distance(Point((x1 + x2) / 2, (y1 + y2) / 2)) > 0.3 or w["z0"] - zb > 1.0 or top < 5: return []
    idx = PT.query_ball_point([(x1 + x2) / 2, (y1 + y2) / 2], L / 2 + 2.5)
    if not idx: return []
    P = PTS[idx]; t = (P[:, 0] - x1) * d[0] + (P[:, 1] - y1) * d[1]; o = (P[:, 0] - x1) * n[0] + (P[:, 1] - y1) * n[1]; z = P[:, 2] - zb
    ins = (t > 0.3) & (t < L - 0.3)
    wp = ins & (np.abs(o) < 0.8) & (z > 2) & (z < top - 2)
    plane = float(np.median(o[wp])) if wp.sum() > 20 else 0.0
    s = ins & (o > plane + 0.5) & (o < plane + 2.0) & (z > 2.0) & (z < top - 2.0)
    if s.sum() < 12: return []
    ts = np.sort(t[s]); groups = np.split(ts, np.where(np.diff(ts) > 0.6)[0] + 1); segs = []
    for g in groups:
        if len(g) < 12 or g[-1] - g[0] < 0.8: continue
        m = s & (t >= g[0]) & (t <= g[-1]); zz = z[m]
        if zz.max() - zz.min() < 0.6 and len(g) < 40: continue        # thin horizontal ledge / cornice, not a balcony
        dep = float(np.percentile(o[m], 90) - plane)
        # balcony levels: height groups (gap > 1.2 m) with >= 8 returns; stray points (pipes, dishes) are ignored
        zs_ = np.sort(zz); grp = np.split(zs_, np.where(np.diff(zs_) > 1.2)[0] + 1)
        lv = [round(float(q[0]), 2) for q in grp if len(q) >= 8]
        if not lv: continue
        segs.append([round(float(g[0]), 2), round(float(g[-1]), 2), round(min(max(dep, 0.8), 1.8), 2), lv[0], lv[-1], lv])
    if sum(q[1] - q[0] for q in segs) > 0.8 * L: return []            # whole-wall protrusion = eaves / gallery artefact
    return segs

walls = b.walls(2.0); out = {}; per_bld = {}; st = dict(det=0, gen=0, none=0, balc=0, colour=0)
for w in walls:
    k, score = b.best_set(w["n"]); (x1, y1), (x2, y2) = w["p"]
    zb = b.ground((x1 + x2) / 2, (y1 + y2) / 2); top = w["z1"] - zb; bid = building_of(w)
    rec = dict(key=w["key"], p=w["p"], n=w["n"], L=w["L"], zb=zb, top=top, bid=bid, set=k, bands=None, windows=[], balconies=[], wsrc="none")
    vis_frac = 0.0; per = None
    if k is not None and score >= 0.45 and w["L"] >= 3 and top >= 3:
        try:
            im, zb2, top2, k, vis = b.rectify(w, k, RES, with_vis=True)
        except Exception as e: im = None
        if im is not None and im.shape[0] > 20:
            vis_frac = float(vis.mean()); imv = im.copy(); imv[~vis] = 0
            lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.float32)
            loc = cv2.medianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2LAB), 61).astype(np.float32)
            dev = np.linalg.norm((lab - loc) * np.array([0.6, 1, 1]), axis=2)
            veg = (lab[..., 1] < 120) & (lab[..., 2] > 135)               # greenish (OpenCV Lab, 128 = neutral)
            good = vis & (dev < 18) & ~veg
            # window rhythm from the visible part
            if vis_frac > 0.3:
                colv = vis.mean(0) > 0.5
                prof = np.where(colv, ((dev > 25) & vis).mean(0), 0)
                per = col_period(prof)
            # colour per 0.5 m row band
            rows = []
            hb = int(0.5 / RES)
            for y0 in range(int(3.0 / RES) if top > 10 else 0, im.shape[0], hb):   # top 3 m = roof/cornice pixels
                gsel = good[y0:y0 + hb]
                if gsel.sum() > 0.2 * gsel.size:
                    rows.append((top - (y0 + hb) * RES, top - y0 * RES, np.median(lab[y0:y0 + hb][gsel], 0)))
            if len(rows) >= 2:
                bands = [list(rows[0])]
                for z0, z1, c in rows[1:]:
                    if np.linalg.norm(c - bands[-1][2]) < 7: bands[-1][0] = z0; bands[-1][2] = (bands[-1][2] + c) / 2
                    else: bands.append([z0, z1, c])
                # absorb thin bands (< 1 m) into neighbours
                bands = [bb for bb in bands if bb[1] - bb[0] >= 1.0] or bands[:1]
                rec["bands"] = [[float(z0), float(z1), [float(v) for v in c]] for z0, z1, c in bands]
                rec["wallLab"] = [float(v) for v in np.median(lab[good], 0)] if good.sum() > 50 else None
                st["colour"] += 1
            if vis_frac > 0.5:
                FW.LAST = []; r_ = FW.detect(imv)
                bx = np.array(FW.LAST, float) if len(FW.LAST) else np.zeros((0, 4))
                if len(bx) >= 5:   # measured window size from clean blobs (even if the full-grid gate fails)
                    ww, wh = np.median(bx[:, 2]) * RES, np.median(bx[:, 3]) * RES
                    if np.percentile(bx[:, 2], 75) - np.percentile(bx[:, 2], 25) < 0.3 / RES and 0.7 < ww < 2.4 and 0.9 < wh < 2.4:
                        rec["win_size"] = [round(float(ww) + 0.1, 2), round(float(wh) + 0.1, 2)]   # + frame not caught by the mask
                if r_ is not None:
                    ws = [[round(x0 * RES, 2), round(x1_ * RES, 2), round(top - y1_ * RES, 2), round(top - y0_ * RES, 2)] for x0, x1_, y0_, y1_, o in r_["win"]]
                    rec["windows"] = [q for q in ws if q[2] > 0.3 and q[3] < top - 0.3 and q[0] > 0.2 and q[1] < w["L"] - 0.2]; rec["wsrc"] = "det"
            if dbg and vis_frac > 0.2 and len(out) % 7 == 0:
                v = im.copy(); v[~vis] = (v[~vis] * 0.3).astype(np.uint8)
                cv2.imwrite(os.path.join(dbg, "fm_%d.jpg" % len(out)), v)
    rec["vis"] = vis_frac; rec["per"] = per
    rec["balconies"] = balconies(w, zb, top) if w["L"] >= 3 else []
    out["%s" % (w["key"],)] = rec
    if bid >= 0 and rec.get("wallLab"): per_bld.setdefault(bid, []).append((vis_frac * w["L"], rec["wallLab"]))

# ---- per building colour normalisation + generic windows ----
DEF = np.array([185.0, 130.0, 136.0])   # neutral light warm grey (OpenCV Lab) when nothing is visible
bsize = {}
for rec in out.values():
    if rec.get("win_size") and rec["bid"] >= 0: bsize.setdefault(rec["bid"], []).append(rec["win_size"])
bsize = {k: list(np.median(np.array(v), 0)) for k, v in bsize.items()}
bcol = {}
for bid, lst in per_bld.items():
    wts = np.array([a for a, _ in lst]) + 1e-3; labs = np.array([c for _, c in lst])
    Lm = np.percentile(labs[:, 0], 80); sun = labs[:, 0] >= 0.85 * Lm                       # sunlit side lightness
    ab = (labs[sun, 1:] * wts[sun, None]).sum(0) / wts[sun].sum()                           # chroma from sunlit walls only
    bcol[bid] = np.array([min(Lm * 1.03, 235), *ab])
for key, rec in out.items():
    base = bcol.get(rec["bid"], DEF); wl = rec.get("wallLab")
    if wl and rec["vis"] >= 0.35 and (rec["bid"] not in bcol or wl[0] >= 0.85 * base[0]):
        base = np.array([max(wl[0], 0.92 * base[0]), wl[1], wl[2]])   # sunlit, well-visible wall keeps its own colour
    # else: shaded in the photo (sky-lit, bluish, dark) -> building colour from its sunlit walls
    if rec["bands"] and wl:
        rec["bands"] = [[z0, z1, lab2rgb(base + np.array([c[0] - wl[0], 0.5 * (c[1] - wl[1]), 0.5 * (c[2] - wl[2])]))] for z0, z1, c in rec["bands"]]
    else:
        rec["bands"] = [[0.0, rec["top"], lab2rgb(base)]]
    rec["colour_src"] = "photo" if rec["bid"] in bcol or wl else "default"
    # generic window grid
    if rec["wsrc"] != "det" and rec["L"] >= 2.5 and rec["top"] >= 3:
        nf = FL[rec["bid"]] if rec["bid"] >= 0 else 0
        btop = rec["top"]
        if nf <= 0: nf = max(1, int(round((btop - 1.2) / 2.9)))
        hs = float(np.clip((btop - 1.5) / nf, 2.6, 3.1)); f0 = 0.6
        per = rec["per"]; P = per[0] if per else 3.0; ph = per[1] if per else None
        L = rec["L"]; ws_ = rec.get("win_size") or bsize.get(rec["bid"]); wwid = min(ws_[0], 0.8 * P) if ws_ else min(1.45, 0.55 * P)
        whei = min(ws_[1], hs - 1.0) if ws_ else min(1.5, hs - 1.25)
        if ph is None:
            ncol = max(1, int((L - 1.0) / P)); start = (L - (ncol - 1) * P) / 2
            cs = [start + i * P for i in range(ncol)]
        else:
            c0 = ph + P / 2 if per else 0
            cs = list(np.arange(c0 % P, L, P))
        cs = [c for c in cs if c - wwid / 2 > 0.4 and c + wwid / 2 < L - 0.4]
        wins = []
        for i in range(int(nf)):
            fl = f0 + i * hs
            for c in cs:
                inb = any(bb[0] - 0.2 < c < bb[1] + 0.2 and bb[3] - 1.5 < fl < bb[4] - 0.5 for bb in rec["balconies"])
                if inb: wins.append([round(c - 0.45, 2), round(c + 0.45, 2), round(fl + 0.05, 2), round(fl + 2.2, 2), 1])   # balcony door
                else: wins.append([round(c - wwid / 2, 2), round(c + wwid / 2, 2), round(fl + 0.85, 2), round(fl + 0.85 + whei, 2), 0])
        rec["windows"] = [q for q in wins if q[3] < rec["top"] - 0.4]; rec["wsrc"] = "gen" if rec["windows"] else "none"
        rec["floor_h"] = hs; rec["floors"] = nf
    st[rec["wsrc"]] += 1; st["balc"] += len(rec["balconies"])
for rec in out.values(): rec.pop("wallLab", None)
json.dump(out, open(b.W + "facades.json", "w"))
print("walls", len(out), st, "buildings with photo colour", len(bcol))
