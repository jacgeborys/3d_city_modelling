"""Warsaw 2022 oblique photomaps for one landmark area (py -3.8): fetches zoom 20 tiles (9 cm) and cuts views from them.

  py -3.8 scripts/oblique_area.py fetch stadium|oldtown      three requests at a time, skips what is there -> data/raw/ukosne_tiles/AREA/{N,E,S,W}/x_y.jpg
view(area, k, x, y, z, w, h, res): as city_photo.view: picture looking towards k, centred on local x, y, z (metres). A point rises S metres on the photo per metre of height.
"""
import math, sys, time
import urllib.request as U
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2
import numpy as np
from pyproj import Transformer
ROOT = Path(__file__).resolve().parents[1]; RAW = ROOT / "data/raw/ukosne_tiles"; Z = 20; S = 1.05; OX, OY = 636409., 487105.
AREAS = {"stadium": (2920, 520, 3540, 1160), "oldtown": (720, 1340, 1340, 2110),
         "blue": (170, 1140, 360, 1340), "intraco": (-260, 2300, 40, 2500), "unii": (1450, -2350, 1650, -2150), "babka": (-1120, 2250, -920, 2450), "ochota": (-3000, -820, -2740, -600), "powazkowska": (-430, 2520, -230, 2760), "metropol": (560, 200, 720, 360), "hoza": (1190, -1940, 1390, -1740), "smolna": (930, -460, 1130, -160),
         "brown": (190, 1470, 340, 1620), "gus": (590, -1960, 830, -1540), "northgate": (-150, 2310, 50, 2530), "arkady": (1080, 1610, 1290, 1860), "wtt": (-1160, 130, -980, 420),
         "river": (1080, 300, 1900, 1700, "ES")}      # local box, room for the lean of the picture included
D = {"N": (0, 1), "E": (1, 0), "S": (0, -1), "W": (-1, 0)}; _g = Transformer.from_crs(2180, 3857, always_xy=True).transform; HALF = 20037508.342789244


def px(x, y): a, b = _g(np.asarray(x, float) + OX, np.asarray(y, float) + OY); k = 256 * 2 ** Z / (2 * HALF); return (a + HALF) * k, (HALF - b) * k


def fetch(area):
    x0, y0, x1, y1 = AREAS[area][:4]; dirs = (*AREAS[area], "NESW")[4]; X, Y = px([x0, x1, x0, x1], [y0, y0, y1, y1]); I = range(int(X.min() // 256), int(X.max() // 256) + 1); J = range(int(Y.min() // 256), int(Y.max() // 256) + 1); t = time.time()
    jobs = [(k, i, j) for k in dirs for i in I for j in J if not (RAW / area / k / f"{i}_{j}.jpg").exists()]; [(RAW / area / k).mkdir(parents=True, exist_ok=True) for k in D]; print(area, len(jobs), "tiles to fetch", flush=True)
    def one(a):
        k, i, j = a
        for n in range(3):
            try: b = U.urlopen(U.Request(f"https://ukosne.um.warszawa.pl/Data/u2022_pop/{k}_wymaskowane/{Z}/{i}/{j}.jpg", headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read(); (RAW / area / k / f"{i}_{j}.jpg").write_bytes(b); return len(b)
            except U.HTTPError as e:
                if e.code == 404: return 0
                time.sleep(3 * (n + 1))
            except OSError: time.sleep(3 * (n + 1))
        return -1
    U.HTTPError = __import__("urllib.error").error.HTTPError
    with ThreadPoolExecutor(3) as e: r = np.array(list(e.map(one, jobs)))
    print(area, "ok", int((r > 0).sum()), "missing", int((r == 0).sum()), "failed", int((r < 0).sum()), round(r.clip(0).sum() / 1e6, 1), "MB", round(time.time() - t), "s", flush=True)


def view(area, k, x, y, z, w, h, res):
    d = np.array(D[k], float); r = np.array([d[1], -d[0]]); c = np.array([x, y]) + d * S * z; W, H = round(w / res), round(h / res); u, v = np.meshgrid((np.arange(W) + .5) * res - w / 2, h / 2 - (np.arange(H) + .5) * res); q = c + u[..., None] * r + v[..., None] * d; X, Y = px(q[..., 0], q[..., 1])
    x0, y0, x1, y1 = (int(a // 256) for a in (X.min(), Y.min(), X.max(), Y.max())); m = np.zeros(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256, 3), np.uint8)
    for i in range(x0, x1 + 1):
        for j in range(y0, y1 + 1):
            f = RAW / area / k / f"{i}_{j}.jpg"
            if f.exists():
                t = cv2.imdecode(np.fromfile(str(f), np.uint8), 1)
                if t is not None: m[(j - y0) * 256:(j - y0 + 1) * 256, (i - x0) * 256:(i - x0 + 1) * 256] = t if t.shape[0] == 256 else cv2.resize(t, (256, 256))
    f = res / .0915; m = cv2.GaussianBlur(m, (0, 0), f * .4) if f > 1.4 else m
    return cv2.remap(m, (X - x0 * 256).astype(np.float32), (Y - y0 * 256).astype(np.float32), cv2.INTER_LINEAR)


if __name__ == "__main__" and sys.argv[1] == "fetch":
    for a in sys.argv[2:]: fetch(a)
