"""Outlines of tall buildings level by level from the 0.5 m surface raster of the tree project (py -3.8).

  py -3.8 -W ignore scripts/city_tiers_data.py        -> data/work/city/tiers.json {name: {ids, ground, tiers: [{z, rings}], top}} and a check sheet output/diagnostics/city_tiers.png
A tier is a roof level that covers a real share of the building; its outline is everything at least that high, inside the BDOT10k footprint. Straight walls are snapped to the building's own axes, curves stay.
"""
import glob, json, math, sqlite3, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2
import numpy as np
import shapely
from rasterio.features import shapes
from rasterio.transform import from_origin
from scipy.ndimage import binary_closing, binary_opening, median_filter
sys.path.insert(0, str(Path(__file__).resolve().parent))
from city_bridges_data import surface, nmt, ROOT, D, OX, OY
NAMES = {"Intraco": [77294], "North Gate": [15536], "Plac Unii": [41658], "Babka Tower": [109638], "Bliska Wola A": [138770], "Bliska Wola B": [138772], "Bliska Wola C": [138769], "Gdanski Business Center": [133454], "Inflancka": [130411], "Metropol": [97334], "Riviera": [94053], "Widok Towers": [28258], "Twin slabs Al. Jerozolimskie": [158203], "Blekitny Wiezowiec": [142277, 147425],
         "Brown slab Krasinski": [34641], "Ilmet": [50470, 95852, 130871, 136973, 140440, 161764], "GUS": [17905, 28649, 58052], "Focus": [28078], "Ratusz": [99381], "Bank Polski": [16753, 127683, 154252, 165347, 51946]}

EXTRA = {"Twin slabs Al. Jerozolimskie": [47.2, 65.8]}      # roofs too noisy for the histogram, level read from the raster

_C = json.loads((ROOT / "data/work/auto/prep.json").read_text())["dsm"]; _DSM = np.load(ROOT / "data/work/auto/dsm_050.npy", mmap_mode="r")
def dsm(X, Y):
    """Central 2025 surface model (absolute, local), for holes in the raster above."""
    j, i = ((X - _C["x0"]) / .5).astype(int), ((_C["y1"] - Y) / .5).astype(int); ok = (i >= 0) & (j >= 0) & (i < _DSM.shape[0]) & (j < _DSM.shape[1]); out = np.full(X.shape, np.nan); out[ok] = _DSM[i[ok], j[ok]]; return out


def snap(p, a):
    """Edges nearly along the axes at angle a become exactly so."""
    c, s = math.cos(a), math.sin(a); q = np.array(p.exterior.coords)[:-1] @ np.array([[c, -s], [s, c]]); n = len(q)
    for i in range(n):
        j = (i + 1) % n; d = abs(q[j] - q[i]); L = np.hypot(*d)
        if L > 3:
            for k in (0, 1):
                if d[k] < .14 * L: q[[i, j], k] = q[[i, j], k].mean()
    r = shapely.Polygon(q @ np.array([[c, s], [-s, c]])).buffer(0); return max(getattr(r, "geoms", [r]), key=lambda g: g.area)


def one(a):
    name, ids, foot = a; f = shapely.affinity.translate(shapely.union_all([g.buffer(.3) for g in foot]).buffer(1).buffer(-1.3), -OX, -OY); f = max(getattr(f, "geoms", [f]), key=lambda g: g.area); x0, y0, x1, y1 = f.bounds; x0, y0 = x0 - 6, y0 - 6; nx, ny = int((x1 - x0 + 6) * 2), int((y1 - y0 + 6) * 2)
    X, Y = np.meshgrid(x0 + (np.arange(nx) + .5) / 2, y0 + (np.arange(ny) + .5) / 2); z = surface(X.ravel(), Y.ravel()).reshape(X.shape) + nmt(X, Y); z = np.where(np.isfinite(z), z, dsm(X, Y)); g = float(np.min(nmt(*np.array(f.exterior.coords).T))); inside = shapely.contains_xy(f.buffer(1.), X, Y); h = np.where(inside & np.isfinite(z), z, -99); m = median_filter(h, 5)
    r = np.array(f.minimum_rotated_rectangle.exterior.coords); e = np.diff(r, axis=0); e = e[np.hypot(*e.T).argmax()]; ang = math.atan2(e[1], e[0]); area = f.area; lv = []; v = np.sort(m[m > g + 6])
    H, b = np.histogram(v, np.arange(g + 6, v.max() + 1.5, .5)); w = np.convolve(H, [1, 1, 1], "same") / 4                      # square metres within three half-metre steps
    for i in np.argsort(-w):
        if w[i] < max(45, .035 * area): break
        if all(abs(b[i] - q) > 2.6 for q in lv): lv.append(float(b[i] + .25))
    lv += EXTRA.get(name, []); T = []
    for q in sorted(lv):
        k = binary_opening(binary_closing(m > q - 1.1, iterations=2), iterations=2); best = [shapely.Polygon(s["coordinates"][0], s["coordinates"][1:]) for s, val in shapes(k.astype(np.uint8), mask=k, transform=from_origin(x0, y0, .5, -.5)) if val]; best = [p for p in best if p.area > 40]; R = []
        for p in best:
            F0 = f.simplify(.25); p = shapely.Polygon(p.exterior).simplify(.7).buffer(1., join_style=2, mitre_limit=1.6).buffer(-2., join_style=2, mitre_limit=1.6).buffer(1., join_style=2, mitre_limit=1.6); p = max(getattr(p, "geoms", [p]), key=lambda s: s.area); p = F0 if p.intersection(F0).area > .87 * p.union(F0).area else snap(p.simplify(.75), ang).simplify(.3); R.append(np.round(np.array(shapely.geometry.polygon.orient(p).exterior.coords)[:-1], 2).tolist())
        z_ = float(np.median(m[k & (abs(m - q) < 1.5)])) if (k & (abs(m - q) < 1.5)).any() else q
        if R: T.append(dict(z=round(z_, 2), rings=R))
    return name, dict(ids=ids, ground=round(g, 2), tiers=T, top=round(float(h.max()), 1), angle=ang), (h, x0, y0)


if __name__ == "__main__":
    import shapely.affinity
    t = time.time(); db = sqlite3.connect("file:" + glob.glob("D:/QGIS/bdot_basemap/Warszawa/*BUBD_A.gpkg")[0].replace("\\", "/") + "?mode=ro", uri=True); foot = {n: [shapely.from_wkb(bytes(db.execute("select geometria from OT_BUBD_A where id=?", (i,)).fetchone()[0][40:])) for i in ids] for n, ids in NAMES.items()}
    with ThreadPoolExecutor(4) as e: R = list(e.map(one, [(n, NAMES[n], foot[n]) for n in NAMES]))
    (D / "tiers.json").write_text(json.dumps({n: d for n, d, _ in R})); S = []
    for n, d, (h, x0, y0) in R:
        print(n, "ground", d["ground"], "top", d["top"], "levels", [(q["z"], [round(shapely.Polygon(r).area) for r in q["rings"]], sum(len(r) for r in q["rings"])) for q in d["tiers"]]); k = 5; im = cv2.applyColorMap(cv2.resize((np.clip((h + 10) / 120, 0, 1) * 255).astype(np.uint8), None, fx=k, fy=k, interpolation=0), cv2.COLORMAP_BONE)
        for i, q in enumerate(d["tiers"]): [cv2.polylines(im, [((np.array(r) - (x0, y0)) * 2 * k).astype(np.int32)], True, [(0, 0, 255), (0, 220, 0), (255, 120, 0), (0, 220, 255), (255, 0, 255), (255, 255, 0)][i % 6], 2) for r in q["rings"]]
        im = im[::-1].copy(); s = 480 / max(im.shape[:2]); im = cv2.resize(im, None, fx=s, fy=s); c = np.zeros((500, 490, 3), np.uint8); c[:im.shape[0], :im.shape[1]] = im; cv2.putText(c, n, (6, 495), 0, .6, (255, 255, 255), 1); S.append(c)
    S += [S[0] * 0] * (-len(S) % 5); cv2.imwrite(str(ROOT / "output/diagnostics/city_tiers.png"), np.vstack([np.hstack(S[i:i + 5]) for i in range(0, len(S), 5)])); print("s", round(time.time() - t))
