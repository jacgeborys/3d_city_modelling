"""Eighth batch, by hand (Blender, in memory; city_aerials.py --real2 after city_towers6).

build()  Warszawa Centralna station, Varso I and Varso II
Measured: outlines (OSM), fold lines, terraces and tower heights (LiDAR 2025), facade types (obliques). Inferred: depth of the station hall behind the overhang, slope of the soffit, planting on the terraces, plain colours in place of the slogans.
"""
import math
import numpy as np
import bpy
from city_street import Kit, simple
from city_towers4 import grow
import city_towers5 as T5
from city_towers6 import band, ccw, f, tower
L, edges = T5.L, T5.edges
L["FIN"].update(vglass=((.050, .075, .080), .10, .45), vline=((.020, .023, .025), .4, .3), vstone=((.42, .41, .385), .8, 0), vdeck=((.17, .125, .10), .9, 0), vroof=((.36, .355, .34), .9, 0), hall=((.030, .042, .048), .10, .4), conc7=((.36, .35, .33), .85, 0))
LEFT = [(282.8, -445.9), (286.8, -467.9), (295.5, -487.0), (301.6, -507.1), (313.3, -526.5)]; RIGHT = [(406.5, -399.0), (418.1, -418.4), (424.2, -438.5), (432.9, -457.6), (437.0, -479.6)]; FOLD = [22.8, 21.1, 22.0, 20.9, 22.7]


def station():
    K = Kit(); l, r = np.array(LEFT), np.array(RIGHT); n = 18; t = np.linspace(0, 1, n + 1)[:, None]; row = [np.c_[a + (b - a) * t, np.full(n + 1, z)] for a, b, z in zip(l, r, FOLD)]
    quad = lambda A, B, m: K.add(np.vstack([A, B]), [(i, i + 1, i + 1 + len(A), i + len(A)) for i in range(len(A) - 1)], m)
    for a, b in zip(row[1:], row[:-1]): quad(a, b, "roof")
    for a in row[1:-1]: K.tube(a[[0, -1]] + (0, 0, .03), .07, "seam", 5, False)
    for i in range(1, n): [K.tube(np.array([a[i], b[i]]) + (0, 0, .02), .035, "seam", 4, False) for a, b in zip(row[1:], row[:-1])]
    rim = np.vstack([row[-1], [row[k][-1] for k in (3, 2, 1)], row[0][::-1], [row[k][0] for k in (1, 2, 3)]]); c = rim[:, :2].mean(0); rim = np.vstack([rim, rim[:1]]); low = rim - (0, 0, 1.9); quad(low, rim, "fascia")
    u = (r[2] - l[2]) / np.hypot(*(r[2] - l[2])); v = np.array([-u[1], u[0]]); d = (rim[:, :2] - c); a, b = d @ u, d @ v; inn = c + np.outer(np.clip(a, -54., 54.), u) + np.outer(np.clip(b, -29., 29.), v); inn = np.c_[inn, np.full(len(inn), 14.5)]; quad(inn, low, "soffit")
    for side in (0, 3):                                                         # long sides: panels of the blue and cream band
        e = row[0] if side == 0 else row[-1]; o = v * (.12 if side == 0 else -.12); yaw = math.atan2(u[1], u[0])
        for k, (p, q) in enumerate(((0, 2), (2, 7), (7, 11), (11, 16), (16, 18))): m = (e[p] + e[q]) / 2; K.box((m[0] + o[0], m[1] + o[1], m[2] - 1.75), (np.hypot(*(e[q] - e[p])[:2]) - .1, .2, 1.6), "blue" if k % 2 else "cream", yaw)
    K.mesh("LM | Warszawa Centralna roof", dict(roof=simple("Centralna | roof", (.165, .21, .27), .62, .1), seam=simple("Centralna | seam", (.17, .21, .26), .7), fascia=simple("Centralna | fascia", (.30, .33, .35), .6), soffit=simple("Centralna | soffit", (.15, .15, .15), .8), blue=simple("Centralna | blue", (.035, .13, .30), .5), cream=simple("Centralna | cream", (.42, .36, .25), .6)))
    s = tower("Warszawa Centralna hall", 21); H = ccw([c + u * x + v * y for x, y in ((-54, -29), (54, -29), (54, 29), (-54, 29))])
    for w in edges(H):
        s.blank("hall", w, -3., 14.6, 999., .0); x = np.arange(0., w.w + .1, 1.8); s.post("vline", w, x, -1., f(14.5, len(x)), .10, 0., .16); [band(s, "vline", w, z, z + .14, .16) for z in (5.4, 8.4, 11.4)]; x = np.arange(4.5, w.w, 9.); s.post("conc7", w, x, -2., f(14.6, len(x)), 1.1, 0., 1.6); band(s, "conc7", w, 4.6, 5.3, 1.2)
    s.finish(); T5.SITES.append((grow(ccw(LEFT + RIGHT[::-1]), 1.5), 40))


def glass(s, P, z0, z1, floor=3.9):
    """Dark curtain wall: storey lines, panes, and a deep joint every 8 m."""
    for w in edges(ccw(P)):
        s.blank("vglass", w, z0, z1, 999., .0); x = np.arange(.0, w.w + .1, 1.35); s.post("vline", w, x, z0, f(z1, len(x)), .06, 0., .07)
        for z in np.arange(z0 + floor, z1, floor): band(s, "vline", w, z - .32, z, .08)
        if w.w > 12: x = np.linspace(0, w.w, int(round(w.w / 8.)) + 1); s.post("vline", w, x, z0, f(z1 + 1., len(x)), .55, 0., .32)
        band(s, "vline", w, z1 - .2, z1 + 1.1, .1)
    s.cap("vline", ccw(P), z1)


def grid(s, P, z0, z1, floor=3.55, bay=1.75):
    """Light stone grid with full height windows; terrace on top."""
    for w in edges(ccw(P)):
        s.blank("winpane", w, z0, z1, 999., .0); n = max(1, int(round(w.w / bay))); x = np.linspace(.0, w.w, n + 1); s.post("vstone", w, x, z0, f(z1, n + 1), .46, 0., .38); m = max(1, int(round((z1 - z0) / floor)))
        for z in np.linspace(z0, z1, m + 1)[1:]: band(s, "vstone", w, z - .55, z, .34)
        band(s, "vstone", w, z1 - .1, z1 + .35, .34); band(s, "vline", w, z1 + 1.2, z1 + 1.26, .02)
    s.cap("vdeck", ccw(P), z1)


def varso():
    s = tower("Varso I and II", 22); K = Kit(); r = np.random.default_rng(12); g = -2.
    two = ccw([(58.2, -552.6), (39.2, -568.5), (0., -601.1), (-7., -603.9), (-35.4, -533.8), (-30.2, -525.5), (-3.8, -514.7), (10.7, -509.3), (21.7, -508.9)]); one = ccw([(70.4, -542.2), (40.3, -506.5), (46., -501.7), (62.4, -488.), (108.6, -469.1), (113., -474.1), (128.4, -493.2), (89., -526.6)])
    glass(s, [(17., -530.), (29.8, -518.8), (58.2, -552.6), (45.6, -563.)], g, 74.); glass(s, [(1.5, -522.6), (13.5, -512.6), (45.6, -551.), (33.6, -561.)], g, 46.5); glass(s, [(1.5, -522.6), (13.5, -512.6), (36.5, -540.1), (24.5, -550.1)], g, 67.5); glass(s, [(13.5, -512.6), (21.7, -508.9), (30.5, -519.6), (23., -526.)], g, 60.)
    s.box("vline", 38., -540.5, 74., 77.2, 24., 9., math.radians(-50)); s.box("vroof", 38., -540.5, 77.2, 77.5, 24.4, 9.4, math.radians(-50)); s.box("vline", 13., -529., 67.5, 70., 13., 7., math.radians(-50))
    grid(s, [(.0, -601.1), (39.2, -568.5), (24.5, -551.5), (8., -567.5)], g, 27.)                                            # planted block on the street
    grid(s, [(-28.3, -530.8), (-3.8, -514.7), (7.5, -529.), (-5., -541.), (8., -567.5), (.0, -601.1), (-3.5, -597.)], g, 20.8); grid(s, [(-35.4, -533.8), (-28.3, -530.8), (-3.5, -597.), (.0, -601.1), (-7., -603.9)], g, 16.)
    glass(s, [(-5., -541.), (24.5, -551.5), (8., -567.5)], g, 4.5)
    for c, a, b in (((-13., -528.5), 19., 12.), ((-10., -560.), 9.5, 24.)): s.box("vline", *c, 20.8, 25.4, a, b, .37); s.box("vroof", *c, 25.4, 25.75, a + .4, b + .4, .37)
    glass(s, [(41., -507.), (58.5, -492.5), (89., -526.6), (70.4, -542.2)], g, 66.); s.box("vline", 64., -517.5, 66., 69.5, 26., 10., math.radians(-50)); s.box("vroof", 64., -517.5, 69.5, 69.8, 26.4, 10.4, math.radians(-50))
    grid(s, [(102., -515.3), (128.4, -493.2), (113., -474.6), (96., -486.)], g, 27.); grid(s, [(79.5, -515.5), (89., -526.6), (102., -515.3), (96., -499.)], g, 19.8); grid(s, [(64., -498.), (62.4, -488.), (108.6, -469.1), (113., -474.6), (96., -486.), (96., -499.), (79.5, -515.5)], g, 13.)
    s.box("vline", 113., -490., 27., 30.6, 17., 10., .69); s.box("vroof", 113., -490., 30.6, 30.9, 17.4, 10.4, .69)
    for (x, y, a, b, yaw), z in (((11., -580., 9., 5., .69), 27.), ((23., -568., 13., 4., .69), 27.), ((21., -559.5, 8., 3., .69), 27.), ((-26., -546., 3., 9., .37), 16.), ((-18., -567., 3., 12., .37), 16.), ((-9.5, -588., 3., 10., .37), 16.), ((-3., -583., 5., 9., .37), 20.8), ((-23., -535., 3., 6., .37), 20.8), ((121., -492., 3., 9., .69), 27.), ((93., -515., 9., 3., .69), 19.8), ((88., -487., 15., 5., .39), 13.), ((74., -492., 9., 5., .39), 13.)):
        K.box((x, y, z), (a, b, .55), "bed", yaw); c, q = math.cos(yaw), math.sin(yaw)
        for _ in range(int(a * b / 5) + 1): p, o = r.uniform(-.42, .42) * a, r.uniform(-.42, .42) * b; h = r.uniform(.8, 2.4); w = h * r.uniform(.4, .6); K.loft([(0, 0, .2, w * .5, w * .5), (0, 0, h * .35, w, w * .9), (.1, 0, h * .7, w * .8, w * .85), (0, .1, h, w * .25, w * .25)], "bush" if r.random() < .6 else "bush2", 7, (x + p * c - o * q, y + p * q + o * c, z + .4), r.uniform(0, 3))
    K.mesh("LM | Varso terraces", dict(bed=simple("Varso | grass", (.060, .095, .025), .95), bush=simple("Varso | bush", (.045, .085, .022), .95), bush2=simple("Varso | bush light", (.085, .125, .030), .95))); s.finish(); T5.SITES.extend([(grow(two, 1.5), 110), (grow(one, 1.5), 110)])


def build():
    L["MATS"].update({m.name[5:]: m for m in bpy.data.materials if m.name.startswith("LM | ") and "." not in m.name[-4:]}); T5.SITES.clear()
    for o in [o for o in bpy.data.objects if o.name.startswith("LM | Twin slabs")]: bpy.data.objects.remove(o)      # an earlier, rougher Varso II
    station(); varso(); T5.clear_all(); print("TOWERS7 done", flush=True)
