"""Fifth batch, by hand (Blender, in memory; used by city_aerials.py --real2 after city_zones.apply()).

build()  Atrium 2 (Pereca 1, fid 65288) as one pattern from the first office floor to the cornice, and the lower parts of SKYSAWA (66, 40.5, 20.5, 16 and 13 m) around the tower of onz_landmarks.py
Measured: outlines and levels (LiDAR 2025, OSM parts), number of storeys and window columns (obliques 2022). Inferred: bay phase, panel relief, ground floors, plant shapes.
Atrium 2 was split at 44 and 57 m by the automatic zones of note 36, which took shade for another facade; the zone model is removed here.
"""
import math
import bpy
import numpy as np
import city_towers2 as B
from city_street import drop_faces
L, Wall, Tower, edges = B.L, B.Wall, B.Tower, B.edges
L["FIN"].update(whitepan=((.62, .635, .64), .55, 0), slot=((.10, .115, .13), .6, .2), screen=((.40, .43, .455), .45, .4), skyfin=((.060, .068, .070), .4, .5), skyband=((.150, .160, .165), .5, .4), paleslab=((.52, .50, .46), .8, 0), blackdeck=((.13, .13, .135), .9, 0)); L["GLASS"].update(skygreen=(.042, .080, .070), petrol4=(.10, .19, .20))


def inside(P, q):
    P = np.asarray(P, float); a, b = P, np.roll(P, -1, 0); x, y = q[:, 0][:, None], q[:, 1][:, None]; return ((((a[:, 1] > y) != (b[:, 1] > y)) & (x < (b[:, 0] - a[:, 0]) * (y - a[:, 1]) / (b[:, 1] - a[:, 1] + 1e-12) + a[:, 0])).sum(1) % 2).astype(bool)


def grow(P, d):
    """Outline moved outwards by d (negative: inwards)."""
    P = np.asarray(P, float); e = np.roll(P, -1, 0) - P; n = np.c_[e[:, 1], -e[:, 0]] / np.hypot(*e.T)[:, None]; m = np.roll(n, 1, 0); return P + d * (n + m) / (1 + (n * m).sum(1))[:, None]


def ground(P):
    import city_shape as H
    P = np.asarray(P, float); return float(np.median(H.height(P[:, 0], P[:, 1])))


def clear(P, top):
    """Generated walls, trims, roofs and laser roofs inside an outline."""
    n = {}
    for k in ("City | walls", "City | trim", "City | detail boxes", "City | roofs", "Real | lidar roofs", "Real | roof edges", "Fix | walls", "Real | roof plant"):
        if k in bpy.data.objects: n[k] = drop_faces(bpy.data.objects[k], lambda c: inside(P, c) & (c[:, 2] < top))
    return n


def atrium2():
    A, B_, C_, D = P = np.array([(-154.6, 48.6), (-102.9, 67.3), (-113.5, 96.8), (-166., 80.9)]); print("TOWERS4 Atrium 2", clear(grow(P, 1.2), 75), flush=True)
    for o in [o for o in bpy.data.objects if o.name.startswith("LM | Zones 65288")]: bpy.data.objects.remove(o)
    s = Tower("Atrium 2", 65); s.bulk = True; g = ground(P); f0, top, rows = 5.2, 53.7, 13; st = (top - f0) / rows; W = edges(P)
    for k, w in enumerate(W):
        s.curtain(w, g - .5, g + f0, 5.6, 1.9, "coal", mull=("graph", .08, .1), ledge=None, sill=0, lit=.5); x = np.linspace(.6, w.w - .6, max(2, round(w.w / 6.6) + 1)); s.post("whitepan", w, x, g - .5, np.full(len(x), g + f0), .75, 0., .45); s.rail("whitepan", w, np.array([0.]), np.array([w.w]), g + f0 - .5, g + f0 + .35, -.3, .5)
        u = lambda a, b: Wall([w.at(a, 0, .22)[..., :2].ravel()[:2], w.at(b, 0, .22)[..., :2].ravel()[:2]])
        if k in (0, 2):                                                         # long sides: white grid, the western 8 m glazed between thin bars
            a, b = (0., 8.2) if k == 0 else (w.w - 8.2, w.w); c, d = (8.2, w.w) if k == 0 else (0., w.w - 8.2)
            s.curtain(u(a, b), g + f0, g + top, st, 1.37, "petrol4", mull=("whitepan", .09, .16), ledge=("whitepan", 1.0, .26), sill=0, lit=.3); s.curtain(u(c, d), g + f0, g + top, st, 1.4, "petrol4", mull=("whitepan", .52, .26), ledge=("whitepan", 1.0, .27), sill=0, lit=.3)
        else:                                                                   # short sides: ribbed panels and three columns of windows
            q = w.w / 31.; cut = np.array([0, 6.6, 10.6, 14.2, 18.2, 21.8, 25.8, 31.]) * q; z = g + f0 + st * np.arange(rows)
            for i, (a, b) in enumerate(zip(cut[:-1], cut[1:])):
                v = u(a, b)
                if i % 2: s.curtain(v, g + f0, g + top, st, 1.33, "coal", mull=("graph", .07, .12), ledge=("whitepan", .55, .30), sill=0, lit=.2)
                else:
                    s.blank("whitepan", v, g + f0, g + top, 999., .2); x = np.arange(.55, v.w - .35, .62); X, Z = [m.ravel() for m in np.meshgrid(x, z)]; s.pane("slot", v, X, X + .24, Z + .75, Z + .75, Z + st - .25, Z + st - .25, .215)
                    [s.pane("slot", v, np.array([.02]), np.array([v.w - .02]), *[np.array([h + .28])] * 2, *[np.array([h + .36])] * 2, .213) for h in z]
        s.rail("whitepan", w, np.array([-.2]), np.array([w.w + .2]), g + top - .2, g + 55.6, -.6, .5)
        s.edge("whitepan", w, .0, g + f0, g + 55.4, .9, 60.)
    s.cap("deck", P, g + 55.2); Q = grow(P, -2.7)
    for w in edges(Q): s.louvres(w, g + 55.2, g + 61.6, "screen", 1.15, .3, 1); s.rail("screen", w, np.array([0.]), np.array([w.w]), g + 56.2, g + 60.2, -.1, .02)
    s.cap("deck", grow(Q, -.1), g + 59.9); u = (B_ - A) / np.hypot(*(B_ - A)); n = np.array([-u[1], u[0]]); yaw = math.atan2(u[1], u[0]); c = P.mean(0); r = np.random.default_rng(3)
    for a, b, lx, ly, h, k in ((-6, -8.6, 22, 2.6, 2.4, "plant"), (13, -7.6, 12, 2.6, 2.3, "plant"), (-17, 3, 8, 5, 2.2, "alu"), (-5, 3.4, 10, 4, 1.8, "alu"), (8, 4, 9, 5, 2.6, "alu"), (18, 1, 5, 7, 2., "plant"), (0, -2.5, 30, 1.1, 1.2, "alu"), (-20, -5, 4, 4, 2.9, "plant")):
        x, y = c + u * a + n * b; s.box(k, x, y, g + 59.9, g + 59.9 + h, lx, ly, yaw, tone=[*[r.uniform(.8, 1.15)] * 3, 1])
        for t in np.arange(-lx / 2 + .9, lx / 2 - .6, 1.5) if k == "plant" else []: s.box("graph", x + u[0] * t, y + u[1] * t, g + 59.9 + h, g + 60.1 + h, 1., min(ly - .6, 1.6), yaw)
    return s


SKY = dict(west=([(57.5, 115.2), (71.4, 75.9), (73.2, 73.5), (84.7, 77.6), (87.2, 84.), (87.2, 113.5), (83.6, 124.7)], 0, 20.5), middle=([(87., 68.6), (112.4, 77.7), (133., 85.2), (128.6, 99.2), (98., 88.), (94.3, 92.6), (86.2, 114.8), (64.2, 107.), (74.3, 78.), (84.4, 77.7)], 0, 40.5), upper=([(112.4, 77.7), (133., 85.2), (127.8, 92.6), (133.5, 103.5), (139.5, 108.), (135.5, 110.5), (129., 99.5), (107., 83.3)], 40.5, 66.), strip=([(97.6, 86.8), (131., 99.), (125.8, 104.2), (94.2, 92.6)], 0, 16.),
           north=([(125.8, 104.2), (131., 99.), (150., 112.), (156.2, 118.), (152.4, 124.6), (142.5, 121.5), (122.2, 115.2)], 0, 13.), foot=([(128.2, 92.1), (134.1, 86.3), (163.7, 96.), (162.7, 102.9), (155.4, 117.5), (133.9, 105.8)], 0, 40.35))


def skysawa():
    s = Tower("Skysawa podium", 53); s.bulk = True; g = ground(SKY["west"][0]); n = {}
    for k, (P, a, b) in SKY.items(): n[k] = sum(clear(grow(P, .8), 75).values())
    print("TOWERS4 Skysawa old faces", n, flush=True)
    h = bpy.data.objects.get("SKYSAWA | Survey facade")
    if h: tower = grow(SKY["foot"][0], .9); print("TOWERS4 old lower tower", drop_faces(h, lambda c: (c[:, 2] < 40.2) | (c[:, 2] < 75) & ~inside(tower, c)), flush=True)
    for k, (P, a, b) in SKY.items():
        P = np.array(P); z0, z1 = g + a, g + b; low = 6.4 if a == 0 else 0.
        for w in edges(P):
            if low:                                                             # tall glazed ground floor behind stone piers
                s.curtain(w, z0 - .5, z0 + low, 7., 2.4, "coal", mull=("skyfin", .08, .1), ledge=None, sill=0, lit=.55, blind=0); x = np.linspace(.6, w.w - .6, max(2, round(w.w / 7.4) + 1)); s.post("paleslab", w, x, z0 - .5, np.full(len(x), z0 + low), 1.05, 0., .5) if w.w > 5 else None
            t1 = z1 - (3.4 if k in ("middle", "foot") else 1.2); m = max(1, round((t1 - z0 - low) / 3.62)); s.curtain(w, z0 + low, t1, (t1 - z0 - low) / m, 1.49, "skygreen", mull=("skyfin", .07, .34), ledge=("skyfin", .72, .14), sill=.0, lit=.22, blind=.3)
            if k in ("middle", "foot"): s.louvres(w, t1, z1 + .6, "skyband", .5, .25)                 # grey louvred storey that runs round at 37 to 41 m
            else: s.blank("skyband", w, t1, z1 + .6, 9., .2)
        if k != "foot": s.cap("blackdeck", P, z1)
    u = np.array([.941, .339]); v = np.array([-.339, .941]); yaw = math.atan2(u[1], u[0]); r = np.random.default_rng(8)
    for (x, y), lx, ly, z, h, key in (((79, 95), 11, 22, 40.5, 1.0, "plant"), ((77, 101), 8, 6, 41.5, 1.9, "alu"), ((81, 92), 5, 9, 41.5, 1.6, "alu"), ((84, 82), 9, 3, 40.5, 2.2, "alu"), ((97, 80), 10, 5, 40.5, 1.6, "alu"), ((90, 77), 5, 4, 40.5, 2.6, "plant"), ((117, 84.4), 6, 3, 66, 1.9, "alu"), ((124, 87.6), 5, 3.4, 66, 1.7, "plant"), ((130.6, 97.4), 2.5, 6, 66, 1.5, "alu"), ((70, 116.5), 8, 2.2, 20.5, 1.2, "plant"), ((114, 96), 12, 2, 16, .9, "alu")):
        s.box(key, x, y, g + z, g + z + h, lx, ly, yaw, tone=[*[r.uniform(.8, 1.2)] * 3, 1])
        for t in np.arange(-lx / 2 + .8, lx / 2 - .5, 1.5) if key == "plant" else []: s.box("graph", x + u[0] * t, y + u[1] * t, g + z + h, g + z + h + .2, 1., min(ly - .6, 1.8), yaw)
    for (x, y), lx, ly in (((136, 114), 16, 4.), ((146, 118.5), 8, 3.)): s.box("hedge" if "hedge" in L["FIN"] else "plant", x, y, g + 13, g + 13.35, lx, ly, yaw)      # planted terrace
    return s


def build():
    L["MATS"].update({k[5:]: bpy.data.materials[k] for k in [m.name for m in bpy.data.materials] if k.startswith("LM | ") and "." not in k[-4:]})
    for f in (atrium2, skysawa): f().finish()
