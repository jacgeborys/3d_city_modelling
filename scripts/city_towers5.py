"""Sixth batch, by hand (Blender, in memory; city_aerials.py --real2 after city_towers4).

build()  Mennica Legacy Tower with its slanted crown, the sixteen equal slabs of Osiedle Za Zelazna Brama (one mesh, sixteen objects), the metro pavilion at Patelnia
Measured: outlines (OSM, survey map), heights along roofs (LiDAR 2025), window rhythm (obliques). Inferred: flat layout behind balconies, plant on roofs, balcony depth.
"""
import math
import bmesh
import bpy
import numpy as np
from mathutils import Matrix
import city_build as C
import city_towers2 as B
from city_towers4 import grow, ground, inside
from city_street import Kit, drop_faces, simple, drum
L, Wall, Tower, edges = B.L, B.Wall, B.Tower, B.edges
L["FIN"].update(slabwall=((.33, .335, .33), .85, 0), slabpanel=((.40, .40, .385), .85, 0), slabdark=((.20, .21, .22), .8, 0), winpane=((.040, .052, .062), .10, .35), whitedrum=((.62, .63, .63), .45, .3), slabroof=((.17, .17, .17), .95, 0)); L["GLASS"].update(mennica=(.050, .085, .078))
MENNICA = [(-337.5, 0), (-364, 1.), (-369, 1.2), (-367.3, -8.1), (-369, -8.6), (-356.9, -48.5), (-355.1, -54.3), (-353, -57.3), (-350, -59.9), (-346.7, -61.7), (-342.1, -62.7), (-337.7, -63.1), (-333.2, -62.2), (-324.2, -59.), (-322.1, -51.7), (-334.1, -10.7)]
SLABS = [(226.5, 405.3), (65.6, 309.), (138.2, 530.2), (314.6, 612.7), (381.7, 675.9), (62.4, 459.4), (-291.8, 373.5), (22.1, 176.5), (317., 839.6), (-243.3, 506.2), (-422.4, 465.2), (-505.4, 246.2), (-192.2, 358.), (-365.4, 296.8), (-142.1, 160.), (-296.2, 173.5)]
SLAB_FID = [84180, 123124, 160609, 41034, 41033, 45069, 34431, 7039, 42091, 15822, 130513, 134771, 36667, 153194, 151398, 119262]


def zones_out(fid, test=None):
    for o in [o for o in bpy.data.objects if o.name.startswith(f"LM | Zones {fid}")]:
        if test is None: bpy.data.objects.remove(o)
        else: drop_faces(o, test)


SITES = []


def clear_all():
    """Generated parts of all sites in one pass over the big meshes."""
    boxes = [(P, P.min(0), P.max(0), t) for P, t in SITES]
    def hit(c):
        k = np.zeros(len(c), bool)
        for P, a, b, t in boxes: i = np.flatnonzero((c[:, 0] > a[0]) & (c[:, 0] < b[0]) & (c[:, 1] > a[1]) & (c[:, 1] < b[1]) & (c[:, 2] < t)); k[i[inside(P, c[i])]] = True
        return k
    print("TOWERS5 old faces", {k: drop_faces(bpy.data.objects[k], hit) for k in ("City | walls", "City | trim", "City | detail boxes", "City | roofs", "Real | lidar roofs", "Real | lidar roofs cut", "Real | roof edges", "Fix | walls", "Fix | roofs", "Real | roof plant") if k in bpy.data.objects}, flush=True)
    o = bpy.data.objects.get("Real | roof plant")                               # scattered boxes and chimneys: one point each
    if o and not len(o.data.polygons):
        n = len(o.data.vertices); c = np.empty(n * 3, np.float32); o.data.vertices.foreach_get("co", c); k = np.flatnonzero(hit(c.reshape(-1, 3)))
        if len(k): b = bmesh.new(); b.from_mesh(o.data); b.verts.ensure_lookup_table(); bmesh.ops.delete(b, geom=[b.verts[i] for i in k], context="VERTS"); b.to_mesh(o.data); b.free(); o.data.update()
        print("TOWERS5 old roof boxes", len(k), "of", n, flush=True)


def oval(c, a, b, yaw, n=48, p=2.6):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False); x, y = a * np.sign(np.cos(t)) * abs(np.cos(t)) ** (2 / p), b * np.sign(np.sin(t)) * abs(np.sin(t)) ** (2 / p); return np.c_[c[0] + x * math.cos(yaw) - y * math.sin(yaw), c[1] + x * math.sin(yaw) + y * math.cos(yaw)]


def mennica():
    P = np.array(MENNICA); g = ground(P); far = grow(P, 1.5); SITES.append((far, 220)); zones_out(107306, lambda c: inside(far, c) | (c[:, 2] > g + 26))
    s = Tower("Mennica Legacy Tower", 77); s.bulk = True; top = lambda y: g + 115.5 + 23. * np.clip(-y / 62., 0, 1)      # the glass skin ends in one slanting line, low in the north
    for w in edges(P): s.curtain(w, g - .5, g + 139, 3.75, 1.4, "mennica", top=lambda x, w=w: top(w.at(np.asarray(x, float), 0., 0.)[..., 1]), mull=("graph", .08, .42), ledge=("graph", .30, .10), sill=0, lit=.2, blind=.12)
    Q = grow(P, -.5); s.cap("darkdeck", Q, top(Q[:, 1]) - 2.6); yaw = math.atan2(-41., 12.); c = np.array([-341.5, -41.])
    ring = oval(c, 19.5, 14., yaw); low = oval(c, 17., 11.5, yaw); core = oval(c + (1.2, 1.), 14., 7.6, yaw); base = g + 112
    for O, a, b in ((ring, base, g + 132.2), (core, g + 126, g + 139.4)):
        for w in edges(O): s.blank("whitedrum", w, a, b, 999., .1); s.rail("whitedrum", w, np.array([0.]), np.array([w.w]), a, b, -.35, -.3)
    s.cap("deck", low, g + 130.6); s.cap("deck", oval(c, 19.2, 13.7, yaw), g + 130.2); s.cap("darkdeck", grow(core, -.3), g + 136.6); u = np.array([math.cos(yaw), math.sin(yaw)]); v = np.array([-u[1], u[0]]); r = np.random.default_rng(4)
    for a, b, lx, ly, h, k in ((7.6, 0, 2.6, 11, 2.2, "plant"), (4.4, 0, 2.6, 11, 2.2, "plant"), (-3, 0, 2.2, 9, 2.6, "graph"), (-6, 0, 2.2, 9, 2.4, "graph"), (-10, 1, 3, 5, 2., "alu")): x, y = c + (1.2, 1.) + u * a + v * b; s.box(k, x, y, g + 136.6, g + 136.6 + h, lx, ly, yaw, tone=[*[r.uniform(.8, 1.1)] * 3, 1])
    for t in (-3.4, -1.1, 1.2, 3.5): x, y = c + (1.2, 1.) + u * 1. + v * t; s.drum("whitedrum", x, y, .95, g + 136.6, g + 140.2, 16)
    for t in np.linspace(0, 2 * np.pi, 36, endpoint=False): i = int(t / 2 / np.pi * 48) % 48; s.beam("alu", (*ring[i], g + 132), (*low[i], g + 131.4), .16)
    s.finish()


def slab():
    """One slab, 88 x 15.4 m, along x round the origin."""
    s = Tower("Zelazna Brama 1", 16); s.bulk = True; H, D, M = 44.2, 7.7, 20.5; P = np.array([(-H, -D), (H, -D), (H, D), (-H, D)]); f0, st, n = 3.3, 2.71, 16; ztop = f0 + st * n; r = np.random.default_rng(16)
    for k, w in enumerate(edges(P)):
        s.blank("slabwall", w, -1., ztop + .7, 999., .0); one = np.array([0.]); full = np.array([w.w])
        if k % 2:                                                               # blind end wall with one column of windows
            for i in range(n): z = f0 + st * i; s.pane("winpane", w, np.array([w.w / 2 - .7]), np.array([w.w / 2 + .7]), *[np.array([z + .9])] * 2, *[np.array([z + 2.3])] * 2, .03); s.pane("slabdark", w, one, full, *[np.array([z])] * 2, *[np.array([z + .05])] * 2, .02)
            continue
        s.rail("slabdark", w, one + .4, full - .4, 0., 2.6, -.4, .03); x = np.arange(1.2, w.w, 5.5); s.post("slabwall", w, x, -1., np.full(len(x), f0), .7, 0., .2); pitch = 5.5
        stairs = (22.6, 60.2); X = [q for a, b in ((1.1, 21.6), (27.2, 59.8), (65.4, w.w - 1.)) for q in a + (b - a - pitch * int((b - a) / pitch)) / 2 + pitch * np.arange(int((b - a) / pitch))]; X = np.array(X)
        for i in range(n):
            z = f0 + st * i; q = lambda a, b, lo, hi, key, d, x=X: s.pane(key, w, x + a, x + b, np.full(len(x), z + lo), np.full(len(x), z + lo), np.full(len(x), z + hi), np.full(len(x), z + hi), d)
            q(.1, 2.75, .12, 2.42, "slabdark", .03); q(.2, 1.35, .75, 2.32, "winpane", .05); q(1.5, 2.6, .15, 2.32, "winpane", .05); q(3.55, 4.45, .95, 2.3, "winpane", .04); q(3., 5.35, .1, 2.6, "slabpanel", .025)
            s.rail("slabwall", w, X + .0, X + 2.85, z - .02, z + .14, 0., 1.15); tone = [*[r.uniform(.9, 1.06)] * 3, 1]; s.rail("slabpanel", w, X + .0, X + 2.85, z + .14, z + 1.02, 1.06, 1.15, tone)
            s.post("slabwall", w, X + .04, z, np.full(len(X), z + st - .1), .10, 0., 1.12); s.post("slabwall", w, X + 2.82, z, np.full(len(X), z + st - .1), .10, 0., 1.12)
            for a in stairs: s.pane("winpane", w, np.array([a + .2]), np.array([a + 1.5]), *[np.array([z + .9])] * 2, *[np.array([z + 2.3])] * 2, .04)
        for a in stairs: s.pane("slabdark", w, np.array([a + 4.]), np.array([a + 4.9]), *[np.array([0.])] * 2, *[np.array([ztop])] * 2, .03)
    s.cap("slabroof", P, ztop + .1); R = np.array([(-M, -D + .25), (M, -D + .25), (M, D - .25), (-M, D - .25)])
    for k, w in enumerate(edges(R)):                                            # the raised middle with its low technical storey
        s.blank("slabwall", w, ztop, ztop + 4., 999., .0)
        if k % 2 == 0: x = np.arange(1.6, w.w - 1.5, 2.6); s.pane("winpane", w, x, x + .8, *[np.full(len(x), ztop + 1.5)] * 2, *[np.full(len(x), ztop + 2.2)] * 2, .03)
    s.cap("slabroof", R, ztop + 3.7)
    for x in np.arange(-41, 42, 4.6):
        for y in (-1.6, 1.6): z = ztop + (3.7 if abs(x) < M else .1); s.box("slabwall", x + r.uniform(-.8, .8), y, z, z + 1.1, 2.4 if r.random() < .6 else 1.2, .8, 0.)
    s.finish(); return next(o for o in bpy.data.objects if o.name.startswith("LM | Zelazna Brama 1"))


def slabs():
    o = slab(); a = math.radians(106); u, v = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
    for i, (c, fid) in enumerate(zip(SLABS, SLAB_FID)):
        c = np.array(c); P = np.array([c - u * 44.2 - v * 7.7, c + u * 44.2 - v * 7.7, c + u * 44.2 + v * 7.7, c - u * 44.2 + v * 7.7]); g = ground(P); zones_out(fid); SITES.append((grow(P, 1.6), g + 62)); q = o if i == 0 else bpy.data.objects.new(f"LM | Zelazna Brama {i + 1}", o.data)
        if i: bpy.context.scene.collection.objects.link(q)
        q.matrix_world = Matrix.Translation((*c, g)) @ Matrix.Rotation(a, 4, "Z")
    print("TOWERS5 slabs", len(SLABS), "faces each", len(o.data.polygons), flush=True)


BAR = [(836., -261.8), (841.2, -271.3), (877.7, -252.1), (873., -242.8)]; WING = [(855.6, -263.6), (862.5, -276.7), (869.8, -273.), (863., -259.8)]; VAULTS = [((845.1, -269.), (852., -282.9), 3.8), ((873.9, -254.), (881., -268.1), 3.8)]


def patelnia():
    """Metro Centrum: a flat pavilion let into the bank, a shop wing and two glass vaults over the stairs, all on the sunken square."""
    P = np.array(BAR + WING); O = np.array([(834, -261), (850, -286), (886, -267), (874, -240)]); SITES.append((O, 40)); lo, hi = -4.2, .15; K = Kit()
    M = dict(roof=simple("Patelnia | roof", (.085, .083, .08), .95), wall=simple("Patelnia | wall", (.60, .60, .58), .8), blue=simple("Patelnia | blue", (.035, .12, .27), .45), shop=simple("Patelnia | shop", (.03, .035, .04), .12), lift=simple("Patelnia | lift", (.40, .31, .27), .8), board=simple("Patelnia | board", (.36, .30, .20), .7), panel=simple("Patelnia | panel", (.05, .09, .20), .6), glass=drum())
    M["glass"] = M["glass"].copy(); M["glass"].name = "Patelnia | vault glass"; b = M["glass"].node_tree.nodes.get("Principled BSDF")
    if b: b.inputs["Base Color"].default_value = (.26, .32, .33, 1); b.inputs["Alpha"].default_value = .45
    def prism(Q, z0, z1, side, top):
        Q = np.array(Q, float); a = np.cross(Q, np.roll(Q, -1, 0)).sum(); Q = Q if a > 0 else Q[::-1]; n = len(Q)
        K.add([(*q, z0) for q in Q] + [(*q, z1) for q in Q], [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], side); K.add([(*q, z1) for q in Q], [tuple(range(n))], top)
    def bar(p, q, wide, z0, z1, key): p, q = np.array(p, float), np.array(q, float); u = (q - p) / np.hypot(*(q - p)); m = np.array([-u[1], u[0]]) * wide / 2; prism([p - m, q - m, q + m, p + m], z0, z1, key, key)
    for Q in (BAR, WING):
        prism(Q, lo, hi, "wall", "roof")
        for p, q in zip(Q, Q[1:] + Q[:1]): bar(p, q, .28, hi - .1, hi + .5, "wall"); bar(p, q, .34, hi + .5, hi + .62, "blue")
    a, b_ = np.array(BAR[1]), np.array(BAR[2]); u = (b_ - a) / np.hypot(*(b_ - a)); m = np.array([u[1], -u[0]])
    for s0, s1 in ((9.2, 15.4), (24.4, 31.)): bar(a + u * s0 + m * .12, a + u * s1 + m * .12, .2, lo, -1.6, "shop"); bar(a + u * s0 + m * .16, a + u * s1 + m * .16, .24, -1.5, -.3, "board")      # shop fronts to the square
    W = [np.array(q) for q in WING]
    for p, q in zip(W[:3], W[1:4]): d = (q - p) / np.hypot(*(q - p)); o = np.array([d[1], -d[0]]); o = o if (o @ (np.mean([p, q], 0) - np.mean(W, 0))) > 0 else -o; bar(p + d * .6 + o * .1, q - d * .6 + o * .1, .18, lo, -1.5, "shop"); bar(p + d * .2 + o * .14, q - d * .2 + o * .14, .22, -1.4, -.2, "panel")
    for p, q, r in VAULTS:                                                      # half cylinders of glass on blue ribs
        p, q = np.array(p), np.array(q); d = (q - p) / np.hypot(*(q - p)); e = np.array([-d[1], d[0]]); n, l = 14, np.hypot(*(q - p)); t = np.linspace(0, np.pi, n + 1); arc = lambda s, k=1.: np.array([(*(p + d * s + e * r * k * math.cos(x)), lo + (r + .9) * k * math.sin(x)) for x in t])
        A, Z = arc(0.), arc(l); K.add(np.vstack([A, Z]), [(i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)], "glass")
        for s in np.linspace(0, l, 9): K.tube(arc(s, 1.01), .07, "blue", 5, False)
        for i in range(0, n + 1, 2): K.tube([tuple(A[i]), tuple(Z[i])], .045, "blue", 4, False)
        for i in range(2, n - 1, 2): K.tube([(*Z[i][:2], lo + 2.6), tuple(Z[i])], .04, "blue", 4, False) if Z[i][2] > lo + 2.7 else None
        K.tube([(*(q + e * r), lo + 2.6), (*(q - e * r), lo + 2.6)], .08, "blue", 5, False); void = [(*(p + d * 2 + e * (r - .4)), lo + .05), (*(p + d * 2 - e * (r - .4)), lo + .05), (*(q - d * 2.5 - e * (r - .4)), lo + .05), (*(q - d * 2.5 + e * (r - .4)), lo + .05)]; K.add(void, [(0, 1, 2, 3)], "shop")      # stairs going down, seen as a dark well
    for x, y in ((845.8, -259.6), (864.6, -249.9)): c = np.array([x, y]); w = m * 1.3; h = u * 1.3; prism([c - w - h, c + w - h, c + w + h, c - w + h], hi, 4.6, "lift", "roof"); [bar(p, q, .3, 4.5, 5., "blue") for p, q in ((c - w - h, c + w - h), (c + w - h, c + w + h), (c + w + h, c - w + h), (c - w + h, c - w - h))]
    bar((848.6, -255.6), (861.4, -249.1), .4, 1.2, 4.4, "panel"); [bar((848.6 + 12.8 * k, -255.6 + 6.5 * k), (848.8 + 12.8 * k, -255.5 + 6.5 * k), .2, hi, 1.3, "blue") for k in (.05, .35, .65, .95)]
    p, q = np.array([853.9, -252.9]), np.array([858.6, -261.8]); d = (q - p) / np.hypot(*(q - p)); e = np.array([-d[1], d[0]]); t = np.linspace(0, np.pi, 9); A = np.array([(*(p + e * 1.3 * math.cos(x)), hi + 1.3 * math.sin(x)) for x in t]); Z = A + (*(q - p), 0); K.add(np.vstack([A, Z]), [(i, i + 1, 10 + i, 9 + i) for i in range(8)], "glass")
    for R in ([(881.3, -241.5), (889.4, -267.), (887.2, -276.), (892.2, -297.8)], [(892., -298.4), (886., -298.6), (878., -300.4), (870., -301.4), (861., -299.6), (852., -298.), (840., -298.4)]):
        for i, (p, q) in enumerate(zip(R, R[1:])): bar(p, q, .4, lo - .5, -.1 if len(R) == 4 else -.9, "wall" if i % 2 or len(R) == 4 else "board")      # retaining walls, the southern one painted
    K.mesh("LM | Patelnia", M)


def build():
    L["MATS"].update({k[5:]: bpy.data.materials[k] for k in [m.name for m in bpy.data.materials] if k.startswith("LM | ") and "." not in k[-4:]}); mennica(); slabs(); patelnia(); clear_all()
