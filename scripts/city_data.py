"""Whole-city model, data step (py -3.8): BDOT10k + GUGiK LoD1 heights + 2025 DSM + low-res ortho -> data/work/city/*.npz.

  py -3.8 scripts/city_data.py [half-size km, default 7]

Every building becomes one or more prisms with a facade TYPE and shader parameters per wall. Real: footprints, use,
storeys, heights, setbacks inside the DSM, roof colours, roads, water. Inferred: facade type, window grid, bridges' decks.
Local coordinates: EPSG:2180 minus (636409, 487105), z minus 113.961 (same as the Rondo ONZ scenes). Read by city_build.py.
"""
import collections, glob, json, math, re, sqlite3, struct, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import cv2
import numpy as np
import shapely
from PIL import Image
from scipy.interpolate import LinearNDInterpolator
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon, box

sys.path.insert(0, str(Path(__file__).resolve().parent))
import city_shapes as cs

Image.MAX_IMAGE_PIXELS = None
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/work/city"
DB = "D:/QGIS/bdot_basemap/Warszawa/"
OX, OY, Z0 = 636409.0, 487105.0, 113.961
CX, CY = 1200.0, 600.0                      # centre of the modelled square (local)
WATER = 77.6 - Z0                           # Vistula at ordinary low water (inferred level)
STEP = 20.0                                 # terrain grid
SHEETS = {"wide": (629000, 496000, 2.0), "core": (634600, 490600, .5)}      # west, north, m/px (city_ortho.py)
BLANK, TENEMENT, SOCREAL, SLAB, FLATS, GLASS, OFFICE, HOUSE, PUBLIC, RETAIL, SHED, OLD = range(12)
NAMES = "blank tenement socreal slab flats glass office house public retail shed old".split()
# bay m, storey m, window width, window height (fractions of a bay / storey), lit share at dusk, balcony share
STYLE = {TENEMENT: (2.5, 3.6, .46, .62, .42, .18), SOCREAL: (3.0, 3.3, .46, .52, .42, .12), SLAB: (3.0, 2.8, .62, .50, .45, .42),
         FLATS: (3.4, 3.0, .58, .66, .45, .55), GLASS: (1.5, 3.8, .93, .80, .38, 0), OFFICE: (2.9, 3.6, .74, .52, .32, 0),
         HOUSE: (3.6, 2.9, .38, .45, .40, .08), PUBLIC: (3.2, 3.7, .60, .56, .16, 0), RETAIL: (4.5, 4.4, .72, .52, .45, 0),
         SHED: (6.0, 6.5, .45, .14, .18, 0), OLD: (2.4, 3.2, .42, .56, .50, 0), BLANK: (4., 3.2, 0, 0, 0, 0)}
PALETTE = {  # linear-ish sRGB wall colours, picked at random where nothing was measured
    TENEMENT: "cbb999 b7a68c d3c6ac a9988a c4a98a 9d9184 d8c9a4 b59b86 8f8478 c9b7a4",
    SOCREAL: "c9bfa8 b9ad97 d2c8b4 c2b299 aca18e d9cdb2", OLD: "e0c48c d9a377 cf8f6d e6d6ab c7b184 b8c0a4 dcb79a c98468 e8dcc0 a9b3b0",
    SLAB: "d8d3c6 e2d9c0 cfd6d6 e6cfa8 d5c4b2 c9d3c4 dedede d9b999 c5cdd6 ebe1c8 cdb8a4", FLATS: "e6e3dc d6d0c5 efece6 c7bfb3 b39a86 d9d9d9 a8a39b e9dfcb 94786a",
    GLASS: "7f8f98 6c7a83 8fa0a6 59666f 94a09c 737f8c", OFFICE: "cfcac0 b9b6af d8d4ca a39f98 c4b7a2 8f8f8f b5a48f",
    HOUSE: "e8e2d2 dfd3b8 f0ede4 d9c9a8 c9c2b6 e3c9a0 b98a6a d0d4cc", PUBLIC: "d2cab8 c6bda9 dcd6c8 b8a48e e0d3b4 a9745c",
    RETAIL: "c9c9c6 b4b6b6 dcdad4 a7a9ab c8bca8", SHED: "bfc3c4 a9b0b4 d3d4d1 9aa7ae b8b1a3 c7cdd2", BLANK: "bdb3a2 c8beac ada496 d0c7b6"}
PALETTE = {k: np.array([[int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)] for h in v.split()]) for k, v in PALETTE.items()}


LANDMARKS = {121719, 105789, 48713, 145958, 15387, 122547, 151809, 146817, 95400, 68509, 151099, 150677, 28391, 151851, 64451, 155435, 147421, 27164, 91041, 61848, 155928, 32407, 127865, 141019, 120813}


def log(*a):
    print(f"[{time.time() - T:5.0f}s]", *a, flush=True)


def layer(code, cols="id"):
    """(geometry in local coordinates, *attributes) for every feature touching the modelled square."""
    path = glob.glob(DB + f"*__OT_{code}.gpkg")[0].replace("\\", "/")
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    x0, x1, y0, y1 = OX + CX - H, OX + CX + H, OY + CY - H, OY + CY + H
    wkb, rows = [], []
    for blob, *a in db.execute(f"SELECT geometria, {cols} FROM OT_{code}"):
        l, r, b, t = struct.unpack_from("<4d", blob, 8)
        if r > x0 and l < x1 and t > y0 and b < y1:
            wkb.append(bytes(blob[40:])); rows.append(a)
    db.close()
    g = shapely.transform(shapely.from_wkb(wkb), lambda p: p - (OX, OY))
    return g, rows


def polys(g):
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > 1]


def gml_heights(path):
    out = {}
    for b in open(path, encoding="utf8").read().split("<bldg:Building ")[1:]:
        i = re.search(r"ID-1465-([0-9A-Fa-f-]{36})", b)
        z = [float(v) for p in re.findall(r"<gml:posList>([^<]*)", b) for v in p.split()[2::3]]
        if i and z:
            out[i.group(1)] = (min(z), max(z))
    return out


def tiers(poly, dsm, base, dx0, dy1):
    """Split a footprint into height plateaus of the DSM, sampled in the frame of its longest axis -> [(polygon, top)]."""
    rect = np.array(poly.minimum_rotated_rectangle.exterior.coords)[:4]
    e = [rect[1] - rect[0], rect[2] - rect[1]]
    ax = max(e, key=lambda v: np.hypot(*v)); ax = ax / np.hypot(*ax)
    R = np.array([ax, [-ax[1], ax[0]]])
    c = rect.mean(0)
    loc = shapely.transform(poly, lambda p: (p - c) @ R.T)
    x0, y0, x1, y1 = loc.bounds
    s = .5 if poly.area < 6000 else 1.
    nx, ny = int((x1 - x0) / s) + 1, int((y1 - y0) / s) + 1
    gx, gy = np.meshgrid(x0 + (np.arange(nx) + .5) * s, y0 + (np.arange(ny) + .5) * s)
    w = np.stack([gx, gy], -1) @ R + c
    z = map_coordinates(dsm, [(dy1 - w[..., 1]) / .5 - .5, (w[..., 0] - dx0) / .5 - .5], order=0, cval=np.nan)
    inside = shapely.contains_xy(loc, gx, gy)
    ok = inside & np.isfinite(z)
    if ok.sum() < 12 or ok.sum() < .6 * inside.sum():
        return None
    z = np.where(np.isfinite(z), z, np.median(z[ok])).astype(np.float32)
    k = 5 if min(nx, ny) > 12 else 3
    z = cv2.medianBlur(z, k)
    core = cv2.erode(ok.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    v = np.sort(z[core] if core.sum() > 20 else z[ok])
    whole = float(np.median(v))
    if whole - base < 2.2:
        return None
    # greedy plateaus: grow from the lowest level, a new one starts after a real step
    levels = [float(np.percentile(v, 12))]
    hist, edges = np.histogram(v, np.arange(v[0], v[-1] + 1.5, 1.))
    need = max(25 / s / s, .035 * len(v))
    run = 0
    gap = max(3.2, .09 * (v[-1] - base))
    for q in range(len(hist)):
        near = v[(v >= edges[q]) & (v < edges[q] + 3)]
        if edges[q] > levels[-1] + gap and len(near) > need:
            levels.append(float(np.median(near)))
    if len(levels) == 1 or v[-1] - v[0] < 3.5:
        return [(poly, whole)]
    levels = levels[:9]
    out = [(poly, max(levels[0], base + 2.5))]
    for lo, hi in zip(levels, levels[1:]):
        m = ((z > (lo + hi) / 2) & inside).astype(np.uint8)
        n = int(round(2 / s)) | 1
        m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((n, n), np.uint8)), cv2.MORPH_OPEN, np.ones((n, n), np.uint8))
        cs, _ = cv2.findContours(cv2.copyMakeBorder(cv2.resize(m, None, fx=2, fy=2, interpolation=0), 2, 2, 2, 2, 0), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        for cn in cs:
            if len(cn) < 8:
                continue
            p = Polygon((cn[:, 0] - 1.5) * s / 2 + (x0, y0)).simplify(1.3).buffer(0)
            p = p.intersection(loc)
            for q in polys(p):
                if q.area > 22:
                    out.append((shapely.transform(Polygon(q.exterior).simplify(.4), lambda a: a @ R + c), hi))
    return out


def tier_job(a):
    dsm = np.load(ROOT / "data/work/auto/dsm_050.npy", mmap_mode="r")
    return [tiers(p, np.array(dsm[r0:r1, c0:c1]), b, dx0, dy1) for p, b, (r0, r1, c0, c1), (dx0, dy1) in a]


def main():
    rng = np.random.default_rng(7)
    OUT.mkdir(parents=True, exist_ok=True)
    cache = OUT / "lod1_2024.json"
    if not cache.exists():
        ids = {}
        with ProcessPoolExecutor(6) as ex:
            for r in ex.map(gml_heights, glob.glob(str(ROOT / "data/raw/lod1_2024/x/*.gml"))):
                ids.update(r)
        cache.write_text(json.dumps(ids))
    lod1 = json.loads(cache.read_text())
    log("LoD1 heights", len(lod1))

    # ---- buildings
    geo, rows = layer("BUBD_A", "id, LOKALNYID, FUNKCJAOGOLNABUDYNKU, PRZEWAZAJACAFUNKCJABUDYNKU, LICZBAKONDYGNACJI, NAZWA")
    B = []
    for g, (fid, lid, general, use, floors, name) in zip(geo, rows):
        for p in polys(g):
            B.append(dict(p=p if p.is_valid else max(polys(p.buffer(0)) or [p], key=lambda q: q.area), fid=fid, lid=lid,
                          general=general or "", use=use or "", floors=floors or 1, name=name or ""))
    cen = np.array([b["p"].representative_point().coords[0] for b in B])
    log("footprints", len(B))

    # ---- terrain from the LoD1 base heights, river carved in
    known = np.array([b["lid"] in lod1 for b in B])
    gz = np.array([lod1[b["lid"]][0] - Z0 if b["lid"] in lod1 else np.nan for b in B])
    water, wr = layer("PTWP_A", "RODZAJ, NAZWA")
    river = shapely.unary_union([w for w, r in zip(water, wr) if r[1] == "Wisła"])
    shore = np.array([river.boundary.interpolate(d).coords[0] for d in np.arange(0, river.boundary.length, 60)])
    axis = np.arange(-H, H + 1, STEP)
    gx, gy = np.meshgrid(axis + CX, axis + CY)
    pts = np.vstack([cen[known], shore]); val = np.r_[gz[known], np.full(len(shore), WATER + 1.6)]
    far = np.array([[CX + a * H * 1.6, CY + b * H * 1.6] for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b])
    pts = np.vstack([pts, far]); val = np.r_[val, np.full(len(far), np.median(gz[known]))]
    dem = LinearNDInterpolator(pts, val)(gx, gy)
    dem = np.where(np.isfinite(dem), dem, np.nanmedian(dem))
    dem = gaussian_filter(cv2.medianBlur(dem.astype(np.float32), 3), .8)
    shapely.prepare(river)
    inriver = shapely.contains_xy(river, gx, gy)
    depth = distance_transform_edt(inriver) * STEP
    dem = np.where(inriver, np.minimum(dem, WATER - .3 - np.minimum(depth, 60) * .05), np.maximum(dem, WATER + .8))
    ground = lambda x, y: map_coordinates(dem, [(np.asarray(y) - CY + H) / STEP, (np.asarray(x) - CX + H) / STEP], order=1, mode="nearest")
    log("terrain", dem.shape, "z", dem.min().round(1), dem.max().round(1))

    # ---- orthophoto sampling
    sheet = {k: np.asarray(Image.open(ROOT / f"data/raw/ortho_city/{k}.jpg")) for k in SHEETS}

    def ortho(x, y):
        x, y = np.asarray(x) + OX, np.asarray(y) + OY
        out = np.zeros(x.shape + (3,), np.uint8)
        for k in ("wide", "core"):
            w, n, r = SHEETS[k]; a = sheet[k]
            j, i = ((x - w) / r).astype(int), ((n - y) / r).astype(int)
            m = (i >= 0) & (j >= 0) & (i < a.shape[0]) & (j < a.shape[1])
            out[m] = a[i[m], j[m]]
        return out

    # ---- heights: 2025 DSM first, then LoD1, then storeys
    prep = json.loads((ROOT / "data/work/auto/prep.json").read_text())["dsm"]
    dsm = np.load(ROOT / "data/work/auto/dsm_050.npy", mmap_mode="r")
    ny, nx = dsm.shape
    jobs, where = [], []
    for k, b in enumerate(B):
        x0, y0, x1, y1 = b["p"].bounds
        q = np.array(b["p"].exterior.coords)
        t = ground(q[:, 0], q[:, 1])
        b["low"] = float(t.min())
        b["base"] = float(np.median(t)) if not known[k] else float(gz[k])
        c0, c1 = int((x0 - prep["x0"]) / .5) - 2, int((x1 - prep["x0"]) / .5) + 3
        r0, r1 = int((prep["y1"] - y1) / .5) - 2, int((prep["y1"] - y0) / .5) + 3
        if c0 >= 0 and r0 >= 0 and c1 < nx and r1 < ny and b["p"].area > 25:
            jobs.append((b["p"], b["base"], (r0, r1, c0, c1), (prep["x0"] + c0 * .5, prep["y1"] - r0 * .5))); where.append(k); b["win"] = jobs[-1][2:]
    chunks = [jobs[i:i + 60] for i in range(0, len(jobs), 60)]
    with ProcessPoolExecutor(6) as ex:
        res = [r for c in ex.map(tier_job, chunks) for r in c]
    src = collections.Counter()
    for k, r in zip(where, res):
        if r:
            B[k]["tiers"] = r; src["DSM 2025"] += 1
    for b in B:
        if "tiers" in b:
            continue
        if b["lid"] in lod1 and lod1[b["lid"]][1] - lod1[b["lid"]][0] > 2:
            b["tiers"] = [(b["p"], lod1[b["lid"]][1] - Z0)]; src["LoD1 2024"] += 1
        else:
            b["tiers"] = [(b["p"], b["base"] + max(2.6, b["floors"] * 3.1))]; src["storeys"] += 1
    log("heights", dict(src), "stepped", sum(len(b["tiers"]) > 1 for b in B))

    # ---- facade types and colours
    measured, beat = {}, {}
    recipes = {int(k): v for k, v in json.loads((ROOT / "scripts/city_towers.json").read_text()).items() if k != "_"}
    for m in json.loads((ROOT / "output/diagnostics/facade_auto_city4.json").read_text())["buildings"]:
        c = [w["colour"] for w in m["walls"] if w.get("colour")]
        q = cs.rhythm(m) if m["reference_wall"] is not None else None
        if q:
            beat[m["fid"]] = q
        if c:
            measured[m["fid"]] = np.median(np.array(c), 0) ** (1 / 2.2)
    centre = np.hypot(cen[:, 0] - 700, cen[:, 1] + 100)
    count = collections.Counter()
    for k, b in enumerate(B):
        x, y = cen[k]
        a, h = b["p"].area, max(t[1] for t in b["tiers"]) - b["base"]
        r = np.array(b["p"].minimum_rotated_rectangle.exterior.coords)
        e = sorted((np.hypot(*(r[1] - r[0])), np.hypot(*(r[2] - r[1]))))
        b["mrr"], b["fill"], b["h"], b["long"], b["deep"] = r[:4], a / max(e[0] * e[1], 1), h, e[1], e[0]
        g, u, u1 = b["general"], b["use"], rng.random()
        old_town = (700 < x < 1300 and 1600 < y < 2450)
        prewar = centre[k] < 2600 or (2300 < x < 3700 and 1900 < y < 3900) or (-1900 < x < 0 and -2600 < y < -600)
        if "mieszkal" in g:
            if u == "budynek jednorodzinny" and h < 13:
                t = HOUSE
            elif old_town and h < 24:
                t = OLD
            elif h > 45:
                t = GLASS if h > 75 and u1 < .6 else FLATS if u1 < .7 else SLAB
            elif b["floors"] <= 7 and prewar and h > 11:
                t = TENEMENT if (e[0] < 15 and u1 < .55) or u1 < .3 else SOCREAL if u1 < .8 else FLATS
            elif h < 9:
                t = HOUSE
            elif b["long"] > 34 and 9 < e[0] < 17 and b["fill"] > .7:
                t = SLAB
            else:
                t = SLAB if h > 27 and u1 < .55 else FLATS
        elif "biurow" in g:
            t = GLASS if h > 48 or (h > 18 and u1 < .5) else OFFICE if not old_town else OLD
        elif "handlowo" in g:
            t = RETAIL if h < 14 else GLASS if u1 < .5 else OFFICE
        elif any(q in g for q in ("oświat", "szpital")):
            t = PUBLIC
        elif any(q in g for q in ("przemys", "zbiornik", "transport", "rolnic")):
            t = SHED if h > 4.5 and a > 120 else BLANK
        else:
            t = PUBLIC if h > 7 else BLANK
        if old_town and t in (PUBLIC, OFFICE) and h < 22:
            t = OLD
        if h > 60 and "mieszkal" not in g:
            t = GLASS
        b["type"] = t; count[NAMES[t]] += 1
        pal = PALETTE[t]
        if t == FLATS and h > 30:
            pal = pal[pal.min(1) > .55]                # no brick-clad towers
        c = pal[rng.integers(len(pal))] * rng.uniform(.88, 1.08) + rng.normal(0, .012, 3)
        if b["fid"] in measured and t != GLASS:      # measured tone, lifted because the oblique walls are often in shade
            q = measured[b["fid"]]; q = q * (rng.uniform(.50, .70) / max(q.mean(), .2)); q = q.mean() + (q - q.mean()) * 1.35
            c = .75 * q + .25 * c
        if t in (SLAB, FLATS, SOCREAL, TENEMENT, OFFICE, PUBLIC):
            c = c * rng.uniform(.80, .95)
        if c[2] > c[0] and t != GLASS:                                   # shaded photos turn plaster blue: pull it back to a slightly warm grey
            q = PALETTE[t][rng.integers(len(PALETTE[t]))]; c = .15 * c + .85 * c.mean() * q / q.mean()      # tone measured, hue from the palette of its building type
        b["wall"] = np.clip(c, .05, .88)
    log("types", dict(count))

    # ---- roof colour: median of the ortho inside the footprint
    for k, b in enumerate(B):
        x0, y0, x1, y1 = b["p"].bounds
        q = rng.random((40, 2)) * (x1 - x0, y1 - y0) + (x0, y0)
        q = np.vstack([q[shapely.contains_xy(b["p"], q[:, 0], q[:, 1])], cen[k]])
        b["roof"] = np.median(ortho(q[:, 0], q[:, 1]), 0) / 255
        if b["type"] == OLD:
            b["roof"] = .5 * b["roof"] + .5 * np.array([.50, .31, .25])

    # ---- roofs: does it slope? DSM says so in the centre, use and tile colour elsewhere
    sloped, cand = 0, []
    for b in B:
        b["wings"] = []
        if b["h"] > 32 or b["p"].area < 35 or b["type"] in (SHED, RETAIL, GLASS):
            continue
        q = b["roof"]; red = q[0] > q[2] + .055 and q[0] > q[1] + .015
        if "win" in b and b["p"].area > 60:
            (r0, r1, c0, c1), (dx0, dy1) = b["win"]
            m = cs.slope_share(np.array(dsm[r0:r1, c0:c1]), dx0, dy1, b["p"], b["base"])
            if not m or m[0] < (.38 if red or b["type"] == OLD else .5) or not 1.2 < m[2] - m[1] < 11:
                continue
            eave, rise = m[1] - .4, m[2] - m[1] + .5
        else:
            if not (b["type"] in (HOUSE, OLD) or red or (b["type"] == TENEMENT and rng.random() < .45)) or b["type"] == BLANK and not red:
                continue
            if b["type"] == HOUSE and not red and rng.random() < .25:
                continue                                                  # flat-roofed cubes of the 1970s
            rise = min(b["deep"] * rng.uniform(.26, .40), 5.5); eave = max(t[1] for t in b["tiers"]) - rise * .45
        if eave - b["base"] > 2:
            cand.append((b, eave, rise))
    with ProcessPoolExecutor(6) as ex:
        found = [w for c in ex.map(cs.wing_job, [[(b["p"], b["mrr"], b["fill"]) for b, *_ in cand[i:i + 200]] for i in range(0, len(cand), 200)]) for w in c]
    for (b, eave, rise), w in zip(cand, found):
        if w:
            b["wings"], b["rise"] = w, rise; b["tiers"] = [(b["p"], eave)]; sloped += 1
    log("sloping roofs", sloped)

    # ---- window rhythm: measured where possible, otherwise borrowed from a measured neighbour of the same type
    pool = {t: [k for k, b in enumerate(B) if b["type"] == t and b["fid"] in beat] for t in range(12)}
    near = {t: cKDTree(cen[v]) for t, v in pool.items() if len(v) > 4}
    for k, b in enumerate(B):
        t = b["type"]; b["beat"] = beat.get(b["fid"])
        if b["beat"] is None and t in near and centre[k] < 5000 and t not in (HOUSE, OLD) and rng.random() < .8:
            j = pool[t][near[t].query(cen[k], min(6, len(pool[t])))[1][rng.integers(min(6, len(pool[t])))]]
            q = beat[B[j]["fid"]]; b["beat"] = (q[0] * rng.uniform(.93, 1.07), q[1], q[2], q[3], q[4])

    # ---- prisms -> quads (walls), n-gons (roofs), trim (parapets, cornices), boxes (plant, balconies, chimneys)
    tree = shapely.STRtree([b["p"] for b in B])
    WV, WUV, WC, P1, P2, P3, WB, RB = [], [], [], [], [], [], [], []
    P4, P5, GC, CC, TV, TC, TB, EX, EB = [], [], [], [], [], [], [], [], []
    RV, RN, RC, RK, HOLES = [], [], [], [], []
    GLASSES = np.array([(.24, .29, .33), (.22, .29, .30), (.27, .30, .32), (.20, .24, .29), (.27, .26, .24), (.30, .38, .43)])
    seed = rng.random(len(B)); probe, owner = [], []

    def roofface(k, pts, pitched):
        RV.extend(pts); RN.append(len(pts)); RB.append(k); RC.append(B[k]["roof"]); RK.append((pitched, seed[k], B[k]["h"]))

    def trim(k, quads, colour):
        TV.extend(quads); TC.extend([colour] * len(quads)); TB.extend([k] * len(quads))

    def boxes(k, rows, colour=None):
        for q in rows:
            g = colour if colour is not None else (q[7],) * 3
            EX.append((*q[:7], *g)); EB.append(k)

    lofts, member, RELIEF = {}, {}, {}
    if (OUT / "lofts.json").exists():
        for q in json.loads((OUT / "lofts.json").read_text()):
            lofts[max(q["ids"], key=lambda i: next((b["h"] for b in B if b["fid"] == i), 0))] = q
            member.update({i: q for i in q["ids"]})
    log("fitted towers", len(lofts))
    for k, b in enumerate(B):
        if b["fid"] in LANDMARKS:                                        # hand-composed in city_landmarks.py, only a low podium stays
            b["tiers"] = [(p, z) for p, z in b["tiers"] if z < b["base"] + .25 * b["h"]]
            if not b["tiers"]:
                continue
        elif b["fid"] in member:                                           # the fitted tower replaces the tall prisms, podiums stay
            q, rec = member[b["fid"]], recipes[b["fid"]]
            b["roof"] = np.array((.44, .44, .43))
            if b["fid"] in lofts:
                f = cs.loft(q, rec, rec["storey"]); frame, glass = np.array(rec["frame"]), np.array(rec["glass"]); m = len(f["walls"])
                corner = np.array(rec.get("corner_tone", rec["frame"])); full = rec["pattern"] != "panels"
                WV.extend(f["walls"]); WUV.extend(f["uv"]); WC.extend([frame] * m); WB.extend([k] * m); GC.extend([glass] * m); CC.extend([corner] * m)
                P1.extend([(1.2, 1.2, GLASS)] * m if full else [(1.02, 1.02, GLASS)] * m); P2.extend([(.32, seed[k], f["floors"])] * m)
                P3.extend([(0., 1., i[0]) for i in f["info"]]); P4.extend([(rec.get("corner", 0.), rec.get("crown", 0.), i[1]) for i in f["info"]])
                P5.extend([(.5 if rec["pattern"] in ("punched", "grid") else .82, float(not full), rec.get("mech", 0.))] * m)
                trim(k, f["trim"], frame); rim = np.array(q["rim"]); ring_ = np.array(q["rings"][-1])      # a clean deck just under the rim, tidy plant on it
                roofface(k, [(*v, z - 1.1) for v, z in zip(ring_, rim)], 0)
                inner = Polygon(ring_).buffer(0)
                if np.ptp(rim) < 5 and inner.geom_type == "Polygon" and inner.area > 90:
                    boxes(k, cs.plant(inner, float(rim.min()) - 1.1, "office", q["top"] - q["base"], rng, True))
            b["tiers"] = [(p, z) for p, z in b["tiers"] if z < b["base"] + .42 * (q["top"] - q["base"])]
            if not b["tiers"]:
                continue
        t, h, base = b["type"], b["h"], b["base"]
        bay, pitch, ww, wh, lit, balc = STYLE[t]; jit = rng.uniform(.9, 1.12, 4)
        bay, ww, wh = bay * jit[0], min(ww * jit[1], .95), min(wh * jit[2], .9)
        wall, glass, corner = b["wall"], np.array((.20, .23, .26)), None
        edge, crown, mech, panels, metal = 0., 0., 0., 0., .25
        if b["beat"] and t not in (GLASS, SHED, BLANK):
            bay, pitch, ww, wh, balc = b["beat"][0], b["beat"][1], b["beat"][2], b["beat"][3], max(balc * .6, min(b["beat"][4] * 2.5, .6))
        rec = recipes.get(b["fid"])
        if t == GLASS and not rec:                                       # a plausible office tower: one of four families
            g = GLASSES[rng.integers(len(GLASSES))] * rng.uniform(.85, 1.15); u = seed[k]
            f = np.array([(.34, .37, .39), (.62, .64, .65), (.74, .74, .72), (.45, .42, .38)][rng.integers(4)])
            rec = dict(pattern=["curtain", "bands", "grid", "vertical"][min(3, int(u * 4))], frame=f if u > .25 else g * 1.35, glass=g,
                       bay=[1.5, 1.5, 2.8, 2.2][min(3, int(u * 4))], storey=3.7, crown=rng.choice([0, 3, 4.5]) if h > 30 else 0)
        if rec:
            q = rec["pattern"]; wall, glass = np.array(rec["frame"], float), np.array(rec["glass"], float); bay, pitch = rec["bay"], rec["storey"]
            ww, wh = dict(curtain=(.93, .95), bands=(1.02, .72), grid=(.8, .74), punched=(.55, .55), vertical=(.58, 1.02), panels=(1.02, 1.02))[q]
            ww, wh = rec.get("w", ww), rec.get("h", wh); balc = rec.get("balcony", 0); metal = .5 if q in ("punched", "grid") else .82
            edge, crown, mech, panels = rec.get("corner", 0.), rec.get("crown", 0.), rec.get("mech", 0.), float(q == "panels")
            corner = rec.get("corner_tone")
        corner = wall if corner is None else np.array(corner); lit *= .35 if b["fid"] in LANDMARKS else 1.
        first = b["tiers"][0][1]
        storeys = max(1, round((first - base) / pitch)) if t not in (SHED, RETAIL, BLANK) or first - base > 5 else 1
        if not rec and not b["beat"] and t not in (SHED, RETAIL, BLANK) and abs((first - base) / b["floors"] - pitch) < 1 and len(b["tiers"]) == 1:
            storeys = int(b["floors"])
        pitch = (first - base) / storeys
        if t == FLATS and len(b["tiers"]) == 1 and not b["wings"] and 11 < h < 40 and b["deep"] > 11 and seed[k] < .55 and not b["p"].interiors:
            q = cs.offset(cs.ring(b["p"]), -2.0)                          # recessed top storey of newer flats
            if q is not None and Polygon(q).is_valid and Polygon(q).area > .4 * b["p"].area:
                b["tiers"] = [(b["p"], first - pitch), (Polygon(q), first)]; first -= pitch; storeys -= 1
        shops = 1. if (t in (TENEMENT, SOCREAL, GLASS, OLD) and centre[k] < 3200) or "handlowo" in b["use"] else 0.
        close = centre[k] < 3000
        lean = [(q, z) for q, z in b["tiers"]]
        carve = (bool(rec) and (h > 24 or centre[k] < 1800) or (t == OFFICE and h > 24)) and centre[k] < 4200      # members as geometry, glass behind
        plain = not carve and not rec and centre[k] < 2300 and h > 9 and t in (TENEMENT, SOCREAL, SLAB, FLATS, OFFICE, PUBLIC, GLASS, OLD)     # ordinary blocks: piers and floors around recessed windows
        carve = carve or plain
        depth = .24 if plain else .16 if ww > .9 else .30 if metal > .6 else .38
        for n, (p, z1) in enumerate(lean):
            z0 = b["low"] - .6 if n == 0 else first - .2
            if n:   # stand on the highest lower tier that contains this one
                below = [q[1] for q in lean[:n] if q[1] < z1 and q[0].contains(p.representative_point())]
                z0 = max(below + [first]) - .2
            topmost = n == max(range(len(lean)), key=lambda i: lean[i][1])
            for hole, rg_ in enumerate([p.exterior] + (list(p.interiors) if n == 0 else [])):
                c = np.array(rg_.simplify(.25).coords)
                sgn = np.sum(c[:-1, 0] * c[1:, 1] - c[1:, 0] * c[:-1, 1])
                if (sgn < 0) != (hole > 0):
                    c = c[::-1]                     # outer rings counter-clockwise, holes clockwise -> normals point out
                d = np.diff(c, axis=0); L = np.hypot(d[:, 0], d[:, 1])
                run = 0.                            # short facets of a curved wall share one running bay count
                curved = np.median(L) < 6 and len(L) > 14
                for (ax, ay), (bx, by), l, dd in zip(c[:-1], c[1:], L, d):
                    if l < .05:
                        continue
                    bays = l / bay if curved else max(1, round(l / bay)) if l > 1.6 else 0
                    u0 = run if curved else 0.
                    run = u0 + bays if curved else 0.
                    v0, v1 = (z0 - base) / pitch, (z1 - base) / pitch
                    v1 = round(v1) if n == 0 else v1
                    WV.append(((ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)))
                    WUV.append(((u0, v0), (u0 + bays, v0), (u0 + bays, v1), (u0, v1)))
                    WC.append(wall); WB.append(k); GC.append(glass); CC.append(corner)
                    bm = l / max(bays, 1e-3) if bays else 1.
                    share = balc if rng.random() < .75 else 0.
                    if close and share > 0 and t in (FLATS, SLAB) and not curved and l > 7 and bays > 1 and v0 < 1 and not hole and len(EX) < 420000:
                        cols = [i for i in range(int(bays)) if rng.random() < share] if t == FLATS else list(range(int(rng.integers(3)), int(bays), 3))
                        rows = cs.balconies(np.array((ax, ay)), np.array((bx, by)), base, pitch, int(v1), bm, cols, 1.35 if t == FLATS else 1.1)
                        tone = [np.clip(wall * 1.12, 0, .92), wall * .72, np.array((.50, .54, .56))][int(seed[k] * 3)]
                        boxes(k, rows, tone); share = 0.
                    if carve and bays and not panels and len(EX) < 1150000:
                        rows = []; first_box = len(EX)
                        cs.relief(np.array((ax, ay)), np.array((bx, by)), max(z0, base), z1, base, pitch, bm, u0, bays, ww, wh, depth, rows); boxes(k, rows, wall)
                        if plain: RELIEF[len(WV) - 1] = (first_box, len(EX))
                        P1.append((1.2, 1.2, t))
                    else:
                        P1.append((ww if bays else 0, wh, t))
                    P2.append((lit * jit[3], seed[k], v1)); P3.append((share, shops, bm))
                    P4.append((edge, crown if topmost and n == len(lean) - 1 or topmost else 0., u0 + bays if not curved else 1e4)); P5.append((metal, panels, mech))
                    if n == 0 and t in (TENEMENT, SOCREAL, OLD, FLATS):
                        nrm = np.array([dd[1], -dd[0]]) / l
                        probe.append(((ax + bx) / 2 + nrm[0] * .6, (ay + by) / 2 + nrm[1] * .6)); owner.append((k, len(WV) - 1))
            c = cs.ring(p)
            if t in (TENEMENT, SOCREAL, OLD) and n == 0 and h > 8:         # cornice under the roof, thin course above the shops
                for zz, out, tall in ((z1 - .75, .5, .55), (base + pitch * 1.02, .16, .22)):
                    o = cs.offset(c, out)
                    if o is not None:
                        trim(k, np.concatenate([cs.band(c, zz - tall * .5, o, zz), cs.band(o, zz, o, zz + tall), cs.band(o, zz + tall, c, zz + tall)]), np.clip(wall * 1.10, 0, .93))
            if b["wings"]:
                hip = .5 if seed[k] < .35 else 0.
                for w in b["wings"]:
                    deep = np.hypot(*(w[2] - w[1])); top_ = b["rise"] * min(1, deep / max(b["deep"] if b["fill"] > .84 else max(np.hypot(*(q[2] - q[1])) for q in b["wings"]), 1))
                    for f in cs.gable(w, z1, top_, hip if np.hypot(*(w[1] - w[0])) > deep * 1.2 else 0):
                        roofface(k, f, 1)
                    m0, m1 = (w[0] + w[3]) / 2, (w[1] + w[2]) / 2; yaw = math.atan2(*(m1 - m0)[::-1]); lng = np.hypot(*(m1 - m0))
                    if not hip:                                              # gable ends
                        for a_, b_, m_ in ((w[1], w[2], m1), (w[3], w[0], m0)):
                            trim(k, np.array([[(*a_, z1 - .3), (*b_, z1 - .3), (*m_, z1 + top_ - .1), (*m_, z1 + top_ - .1)]]), wall)
                    if centre[k] < 5000:
                        for i in range(max(1, int(lng / 13))):
                            f = rng.uniform(.12, .88); q = m0 + (m1 - m0) * f + np.array([-math.sin(yaw), math.cos(yaw)]) * rng.uniform(-.22, .22) * deep
                            boxes(k, [(*q, z1 + top_ * .55, .7, rng.uniform(.7, 1.8), top_ * .45 + .9, yaw)], (.45, .33, .28) if rng.random() < .5 else (.58, .56, .52))
                p = Polygon(c); par = .1
            else:
                par = 0. if t == BLANK or h < 5 else 1.1 if h > 35 else .55
                if par and t != SHED:
                    i = cs.offset(c, -.45 if h < 35 else -.7)
                    if i is not None:
                        coping = np.clip(wall * .55 + .30, 0, .85) if not rec else np.clip(wall * .8 + .1, 0, .85)
                        trim(k, np.concatenate([cs.band(c, z1, i, z1), cs.band(i, z1, i, z1 - par)]), coping)
                if h > 7 and p.area > 90 and centre[k] < 7000 and (n == len(lean) - 1 or p.area > 700):
                    kind = "hall" if t in (SHED, RETAIL) else "home" if t in (TENEMENT, SOCREAL, SLAB, FLATS, OLD) else "office"
                    boxes(k, cs.plant(p.difference(shapely.unary_union([q for q, _ in lean[n + 1:]])) if n < len(lean) - 1 else p, z1 - par, kind, h, rng, h > 50))
            q = shapely.geometry.polygon.orient(Polygon(p.exterior.simplify(.25), [i.simplify(.25) for i in p.interiors] if n == 0 else []))
            if q.interiors:
                HOLES.append(dict(rings=[np.array(i.coords)[:-1].round(3).tolist() for i in [q.exterior, *q.interiors]], z=z1 - par, c=b["roof"].tolist(), b=k, k=(0, float(seed[k]), h)))
            else:
                roofface(k, [(x, y, z1 - par) for x, y in np.array(q.exterior.coords)[:-1]], 0)
    log("trim quads", len(TV), "boxes", len(EX))
    # party walls: the part of a wall that touches a neighbour is blind above it
    hit = tree.query(shapely.points(np.array(probe)), predicate="within")
    blind = 0; cut = np.ones(len(EX), bool)
    P1 = np.array(P1, np.float32)
    for a, j in hit.T:
        k, w = owner[a]
        if j != k and (B[k]["h"] < 30 or B[j]["h"] > .8 * B[k]["h"]):
            P1[w, 0] = 0; blind += 1
            if w in RELIEF: cut[slice(*RELIEF[w])] = False
    log("relief walls", len(RELIEF), "boxes kept", int(cut.sum())); log("walls", len(WV), "blind", blind, "roofs", len(RN), "with holes", len(HOLES))
    np.savez(OUT / "buildings.npz", wv=np.array(WV, np.float32), uv=np.array(WUV, np.float32), wc=np.array(WC, np.float32), p1=P1,
             p2=np.array(P2, np.float32), p3=np.array(P3, np.float32), p4=np.array(P4, np.float32), p5=np.array(P5, np.float32), gc=np.array(GC, np.float32), cc=np.array(CC, np.float32),
             tv=np.array(TV, np.float32), tc=np.array(TC, np.float32), tb=np.array(TB, np.int32), ex=np.array(EX, np.float32)[cut], eb=np.array(EB, np.int32)[cut], rv=np.array(RV, np.float32), rn=np.array(RN, np.int32),
             rc=np.array(RC, np.float32), rk=np.array(RK, np.float32),
             wb=np.array(WB, np.int32), rb=np.array(RB, np.int32), fid=np.array([b["fid"] for b in B]), centre=cen,
             height=np.array([b["h"] for b in B]), palace=np.array(["Pałac Kultury" in b["name"] for b in B]))
    (OUT / "holes.json").write_text(json.dumps(HOLES))
    towers = sorted(((b["base"] + b["h"], *cen[k], b["name"], b["fid"], b["h"]) for k, b in enumerate(B) if b["h"] > 75), reverse=True)
    (OUT / "towers.json").write_text(json.dumps(towers))
    log("over 75 m:", len(towers), [(round(t[5]), t[3][:22], t[4]) for t in towers[:12]])

    # ---- water and bridges
    W = []
    for g, r in zip(water, wr):
        for p in polys(g.intersection(box(CX - H, CY - H, CX + H, CY + H))):
            p = p.simplify(1.)
            z = WATER if r[1] == "Wisła" else float(np.median(ground(*np.array(p.exterior.coords).T))) + .15
            W.append(dict(rings=[np.array(i.coords)[:-1].round(2).tolist() for i in [p.exterior, *p.interiors]], z=z))
    bg, br = layer("BUIN_L", "RODZAJ, SZEROKOSC, NAZWA")
    decks = []
    for g, (kind, width, name) in zip(bg, br):
        for l in getattr(g, "geoms", [g]):
            if kind in ("most", "wiadukt", "estakada") and l.length > 25:
                over = l.intersection(river).length > 60
                c = np.array(l.coords); za, zb = ground(c[[0, -1], 0], c[[0, -1], 1])
                z = max(za, zb, WATER + 11.5) if over else None
                decks.append(dict(c=c.round(2).tolist(), w=float(width or 8), name=name or "", river=bool(over), z=None if z is None else float(z), za=float(za), zb=float(zb)))
    (OUT / "water.json").write_text(json.dumps(dict(water=W, decks=decks, level=WATER)))
    log("water", len(W), "bridges over the Vistula", [(d["name"][:20], round(LineString(d["c"]).length), d["w"], round(d["z"])) for d in decks if d["river"]][:14])

    # ---- lamps and cars along roads
    rg, rr = layer("SKJZ_L", "KLASADROGI, SZEROKOSCNAWIERZCHNI, POLOZENIE, LICZBAJEZDNIDROGI")
    lamps, cars = [], []
    big = {"droga główna": 16, "droga główna ruchu przyśpieszonego": 13, "droga ekspresowa": 13, "autostrada": 13, "droga zbiorcza": 26, "droga lokalna": 70}
    deck_line = shapely.STRtree([LineString(d["c"]).buffer(d["w"] / 2 + 6) for d in decks if d["river"]])
    deck_z = [d["z"] for d in decks if d["river"]]
    for g, (cls, w, pos, lanes) in zip(rg, rr):
        if pos and pos.startswith("pod"):
            continue
        w = w or 5.
        for l in getattr(g, "geoms", [g]):
            n = l.length
            if cls != "droga wewnętrzna" or rng.random() < .35:
                for i, d in enumerate(np.arange(rng.random() * 30, n, 32)):
                    p, q = l.interpolate(d), l.interpolate(min(d + 1, n)); t = np.array([q.x - p.x, q.y - p.y]); t /= max(np.hypot(*t), 1e-6)
                    s = (1 if i % 2 else -1) * (w / 2 + 1)
                    lamps.append((p.x - t[1] * s, p.y + t[0] * s, 1.5 if cls in big and big[cls] < 30 else .8))
            if cls in big:
                for side in (-1, 1):
                    for lane in range(max(1, int(w / 2 / 3.3))):
                        d = rng.random() * big[cls] * 2
                        while d < n - 1:
                            p, q = l.interpolate(d), l.interpolate(d + 1); t = np.array([q.x - p.x, q.y - p.y]); t /= max(np.hypot(*t), 1e-6)
                            o = side * (lane + .5) * 3.2
                            t2 = t if side < 0 else -t                     # right-hand traffic
                            cars.append((p.x - t[1] * o, p.y + t[0] * o, math.atan2(t2[1], t2[0])))
                            d += 7 + rng.exponential(big[cls])
    lamps, cars = np.array(lamps, np.float32), np.array(cars, np.float32)

    def lift(a):
        z = ground(a[:, 0], a[:, 1])
        i, j = deck_line.query(shapely.points(a[:, :2]), predicate="within")
        z[i] = np.maximum(z[i], np.array(deck_z)[j])
        return np.c_[a, z].astype(np.float32)
    lamps, cars = lift(lamps), lift(cars)
    # glow map: lamp light on the ground and the lowest storeys, 4 m cells
    N = int(2 * H / 4); glow = np.zeros((N, N), np.float32)
    i, j = ((lamps[:, 1] - CY + H) / 4).astype(int), ((lamps[:, 0] - CX + H) / 4).astype(int)
    m = (i >= 0) & (j >= 0) & (i < N) & (j < N)
    np.add.at(glow, (i[m], j[m]), lamps[m, 2])
    glow = gaussian_filter(glow, 2.0) * 25 + gaussian_filter(glow, 9) * 60
    Image.fromarray((np.clip(glow / 6, 0, 1) ** .5 * 255).astype(np.uint8)[::-1]).save(OUT / "glow.png")
    log("lamps", len(lamps), "cars", len(cars), "glow p50/p95/max", np.percentile(glow, [50, 95, 100]).round(2))

    # ---- trees: green and dark in the ortho, outside buildings and water, checked against the DSM where there is one
    out = []
    solid = np.zeros((int(2 * H / 2),) * 2, np.uint8)
    px = lambda c: ((np.array(c) - (CX - H, CY - H)) / 2 * 16).astype(np.int32)
    for b in B:
        cv2.fillPoly(solid, [px(b["p"].exterior.coords)], 1, shift=4)
    cv2.fillPoly(solid, [px(p.exterior.coords) for g in water for p in polys(g)], 1, shift=4)
    for l, (cls, w, *_) in zip(rg, rr):
        for q in getattr(l, "geoms", [l]):
            cv2.polylines(solid, [px(q.coords)], False, 1, max(1, int((w or 4) / 2)), shift=4)
    for name, spacing, rad in (("near", 6.0, 2600), ("far", 11.0, H - 30)):
        a = np.arange(-rad, rad, spacing)
        x, y = [v.ravel() + rng.uniform(-.38, .38, v.size) * spacing for v in np.meshgrid(a + CX, a + CY)]
        if name == "far":
            m = np.maximum(abs(x - CX), abs(y - CY)) > 2600; x, y = x[m], y[m]
        free = solid[((y - CY + H) / 2).astype(int), ((x - CX + H) / 2).astype(int)] == 0
        x, y = x[free], y[free]
        c = np.mean([ortho(x + dx, y + dy).astype(np.float32) for dx, dy in ((0, 0), (1.5, 0), (-1.5, 0), (0, 1.5), (0, -1.5))], 0)
        L = c.mean(1); green = c[:, 1] - (c[:, 0] + c[:, 2]) / 2
        z = ground(x, y)
        i, j = ((prep["y1"] - y) / .5).astype(int), ((x - prep["x0"]) / .5).astype(int)
        m = (i > 3) & (j > 3) & (i < ny - 3) & (j < nx - 3)
        hh = np.full(len(x), np.nan)
        hh[m] = np.nanmax([dsm[i[m] + a, j[m] + b_] for a in (-2, 0, 2) for b_ in (-2, 0, 2)], 0) - z[m]
        lidar = np.isfinite(hh)
        keep = np.where(lidar, (hh > 3.5) & (hh < 32) & (green > 4), (green > 9) & (L < 104))
        size = np.where(lidar, hh, rng.uniform(8, 17, len(x)))
        k = np.flatnonzero(keep)
        out.append(np.c_[x[k], y[k], z[k], size[k], c[k] / 255, np.full(len(k), spacing)])
        log("trees", name, len(k), "of", len(x), "with LiDAR", int(lidar[k].sum()))
    np.savez(OUT / "scatter.npz", trees=np.vstack(out).astype(np.float32), lamps=lamps, cars=cars)
    np.savez(OUT / "terrain.npz", dem=dem.astype(np.float32), step=STEP, half=H, centre=(CX, CY))
    log("done")


T = time.time()
H = 1000 * float(sys.argv[1]) if len(sys.argv) > 1 and __name__ == "__main__" else 7000.
if __name__ == "__main__":
    main()
