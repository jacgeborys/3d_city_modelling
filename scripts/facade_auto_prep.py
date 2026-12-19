"""Shared state for facade_auto.py (QGIS Python, run once).
Merges the 0.5 m LiDAR DSM tiles (data/work/auto/dsm_*.tif, PDAL max of all non-noise returns) into one
local grid, and fits local EPSG:2180 metres -> WebMercator (z21 oblique tile grid) as a quadratic.
Writes data/work/auto/dsm_050.npy and data/work/auto/prep.json.
"""
import os
import json
from pathlib import Path
os.add_dll_directory(r"C:\Program Files\QGIS 3.28.3\bin")
from osgeo import gdal, osr
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
W = ROOT/"data/work/auto"
OX, OY = 636409, 487105


def merge():
    tiles = sorted(W.glob("dsm_83230_*.tif"))
    boxes = []
    for t in tiles:
        ds = gdal.Open(str(t))
        x0, dx, _, y1, _, dy = ds.GetGeoTransform()
        boxes.append((x0, y1, ds.RasterXSize, ds.RasterYSize))
    X0 = min(b[0] for b in boxes); Y1 = max(b[1] for b in boxes)
    X1 = max(b[0]+b[2]*.5 for b in boxes); Y0 = min(b[1]-b[3]*.5 for b in boxes)
    nx, ny = int(round((X1-X0)/.5)), int(round((Y1-Y0)/.5))
    grid = np.full((ny, nx), -9999, np.float32)
    for t, (x0, y1, w, h) in zip(tiles, boxes):
        a = gdal.Open(str(t)).ReadAsArray().astype(np.float32)
        c, r = int(round((x0-X0)/.5)), int(round((Y1-y1)/.5))
        view = grid[r:r+h, c:c+w]
        np.maximum(view, a[:view.shape[0], :view.shape[1]], out=view)
    grid[grid < -1000] = np.nan
    grid -= 113.96136474609375
    np.save(W/"dsm_050.npy", grid)
    return dict(x0=X0-OX, y1=Y1-OY, res=.5, shape=list(grid.shape))


def mercator():
    src, dst = osr.SpatialReference(), osr.SpatialReference()
    src.ImportFromEPSG(2180); dst.ImportFromEPSG(3857)
    for s in (src, dst):
        s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    tr = osr.CoordinateTransformation(src, dst)
    xs, ys = np.meshgrid(np.linspace(-1900, 2000, 40), np.linspace(-1400, 1900, 34))   # whole visible city
    xs, ys = xs.ravel(), ys.ravel()
    uv = np.array([tr.TransformPoint(OX+x, OY+y)[:2] for x, y in zip(xs, ys)])
    A = np.column_stack((np.ones_like(xs), xs, ys, xs*xs, xs*ys, ys*ys))
    cu = np.linalg.lstsq(A, uv[:, 0], rcond=None)[0]
    cv = np.linalg.lstsq(A, uv[:, 1], rcond=None)[0]
    err = np.abs(np.column_stack((A@cu, A@cv))-uv).max()
    assert err < .005, err
    return dict(u=cu.tolist(), v=cv.tolist(), max_error_m=float(err))


if __name__ == "__main__":
    out = dict(dsm=merge(), merc=mercator())
    (W/"prep.json").write_text(json.dumps(out, indent=1))
    print(out["dsm"], "merc max error %.4f m" % out["merc"]["max_error_m"])
