"""Per-sheet 0.5 m DSM rasters for facade_auto (QGIS Python; uses QGIS pdal.exe).

  "<QGIS python>" scripts/facade_auto_dsm.py data/raw/lidar_2025_city [workers=2]
-> data/work/auto/dsm_<sheet>.tif (max Z of all returns except noise classes 7 and 18). Existing rasters are kept.
Then rerun facade_auto_prep.py to merge them into dsm_050.npy.
"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
W = ROOT/"data/work/auto"
PDAL = r"C:\Program Files\QGIS 3.28.3\bin\pdal.exe"


def one(laz):
    out = W/f"dsm_{laz.stem}.tif"
    if out.exists():
        return f"have {out.name}"
    pipe = {"pipeline": [
        {"type": "readers.las", "filename": str(laz).replace("\\", "/")},
        {"type": "filters.range", "limits": "Classification![7:7],Classification![18:18]"},
        {"type": "writers.gdal", "filename": str(out).replace("\\", "/"), "resolution": .5, "output_type": "max",
         "dimension": "Z", "window_size": 2, "nodata": -9999, "gdalopts": "COMPRESS=DEFLATE", "override_srs": "EPSG:2180"}]}
    r = subprocess.run([PDAL, "pipeline", "--stdin"], input=json.dumps(pipe), capture_output=True, text=True)
    return f"{'ok' if r.returncode == 0 and out.exists() else 'FAILED '+r.stderr[-300:]} {out.name}"


if __name__ == "__main__":
    src = Path(sys.argv[1])
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    with ThreadPoolExecutor(n) as ex:
        for msg in ex.map(one, sorted(src.glob("*.laz"))):
            print(msg, flush=True)
