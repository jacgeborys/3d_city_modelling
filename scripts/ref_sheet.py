"""Photo above render, same camera: py -3.8 scripts/ref_sheet.py TAG OUT.jpg [shot ...]; also prints brightness and colour spread of both."""
import json, sys
from pathlib import Path
import cv2, numpy as np
R = Path(__file__).resolve().parents[1]; J = json.loads((R / "data/raw/ref_photos/cameras.json").read_text()); rows = []
rd = lambda p: cv2.imdecode(np.fromfile(str(p), np.uint8), 1)
for s in sys.argv[3:] or J:
    b = rd(R / f"output/match/{sys.argv[1]}/{s}.png"); a = cv2.resize(rd(R / "data/raw/ref_photos" / J[s]["file"]), (b.shape[1], b.shape[0]), interpolation=cv2.INTER_AREA); h = b.shape[0]
    for n, i in (("photo", a), ("model", b)): L = cv2.cvtColor(i[int(h * .42):], cv2.COLOR_BGR2LAB).reshape(-1, 3); print(s, n, "L 5/25/50/75/95", np.percentile(L[:, 0], (5, 25, 50, 75, 95)).round(), "a,b median", np.median(L[:, 1:], 0) - 128, "colour spread", np.hypot(*(L[:, 1:] - 128.).T).mean().round(1))
    rows.append(np.vstack([a, b]) if len(sys.argv) == 4 else np.hstack([a, b]))
w = min(r.shape[1] for r in rows); cv2.imencode(".jpg", np.vstack([cv2.resize(r, (w, int(r.shape[0] * w / r.shape[1]))) for r in rows]), [1, 92])[1].tofile(sys.argv[2])
