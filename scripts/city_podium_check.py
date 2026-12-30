"""Missing podiums (py -3.8 -W ignore): round every building part above 45 m, cells where the 2025 laser surface stands 4 to 45 m above ground but the model is over 3.5 m lower.

  needs data/work/city/shape.npz (city_aerials.py --shapecheck --real2 --shots defilad) -> prints the gaps by size; output/diagnostics/city_podiums.csv
Heights are above ground; "empty" is the share of cells where the model has no surface at all. Trees are left out with the crown map of the tree project; only cells inside a mapped building count.
"""
import csv
import numpy as np
from rasterio import features, transform
from scipy import ndimage as N
from city_bridges_data import surface, nmt, ROOT, D
from city_shape_check import STEP, X0, X1, Y0, Y1, canopy
import city_street_data as S

m = np.load(D / "shape.npz")["z"]; ny, nx = m.shape; X, Y = np.meshgrid(X0 + STEP * (np.arange(nx) + .5), Y0 + STEP * (np.arange(ny) + .5)); g = nmt(X, Y)
h = np.nan_to_num(surface(X.ravel(), Y.ravel()).reshape(X.shape)); model = np.maximum(m - g, -1.); T = transform.from_origin(X0, Y0, STEP, -STEP)
B = [(p, a) for p, a in S.osm((X0, Y0, X1, Y1)) if p.get("building") and a.geom_type in ("Polygon", "MultiPolygon") and a.area > 60]; ids = features.rasterize([(a, i + 1) for i, (p, a) in enumerate(B)], m.shape, transform=transform.Affine(STEP, 0, X0, 0, STEP, Y0), dtype="int32")
lab, n = N.label(N.binary_opening(h > 45, iterations=1)); near = N.distance_transform_edt(lab == 0, return_indices=True); own = lab[tuple(near[1])]; close = near[0] * STEP < 60
gap = close & (h > 4) & (h < 45) & (h - model > 3.5) & (ids > 0) & ~canopy(X, Y); R = []; print("towers", n, "gap cells", int(gap.sum()))
for j in np.unique(ids[gap]):                                                    # one line per building
    c = gap & (ids == j); a = int(c.sum() * STEP ** 2)
    if a < 80: continue
    p = B[j - 1][0]; name = p.get("name") or (p.get("addr:street", "?") + " " + p.get("addr:housenumber", "")); empty = float(np.mean(m[c] < -50)); R.append((round(a * float(np.mean((h - model)[c]))), a, round(a / (ids == j).sum() / STEP ** 2, 2), round(float(np.median(h[c]))), round(float(np.median(model[c]))), round(empty, 1), round(float(X[c].mean())), round(float(Y[c].mean())), name))
R.sort(reverse=True); w = csv.writer(open(ROOT / "output/diagnostics/city_podiums.csv", "w", newline="", encoding="utf8")); w.writerow("missing_m3 area_m2 share laser_m model_m empty x y building".split()); w.writerows(R); print("buildings", len(R))
for r in R[:45]: print(*r)
