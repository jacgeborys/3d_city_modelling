"""Official GUGiK terrain model (NMT, 1 m, national WCS) for the whole city model square, resampled by the service to 4 m (py -3.8).

  py -3.8 -W ignore scripts/city_dtm.py        -> data/raw/gugik_height/nmt4/E_N.tif (2 km tiles, about 50 MB in all, approved 29 Dec 2026), data/work/city/dtm4.npz (z local, x0, y0, step)
Heights in the service are PL-KRON86-NH; the 2025 LiDAR and all other levels here are PL-EVRF2007-NH: the offset is measured in city_terrain.py, not assumed.
"""
import time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import rasterio
ROOT = Path(__file__).resolve().parents[1]; RAW = ROOT / "data/raw/gugik_height/nmt4"; OX, OY, Z0 = 636409, 487105, 113.961; W, S, N, STEP = OX + 1200 - 7000, OY + 600 - 7000, 7, 4      # model square, 7 x 7 tiles of 2 km
U = "https://mapy.geoportal.gov.pl/wss/service/PZGIK/NMT/GRID1/WCS/DigitalTerrainModelFormatTIFF?SERVICE=WCS&VERSION=2.0.1&REQUEST=GetCoverage&COVERAGEID=DTM_PL-KRON86-NH_TIFF&FORMAT=image/tiff"
PAD = 8                                                                          # metres round every tile: the outer pixels of a resampled answer are empty


def one(a):
    x, y = W + a[0] * 2000, S + a[1] * 2000; p = RAW / f"{x}_{y}.tif"; n = (2000 + 2 * PAD) // STEP
    if not p.exists():
        for k in range(4):
            try:
                b = urllib.request.urlopen(f"{U}&SUBSET=x({x - PAD},{x + 2000 + PAD})&SUBSET=y({y - PAD},{y + 2000 + PAD})&SCALESIZE=x({n}),y({n})", timeout=90).read()
                assert b[:2] in (b"II", b"MM"), b[:200]; p.write_bytes(b); break
            except (OSError, AssertionError) as e: print(a, "try", k + 1, str(e)[:120], flush=True); time.sleep(4 * (k + 1))
    with rasterio.open(p) as r: z = r.read(1)[::-1]; assert z.shape == (n, n), z.shape
    return a, z[PAD // STEP:-(PAD // STEP), PAD // STEP:-(PAD // STEP)]


if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True); t = time.time(); m = 2000 // STEP; Z = np.full((N * m, N * m), np.nan, np.float32)
    with ThreadPoolExecutor(3) as e:
        for (i, j), z in e.map(one, [(i, j) for j in range(N) for i in range(N)]): Z[j * m:(j + 1) * m, i * m:(i + 1) * m] = z
    bad = ~(Z > 40) | (Z > 200); Z[bad] = np.nan; print("DTM", Z.shape, "MB", round(sum(f.stat().st_size for f in RAW.glob("*.tif")) / 1e6, 1), "s", round(time.time() - t), "empty share", round(float(bad.mean()), 4), "m a.s.l.", np.nanpercentile(Z, [0, 5, 50, 95, 100]).round(1), flush=True)
    np.savez_compressed(ROOT / "data/work/city/dtm4.npz", z=Z - Z0, x0=W - OX + STEP / 2, y0=S - OY + STEP / 2, step=STEP)
