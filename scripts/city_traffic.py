"""Street traffic for the flyover (py -3.8): simulates cars, vans, buses and trams on the BDOT10k carriageways -> data/work/city/traffic_v2.npz

  py -3.8 -W ignore scripts/city_traffic.py [seconds] [sim|photo] [output name, e.g. traffic_film.npz]

One line per carriageway in BDOT; driving directions come from OSM (osm_oneway), else a main road with a parallel twin is one-way with the twin on the left.
Vehicles follow the one ahead (intelligent driver model), stop at red lights, turn at junctions. Volumes, lights and routes are invented.
Output per vehicle kind: position and heading every 1/4 s; static kerbside cars; also the cleaned aerial photo (painted cars removed, markings drawn).
"""
import glob, json, math, sqlite3, struct, sys, time
from pathlib import Path
import cv2
import numpy as np
import shapely
from scipy.ndimage import gaussian_filter1d, map_coordinates
from scipy.spatial import cKDTree
from shapely.geometry import LineString

ROOT = Path(__file__).resolve().parents[1]; D = ROOT / "data/work/city"; DB = "D:/QGIS/bdot_basemap/Warszawa/"
OX, OY = 636409., 487105.; SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 and __name__ == "__main__" else 30.; T0 = time.time(); rng = np.random.default_rng(11)
CX0, CY0, R = 200., 450., 3300.; KEY = .25; WARM = 150.; DT = .25
SPEED = {"droga główna ruchu przyśpieszonego": 18.5, "droga główna": 13.9, "droga zbiorcza": 12.5, "droga lokalna": 8.5, "droga dojazdowa": 7.}
GAP = {"droga główna ruchu przyśpieszonego": 34, "droga główna": 38, "droga zbiorcza": 55, "droga lokalna": 170, "droga dojazdowa": 300}
log = lambda *a: print(f"[{time.time() - T0:4.0f}s]", *a, flush=True)


def layer(code, cols, r):
    f = glob.glob(DB + f"*__OT_{code}.gpkg"); out = []
    if not f: return out
    db = sqlite3.connect("file:" + f[0].replace("\\", "/") + "?mode=ro", uri=True)
    for blob, *a in db.execute(f"SELECT geometria, {cols} FROM OT_{code}"):
        x0, x1, y0, y1 = struct.unpack_from("<4d", blob, 8)
        if x1 > OX + CX0 - r and x0 < OX + CX0 + r and y1 > OY + CY0 - r and y0 < OY + CY0 + r:
            g = shapely.force_2d(shapely.from_wkb(bytes(blob[40:])))
            for l in getattr(g, "geoms", [g]): out.append((np.array(l.coords) - (OX, OY), *a))
    db.close(); return out


def unit(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def oneway(lines, names, lo, hi):
    """+1 / -1: drive along / against the digitised direction because a parallel twin of the same street lies left / right; 0: two-way."""
    P, I, Tn = [], [], []
    for i, l in enumerate(lines):
        s = LineString(l); d = np.arange(4, max(s.length - 2, 5), 10); p = np.array([s.interpolate(k).coords[0] for k in d]); q = np.array([s.interpolate(k + 1).coords[0] for k in d]); P.append(p); Tn.append(unit(q - p)); I.append(np.full(len(d), i))
    P, I, Tn = np.vstack(P), np.concatenate(I), np.vstack(Tn); tree = cKDTree(P); vote = np.zeros(len(lines)); cnt = np.zeros(len(lines))
    for a, near in enumerate(tree.query_ball_point(P, hi)):
        i = I[a]; cnt[i] += 1; best = None
        for b in near:
            if I[b] == i or names[I[b]] != names[i] or names[i] is None or abs(Tn[a] @ Tn[b]) < .94: continue
            v = P[b] - P[a]; side = Tn[a][0] * v[1] - Tn[a][1] * v[0]; along = abs(v @ Tn[a])
            if lo < abs(side) and along < 8 and (best is None or abs(side) < abs(best)): best = side
        if best is not None: vote[i] += np.sign(best)
    return np.where(np.abs(vote) > .45 * cnt, np.sign(vote), 0).astype(int)


def osm_points():
    """Points every 5 m on the drivable OSM roads: position, direction of the line, +1 / -1 one-way along / against it, 0 two-way."""
    import re
    from pyproj import Transformer
    f = Transformer.from_crs(4326, 2180, always_xy=True).transform; P, Tn, O = [], [], []; db = sqlite3.connect("file:" + str(D / "osm/warsaw_osm.gpkg").replace("\\", "/") + "?mode=ro", uri=True)
    ok = ("motorway", "trunk", "primary", "secondary", "tertiary", "residential", "unclassified", "living_street", "service"); size = (0, 32, 48, 48, 64)
    for blob, hw, tags in db.execute("SELECT geom, highway, other_tags FROM lines WHERE highway IS NOT NULL"):
        if hw.replace("_link", "") not in ok: continue
        g = shapely.from_wkb(bytes(blob[8 + size[(blob[3] >> 1) & 7]:])); c = np.array(g.coords)[:, :2]; c = np.c_[f(c[:, 0], c[:, 1])] - (OX, OY)
        if abs(c[:, 0] - CX0).min() > R + 200 or abs(c[:, 1] - CY0).min() > R + 200: continue
        t = tags or ""; one = re.search(r'"oneway"=>"([^"]+)"', t); one = one.group(1) if one else ("yes" if "roundabout" in t else "no"); s = LineString(c); d = np.arange(.5, max(s.length - 1, 1), 5); p = shapely.get_coordinates(shapely.line_interpolate_point(s, d)); q = shapely.get_coordinates(shapely.line_interpolate_point(s, d + .5))
        P.append(p); Tn.append(unit(q - p)); O.append(np.full(len(d), {"yes": 1, "-1": -1}.get(one, 0)))
    db.close(); return np.vstack(P), np.vstack(Tn), np.concatenate(O)


def osm_oneway(lines, guess):
    """Driving direction from the local OSM cut: +1 / -1 along / against the BDOT line, 0 two-way; the old guess stays where OSM has no matching road."""
    P, Tn, O = osm_points(); tree = cKDTree(P); out = np.array(guess); n = [0, 0, 0]
    for i, l in enumerate(lines):
        s = LineString(l); d = np.arange(min(3, s.length / 2), s.length, 8); p = shapely.get_coordinates(shapely.line_interpolate_point(s, d)); t = unit(shapely.get_coordinates(shapely.line_interpolate_point(s, np.minimum(d + .5, s.length))) - shapely.get_coordinates(shapely.line_interpolate_point(s, d - .3))); v = []
        for a, near in enumerate(tree.query_ball_point(p, 9)):
            near = [b for b in near if abs(t[a] @ Tn[b]) > .9]
            if near: b = min(near, key=lambda b: np.hypot(*(P[b] - p[a]))); v.append(O[b] * np.sign(t[a] @ Tn[b]))
        if len(v) >= max(1, len(d) * .4): k = float(np.mean(v)); new = int(np.sign(k)) if abs(k) > .5 else 0; n[0] += 1; n[1] += new != guess[i]; n[2] += new * guess[i] < 0; out[i] = new
    log("OSM directions: lines", len(lines), "matched", n[0], "changed", n[1], "of these reversed", n[2], "one-way now", int((out != 0).sum())); return out


class Heights:
    def __init__(s):
        t = np.load(D / "terrain.npz"); s.dem, s.step, s.h, s.c = t["dem"], float(t["step"]), float(t["half"]), t["centre"]
        w = json.loads((D / "water.json").read_text()); s.decks = [d for d in w["decks"] if d["river"]]; s.level = w["level"]
    def ground(s, x, y): k = s.step; x, y = np.asarray(x, float), np.asarray(y, float); return map_coordinates(s.dem, [np.ravel(y - s.c[1] + s.h) / k, np.ravel(x - s.c[0] + s.h) / k], order=1, mode="nearest").reshape(x.shape)
    def __call__(s, x, y):
        g = s.ground(x, y); shape = np.shape(x); P = np.c_[np.ravel(x), np.ravel(y)]; z = np.ravel(g).copy()
        for d in s.decks:
            c = np.array(d["c"]); a, b = c[0], c[-1]; L = np.hypot(*(b - a)); t = (b - a) / L; u = (P - a) @ t; v = np.abs((P - a) @ [-t[1], t[0]]); ok = v < d["w"] / 2 + 5; on = ok & (u >= -2) & (u <= L + 2); z[on] = d["z"]
            for e, k in ((a, -u), (b, u - L)):
                m = ok & (k > 0) & (k < 170); far = e + (t if e is b else -t) * 170; zz = max(float(s.ground(far[0], far[1])), s.level + 1) + .3; z[m] = np.maximum(z[m], d["z"] + (zz - d["z"]) * k[m] / 170)
        return z.reshape(shape)


WAY = {}


def network():
    rows = [r for r in layer("SKJZ_L", "KLASADROGI, SZEROKOSCNAWIERZCHNI, POLOZENIE, IDENTYFIKATORULIC, KATEGORIAISTNIENIA", R) if r[5] == "eksploatowany"]
    main_ = [r for r in rows if r[1] in SPEED]; lines = [r[0] for r in main_]; big = [r[1] in list(SPEED)[:3] for r in main_]
    way = oneway(lines, [r[4] if b else None for r, b in zip(main_, big)], 5.5, 42); way = osm_oneway(lines, way)
    WAY.update({l.tobytes(): int(k) for l, k in zip(lines, way)}); E = []                                                                    # directed edges
    for (l, cls, w, pos, street, _), k in zip(main_, way):
        w = w or 6.; under = bool(pos and pos.startswith("pod")); L = float(np.hypot(*np.diff(l, axis=0).T).sum())
        if L < 1: continue
        for sgn in ((k,) if k else (1, -1)):
            n = max(1, int(w / 3.1)) if k else max(1, int(w / 2 / 2.9)); off = [(-w / 2 + (j + .5) * w / n) if k else -(j + .5) * (w / 2 / n) for j in range(n)]
            E.append(dict(c=l[::sgn], L=L, cls=cls, lanes=n, off=off if k else off, v=SPEED[cls], street=street, under=under, one=bool(k), w=w))      # offset to the left of travel, negative = right
    return rows, E


def simulate(E):
    ends = np.array([[e["c"][0], e["c"][-1]] for e in E]).reshape(-1, 2); _, node = np.unique(np.round(ends, 1), axis=0, return_inverse=True); node = node.ravel().reshape(-1, 2); a, b = node.T; Nn = node.max() + 1
    out = [[] for _ in range(Nn)]
    for i, n in enumerate(a): out[n].append(i)
    head = lambda e, end: math.atan2(*(e["c"][-1] - e["c"][-2] if end else e["c"][1] - e["c"][0])[::-1])
    hin, hout = np.array([head(e, 1) for e in E]), np.array([head(e, 0) for e in E]); L = np.array([e["L"] for e in E]); v0 = np.array([e["v"] for e in E]); lanes = np.array([e["lanes"] for e in E])
    rank = {k: 3. / (i + 1) for i, k in enumerate(SPEED)}; nxt = []
    for i, e in enumerate(E):
        o, p = [], []
        for j in out[b[i]]:
            d = abs((hout[j] - hin[i] + math.pi) % (2 * math.pi) - math.pi)
            if d < 2.1 and not (a[j] == b[i] and b[j] == a[i]): o.append(j); p.append(rank[E[j]["cls"]] * (4 if d < .5 else 1) * (2 if E[j]["street"] == e["street"] else 1))
        nxt.append((o, np.cumsum(p) / sum(p)) if o else (o, p))
    # lights: junctions of two larger streets, all nodes of one crossing share a clock
    pos = np.zeros((Nn, 2)); pos[a] = [e["c"][0] for e in E]; pos[b] = [e["c"][-1] for e in E]; st = [set() for _ in range(Nn)]
    for i, e in enumerate(E):
        if e["cls"] in list(SPEED)[:3]: st[a[i]].add(e["street"]); st[b[i]].add(e["street"])
    lit = np.array([len(s - {None}) >= 2 for s in st]); clock = np.zeros(Nn); free = np.flatnonzero(lit); tree = cKDTree(pos[free]) if len(free) else None; done = set()
    for q in free:
        if q in done: continue
        g = free[tree.query_ball_point(pos[q], 45)]; c = rng.uniform(0, 80)
        for k in g:
            if k not in done: clock[k] = c; done.add(k)
    axis = (np.round(hin / (math.pi / 2) + .15) % 2).astype(int); red = lambda t: lit[b] & (((t + clock[b] + 40 * axis) % 80) > 40)
    # vehicles
    e, s, ln = [], [], []
    for i, q in enumerate(E):
        for k in range(q["lanes"]):
            d = rng.exponential(GAP[q["cls"]])
            while d < q["L"] - 1: e.append(i); s.append(d); ln.append(k); d += 8 + rng.exponential(GAP[q["cls"]])
    e, s, ln = np.array(e), np.array(s), np.array(ln); n = len(e); v = v0[e] * .6; want = rng.normal(1., .11, n); kind = rng.choice(4, n, p=[.60, .27, .10, .03]); kind[(kind == 3) & (v0[e] < 12)] = 0; size = np.array([4.5, 4.7, 5.6, 12.])[kind]
    pick = lambda i: nxt[i][0][int(np.searchsorted(nxt[i][1], rng.random()))] if nxt[i][0] else -1
    tgt = np.array([pick(i) for i in e]); starts = np.flatnonzero([len(out[a[i]]) and not any(b[j] == a[i] for j in range(0)) for i in range(len(E))]); log("directed edges", len(E), "one-way", sum(q["one"] for q in E), "lights", int(lit.sum()), "vehicles", n)
    wait = np.zeros(n); rec = []; steps = int((WARM + SECONDS + 2) / DT)
    geo = []
    for q in E: c = q["c"]; geo.append((np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))], c, unit(np.diff(c, axis=0))))
    width = max(len(g[0]) for g in geo); S = np.full((len(E), width), 1e12); 
    for i, g in enumerate(geo): S[i, :len(g[0])] = g[0]
    Cx = np.zeros((len(E), width, 2)); Tx = np.zeros((len(E), width, 2)); Off = np.zeros((len(E), max(lanes)))
    for i, (q, g) in enumerate(zip(E, geo)): Cx[i, :len(g[1])] = g[1]; Tx[i, :len(g[2])] = g[2]; Off[i, :len(q["off"])] = q["off"]
    under = np.array([q["under"] for q in E])
    for k in range(steps):
        t = k * DT; key = e * 8 + ln; o = np.lexsort((s, key)); gap = np.full(n, 1e4); dv = np.zeros(n); same = key[o][1:] == key[o][:-1]; i0, i1 = o[:-1][same], o[1:][same]; gap[i0] = s[i1] - s[i0] - size[i1]; dv[i0] = v[i0] - v[i1]
        last = np.r_[~same, True]; f = o[last]; first = np.full(len(E) * 8 + 8, -1); st_ = o[np.r_[True, ~same]]; first[key[st_]] = st_
        rest = L[e[f]] - s[f]; g = tgt[f]; ok = g >= 0; ld = np.full(len(f), -1); ld[ok] = first[g[ok] * 8 + np.minimum(ln[f][ok], lanes[g[ok]] - 1)]; m = ld >= 0; gap[f[m]] = rest[m] + s[ld[m]] - size[ld[m]]; dv[f[m]] = v[f[m]] - v[ld[m]]
        stop = red(t)[e[f]] & (rest > 1.5) & (rest > v[f] ** 2 / 9 - 2); h = f[stop]; q = rest[stop] - 3.; c = q < gap[h]; gap[h[c]] = q[c]; dv[h[c]] = v[h[c]]
        turn = np.zeros(n); ok2 = tgt >= 0; turn[ok2] = np.abs((hout[tgt[ok2]] - hin[e[ok2]] + math.pi) % (2 * math.pi) - math.pi); near = L[e] - s < 14; vm = v0[e] * want; vm = np.where(near & (turn > .6), np.minimum(vm, 5.), vm)
        gg = np.maximum(gap, .3); des = 2. + np.maximum(0, v * 1.3 + v * dv / (2 * math.sqrt(1.6 * 2.2))); acc = 1.6 * (1 - (v / vm) ** 4 - (des / gg) ** 2); v = np.clip(v + np.clip(acc, -6, 2) * DT, 0, None); v = np.where(gap < 1., 0, v)
        atred = np.zeros(n, bool); atred[h] = True; wait = np.where((v < .3) & ~atred, wait + DT, 0); v = np.where((wait > 45) & (L[e] - s < 12), 2.5, v); s = s + v * DT
        over = np.flatnonzero(s >= L[e])
        for i in over:
            j = tgt[i]
            if j < 0: j = int(rng.integers(len(E))); s[i] = 0.; e[i] = j; ln[i] = rng.integers(lanes[j]); 
            else: s[i] -= L[e[i]]; e[i] = j; ln[i] = min(ln[i], lanes[j] - 1); s[i] = min(s[i], L[j] - .01)
            tgt[i] = pick(e[i])
        if t >= WARM - 1:
            w = (S[e] <= s[:, None]).sum(1) - 1; w = np.clip(w, 0, width - 2); tt = Tx[e, w]; p = Cx[e, w] + tt * (s - S[e, w])[:, None]; p = p + np.c_[-tt[:, 1], tt[:, 0]] * Off[e, ln][:, None]; rec.append(np.c_[p, tt, v, under[e]])
    rec = np.array(rec, np.float32); log("mean speed", round(float(rec[..., 4].mean()), 1), "standing", round(float((rec[..., 4] < .3).mean()), 2), "at lights", round(float((rec[-1][:, 4][lit[b[e]]] < .3).mean()), 2), "elsewhere", round(float((rec[-1][:, 4][~lit[b[e]]] < .3).mean()), 2)); return rec, kind


def tracks(rec):
    """Smooth lane changes and corners; cut vehicles that jump to another road."""
    p = rec[..., :2]; jump = np.hypot(*np.moveaxis(np.diff(p, axis=0), -1, 0)).max(0) > 14; q = gaussian_filter1d(p, 1.6, axis=0); h = gaussian_filter1d(rec[..., 2:4], 2.2, axis=0); under = rec[..., 5].max(0) > 0
    keep = ~jump & ~under; k = int(1 / DT); return q[k:, keep], np.unwrap(np.arctan2(h[k:, keep, 1], h[k:, keep, 0]), axis=0), keep


def trams(H):
    rows = [r for r in layer("SKTR_L", "RODZAJPOJAZDUSZYNOWEGO, POLOZENIE", R)]; log("rail kinds", {r[1] for r in rows}); rows = [r for r in rows if "tram" in str(r[1]).lower() and not str(r[2]).startswith("pod")]; log("tram lines", len(rows))
    if not rows: return None
    m = shapely.line_merge(shapely.MultiLineString([r[0] for r in rows])); L = [np.array(g.coords) for g in getattr(m, "geoms", [m]) if g.length > 170]; way = oneway(L, ["t"] * len(L), 2., 9.); P, Y = [], []; t = np.arange(0, SECONDS + 1 + KEY, KEY)
    for l, k in zip(L, way):
        s = LineString(l[::k or 1]); d = rng.uniform(40, 300)
        while d < s.length - 40:
            stopping = rng.random() < .3; vv = 0. if stopping else rng.uniform(7, 12); u = d + vv * t
            if u[-1] < s.length - 2:
                for c in (0, -10.6, -21.2):                                    # three articulated sections
                    a = np.array([s.interpolate(max(x + c, 0)).coords[0] for x in u]); b = np.array([s.interpolate(max(x + c - 6, 0)).coords[0] for x in u]); P.append((a + b) / 2); Y.append(np.unwrap(np.arctan2(*(a - b).T[::-1])))
            d += rng.uniform(260, 700)
    log("tram sections", len(P)); return np.stack(P, 1), np.stack(Y, 1)


def parked(rows, H):
    out = []; inner = [r[0] for r in rows if r[1] == "droga wewnętrzna"]; WAY.update({l.tobytes(): int(k) for l, k in zip(inner, osm_oneway(inner, [0] * len(inner)))})
    for l, cls, w, pos, *_ in rows:
        if cls not in ("droga lokalna", "droga dojazdowa", "droga wewnętrzna") or (pos and pos.startswith("pod")): continue
        s = LineString(l); w = w or 5.
        for side in (-1, 1):
            if rng.random() < .4: continue
            for d in np.arange(9, s.length - 9, 6.1):
                if rng.random() < .55: p, q = np.array(s.interpolate(d).coords[0]), np.array(s.interpolate(d + 1).coords[0]); u = q - p; o = side * (w / 2 + .75); out.append((p[0] - u[1] * o, p[1] + u[0] * o, math.atan2(u[1], u[0]) + (math.pi if (WAY.get(l.tobytes(), 0) or -side) < 0 else 0)))
    return np.array(out)


def photo(rows, E, src, dst, west, south, size, res):
    """Aerial photo with the roads rebuilt: local asphalt tone instead of the photographed cars, then lane lines and crossings."""
    im = cv2.imdecode(np.fromfile(str(src), np.uint8), 1) if isinstance(src, Path) else src; n = im.shape[0]; px = lambda c: np.round(np.c_[(np.asarray(c)[:, 0] + OX - west) / res, (south + size - OY - np.asarray(c)[:, 1]) / res] * 16).astype(np.int32); mask = np.zeros(im.shape[:2], np.uint8)
    for l, cls, w, pos, *_ in rows:
        if cls in SPEED and not (pos and pos.startswith("pod")): cv2.polylines(mask, [px(l)], False, 255, max(1, round(((w or 6) + .4) / res)), cv2.LINE_AA, 4)
    b = round(12 / res); h, w_ = im.shape[0] // b, im.shape[1] // b; small = np.zeros((h, w_, 3), np.float32); wt = np.zeros((h, w_), np.float32)
    for i in range(h):
        for j in np.flatnonzero(mask[i * b:(i + 1) * b, :w_ * b].reshape(b, w_, b).any((0, 2))):
            m = mask[i * b:(i + 1) * b, j * b:(j + 1) * b] > 200
            if m.sum() > 12: small[i, j] = np.median(im[i * b:(i + 1) * b, j * b:(j + 1) * b][m], 0); wt[i, j] = 1
    k = lambda a: cv2.GaussianBlur(a, (0, 0), 1.6); tone = k(small * wt[..., None]) / np.maximum(k(wt), 1e-3)[..., None]; g = tone.mean(2, keepdims=True); tone = g + (tone - g) * .4; tone = np.clip(tone, 62, 135)
    line = np.zeros(im.shape[:2], np.uint8)
    for q in E:
        if q["under"] or q["cls"] not in list(SPEED)[:3]: continue
        s = LineString(q["c"]); off = q["off"]; o = [(x + y) / 2 for x, y in zip(off[:-1], off[1:])]
        for x in o:
            d = 14.
            while d < s.length - 14:                                          # 4 m dash, 8 m gap
                p, r = np.array(s.interpolate(d).coords[0]), np.array(s.interpolate(d + 4).coords[0]); u = unit(r - p); v = np.array([-u[1], u[0]]) * x; cv2.line(line, tuple(px([p + v])[0].tolist()), tuple(px([r + v])[0].tolist()), 150 if res > .3 else 255, 1, cv2.LINE_AA, 4); d += 12
        if not q["one"]: cv2.polylines(line, [px(q["c"])], False, 110, 1, cv2.LINE_AA, 4)
    ky, kx = tone.shape[0] / (h * b), tone.shape[1] / (w_ * b)
    for y in range(0, im.shape[0], 1000):                                     # strips: the whole sheet in floats would need ~6 GB
        o = im[y:y + 1000]; hh, ww = o.shape[:2]; m = mask[y:y + 1000]
        t = cv2.warpAffine(tone.astype(np.float32), np.float32([[kx, 0, .5 * kx - .5], [0, ky, (.5 + y) * ky - .5]]), (ww, hh), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
        grain = cv2.GaussianBlur(rng.standard_normal((hh, ww), np.float32), (0, 0), .8) * 6
        a = (m.astype(np.float32) / 255 * .93)[..., None]; q = o * (1 - a) + (t + grain[..., None]) * a
        f = (line[y:y + 1000].astype(np.float32) / 255 * .75)[..., None] * (m > 100)[..., None]; im[y:y + 1000] = (q * (1 - f) + 225 * f).clip(0, 255).astype(np.uint8)
    new = im; cv2.imencode(".jpg", new, [1, 94])[1].tofile(str(dst)); log("photo", dst.name, im.shape, "road share", round(float((mask > 0).mean()), 3)); return mask


def moving():
    H = Heights(); rows, E = network(); log("roads", len(rows)); rec, kind = simulate(E); q, yaw, keep = tracks(rec); kind = kind[keep]; out = {}
    z = np.stack([H(a[:, 0], a[:, 1]) for a in q[::4]]); z = np.stack([np.interp(np.arange(len(q)), np.arange(0, len(q), 4), z[:, i]) for i in range(z.shape[1])], 1)
    for i, name in enumerate(("car", "suv", "van", "bus")): m = kind == i; out[name] = np.concatenate([q[:, m], z[:, m, None], yaw[:, m, None]], 2).astype(np.float32)
    t = trams(H)
    if t: out["tram"] = np.concatenate([t[0], H(t[0][..., 0], t[0][..., 1])[..., None], t[1][..., None]], 2).astype(np.float32)
    p = parked(rows, H); out["parked"] = np.c_[p[:, :2], H(p[:, 0], p[:, 1]), p[:, 2]].astype(np.float32); np.savez(D / (sys.argv[3] if len(sys.argv) > 3 else "traffic_v2.npz"), key=KEY, region=(CX0, CY0, R), **out); log({k: v.shape for k, v in out.items()})


def photos():
    rows, E = network(); A = ROOT / "data/raw/ortho_city"; photo(rows, E, A / "core.jpg", D / "core_clean.jpg", 634600, 484600, 6000, .5)
    # sharper sheet for the Old Town, where the camera is lowest (local 5 cm orthophoto of 2025)
    import rasterio
    from rasterio.windows import from_bounds
    d = rasterio.open(glob.glob(str(ROOT / "data/raw/ortho_2025/*A-c-1-1.tif"))[0]); w, s, n = OX + 850, OY + 1240, 700; a = d.read([3, 2, 1], window=from_bounds(w, s, w + n, s + n, d.transform), out_shape=(3, 3500, 3500), resampling=rasterio.enums.Resampling.average).transpose(1, 2, 0)
    c = cv2.imdecode(np.fromfile(str(A / "core.jpg"), np.uint8), 1); r = int((490600 - s - n) / .5); k = int((w - 634600) / .5); c = c[r:r + 1400, k:k + 1400]; a = np.clip(a.astype(np.float32) * (c.reshape(-1, 3).mean(0) / a.reshape(-1, 3).mean(0)), 0, 255).astype(np.uint8); photo(rows, E, a, D / "oldtown_clean.jpg", w, s, n, .2)


if __name__ == "__main__":
    mode = sys.argv[2] if len(sys.argv) > 2 else "all"
    if mode != "photo": moving()
    if mode != "sim": photos()
