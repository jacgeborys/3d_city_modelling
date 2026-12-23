"""Crisp ground from vector data (py -3.8): roads, pavements, paths, lawns as distance maps, plus lane lines, crossings and tram rails.

  py -3.8 -W ignore scripts/city_ground.py [maps] [marks] [trees]        reads BDOT10k and data/work/city/osm/warsaw_osm.gpkg (cut from the local Poland extract, see README)

data/work/city/ground_core.png (6 km, 0.75 m) and ground_wide.png (14 km, 1.75 m): each channel holds the signed distance to the edge of a surface,
128 = edge, 16 steps a metre, brighter = inside. R asphalt, G paving (slabs, setts), B gravel and earth paths, A lawns. The shader (city_ground_mat.py) cuts sharp edges from it.
marks.npz: flat quads (n, 4, 2) and their kind: 0 white paint, 1 rail, 2 tram bed, 3 railway ballast.
Real: road axes and widths, path axes and widths, materials, lawns, crossings. Inferred: gaps between pavement and wall are paved, lane count from the width, dash rhythm.
"""
import json, math, re, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import cv2
import numpy as np
import shapely
sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parents[1]; D = ROOT / "data/work/city"; OX, OY = 636409., 487105.; T0 = time.time()
SHEETS = {"core": (634600 - OX, 484600 - OY, 6000., 8000), "wide": (1200. - 7000, 600. - 7000, 14000., 8000)}     # west, south, size m, pixels
TILE, UP, PAD, STEPS = 1000, 4, 12., 16.
log = lambda *a: print(f"[{time.time() - T0:4.0f}s]", *a, flush=True)
HARD = ("masa bitumiczna", "beton"); SOFT = ("grunt naturalny", "żwir")


def osm(name, sql, where=None):
    """Features of the local OSM extract picked by SQL (seconds instead of minutes through fiona)."""
    import sqlite3
    from pyproj import Transformer
    t = Transformer.from_crs(4326, 2180, always_xy=True); db = sqlite3.connect(f"file:{(D / 'osm/warsaw_osm.gpkg').as_posix()}?mode=ro", uri=True); db.row_factory = sqlite3.Row; W, out = [], []
    for r in db.execute(f"SELECT * FROM {name} WHERE {sql}"):
        p = dict(r); b = p.pop("geom")
        if b is None or (where and not where(p)): continue
        W.append(bytes(b[8 + (0, 32, 48, 48, 64)[(b[3] >> 1) & 7]:])); out.append(p)
    db.close(); g = shapely.force_2d(shapely.from_wkb(W, on_invalid="ignore")); ok = ~shapely.is_missing(g)
    return shapely.transform(g[ok], lambda c: np.stack(t.transform(c[:, 0], c[:, 1]), 1) - (OX, OY)), [p for p, k in zip(out, ok) if k]


GREEN = "landuse IN ('grass','meadow','forest','village_green','recreation_ground','flowerbed') OR leisure IN ('park','garden') OR natural IN ('wood','scrub','grassland')"


def collect():
    """Shapes per surface; later kinds never cover earlier ones (asphalt, paving, soft paths, lawns)."""
    import city_data as C
    S = {k: [] for k in ("asphalt", "paving", "soft", "lawn", "wall", "water")}; up = lambda q: str(q or "").startswith(("pod", "ponad"))
    kind = lambda m: "asphalt" if m in HARD else "soft" if m in SOFT else "paving"
    g, r = C.layer("SKJZ_L", "KLASADROGI, MATERIALNAWIERZCHNI, SZEROKOSCNAWIERZCHNI, POLOZENIE, KATEGORIAISTNIENIA")
    for a, (cls, mat, w, pos, st) in zip(g, r):
        if not up(pos) and st == "eksploatowany": S[kind(mat)].append(shapely.buffer(a, (w or (3.5 if cls == "droga wewnętrzna" else 6.)) / 2, quad_segs=4))
    log("roads", {k: len(v) for k, v in S.items()}); g, r = C.layer("SKRP_L", "RODZAJ, MATERIALNAWIERZCHNI, SZEROKOSC, POLOZENIE")
    for a, (k, mat, w, pos) in zip(g, r):
        if not up(pos): S["asphalt" if k == "droga dla rowerów" and mat in HARD else "soft" if mat in SOFT else "paving"].append(shapely.buffer(a, max(1.2, w or 2.) / 2, quad_segs=3))
    g, r = C.layer("PTPL_A", "MATERIALNAWIERZCHNI")
    for a, (mat,) in zip(g, r): S[kind(mat)].append(a)
    for code in ("PTTR_A", "PTLZ_A", "PTUT_A", "PTRK_A"):
        g, r = C.layer(code, "RODZAJ"); S["lawn"] += list(g)
    g, r = osm("multipolygons", GREEN); S["lawn"] += list(g); log("osm lawns", len(g))
    g, r = osm("lines", "highway IN ('footway','pedestrian','path','steps','cycleway')", lambda p: not re.search(r'"(tunnel|bridge|layer|indoor)"=>"(?!no|0)', p.get("other_tags") or "")); n = 0
    for a, p in zip(g, r):                                                      # footways BDOT does not have; ground paths stay soft
        t = p.get("other_tags") or ""; m = re.search(r'"width"=>"([\d.]+)"', t); k = "soft" if re.search(r'"surface"=>"(ground|dirt|gravel|fine_gravel|compacted|earth|unpaved|sand|grass)"', t) or (p["highway"] == "path" and "surface" not in t) else "paving"
        S[k].append(shapely.buffer(a, (min(8., float(m[1])) if m else 2.2) / 2, quad_segs=3)); n += 1
    log("osm paths", n); S["wall"] += list(C.layer("BUBD_A")[0]); S["water"] += list(C.layer("PTWP_A")[0]); log({k: len(v) for k, v in S.items()}); return S


def tile(a):
    """One tile: draw everything 4x finer than the sheet, measure distances, return the tile at sheet resolution."""
    shapes, x0, y1, px = a; f = px / UP; pad = int(PAD / f); n = TILE * UP + 2 * pad; X = x0 - pad * f; Y = y1 + pad * f; M = {}
    for k, wkb in shapes.items():
        m = np.zeros((n, n), np.uint8)
        for g in shapely.from_wkb(wkb):
            for p in getattr(g, "geoms", [g]):
                if p.geom_type != "Polygon" or p.is_empty: continue
                R = [np.round((np.array(q.coords)[:, :2] - (X, Y)) * (16 / f, -16 / f)).astype(np.int32) for q in (p.exterior, *p.interiors)]
                if len(R) == 1: cv2.fillPoly(m, R, 1, shift=4)
                else: b = np.zeros_like(m); cv2.fillPoly(b, R, 1, shift=4); m |= b
        M[k] = m.astype(bool)
    A = M["asphalt"]; P = M["paving"] & ~A; S = M["soft"] & ~A & ~P; L = M["lawn"] & ~A & ~P & ~S & ~M["wall"]
    dist = lambda m: cv2.distanceTransform(m.astype(np.uint8), cv2.DIST_L2, 5) * f
    solid = A | P | M["wall"]; near = dist(~solid) < 2.6; closed = dist(near) > 2.6; P |= closed & ~solid & ~L & ~S & ~M["water"]                    # slivers between pavement, kerb and wall are paved
    P |= M["wall"] & (dist(~P) < 3)                                             # run the paving under the walls so no seam shows
    out = []
    for m in (A, P, S, L):
        d = np.where(m, dist(m) - f / 2, f / 2 - dist(~m)); d = d[pad:-pad, pad:-pad].reshape(TILE, UP, TILE, UP).mean((1, 3)); out.append(np.clip(128 + d * STEPS, 0, 255).astype(np.uint8))
    return np.stack(out, -1)


def maps():
    (D / "ground.json").write_text(json.dumps(dict(sheets=SHEETS, steps=STEPS)))
    S = {k: np.array(v, object) for k, v in collect().items()}; T = {k: shapely.STRtree(v) for k, v in S.items()}
    for name, (w, s, size, n) in SHEETS.items():
        px = size / n; k = n // TILE; out = np.zeros((n, n, 4), np.uint8)
        def jobs():
            for i in range(k):
                for j in range(k):
                    x0, y1 = w + j * TILE * px, s + size - i * TILE * px; b = shapely.box(x0 - PAD, y1 - TILE * px - PAD, x0 + TILE * px + PAD, y1 + PAD); yield {q: shapely.to_wkb(S[q][T[q].query(b)]) for q in S}, x0, y1, px
        with ProcessPoolExecutor(4) as ex:
            for q, t in enumerate(ex.map(tile, jobs())): i, j = divmod(q, k); out[i * TILE:(i + 1) * TILE, j * TILE:(j + 1) * TILE] = t
        cv2.imencode(".png", out[..., [2, 1, 0, 3]], [cv2.IMWRITE_PNG_COMPRESSION, 4])[1].tofile(str(D / f"ground_{name}.png")); log(name, "share", dict(zip(S, ((out > 128).mean((0, 1))).round(3))))


def ribbon(l, half, step, off=0.):
    """Quads along a line, cut every `step` metres so they follow the terrain."""
    l = shapely.LineString(l); n = max(1, int(math.ceil(l.length / step))); p = shapely.get_coordinates(shapely.line_interpolate_point(l, np.linspace(0, l.length, n + 1))); t = np.gradient(p, axis=0); t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-6); v = np.c_[-t[:, 1], t[:, 0]]; a, b = p + v * (off - half), p + v * (off + half)
    return np.stack([a[:-1], a[1:], b[1:], b[:-1]], 1)


def marks():
    import city_traffic as T
    T.R = 4300.; rows, E = T.network(); Q, K = [], []
    def add(q, k): Q.append(q.reshape(-1, 4, 2)); K.append(np.full(len(q.reshape(-1, 4, 2)), k))
    road = np.array([shapely.LineString(e["c"]) for e in E], object); keep = [i for i, e in enumerate(E) if not e["under"]]; road = road[keep]; E = [E[i] for i in keep]; tree = shapely.STRtree(road)
    # crossings: OSM point on the road, stripes across the BDOT carriageway
    g, r = osm("points", "highway='crossing'", lambda p: not re.search(r'"crossing(:markings)?"=>"(unmarked|no)"', p.get("other_tags") or "")); xy = shapely.get_coordinates(g); ok = np.hypot(xy[:, 0] - T.CX0, xy[:, 1] - T.CY0) < 4300; done = []; hit = {}
    for p in xy[ok]:
        pt = shapely.Point(p); c = [i for i in tree.query(shapely.box(*(p - 9), *(p + 9))) if shapely.distance(road[i], pt) < 7]
        if not c: continue
        i = min(c, key=lambda i: shapely.distance(road[i], pt)); e = E[i]; d = shapely.line_locate_point(road[i], pt); L = road[i].length
        if L < 6 or e["w"] < 3.5: continue
        a, b = (shapely.get_coordinates(shapely.line_interpolate_point(road[i], np.clip(q, 0, L)))[0] for q in (d - 1.5, d + 1.5)); t = T.unit(b - a); v = np.array([-t[1], t[0]]); m = (a + b) / 2 + t * np.clip(0, 0, 0)
        if done and min(np.hypot(*(np.array(done) - m).T)) < 5: continue
        done.append(m); w = e["w"] - .5; n = max(3, int(w)); s = (np.arange(n) + .5) * w / n - w / 2; o = m + s[:, None] * v; add(np.stack([o + a_ * t * 2 + b_ * v * .25 for a_, b_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))], 1), 0)
    log("crossings", len(done)); cr = shapely.STRtree(shapely.points(np.array(done)))
    # lane lines on collector roads and above, clear of junctions and crossings
    n0 = sum(map(len, Q)); seen = set(); Z = list(T.SPEED)[:3]
    for e, l in zip(E, road):
        if e["cls"] not in Z: continue
        L = l.length; off = e["off"]; lines = [((x + y) / 2, 4., 12.) for x, y in zip(off[:-1], off[1:])]
        if not e["one"]:
            key = tuple(np.round(np.sort(e["c"][[0, -1]], 0).ravel()))
            if key not in seen: seen.add(key); lines += [(.12, 1e9, 1e9), (-.12, 1e9, 1e9)] if e["w"] >= 11 else [(0., 4., 8.)]
        for x, dash, step in lines:
            for d in np.arange(9., L - 9, min(step, 5.) if dash > 99 else step):
                q = shapely.get_coordinates(shapely.line_interpolate_point(l, [d, min(d + (5. if dash > 99 else dash), L - 9)])); u = T.unit(q[1] - q[0]); v = np.array([-u[1], u[0]]); q = q + v * x
                if len(cr.query(shapely.box(*(q.min(0) - 4), *(q.max(0) + 4)))): continue
                add(np.stack([q[0] - v * .07, q[1] - v * .07, q[1] + v * .07, q[0] + v * .07]), 0)
    log("lane marks", sum(map(len, Q)) - n0); import city_data as C; g, r = C.layer("SKTR_L", "RODZAJPOJAZDUSZYNOWEGO, POLOZENIE, LICZBATOROW")
    for a, (k, pos, n) in zip(g, r):
        if k == "metro" or str(pos).startswith(("pod", "ponad")): continue
        for l in getattr(a, "geoms", [a]):
            if l.length < 2: continue
            c = np.array(l.coords)[:, :2]
            if np.hypot(*(c - (T.CX0, T.CY0)).T).min() > 5000: continue
            for o in ((0.,) if (n or 1) < 2 else (-1.8, 1.8)):
                add(ribbon(c, 1.25 if k == "tramwaj" else 1.7, 6., o), 2 if k == "tramwaj" else 3)
                for s in (-.72, .72): add(ribbon(c, .06, 6., o + s), 1)
    Q = np.vstack(Q).astype(np.float32); K = np.concatenate(K).astype(np.uint8); np.savez(D / "marks.npz", quads=Q, kind=K); log("marks", len(Q), np.bincount(K))


def trees():
    """Which scattered trees stay: none on asphalt, inside buildings, or on and beside the paths of a park. Street trees in the pavement stay."""
    import city_data as C
    t = np.load(D / "scatter.npz")["trees"][:, :2].astype(float); val = np.zeros((len(t), 4), np.float32)
    for name in ("wide", "core"):                                              # the finer sheet wins where it covers
        w, s, size, n = SHEETS[name]; im = cv2.imread(str(D / f"ground_{name}.png"), -1)[..., [2, 1, 0, 3]]; i, j = ((s + size - t[:, 1]) / size * n).astype(int), ((t[:, 0] - w) / size * n).astype(int); ok = (i >= 0) & (j >= 0) & (i < n) & (j < n); val[ok] = im[i[ok], j[ok]]
    d = (val - 128) / STEPS; pt = shapely.points(t); inside = lambda g: np.isin(np.arange(len(t)), shapely.STRtree(pt).query(g, predicate="contains")[1])
    park = inside(osm("multipolygons", "leisure IN ('park','garden') OR natural='wood' OR landuse='forest'")[0]); wall = inside(np.append(C.layer("BUBD_A")[0], shapely.Polygon([(695, 78), (699, 63), (707, 62), (744, -33), (784, -19), (746, 80)]).buffer(3)));      # MSN by its LiDAR outline
    road = d[:, 0] > -.5; path = park & (np.maximum(d[:, 1], d[:, 2]) > -2.2)
    keep = ~(wall | road | path); np.save(D / "trees_keep.npy", keep); log("trees", len(t), "kept", keep.sum(), "dropped: walls", wall.sum(), "road", road.sum(), "park paths", path.sum())


if __name__ == "__main__":
    for mode in sys.argv[1:] or ("maps", "marks", "trees"): {"maps": maps, "marks": marks, "trees": trees}[mode]()
