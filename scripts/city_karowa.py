"""Wiadukt Markiewicza (spiral viaduct of Karowa street) and Karowa 31 / 31A beside it, by hand (Blender, in memory; city_aerials.py --real2 after city_towers5).

Measured: edges of the deck (OSM), deck level -16 and street below -22 (LiDAR), position of the three openings, balustrade, piers, colours (obliques), footprints and roof heights.
Inferred: size of the figures on the piers, relief of the walls, window sizes. Roofs come from city_karowa_data.py.
"""
import math
import bpy
import numpy as np
import city_build as C
from city_build import D
from city_street import Kit, drop_faces, simple
from city_towers4 import grow, inside
import city_towers5 as T5
L, Tower, edges = T5.L, T5.Tower, T5.edges
L["FIN"].update(kcream=((.50, .46, .36), .85, 0), kwhite=((.56, .56, .54), .85, 0), kfin=((.36, .38, .40), .5, .3), kdark=((.06, .065, .07), .5, .2))
OUT = np.array([(1408.9, 1037.0), (1412.3, 1037.5), (1416.6, 1038.5), (1420.4, 1039.8), (1422.9, 1040.8), (1425.6, 1042.0), (1429.6, 1044.2), (1433.0, 1046.5), (1437.9, 1050.8), (1439.8, 1052.9), (1442.3, 1056.2), (1444.7, 1059.7), (1447.0, 1063.2), (1448.9, 1066.7), (1450.6, 1071.7)])
INN = np.array([(1399.8, 1060.6), (1402.6, 1058.5), (1406.0, 1057.5), (1409.2, 1058.0), (1411.8, 1059.0), (1414.3, 1059.9), (1418.6, 1062.3), (1423.3, 1065.8), (1425.3, 1068.3), (1427.4, 1071.2), (1429.0, 1074.2), (1430.3, 1078.0), (1430.5, 1080.5), (1430.4, 1083.4)])
TOP, LOW, SPRING, CROWN = -15.75, -23.2, -20.2, -17.1
OPEN = ((9.3, 19.7, 11., 20.6), (23.2, 32.8, 21.6, 25.8), (36.1, 46.5, 27., 36.6))      # stations of the openings on the outer and the inner edge; the middle one is the glazed bay


class Edge:
    """Smooth curve through the corners of one side of the deck, by its length."""
    def __init__(s, P):
        q = P.copy()
        for _ in range(3): q = np.vstack([q[:1], np.stack([.75 * q[:-1] + .25 * q[1:], .25 * q[:-1] + .75 * q[1:]], 1).reshape(-1, 2), q[-1:]])
        s.q, s.s = q, np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]; s.n = s.s[-1]
    def at(s, u, off=0.):
        """Points at stations u, moved by off to the right of the direction (outwards on the outer side)."""
        u = np.asarray(u, float); p = np.stack([np.interp(u, s.s, s.q[:, i]) for i in (0, 1)], -1); a, b = [np.stack([np.interp(np.clip(u + d, 0, s.n), s.s, s.q[:, i]) for i in (0, 1)], -1) for d in (-.5, .5)]; t = (b - a) / np.linalg.norm(b - a, axis=-1)[..., None]; return p + np.stack([t[..., 1], -t[..., 0]], -1) * np.asarray(off)[..., None], np.arctan2(t[..., 1], t[..., 0])


def strip(K, m, A, za, B, zb, smooth=False):
    """Quads between two lines of points with heights."""
    A, B = np.c_[A, np.broadcast_to(za, len(A))], np.c_[B, np.broadcast_to(zb, len(B))]; n = len(A); i = np.arange(n - 1); K.add(np.vstack([A, B]), np.stack([i, i + 1, i + 1 + n, i + n], 1), m, smooth)


def soffit(u, a, b):
    """Segmental arch between stations a and b."""
    r = (np.asarray(u) - (a + b) / 2) / ((b - a) / 2); h = CROWN - SPRING; w = (b - a) / 2; R = (w * w + h * h) / (2 * h); return CROWN - R + np.sqrt(np.maximum(R * R - (r * w) ** 2, 0))


def lamp(K, x, y, z, yaw, arms=2):
    K.tube([(x, y, z), (x, y, z + .5), (x, y, z + 3.9)], (.11, .08, .05), "iron"); c, s = math.cos(yaw), math.sin(yaw)
    for k in ((-1, 1) if arms == 2 else (0,)): K.tube([(x, y, z + 3.4), (x + c * .4 * k, y + s * .4 * k, z + 3.75), (x + c * .75 * k, y + s * .75 * k, z + 3.55)], .025, "iron", 6); K.tube([(x + c * .75 * k, y + s * .75 * k, z + 3.1), (x + c * .75 * k, y + s * .75 * k, z + 3.5)], (.12, .19), "lampglass", 8)


def figure(K, x, y, z, yaw, h=1.9):
    """Draped figure, as a silhouette."""
    K.loft([(0, 0, 0, .34, .30), (0, 0, h * .3, .27, .24), (.03, 0, h * .55, .24, .19), (.05, 0, h * .78, .29, .17), (.05, 0, h * .85, .09, .09), (.06, 0, h * .92, .115, .12), (.06, 0, h, .05, .05)], "stone", 10, (x, y, z), yaw)


def viaduct():
    K = Kit(); O, I = Edge(OUT), Edge(INN); f = np.linspace(0, 1, 90); a, b = O.at(f * O.n)[0], I.at(f * I.n)[0]; X = lambda t: a + (b - a) * t
    for t0, t1, m, z in ((0, .2, "slab", .14), (.2, .74, "sett", 0.), (.74, 1, "slab", .14)): strip(K, m, X(t0), TOP + z, X(t1), TOP + z)
    for t in (.2, .74): strip(K, "slab", X(t), TOP - .02, X(t), TOP + .14); strip(K, "slab", X(t), TOP + .14, X(t), TOP - .02)
    strip(K, "line", X(.465), TOP + .012, X(.471), TOP + .012)
    for E, side, k in ((O, 1, 0), (I, -1, 2)):                                  # both faces: wall over the openings, cornice, balustrade
        cut = sorted({0., E.n, *np.arange(0, E.n, .5), *[v for w in OPEN for v in (w[k], w[k] + .001, w[k + 1] - .001, w[k + 1])]}); u = np.array([c for c in cut if c <= E.n]); low = np.full(len(u), LOW); c = (u[:-1] + u[1:]) / 2
        for w in OPEN[::2] if k else OPEN: q = (u > w[k]) & (u < w[k + 1]); low[q] = soffit(u[q], w[k], w[k + 1])
        P, _ = E.at(u); strip(K, "stone", *((P, low, P, TOP) if side > 0 else (P, TOP, P, low)))
        for z0, z1, d in ((-.55, -.35, .16), (-.12, .22, .22), (.92, 1.10, .13)):      # string course, cornice, top rail: bars standing out from the face
            A, B_ = E.at(u, side * d)[0], E.at(u, -side * .28)[0]; A, B_ = (A, B_) if side > 0 else (B_, A); strip(K, "stone", A, TOP + z0, A, TOP + z1); strip(K, "stone", A, TOP + z1, B_, TOP + z1); strip(K, "stone", B_, TOP + z1, B_, TOP + z0); strip(K, "stone", B_, TOP + z0, A, TOP + z0)
        v = np.arange(.3, E.n - .2, .34); P, y = E.at(v, -side * .07); [K.box((*p, TOP + .2), (.13, .15, .74), "stone", q) for p, q in zip(P, y)]
        v = np.arange(1., E.n, 2.6); P, y = E.at(v, -side * .06); [K.box((*p, TOP + .1), (.42, .42, 1.1), "stone", q) for p, q in zip(P, y)]
        for w in OPEN[::2] if k else OPEN:                                      # arch ring standing out
            q = np.linspace(w[k], w[k + 1], 30); z = soffit(q, w[k], w[k + 1]); A, B_ = E.at(q, side * .14)[0], E.at(q)[0]; r = ((A, z, A, z + .5) if side > 0 else (A, z + .5, A, z)); strip(K, "stone", *r); strip(K, "stone", *((A, z + .5, B_, z + .5) if side > 0 else (B_, z + .5, A, z + .5))); strip(K, "stone", *((B_, z, A, z) if side > 0 else (A, z, B_, z)))
        piers = [(OPEN[0][k + 1] + OPEN[1][k]) / 2, (OPEN[1][k + 1] + OPEN[2][k]) / 2, OPEN[0][k] - 1.3, OPEN[2][k + 1] + 1.3] if not k else [(OPEN[0][3] + OPEN[2][2]) / 2, OPEN[0][2] - 1., OPEN[2][3] + 1.]
        for i, c in enumerate(piers):
            p, y = E.at(c, side * .45); p, y = p, float(y); big = i < (1 if k else 2); w = 2.5 if big else 1.8
            K.box((*p, LOW), (w, 1.5, TOP - LOW + .25), "stone", y); K.box((*p, LOW), (w + .5, 2., 2.6), "stone", y); K.box((*p, TOP - .9), (w + .3, 1.8, .3), "stone", y); K.box((*p, TOP + .2), (1.3 if big else 1., 1.1, 1.5), "stone", y); K.box((*p, TOP + 1.7), (1.5 if big else 1.2, 1.3, .16), "stone", y)
            if big and not k:
                for s in (-.33, .33): figure(K, p[0] + math.cos(y) * s, p[1] + math.sin(y) * s, TOP + 1.86, y - math.pi / 2)
            else: lamp(K, *p, TOP + 1.86, y)
    for w in OPEN[::2]:                                                         # vaults from edge to edge
        q = np.linspace(0, 1, 32); o, i = O.at(w[0] + (w[1] - w[0]) * q)[0], I.at(w[2] + (w[3] - w[2]) * q)[0]; strip(K, "vault", i, soffit(w[2] + (w[3] - w[2]) * q, w[2], w[3]), o, soffit(w[0] + (w[1] - w[0]) * q, w[0], w[1]), True)
        for e, flip in ((0, 0), (1, 1)): A, B_ = np.array([o[-e], i[-e]]), np.array([o[-e], i[-e]]); strip(K, "vault", *((A, LOW, B_, SPRING + .02) if not flip else (A, SPRING + .02, B_, LOW)))
    w = OPEN[1]; q = np.linspace(w[0], w[1], 24); A = O.at(q, -.7)[0]; z = soffit(q, w[0], w[1]); strip(K, "bayglass", A, LOW, A, z)      # glazed bay with its door
    for c in np.linspace(w[0] + .1, w[1] - .1, 9): p, y = O.at(c, -.62); h = float(soffit(c, w[0], w[1])); K.box((*p, LOW), (.09, .12, h - LOW), "bronze", float(y))
    p, y = O.at((w[0] + w[1]) / 2, -.5); K.box((*p, LOW), (2.4, .5, 3.9), "bronze", float(y)); p, y = O.at(q, -.62); [K.box((*r, -19.6), (.45, .1, .1), "bronze", t) for r, t in zip(p, y)]
    for t, v in ((.17, (.12, .32, .5, .7, .9)), (.77, (.25, .6, .92))):
        for e in v: i = int(e * 89); p = X(t)[i]; lamp(K, *p, TOP + .14, math.atan2(*(b[i] - a[i])[::-1]))
    M = dict(stone=simple("Karowa | stone", (.43, .37, .27), .85), vault=simple("Karowa | vault", (.36, .31, .22), .9), sett=simple("Karowa | setts", (.125, .125, .13), .85), slab=simple("Karowa | pavement", (.27, .265, .25), .85), line=simple("Karowa | line", (.62, .62, .60), .7), iron=simple("Karowa | iron", (.02, .025, .03), .5, .4), lampglass=simple("Karowa | lamp", (.45, .45, .42), .3), bayglass=simple("Karowa | glass", (.03, .07, .065), .08), bronze=simple("Karowa | bronze", (.10, .045, .03), .5))
    K.mesh("LM | Karowa viaduct", M); hull = np.vstack([OUT, INN[::-1]])
    for o in ("Special | bridges",):                                             # the general deck of this viaduct
        if o in bpy.data.objects: P = grow(hull, 3.) if np.cross(OUT[1] - OUT[0], INN[-1] - OUT[0]) > 0 else grow(hull[::-1], 3.); print("KAROWA old deck", drop_faces(bpy.data.objects[o], lambda c: (c[:, 0] > 1390) & (c[:, 0] < 1460) & (c[:, 1] > 1030) & (c[:, 1] < 1100)), flush=True)
    print("KAROWA viaduct faces", len(K.f), flush=True)


def houses():
    Z = np.load(D / "karowa.npz"); g = -15.8
    for name, wall in (("31", "kcream"), ("31A", "kwhite")):
        P = Z["P" + name]; s = Tower(f"Karowa {name}", 31); s.bulk = True; one = np.array([0.])
        for w in edges(P):
            m = w.at(w.w / 2, 0.)[:2]; s.blank(wall, w, g, 1., 999., .0); n = int(round(w.w / 2.7)); street = name == "31A" and w.w > 6 and m[0] > 1360 and m[1] > 1064; blind = name == "31A" and not street
            if w.w < 1.6 or blind: continue
            if street:                                                          # modern front: glass between fins
                s.pane("winpane", w, one + .1, np.array([w.w - .1]), *[np.array([-11.5])] * 2, *[np.array([.3])] * 2, .05); x = np.arange(.2, w.w, 1.9); s.post("kfin", w, x, -14.5, np.full(len(x), .8), .32, 0., .45)
                for z in (-11.6, -8.6, -5.6, -2.6): s.rail("kdark", w, one, np.array([w.w]), z, z + .5, 0., .12)
                continue
            n = max(n, 1); x = (np.arange(n) + .5) * w.w / n; q = lambda a, b, lo, hi, key, d: s.pane(key, w, x + a, x + b, *[np.full(n, lo)] * 2, *[np.full(n, hi)] * 2, d)
            for lo, hi in ((-12., -9.6), (-8.4, -6.), (-5., -2.8), (-1.9, -.2)):
                q(-.72, .72, lo - .12, hi + .14, "slabpanel", .03); q(-.55, .55, lo, hi, "winpane", .05); s.rail(wall, w, x - .8, x + .8, lo - .22, lo - .1, 0., .14); s.post("slabpanel", w, x - .03, lo, np.full(n, hi), .06, 0., .07)
            s.post(wall, w, np.arange(1, n) * w.w / n - .2, -9., np.full(n - 1, .5), .4, 0., .13) if n > 1 else None
            for z0, z1, d in ((-9.3, -9., .18), (.4, .95, .38)): s.rail(wall, w, one, np.array([w.w]), z0, z1, 0., d)
        s.finish(); K = Kit(); v, t = Z["v" + name], Z["t" + name]; c = v[t].mean(1); tip = (name == "31A") & (np.hypot(c[:, 0] - 1373, c[:, 1] - 1060) < 7.5)
        K.add(v, t[~tip], "tile", False)
        if tip.any(): K.add(v, t[tip], "tipglass", False)
        for x, y, h in ((1325, 1091, 1.5), (1329, 1094, 1.4), (1333, 1095.5, 1.4), (1338, 1088, 1.8), (1343, 1090, 1.6), (1318, 1086, 1.5)) if name == "31" else ((1356, 1074, 1.4), (1352, 1078, 2.2), (1354, 1076.6, 1.8)):
            z = float(v[np.argmin(np.hypot(*(v[:, :2] - (x, y)).T)), 2]); K.box((x, y, z - .8), (.7, 1., h + .8), "chimney", .8)
        K.mesh(f"LM | Karowa {name} roof", dict(tile=simple("Karowa | tiles", (.17, .048, .030), .85), tipglass=simple("Karowa | tip glass", (.035, .10, .17), .12), chimney=simple("Karowa | chimney", (.40, .39, .37), .85)))
        T5.SITES.append((grow(P, 1.2), 40))


def build():
    L["MATS"].update({m.name[5:]: m for m in bpy.data.materials if m.name.startswith("LM | ") and "." not in m.name[-4:]}); T5.SITES.clear(); viaduct(); houses(); T5.clear_all()
