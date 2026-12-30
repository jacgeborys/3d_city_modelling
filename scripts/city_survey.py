"""Streets measured automatically from two public map services (py -3.8), used by city_street_data.py.

py -3.8 scripts/city_survey.py PLACE [check.jpg]     -> data/work/city/survey/PLACE.json
Surfaces and kerbs: national survey map BDOT500 (GUGiK KIBDOT, 5 cm a pixel, cached): the areas between its lines, each asked for its class (jezdnia, chodnik, trawnik ...).
Paint: 2025 orthophoto at 5 cm: brighter than the asphalt around it, in sun and shade alike. Poles: filled dots of the utility map (KIUT).
"""
import io, json, math, pathlib, re, sys, time
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
import requests
import shapely
from PIL import Image

Image.MAX_IMAGE_PIXELS = None; OX, OY = 636409, 487105; D = pathlib.Path("D:/QGIS/flight_animation/data/work/city/survey"); PX = .05; HEAD = {"User-Agent": "research-client"}
G = "https://integracja.gugik.gov.pl/cgi-bin/"; SRC = {"bdot": (G + "KrajowaIntegracjaBazDanychObiektowTopograficznych", "bdot", "image/png"), "ortho5": ("https://mapy.geoportal.gov.pl/wss/service/PZGIK/ORTO/WMS/HighResolution", "Raster", "image/jpeg"), "kiut": (G + "KrajowaIntegracjaUzbrojeniaTerenu", "przewod_urzadzenia", "image/png")}
PLACES = {"onz": (-250, -225, 350, 275), "dmowski": (775, -500, 1175, 0)}        # whole hundreds of metres


def ask(u, **p):
    for k in range(3):
        try:
            r = requests.get(u, params=dict(service="WMS", version="1.3.0", styles="", crs="EPSG:2180", **p), timeout=40, headers=HEAD)
            if r.ok and len(r.content): return r
        except requests.RequestException: time.sleep(1 + k)
    raise SystemExit("no answer from " + u)


def sheet(name, k):
    """One source for a place as an image, fetched once in 100 m tiles, six at a time."""
    f = D / f"{name}_{k}.{'jpg' if k == 'ortho5' else 'png'}"; x0, y0, x1, y1 = PLACES[name]
    if not f.exists():
        D.mkdir(exist_ok=True); u, l, fm = SRC[k]; J = [(x, y) for x in range(x0, x1, 100) for y in range(y0, y1, 100)]; O = np.full(((y1 - y0) * 20, (x1 - x0) * 20, 3), 255, np.uint8)
        get = lambda q: np.array(Image.open(io.BytesIO(ask(u, request="GetMap", layers=l, bbox=f"{q[1] + OY},{q[0] + OX},{q[1] + OY + 100},{q[0] + OX + 100}", width=2000, height=2000, format=fm).content)).convert("RGB"))
        with ThreadPoolExecutor(4) as e:
            for (x, y), im in zip(J, e.map(get, J)): i, j = (y1 - y - 100) * 20, (x - x0) * 20; O[i:i + 2000, j:j + 2000] = im
        Image.fromarray(O).save(f, quality=93)
    return np.array(Image.open(f).convert("RGB"))


def regions(name):
    """Areas between the lines of the survey map with their class."""
    x0, y0, x1, y1 = PLACES[name]; a = (sheet(name, "bdot").min(2) < 150).astype(np.uint8); n, lab, st, _ = cv2.connectedComponentsWithStats(a, connectivity=8); big = np.maximum(st[:, 2], st[:, 3]); keep = big > 15; keep[0] = False; L = keep[lab].astype(np.uint8)
    ends = []                                                                   # dashed borders: every dash is prolonged along its own direction until the gaps close
    for i in np.flatnonzero(keep & (big < 70)):
        x, y, w, h = st[i, :4]; q = np.argwhere(lab[y:y + h, x:x + w] == i)[:, ::-1].astype(np.float32) + (x, y); c = q.mean(0); u = np.linalg.svd(q - c, full_matrices=False)[2][0]; s = (q - c) @ u; t = abs((q - c) @ [-u[1], u[0]]).max()
        if t < 3.5: g = min(16, .6 * np.ptp(s) + 4); cv2.line(L, tuple(int(v) for v in np.round(c + u * (s.min() - g))), tuple(int(v) for v in np.round(c + u * (s.max() + g))), 1, 1)
    L = (cv2.resize(L.astype(np.float32), None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA) > .2).astype(np.uint8); far = cv2.distanceTransform(1 - L, cv2.DIST_L2, 3); n, seed = cv2.connectedComponents((far > 5.5).astype(np.uint8), connectivity=4)      # 10 cm a pixel; areas joined only through a gap narrower than 1.1 m count as two
    W = cv2.watershed(np.dstack([L * 255] * 3), seed.astype(np.int32)); W[W < 0] = 0; R = W; R[L > 0] = 0; st = np.zeros((n, 5), int); c = R[::3, ::3]; q = np.argwhere(c > 0); v = c[c > 0]; o = np.argsort(v, kind="stable"); q, v = q[o], v[o]; cut = np.r_[np.flatnonzero(np.r_[True, np.diff(v) > 0]), len(v)]
    for a_, b_ in zip(cut[:-1], cut[1:]): lo, hi = q[a_:b_].min(0) * 3, q[a_:b_].max(0) * 3 + 3; st[v[a_]] = (max(lo[1] - 2, 0), max(lo[0] - 2, 0), hi[1] - lo[1] + 4, hi[0] - lo[0] + 4, (b_ - a_) * 9)
    ids = [i for i in range(1, n) if st[i, 4] > 125]; pts = {}
    for i in ids: x, y, w, h = st[i, :4]; m = np.pad((R[y:y + h, x:x + w] == i).astype(np.uint8), 1); d = cv2.distanceTransform(m, cv2.DIST_L2, 3); p = np.unravel_index(d.argmax(), d.shape); pts[i] = (int(x + p[1] - 1), int(y + p[0] - 1))
    def kind(i):
        X, Y = x0 + OX + (pts[i][0] + .5) * .1, y1 + OY - (pts[i][1] + .5) * .1; t = ask(SRC["bdot"][0], request="GetFeatureInfo", layers="bdot", query_layers="bdot", bbox=f"{Y - 1},{X - 1},{Y + 1},{X + 1}", width=41, height=41, format="image/png", info_format="application/vnd.ogc.gml", i=20, j=20).text
        return [(a_, b_) for a_, b_ in re.findall(r"<NAZWA_OBIEKTU>([^<]*)</NAZWA_OBIEKTU>.*?(?:<ETYKIETA>([^<]*)</ETYKIETA>|</ROW>)", t, re.S)]
    f = D / f"{name}_kinds10.json"; K = json.loads(f.read_text()) if f.exists() else {}; todo = [i for i in ids if str(pts[i]) not in K]
    with ThreadPoolExecutor(4) as e:
        for i, k in zip(todo, e.map(kind, todo)): K[str(pts[i])] = k
    f.write_text(json.dumps(K)); return L, R, ids, st, {i: K[str(pts[i])] for i in ids}


def shapes(m, name, least=2., tol=.045, PX=PX):
    """Mask -> polygons in local metres."""
    x0, y0, x1, y1 = PLACES[name]; C, H = cv2.findContours(m.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE); f = lambda c: np.c_[x0 + (c[:, 0, 0] + .5) * PX, y1 - (c[:, 0, 1] + .5) * PX]; out = []; kids = {}
    for j in range(len(C)):
        if H[0][j][3] >= 0: kids.setdefault(H[0][j][3], []).append(j)
    for i, c in enumerate(C):
        if H[0][i][3] < 0 and cv2.contourArea(c) * PX * PX > least: out.append(shapely.Polygon(f(c), [f(C[j]) for j in kids.get(i, []) if cv2.contourArea(C[j]) * PX * PX > 1.]).buffer(0).simplify(tol))
    return shapely.unary_union(out) if out else shapely.Polygon()


def surfaces(name, hint):
    """asphalt, lawn and planting as polygons. hint: asphalt known from elsewhere, which decides for areas the survey leaves without a class."""
    L, R, ids, st, K = regions(name); x0, y0, x1, y1 = PLACES[name]; h = np.zeros(R.shape, np.uint8); px = lambda r: np.round((np.array(r.coords)[:, :2] - (x0, y1)) / (.1, -.1)).astype(np.int32)
    for p in getattr(hint, "geoms", [hint]): cv2.fillPoly(h, [px(p.exterior), *map(px, p.interiors)], 1) if not p.is_empty else None
    n = np.bincount(R.ravel(), minlength=R.max() + 1); v = np.bincount(R.ravel(), h.ravel(), minlength=len(n)) / np.maximum(n, 1); lut = np.zeros(len(n), np.uint8); c = [0, 0]
    for i in ids:
        k = K[i][0] if K[i] else None
        if k is None: lut[i] = 1 if v[i] > .7 else 0; c[0] += lut[i]
        elif k[0] == "jezdnia": lut[i] = 1 if ".mb" in k[1] else 4
        elif "zakrzew" in k[0]: lut[i] = 3
        elif k[0] == "trawnik": lut[i] = 2
    q = lut[R]; out = {}; e = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))
    for i, (k, w) in enumerate((("tar", 5), ("grass", 4), ("shrub", 4), ("paved", 4)), 1): m = cv2.morphologyEx(cv2.morphologyEx((q == i).astype(np.uint8), cv2.MORPH_CLOSE, e(w)), cv2.MORPH_OPEN, e(8)); out[k] = shapes(m, name, 2., .06, .1)
    print("SURVEY", name, "areas", len(ids), "unlabelled counted as asphalt", c[0], {k: round(g.area) for k, g in out.items()}); return out


def paint(name, tar):
    """White paint on the asphalt as polygons, and the red cycle crossings."""
    x0, y0, x1, y1 = PLACES[name]; im = sheet(name, "ortho5"); m = np.zeros(im.shape[:2], np.uint8); px = lambda r: np.round((np.array(r.coords)[:, :2] - (x0, y1)) / (PX, -PX)).astype(np.int32)
    for p in getattr(tar.buffer(-.12), "geoms", [tar.buffer(-.12)]): p.is_empty or cv2.fillPoly(m, [px(p.exterior), *map(px, p.interiors)], 1)
    g = cv2.GaussianBlur(im.min(2), (0, 0), .8); s = cv2.resize(g, None, fx=.2, fy=.2, interpolation=cv2.INTER_AREA); b = cv2.resize(cv2.medianBlur(s, 21), (g.shape[1], g.shape[0]), interpolation=cv2.INTER_LINEAR)
    t = cv2.morphologyEx(g, cv2.MORPH_TOPHAT, np.ones((19, 19), np.uint8)).astype(np.int16); b = b.astype(np.int16); w = (t > b // 11 + 4) & (g < 2.6 * b + 45) & (g > b) & (m > 0); hot = w & (t > b // 7 + 5)      # narrow and brighter than both sides: works in sun and shade
    d = cv2.resize(((cv2.absdiff(g, b.astype(np.uint8)) > b // 4 + 6) | (im.max(2).astype(np.int16) - im.min(2) > 60)).astype(np.uint8), None, fx=.2, fy=.2, interpolation=cv2.INTER_AREA); n, lab, st, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(cv2.morphologyEx(d, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))); car = np.isin(lab, [i for i in range(1, n) if 60 < st[i, 4] < 1200]).astype(np.uint8); car = cv2.resize(cv2.dilate(car, np.ones((5, 5), np.uint8)), (g.shape[1], g.shape[0]), interpolation=cv2.INTER_NEAREST)
    w = cv2.morphologyEx((w & (car == 0)).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)); n, lab, st, _ = cv2.connectedComponentsWithStats(w, connectivity=8); firm = np.bincount(lab[hot], minlength=n); bad = (st[:, 4] < 40) | (firm < .3 * st[:, 4]); bad[0] = True
    P = []
    for i in np.flatnonzero(~bad):
        x, y, ww, hh, a = st[i]; q = (lab[y:y + hh, x:x + ww] == i).astype(np.uint8); r = cv2.minAreaRect(np.argwhere(q)[:, ::-1].astype(np.float32)); lo, hi = sorted(r[1])
        cuts = [(0, 0, q)] if hi < 120 or lo < 9 else [(u, v, q[v:v + 78, u:u + 78]) for u in range(0, ww, 80) for v in range(0, hh, 80)]      # a long bent line in pieces of 4 m
        for u, v, k in cuts:
            for c in cv2.findContours(np.pad(k, 1), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]:
                if cv2.contourArea(c) >= 24: c = cv2.approxPolyDP(c, 1., True)[:, 0]; P.append(np.c_[x0 + (c[:, 0] + x + u - .5) * PX, y1 - (c[:, 1] + y + v - .5) * PX])
    a = im.astype(np.float32); a = cv2.GaussianBlur(a, (0, 0), 2); red = ((a[..., 0] > 1.32 * a[..., 1]) & (a[..., 0] > 1.32 * a[..., 2]) & (m > 0)).astype(np.uint8); red = cv2.morphologyEx(cv2.morphologyEx(red, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8)), cv2.MORPH_OPEN, np.ones((17, 17), np.uint8)); return [p for p in P if len(p) > 2], shapes(red, name, 4., .15)


def poles(name):
    """Filled dots of the utility map: lamp posts, masts and signal poles."""
    x0, y0, x1, y1 = PLACES[name]; a = (sheet(name, "kiut").min(2) < 140).astype(np.uint8); d = cv2.erode(a, np.ones((5, 5), np.uint8)); n, lab, st, c = cv2.connectedComponentsWithStats(d); return [[x0 + (c[i][0] + .5) * PX, y1 - (c[i][1] + .5) * PX] for i in range(1, n) if 80 < st[i, 4] < 200 and max(st[i, 2:4]) < 18]


if __name__ == "__main__":
    name = sys.argv[1]; L, R, ids, st, K = regions(name); C = {"jezdnia": (70, 68, 66), "chodnik": (200, 195, 190), "trawnik": (70, 150, 80), "none": (255, 0, 255)}; lut = np.zeros((R.max() + 1, 3), np.uint8); rng = np.random.default_rng(1)
    for i in ids: lut[i] = C.setdefault(K[i][0][0] if K[i] else "none", tuple(int(v) for v in rng.integers(60, 230, 3)))
    o = lut[R]; o[L > 0] = 255; print("areas", len(ids), "without class", sum(not K[i] for i in ids)); cv2.imwrite(sys.argv[2], cv2.resize(o, None, fx=.2, fy=.2, interpolation=cv2.INTER_AREA))
