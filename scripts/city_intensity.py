"""Laser reflectivity of the ground from the 2025 LiDAR (py -3.8, QGIS pdal.exe): asphalt is dark in the infrared, concrete and stone are bright, and shadows do not matter.

  py -3.8 -W ignore scripts/city_intensity.py      -> data/work/city/intensity.npy (uint8, 0.5 m, row 0 = north, 0 = no ground point) and intensity.json {x0, y1, step}
"""
import glob, json, os, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import rasterio
ROOT = Path(__file__).resolve().parents[1]; D = ROOT / "data/work/city"; OX, OY = 636409., 487105.; X0, Y1, NX, NY, R = -2050., 1940., 8640, 9480, .5
PDAL = r"C:\Program Files\QGIS 3.28.3\bin\pdal.exe"; TMP = Path(tempfile.mkdtemp())


def one(f):
    o = TMP / (Path(f).stem + ".tif"); j = TMP / (Path(f).stem + ".json")
    j.write_text(json.dumps([dict(type="readers.las", filename=f.replace("\\", "/")), dict(type="filters.range", limits="Classification[2:2]"), dict(type="writers.gdal", filename=o.as_posix(), dimension="Intensity", output_type="mean", resolution=R, radius=.5, gdaldriver="GTiff", data_type="float", nodata=0, override_srs="EPSG:2180")]))
    p = subprocess.run([PDAL, "pipeline", str(j)], capture_output=True, text=True, env={**os.environ, "PATH": str(Path(PDAL).parent) + ";" + os.environ["PATH"]})
    if p.returncode: return Path(f).name, p.stderr[-200:]
    r = rasterio.open(str(o)); a = r.read(1); t = r.transform; r.close(); i, j_ = np.nonzero(a > 0); v = a[i, j_]; x = t.c + (j_ + .5) * t.a - OX; y = t.f + (i + .5) * t.e - OY; o.unlink(); return ((Y1 - y) / R).astype(int), ((x - X0) / R).astype(int), v


if __name__ == "__main__":
    t = time.time(); F = sorted({Path(f).name: f for f in glob.glob(str(ROOT / "data/raw/lidar_2025*/*.laz"))}.values(), key=lambda f: -Path(f).stat().st_size); m = np.zeros((NY, NX), np.float32); bad = []
    with ThreadPoolExecutor(4) as ex:
        for r in ex.map(one, F):
            if len(r) == 2: bad.append(r); continue
            i, j, v = r; ok = (i >= 0) & (j >= 0) & (i < NY) & (j < NX); m[i[ok], j[ok]] = v[ok]
    q = np.percentile(m[m > 0], [1, 25, 50, 75, 99]); print("sheets", len(F), "failed", bad[:2], "cells", int((m > 0).sum()), "1/25/50/75/99 %", q.round()); np.save(D / "intensity.npy", np.where(m > 0, np.clip(m / q[4] * 250, 1, 255), 0).astype(np.uint8)); (D / "intensity.json").write_text(json.dumps(dict(x0=X0, y1=Y1, step=R))); print("s", round(time.time() - t))
