"""Terrain of the whole model from the official 1 m NMT (py -3.8; run after city_dtm.py, before city_wz_data.py).

  py -3.8 -W ignore scripts/city_terrain_data.py        -> data/work/city/terrain_v2.npz
dem 20 m nodes as in terrain.npz (kept unchanged), fine 4 m nodes, cells (i, j) of 20 m that need the 4 m nodes. Cell edges beside a coarse cell are straight, so the mesh has no cracks.
The first model interpolated its ground between building base heights: right at the houses, wrong between them (escarpment, embankments, cuttings).
"""
import json, time
from pathlib import Path
import numpy as np
import shapely
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
ROOT = Path(__file__).resolve().parents[1]; D = ROOT / "data/work/city"; K = 5; TOL = .30      # fine nodes per coarse step; metres of error that ask for them

if __name__ == "__main__":
    t0 = time.time(); T = np.load(D / "terrain.npz"); old, st, h, c = T["dem"], float(T["step"]), float(T["half"]), T["centre"]; west, south = c[0] - h, c[1] - h; n = old.shape[0]; m = (n - 1) * K + 1; F = np.load(D / "dtm4.npz"); z = F["z"]; bad = ~np.isfinite(z); print("TERRAIN empty 4 m cells", int(bad.sum()), "of", bad.size); assert bad.mean() < .002
    if bad.any(): z = z[tuple(distance_transform_edt(bad, return_distances=False, return_indices=True))]
    # height system: the service is KRON86, the LiDAR EVRF2007; compare on flat LiDAR ground of the W-Z patch
    W = np.load(D / "wz.npz"); w = gaussian_filter(W["z"], 2); yy, xx = np.nonzero(W["mask"]); flat = np.hypot(*np.gradient(w))[yy, xx] < .03; yy, xx = yy[flat][::7], xx[flat][::7]; X, Y = xx + float(W["x0"]), yy + float(W["y0"]); at = lambda a, x, y: map_coordinates(a, [(y - float(F["y0"])) / 4, (x - float(F["x0"])) / 4], order=1, mode="nearest")
    e = w[yy, xx] - at(z, X, Y); e = e[w[yy, xx] > -36]; off = float(np.median(e)); print("TERRAIN LiDAR minus NMT: median", round(off, 3), "p10/p90", np.percentile(e, [10, 90]).round(2), "points", len(e)); z = z + (off if abs(off) < .4 else .17)
    ax = np.arange(m) * st / K; gx, gy = np.meshgrid(west + ax, south + ax); f = at(gaussian_filter(z, .5), gx, gy).astype(np.float32)
    river = shapely.union_all([shapely.Polygon(q["rings"][0], q["rings"][1:]).buffer(0) for q in json.loads((D / "water.json").read_text())["water"] if shapely.Polygon(q["rings"][0]).area > 2e5]); shapely.prepare(river); wet = shapely.contains_xy(river, gx, gy); surf_ = f.copy()
    print("TERRAIN river surface in the NMT, south to north", [round(float(np.median(f[a:a + 350][wet[a:a + 350]])), 2) for a in range(0, m - 1, 700) if wet[a:a + 350].any()])
    f[wet] = np.minimum(f[wet], -38.) - np.minimum(distance_transform_edt(wet)[wet] * 4, 40) * .05                       # bed below the water sheet
    dem = f[::K, ::K].copy(); i = np.arange(m); a, r = np.minimum(i // K, n - 2), 0; r = (i - a * K) / K; row = dem[:, a] * (1 - r) + dem[:, a + 1] * r; lin = row[a] * (1 - r)[:, None] + row[a + 1] * r[:, None]
    err = np.abs(f - lin); C = np.zeros((n - 1, n - 1), np.float32)
    for q in range(K + 1):
        for p in range(K + 1): C = np.maximum(C, err[q:q + (n - 2) * K + 1:K, p:p + (n - 2) * K + 1:K])
    far = np.maximum(abs(west + (np.arange(n - 1) + .5) * st - 500), 0); d = np.hypot(far[None], abs(south + (np.arange(n - 1) + .5) * st - 300)[:, None]); need = C > TOL * np.clip(d / 2500, 1, 3)
    # straight edges wherever a neighbour stays coarse
    keep = np.zeros((m, m), bool); jj, ii = np.nonzero(need)
    for q in range(K + 1):
        for p in range(K + 1): keep[jj * K + q, ii * K + p] = True
    jj, ii = np.nonzero(~need)
    for q in range(K + 1):
        for p in range(K + 1): keep[jj * K + q, ii * K + p] = False
    fine = np.where(keep, f, lin).astype(np.float32); cells = np.argwhere(need)[:, ::-1]
    g = old - dem; near = np.hypot(gx[::K, ::K] - 500, gy[::K, ::K] - 300) < 3000; dry = ~wet[::K, ::K]; s = g[dry & near]
    print("TERRAIN old minus new within 3 km: median", round(float(np.median(s)), 2), "p5/p95", np.percentile(s, [5, 95]).round(1), "share over 2 m", round(float((abs(s) > 2).mean()), 3), "| fine cells", len(cells), "faces", len(cells) * K * K, "| left error p99 m", round(float(np.percentile(np.abs(fine - f)[~wet], 99)), 2), "| s", round(time.time() - t0))
    wj = json.loads((D / "water.json").read_text()); lv = [(float(gy[a, 0]), float(np.median(surf_[a:a + 350][wet[a:a + 350]])) - .4) for a in range(0, m - 350, 350) if wet[a:a + 350].sum() > 200]; lv = np.array([(y + 350 * st / K / 2, z) for y, z in lv]); lv[:, 1] = gaussian_filter(lv[:, 1], 1., mode="nearest"); pond = []
    for q in wj["water"]:
        if abs(q["z"] - wj["level"]) < .02: continue
        p = shapely.Polygon(q["rings"][0]).buffer(0); x0, y0, x1, y1 = p.bounds; i0, i1, j0, j1 = int((x0 - west) / 4), int((x1 - west) / 4) + 2, int((y0 - south) / 4), int((y1 - south) / 4) + 2; a, b = gx[j0:j1, i0:i1], gy[j0:j1, i0:i1]; k = shapely.contains_xy(p, a, b) if a.size else np.zeros(0, bool); pond.append((q["z"], (float(np.median(surf_[j0:j1, i0:i1][k])) if k.any() else float(at(z, *p.representative_point().coords[0]))) + .05))
    print("TERRAIN river level", lv.round(1).tolist(), "ponds", len(pond), "moved by p5/p95", np.percentile(np.diff(pond, axis=1), [5, 95]).round(1))
    np.savez_compressed(D / "terrain_v2.npz", river=lv, pond=np.array(pond), level=wj["level"], dem=dem.astype(np.float32), step=st, half=h, centre=c, fine=fine, k=K, cells=cells)
