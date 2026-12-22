"""Shape helpers for city_data.py: roof wings, parapets and cornices, rooftop plant, balconies, measured window rhythm."""
import math
import cv2
import numpy as np
import shapely
from shapely.geometry import Polygon


def offset(c, d):
    """Closed ring (n,2, counter-clockwise, no repeated end) moved by d metres (+ outwards) with mitred corners, or None."""
    e = np.roll(c, -1, 0) - c; L = np.hypot(*e.T)
    if len(c) < 3 or L.min() < .05: return None
    n = np.stack([e[:, 1], -e[:, 0]], 1) / L[:, None]; p = np.roll(n, 1, 0)
    k = 1 + (n * p).sum(1)
    if k.min() < .25: return None
    r = c + (n + p) / k[:, None] * d
    if d < 0:
        q = np.roll(r, -1, 0) - r
        if ((q * e).sum(1) <= 0).any(): return None
    return r


def ring(poly):
    c = np.array(shapely.geometry.polygon.orient(Polygon(poly.exterior.simplify(.25))).exterior.coords)[:-1]
    return c


def band(c0, z0, c1, z1):
    """Quads joining two rings with the same corners."""
    a, b = np.c_[c0, np.full(len(c0), z0)], np.c_[c1, np.full(len(c1), z1)]
    return np.stack([a, np.roll(a, -1, 0), np.roll(b, -1, 0), b], 1)


def biggest(m):
    """Largest all-true rectangle in a boolean raster: (area, r0, c0, r1, c1)."""
    h = np.zeros(m.shape[1], int); best = (0, 0, 0, 0, 0)
    for r, row in enumerate(m):
        h = np.where(row, h + 1, 0); st = []
        for c in range(len(h) + 1):
            v = h[c] if c < len(h) else 0; s = c
            while st and st[-1][1] >= v:
                s, q = st.pop()
                if q * (c - s) > best[0]: best = (q * (c - s), r - q + 1, s, r + 1, c)
            st.append((s, v))
    return best


def wings(poly, rect, fill):
    """Rectangles (4x2 corners, long side first) whose gable roofs together cover a rectilinear footprint, or []."""
    r = rect if np.hypot(*(rect[1] - rect[0])) >= np.hypot(*(rect[2] - rect[1])) else np.roll(rect, -1, 0)
    if fill > .84: return [r]
    if poly.area > 5000: return []
    ax = r[1] - r[0]; ax /= np.hypot(*ax); R = np.array([ax, [-ax[1], ax[0]]]); o = r.mean(0)
    loc = shapely.transform(poly, lambda p: (p - o) @ R.T); x0, y0, x1, y1 = loc.bounds; s = .5 if poly.area < 220 else 1. if poly.area < 1500 else 1.5
    gx, gy = np.meshgrid(np.arange(x0 + s / 2, x1, s), np.arange(y0 + s / 2, y1, s)); m = shapely.contains_xy(loc, gx, gy)
    total, left, out = m.sum(), m.copy(), []
    for _ in range(6):
        a, r0, c0, r1, c1 = biggest(left)
        if a * s * s < 25: break
        left[r0:r1, c0:c1] = False
        w, h = (c1 - c0) * s, (r1 - r0) * s
        if min(w, h) < 4: continue
        X0, X1, Y0, Y1 = x0 + c0 * s, x0 + c1 * s, y0 + r0 * s, y0 + r1 * s
        if out:                                         # run the ridge into the wing it leans on, so a valley forms
            g = min(w, h) * .5
            if w >= h:
                if m[(r0 + r1) // 2, max(c0 - 2, 0)] and c0 > 1: X0 -= g
                if m[(r0 + r1) // 2, min(c1 + 1, m.shape[1] - 1)] and c1 < m.shape[1] - 1: X1 += g
            else:
                if m[max(r0 - 2, 0), (c0 + c1) // 2] and r0 > 1: Y0 -= g
                if m[min(r1 + 1, m.shape[0] - 1), (c0 + c1) // 2] and r1 < m.shape[0] - 1: Y1 += g
        q = np.array([(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)])
        if h > w: q = np.roll(q, -1, 0)
        out.append(q @ R + o)
        if left.sum() < .08 * total: break
    return out if left.sum() < .25 * total and all(np.hypot(*(q[2] - q[1])) < 20 for q in out) else []


def gable(q, eave, rise, hip, over=.35):
    """Roof faces over one rectangle: list of point lists."""
    ax = q[1] - q[0]; ax = ax / np.hypot(*ax); sd = q[0] - q[3]; deep = np.hypot(*sd); sd = sd / deep * over
    m0, m1 = (q[0] + q[3]) / 2, (q[1] + q[2]) / 2; a, b, c, d = q[0] + sd, q[1] + sd, q[2] - sd, q[3] - sd
    k = deep * hip; z, t = eave - .1, eave + rise
    P = [(*a, z), (*b, z), (*c, z), (*d, z), (*(m0 + ax * k), t), (*(m1 - ax * k), t)]
    return [[P[i] for i in f] for f in ((0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4))]


def slope_share(dsm, dx0, dy1, poly, base):
    """Share of a roof that slopes, and its eave and ridge heights, from a 0.5 m DSM patch."""
    ny, nx = dsm.shape; gx, gy = np.meshgrid(dx0 + (np.arange(nx) + .5) * .5, dy1 - (np.arange(ny) + .5) * .5)
    m = shapely.contains_xy(poly.buffer(-1.2), gx, gy)
    z = cv2.medianBlur(np.nan_to_num(np.asarray(dsm, np.float32), nan=base), 5); m &= z > base + 2
    if m.sum() < 60: return None
    a, b = np.gradient(z, .5); g = np.hypot(a, b)[m]
    return float(((g > .22) & (g < 1.7)).mean()), float(np.percentile(z[m], 8)), float(np.percentile(z[m], 97))


def rhythm(b):
    """(bay m, storey m, window width share, window height share, recess share) of a building measured from the obliques."""
    w = next((w for w in b["walls"] if w["index"] == b["reference_wall"] and w.get("classes")), None)
    if not w: return None
    m = np.array(w["classes"]); cell = w["cell"]; f = max(1, int(w.get("period_floors") or 1)); win = (m == 1) | (m == 2)
    rows = win.mean(1); wide = m.shape[1] * cell
    if wide < 6 or rows.max() < .12: return None
    on = rows > .5 * rows.max(); line = win[on].mean(0) > .5
    n = int((np.diff(np.r_[0, line.astype(int)]) == 1).sum())
    if n < 2: return None
    bay, ww, wh = wide / n, line.sum() * cell / wide, on.sum() / len(rows)
    if not (1.4 < bay < 8.5 and .2 < ww < .93): return None
    return bay, float(np.clip(w["pitch"], 2.6, 4.4)), float(ww), float(np.clip(wh, .32, .78)), float((m == 2).mean())


def plant(poly, z, kind, h, rng, tower):
    """Rooftop boxes (x, y, z, sx, sy, sz, yaw, grey) for a flat roof. kind: 'home', 'office' or 'hall'."""
    inn = poly.buffer(-2.0)
    if inn.is_empty: return []
    inn = max(getattr(inn, "geoms", [inn]), key=lambda g: g.area)
    if inn.area < 25: return []
    r = np.array(inn.minimum_rotated_rectangle.exterior.coords)[:4]
    if np.hypot(*(r[1] - r[0])) < np.hypot(*(r[2] - r[1])): r = np.roll(r, -1, 0)
    u, v = r[1] - r[0], r[3] - r[0]; L, W = np.hypot(*u), np.hypot(*v); yaw = math.atan2(u[1], u[0]); out = []
    shapely.prepare(inn)
    def put(a, b, sx, sy, sz, grey, lift=0.):
        p = r[0] + u * a + v * b; box = Polygon([p + (u / L) * sx / 2 * i + (v / W) * sy / 2 * j for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        if inn.contains(box): out.append((*p, z + lift, sx, sy, sz, yaw, grey))
    if kind == "home":
        n = max(1, round(L / 21))
        for i in range(n): put((i + .5) / n, .5 + rng.uniform(-.06, .06), min(5.2, W * .55), min(4., W * .5), rng.uniform(2.2, 3.), .62)
        for i in range(int(L / 7)): put(rng.random(), rng.uniform(.15, .85), .7, 1.6, 1.3, .5)
    elif kind == "office":
        s, t = (.52, .5) if tower else (rng.uniform(.25, .5), rng.uniform(.3, .5)); hh = rng.uniform(3., 5.) if tower else rng.uniform(2.4, 3.4)
        a = .5 if tower else rng.uniform(.35, .65)
        put(a, .5, L * s, W * t, hh, .48)
        put(a, .5, L * s * .45, W * t * .5, 1.6, .72, hh)
        for i in range(int(min(60, inn.area / 26))): put(rng.random(), rng.random(), *rng.uniform(1.1, 3.4, 2), rng.uniform(.9, 1.9), rng.uniform(.45, .85))
        for i in range(int(L / 9)): put(rng.random(), rng.choice([.12, .88]), rng.uniform(4, 9), .8, .7, .7)
    else:
        for i in range(int(L / 12)): put((i + .5) / max(1, int(L / 12)), .5, 2.2, W * .62, .9, .8)
        for i in range(int(min(30, inn.area / 220))): put(rng.random(), rng.random(), *rng.uniform(1.5, 3.5, 2), 1.5, .7)
    return out


def relief(a, b, z0, z1, base, pitch, bay, u0, bays, ww, wh, depth, out):
    """Real mullions, piers and spandrels in front of a glass wall: members as wide as the recipe's solid share."""
    d = b - a; L = np.hypot(*d); t = d / L; n = np.array([t[1], -t[0]]); yaw = math.atan2(t[1], t[0])
    if ww < .99 and bays > 0:
        w = max(.10, (1 - ww) * bay)
        for k in range(math.ceil(u0 - 1e-6), math.floor(u0 + bays + 1e-6) + 1):
            s = np.clip((k - u0) * bay, w / 2, max(L - w / 2, w / 2)); p = a + t * s + n * depth / 2
            out.append((*p, z0, w, depth, z1 - z0, yaw))
    if wh < .99:
        h = max(.14, (1 - wh) * pitch); m = (a + b) / 2 + n * depth * .42
        for f in range(max(0, math.ceil((z0 - base) / pitch)), int((z1 - base) / pitch + .02) + 1):
            z = base + f * pitch - h / 2
            if z > z0 and z + h < z1 + .6: out.append((*m, z, L + depth * .8, depth * .84, h, yaw))


def loft(L, rec, storey):
    """Facade of a fitted tower: wall quads with bay/storey coordinates, 3D members, roof quads. Rings run counter-clockwise."""
    Z = np.array(L["levels"]); V = np.array(L["rings"]); base = L["base"]; V = np.concatenate([V, V[-1:]]); K = V.shape[1]
    ZZ = np.concatenate([np.repeat(Z[:, None], K, 1), np.array(L["rim"])[None]]); bay = rec["bay"]; top = float(ZZ.max())
    n = max(1, round((top - base) / storey)); pitch = (top - base) / n; ref = V[len(V) // 2]
    q = rec["pattern"]; ww, wh = dict(curtain=(.93, .95), bands=(1.02, .72), grid=(.8, .74), punched=(.55, .55), vertical=(.58, 1.02), panels=(1.02, 1.02))[q]
    ww, wh = rec.get("w", ww), rec.get("h", wh); dp = .16 if ww > .9 else .34
    walls, uv, info, trim, run = [], [], [], [], 0.
    P = np.concatenate([V, ZZ[..., None]], 2)
    for k in range(K):
        j = (k + 1) % K; l = float(np.hypot(*(ref[j] - ref[k])))
        if l < .3: continue
        long = l > 5; bays = max(1, round(l / bay)) if long else l / bay; u0 = 0. if long else run; run = 0. if long else run + bays
        for i in range(len(P) - 1):
            a, b, c, d = P[i, k], P[i, j], P[i + 1, j], P[i + 1, k]
            if max(c[2] - b[2], d[2] - a[2]) < .02: continue
            walls.append((a, b, c, d)); uv.append([(u, (p[2] - base) / pitch) for u, p in ((u0, a), (u0 + bays, b), (u0 + bays, c), (u0, d))]); info.append((l / bays, u0 + bays if long else 1e4))
        if ww < .99:
            w = max(.10, (1 - ww) * bay)
            for m in range(math.ceil(u0 - 1e-6), math.floor(u0 + bays - 1e-6) + 1):
                f = (m - u0) / bays; X = P[:, k] * (1 - f) + P[:, j] * f; t = P[:, j, :2] - P[:, k, :2]; t = t / np.maximum(np.hypot(*t.T), 1e-6)[:, None]
                T = np.c_[t, np.zeros(len(t))] * w / 2; N = np.c_[t[:, 1], -t[:, 0], np.zeros(len(t))] * dp
                for g0, g1 in ((X - T, X - T + N), (X - T + N, X + T + N), (X + T + N, X + T)): trim.append(np.stack([g0[:-1], g1[:-1], g1[1:], g0[1:]], 1))
    if wh < .99:
        h = max(.14, (1 - wh) * pitch); C = V.mean((0, 1))
        for m in range(1, n + 1):
            z = base + m * pitch; i = np.searchsorted(Z, z)
            if z > min(L["rim"]) + .1: break
            f = (z - Z[i - 1]) / (Z[i] - Z[i - 1]) if 0 < i < len(Z) else 0; c = V[i - 1] * (1 - f) + V[min(i, len(V) - 1)] * f if i else V[0]
            o = offset(c, dp * .84)
            if o is None: o = c + (c - C) / np.hypot(*(c - C).T)[:, None] * dp
            trim += [band(c, z - h / 2, o, z - h / 2), band(o, z - h / 2, o, z + h / 2), band(o, z + h / 2, c, z + h / 2)]
    g = L["roof"]; R = np.array([[np.nan if v is None else v for v in r] for r in g["z"]], float)[::2, ::2]; s = g["step"] * 2
    y, x = np.nonzero(np.isfinite(R[:-1, :-1] + R[1:, :-1] + R[:-1, 1:] + R[1:, 1:])); at = lambda a, b: np.stack([g["x0"] + g["step"] / 2 + (x + a) * s, g["y0"] + g["step"] / 2 + (y + b) * s, R[y + b, x + a]], 1)
    roof = np.stack([at(0, 0), at(1, 0), at(1, 1), at(0, 1)], 1)
    return dict(walls=walls, uv=uv, info=info, trim=np.concatenate(trim) if trim else np.zeros((0, 4, 3)), roof=roof, cap=[(*v, Z[-1] - .5) for v in V[-1]], floors=n, carved=ww < .99 or wh < .99)


def wing_job(jobs): return [wings(*j) for j in jobs]


def balconies(a, b, z0, pitch, floors, bay, cols, depth):
    """Boxes for the chosen bays of a wall a->b, every floor above the ground floor."""
    d = b - a; L = np.hypot(*d); t = d / L; n = np.array([t[1], -t[0]]); yaw = math.atan2(t[1], t[0]); out = []
    for k in cols:
        p = a + t * bay * (k + .5) + n * depth / 2
        for f in range(1, floors): out.append((*p, z0 + f * pitch - .12, bay * .9, depth, 1.12, yaw))
    return out
