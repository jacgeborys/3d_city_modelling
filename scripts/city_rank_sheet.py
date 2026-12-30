"""Our render beside the real aerial photo, from the same side, for the first buildings of output/diagnostics/city_rank.csv that are not hand-made (py -3.8).

  py -3.8 -W ignore scripts/city_rank_sheet.py OUT.jpg FROM TO
"""
import csv, sys
import cv2
import numpy as np
from concurrent.futures import ThreadPoolExecutor
import city_photo as Q
from city_bridges_data import nmt, ROOT
from city_rank import shots


def pick(): R = list(csv.DictReader(open(ROOT / "output/diagnostics/city_rank.csv", encoding="utf8"))); R = [r for r in R if not r["hand"] and float(r["largest"]) >= 1.5 and not (850 < int(r["x"]) < 1420 and 1420 < int(r["y"]) < 2080)]; return sorted(R, key=lambda r: -float(r["seen"]) * (1 + float(r["error"]) / 4))


def pair(a):
    n, r = a; V = shots(); p, aim, lens = V[r["view"]]; p, aim = np.array(p, float), np.array(aim, float); f = aim - p; f /= np.linalg.norm(f); rt = np.cross(f, (0, 0, 1)); rt /= np.linalg.norm(rt); u = np.cross(rt, f); g = float(nmt(np.array([[float(r["x"])]]), np.array([[float(r["y"])]]))[0, 0]); h = float(r["height"]); c = np.array([float(r["x"]), float(r["y"]), g + h / 2]) - p; im = cv2.imread(str(ROOT / f"output/renders/Warsaw_{r['view']}.png")); H, W = im.shape[:2]; d = c @ f; k = W / 2 * lens / 18; x, y = W / 2 + c @ rt / d * k, H / 2 - c @ u / d * k; s = max(float(r["area"]) ** .5 * 1.5, h * 1.35, 30.); w = s / d * k * .62; x0, x1, y0, y1 = [int(v) for v in (max(x - w, 0), min(x + w, W), max(y - w * .75, 0), min(y + w * .75, H))]; A = im[y0:y1, x0:x1]
    side = "NESW"[int(round(np.degrees(np.arctan2(f[0], f[1])) / 90)) % 4]
    try: B = np.asarray(Q.view(side, float(r["x"]), float(r["y"]), g + h / 2, s * 1.25, s * .95, s / 380))
    except Exception: B = np.zeros((285, 380, 3), np.uint8)
    fit = lambda i: cv2.resize(i, (380, 285), interpolation=cv2.INTER_AREA) if i.size else np.zeros((285, 380, 3), np.uint8); o = np.hstack([fit(A), fit(B)]); cv2.putText(o, f"{n} {r['name'][:30]}".encode("ascii", "replace").decode(), (6, 20), 0, .55, (0, 0, 255), 2); return cv2.copyMakeBorder(o, 0, 6, 0, 8, cv2.BORDER_CONSTANT)


if __name__ == "__main__":
    out, i, j = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    with ThreadPoolExecutor(4) as e: T = list(e.map(pair, list(enumerate(pick()))[i:j]))
    while len(T) % 3: T.append(np.zeros_like(T[0]))
    cv2.imwrite(out, np.vstack([np.hstack(T[k:k + 3]) for k in range(0, len(T), 3)]), [1, 84])
