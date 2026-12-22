"""Camera of a scenic photo from hand-picked tower tops (py -3.8) -> data/raw/ref_photos/cameras.json. Pixels are in the 3840 px wide copies."""
import json
from pathlib import Path
import cv2
import numpy as np
from scipy.optimize import least_squares
R = Path(__file__).resolve().parents[1] / "data/raw/ref_photos"
P = {  # name: file, size, GPS local x, y, guess of height and aim, [(u, v, x, y, z, what)]
    "defilad": ("Warsaw_skyline.jpg", (3840, 2304), (938, -299, 90), (400, -250, 80), [(1425, 545, 149, -465, 309, "Varso mast"), (2593, 387, 541, -135, 239, "Palace tip"), (730, 850, 478, -584, 141, "Marriott"), (228, 865, 429, -747, 140, "Oxford"), (3139, 897, 227, 272, 160, "Cosmopolitan"), (2085, 790, 303, -198, 180, "Zlota 44")]),
    "narutowicza": ("Plac_Narutowicza_Warsaw_2023_skyline_aerial.jpg", (3840, 2880), (-1080, -1900, 95), (-400, -500, 60), [(2995, 79, 149, -465, 309, "Varso mast"), (2977, 215, 149, -465, 233, "Varso roof"), (1010, 233, -814, -341, 195, "Unit"), (3082, 288, 541, -135, 239, "Palace tip"), (691, 296, -953, -126, 186, "Spire"), (3597, 389, 478, -584, 141, "Marriott"), (2520, 403, -434, -935, 106, "Atlas")]),
}


def look(C, T):
    f = np.array(T, float) - C; f /= np.linalg.norm(f); r = np.cross(f, (0, 0, 1)); r /= np.linalg.norm(r); return np.stack([r, np.cross(f, r), f])


out = {}
for n, (file, (W, H), C0, T0, pts) in P.items():
    A = np.array([p[:5] for p in pts], float); r0 = cv2.Rodrigues(look(np.array(C0, float), T0))[0].ravel()
    def proj(x, Q): c = (Q - x[3:6]) @ cv2.Rodrigues(x[:3])[0].T; k = 1 + x[7] * (c[:, 0] ** 2 + c[:, 1] ** 2) / c[:, 2] ** 2; return np.c_[W / 2 + x[6] * k * c[:, 0] / c[:, 2], H / 2 + x[6] * k * c[:, 1] / c[:, 2]]
    def res(x): return np.r_[(proj(x, A[:, 2:]) - A[:, :2]).ravel() / 12, (x[3:5] - C0[:2]) / S, (x[5] - C0[2]) / 25, (x[6] - 2620) / 120 if n != 'defilad' else 0., x[7] / .02]
    S = 15 if n == 'defilad' else 80; best = min((least_squares(res, np.r_[r0, C0, f, 0.], x_scale=[.01] * 3 + [10] * 3 + [300, .01], loss="soft_l1") for f in (1800, 2600, 3400)), key=lambda s: s.cost); x = best.x; e = np.hypot(*(proj(x, A[:, 2:]) - A[:, :2]).T)
    print(n, "camera", x[3:6].round(1), "f", round(x[6]), "hfov", round(np.degrees(2 * np.arctan(W / 2 / x[6])), 1), {p[5]: int(d) for p, d in zip(pts, e)}); out[n] = dict(file=file, size=[W, H], C=x[3:6].tolist(), R=cv2.Rodrigues(x[:3])[0].tolist(), f=float(x[6]), k=float(x[7]), err=float(np.median(e)))
(R / "cameras.json").write_text(json.dumps(out, indent=1))
