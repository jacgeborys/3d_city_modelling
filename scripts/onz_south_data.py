"""Extend the Warsaw context south (default to local y -1000): 2025 LiDAR ground for the whole context, orthophoto, strip footprints.
QGIS Python: onz_south_data.py TAG [south]. Writes output/diagnostics/TAG_data.json, TAG_ortho.jpg and
Warsaw_visible_TAG_manifest.json (the visible manifest with edge buildings made whole and strip buildings added).
The old context terrain came from the 4-sheet ONZ LiDAR (25% observed, rest extrapolated); this one uses the 30-sheet city LiDAR.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

QGIS_BIN = Path(sys.executable).parents[2] / "bin"
DLL_DIR = os.add_dll_directory(str(QGIS_BIN))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
from osgeo import gdal, ogr
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter

from onz_context_data import footprint_parts, rectangle
from road_tiles import DB, ROOT

D = ROOT / "output/diagnostics"
W = ROOT / "data/work/auto"


def ground_grid(origin, bounds, step, z0):
    """IDW ground (class 2) of the city LiDAR on the step grid, gaps filled from the nearest observed cell."""
    w, s, e, n = bounds
    x0, y0 = origin
    with tempfile.TemporaryDirectory() as temp:
        tif = Path(temp) / "ground.tif"
        pipeline = [
            {"type": "readers.las", "filename": str(ROOT / "data/raw/lidar_2025_city/*.laz")},
            {"type": "filters.range", "limits": "Classification[2:2]"},
            {"type": "writers.gdal", "filename": str(tif), "resolution": step, "radius": step * 1.7,
             "output_type": "idw", "dimension": "Z", "override_srs": "EPSG:2180",
             "bounds": f"([{x0 + w - step / 2},{x0 + e + step / 2}],[{y0 + s - step / 2},{y0 + n + step / 2}])"},
        ]
        r = subprocess.run([QGIS_BIN / "pdal.exe", "pipeline", "--stdin", "--stream"],
                           input=json.dumps({"pipeline": pipeline}), text=True, capture_output=True)
        if r.returncode:
            raise RuntimeError(r.stderr.strip())
        ras = gdal.Warp("", str(tif), format="MEM", outputBounds=(x0 + w - step / 2, y0 + s - step / 2,
                        x0 + e + step / 2, y0 + n + step / 2), xRes=step, yRes=step, resampleAlg="near")
        z = ras.ReadAsArray()[::-1] - z0          # row 0 = south, like the context manifest
    seen = z > -100
    idx = distance_transform_edt(~seen, return_distances=False, return_indices=True)
    return gaussian_filter(z[tuple(idx)], .7), float(seen.mean())


def photograph(origin, bounds, output):
    w, s, e, n = bounds
    x0, y0 = origin
    # 2025 sheets win; the south-east corner (no sheet on disk) comes from the GUGiK WMS (data/raw/ortho_wms, 0.5 m).
    fills = []
    for p in sorted((ROOT / "data/raw/ortho_wms").glob("*_050.jpg")):
        tif = p.with_suffix(".tif")
        if not tif.exists():
            gdal.Translate(str(tif), str(p), outputSRS="EPSG:2180", creationOptions=["COMPRESS=JPEG"])
        fills.append(str(tif))
    vrt = gdal.BuildVRT("", fills + sorted(str(p) for p in (ROOT / "data/raw/ortho_2025").glob("*.tif")),
                        options=gdal.BuildVRTOptions(allowProjectionDifference=True))
    gdal.SetCacheMax(256 * 2**20)
    ras = gdal.Translate("", vrt, format="MEM", projWin=(x0 + w, y0 + n, x0 + e, y0 + s),
                         width=2 * (e - w), height=2 * (n - s), resampleAlg="average", bandList=[1, 2, 3])
    rgb = np.moveaxis(ras.ReadAsArray(), 0, -1)
    miss = np.all(rgb == 0, axis=-1)
    if miss.mean() > .01:
        raise ValueError(f"Orthophoto coverage {1 - miss.mean():.2%}")
    Image.fromarray(rgb).save(output, quality=93, subsampling=0)
    return round(100 * (1 - miss.mean()), 2)


def dsm_roof(ring, dsm, prep):
    xs, ys = np.array(ring).T
    gx, gy = np.meshgrid(np.arange(xs.min(), xs.max(), .5), np.arange(ys.min(), ys.max(), .5))
    c = ((gx - prep["x0"]) / prep["res"]).astype(int)
    r = ((prep["y1"] - gy) / prep["res"]).astype(int)
    ok = (c >= 0) & (r >= 0) & (c < dsm.shape[1]) & (r < dsm.shape[0])
    x, y = gx[ok], gy[ok]
    inn = np.zeros(len(x), bool)
    for (ax, ay), (bx, by) in zip(ring, list(ring[1:]) + [ring[0]]):      # even-odd ray casting
        cross = (ay > y) != (by > y)
        inn ^= cross & (x < ax + (y - ay) * (bx - ax) / np.where(by == ay, 1e-9, by - ay))
    vals = dsm[r[ok][inn], c[ok][inn]]
    vals = np.array(vals, float)
    vals = vals[np.isfinite(vals)]
    return float(np.median(vals)) if len(vals) >= 4 else None


def main(tag, south="-1000"):
    gdal.UseExceptions()
    ogr.UseExceptions()
    vis = json.loads((D / "Warsaw_visible_manifest.json").read_text())
    origin, step, core = vis["origin"], vis["step"], vis["core"]
    w, s0, e, n = vis["bounds"]
    s = int(south)
    bounds = [w, s, e, n]
    targets = [D / f"{tag}_data.json", D / f"{tag}_ortho.jpg", D / f"Warsaw_visible_{tag}_manifest.json"]
    if any(t.exists() for t in targets):
        raise FileExistsError("Choose a fresh tag")
    z0 = json.loads((ROOT / "data/work/onz/box.json").read_text())["z0"]

    dtm, seen = ground_grid(origin, bounds, step, z0)
    old = np.array(vis["terrain"])
    X, Y = np.meshgrid(np.arange(w, e + 1, step), np.arange(s, n + 1, step))
    assert dtm.shape == X.shape, (dtm.shape, X.shape)
    # Keep the old blend into the survey core (within 60 m of it); elsewhere the measured ground.
    weight = np.clip((np.maximum(abs(X), abs(Y)) - core) / 60, 0, 1)
    rows = (s0 - s) // step
    blended = dtm.copy()
    blended[rows:] = weight[rows:] * dtm[rows:] + (1 - weight[rows:]) * old
    print(f"ground {dtm.shape} cells, {seen:.1%} observed; old-vs-new terrain median |dz| "
          f"{np.median(abs(old - dtm[rows:])):.2f} m, p95 {np.percentile(abs(old - dtm[rows:]), 95):.2f} m", flush=True)

    coverage = photograph(origin, bounds, targets[1])

    prep = json.loads((W / "prep.json").read_text())["dsm"]
    dsm = np.load(W / "dsm_050.npy", mmap_mode="r")
    known = {b[0]: b for b in vis["buildings"]}
    edge = {b[0] for b in vis["buildings"] if any(abs(p[1] - s0) < .01 for part in b[2] for p in part[0])}
    region = rectangle((origin[0] + w, origin[1] + s, origin[0] + e, origin[1] + n))
    strip = rectangle((origin[0] + w, origin[1] + s, origin[0] + e, origin[1] + s0))
    core_r = rectangle((origin[0] - core, origin[1] - core, origin[0] + core, origin[1] + core))
    src = ogr.Open(str(next(DB.glob("*__OT_BUBD_A.gpkg"))))
    lyr = src.GetLayer()
    lyr.SetSpatialFilter(strip)
    added, whole = [], []
    for f in lyr:
        fid = f.GetFID()
        if f["KATEGORIAISTNIENIA"] == "zniszczony" or (fid in known and fid not in edge):
            continue
        g = f.GetGeometryRef()
        if g is None:
            continue
        if not g.IsValid():
            g = g.MakeValid()
        g = g.Intersection(region).Difference(core_r)
        parts = list(footprint_parts(g, origin))
        if not parts:
            continue
        roof = dsm_roof(max(parts, key=lambda p: len(p[0]))[0], dsm, prep)
        cx, cy = np.mean(parts[0][0], axis=0)
        i, j = int(round((cx - w) / step)), int(round((cy - s) / step))
        ground = blended[min(max(j, 0), len(blended) - 1), min(max(i, 0), blended.shape[1] - 1)]
        row = [fid, max(1, f["LICZBAKONDYGNACJI"] or 1), parts]
        if roof is not None and 2.5 <= roof - ground <= 300:
            row.append(round(roof, 2))
        (whole if fid in known else added).append(row)
    print(f"strip: {len(added)} new footprints, {len(whole)} of {len(edge)} edge buildings made whole, "
          f"{sum(len(b) > 3 for b in added + whole)} with DSM roof levels", flush=True)

    data = dict(origin=origin, bounds=bounds, old_bounds=vis["bounds"], step=step, core=core,
                terrain=blended.round(3).tolist(), photo=targets[1].name, photo_coverage_percent=coverage,
                ground_observed_percent=round(100 * seen, 1), buildings=added + whole,
                edge_ids=sorted(b[0] for b in whole), source_note="GUGiK 2025 LiDAR ground (30 sheets), 2025 orthophoto, BDOT10k footprints, DSM roof medians.")
    targets[0].write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    ext = dict(vis)
    fixed = {b[0]: b for b in whole}
    ext["buildings"] = [fixed.get(b[0], b) for b in vis["buildings"]] + added
    ext["bounds"] = bounds
    ext["terrain"] = data["terrain"]
    ext["photo"] = data["photo"]
    ext["south_extension"] = targets[0].name
    targets[2].write_text(json.dumps(ext, separators=(",", ":")), encoding="utf-8")
    print("wrote", ", ".join(t.name for t in targets), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
