"""Plac Na Rozdrozu: the square is a slab over the cutting of Trasa Lazienkowska (Blender, part of city_aerials.py --real2).

The height raster of the tree project counts this deck as ground, so city_bridges_data.py found nothing above the cutting. Outline, carriageways, lawns and crossings are digitised from the
2025 orthophoto (0.5 m); level = straight between the measured banks (fix in city_bridges_data.level). Inferred: slab thickness, piers, lane lines, railings.
"""
import bpy
import numpy as np
import city_build as C
NAME = "Plac Na Rozdrozu"; AT = (1884., -1481.)
F = lambda *p: np.array([(1760 + a / 4.776, -1390 - b / 4.776) for a, b in p])      # read off a 240 x 170 m cut of the photo
EDGE = np.array([(1853, -1425), (1853, -1462), (1850.5, -1482), (1848, -1500), (1844, -1515), (1836, -1525), (1826, -1532), (1846, -1536), (1868, -1524), (1886, -1521), (1908, -1512), (1931, -1505), (1928.5, -1494), (1921.5, -1436), (1919, -1425)], float)
ROAD = F((517, 165), (520, 240), (516, 400), (505, 500), (492, 570), (470, 650), (515, 650), (528, 588), (640, 588), (655, 640), (735, 640), (722, 590), (700, 500), (690, 420), (668, 300), (640, 165))
LAWN = [F((578, 195), (590, 215), (605, 300), (620, 400), (622, 425), (608, 415), (590, 350), (578, 260)), F((556, 375), (585, 455), (592, 475), (575, 520), (548, 566), (533, 562), (543, 480)), F((655, 492), (668, 520), (650, 548), (645, 525)), F((492, 180), (498, 180), (494, 400), (474, 566), (465, 566), (485, 400)),
        F((725, 200), (745, 205), (748, 282), (728, 282)), F((728, 315), (762, 315), (780, 430), (776, 440), (745, 436)), F((750, 462), (790, 462), (795, 505), (785, 515), (755, 510)), F((688, 205), (700, 205), (702, 262), (690, 265))]
RED = [F((493, 567), (526, 567), (525, 581), (491, 581)), F((553, 572), (590, 574), (588, 588), (551, 586)), F((630, 568), (658, 556), (664, 570), (636, 583)), F((677, 540), (703, 528), (709, 543), (683, 556))]
LINES = [F((530, 165), (533, 300), (526, 430), (512, 555)), F((546, 165), (551, 300), (541, 430), (525, 540)), F((612, 175), (632, 300), (648, 420), (668, 480)), F((626, 170), (650, 300), (669, 420), (688, 520)), F((580, 330), (600, 420), (625, 505), (640, 555)), F((572, 215), (571, 310), (584, 400))]


def level(x, y):
    import city_shape as S
    c = next(d for d in S.decks() if d["name"] == NAME)["c"]; a, b = c[0], c[-1]; e = b[:2] - a[:2]; s = np.clip(((np.asarray(x) - a[0]) * e[0] + (np.asarray(y) - a[1]) * e[1]) / (e @ e), -.6, 1.6); return a[2] + (b[2] - a[2]) * s


def build():
    S = C.simple; keys = ["pave", "road", "lawn", "kerb", "red", "paint", "conc", "rail", "pool"]
    M = [S("Rozdroze | paving", (.27, .262, .245), .9), S("Rozdroze | asphalt", (.105, .105, .104), .92), S("Rozdroze | lawn", (.085, .125, .035), .95), S("Rozdroze | kerb", (.42, .41, .39), .85), S("Rozdroze | cycle crossing", (.36, .085, .055), .85), S("Rozdroze | paint", (.62, .62, .59), .7), S("Rozdroze | concrete", (.30, .29, .27), .85), S("Rozdroze | railing", (.17, .20, .22), .5, .4), S("Rozdroze | pool", (.045, .055, .05), .08)]
    V, N, K = [], [], []
    def flat(key, p, z):
        p = np.asarray(p, float); a = (p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]).sum(); p = p if a > 0 else p[::-1]; V.append(np.c_[p, level(p[:, 0], p[:, 1]) + z]); N.append([len(p)]); K.append([keys.index(key)]); return p
    def wall(key, a, b, z0, z1):
        a, b = np.asarray(a, float), np.asarray(b, float); za, zb = level(*a), level(*b); V.append(np.array([[*a, za + z0], [*b, zb + z0], [*b, zb + z1], [*a, za + z1]])); N.append([4]); K.append([keys.index(key)])
    def ring(key, p, z0, z1): [wall(key, p[i], p[(i + 1) % len(p)], z0, z1) for i in range(len(p))]
    def strip(key, a, b, w, z):
        a, b = np.asarray(a, float), np.asarray(b, float); t = (b - a) / max(np.hypot(*(b - a)), 1e-6); n = np.array([-t[1], t[0]]) * w / 2; flat(key, [a - n, b - n, b + n, a + n], z)
    e = flat("pave", EDGE, .16); ring("conc", e, -1.5, .16); flat("conc", EDGE, -1.5)
    flat("road", ROAD, .22)                                                  # drawn a little proud of the paving: kerbs hide the step from above
    for p in LAWN: q = flat("lawn", p, .36); ring("kerb", q, .1, .36)
    for p in RED: flat("red", p, .27)
    for p in RED:                                                            # zebra next to every cycle crossing
        o, a, b = p[3], p[2] - p[3], p[3] - p[0]; L = np.hypot(*a); b = b / np.hypot(*b)
        for s in np.arange(.5, L - .3, 1.): q = o + a / L * s + b * .6; strip("paint", q, q + b * 3.6, .5, .27)
    for l in LINES:
        for a, b in zip(l[:-1], l[1:]):
            L = np.hypot(*(b - a)); [strip("paint", a + (b - a) * s / L, a + (b - a) * min(s + 2., L) / L, .15, .27) for s in np.arange(0, L, 6.)]
    for side in (EDGE[1:7], EDGE[11:14]):                                    # open edges over the cutting: parapet and railing
        for a, b in zip(side[:-1], side[1:]):
            wall("conc", a, b, .16, .45); wall("rail", a, b, 1.1, 1.2); L = np.hypot(*(b - a)); [strip("rail", a + (b - a) * s / L, a + (b - a) * (s + .08) / L, .08, 1.2) or wall("rail", a + (b - a) * s / L, a + (b - a) * (s + .08) / L, .4, 1.2) for s in np.arange(0, L, 1.6)]
    import city_shape as G
    a, b = np.array([1846., -1493.]), np.array([1922., -1460.]); t = (b - a) / np.hypot(*(b - a)); n = np.array([-t[1], t[0]])
    for s in np.linspace(3, np.hypot(*(b - a)) - 3, 7):                      # piers in the middle strip of the expressway
        q = a + t * s; g = float(np.min(G.height(np.array([q[0]]), np.array([q[1]])))); c = [q + t * u * .5 + n * v * 2.2 for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; ring("conc", c, g - 1 - level(*q), -1.45)
    k = np.radians(np.arange(0, 360, 10)); r = np.c_[np.cos(k), np.sin(k)]; f = np.array([1826., -1439.]); g = float(np.max(G.height(f[0] + r[:, 0] * 15, f[1] + r[:, 1] * 15)))      # fountain in the middle of the roundabout
    for key, w, z in (("pave", 21., .12), ("kerb", 14.6, .55), ("pool", 13.4, .60)): p = f + r * w; V.append(np.c_[p, np.full(len(p), g + z)]); N.append([len(p)]); K.append([keys.index(key)])
    v = np.vstack(V); o = C.mesh("Special | Rozdroze", v, np.concatenate(N), mats=M, face_mat=np.concatenate(K)); print("ROZDROZE faces", len(np.concatenate(N)), "deck", round(float(level(1884, -1440)), 1), round(float(level(1884, -1520)), 1), "ground below", G.height(np.array([1884., 1884., 1884., 1870, 1910, 1860, 1905, 1925]), np.array([-1481., -1425, -1520, -1425, -1425, -1532, -1515, -1506])).round(1), flush=True); return o
