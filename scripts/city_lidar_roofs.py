"""Roof shapes from the 2025 LiDAR surface for ordinary buildings in the centre, and a sharper roof photo (py -3.8).

  py -3.8 -W ignore scripts/city_lidar_roofs.py            [roofs] [photo]
Input: buildings.npz (city_data.py), dsm_050.npy (0.5 m highest-return surface, 3.3 x 3 km), ortho_2025 (5 cm).
Each such roof is split into planes (crisp faces, vertical steps); where planes explain under 60 % of it, a triangulated surface is used instead. A roof whose model height is off by more than 0.6 m over 12 % of its area becomes a triangulated surface that follows the LiDAR within 0.4 m; correct flat roofs stay.
data/work/city/lidar_roofs.npz: gone (centres of roof polygons to delete), v, t (triangles), wall quads w with colour wc (gables and steps under the new edge). roof_photo.jpg + .json: 0.4 m photo.
"""
import glob, json, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import cv2
import numpy as np
import shapely
from scipy.interpolate import LinearNDInterpolator
from scipy.ndimage import distance_transform_edt, map_coordinates
from scipy.spatial import Delaunay
ROOT = Path(__file__).resolve().parents[1]; D = ROOT / "data/work/city"; A = ROOT / "data/work/auto"; T0 = time.time(); TOL = .40; CELL = .5
LOOSE, SHARE = 1., .60                                                         # plane tolerance factor and least share of a roof on planes (city_oldtown_roofs.py relaxes both)
SKIP = {84204, 150282}                                                          # church of the Holy Trinity and MSN: modelled by hand in city_special.py
log = lambda *a: print(f"[{time.time() - T0:4.0f}s]", *a, flush=True)
P = json.loads((A / "prep.json").read_text())["dsm"]; X0, Y1 = P["x0"], P["y1"]


def surface(poly, higher, zs, base):
    """Triangles that follow the LiDAR over one roof polygon; `higher` = parts covered by a taller block."""
    x0, y0, x1, y1 = poly.bounds; c0, r0 = int((x0 - X0) / CELL) - 3, int((Y1 - y1) / CELL) - 3; c1, r1 = int((x1 - X0) / CELL) + 4, int((Y1 - y0) / CELL) + 4
    if c0 < 0 or r0 < 0 or r1 > P["shape"][0] or c1 > P["shape"][1]: return None
    z = np.array(DSM[r0:r1, c0:c1], np.float32); gx, gy = np.meshgrid(X0 + (np.arange(c0, c1) + .5) * CELL, Y1 - (np.arange(r0, r1) + .5) * CELL)
    core = shapely.contains_xy(poly.buffer(-.55), gx, gy) & np.isfinite(z)
    if higher is not None: core &= ~shapely.contains_xy(higher.buffer(.6), gx, gy)
    if core.sum() < 24: return None
    lo, hi = zs; core &= (z > max(base + 2., lo - 3.)) & (z < hi + 14.)            # trees over the roof and holes beside it stay out
    if core.sum() < 24: return None
    off = np.abs(z - (lo + hi) / 2)[core] if hi - lo < .3 else np.ones(core.sum()) * 9
    if (off > .6).mean() < .12: return None                                     # a flat roof at the right height
    i = distance_transform_edt(~core, return_indices=True)[1]; f = cv2.medianBlur(z[i[0], i[1]], 3); f = cv2.bilateralFilter(f, 5, .35, 1.2)
    flat = faceted(poly, core, f, gx, gy, lo, np.random.default_rng(int(abs(x0) * 10)))
    if flat is not None: return (*flat, 1, 1)
    at = lambda q: map_coordinates(f, [(Y1 - q[:, 1]) / CELL - .5 - r0, (q[:, 0] - X0) / CELL - .5 - c0], order=1, mode="nearest")
    rings = [poly.exterior, *poly.interiors]; edge = []
    for r in rings:
        c = np.array(r.coords)[:-1]
        for a, b in zip(c, np.roll(c, -1, 0)): n = max(1, int(np.ceil(np.hypot(*(b - a)) / 1.5))); edge.append(a + (b - a) * (np.arange(n) / n)[:, None])
    e = np.unique(np.round(np.vstack(edge), 3), axis=0); g = np.c_[gx[core], gy[core]]; gz = f[core]; pts = e; pz = at(e)
    for _ in range(14):                                                         # add the worst point of every bad triangle until the surface fits
        try: t = Delaunay(pts)
        except Exception: return None
        s = t.find_simplex(g); err = np.abs(LinearNDInterpolator(t, pz)(g) - gz); err = np.where(np.isfinite(err), err, 0); o = np.argsort(-err); o = o[err[o] > TOL]
        if not len(o) or len(pts) > 1500: break
        _, u = np.unique(s[o], return_index=True); add = o[u]; pts = np.vstack([pts, g[add]]); pz = np.r_[pz, gz[add]]
    t = Delaunay(pts).simplices; m = pts[t].mean(1); area = np.cross(pts[t[:, 1]] - pts[t[:, 0]], pts[t[:, 2]] - pts[t[:, 0]]); t = t[shapely.contains_xy(poly, m[:, 0], m[:, 1]) & (np.abs(area) > 1e-3)]; area = np.cross(pts[t[:, 1]] - pts[t[:, 0]], pts[t[:, 2]] - pts[t[:, 0]]); t[area < 0] = t[area < 0][:, ::-1]
    if not len(t): return None
    h = np.sort(np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1); d = np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]); _, i, n = np.unique(h, axis=0, return_index=True, return_counts=True); d = d[i[n == 1]]      # open edges, inside on the left
    a, b = pts[d[:, 0]], pts[d[:, 1]]; za, zb = pz[d[:, 0]], pz[d[:, 1]]; low = np.minimum(np.minimum(za, zb), lo) - .4
    return np.c_[pts, pz].astype(np.float32), t.astype(np.int32), np.stack([np.c_[a, low], np.c_[b, low], np.c_[b, zb], np.c_[a, za]], 1).astype(np.float32), g, gz


def planes(f, gx, gy, core, rng):
    """Label map of flat or sloping faces: the best supported plane first, then the next on what is left. -> labels (-1 = none), coefficients (z = a x + b y + c)."""
    h, w = f.shape; lab = np.full(f.shape, -1, np.int32); co = []; x, y = gx - gx.mean(), gy - gy.mean(); k = np.ones((5, 5), np.float32); er = cv2.erode(core.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    S = lambda a: cv2.boxFilter(a.astype(np.float32), -1, (5, 5)); sx, sy = S((x - cv2.blur(x, (5, 5))) ** 2), S((y - cv2.blur(y, (5, 5))) ** 2); A = (S(x * f) - S(x) * S(f)) / np.maximum(S(x * x) - S(x) ** 2, 1e-6); B = (S(y * f) - S(y) * S(f)) / np.maximum(S(y * y) - S(y) ** 2, 1e-6); M = S(f)      # local slope and height
    free = core.copy()
    for _ in range(16):
        q = np.flatnonzero(free & er)
        if len(q) < 24: break
        c = q[rng.integers(len(q), size=26)]; a, b = np.clip(A.flat[c], -1.7, 1.7), np.clip(B.flat[c], -1.7, 1.7); d = M.flat[c] - a * x.flat[c] - b * y.flat[c]; u = np.flatnonzero(free); u_ = u if len(u) < 2500 else u[rng.integers(len(u), size=2500)]; e = np.abs(np.outer(a, x.flat[u_]) + np.outer(b, y.flat[u_]) + d[:, None] - f.flat[u_]); i = int((e < .28 * LOOSE).sum(1).argmax()); g = np.array([a[i], b[i], d[i]])
        for _ in range(2):
            m = free & (np.abs(g[0] * x + g[1] * y + g[2] - f) < .32 * LOOSE)
            if m.sum() < 16: break
            g = np.linalg.lstsq(np.c_[x[m], y[m], np.ones(m.sum())], f[m], rcond=None)[0]
        m = cv2.morphologyEx((free & (np.abs(g[0] * x + g[1] * y + g[2] - f) < .35 * LOOSE)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)); n, l, st, _ = cv2.connectedComponentsWithStats(m, connectivity=4); hit = False
        for j in range(1, n):
            if st[j, 4] >= 32:                                                  # 8 m2
                v = l == j; z = np.linalg.lstsq(np.c_[x[v], y[v], np.ones(v.sum())], f[v], rcond=None)[0]
                if np.hypot(z[0], z[1]) < .06: z = np.array([0, 0, np.median(f[v])])
                lab[v] = len(co); co.append((z[0], z[1], z[2] - z[0] * gx.mean() - z[1] * gy.mean())); free &= ~v; hit = True
        if not hit: free.flat[c[i]] = False; free[l == int(np.argmax(np.r_[0, st[1:, 4]]))] &= False if n > 1 else True
    return lab, np.array(co)


def faceted(poly, core, f, gx, gy, lo, rng):
    """Crisp roof: one polygon per plane, lifted onto it, with a vertical edge down to the old level."""
    lab, co = planes(f, gx, gy, core, rng)
    if len(co) == 0 or (lab >= 0).sum() < SHARE * core.sum(): return None
    i = distance_transform_edt(lab < 0, return_indices=True)[1]; lab = lab[i[0], i[1]]; n = len(co)      # chimneys, units and edges join the nearest face
    if n > 1: vote = np.stack([cv2.boxFilter((lab == j).astype(np.float32), -1, (5, 5)) for j in range(n)]); lab = vote.argmax(0)
    V, T, W, k = [], [], [], 0; ox, oy = gx[0, 0], gy[0, 0]
    for j in range(n):
        m = cv2.resize((lab == j).astype(np.uint8), None, fx=2, fy=2, interpolation=0); cs, hi = cv2.findContours(cv2.copyMakeBorder(m, 2, 2, 2, 2, 0), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
        for q, c in enumerate(cs):
            if len(c) < 6 or hi[0][q][3] >= 0: continue
            P_ = lambda c: np.c_[ox + (c[:, 0, 0] - 2.5) * CELL / 2, oy - (c[:, 0, 1] - 2.5) * CELL / 2]; holes = [P_(cs[e]) for e in range(len(cs)) if hi[0][e][3] == q and len(cs[e]) > 14]; g = shapely.Polygon(P_(c), holes).buffer(0).simplify(.75).buffer(.22, join_style=2).intersection(poly)
            for u in getattr(g, "geoms", [g]):
                if u.geom_type != "Polygon" or u.area < 3: continue
                a, b, d = co[j]; rings = [np.array(r.coords)[:-1] for r in (shapely.geometry.polygon.orient(u).exterior, *shapely.geometry.polygon.orient(u).interiors)]
                t = shapely.constrained_delaunay_triangles(u) if hasattr(shapely, "constrained_delaunay_triangles") else None; tri = [np.array(q.exterior.coords)[:3] for q in t.geoms] if t is not None else ear(rings)
                if not len(tri): continue
                p = np.vstack(tri); z = np.maximum(a * p[:, 0] + b * p[:, 1] + d, lo - 1.5); V.append(np.c_[p, z]); q3 = np.arange(len(p)).reshape(-1, 3); s_ = np.cross(p[q3[:, 1]] - p[q3[:, 0]], p[q3[:, 2]] - p[q3[:, 0]]); q3[s_ < 0] = q3[s_ < 0][:, ::-1]; T.append(q3 + k); k += len(p)
                for r in rings: e = np.roll(r, -1, 0); z0, z1 = (np.maximum(a * o[:, 0] + b * o[:, 1] + d, lo - 1.5) for o in (r, e)); low = np.minimum(np.minimum(z0, z1) - .3, lo - .4); W.append(np.stack([np.c_[r, low], np.c_[e, low], np.c_[e, z1], np.c_[r, z0]], 1))
    return (np.vstack(V).astype(np.float32), np.vstack(T).astype(np.int32), np.vstack(W).astype(np.float32)) if V else None


def ear(rings):
    """Triangles of a polygon with holes: Delaunay on its corners plus points along the edges, kept inside."""
    P_ = []
    for r in rings:
        for a, b in zip(r, np.roll(r, -1, 0)): n = max(1, int(np.hypot(*(b - a)) / 2.5)); P_.append(a + (b - a) * (np.arange(n) / n)[:, None])
    p = np.unique(np.round(np.vstack(P_), 3), axis=0)
    if len(p) < 3: return []
    try: t = Delaunay(p).simplices
    except Exception: return []
    g = shapely.Polygon(rings[0], rings[1:]).buffer(.02); m = p[t].mean(1); return list(p[t[shapely.contains_xy(g, m[:, 0], m[:, 1])]])


def job(a):
    global DSM
    DSM = np.load(A / "dsm_050.npy", mmap_mode="r"); out = []
    for k, polys, zlo, zhi, pitched, cen, base, colour in a:
        S = [shapely.Polygon(p[:, :2]).buffer(0) for p in polys]; groups = [[i] for i in np.flatnonzero(~pitched)] + ([list(np.flatnonzero(pitched))] if pitched.any() else []); mid = (zlo + zhi) / 2
        for g in groups:
            u = shapely.unary_union([S[i].buffer(.02) for i in g]).buffer(-.02) if len(g) > 1 else S[g[0]]; lo, hi = float(zlo[g].min()), float(zhi[g].max()); up = [S[i] for i in range(len(S)) if i not in g and mid[i] > hi + .5]; up = shapely.unary_union(up) if up else None; V, T, W, n = [], [], [], 0; ok = crisp = True
            for p in getattr(u, "geoms", [u]):
                if p.geom_type != "Polygon" or p.area < 12: continue
                r = surface(p.simplify(.05), up, (lo, hi), base)
                if r is None: ok = False; break
                crisp &= len(r[3:]) == 2 and np.ndim(r[3]) == 0; V.append(r[0]); T.append(r[1] + n); W.append(r[2]); n += len(r[0])
            if ok and V: out.append((cen[g], np.vstack(V), np.vstack(T), np.vstack(W), colour, k if pitched[g[0]] else -1, lo, crisp))
    return out


def roofs():
    b = np.load(D / "buildings.npz"); rn, rv, rb, rk = b["rn"], b["rv"], b["rb"], b["rk"]; st = np.r_[0, np.cumsum(rn)[:-1]]; cen = np.add.reduceat(rv, st) / rn[:, None]; lo, hi = np.minimum.reduceat(rv[:, 2], st), np.maximum.reduceat(rv[:, 2], st); fid = b["fid"]; h = b["height"]
    import city_data as C
    x1, y0 = X0 + P["shape"][1] * CELL, Y1 - P["shape"][0] * CELL; c = b["centre"]; use = (c[:, 0] > X0 + 20) & (c[:, 0] < x1 - 20) & (c[:, 1] > y0 + 20) & (c[:, 1] < Y1 - 20) & ~np.isin(fid, list(C.LANDMARKS | SKIP)) & ~b["palace"].astype(bool) & (h < 70)
    wb = b["wb"]; tone = np.zeros((len(fid), 3)); base = np.full(len(fid), 1e9); tone[wb] = b["wc"]; np.minimum.at(base, wb, b["wv"][..., 2].min(1)); order = np.argsort(rb, kind="stable"); s = np.searchsorted(rb[order], np.arange(len(fid) + 1)); J = []
    for k in np.flatnonzero(use):
        i = order[s[k]:s[k + 1]]
        if len(i): J.append((k, [rv[st[q]:st[q] + rn[q]] for q in i], lo[i], hi[i], rk[i, 0] > .5, cen[i], base[k], tone[k]))
    log("buildings in the LiDAR area", len(J)); rng = np.random.default_rng(1); J = [J[i] for i in rng.permutation(len(J))]
    with ProcessPoolExecutor(9) as ex: R = [q for c in ex.map(job, [J[i:i + 60] for i in range(0, len(J), 60)]) for q in c]
    # gables, ridges and chimneys of the replaced pitched roofs go too
    eave = np.full(len(fid), 1e9)
    for q in R:
        if q[5] >= 0: eave[q[5]] = q[6]
    part = lambda c, i: c[c[:, 2] > eave[i] + .15]; parts = np.vstack([part(b["wv"].mean(1), wb), part(b["tv"].mean(1), b["tb"]), part(b["ex"][:, :3], b["eb"])]).astype(np.float32)
    log("crisp", sum(bool(r[7]) for r in R), "of", len(R), "old roof parts", len(parts))
    n = np.cumsum([0] + [len(r[1]) for r in R]); np.savez(D / "lidar_roofs.npz", parts=parts, gone=np.vstack([r[0] for r in R]).astype(np.float32), gi=np.repeat(np.arange(len(R)), [len(r[0]) for r in R]), ti=np.repeat(np.arange(len(R)), [len(r[2]) for r in R]), wi=np.repeat(np.arange(len(R)), [len(r[3]) for r in R]), v=np.vstack([r[1] for r in R]), t=np.vstack([r[2] + k for r, k in zip(R, n)]), w=np.vstack([r[3] for r in R]), wc=np.vstack([np.tile(r[4], (len(r[3]), 1)) for r in R]).astype(np.float32))
    log("roofs replaced", len(R), "vertices", n[-1], "triangles", sum(len(r[2]) for r in R), "edge quads", sum(len(r[3]) for r in R), "triangles per roof p50/p99", np.percentile([len(r[2]) for r in R], [50, 99]))


def photo(name="roof_photo", box=None, res=.4):
    """box: x0, y1, width, height in metres; None = the whole LiDAR area."""
    import rasterio
    from rasterio.windows import from_bounds
    OX, OY = 636409., 487105.; w, n, W, H = box or (X0, Y1, P["shape"][1] * CELL, P["shape"][0] * CELL); W, H = int(W / res), int(H / res); core = cv2.imdecode(np.fromfile(str(ROOT / "data/raw/ortho_city/core.jpg"), np.uint8), 1); q = np.float32([[.5 / res * 0 + res / .5, 0, (OX + w - 634600) / .5], [0, res / .5, (490600 - OY - n) / .5]]); out = cv2.warpAffine(core, q, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
    for f in sorted(glob.glob(str(ROOT / "data/raw/ortho_2025/*.tif"))):
        d = rasterio.open(f); b = d.bounds; l, r = max(b.left, OX + w), min(b.right, OX + w + W * res); u, o = min(b.top, OY + n), max(b.bottom, OY + n - H * res)
        if l >= r or o >= u: continue
        j0, i0 = int(np.ceil((l - OX - w) / res)), int(np.ceil((OY + n - u) / res)); j1, i1 = int((r - OX - w) / res), int((OY + n - o) / res); a = d.read([3, 2, 1], window=from_bounds(OX + w + j0 * res, OY + n - i1 * res, OX + w + j1 * res, OY + n - i0 * res, d.transform), out_shape=(3, i1 - i0, j1 - j0), resampling=rasterio.enums.Resampling.average).transpose(1, 2, 0)
        old = out[i0:i1, j0:j1]; ok = a.sum(2) > 0; g = old[ok].mean(0) / a[ok].mean(0); out[i0:i1, j0:j1] = np.where(ok[..., None], np.clip(a * g, 0, 255), old).astype(np.uint8); log(Path(f).name, a.shape, "gain", g.round(2))
    cv2.imencode(".jpg", out, [1, 93])[1].tofile(str(D / (name + ".jpg"))); (D / (name + ".json")).write_text(json.dumps(dict(x0=w, y1=n, w=W * res, h=H * res))); log("photo", out.shape)


if __name__ == "__main__":
    for m in sys.argv[1:] or ("roofs", "photo", "near"): {"roofs": roofs, "photo": photo, "near": lambda: photo("roof_near", (-450., 1580., 2100., 2000.), .2)}[m]()
