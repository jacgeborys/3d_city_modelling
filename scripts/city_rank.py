"""Which buildings deserve hand modelling: share of the saved aerial views each one fills, times how far the model is from the 2025 laser surface (py -3.8).

  py -3.8 -W ignore scripts/city_rank.py            needs data/work/city/shape.npz (city_aerials.py --shapecheck) and hand.npz (city_rank_hand.py) -> output/diagnostics/city_rank.csv
Seen: rays from every camera of city_aerials.py with a picture in output/renders, over the laser surface on a 3 m grid (6 x 6 km). Error: mean height difference inside the footprint, trees left out. Facades are not judged here.
"""
import ast, csv, re
import numpy as np
from rasterio import features, transform
from city_bridges_data import surface, nmt, ROOT, D
from city_shape_check import STEP, X0, X1, Y0, Y1
import city_street_data as S


def shots():
    s = (ROOT / "scripts/city_aerials.py").read_text(encoding="utf8"); i = s.index("SHOTS = {"); return ast.literal_eval(s[i + 8:re.search(r"^\s*\}|\}\s*$", s[i:], re.M).end() + i].strip())


def main():
    m = np.load(D / "shape.npz")["z"]; ny, nx = m.shape; X, Y = np.meshgrid(X0 + STEP * (np.arange(nx) + .5), Y0 + STEP * (np.arange(ny) + .5)); g = nmt(X, Y); h = surface(X.ravel(), Y.ravel()).reshape(X.shape) + g; h = np.where(np.isfinite(h), h, g)
    B = [(p, a) for p, a in S.osm((X0, Y0, X1, Y1)) if p.get("building") and a.geom_type in ("Polygon", "MultiPolygon") and a.area > 60]; T = transform.from_origin(X0, Y0, STEP, -STEP); ids = features.rasterize([(a, i + 1) for i, (p, a) in enumerate(B)], m.shape, transform=T, dtype="int32"); print("buildings", len(B), "cells", int((ids > 0).sum()), flush=True)
    seen = np.zeros(len(B) + 1); best = np.zeros(len(B) + 1); view = [""] * (len(B) + 1); V = {k: v for k, v in shots().items() if (ROOT / f"output/renders/Warsaw_{k}.png").exists()}; print("views", len(V), flush=True)
    for k, (p, aim, lens) in V.items():
        p, aim = np.array(p, float), np.array(aim, float); f = aim - p; f /= np.linalg.norm(f); r = np.cross(f, (0, 0, 1)); r /= np.linalg.norm(r); u = np.cross(r, f); t = 18 / lens; a, b = np.meshgrid(np.linspace(-t, t, 192), np.linspace(-t, t, 108) * 9 / 16); d = f + a[..., None] * r + b[..., None] * u; d = (d / np.linalg.norm(d, axis=-1)[..., None]).reshape(-1, 3)
        hit = np.zeros(len(d), int); live = np.ones(len(d), bool); s = 4.
        while s < 6000 and live.any():
            q = p + d[live] * s; j, i = ((q[:, 0] - X0) / STEP).astype(int), ((q[:, 1] - Y0) / STEP).astype(int); ok = (j >= 0) & (j < nx) & (i >= 0) & (i < ny); z = np.full(len(q), -1e9); z[ok] = h[i[ok], j[ok]]; c = q[:, 2] < z; w = np.flatnonzero(live); hit[w[c]] = ids[i[c], j[c]]; live[w[c | (d[live][:, 2] * s + p[2] < -60)]] = False; s += max(1.5, s * .004)
        n = np.bincount(hit, minlength=len(seen)) / len(d); seen += n; q = n > best; best[q] = n[q]
        for i in np.flatnonzero(q): view[i] = k
    H = np.load(D / "hand.npz"); c = H["cells"]; c = c[(c[:, 1] >= 0) & (c[:, 1] < nx) & (c[:, 2] >= 0) & (c[:, 2] < ny)]; who = ids[c[:, 2], c[:, 1]]; hand = {}
    for i in np.unique(who[who > 0]):
        n = c[who == i, 0]; k = np.bincount(n); hand[i] = (str(H["names"][k.argmax()]), k.max())
    e = np.abs(m - h); e = np.where(np.isfinite(e) & (m > -90), np.minimum(e, 40), 0); cnt = np.maximum(np.bincount(ids.ravel(), minlength=len(seen)), 1); err = np.bincount(ids.ravel(), e.ravel(), len(seen)) / cnt; top = np.bincount(ids.ravel(), (h - g).ravel(), len(seen)) / cnt; rows = []
    for i, (p, a) in enumerate(B, 1): rows.append(dict(name=p.get("name") or " ".join(filter(None, (p.get("addr:street"), p.get("addr:housenumber")))) or "-", x=round(a.centroid.x), y=round(a.centroid.y), area=round(a.area), height=round(float(top[i])), seen=round(100 * seen[i], 2), largest=round(100 * best[i], 1), view=view[i], error=round(float(err[i]), 1), hand=(hand[i][0] if i in hand and hand[i][1] > max(5, .06 * cnt[i]) else ""), score=round(100 * seen[i] * min(err[i], 15), 1)))
    rows.sort(key=lambda r: -r["score"]); f = ROOT / "output/diagnostics/city_rank.csv"
    with open(f, "w", newline="", encoding="utf8") as o: w = csv.DictWriter(o, rows[0]); w.writeheader(); w.writerows(rows)
    print("written", f, "sum of seen", round(float(seen[1:].sum()), 1))
    old = lambda r: 850 < r["x"] < 1420 and 1420 < r["y"] < 2080                # old town and castle: own modules
    for title, sel in (("hand-made, still more than 3 m off", [r for r in rows if r["hand"] and r["error"] > 3 and r["largest"] >= 1]), ("automatic, by share of the views", sorted([r for r in rows if not r["hand"] and not old(r) and r["largest"] >= 1.5], key=lambda r: -r["seen"] * (1 + r["error"] / 4))[:45])):
        print("--", title, len(sel)); [print(r["name"][:36], (r["x"], r["y"]), "h", r["height"], "m2", r["area"], "seen", r["seen"], r["view"], r["largest"], "err", r["error"], r["hand"][:22]) for r in sel[:45]]


if __name__ == "__main__": main()
