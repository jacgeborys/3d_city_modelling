"""Real road markings traced from the 2025 aerial photo at 5 cm (py -3.8): lane lines, arrows, crossings, hatching, bus letters, red cycle surfaces.

  py -3.8 -W ignore scripts/city_paint_data.py [test x0 y0 x1 y1 out.jpg]      -> data/work/city/paint.npz: straight strokes as quads, other marks as rings, kind 0 white / 1 red, cover = 100 m tiles that were read
Paint = narrow, colourless and clearly brighter than the asphalt within 1.5 m, on or beside a BDOT10k road. Straight strokes become exact rectangles, the rest keeps its traced outline.
Lost: markings under trees, vehicles and in worn places. Cars are taken out by a YOLO aerial detector first (data/work/city/cars_2025.npy, see city_cars_data.py).
"""
import glob, math, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import cv2
import numpy as np
import rasterio
import shapely
from scipy.ndimage import percentile_filter
from rasterio.windows import from_bounds
sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parents[1]; D = ROOT / "data/work/city"; OX, OY = 636409., 487105.; R = .05; T = 100; PAD = 4.
FILES = sorted(glob.glob(str(ROOT / "data/raw/ortho_2025/*.tif"))); SITE = [(214, 1153), (224, 1153), (232, 1141), (254.5, 1113), (268, 1101), (290, 1077), (306, 1056), (318, 1040), (314, 1030), (300, 1021), (288, 1014), (277, 1012), (250, 1046), (229, 1086), (212, 1116), (206, 1138)]; BOX = (-2050, -2800, 2270, 1940); _open = {}


def ortho(x0, y0, x1, y1, res=R):
    n = round((y1 - y0) / res), round((x1 - x0) / res); out = np.zeros((*n, 3), np.uint8)
    for f in FILES:
        r = _open.setdefault(f, None) or rasterio.open(f); _open[f] = r; b = r.bounds
        if b.right < x0 + OX or b.left > x1 + OX or b.top < y0 + OY or b.bottom > y1 + OY: continue
        a = r.read(window=from_bounds(x0 + OX, y0 + OY, x1 + OX, y1 + OY, r.transform), boundless=True, fill_value=0, out_shape=(3, *n)).transpose(1, 2, 0); m = a.any(2) & ~out.any(2); out[m] = a[m]
    return out


def draw(gs, x0, y1, n, res=R):
    m = np.zeros((n, n), np.uint8)
    for g in gs:
        for p in getattr(g, "geoms", [g]):
            if p.geom_type == "Polygon" and not p.is_empty: cv2.fillPoly(m, [np.round((np.array(p.exterior.coords)[:, :2] - (x0, y1)) * (16 / res, -16 / res)).astype(np.int32)], 1, shift=4)
    return m > 0


def asphalt(x0, y1, n):
    """Traced asphalt (city_kerbs_data.py) at 5 cm, 20 cm in from its edge, so that kerb stones are not taken for paint."""
    if "a" not in _open:
        q = np.load(D / "asphalt.npz"); h, w = q["shape"]; _open["a"] = np.unpackbits(q["m"])[:h * w].reshape(h, w); _open["o"] = float(q["x0"]), float(q["y1"]), float(q["r"])
    a, (ax, ay, r) = _open["a"], _open["o"]; u = ((x0 + (np.arange(n) + .5) * R - ax) / r - .5).astype(np.float32); v = ((ay - y1 + (np.arange(n) + .5) * R) / r - .5).astype(np.float32); j, i = max(0, int(u[0]) - 1), max(0, int(v[0]) - 1); c = a[i:max(i + 1, int(v[-1]) + 3), j:max(j + 1, int(u[-1]) + 3)]
    return cv2.remap(c.astype(np.float32), *np.meshgrid(u - j, v - i), cv2.INTER_LINEAR) > .8 if c.size else np.zeros((n, n), bool)


def trace(x0, y0, size, near, cars=(), surface=False):
    """-> list of (kind, polygon points in local metres)"""
    X, Y1 = x0 - PAD, y0 + size + PAD; n = round((size + 2 * PAD) / R); im = ortho(X, y0 - PAD, x0 + size + PAD, Y1); have = im.any(2)
    if not have.any(): return []
    road = (asphalt(X, Y1, n) if surface else draw(near, X, Y1, n)) & have
    if surface:                                                                 # islands and cycle surfaces at crossings are striped or red but not "asphalt"
        z = np.zeros((n, n), np.uint8); c = crossings(); [cv2.circle(z, (int((x - X) / R), int((Y1 - y) / R)), int(8 / R), 1, -1) for x, y in c[(abs(c[:, 0] - x0 - size / 2) < size) & (abs(c[:, 1] - y0 - size / 2) < size)]]; q = cv2.resize(road.astype(np.uint8), None, fx=.2, fy=.2, interpolation=cv2.INTER_AREA); road |= (z > 0) & (cv2.resize(cv2.dilate(q, np.ones((25, 25), np.uint8)), (n, n), interpolation=cv2.INTER_NEAREST) > 0) & have; road &= ~draw([shapely.Polygon(SITE)], X, Y1, n)
    f = im.astype(np.float32); v = cv2.GaussianBlur(f.mean(2), (0, 0), .8); sat = f.max(2) - f.min(2)
    k = 8; small = cv2.resize(v, None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA).astype(np.uint8); bg = cv2.resize(percentile_filter(small, 32, 9), (n, n), interpolation=cv2.INTER_LINEAR).astype(np.float32)      # asphalt tone within 1.8 m
    hat = cv2.morphologyEx(v, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19)))
    m = (hat > np.maximum(13, .17 * bg)) & (v > bg * 1.12) & (sat < 38 + .08 * v) & road & (bg < 175)
    if len(cars): m &= ~draw(cars, X, Y1, n)
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)); out = []
    N, lab, st, c = cv2.connectedComponentsWithStats(m, connectivity=8)
    for i in range(1, N):
        x, y, w, h, a = st[i]; q = X + c[i][0] * R, Y1 - c[i][1] * R
        if a < 40 or not (x0 <= q[0] < x0 + size and y0 <= q[1] < y0 + size): continue
        s = (lab[y:y + h, x:x + w] == i).astype(np.uint8); s = cv2.copyMakeBorder(s, 1, 1, 1, 1, cv2.BORDER_CONSTANT); C, H = cv2.findContours(s, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE); e = max(C, key=cv2.contourArea); (cx, cy), (rw, rh), _ = r = cv2.minAreaRect(e); L, W = (max(rw, rh) + 1) * R, (min(rw, rh) + 1) * R; fill = a * R * R / (L * W); per = cv2.arcLength(e, True) * R; stroke = 2 * a * R * R / max(per, .1)
        g = lambda p: (np.asarray(p, float).reshape(-1, 2) + (x - 1 + .5, y - 1 + .5)) * (R, -R) + (X, Y1)
        pad = 6; ya, yb, xa, xb = max(0, y - pad), min(n, y + h + pad), max(0, x - pad), min(n, x + w + pad); z = (lab[ya:yb, xa:xb] == i).astype(np.uint8); ring = (cv2.dilate(z, np.ones((11, 11), np.uint8)) > 0) & (cv2.dilate(m[ya:yb, xa:xb], np.ones((5, 5), np.uint8)) == 0); near_ = f[ya:yb, xa:xb][ring]
        if len(near_) < 30: continue
        lum = near_.mean(1); even = np.percentile(lum, 80) / max(np.percentile(lum, 20), 8); tint = np.median(near_, 0); tint = tint.max() / max(tint.min(), 8)      # paint lies on even, colourless asphalt
        if even > 1.42 or tint > 1.30: continue
        if L < .75 or stroke > .62: continue
        if W < .75 and fill > .62 and L / W > 1.8:
            b = cv2.boxPoints(r); out.append((0, g(b), []))
        elif L > 1.2 and a * R * R > .35 and stroke > .085:
            hol = [g(cv2.approxPolyDP(C[j], 1.1, True)) for j in range(len(C)) if H[0][j][3] >= 0 and cv2.contourArea(C[j]) > 40]; out.append((0, g(cv2.approxPolyDP(e, 1.1, True)), [q for q in hol if len(q) > 2]))
    red = (f[..., 0] > f[..., 1] * 1.22) & (f[..., 0] > f[..., 2] * 1.18) & (sat > 26) & road; red = cv2.morphologyEx(cv2.morphologyEx(red.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((21, 21), np.uint8)), cv2.MORPH_OPEN, np.ones((17, 17), np.uint8))
    if len(cars): red[draw(cars, X, Y1, n)] = 0
    C, _ = cv2.findContours(red, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    for e in C:
        p = e.reshape(-1, 2).mean(0); q = X + p[0] * R, Y1 - p[1] * R
        if cv2.contourArea(e) * R * R > 5 and x0 <= q[0] < x0 + size and y0 <= q[1] < y0 + size: out.append((1, (cv2.approxPolyDP(e, 3., True).reshape(-1, 2) + .5) * (R, -R) + (X, Y1), []))
    return out


def roads():
    """BDOT carriageways with 2.5 m to spare, without buildings, tram beds and bridges' undersides."""
    import city_data as C
    g, r = C.layer("SKJZ_L", "KLASADROGI, SZEROKOSCNAWIERZCHNI, POLOZENIE, KATEGORIAISTNIENIA"); A = [shapely.buffer(a, (w or (3.5 if k == "droga wewnętrzna" else 6.)) / 2 + (2.5 if k != "droga wewnętrzna" else 1.), quad_segs=4) for a, (k, w, pos, st) in zip(g, r) if st == "eksploatowany" and not str(pos).startswith("pod")]
    return np.array(A, object), shapely.STRtree(A)


def crossings():
    f = D / "crossings.npy"
    if not f.exists(): from city_ground import osm; np.save(f, shapely.get_coordinates(osm("points", "highway='crossing'", lambda p: '"crossing"=>"unmarked"' not in (p.get("other_tags") or ""))[0]))
    return np.load(f)


def near_cars(x, y, s):
    c = np.load(D / "cars_2025.npy"); c = c[(c[:, 0] > x - 9) & (c[:, 0] < x + s + 9) & (c[:, 1] > y - 9) & (c[:, 1] < y + s + 9)]; return [shapely.Polygon(cv2.boxPoints(((float(v[0]), float(v[1])), (float(v[2]) + .5, float(v[3]) + .5), float(np.degrees(v[4]))))) for v in c]


def job(a):
    cv2.setNumThreads(1); x, y = a; return trace(x, y, T, (), near_cars(x, y, T), True)


if __name__ == "__main__" and sys.argv[1:2] == ["test"]:
    b = list(map(float, sys.argv[2:6])); A, tr = roads(); s = max(b[2] - b[0], b[3] - b[1]); t = time.time(); near = A[tr.query(shapely.box(b[0] - 5, b[1] - 5, b[0] + s + 5, b[1] + s + 5))]; cars = near_cars(b[0], b[1], s)
    P = trace(b[0], b[1], s, near, cars, (D / "asphalt.npz").exists()); print(len(P), "marks", round(time.time() - t, 1), "s"); im = ortho(b[0], b[1], b[0] + s, b[1] + s)[..., ::-1].copy(); o = np.full_like(im, 70)
    for k, p, h in P: cv2.fillPoly(o, [np.round((q - (b[0], b[1] + s)) * (16 / R, -16 / R)).astype(np.int32) for q in (p, *h)], ((235, 235, 235), (60, 60, 190))[k], shift=4)
    cv2.imwrite(sys.argv[6], cv2.resize(np.hstack([im, o]), None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA))


if __name__ == "__main__" and not sys.argv[1:]:
    t = time.time(); _, tr = roads(); J = [(x, y) for x in np.arange(-1790., 2230, T) for y in np.arange(-2480., 1900, T) if len(tr.query(shapely.box(x, y, x + T, y + T)))]; Q, QK, V, RN, PN, PK = [], [], [], [], [], []
    with ProcessPoolExecutor(6) as ex:
        for r in ex.map(job, J, chunksize=6):
            for k, p, h in r:
                if len(p) == 4 and not h: Q.append(p); QK.append(k); continue
                R_ = [q for q in (p, *h) if len(q) > 2]
                if len(p) > 2: V += R_; RN += [len(q) for q in R_]; PN.append(len(R_)); PK.append(k)
    np.savez_compressed(D / "paint.npz", quads=np.array(Q, np.float32), qkind=np.array(QK, np.uint8), pts=np.vstack(V).astype(np.float32), ring=np.array(RN), rings=np.array(PN), pkind=np.array(PK, np.uint8), cover=np.array(J), size=T); print("tiles", len(J), "straight strokes", len(Q), "other marks", len(PN), "red surfaces", PK.count(1), "s", round(time.time() - t))
