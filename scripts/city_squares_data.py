"""Rebuilt squares from today's OpenStreetMap (py -3.8): Plac Bankowy and Plac Centralny were building sites on the 2025 photo.

  py -3.8 -W ignore scripts/city_squares_data.py fetch      small Overpass queries, about 2 MB a square -> data/work/city/osm/squares/NAME.json
  py -3.8 -W ignore scripts/city_squares_data.py            corrects ground_core2.png there and writes squares.json (beds, water, trees, parking bays, benches) for city_squares.py
Run after city_kerbs_data.py. Beds, paving, fountains, trees and bays are as mapped by OSM contributors (ODbL); heights of young trees and the planting are inferred.
"""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2
import numpy as np
import shapely
from pyproj import Transformer
sys.path.insert(0, str(Path(__file__).resolve().parent))
from city_ground import SHEETS, STEPS, D, OX, OY
BOX = {"bankowy": "52.2405,20.9985,52.2445,21.0045", "centralny": "52.2300,21.0050,52.2345,21.0125", "trzechkrzyzy": "52.2265,21.0185,52.2300,21.0250", "powstancow": "52.2345,21.0112,52.2372,21.0152", "teatralny": "52.2425,21.0080,52.2452,21.0135", "ilmet": "", "zgoda": "52.2315,21.0125,52.2342,21.0165"}
OUT = D / "osm/squares"; T = Transformer.from_crs(4326, 2180, always_xy=True).transform


def fetch(n):
    import requests
    if (OUT / f"{n}.json").exists(): return n, "there"
    if not BOX[n]: return n, "own"
    b = BOX[n]; q = f'[out:json][timeout:60][maxsize:20000000];(way({b});node["natural"="tree"]({b});node["amenity"]({b});node["highway"="crossing"]({b});relation["type"="multipolygon"]({b}););out body geom;'
    for u in ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"):
        try: r = requests.post(u, data={"data": q}, timeout=90, headers={"User-Agent": "research-client"}); r.json(); (OUT / f"{n}.json").write_bytes(r.content); return n, len(r.content)
        except Exception as e: err = type(e).__name__
    return n, err


def ring(g): return np.stack(T([p["lon"] for p in g], [p["lat"] for p in g]), 1) - (OX, OY)


def kind(t):
    if t.get("landuse") == "flowerbed": return "flowers"
    if t.get("leisure") == "garden" or t.get("natural") in ("shrubbery", "scrub") or t.get("barrier") == "hedge" and t.get("area") == "yes": return "garden"
    if t.get("landuse") == "grass" or t.get("natural") == "grassland": return "grass"
    if t.get("amenity") == "fountain" or t.get("natural") == "water": return "water"
    if t.get("amenity") == "parking_space": return "bay"
    if t.get("amenity") == "parking": return None if t.get("parking", "surface") != "surface" else "parking" if t.get("surface", "asphalt") == "asphalt" else "pave"
    if t.get("area:highway") in ("footway", "pedestrian", "traffic_island", "steps", "cycleway") or t.get("highway") == "pedestrian" and t.get("area") == "yes": return "pave"
    if t.get("landuse") == "construction" and t.get("construction") == "theatre": return "site"
    if "building" in t: return "building"


GROVE = [(-106, -82), (-104, -69), (-80, -61), (-62, -53), (-44, -50), (-14, -55), (-13, -62), (-30, -67), (-46, -79), (-70, -83), (-98, -90)]      # trees between Ilmet and Aleje Jerozolimskie (LiDAR crowns); the map has a car park there


def read(n):
    if n == "ilmet": return {"grass": [shapely.Polygon(GROVE)]}, np.zeros((0, 2)), np.zeros((0, 2))
    S = {}; trees, bench = [], []
    for e in json.loads((OUT / f"{n}.json").read_text(encoding="utf8"))["elements"]:
        t = e.get("tags", {}); k = kind(t)
        if e["type"] == "node":
            if t.get("natural") == "tree": trees.append(ring([e])[0])
            if t.get("amenity") == "bench": bench.append(ring([e])[0])
            continue
        if not k: continue
        if e["type"] == "way" and len(e.get("geometry", [])) > 3 and e["geometry"][0] == e["geometry"][-1]: p = shapely.Polygon(ring(e["geometry"])).buffer(0)
        elif e["type"] == "relation":
            m = {r: [shapely.LineString(ring(q["geometry"])) for q in e.get("members", []) if q.get("geometry") and len(q["geometry"]) > 1 and (q.get("role") or "outer") == r] for r in ("outer", "inner")}; f = lambda L: shapely.union_all(list(shapely.get_parts(shapely.polygonize(L)))) if L else shapely.Polygon(); p = f(m["outer"]).difference(f(m["inner"]))
        else: continue
        S.setdefault(k, []).extend(g for g in shapely.get_parts(p) if g.geom_type == "Polygon" and g.area > .5)
    return S, np.array(trees).reshape(-1, 2), np.array(bench).reshape(-1, 2)


def main():
    t0 = time.time(); w, s, size, N = SHEETS["core"]; px = size / N; f = D / "ground_core2.png"; g = cv2.imdecode(np.fromfile(str(f), np.uint8), -1); out = {}; from city_paint_data import SITE
    for n in BOX:
        S, trees, bench = read(n); a, b, c, d = map(float, BOX[n].split(",")) if BOX[n] else (0,) * 4; X, Y = T([b, d, b, d], [a, a, c, c]) if BOX[n] else [np.array(k, float) for k in ((OX - 140, OX + 10, OX - 140, OX + 10), (OY - 110, OY - 110, OY - 30, OY - 30))]; x0, x1, y0, y1 = max(X[0], X[2]) - OX, min(X[1], X[3]) - OX, max(Y[:2]) - OY, min(Y[2:]) - OY; j0, j1, i0, i1 = int((x0 - w) / px), int((x1 - w) / px), int((s + size - y1) / px), int((s + size - y0) / px); up = 5; r = px / up; W, H = (j1 - j0) * up, (i1 - i0) * up; ox, oy = w + j0 * px, s + size - i0 * px
        def draw(P):
            m = np.zeros((H, W), np.uint8)
            for p in P:
                q = [np.round((np.array(k.coords)[:, :2] - (ox, oy)) * (16 / r, -16 / r)).astype(np.int32) for k in (p.exterior, *p.interiors)]; z = np.zeros_like(m); cv2.fillPoly(z, q, 1, shift=4); m |= z
            return m > 0
        cut = g[i0:i1, j0:j1].astype(np.float32); old = [cv2.resize(cut[..., k], (W, H), interpolation=cv2.INTER_LINEAR) > 128 for k in (2, 1, 0, 3)]; B = draw(S.get("building", [])); green = draw(S.get("garden", []) + S.get("grass", []) + S.get("flowers", [])) & ~B; pave = draw(S.get("pave", [])) & ~green; park = draw(S.get("parking", [])) & ~green & ~B; light = park & ~old[0] & old[1] & (n != "bankowy"); park &= ~light;      # a car park the photo shows as concrete stays pale
        site = draw([shapely.Polygon(SITE)]) if n == "bankowy" else np.zeros_like(B); zone = pave | site
        A = (old[0] & ~zone & ~green) | park; L = (old[3] & ~zone & ~park & ~A) | green; P = (old[1] & ~L & ~A) | (zone & ~green & ~A); pit = draw(S.get("site", [])) & ~B; A &= ~pit; L &= ~pit; P &= ~pit; So = (old[2] & ~A & ~L & ~P) | pit
        for k, m in ((2, A), (1, P), (0, So), (3, L)):
            m = m.astype(np.uint8); sd = np.where(m > 0, cv2.distanceTransform(m, cv2.DIST_L2, 5) * r - r / 2, r / 2 - cv2.distanceTransform(1 - m, cv2.DIST_L2, 5) * r).reshape(i1 - i0, up, j1 - j0, up).mean((1, 3)); e = np.clip(128 + sd * STEPS, 0, 255); q = 6; cut[q:-q, q:-q, k] = e[q:-q, q:-q]
        g[i0:i1, j0:j1] = cut.astype(np.uint8); zp = shapely.union_all(S.get("pave", []) + ([shapely.Polygon(SITE)] if n == "bankowy" else [])).buffer(2.).buffer(-1.)
        inner = lambda P: [p for p in P if p.intersects(zp)]; R = lambda P: [[np.round(np.array(k.coords)[:-1, :2], 2).tolist() for k in (shapely.geometry.polygon.orient(p).exterior, *p.interiors)] for p in P if not p.is_empty]
        # beds touched by a newer mapping than the photo get kerbs and planting; young trees there come from OSM
        out[n] = dict(box=[x0, y0, x1, y1], garden=R(inner(S.get("garden", []))), grass=R(inner(S.get("grass", []))), flowers=R(inner(S.get("flowers", []))), water=R(S.get("water", [])), bays=R(S.get("bay", [])), trees=trees.round(2).tolist(), bench=bench.round(2).tolist(), zone=R(shapely.get_parts(zp)))
        print(n, {k: len(v) for k, v in S.items()}, "trees", len(trees), "asphalt removed m2", round((old[0] & ~A).sum() * r * r), "added", round((A & ~old[0]).sum() * r * r))
    cv2.imencode(".png", g, [cv2.IMWRITE_PNG_COMPRESSION, 4])[1].tofile(str(f)); (D / "squares.json").write_text(json.dumps(out)); np.savez_compressed(D / "core_asphalt.npz", m=g[..., 2], w=w, n=s + size, px=px); print("s", round(time.time() - t0))


if __name__ == "__main__":
    if sys.argv[1:] == ["fetch"]:
        with ThreadPoolExecutor(2) as e: print(list(e.map(fetch, BOX)))
    else: main()
