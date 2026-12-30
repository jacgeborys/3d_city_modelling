"""Seventh batch, by hand (Blender, in memory; city_aerials.py --real2 after city_karowa).

build()  Hotel Bristol, Presidential Palace, Warsaw Towers, Centrum Krolewska, Domy Centrum (Junior, Wars i Sawa)
Measured: outlines (OSM), roof parts and heights (LiDAR 2025), facade types and colours (obliques of four sides). Inferred: window counts where trees or shade hide them, ornament of the Bristol, plain colour panels in place of the advertisements.
"""
import math
import bpy
import numpy as np
from city_build import D
from city_street import Kit, simple
from city_towers4 import grow
import city_towers5 as T5
L, Tower, edges, Wall = T5.L, T5.Tower, T5.edges, T5.Wall
L["FIN"].update(bcream=((.50, .475, .40), .85, 0), btrim=((.56, .54, .47), .85, 0), bdark=((.10, .06, .045), .6, 0), slate=((.105, .125, .145), .6, .2), zinc=((.36, .39, .40), .5, .3), plaster=((.58, .575, .55), .85, 0), wtblue=((.40, .44, .47), .6, .2), wtstone=((.46, .45, .42), .85, 0), wtbrick=((.24, .125, .085), .85, 0), wtroof=((.20, .165, .135), .95, 0),
                kstone=((.40, .385, .35), .85, 0), dcglass=((.13, .225, .235), .16, .2), dcframe=((.24, .30, .31), .5, .3), dcdark=((.05, .052, .058), .5, .2), dcgreen=((.09, .125, .035), .95, 0), droof=((.085, .088, .092), .95, 0), ad1=((.52, .52, .50), .6, 0), ad2=((.36, .035, .035), .6, 0), ad3=((.50, .33, .04), .6, 0))
f = lambda v, n: np.full(n, float(v))


def ccw(P): P = np.array(P, float); a, b = P.T; return P if (a * np.roll(b, -1) - np.roll(a, -1) * b).sum() > 0 else P[::-1]
def tower(name, seed): s = Tower(name, seed); s.bulk = True; return s
def pane(s, key, w, x, hw, lo, hi, d=.05): n = len(x); s.pane(key, w, x - hw, x + hw, f(lo, n), f(lo, n), f(hi, n), f(hi, n), d)
def even(w, pitch, edge=1.): n = max(1, int(round((w - 2 * edge) / pitch))); return edge + (np.arange(n) + .5) * (w - 2 * edge) / n
def band(s, key, w, z0, z1, d, a=0., b=0.): s.rail(key, w, np.array([a]), np.array([w.w - b]), z0, z1, 0., d)


def bristol():
    s = tower("Hotel Bristol", 6); g, eave, top = -7.5, 21.6, 24.9; t = np.linspace(math.radians(195), math.radians(300), 9); c = np.array([1182.2, 1038.2]); r = 5.6
    A = c + r * np.c_[np.cos(t), np.sin(t)]; P = ccw([(1164.6, 1058.0), (1169.0, 1050.9), (1175.9, 1038.6), *A, (1190.1, 1036.0), (1234.5, 1062.5), (1225.9, 1076.6), (1222.6, 1074.5), (1218.8, 1080.7), (1225.4, 1084.7), (1221., 1093.), (1213., 1097.), (1206., 1099.), (1195., 1093.5), (1194., 1090.), (1172., 1077.5), (1169., 1081.), (1160., 1079.), (1158.5, 1068.)])
    on = lambda q: np.hypot(*(A - q).T).min() < .01; n = len(P); W = [Wall([P[i], P[(i + 1) % n]]) for i in range(n) if not (on(P[i]) and on(P[(i + 1) % n]))] + [Wall(A)]      # the round corner as one wall
    for w in W:
        s.blank("bcream", w, g, eave, 999., .0); street = w.at(w.w / 2, 0.)[1] < 1062 and w.w > 3; band(s, "btrim", w, eave - .7, eave + .1, .75); band(s, "btrim", w, eave - 1.3, eave - .7, .35); band(s, "btrim", w, -.6, -.1, .4)
        if w.w < 3: band(s, "btrim", w, 14.6, 15., .3); continue
        x = even(w.w, 3.55)
        if street: pane(s, "winpane", w, x, 1.25, g + .4, -1.4, .06); s.post("btrim", w, x - 1.65, g, f(-.7, len(x)), .5, 0., .22)
        else: pane(s, "winpane", w, x, .6, g + 1.6, -2.2)
        for i, (lo, hi) in enumerate(((.6, 3.4), (4.6, 7.4), (8.6, 11.2), (12.3, 14.4), (16., 18.2))):
            pane(s, "btrim", w, x, 1.02, lo - .25, hi + .45, .10)
            for k in (-.44, .44): pane(s, "bdark", w, x + k, .38, lo, hi, .14); pane(s, "winpane", w, x + k, .29, lo + .1, hi - .1, .17)
            if street: s.rail("btrim", w, x - 1.2, x + 1.2, hi + .45, hi + .7, 0., .42)
            if street and i in (0, 1, 3): s.rail("btrim", w, x - 1.15, x + 1.15, lo - .35, lo - .15, 0., .8); s.rail("bdark", w, x - 1.12, x + 1.12, lo + .55, lo + .62, .72, .78); s.post("bdark", w, x - 1.1, lo - .2, f(lo + .6, len(x)), .05, .7, .78); s.post("bdark", w, x + 1.1, lo - .2, f(lo + .6, len(x)), .05, .7, .78)
        s.post("btrim", w, x[:-1] + np.diff(x) / 2 if len(x) > 1 else x, 0., f(eave - 1.3, max(1, len(x) - 1)), .45, 0., .28); band(s, "btrim", w, 11.7, 12., .4)
    Q = grow(P, -3.4); n = len(P); K = Kit(); s.cap("zinc", Q, top)                # slate mansard, flat metal roof
    for i in range(n): j = (i + 1) % n; K.add([(*P[i], eave), (*P[j], eave), (*Q[j], top), (*Q[i], top)], [(0, 1, 2, 3)], "slate")
    for w in W[:-1]:
        if w.w > 6:
            for x in even(w.w, 3.55): p = w.at(x, 0., -1.3); yaw = math.atan2(*(w.at(x + .1, 0.) - w.at(x, 0.))[[1, 0]]); K.box((p[0], p[1], eave + .5), (1., 1.6, 1.5), "zinc", yaw); p = w.at(x, 0., -.46); K.box((p[0], p[1], eave + .75), (.7, .06, .95), "win", yaw)
    H = ccw([(1205.5, 1066.8), (1199.3, 1077.0), (1185.2, 1068.3), (1184.3, 1065.2), (1189.2, 1056.6), (1192.1, 1055.9), (1206.7, 1064.7)]); K.add([(*q, top + .06) for q in H], [tuple(range(len(H)))], "well")      # the courtyard as a dark light-well
    for a, b in zip(H, np.roll(H, -1, 0)): l = np.hypot(*(b - a)); K.box((*((a + b) / 2), top), (l, .4, .7), "zinc", math.atan2(*(b - a)[::-1]))
    c = c + (-.5, -1.4)                                                         # round belvedere on the corner
    for k in range(10): a = 2 * math.pi * k / 10; K.tube([(c[0] + 2.7 * math.cos(a), c[1] + 2.7 * math.sin(a), 24.2), (c[0] + 2.7 * math.cos(a), c[1] + 2.7 * math.sin(a), 27.)], .24, "cream", 8)
    K.tube([(*c, eave - .2), (*c, 24.4)], 3.5, "cream", 28); K.tube([(*c, 24.4), (*c, 27.)], 1.8, "win", 20); K.tube([(*c, 27.), (*c, 27.6)], (3.4, 3.5), "cream", 28); K.tube([(*c, 27.6), (*c, 28.)], (3.2, 2.9), "zinc", 28)
    for x, y, a, b, h in ((1191, 1050, 7, 4, 1.8), (1177, 1068, 5, 4, 1.6), (1217, 1090, 7, 7, 2.6), (1219, 1068, 3, 3, 1.2)): K.box((x, y, top), (a, b, h), "zinc", .53)
    K.mesh("LM | Hotel Bristol roof", dict(slate=simple("Bristol | slate", (.105, .125, .145), .6), zinc=simple("Bristol | zinc", (.36, .39, .40), .5, .3), cream=simple("Bristol | cream", (.53, .505, .43), .85), win=simple("Bristol | window", (.03, .035, .04), .15), well=simple("Bristol | well", (.045, .042, .036), .95))); s.finish(); T5.SITES.append((grow(P, .8), 45))


def palace():
    Z = np.load(D / "towers6.npz"); s = tower("Presidential Palace", 7); K = Kit(); g = -14.5
    for k, eave, rows in (("main", 10., ((-5.6, -2.6), (-.6, 3.), (5.2, 7.6))), ("south", 4.8, ((-5.6, -3.), (-.4, 2.6))), ("north", 4.8, ((-5.6, -3.), (-.4, 2.6))), ("se", 9.2, ((-5.6, -2.6), (-.6, 3.), (5., 7.2))), ("nw", 7.2, ((-5.6, -2.6), (-.4, 2.8)))):
        P = Z["P" + k]
        for w in edges(P):
            s.blank("plaster", w, g, eave, 999., .0); band(s, "plaster", w, eave - .55, eave + .12, .55); band(s, "plaster", w, -1.7, -1.35, .22)
            if w.w < 4: continue
            x = even(w.w, 3.6)
            for i, (lo, hi) in enumerate(rows): pane(s, "btrim", w, x, .95, lo - .25, hi + .3, .06); pane(s, "winpane", w, x, .66, lo, hi, .10); s.post("btrim", w, x - .03, lo, f(hi, len(x)), .06, 0., .14); i == 1 and s.rail("btrim", w, x - 1.05, x + 1.05, hi + .35, hi + .6, 0., .3)
            if k == "main" and w.w > 40: q = x[:-1] + np.diff(x) / 2; s.post("plaster", w, q, -1.4, f(eave - .6, len(q)), .75, 0., .42); band(s, "plaster", w, eave, eave + 1., .45)      # giant order, attic
        K.add(Z["v" + k] + (0, 0, .1), Z["t" + k], "copper")
        for i in range(3 if k == "main" else 5):
            v = Z["v" + k]; q = v[np.argsort(-v[:, 2])[int(len(v) * (.03 + .05 * i))]]; K.box((q[0], q[1], q[2] - .6), (.7, 1.1, 2.), "chimney", .5)
        T5.SITES.append((grow(P, .8), 30))
    K.mesh("LM | Presidential Palace roof", dict(copper=simple("Palace | roof", (.055, .080, .062), .8), chimney=simple("Palace | chimney", (.42, .41, .38), .85))); s.finish()


def strips(s, w, z0, z1, wall, floor=3.55, lo=.95, hi=2.75, d=.0, edge=.9, mull=1.45):
    """Floors with a continuous strip of windows between solid bands."""
    s.blank(wall, w, z0, z1, 999., d); x = np.arange(edge, w.w - edge + .01, mull)
    for z in np.arange(z0, z1 - floor + .2, floor):
        s.pane("winpane", w, np.array([edge]), np.array([w.w - edge]), *[f(z + lo, 1)] * 2, *[f(z + hi, 1)] * 2, .04); s.post(wall, w, x, z + lo, f(z + hi, len(x)), .16, 0., .10); band(s, wall, w, z + hi, z + hi + .16, .16); band(s, wall, w, z + lo - .16, z + lo, .16)


def arc(a, b, h, n=12):
    """Points from a to b on a curve bulging by h to the right."""
    a, b = np.array(a, float), np.array(b, float); d = b - a; l = np.hypot(*d); t = np.linspace(0, 1, n); return [tuple(p) for p in a + d * t[:, None] + np.array([d[1], -d[0]]) / l * (4 * h * t * (1 - t))[:, None]]


def warsaw_towers():
    s = tower("Warsaw Towers", 8); K = Kit(); west, east = arc((262., -119.5), (282.5, -171.), 3.2, 9), arc((297.5, -165.5), (277.5, -114.), 5., 16); T = ccw(west + east)
    for w in edges(ccw([(263, -119.5), (279, -172), (299.5, -162), (281.7, -114.5)])):      # base with brick bands, columns under the curved body
        strips(s, w, -3., 21.6, "wtbrick", 3.5)
    s.cap("wtroof", ccw([(263, -119.5), (279, -172), (299.5, -162), (281.7, -114.5)]), 21.6)
    B = ccw(np.array(T) * .94 + np.mean(T, 0) * .06); [s.blank("winpane", w, 21.6, 26., 999., .0) for w in edges(B)]
    for p in np.array(east)[1:-1:2]: q = p + (np.mean(T, 0) - p) * .06; K.tube([(*q, 21.6), (*q, 26.)], .5, "blue", 14)
    for w in edges(T): strips(s, w, 25.9, 54.4, "wtblue", 3.56, edge=.0 if w.w < 9 else 1.6)
    I = grow(T, -2.2); s.cap("wtblue", T, 25.9); s.cap("droof", T, 54.4); [(s.blank("wtblue", w, 54.4, 57.2, 999., .0), band(s, "winpane", w, 54.9, 56.6, .04)) for w in edges(I)]; s.cap("droof", I, 57.2)
    for P, z, lo, hi, cx in (([(234.9, -132.3), (262.3, -119.8), (264.5, -140.), (241., -148.)], 25.8, 28.6, 31.2, (249., -134.)), ([(247.5, -164.5), (271.5, -156.), (280.5, -170.8), (253.5, -181.)], 25.8, 28.6, 31.6, (263., -169.5))):      # two wings, plain towards the west, with a raised part and a latticed dome
        P = ccw(P)
        for w in edges(P): (s.blank("wtstone", w, -1.5, z, 999., .0) if w.at(w.w / 2, 0.)[0] < 251 and w.w < 24 else strips(s, w, -1.5, z, "wtstone", 3.5)); band(s, "wtstone", w, z, z + .5, .0)
        s.cap("wtroof", P, z); m = P[:, 0].min(); R = P.copy(); u = np.array([.93, .37]); q = (P - P[np.argmin(P[:, 0])]) @ u; k = 13. / np.maximum(q, 1e-6); base = np.array([P[i] if q[i] < 6 else P[i] - u * (q[i] - 13.) for i in range(4)])
        for w in edges(ccw(base)): s.blank("wtstone", w, z, lo, 999., .0)
        s.cap("wtroof", ccw(base), lo); G = 9; r = 5.2; yaw = .37
        V = np.array([(cx[0] + (a * math.cos(yaw) - b * math.sin(yaw)) * r, cx[1] + (a * math.sin(yaw) + b * math.cos(yaw)) * r, lo + (hi - lo) * (1.25 - .55 * a * a - .55 * b * b) - .3) for b in np.linspace(-1, 1, G) for a in np.linspace(-1, 1, G)])
        i = np.array([j * G + k for j in range(G - 1) for k in range(G - 1)]); K.add(V, np.stack([i, i + 1, i + G + 1, i + G], 1), "dome", True)
        for j in range(0, G, 2): K.tube(V[j * G:(j + 1) * G] + (0, 0, .05), .07, "blue", 5, False); K.tube(V[j::G] + (0, 0, .05), .07, "blue", 5, False)
        K.box((*cx, lo - .6), (10.6, 10.6, 1.1), "blue", yaw)
    P = ccw([(241., -148.), (264.5, -140.), (271.5, -156.), (247.5, -164.5)]); [strips(s, w, -1.5, 9.4, "wtstone", 3.5) for w in edges(P)]; s.cap("wtroof", P, 9.4); K.box((254, -152, 9.3), (16, 4.5, 1.6), "dome", .37)
    P = ccw([(240.6, -166.4), (247.4, -164.), (253.5, -181.), (246.9, -183.5)]); [strips(s, w, -1.5, 5.6, "wtbrick", 3.5) for w in edges(P)]; s.cap("wtroof", P, 5.6)
    C_ = np.array([(268., -129.), (281., -126.), (292., -154.), (278.5, -160.)]); n = 12; V = []      # glazed roof hood, highest in the middle
    for a in np.linspace(0, 1, n):
        l, r_ = C_[0] + (C_[3] - C_[0]) * a, C_[1] + (C_[2] - C_[1]) * a; V += [(*(l + (r_ - l) * b), 57.2 + 6.4 * (1 - .55 * (2 * b - .8) ** 2) * (1 - .5 * (2 * a - 1) ** 4)) for b in np.linspace(0, 1, 7)]
    i = np.array([j * 7 + k for j in range(n - 1) for k in range(6)]); K.add(V, np.stack([i, i + 7, i + 8, i + 1], 1), "dome", True); V = np.array(V)
    for j in range(0, n): K.tube(V[j * 7:(j + 1) * 7] + (0, 0, .05), .09, "blue", 5, False)
    for a, b in zip(C_, np.roll(C_, -1, 0)): K.add([(*a, 57.), (*b, 57.), (*b, 59.8), (*a, 59.8)], [(0, 1, 2, 3)], "blue")
    K.mesh("LM | Warsaw Towers roof", dict(blue=simple("WTowers | steel", (.42, .46, .49), .5, .3), dome=simple("WTowers | dome", (.12, .22, .20), .15, .2))); s.finish()
    for P in (T, [(234.9, -132.3), (264, -119), (281, -171), (246.9, -183.)], [(263, -119.5), (279, -172), (300.5, -162), (281.7, -114.5)]): T5.SITES.append((grow(ccw(P), 1.2), 75))


def krolewska():
    s = tower("Centrum Krolewska", 9); P = ccw([(633.5, 590.6), (644.7, 568.1), (618.8, 555.5), (612.5, 569.5), (611.9, 573.8), (612.7, 576.8), (614.3, 579.7), (617.2, 582.4)]); g, z0, st, n, top = -2.5, 3.6, 2.98, 15, 51.4
    for w in edges(P):
        s.blank("kstone", w, g, top, 999., .0); band(s, "winpane", w, -.8, 2.9, .05, .5, .5); mid = w.at(w.w / 2, 0.)
        if w.w > 6: s.post("kstone", w, np.arange(1., w.w, 4.2), g, f(3.2, len(np.arange(1., w.w, 4.2))), .7, 0., .2)
        big = {}                                                                # large glazed openings of the two flat fronts: (from, to, first floor, last floor)
        if w.w > 24: big = {(w.w * .60, w.w * .80, 1, 4): 1} if mid[0] > 635 else {(w.w * .06, w.w * .28, 10, 13): 1}
        x = even(w.w, 2.62, .5)
        for i in range(n):
            z = z0 + st * i; tall = i == n - 1; q = np.array([v for v in x if not any(a - .7 < v < b + .7 and lo <= i <= hi for a, b, lo, hi in big)])
            if tall and w.w > 6: pane(s, "winpane", w, q, .42, z + .7, z + 4.6)
            elif len(q): pane(s, "winpane", w, q, .72, z + .8, z + 2.3); pane(s, "bdark", w, q - .62, .06, z + .8, z + 2.3, .07)
            band(s, "slabdark", w, z, z + .05, .02)
        for a, b, lo, hi in big: s.pane("winpane", w, np.array([a]), np.array([b]), *[f(z0 + st * lo + .3, 1)] * 2, *[f(z0 + st * (hi + 1) - .3, 1)] * 2, .06); m = np.linspace(a, b, 5); s.post("dcdark", w, m, z0 + st * lo + .3, f(z0 + st * (hi + 1) - .3, 5), .1, 0., .14); [s.rail("dcdark", w, np.array([a]), np.array([b]), z0 + st * i, z0 + st * i + .12, 0., .14) for i in range(lo + 1, hi + 1)]
        band(s, "kstone", w, top - .1, top + 1.1, .0)
    s.cap("droof", P, top); Q = ccw([(618, 575), (631, 583), (638, 570), (624, 563)])
    for w in edges(Q): s.blank("zinc", w, top, 54., 999., .0)
    s.cap("droof", Q, 54.); r = np.random.default_rng(4)
    for _ in range(12): a, b = r.uniform(.15, .85, 2); q = Q[0] * (1 - a) * (1 - b) + Q[1] * a * (1 - b) + Q[2] * a * b + Q[3] * (1 - a) * b; s.box("zinc", *q, 54., 54. + r.uniform(.7, 1.6), r.uniform(1., 2.6), r.uniform(.8, 1.6), .45)
    s.finish(); T5.SITES.append((grow(P, 2.), 70))


def centrum():
    """Domy Centrum: glazed boxes on Marszalkowska with recessed attic floors."""
    for name, P, g, zt, up, ads in (("Junior", [(801.2, 81.4), (837.1, -8.9), (865.0, 2.2), (828.7, 92.6)], -1.6, 17.2, 21.3, ((.05, .20, "ad1"), (.62, .80, "ad2"))), ("Wars Sawa", [(846.9, -33.3), (888.3, -134.0), (923.4, -224.6), (950.6, -213.6), (917.3, -133.2), (874.8, -22.3)], -1.6, 19.6, 24.3, ((.05, .22, "ad1"), (.55, .74, "ad2")))):
        s = tower("Domy Centrum " + name, 10); P = ccw(P); r = np.random.default_rng(3)
        for w in edges(P):
            s.blank("dcglass", w, 3.4, zt, 999., .0); s.blank("winpane", w, g, 3.4, 999., -.5); band(s, "dcframe", w, 3.2, 3.7, .35); band(s, "dcframe", w, zt - .4, zt + .5, .12); x = np.arange(.6, w.w, 1.55); front = w.N[0][0] < -.5 and w.w > 40
            s.post("dcframe", w, x, 3.6, f(zt - .3, len(x)), .07, 0., .12); [band(s, "dcframe", w, z, z + .08, .10) for z in np.arange(5.4, zt, 1.75)]; s.post("dcdark", w, np.arange(.6, w.w, 6.2), g, f(3.3, len(np.arange(.6, w.w, 6.2))), .5, -.5, .0)
            if w.w > 40 and not front: band(s, "dcdark", w, 4.2, zt - 3.8, .14, 4., 4.); q = np.arange(10., w.w - 8, 12.4); pane(s, "dcglass", w, q, 3.4, 5., zt - 4.6, .2)      # back: dark wall with glazed bays
            if front: [s.rail(k, w, np.array([w.w * a]), np.array([w.w * b]), 7., zt - 1.6, 0., .35) for a, b, k in ads]
            elif w.w < 40 and w.at(0., 0.)[1] < P[:, 1].mean(): s.rail("ad3" if name == "Junior" else "ad1", w, np.array([w.w * .15]), np.array([w.w * .8]), 7., zt - 1.6, 0., .35)
        s.cap("dcgreen" if name == "Junior" else "droof", P, zt); Q = grow(P, -3.2)
        for w in edges(Q): s.blank("winpane", w, zt, up, 999., .0); band(s, "ad1" if name == "Junior" else "dcframe", w, up - .5, up + .5, .5); x = np.arange(1., w.w, 2.4); s.post("dcdark", w, x, zt, f(up, len(x)), .1, 0., .1)
        s.cap("droof", Q, up); a, b = Q[np.argmin(Q[:, 1])], Q[np.argmax(Q[:, 1])]; yaw = math.atan2(*(b - a)[::-1]); mid = Q.mean(0)
        for t in np.linspace(-.38, .38, 7): p = mid + (b - a) * t; big = r.random() < .45; s.box("zinc", p[0], p[1], up, up + (3.2 if big else 1.3), 13. if big else 4., 6. if big else 2., yaw)
        s.finish(); T5.SITES.append((grow(P, 1.), 40 if name == "Junior" else 30))


def build(only=""):
    L["MATS"].update({m.name[5:]: m for m in bpy.data.materials if m.name.startswith("LM | ") and "." not in m.name[-4:]}); T5.SITES.clear()
    for fid in (50117, 150748, 127975, 22216, 100543, 59282, 150622, 150866): T5.zones_out(fid)
    bristol(); palace(); warsaw_towers(); krolewska(); centrum(); T5.clear_all(); print("TOWERS6 done", flush=True)
