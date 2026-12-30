"""Outlines (OSM) split into measured height levels (LiDAR 2025) for city_towers8.py (py -3.8). Writes data/work/city/towers8.json.

  py -3.8 -W ignore scripts/city_towers8_data.py            every site of SITES
Each site: levels = [{z: height above ground of the flat top, below: height the walls start at, polys: [[outer ring, holes...]]}], nested, lowest first; ground = terrain at the site.
"""
import json, sys
import cv2
import numpy as np, shapely
from shapely import affinity
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
from scipy.spatial import Delaunay
import city_street_data as D
from city_bridges_data import nmt, surface
from city_karowa_data import roof

# name: point inside each outline that belongs to it
SITES = dict(plater=[(-462, -74)], wisepoint=[(-69, 103)], cmarsz=[(771, 211)], mennicaw=[(-390, -32)], wronia=[(-855, -113)], prime=[(-962, 79)], oxygen=[(-932, 165)], grzyb43=[(-433, 112)], tulip=[(-572, 64)], sliska=[(111, -90)],
             tarasy=[(304, -322)], zacheta=[(893, 718)], westin=[(-113, 250)], marsz124=[(818, 141)], osnos=[(-70, 28)], ciepla=[(-82, 55)], jp18=[(45, 84)], marsz136=[(742, 307)], pereca=[(-238, 45)], kred2=[(859, 610)], kred4=[(829, 598)],
             mirowska=[(-67, 640)], filharmonia=[(894, 174)], polonia=[(853, -418)], warszawa=[(963, 313)], sejm=[(2088, -784)], gwardii=[(76, 680)], walicow11=[(-382, 108)], genx=[(-834, -204)], zelazna54=[(-439, 78)], buw=[(1810, 1118)])

# roof heights to keep, where the automatic choice splits a building too finely
TOPS = dict(plater=(24.6, 31.9, 35.6, 39.7, 43.4), wisepoint=(19.2, 54.9, 61.4), cmarsz=(10.2, 17.8, 40.7), mennicaw=(28.6, 42.6), wronia=(26.2, 55., 58.1), prime=(29.5, 82.5, 92.2), oxygen=(27.2, 30.1), grzyb43=(4.1, 18.4, 32., 37., 43.7, 49.7), tulip=(17.7, 54.2, 93.6),
            westin=(16.2, 74.4), marsz124=(5.6, 24.5, 28.4, 34.5, 40.), osnos=(17.2,), ciepla=(19.,), kred2=(25.6,), kred4=(23.6,), zacheta=(16.,), polonia=(9.6, 28.6), warszawa=(19., 28.6, 55.9, 67.7), filharmonia=(21.5, 26.6), mirowska=(8., 14.), gwardii=(8., 14.), sejm=(9.7, 16.6), buw=(12.8,), tarasy=(18.2,))
# pitched roofs: level that carries it, eaves above ground, slope, greatest rise
ROOFS = dict(osnos=[(0, 16.9, .72, 5.4)], ciepla=[(0, 19.1, .22, 1.4)], kred4=[(0, 23.7, .22, 1.4)], zacheta=[(0, 16.2, .42, 4.6)], polonia=[(1, 28.6, 1.5, 4.)], mirowska=[(0, 8.1, .22, 1.9), (1, 14.1, .30, 3.)], gwardii=[(0, 8.1, .22, 1.9), (1, 14.1, .30, 3.)])


def outlines(pts, G):
    """Union of the building outlines that hold the points (nearest one when a point falls in a courtyard)."""
    out = []
    for p in pts:
        p = Point(p); c = [(g.area, t.get("name", "")) + (g,) for t, g in G if g.contains(p)] or [min(((g.distance(p), t.get("name", "")) + (g,) for t, g in G), key=lambda a: a[0])]; out.append(max(c, key=lambda a: a[2].area)[2])
    return unary_union(out).buffer(.05).buffer(-.05)


def angle(P):
    """Main direction of the walls, 0..90 degrees."""
    q = np.array(P.exterior.coords); d = np.diff(q, axis=0); l = np.hypot(*d.T); a = np.arctan2(d[:, 1], d[:, 0]) * 4; return np.degrees(np.arctan2((l ** 2 * np.sin(a)).sum(), (l ** 2 * np.cos(a)).sum()) / 4)


def trace(m, x0, y0, st):
    c, h = cv2.findContours(cv2.resize(m.astype(np.uint8), None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE); out, inn = [], []
    for i, k in enumerate(c):
        if len(k) > 3: (out if h[0, i, 3] < 0 else inn).append(Polygon(np.c_[x0 + (k[:, 0, 0] + .5) / 4 * st, y0 + (k[:, 0, 1] + .5) / 4 * st]).buffer(0))
    return unary_union(out).difference(unary_union(inn)) if out else Polygon()


def levels(F, tops_=None, gap=2.2, least=45., st=.5):
    """Nested outlines of the flat roof levels."""
    a = angle(max(D.polys(F), key=lambda p: p.area)); c = F.centroid; R = affinity.rotate(F, -a, origin=c); x0, y0, x1, y1 = R.bounds; X, Y = np.meshgrid(np.arange(x0, x1, st) + st / 2, np.arange(y0, y1, st) + st / 2); t = np.radians(a); wx, wy = c.x + (X - c.x) * np.cos(t) - (Y - c.y) * np.sin(t), c.y + (X - c.x) * np.sin(t) + (Y - c.y) * np.cos(t)
    h = surface(wx.ravel(), wy.ravel()).reshape(X.shape); inside = shapely.contains_xy(R, X, Y); h = np.where(np.isfinite(h), h, 0); h = cv2.medianBlur(h.astype(np.float32), 5); h[~inside] = 0
    v = h[inside & (h > 2.5)]; n = np.histogram(v, np.arange(0, v.max() + 1.5, .5))[0].astype(float); n = np.convolve(n, [.5, 1, .5], "same"); tops = []
    for i in np.argsort(-n):                                                   # strongest heights first, at least gap apart
        if n[i] * st * st < least: break
        if all(abs(i - j) * .5 >= gap for j in tops): tops.append(i)
    tops = sorted(tops); z = [float(np.median(v[abs(v - (i + .5) * .5) < .8])) for i in tops] if tops_ is None else list(tops_); out = []; low = 0.; k = np.ones((3, 3), np.uint8)
    for i, top in enumerate(z):
        cut = 2. if i == 0 else (z[i - 1] + top) / 2; m = cv2.morphologyEx(cv2.morphologyEx(((h > cut) & inside).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)); g = trace(m, x0, y0, st)
        g = g.simplify(.9).buffer(1.2, join_style=2).intersection(R); g = g.buffer(-1.2, join_style=2).buffer(1.2, join_style=2).intersection(R) if i else R      # near the outline: exactly the outline
        g = unary_union([p for p in D.polys(g) if p.area > 20]).simplify(.25)
        if i and out: g = g.intersection(out[-1][2])
        if g.is_empty: continue
        out.append((top, low, g)); low = top
    return a, [(q, b, affinity.rotate(g, a, origin=c)) for q, b, g in out]


def one(k):
    pts = SITES[k]; x, y = pts[0]; G = [(t, g) for t, g in D.osm((x - 150, y - 150, x + 150, y + 150)) if t.get("building") and g.geom_type.endswith("Polygon")]; F = outlines(pts, G); a, L = levels(F, TOPS.get(k)); ground = float(nmt(np.array([[F.centroid.x]]), np.array([[F.centroid.y]]))[0, 0])
    tall = lambda g: (lambda X, Y: np.median(height(X, Y)[shapely.contains_xy(g, X, Y)]) if shapely.contains_xy(g, X, Y).any() else 0)(*grid_(g.bounds, 1.))
    near = unary_union([g for t, g in G if not g.representative_point().within(F.buffer(.3)) and g.distance(F) < 3 and g.difference(F).area > .5 * g.area and tall(g) > .7 * L[0][0]]); near = near.difference(F) if not near.is_empty else near
    rec = dict(ground=round(ground, 2), angle=round(float(a), 2), area=round(F.area), near=[r for r in D.rings(near)] if not near.is_empty else [], levels=[dict(z=round(z, 2), below=round(b, 2), polys=[[np.round(np.array(r.coords)[:-1, :2], 2).tolist() for r in (p.exterior, *p.interiors)] for p in D.polys(g)]) for z, b, g in L]); rec["plant"] = plant(L); rec["roofs"] = []
    for i, *q in ROOFS.get(k, []):
        for p in D.polys(L[i][2]): v, t = roof(shapely.geometry.polygon.orient(p.simplify(1.3) if k in ("osnos", "ciepla", "kred4") else p), *q); rec["roofs"].append([np.round(v, 2).tolist(), t.tolist()])
    if k in ("tarasy", "buw"): rec.update(globals()[k](F))
    return k, rec


def grid_(b, st): return np.meshgrid(np.arange(b[0], b[2], st) + st / 2, np.arange(b[1], b[3], st) + st / 2)
def height(X, Y): return np.nan_to_num(surface(X.ravel(), Y.ravel()).reshape(X.shape))
def rect(g): q = np.array(g.minimum_rotated_rectangle.exterior.coords); a, b = q[1] - q[0], q[2] - q[1]; c = q[:4].mean(0); return [round(float(v), 2) for v in (*c, np.hypot(*a), np.hypot(*b), np.arctan2(a[1], a[0]))]


def plant(L):
    """Equipment on the flat roofs: measured patches 1.1 m or more above their level, as boxes (x, y, length, width, turn, foot, top)."""
    out = []
    for i, (z, _, g) in enumerate(L):
        free = g.buffer(-1.2).difference(L[i + 1][2].buffer(1.)) if i + 1 < len(L) else g.buffer(-1.2)
        if free.is_empty: continue
        X, Y = grid_(free.bounds, .5); h = height(X, Y); h[~shapely.contains_xy(free, X, Y)] = 0; m = ((h > z + 1.1) & (h < z + 9)).astype(np.uint8); m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)); n, lab, st, _ = cv2.connectedComponentsWithStats(m)
        for j in range(1, n):
            if not 9 <= st[j, 4] <= 900: continue
            q = lab == j; t = float(np.median(h[q])); p = trace(q, free.bounds[0], free.bounds[1], .5)
            if p.is_empty or p.area / p.minimum_rotated_rectangle.area < .45: continue
            out.append([*rect(p), round(z, 2), round(t, 2)])
    return out


def skin(g, st, blur):
    """Curved roof as a triangle net on the measured surface."""
    b = g.bounds; X, Y = grid_((b[0] - 6, b[1] - 6, b[2] + 6, b[3] + 6), .5); h = height(X, Y); ok = shapely.contains_xy(g, X, Y).astype(np.float32); f = lambda a: cv2.GaussianBlur(a.astype(np.float32), (0, 0), blur / .5); h = f(cv2.medianBlur(h.astype(np.float32), 5) * ok) / np.maximum(f(ok), 1e-3)
    e = np.vstack([[r.interpolate(d).coords[0] for d in np.arange(0, r.length, st)] for p in D.polys(g) for r in (p.exterior, *p.interiors)]); x, y = np.meshgrid(np.arange(b[0], b[2], st), np.arange(b[1], b[3], st * .866)); x[1::2] += st / 2; q = np.c_[x.ravel(), y.ravel()]; q = np.vstack([e, q[shapely.contains_xy(g.buffer(-st * .45), *q.T)]])
    t = Delaunay(q).simplices; c = q[t].mean(1); t = t[shapely.contains_xy(g.buffer(.02), *c.T)]; a, b_, c = q[t].transpose(1, 0, 2); w = (b_ - a)[:, 0] * (c - a)[:, 1] - (b_ - a)[:, 1] * (c - a)[:, 0] < 0; t[w] = t[w][:, ::-1]; ij = ((q - (X[0, 0], Y[0, 0])) / .5).round().astype(int); z = h[ij[:, 1].clip(0, h.shape[0] - 1), ij[:, 0].clip(0, h.shape[1] - 1)]; return np.c_[q, z], t


def ring_(g): return [[np.round(np.array(r.coords)[:-1, :2], 2).tolist() for r in (p.exterior, *p.interiors)] for p in D.polys(g)]


def tarasy(F):
    X, Y = grid_(F.bounds, .5); h = cv2.medianBlur(height(X, Y).astype(np.float32), 5); inn = shapely.contains_xy(F, X, Y); up = lambda m, a, s=.9: unary_union([p for p in D.polys(trace(cv2.morphologyEx((m & inn).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)), F.bounds[0], F.bounds[1], .5)) if p.area > a]).simplify(s)
    tower = Polygon([(362, -300), (420, -275), (428, -305), (368, -335)]); T = shapely.contains_xy(tower, X, Y); drum = Point(317., -361.).buffer(13.6)
    arc = up((h > 44) & ~T & (Y > -345), 200, .45); cin = up((h > 33) & (h < 60) & (Y < -338) & (X < 335), 300, .6).difference(drum); top = up((h > 40.5) & (Y < -338) & (X < 300), 300)
    hull = unary_union([arc, cin, drum, tower]).buffer(.6); inner = Polygon([(236, -262), (250, -247), (300, -262), (300, -262), (345, -262), (372, -285), (372, -318), (356, -332), (331, -350), (240, -345), (236, -300)]); dome = unary_union([F.intersection(Point(300., -298.).buffer(75))]).difference(hull); c = [p for p in D.polys(dome) if p.contains(Point(300, -300))]; dome = c[0].buffer(-2).buffer(2) if c else inner; v, t = skin(dome, 3.2, 1.6)
    print("tarasy arc", round(arc.area), "cinema", round(cin.area), "copper", round(top.area), "glass roof", round(dome.area), len(t)); return dict(arc=ring_(arc), cinema=ring_(cin), copper=rect(top), dome=[np.round(v, 2).tolist(), t.tolist()], domering=ring_(dome))


def buw(F):
    """Roof garden and glass roofs: measured surface, told apart by the colour of the 2025 orthophoto."""
    import glob, rasterio; from rasterio.windows import from_bounds
    v, t = skin(F, 1.6, .7); c = v[t].mean(1); k = np.zeros(len(t), int); E, N_ = c[:, 0] + D.P.OX, c[:, 1] + D.P.OY
    for f in glob.glob(str(D.D.parents[1] / "raw/ortho_2025/*.tif")):
        r = rasterio.open(f); b = r.bounds; m = (E > b.left + 1) & (E < b.right - 1) & (N_ > b.bottom + 1) & (N_ < b.top - 1)
        if r.count < 3 or not m.any(): continue
        W = (E[m].min() - 1, N_[m].min() - 1, E[m].max() + 1, N_[m].max() + 1); n = (int((W[3] - W[1]) * 2), int((W[2] - W[0]) * 2)); a = r.read([1, 2, 3], window=from_bounds(*W, r.transform), out_shape=(3, *n), resampling=rasterio.enums.Resampling.average).astype(float); R, G, B_ = a[:, ((W[3] - N_[m]) * 2).astype(int).clip(0, n[0] - 1), ((E[m] - W[0]) * 2).astype(int).clip(0, n[1] - 1)]
        k[m] = np.where(B_ > R * 1.18, 1, np.where(G > R * 1.04, 0, 2))
    e = F.boundary; edge = np.array([e.distance(Point(p[:2])) < 3.2 for p in c]); k[edge & (k != 0)] = 3; print("buw faces", np.bincount(k)); return dict(skin=[np.round(v, 2).tolist(), t.tolist(), k.tolist()])



if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor
    only = sys.argv[1:]; f = D.D / "towers8.json"; out = json.loads(f.read_text()) if only and f.exists() else {}
    with ProcessPoolExecutor(6) as e:
        for k, q in e.map(one, [k for k in SITES if not only or k in only]): out[k] = q; print(f"{k:12s} {q['area']:6.0f} m2 g {q['ground']:5.1f}", " ".join(f"{l['z']:.1f}/{sum(Polygon(p[0], p[1:]).area for p in l['polys']):.0f}" for l in q["levels"]), "plant", len(q["plant"]), "roof faces", sum(len(r[1]) for r in q["roofs"]), flush=True)
    f.write_text(json.dumps(out))
