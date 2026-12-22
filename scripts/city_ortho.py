"""Low-resolution GUGiK orthophoto (WMS StandardResolution) for the whole-city model: a wide 2 m sheet and a 0.5 m centre sheet."""
import io, time, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, requests
from PIL import Image, ImageStat
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/raw/ortho_city"
URL = "https://mapy.geoportal.gov.pl/wss/service/PZGIK/ORTO/WMS/StandardResolution"
# name: west, south, east, north (EPSG:2180), metres per pixel, tiles per side
SHEETS = {"wide": (629000, 480000, 645000, 496000, 2.0, 4), "core": (634600, 484600, 640600, 490600, .5, 4)}

def tile(job):
    w, s, e, n, px = job
    for k in range(6):
        try:
            r = requests.get(URL, params=dict(SERVICE="WMS", VERSION="1.3.0", REQUEST="GetMap", LAYERS="Raster", STYLES="",
                CRS="EPSG:2180", BBOX=f"{s},{w},{n},{e}", WIDTH=px, HEIGHT=px, FORMAT="image/jpeg"), timeout=60)
            im = Image.open(io.BytesIO(r.content)).convert("RGB")
            if min(ImageStat.Stat(im).stddev) > 5:      # the server sometimes answers with a blank image
                return im, len(r.content)
        except Exception as x:
            print("retry", type(x).__name__, flush=True)
        time.sleep(2 + 2 * k)
    raise SystemExit(f"no image for {job}")

for name, (w, s, e, n, res, k) in SHEETS.items():
    if (OUT / f"{name}.jpg").exists():
        continue
    t = time.time(); d = (e - w) / k; px = round(d / res)
    jobs = [(w + i * d, n - (j + 1) * d, w + (i + 1) * d, n - j * d, px) for j in range(k) for i in range(k)]
    sheet = Image.new("RGB", (px * k, px * k)); size = 0
    with ThreadPoolExecutor(3) as pool:
        for q, (im, b) in enumerate(pool.map(tile, jobs)):
            sheet.paste(im, ((q % k) * px, (q // k) * px)); size += b
    sheet.save(OUT / f"{name}.jpg", quality=92)
    print(name, sheet.size, f"{size/1e6:.0f} MB {time.time()-t:.0f} s", flush=True)
