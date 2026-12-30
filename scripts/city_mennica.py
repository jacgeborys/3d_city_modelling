"""Mennica Legacy Tower (Blender, in memory; city_aerials.py --real2 after city_towers8).

build()  replaces the earlier versions of the tower.
Measured: outline (OSM), slanted top, drum and terraces (LiDAR 2025). From the obliques and street photos (note 42): green-silver glass with a pale line at every storey, pale upright fins (dense on the two long sides),
a deep slot between the curved south front and the east side, a recessed lobby behind steel columns, stepped terraces under the drum, the name on top. Inferred: column spacing, lobby depth, slot depth.
"""
import math
import bpy
import numpy as np
import city_towers5 as T5
import city_towers7      # noqa: F401  shared glass colours
from city_street import drop_faces
from city_towers4 import grow, ground, inside
L, Tower, Wall, MENNICA, oval = T5.L, T5.Tower, T5.Wall, T5.MENNICA, T5.oval
L["GLASS"].update(mennica3=(.135, .205, .190), mennicaslot=(.075, .150, .130)); L["FIN"].update(mfin=((.21, .222, .215), .42, .45), mline=((.42, .44, .43), .45, .4), msoffit=((.20, .205, .20), .6, .2), mlobby=((.030, .034, .034), .10, .4), mcol=((.50, .51, .51), .25, .8), mstep=((.52, .515, .49), .85, 0))
LOBBY = [(-340.8, -4.), (-363.6, -3.2), (-363.4, -9.6), (-351.2, -51.5), (-346.4, -57.4), (-337.2, -59.2), (-328.6, -55.4), (-326.4, -50.6), (-337.6, -11.6)]


def clip(P, y0, bulge=3.2):
    """Part of the outline south of y0; the cut bows to the north."""
    out = []
    for a, b in zip(P, np.roll(P, -1, 0)):
        if a[1] < y0: out.append(a)
        if (a[1] < y0) != (b[1] < y0): q = a + (b - a) * (y0 - a[1]) / (b[1] - a[1]); out.append(np.array([*q, 1.]))
    k = [i for i, v in enumerate(out) if len(v) == 3]
    if len(k) != 2: return np.array([v[:2] for v in out]), None
    i, j = k if k[1] == k[0] + 1 else k[::-1]; a, b = out[i][:2], out[j][:2]; t = np.linspace(0, 1, 15); arc = np.c_[a + (b - a) * t[:, None]]; arc[:, 1] += bulge * 4 * t * (1 - t); rest = [out[(j + 1 + n) % len(out)] for n in range(len(out) - 2)]; return np.vstack([arc, rest]), arc


def build(only=""):
    L["MATS"].update({m.name[5:]: m for m in bpy.data.materials if m.name.startswith("LM | ") and "." not in m.name[-4:]}); T5.SITES.clear()
    for o in [o for o in bpy.data.objects if o.name.startswith("LM | Mennica Legacy Tower")]: bpy.data.objects.remove(o)
    P = np.array(MENNICA); g = ground(P); far = grow(P, 1.5); T5.SITES.append((far, 220)); wide = grow(P, 4.5)
    for o in [o for o in bpy.data.objects if o.name.startswith("LM | Zones 107306")]: drop_faces(o, lambda c: inside(wide, c) | (c[:, 2] > g + 26))
    s = Tower("Mennica Legacy Tower", 77); s.bulk = True; top = lambda y: g + 115.5 + 23. * np.clip(-y / 62., 0, 1); z0 = g + 8.6; at = lambda w: (lambda x: top(w.at(np.asarray(x, float), 0., 0.)[..., 1])); n = len(P); W = {}
    for i in range(n):
        a, b = P[i], P[(i + 1) % n]; w = W[i] = Wall([a, b]); long = w.w > 25
        if i == 13:                                                             # the slot
            t = (b - a) / w.w; m = np.array([t[1], -t[0]]); a2, b2 = a - m * 2.2, b - m * 2.2
            for q in ([a, a2], [b2, b]): v = Wall(q); s.curtain(v, z0, g + 139, 3.75, 1.1, "mennicaslot", top=at(v), mull=("graph", .06, .06), ledge=("mline", .16, .05), sill=0, lit=.1, blind=.05)
            v = Wall([a2, b2]); s.curtain(v, z0, g + 139, 3.75, 1.5, "mennicaslot", top=at(v), mull=("graph", .07, .10), ledge=("mline", .34, .55), sill=.5, lit=.3, blind=.05); continue
        s.curtain(w, z0, g + 139, 3.75, 1.4, "mennica3", top=at(w), mull=("mfin", .10, .46) if long else ("mfin", .06, .20), ledge=("mline", .10, .10) if long else ("mline", .17, .30), sill=0, lit=.12, blind=.10)
    s.cap("msoffit", P, z0); l = Wall(LOBBY + LOBBY[:1]); s.blank("mlobby", l, g - 1.5, z0, 999., 0.); x = np.arange(1., l.w, 2.4); s.post("mfin", l, x, g - 1., np.full(len(x), z0), .08, 0., .12)
    rim = grow(P, -1.3); r = Wall(np.vstack([rim, rim[:1]]))
    for x in np.arange(3., r.w, 8.6): q = r.at(x, 0.).ravel(); s.drum("mcol", q[0], q[1], .55, g - 1.5, z0, 18)
    Q = grow(P, -.5); low_ = top(0.) - 2.6; s.cap("mstep", Q, low_)              # terraces climb to the drum
    for y0 in (-5., -9.5, -14., -18.5, -23.):
        R, arc = clip(Q, y0); z = top(y0) - 2.6; s.cap("mstep", R, z)
        if arc is not None: s.add("mstep", np.c_[arc[:-1], np.full(14, low_)], np.c_[arc[1:], np.full(14, low_)], np.c_[arc[1:], np.full(14, z)], np.c_[arc[:-1], np.full(14, z)])
        low_ = z
    yaw = math.atan2(-41., 12.); c = np.array([-341.5, -41.])
    ring = oval(c, 19.5, 14., yaw); low = oval(c, 17., 11.5, yaw); core = oval(c + (1.2, 1.), 14., 7.6, yaw); base = g + 112
    for O, a, b in ((ring, base, g + 132.2), (core, g + 126, g + 139.4)):
        for w in T5.edges(O): s.blank("whitedrum", w, a, b, 999., .1); s.rail("whitedrum", w, np.array([0.]), np.array([w.w]), a, b, -.35, -.3)
    s.cap("deck", low, g + 130.6); s.cap("deck", oval(c, 19.2, 13.7, yaw), g + 130.2); s.cap("darkdeck", grow(core, -.3), g + 136.6); u = np.array([math.cos(yaw), math.sin(yaw)]); v = np.array([-u[1], u[0]]); r = np.random.default_rng(4)
    for a, b, lx, ly, h, k in ((7.6, 0, 2.6, 11, 2.2, "plant"), (4.4, 0, 2.6, 11, 2.2, "plant"), (-3, 0, 2.2, 9, 2.6, "graph"), (-6, 0, 2.2, 9, 2.4, "graph"), (-10, 1, 3, 5, 2., "alu")): x, y = c + (1.2, 1.) + u * a + v * b; s.box(k, x, y, g + 136.6, g + 136.6 + h, lx, ly, yaw, tone=[*[r.uniform(.8, 1.1)] * 3, 1])
    for t in (-3.4, -1.1, 1.2, 3.5): x, y = c + (1.2, 1.) + u * 1. + v * t; s.drum("whitedrum", x, y, .95, g + 136.6, g + 140.2, 16)
    for t in np.linspace(0, 2 * np.pi, 36, endpoint=False): i = int(t / 2 / np.pi * 48) % 48; s.beam("alu", (*ring[i], g + 132), (*low[i], g + 131.4), .16)
    s.sign("mBank", W[12], W[12].w / 2 - .3, float(top(-60.6)) - 5., 2.5, .75); s.sign("mBank", W[14], 7.5, float(top(-46.)) - 5.5, 2.5, .75)
    s.finish(); T5.clear_all(); print("MENNICA done", flush=True)
