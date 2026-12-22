"""Rectilinear rooftop equipment of the hand-modelled landmarks from the 0.5 m DSM (py -3.8, ~3 s) -> data/work/city/landmark_roofs.json.
Every raised blob on a known deck becomes boxes (split where a single box fits badly), so roofs are measured but never lumpy."""
import json
from pathlib import Path
import cv2
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
# deck polygon and deck height (local metres), same numbers as city_landmarks.py
DECKS = {
    "varso": ([(126, -461), (157, -449), (180, -460), (182, -463), (158, -475.5), (152, -475), (136, -463)], 206.),
    "unit_s": ([(-855, -368.5), (-795.5, -347), (-798, -340.5), (-855.5, -361)], 173.),
    "unit_n": ([(-838, -332), (-804, -320.5), (-800.5, -327.5), (-854, -346.5), (-853.5, -342.5)], 174.),
    "zlota": ([(265.5, -190), (296, -181.5), (308, -218.5), (279, -225.5)], 180.5),
    "inter": ([(313.5, -45), (282.8, -56), (293.4, -86.5), (324, -74.3)], 152.5),
    "marriott": ([(486, -561.5), (453.5, -574), (466, -606.5), (498.5, -595)], 140.),
    "lim": ([(437, -725), (407, -736), (419, -769), (450, -757)], 137.5),
    "atlas": ([(-455, -936), (-446.5, -961), (-424, -958.5), (-411.5, -941.5), (-414.5, -919.5), (-428, -919), (-440, -906.5), (-459, -920)], 102.5),
    "skyliner": ([(-1000, -421), (-985, -457), (-957, -450), (-971, -415)], 149.5),
    "skylight": ([(415.5, -291), (369, -306.5), (369.5, -328.5), (388, -328), (406, -322), (421.5, -311.5)], 97.),
    "novotel": ([(1040, -353), (1059, -407), (1069, -402.5), (1051, -351)], 89.5),
    "mennica": ([(-899, -235), (-888, -272.3), (-843.8, -259.3), (-849, -240.5), (-873.5, -247.5), (-880, -230)], 133.2), "mennica2": ([(-882.5, -221.5), (-876, -244), (-858, -238.5), (-864, -216.5)], 124.),
    "hilton": ([(-832.5, 50), (-822, 12.5), (-805, 17.5), (-814.8, 54.8)], 88.8), "bridge": ([(-1010, -2), (-998, -41), (-977, -34.5), (-981, -14), (-988, 3)], 169.),
    "tow1": ([(-1027.5, -462), (-1023, -491.3), (-1003.3, -488.6), (-1008, -459.3)], 98.4), "tow2": ([(-1020.4, -512.5), (-1015, -542.5), (-995, -538.8), (-999.8, -510)], 98.4),
    "wtt": ([(-1076, 252.5), (-1070, 229), (-1067, 214), (-1058, 216), (-1052, 224), (-1050.5, 236), (-1055, 246), (-1065, 253)], 173.2),
    "spire": ([(-955, -104), (-969, -118), (-971, -134), (-964, -145), (-949, -146), (-936, -130), (-935, -113), (-943, -103)], 175.5)}


def boxes(m, z, deck, x0, y1, depth=0):
    p = np.argwhere(m)[:, ::-1].astype(np.float32)
    if len(p) < 14: return []
    (cx, cy), (w, h), a = cv2.minAreaRect(p); w += 1; h += 1
    if len(p) / (w * h) < .74 and depth < 3 and max(w, h) > 5:
        a_ = np.radians(a if w >= h else a + 90); s = (p - (cx, cy)) @ [np.cos(a_), np.sin(a_)]; out = []
        for side in (s < 0, s >= 0):
            q = np.zeros_like(m); i = p[side].astype(int); q[i[:, 1], i[:, 0]] = 1; out += boxes(q, z, deck, x0, y1, depth + 1)
        return out
    if min(w, h) < 2: return []
    return [[round(float(v), 2) for v in (x0 + (cx + .5) * .5, y1 - (cy + .5) * .5, deck, np.percentile(z[m > 0], 60), w * .5, h * .5, -np.radians(a))]]


def main():
    prep = json.loads((ROOT / "data/work/auto/prep.json").read_text())["dsm"]; dsm = np.load(ROOT / "data/work/auto/dsm_050.npy", mmap_mode="r"); out = {}
    for k, (poly, deck) in DECKS.items():
        P = np.array(poly, float); c0 = int((P[:, 0].min() - prep["x0"]) / .5) - 4; r0 = int((prep["y1"] - P[:, 1].max()) / .5) - 4
        c1 = int((P[:, 0].max() - prep["x0"]) / .5) + 4; r1 = int((prep["y1"] - P[:, 1].min()) / .5) + 4
        z = cv2.medianBlur(np.nan_to_num(np.array(dsm[r0:r1, c0:c1]), nan=0).astype(np.float32), 3); x0, y1 = prep["x0"] + c0 * .5, prep["y1"] - r0 * .5
        m = np.zeros(z.shape, np.uint8); cv2.fillPoly(m, [np.round(np.c_[(P[:, 0] - x0) / .5, (y1 - P[:, 1]) / .5]).astype(np.int32)], 1); m = cv2.erode(m, np.ones((3, 3), np.uint8)); B = []
        for lo, hi in ((1.1, 2.6), (2.6, 5.5), (5.5, 14)):
            n, l = cv2.connectedComponents(((z > deck + lo) & (z <= deck + hi) & (m > 0)).astype(np.uint8), connectivity=4)
            for i in range(1, n): B += boxes((l == i).astype(np.uint8), z, deck, x0, y1)
        out[k] = B; print(k, "boxes", len(B), "top", round(max([b[3] for b in B] or [0]), 1))
    # rim of the two slanted crowns, 1.5 m inside the wall line
    for k, a, b in (("skyliner W", (-1009.7, -407), (-985, -459.5)), ("skyliner S", (-985, -459.5), (-954, -451)), ("skyliner E", (-954, -451), (-980.2, -398)), ("skyliner N", (-980.2, -398), (-1009.7, -407)), ("zlota E", (309, -219.5), (298, -181))):
        a, b = np.array(a), np.array(b); t = (b - a) / np.hypot(*(b - a)); n = np.array([-t[1], t[0]]); r = []
        for u in np.linspace(.04, .96, 9):
            q = [a + (b - a) * u + n * s for s in (0, .5, 1, 1.5, 2, 3)]; r.append(round(float(max(np.nan_to_num(dsm[int((prep["y1"] - y) / .5), int((x - prep["x0"]) / .5)]) for x, y in q))))
        print("rim", k, r)
    (ROOT / "data/work/city/landmark_roofs.json").write_text(json.dumps(out))


main()
