"""Street level detail for one place (Blender): clean ground, kerbs, paint, tracks, planted beds, furniture, wires, trams and people from street.json (city_street_data.py).

  import city_street; city_street.build("dmowski")      after city_ground_mat.marks() and city_cars.still()
Outlines and positions are mapped or measured, see city_street_data.py. Shapes and sizes of furniture, wires, planting, stairs below ground, trams and people are inferred.
"""
import json, math
import bpy
import numpy as np
from mathutils import Vector, geometry
from mathutils.bvhtree import BVHTree
import city_build as C
from city_build import D, N, material, mix, ramp, scale, simple, split, vec
PLACE = {"dmowski": dict(trams=(((913., -266.), 40., 6), ((992., -313.), 32., 5)), shops=True, extra="rotunda"), "onz": dict(trams=(((45., -62.), 32., 5), ((-72., -22.), 32., 5)), shops=False, extra=None)}
KERB = .12; RAW = C.ROOT / "data/raw/scans"


# ---------------------------------------------------------------- materials
def scanned(name, scan, size, colour, spread=.12, rough=.9, bump=.6, gain=.8, grid=0., turn=0., wet=0.):
    """Scanned colour contrast, relief and roughness on a chosen colour, laid out in metres on the ground plane."""
    m, put = material(name); x, y, z = split(N(N.node("ShaderNodeNewGeometry").outputs["Position"])); c, s = math.cos(turn), math.sin(turn); u, v = x * c + y * s, y * c - x * s; p = vec(u / size, v / size, 0.)
    def tex(k):
        f = next(RAW.glob(f"{scan}/*_{k}.jpg"), None)
        if not f: return None
        im = bpy.data.images.load(str(f), check_existing=True)
        if k != "Color": im.colorspace_settings.name = "Non-Color"
        return N(N.node("ShaderNodeTexImage", [p], image=im).outputs[0])
    import city_scans; tone = city_scans.scan(scan, u, v, size, gain); q = N(N.node("ShaderNodeTexNoise", {"Vector": vec(x, y, 0.), "Scale": .16, "Detail": 5.}).outputs[0]); w = N(N.node("ShaderNodeTexNoise", {"Vector": vec(x, y, 0.), "Scale": .9, "Detail": 4.}).outputs[0])
    col = scale(vec(*colour), tone * ramp(q, .3, .7, 1 - spread, 1 + spread) * ramp(w, .3, .7, .95, 1.05))
    if grid:                                                                    # slabs: joints and a tone of their own
        a, b = u / grid, v / grid; t, _ = C.rand(a.floor(), b.floor(), 2.); j = N.m("MINIMUM", N.m("PINGPONG", a, .5), N.m("PINGPONG", b, .5)); col = scale(col, ramp(t, 0., 1., .86, 1.12) * ramp(j, .006, .014, .55, 1.))
    k = dict(Base_Color=col, Roughness=rough - wet * ramp(q, .45, .7, 0., 1.)); n = tex("NormalGL")
    if n is not None: k["Normal"] = N(N.node("ShaderNodeNormalMap", {"Color": n, "Strength": bump}).outputs[0])
    return put(**k)


def paint_mat():
    """Road paint, worn through to the asphalt in places."""
    m, put = material("Street | paint"); x, y, z = split(N(N.node("ShaderNodeNewGeometry").outputs["Position"])); a = N(N.node("ShaderNodeTexNoise", {"Vector": vec(x, y, 0.), "Scale": 9., "Detail": 6., "Roughness": .75}).outputs[0]); b = N(N.node("ShaderNodeTexNoise", {"Vector": vec(x, y, 0.), "Scale": .35, "Detail": 3.}).outputs[0])
    return put(Base_Color=mix(ramp(a + b * .5, .92, .80), (.17, .17, .17), (.66, .66, .63)), Roughness=.62)


# ---------------------------------------------------------------- one mesh made of many simple solids
class Kit:
    def __init__(s): s.v, s.f, s.k, s.m, s.n, s.sm = [], [], [], [], 0, []
    def add(s, v, faces, m, smooth=False):
        v = np.asarray(v, float).reshape(-1, 3); s.v.append(v); mi = s.m.index(m) if m in s.m else (s.m.append(m) or len(s.m) - 1)
        for f in faces: s.f.append(np.asarray(f) + s.n); s.k.append(mi); s.sm.append(smooth)
        s.n += len(v)
    def box(s, at, size, m, yaw=0.): s.add(C.boxes([at], [size], yaw)[0], C.BOX, m)
    def tube(s, P, r, m, k=8, cap=True):
        """Round bar through the points P; r one radius or one for each point."""
        P = np.asarray(P, float); r = np.broadcast_to(r, len(P)); d = np.gradient(P, axis=0); d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]; up = np.where(abs(d[:, 2:]) > .9, [[1., 0, 0]], [[0, 0, 1.]]); a = np.cross(d, up); a /= np.linalg.norm(a, axis=1)[:, None]; b = np.cross(d, a); t = np.linspace(0, 2 * np.pi, k, endpoint=False)
        v = P[:, None] + r[:, None, None] * (np.cos(t)[None, :, None] * a[:, None] + np.sin(t)[None, :, None] * b[:, None]); n = len(P); i, j = np.meshgrid(np.arange(n - 1), np.arange(k), indexing="ij"); e = (j + 1) % k; s.add(v, np.stack([i * k + j, (i + 1) * k + j, (i + 1) * k + e, i * k + e], -1).reshape(-1, 4), m, True)
        if cap: s.add(v[[0, -1]], [np.arange(k), np.arange(k, 2 * k)[::-1]], m)
    def loft(s, S, m, k=10, at=(0, 0, 0), yaw=0.):
        """Rings (x, y, z, half width along, half width across) stacked upwards."""
        t = np.linspace(0, 2 * np.pi, k, endpoint=False); v = np.array([[(x + a * np.cos(q), y + b * np.sin(q), z) for q in t] for x, y, z, a, b in S]).reshape(-1, 3); c, w = math.cos(yaw), math.sin(yaw); v = np.c_[v[:, 0] * c - v[:, 1] * w, v[:, 0] * w + v[:, 1] * c, v[:, 2]] + at; n = len(S)
        s.add(v, [(i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j) for i in range(n - 1) for j in range(k)] + [tuple(range((n - 1) * k, n * k))], m, True)
    def mesh(s, name, mats):
        if not s.f: return
        ob = C.mesh(name, np.vstack(s.v), [len(f) for f in s.f], np.concatenate(s.f), [mats[m] for m in s.m], s.k); ob.data.polygons.foreach_set("use_smooth", s.sm); return ob


# ---------------------------------------------------------------- ground
def poly_mask(P, rings_, box, r):
    """Raster of polygons with holes (r metres a cell), even-odd rule by scan lines."""
    x0, y0, x1, y1 = box; w, h = int((x1 - x0) / r), int((y1 - y0) / r); M = np.zeros((h, w), bool); ys = y0 + (np.arange(h) + .5) * r
    for rings in rings_:
        X = [];
        for q in rings:
            a = np.asarray(q); b = np.roll(a, -1, 0)
            for (ax, ay), (bx, by) in zip(a, b):
                if ay == by: continue
                lo, hi = (ay, by) if ay < by else (by, ay); i0, i1 = max(0, int(math.ceil((lo - y0) / r - .5))), min(h, int(math.ceil((hi - y0) / r - .5)))
                if i1 > i0: i = np.arange(i0, i1); X.append(np.c_[i, ax + (ys[i] - ay) * (bx - ax) / (by - ay)])
        if not X: continue
        X = np.vstack(X); X = X[np.lexsort((X[:, 1], X[:, 0]))]
        for i, u, v in zip(X[::2, 0].astype(int), X[::2, 1], X[1::2, 1]): a, b = max(0, int(round((u - x0) / r))), min(w, int(round((v - x0) / r))); M[i, a:b] = True
    return M


ORDER = ["island", "grass", "shrub", "cycle_path", "platform", "tar", "track", "stair"]      # later ones win


class Place:
    def __init__(s, name):
        s.name = name; s.light = name.startswith("b_"); s.S = json.loads((D / "streets" / f"{name}.json").read_text()) if s.light else json.loads((D / "street.json").read_text())[name]; s.box = s.S["box"]; x0, y0, x1, y1 = s.box; s.r = .2 if s.light else .1; s.stairs = []; s.hole = s.S.get("hole", []); s.cache = D / "streets" / f"cache_{name}.npz"
        if s.light: s.S.update({k: [] for k in ("rack", "bollard", "bin", "advert", "bench", "hydrant", "fence", "wall", "steps", "people")})      # blocks between the detailed places: surfaces, paint, lamps, signals, stops
        s.gx, s.gy = np.arange(x0 - 4, x1 + 5), np.arange(y0 - 4, y1 + 5)
        if bpy.context.scene.get("ready"): q = np.load(s.cache); s.Z, s.lab, s.r = q["Z"], q["lab"], .2; s.gold = np.zeros_like(s.lab, bool); return
        for ax, ay, bx, by in s.S["steps"]: a, b = np.array([ax, ay]), np.array([bx, by]); u = (b - a) / np.hypot(*(b - a)); n = np.array([-u[1], u[0]]) * 1.75; s.stairs.append((a, b, u, n));
        s.S["stair"] = [[[(p).tolist() for p in (a - n, b - n, b + n, a + n)]] for a, b, u, n in s.stairs]; h, w = int((y1 - y0) / s.r), int((x1 - x0) / s.r); s.lab = np.zeros((h, w), np.uint8)
        for i, k in enumerate(ORDER): s.lab[poly_mask(None, s.S[k], s.box, s.r)] = i + 1
        for k, i in (("lawn", 2), ("bare", 9)): m = poly_mask(None, s.S.get(k, []), s.box, s.r); s.lab[m & (s.lab == 0)] = i
        s.gold = poly_mask(None, s.S.get("yellow", []), s.box, s.r); s.heights()
    def yellow(s, x, y): i = np.clip(((np.asarray(y) - s.box[1]) / s.r).astype(int), 0, s.lab.shape[0] - 1); j = np.clip(((np.asarray(x) - s.box[0]) / s.r).astype(int), 0, s.lab.shape[1] - 1); return s.gold[i, j]
    def at(s, x, y): i = np.clip(((np.asarray(y) - s.box[1]) / s.r).astype(int), 0, s.lab.shape[0] - 1); j = np.clip(((np.asarray(x) - s.box[0]) / s.r).astype(int), 0, s.lab.shape[1] - 1); return s.lab[i, j]
    def heights(s):
        """Terrain on a 1 m grid, read from the ground mesh and calmed: streets are smooth, the laser ground is not."""
        x0, y0, x1, y1 = s.box; done = bpy.context.scene.get("ready"); L = [q for q in bpy.data.objects if q.name.startswith("Street | ground") and abs(np.mean([v[0] for v in q.bound_box]) - (x0 + x1) / 2) < 60] if done else []; o = L[0] if L else bpy.data.objects["City | ground"]; me = o.data; v = C_get(me.vertices, "co", 3); me.calc_loop_triangles(); t = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", t); t = t.reshape(-1, 3); c = v[t].mean(1); t = t[(c[:, 0] > x0 - 40) & (c[:, 0] < x1 + 40) & (c[:, 1] > y0 - 40) & (c[:, 1] < y1 + 40)]
        used, i = np.unique(t, return_inverse=True); tree = BVHTree.FromPolygons(v[used].tolist(), i.reshape(-1, 3).tolist()); s.gx, s.gy = np.arange(x0 - 4, x1 + 5), np.arange(y0 - 4, y1 + 5); Z = np.full((len(s.gy), len(s.gx)), np.nan); d = Vector((0, 0, -1))
        for a, y in enumerate(s.gy):
            for b, x in enumerate(s.gx):
                if s.light and (a % 2 or b % 2): continue
                h = tree.ray_cast(Vector((x + .01, y + .01, 300)), d)[0]; Z[a, b] = h.z if h else np.nan
        if s.light:                                                             # every second metre measured, the rest between
            Z = Z[::2, ::2]; Z = np.where(np.isnan(Z), np.nanmedian(Z), Z); Z = np.stack([np.interp(s.gx, s.gx[::2], q) for q in Z]); Z = np.stack([np.interp(s.gy, s.gy[::2], q) for q in Z.T], 1)
        if L: X, Y = np.meshgrid(s.gx, s.gy); Z -= .03 + np.where(np.isin(s.at(X, Y), (6, 7)), 0., KERB)      # a prepared city: heights back from the finished street
        Z = np.where(np.isnan(Z), np.nanmedian(Z), Z); k = 3; P = np.pad(Z, k, "edge"); W = np.lib.stride_tricks.sliding_window_view(P, (2 * k + 1,) * 2).reshape(*Z.shape, -1); M = np.median(W, 2)
        for _ in range(6): P = np.pad(M, 1, "edge"); M = (P[:-2, 1:-1] + P[2:, 1:-1] + P[1:-1, :-2] + P[1:-1, 2:] + 2 * M) / 6
        s.Z = M; s.raw = Z; print("STREET ground", Z.shape, "smoothing moved it by", np.round(np.percentile(abs(M - Z), [50, 95, 99]), 2), flush=True)
    def z(s, x, y):
        a, b = np.asarray(x, float) - s.gx[0], np.asarray(y, float) - s.gy[0]; i, j = np.clip(np.floor(a).astype(int), 0, len(s.gx) - 2), np.clip(np.floor(b).astype(int), 0, len(s.gy) - 2); f, g = np.clip(a - i, 0, 1), np.clip(b - j, 0, 1); Z = s.Z; return (Z[j, i] * (1 - f) + Z[j, i + 1] * f) * (1 - g) + (Z[j + 1, i] * (1 - f) + Z[j + 1, i + 1] * f) * g + .03
    def top(s, x, y): return s.z(x, y) + np.where(np.isin(s.at(x, y), (6, 7)), 0., KERB)


def C_get(c, k, n): a = np.empty(len(c) * n, np.float32); c.foreach_get(k, a); return a.reshape(-1, n)


def drop_faces(ob, test):
    """Remove the faces whose centre passes the test."""
    import bmesh
    me = ob.data; n = np.empty(len(me.polygons) * 3, np.float32); me.polygons.foreach_get("center", n); k = test(n.reshape(-1, 3)); i = np.flatnonzero(k)
    if not len(i): return 0
    b = bmesh.new(); b.from_mesh(me); b.faces.ensure_lookup_table(); bmesh.ops.delete(b, geom=[b.faces[q] for q in i.tolist()], context="FACES"); b.to_mesh(me); b.free(); return len(i)


def near_any(c, Q, P):
    """Trees that the laser no longer sees, or that would stand on asphalt or rails."""
    x0, y0, x1, y1 = P.box; k = np.flatnonzero((c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 1] > y0) & (c[:, 1] < y1)); out = np.zeros(len(c), bool); out[k] = [np.hypot(*(Q - q[:2]).T).min() < .3 for q in c[k]]; out[k] |= np.isin(P.at(c[k, 0], c[k, 1]), (6, 7, 8)); return out


def drop_points(ob, test):
    import bmesh
    me = ob.data; k = test(C_get(me.vertices, "co", 3))
    if k.any(): b = bmesh.new(); b.from_mesh(me); bmesh.ops.delete(b, geom=[v for v, q in zip(b.verts, k) if q], context="VERTS"); b.to_mesh(me); b.free()
    return int(k.sum())


def ground(P):
    """One triangulation of the whole place with every outline in it; each surface takes its own triangles and level."""
    S = P.S; x0, y0, x1, y1 = P.box; V, E = [], []
    def ring(r):
        r = np.asarray(r, float); q = []
        for a, b in zip(r, np.roll(r, -1, 0)): m = max(1, int(np.hypot(*(b - a)) / (12 if P.light else 5))); q += [a + (b - a) * i / m for i in range(m)]
        k = len(V); V.extend(Vector(p.tolist()) for p in q); E.extend((k + i, k + (i + 1) % len(q)) for i in range(len(q)))
    for k in ORDER + ["bare", "lawn"]: [ring(r) for g in S.get(k, []) for r in g]
    ring([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]); steep = np.abs(np.gradient(P.Z)[0]) + np.abs(np.gradient(P.Z)[1])
    for h in P.hole: a, b, c, d = max(h[0], x0), max(h[1], y0), min(h[2], x1), min(h[3], y1); ring([(a, b), (c, b), (c, d), (a, d)])
    for st, sel in ((8, False), (2, True)) if P.light else ((4, False), (1, True)):
        for y in np.arange(y0 + 2, y1 - 1, st):
            for x in np.arange(x0 + 2, x1 - 1, st):
                if not sel or steep[int(y - P.gy[0]), int(x - P.gx[0])] > .22: V.append(Vector((x + .13, y + .17)))
    v, _, f, _, _, _ = geometry.delaunay_2d_cdt(V, E, [], 0, .004); v = np.array([tuple(p) for p in v]); f = np.array([q for q in f if len(q) == 3]); a, b, c = (v[f[:, i]] for i in range(3)); neg = np.cross(b - a, c - a) < 0; f[neg] = f[neg][:, ::-1]; m = v[f].mean(1); lab = P.at(*m.T); hid = np.zeros(len(f), bool)
    for h in P.hole: hid |= (m[:, 0] > h[0]) & (m[:, 0] < h[2]) & (m[:, 1] > h[1]) & (m[:, 1] < h[3])
    f, lab = f[(lab != 8) & ~hid], lab[(lab != 8) & ~hid]      # stairwells stay open
    low = np.isin(lab, (6, 7)); q = v[f].reshape(-1, 2); z = P.z(*q.T) + np.repeat(np.where(low, 0., KERB) - (lab == 3) * .03 - (lab == 2) * .02, 3); sq = -math.radians(20.6)
    slabs = scanned("Street | slabs", "PavingStones115A", 2., (.205, .199, .188), .13, .82, .5, .6, grid=.5, turn=sq)
    mats = [slabs, slabs, scanned("Street | lawn", "Grass004", 2.2, (.070, .098, .030), .22, .95, 1., .9), scanned("Street | soil", "Grass004", 2.2, (.060, .052, .034), .2, .97, .8, .8), scanned("Street | cycle path", "Asphalt022", 2.4, (.170, .098, .080), .12, .88, .8, .9), scanned("Street | platform", "PavingStones115A", 2., (.245, .238, .225), .12, .8, .5, .5, grid=.8, turn=sq), scanned("Street | asphalt", "Asphalt022", 2.6, (.086, .086, .088), .20, .90, 1.2, 1.2, wet=.25), scanned("Street | track", "Asphalt022", 3.2, (.205, .188, .164), .14, .9, .7, .7, grid=1.5, turn=sq), slabs, scanned("Street | bare ground", "Grass004", 3.1, (.255, .212, .150), .16, .97, .6, .35), scanned("Street | low planting", "Grass004", 1.6, (.040, .068, .020), .32, .95, 1.2, 1.2)]; lab = np.where((lab == 3) & P.light, 10, lab)
    key = np.round(np.c_[q, z] * 200).astype(np.int64); _, i, w = np.unique(key, axis=0, return_index=True, return_inverse=True); ob = C.mesh("Street | ground", np.c_[q, z][i], np.full(len(f), 3), loops=w.ravel(), mats=mats, face_mat=lab)
    if P.light: print("STREET", P.name, len(f), flush=True); return
    inside = lambda c, g=0.: (c[:, 0] > x0 + g) & (c[:, 0] < x1 - g) & (c[:, 1] > y0 + g) & (c[:, 1] < y1 - g); n = {}
    for k in ("City | ground", "Ground | real paint", "Ground | kerbs", "Ground | marks"):
        if k in bpy.data.objects: n[k] = drop_faces(bpy.data.objects[k], lambda c: inside(c, .5 if k == "City | ground" else 0.))
    print("STREET surface", len(f), "replaced", n, flush=True)


def edge(S, P, K):
    """Kerb stones round the asphalt, lowered where people and bicycles cross."""
    low = np.array([np.mean(q, 0) for q in S["paint"][:0]] or [(1e9, 1e9)]); cross = np.array([np.mean(r[0], 0) for r in S["cycle_cross"]] + [(1e9, 1e9)])
    for g in S["tar"]:
        for j, r in enumerate(g):
            r = np.asarray(r); a, b = r, np.roll(r, -1, 0); area = np.cross(a, b).sum(); s = 1. if area > 0 else -1.; s = s if j == 0 else -s
            for p, q in zip(a, b):
                l = np.hypot(*(q - p))
                if l < .02: continue
                m = max(1, int(l / (9 if P.light else 4))); u = (q - p) / l; n = np.array([u[1], -u[0]]) * (1. if j == 0 else -1.) * (1. if area > 0 else -1.) * (1. if j == 0 else -1.); c = (p + q) / 2
                n = n if P.at(*(c + n * .4)) != 6 else -n
                if P.at(*(c + n * .4)) in (6, 7): continue
                for i in range(m):
                    e, f = p + (q - p) * i / m, p + (q - p) * (i + 1) / m; ze, zf = P.z(*e), P.z(*f); h = KERB + .012; K.add([(*e, ze - .05), (*f, zf - .05), (*f, zf + h), (*e, ze + h), (*(f + n * .16), zf + h), (*(e + n * .16), ze + h), (*(f + n * .16), zf - .05), (*(e + n * .16), ze - .05)], [(0, 1, 2, 3), (3, 2, 4, 5), (5, 4, 6, 7)], "kerb")


def flat(P, Q, name, mat, lift):
    """Polygons of paint laid on the road."""
    v, s = [], []
    if not len(Q): return
    for q in Q: q = np.asarray(q, float); q = q if np.cross(q, np.roll(q, -1, 0)).sum() > 0 else q[::-1]; v.append(np.c_[q, P.z(*q.T) + lift]); s.append(len(q))
    ob = C.mesh(name, np.vstack(v), s, mats=[mat]); ob.visible_shadow = False


def track(P, K):
    """Two rails 1435 mm apart and the contact wire above."""
    for l in P.S["tram"]:
        l = np.asarray(l); d = np.gradient(l, axis=0); d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]; n = np.c_[-d[:, 1], d[:, 0]]
        for o in (-.7175, .7175):
            a, b = l + n * (o - .035), l + n * (o + .035); za, zb = P.z(*a.T) + .012, P.z(*b.T) + .012; g0, g1 = l + n * (o + np.sign(-o) * .04), l + n * (o + np.sign(-o) * .085)
            for u, w, zz, m in ((a, b, .012, "rail"), (g0, g1, .009, "groove")): zu, zw = P.z(*u.T) + zz, P.z(*w.T) + zz; K.add(np.vstack([np.c_[u, zu], np.c_[w, zw]]), [(i, i + 1, len(u) + i + 1, len(u) + i) for i in range(len(u) - 1)], m)
        z = P.z(*l.T) + 5.6; K.tube(np.c_[l, z], .011, "wire", 4, False); K.tube(np.c_[l, z + .75], .013, "wire", 4, False)
        for i in range(0, len(l), 2): K.tube([(*l[i], z[i]), (*l[i], z[i] + .75)], .006, "wire", 3, False)


# ---------------------------------------------------------------- furniture
def furniture(P, K, eyes=()):
    S = {k: [q for q in v if min([math.hypot(q[0] - e[0], q[1] - e[1]) for e in eyes if e[2] < 5] or [99]) > 7.] if k in ("rack", "bollard", "bin", "advert", "bench", "stop") else v for k, v in P.S.items()}; rng = np.random.default_rng(5); g = lambda p: float(P.top(p[0], p[1])); T = [np.asarray(l) for l in S["tram"]]; pts = np.vstack(T) if T else np.zeros((0, 2))
    for x, y, a in S["lamp"]:
        z = g((x, y)); c, s = math.cos(a), math.sin(a); K.tube([(x, y, z), (x, y, z + 1.2), (x, y, z + 9.6)], (.10, .10, .055), "mast"); K.tube([(x, y, z + 9.5), (x + c * .5, y + s * .5, z + 9.95), (x + c * 1.9, y + s * 1.9, z + 10.1)], .035, "mast", 6); K.box((x + c * 2.1, y + s * 2.1, z + 10.03), (.75, .26, .10), "mast", a); K.box((x + c * 2.1, y + s * 2.1, z + 10.0), (.6, .2, .03), "lens", a)
    for x, y in S["mast"]:
        z = g((x, y)); K.tube([(x, y, z), (x, y, z + 8.2)], (.15, .10), "mast"); K.box((x, y, z), (.45, .45, .08), "mast")
        near = [l[np.argmin(np.hypot(*(l - (x, y)).T))] for l in T]; near = sorted((p for p in near if np.hypot(*(p - (x, y))) < 16), key=lambda p: np.hypot(*(p - (x, y))))[:2]
        for p in near: K.tube([(x, y, z + 7.6), (*p, float(P.z(*p)) + 6.36)], .008, "wire", 3, False); K.tube([(x, y, z + 5.9), (*p, float(P.z(*p)) + 5.62)], .012, "wire", 3, False)
    def head(x, y, z, a, k=3, pole=False):
        """Lights facing against direction a."""
        c, s = math.cos(a), math.sin(a); K.box((x, y, z), (.16, .30, .32 * k), "black", a); K.box((x + c * .10, y + s * .10, z - .08), (.02, .56, .32 * k + .16), "black", a)
        for i in range(k):
            on = {2: "red", 1: "dim", 0: "dim"}[i] if k == 3 else {1: "red", 0: "dim"}[i]; q = (x - c * .085, y - s * .085, z + .16 + .32 * i); K.tube([q, (q[0] - c * .012, q[1] - s * .012, q[2])], .095, on, 10); K.tube([(q[0], q[1], q[2] + .11), (q[0] - c * .18, q[1] - s * .18, q[2] + .09)], (.09, .085), "black", 6, False)
    for x, y, h, arm in S["signal"]:
        z = g((x, y)); c, s = math.cos(h), math.sin(h); K.tube([(x, y, z), (x, y, z + (6.1 if arm else 3.3))], (.09, .07) if arm else .055, "mast"); head(x - c * .2, y - s * .2, z + 2.2, h); d = -s, c
        n = np.array(d) if P.at(x + d[0] * 2, y + d[1] * 2) == 6 else -np.array(d); K.box((x, y, z + 1.05), (.14, .14, .24), "yellow", h); a2 = math.atan2(-n[1], -n[0]); K.box((x + n[0] * .16, y + n[1] * .16, z + 2.2), (.16, .28, .5), "black", a2)
        if arm: e = np.array([x, y]) + n * arm; K.tube([(x, y, z + 5.7), (*(np.array([x, y]) + n * arm * .5), z + 5.95), (*e, z + 6.0)], (.055, .045, .035), "mast"); head(e[0] - c * .12, e[1] - s * .12, z + 5.2, h)
    for x, y, a in S["bollard"]: z = g((x, y)); K.tube([(x, y, z), (x, y, z + .88), (x, y, z + .95)], (.048, .048, .03), "dark", 8); K.tube([(x, y, z + .74), (x, y, z + .80)], .051, "steel", 8, False)
    for x, y, a in S["bin"]: z = g((x, y)); K.tube([(x, y, z + .06), (x, y, z + .92)], .24, "dark", 12); K.tube([(x, y, z + .92), (x, y, z + 1.0)], (.26, .22), "steel", 12)
    for x, y, a in S["bench"]:
        z = g((x, y)); c, s = math.cos(a), math.sin(a)
        for i in range(4): o = (i - 1.5) * .12; K.box((x + c * o, y + s * o, z + .43), (.10, 1.8, .035), "wood", a)
        for w in (-.7, .7): K.box((x - s * w, y + c * w, z), (.42, .06, .43), "dark", a)
    for x, y, a in S["rack"]:
        for i in range(3):
            o = (i - 1) * .9; q = np.array([x - math.sin(a) * o, y + math.cos(a) * o]); u = np.array([math.cos(a), math.sin(a)]) * .38; z = g(q); K.tube([(*(q - u), z), (*(q - u), z + .68), (*(q - u * .8), z + .78), (*(q + u * .8), z + .78), (*(q + u), z + .68), (*(q + u), z)], .022, "steel", 6)
    for x, y, a in S["advert"]: z = g((x, y)); K.tube([(x, y, z), (x, y, z + .3)], .72, "dark", 20); K.tube([(x, y, z + .3), (x, y, z + 3.0)], .66, "poster", 20); K.tube([(x, y, z + 3.0), (x, y, z + 3.15), (x, y, z + 3.5)], (.78, .78, .2), "dark", 20)
    for x, y, a in S["stop"]: z = g((x, y)); K.tube([(x, y, z), (x, y, z + 3.1)], .04, "steel", 8); K.box((x, y, z + 2.35), (.05, .55, .75), "yellow", a); K.box((x, y, z + 1.2), (.05, .42, .7), "white", a)
    for x, y, a in S["hydrant"]: z = g((x, y)); K.tube([(x, y, z), (x, y, z + .8), (x, y, z + .92)], (.10, .10, .05), "red", 10)
    for r in S["shelter"]:                                                      # glass box open to the road
        q = np.asarray(r[0]); a, b, u, L, W = frame(q)
        if not (2.0 < L < 24 and W < 6): continue
        z = g(a); n = np.array([-u[1], u[0]]); yaw = math.atan2(u[1], u[0]); back = 1. if P.at(*(a - n * (W / 2 + 2.))) in (6, 7) or P.at(*(a - n * (W / 2 + 4.))) in (6, 7) else -1.; K.box((*a, z + 2.42), (L + .3, max(W, 1.5) + .3, .10), "dark", yaw); K.box((*(a + n * back * (W / 2 - .05)), z + .15), (L, .025, 2.2), "glass", yaw)
        for e in np.linspace(-L / 2, L / 2, max(2, int(L / 1.6) + 1)): p = a + u * e + n * back * (W / 2 - .05); K.box((*p, z), (.06, .06, 2.45), "dark", yaw)
        p = a + n * back * (W / 2 - .45); K.box((*p, z + .42), (L * .6, .36, .05), "wood", yaw); K.box((*(p - u * L * .22), z), (.05, .3, .42), "dark", yaw); K.box((*(p + u * L * .22), z), (.05, .3, .42), "dark", yaw); p = a + u * (L / 2 - .05); K.box((*p, z + .25), (.12, max(W, 1.5) - .3, 1.95), "poster", yaw)
    for l in S["fence"]:
        l = np.asarray(l); s = np.r_[0, np.cumsum(np.hypot(*np.diff(l, axis=0).T))]
        if s[-1] < 1: continue
        t = np.linspace(0, s[-1], max(2, int(s[-1] / 1.8) + 1)); q = np.stack([np.interp(t, s, l[:, i]) for i in (0, 1)], 1); z = P.top(*q.T)
        for p, h in zip(q, z): K.tube([(*p, h), (*p, h + 1.08)], .024, "steel", 6, False)
        for h in (1.08, .62, .2): K.tube(np.c_[q, z + h], .02 if h > 1 else .012, "steel", 6, False)


def frame(q):
    """Centre, long axis, length and width of the smallest box round a ring."""
    best = None; h = np.asarray(q)
    for a, b in zip(h, np.roll(h, -1, 0)):
        d = b - a; l = np.hypot(*d)
        if l < .2: continue
        u = d / l; n = np.array([-u[1], u[0]]); s, t = h @ u, h @ n; A = np.ptp(s) * np.ptp(t)
        if best is None or A < best[0]: best = A, u, n, s, t
    _, u, n, s, t = best; c = u * (s.min() + s.max()) / 2 + n * (t.min() + t.max()) / 2; L, W = np.ptp(s), np.ptp(t); return (c, None, u, L, W) if L >= W else (c, None, n, W, L)


def stairs(P, K):
    """Open stairs to the underpass: walls, steps, handrails, a dark passage at the foot (depth from the number of steps, about 3.6 m)."""
    for a, b, u, n in P.stairs:
        z = float(P.top(*(b + u * .4))); L = np.hypot(*(b - a)); m = 24; w = n / 1.75; deep = 3.6
        for i in range(m): p, q = b - u * L * i / m, b - u * L * (i + 1) / m; h = z - deep * (i + 1) / m; K.add([(*(p - n), h), (*(p + n), h), (*(q + n), h), (*(q - n), h), (*(p - n), h + deep / m), (*(p + n), h + deep / m)], [(0, 1, 2, 3), (0, 4, 5, 1)], "step")
        for s in (-1, 1):
            o, i_ = n * s + w * s * .28, n * s; zt = z + .95; e0, e1 = a - u * .25, b
            K.add([(*(e0 + i_), z - deep - .1), (*(e1 + i_), z - deep - .1), (*(e1 + i_), zt), (*(e0 + i_), zt), (*(e0 + o), z - .1), (*(e1 + o), z - .1), (*(e1 + o), zt), (*(e0 + o), zt)], [(0, 1, 2, 3), (4, 5, 6, 7), (3, 2, 6, 7), (1, 5, 6, 2)], "stone"); r = n * s * .93; K.tube([(*(b + r), z + .92), (*(a + r), z - deep + .92)], .024, "steel", 6)
        K.add([(*(a - n), z - 1.1), (*(a + n), z - 1.1), (*(a + n), z + .95), (*(a - n), z + .95), (*(a - n - u * .28), z - .1), (*(a + n - u * .28), z - .1), (*(a + n - u * .28), z + .95), (*(a - n - u * .28), z + .95)], [(0, 1, 2, 3), (4, 5, 6, 7), (3, 2, 6, 7)], "stone"); K.add([(*(a - n), z - deep), (*(a + n), z - deep), (*(a + n), z - 1.1), (*(a - n), z - 1.1)], [(0, 1, 2, 3)], "void")


# ---------------------------------------------------------------- planting
def clump(leaves, seed, spread, flower=0.):
    """A low shrub: leaf quads on a dome."""
    rng = np.random.default_rng(seed); d = rng.normal(size=(leaves, 3)); d[:, 2] = abs(d[:, 2]) * .9 + .05; d /= np.linalg.norm(d, axis=1)[:, None]; c = d * (.45 * rng.uniform(.55, 1., (leaves, 1)) * (1 + .25 * np.sin(d[:, :1] * 5 + seed) * np.cos(d[:, 1:2] * 6))) * (1, 1, 1.25); t = rng.normal(size=(leaves, 3)) + d * .4; a = np.cross(d, t); a /= np.linalg.norm(a, axis=1)[:, None]; b = np.cross(d, a) + d * rng.uniform(-.5, .5, (leaves, 1)); s = rng.uniform(.6, 1.2, (leaves, 1)) * spread
    v = np.stack([c - a * s * .5, c + b * s * -.9, c + a * s * .5, c + b * s * .9], 1); f = np.arange(leaves * 4).reshape(-1, 4); return v.reshape(-1, 3), np.vstack([f[:, :3], f[:, [0, 2, 3]]])


def planting(P, eyes):
    rng = np.random.default_rng(9); x0, y0, x1, y1 = P.box; ob = []; m, put = material("Street | leaves"); c = C.attr("leaf", "Color", "INSTANCER"); x, y, z = split(N(N.node("ShaderNodeNewGeometry").outputs["Position"])); t, _ = C.rand((x * 23).floor(), (y * 23).floor(), (z * 23).floor()); leaf = put(Base_Color=scale(c, ramp(t, 0., 1., .6, 1.4)), Roughness=.7, Subsurface_Weight=0.)
    A = (x1 - x0) * (y1 - y0); p = rng.uniform((x0, y0), (x1, y1), (int(A * 2.1), 2)); l = P.at(*p.T); q = P.at(p[:, 0] + .35, p[:, 1]) + P.at(p[:, 0] - .35, p[:, 1]) + P.at(p[:, 0], p[:, 1] + .35) + P.at(p[:, 0], p[:, 1] - .35); p = p[(l == 3) & (q == 12)]; d = np.min([np.hypot(p[:, 0] - e[0], p[:, 1] - e[1]) for e in eyes], 0)
    patch = np.sin(p[:, 0] * .21 + 1.3 * np.sin(p[:, 1] * .13)) + np.cos(p[:, 1] * .27 + np.sin(p[:, 0] * .11)); col = np.where((patch > .75)[:, None], (.36, .42, .22), np.where((patch < -.8)[:, None], (.44, .40, .30), (.27, .37, .17))) * rng.uniform(.8, 1.2, (len(p), 1)); col[(patch > .2) & (patch < .45)] = (.42, .33, .42); gold = P.yellow(*p.T); col[gold] = np.array([(.70, .62, .10)]) * rng.uniform(.85, 1.1, (int(gold.sum()), 1)); size = rng.uniform(.75, 1.35, (len(p), 1)) * (1, 1, 1) * np.where(patch > .75, 1.15, .85)[:, None]
    for k, (sel, n, s) in enumerate((((d < 45), 420, .045), ((d >= 45) & (d < 130), 130, .085), (d >= 130, 46, .15))):
        if sel.any(): v, f = clump(n, k, s); C.scatter(f"Street | shrubs {k}", v, f, np.c_[p[sel], P.top(*p[sel].T) - .06], size[sel], rng.uniform(0, 6.28, sel.sum()), col[sel], leaf); ob.append(int(sel.sum()))
    near = [e for e in eyes if e[2] < 15]                                       # blades only where they can be seen
    if near:
        e = near[0]; q = np.array(e[:2]) + rng.normal(size=(60000, 2)) * 22; q = q[(P.at(*q.T) == 2) & (q > (x0, y0)).all(1) & (q < (x1, y1)).all(1)]
        if len(q): r = np.random.default_rng(1); n = 26; b = r.uniform(-.16, .16, (n, 2)); w = r.normal(size=(n, 2)) * .05; h = r.uniform(.05, .11, n); o = r.normal(size=(n, 2)); o /= np.hypot(*o.T)[:, None] * 160; v = np.stack([np.c_[b - o, np.zeros(n)], np.c_[b + o, np.zeros(n)], np.c_[b + w, h]], 1).reshape(-1, 3); C.scatter("Street | grass", v, np.arange(n * 3).reshape(-1, 3), np.c_[q, P.top(*q.T) - .02], np.ones((len(q), 3)), rng.uniform(0, 6.28, len(q)), np.array([(.34, .43, .17)]) * rng.uniform(.8, 1.2, (len(q), 1)), leaf); ob.append(len(q))
    print("STREET planting", ob, flush=True)


# ---------------------------------------------------------------- people
SKIN = [(.52, .33, .24), (.58, .39, .29), (.40, .25, .17), (.22, .13, .09)]; HAIR = [(.05, .035, .025), (.10, .06, .035), (.25, .17, .09), (.30, .29, .28), (.02, .02, .02)]
TOPS = [(.03, .035, .05), (.05, .05, .055), (.12, .14, .18), (.35, .32, .27), (.10, .13, .09), (.30, .05, .05), (.55, .54, .51), (.06, .12, .24), (.38, .28, .16), (.20, .20, .21)]; LEGS = [(.035, .045, .08), (.05, .07, .13), (.02, .02, .022), (.16, .14, .11), (.09, .09, .10)]


def person(K, x, y, z, yaw, rng):
    """About 1.6-1.9 m tall, walking or standing, in April clothes."""
    h = rng.normal(1.72, .08) / 1.75; walk = rng.random() < .65; st = rng.uniform(.12, .27) * walk; f = rng.random() < .5; top, leg, hair, skin = (f"{n}{rng.integers(len(L))}" for n, L in (("top", TOPS), ("leg", LEGS), ("hair", HAIR), ("skin", SKIN))); c, s = math.cos(yaw), math.sin(yaw); at = lambda p: (x + (p[0] * c - p[1] * s) * h, y + (p[0] * s + p[1] * c) * h, z + p[2] * h); long_ = rng.random() < .35
    for d, w in ((1, .085), (-1, -.085)):
        kn = (d * st * .55 + .03 * walk, w, .48); ft = (d * st, w, .07 + (.05 if d < 0 and walk else 0)); K.tube([at((0, w, .92)), at(((kn[0]) * .5, w, .70)), at(kn), at(((kn[0] + ft[0]) / 2, w, .28)), at(ft)], np.array([.088, .078, .058, .052, .042]) * h, leg, 8); q = at((ft[0] + .06, w, ft[2] - .07)); K.box(q, (.27 * h, .095 * h, .08 * h), "dark", yaw)
        a = -d * st * .8; w2 = w * 2.45; K.tube([at((0, w2 * .88, 1.42)), at((a * .35 - .02, w2, 1.16)), at((a * .9 + .05, w2 * .98, .94))], np.array([.056, .047, .038]) * h, top, 7); K.tube([at((a * .9 + .05, w2 * .98, .94)), at((a + .08, w2 * .96, .85))], np.array([.034, .026]) * h, skin, 6)
    b = .84 if f else 1.; K.loft([(0, 0, zz * h, p * h, q * h) for zz, p, q in ((.62 if long_ else .86, .12, .165 if long_ else .16), (.95, .115, .165), (1.08, .105, .145 * b), (1.25, .12, .172 * b), (1.38, .115, .195 * b), (1.46, .085, .16 * b), (1.50, .055, .075))], top, 12, (x, y, z), yaw)
    K.loft([(.01, 0, zz * h, p * h, p * h) for zz, p in ((1.46, .05), (1.56, .048))], skin, 8, (x, y, z), yaw); H = [(1.53, .045), (1.57, .075), (1.63, .092), (1.69, .094), (1.74, .075), (1.77, .035)]; K.loft([(.02, 0, zz * h, p * 1.08 * h, p * .85 * h) for zz, p in H], skin, 10, (x, y, z), yaw); K.loft([(-.012, 0, zz * h, p * 1.12 * h, p * .96 * h) for zz, p in (((1.44, .06),) if f and rng.random() < .6 else ()) + ((1.60, .085), (1.67, .102), (1.73, .092), (1.78, .05), (1.79, .02))], hair, 10, (x, y, z), yaw)
    if rng.random() < .4: q = at((-.17, 0, 1.08)); K.box(q, (.15 * h, .27 * h, .38 * h), f"top{rng.integers(len(TOPS))}", yaw)


def people(P, K, eyes):
    rng = np.random.default_rng(21); n = 0
    for x, y, a in P.S["people"]:
        if P.at(x, y) in (2, 3, 8) or min(np.hypot(x - e[0], y - e[1]) for e in eyes) < 15.: continue
        if any(np.hypot(x - r[:2][0], y - r[:2][1]) < .7 for r in P.S["bollard"]): continue
        person(K, x, y, float(P.top(x, y)), a, rng); n += 1
    print("STREET people", n, flush=True)


# ---------------------------------------------------------------- trams
def tram(P, K, line, s0, length=32., parts=5):
    """Low-floor tram in the red and yellow of Warsaw, bent along its track. s0: chainage of its tail."""
    l = np.asarray(line); s = np.r_[0, np.cumsum(np.hypot(*np.diff(l, axis=0).T))]; at = lambda q: np.array([np.interp(q, s, l[:, i]) for i in (0, 1)]); L = length / parts; w = 1.175
    prof = lambda f, d=0.: [(f * w, .32), (f * w, .95), (f * w * 1.0, 1.05), (f * (w - d), 1.06), (f * (w - d - .05), 2.45), (f * (w - .05), 2.46), (f * (w - .08), 2.95), (f * (w - .28), 3.22), (0, 3.28)]
    for i in range(parts):
        a, b = at(s0 + i * L), at(s0 + (i + 1) * L); u = (b - a) / np.hypot(*(b - a)); n = np.array([-u[1], u[0]]); z = float(P.z(*a)), float(P.z(*b)); gap = .22; nose = (i == 0, i == parts - 1); Q = []      # rings along the car, narrower towards a nose
        x = [gap, L - gap]; k = [1., 1.]; lean = [0., 0.]
        if nose[0]: x = [0., .25, 1.1] + x[1:]; k = [.72, .88, 1.] + k[1:]; lean = [.75, .45, .05] + lean[1:]
        if nose[1]: x = x[:-1] + [L - 1.1, L - .25, L]; k = k[:-1] + [1., .88, .72]; lean = lean[:-1] + [-.05, -.45, -.75]
        half = prof(1, .03); full = half + [(-p, q) for p, q in half[-2::-1]]
        for xx, kk, le in zip(x, k, lean): Q.append([(*(a + u * (xx + le * max(0, h - 1.05) / 2.2) + n * p * kk), z[0] + (z[1] - z[0]) * xx / L + h) for p, h in full])
        Q = np.array(Q); m = len(full); band = ["red", "red", "yellow", "tglass", "yellow", "yellow", "roof", "roof"]; band = band + band[::-1]
        for r in range(len(Q) - 1):
            for j in range(m - 1): K.add([Q[r][j], Q[r + 1][j], Q[r + 1][j + 1], Q[r][j + 1]], [(0, 1, 2, 3)], band[j], False)
        for r, e in ((0, nose[0]), (-1, nose[1])):
            q = Q[r]
            for j in range(m // 2): K.add([q[j], q[m - 1 - j], q[m - 2 - j], q[j + 1]], [(0, 1, 2, 3)], band[j] if e else "dark")
        for o in (-1, 1):                                                       # doors, pillars between the panes
            for t in np.arange(1.2 if not nose[0] else 1.9, L - (1.9 if nose[1] else 1.0), 1.45): c = a + u * t + n * o * (w - .045); K.box((*c, z[0] + 1.08), (.07, .05, 1.36), "dark", math.atan2(u[1], u[0]))
            if i % 2 == 0 or parts < 4: c = a + u * L * .55 + n * o * (w + .003); K.box((*c, z[0] + .36), (1.35, .02, 2.05), "tglass", math.atan2(u[1], u[0])); K.box((*c, z[0] + .36), (.05, .035, 2.05), "dark", math.atan2(u[1], u[0]))
        c = (a + b) / 2; yaw = math.atan2(u[1], u[0]); K.box((*c, (z[0] + z[1]) / 2 + 3.2), (L * .62, 1.5, .34), "roof", yaw); K.box((*c, (z[0] + z[1]) / 2 + .08), (min(L * .5, 2.6), 2.0, .3), "dark", yaw)
        if i + 1 < parts: K.box((*b, z[1] + .35), (.46, 2.1, 2.7), "dark", yaw)
        if i == parts // 2: t = c + u * .6; h = (z[0] + z[1]) / 2; K.tube([(*(c - u * .5), h + 3.5), (*(c + u * .7), h + 4.5), (*(c - u * .1), h + 5.55)], .03, "dark", 5); K.tube([(*(c - u * .1 - n * .8), h + 5.57), (*(c - u * .1 + n * .8), h + 5.57)], .025, "dark", 5)
        for e, o, d in ((nose[0], at(s0) + u * .02, -1), (nose[1], at(s0 + length) - u * .02, 1)):
            if e: h = float(P.z(*o)); [K.box((*(o + n * p * .62), h + .62), (.10, .28, .16), "lens" if d > 0 else "red", yaw) for p in (-1, 1)]; K.box((*(o + u * d * -.55), h + 2.62), (.5, 1.3, .26), "amber", yaw)


def trams(P, K):
    """Trams, at Rondo Dmowskiego where the 2025 photo shows them, at Rondo ONZ put at the stops; simulated trams and buses inside the place go."""
    for (x, y), length, parts in PLACE[P.name]["trams"]:
        best = min(P.S["tram"], key=lambda l: np.hypot(*(np.asarray(l) - (x, y)).T).min()); l = np.asarray(best); s = np.r_[0, np.cumsum(np.hypot(*np.diff(l, axis=0).T))]; c = s[np.argmin(np.hypot(*(l - (x, y)).T))]; tram(P, K, l, float(np.clip(c - length / 2, 0, max(0, s[-1] - length))), length, parts)


# ---------------------------------------------------------------- the Rotunda
def rotunda(K):
    """Rotunda of 2019: 48 roof folds, raised ring with a skylight, green glass drum, three white folded canopies. Radii, folds and levels from the 2025 laser points and the oblique photos; floors and mullions as counted, interior inferred."""
    c = np.array([981.65, -263.2]); R, n = 17.5, 48
    for k in ("City | walls", "City | trim", "City | detail boxes", "City | roofs", "Real | lidar roofs", "Real | roof edges", "Ground | contact"):
        if k in bpy.data.objects: drop_faces(bpy.data.objects[k], lambda v: np.hypot(v[:, 0] - c[0], v[:, 1] - c[1]) < 19.)
    z = 0.; z = GROUND(c + (0, -19)) ; t = np.arange(2 * n) * np.pi / n; up = np.arange(2 * n) % 2 == 0; at = lambda r, a, h: np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a), z + h], -1); e = np.roll(np.arange(2 * n), -1)
    o, i = at(np.where(up, R, R - .25), t, np.where(up, 14.45, 11.75)), at(np.full(2 * n, 5.2), t, np.where(up, 10.95, 10.25)); K.add(np.vstack([i, o]), [(j, 2 * n + j, 2 * n + e[j], e[j]) for j in range(2 * n)], "fold"); u = o - (0, 0, .28); K.add(np.vstack([o, u]), [(j, 2 * n + j, 2 * n + e[j], e[j]) for j in range(2 * n)], "foldrim"); K.add(np.vstack([i - (0, 0, .28), u]), [(j, 2 * n + j, 2 * n + e[j], e[j]) for j in range(2 * n)], "foldrim")
    q = np.linspace(0, 2 * np.pi, 72, endpoint=False); f = np.roll(np.arange(72), -1); ring = [at(5.35, q, np.full(72, 10.3)), at(5.35, q, np.full(72, 11.25)), at(3.75, q, np.full(72, 11.4)), at(3.7, q, np.full(72, 11.2))]; [K.add(np.vstack([a, b]), [(j, f[j], 72 + f[j], 72 + j) for j in range(72)], "fold") for a, b in zip(ring[:-1], ring[1:])]; K.add(ring[3], [tuple(range(72))], "tglass"); [K.box((c[0] + d, c[1], z + 11.21), (.06, 2 * math.sqrt(3.7 ** 2 - d * d), .05), "steel") for d in (-2.4, -1.2, 0, 1.2, 2.4)]; [K.box((c[0], c[1] + d, z + 11.21), (2 * math.sqrt(3.7 ** 2 - d * d), .06, .05), "steel") for d in (-2.4, -1.2, 0, 1.2, 2.4)]
    g = 16.35; h = np.where(up, 13.9, 11.7); a, b = at(g, t, np.zeros(2 * n)), at(g, t, h); K.add(np.vstack([a, b]), [(j, e[j], 2 * n + e[j], 2 * n + j) for j in range(2 * n)], "drum")
    for j in range(0, 2 * n, 2): K.box((*(a[j][:2]), z), (.16, .07, 13.7), "drumbar", t[j])                 # mullions, one to a fold
    for hh, w in ((.15, .3), (4.1, .16), (8.0, .16), (11.0, .10)): p, s_ = at(g + .02, q, np.full(72, hh)), at(g + .02, q, np.full(72, hh + w)); K.add(np.vstack([p, s_]), [(j, f[j], 72 + f[j], 72 + j) for j in range(72)], "drumbar")
    for hh in (4.1, 8.0): K.add(at(g - .9, q, np.full(72, hh)), [tuple(range(72))], "slab"); K.add(at(g - .9, q, np.full(72, hh - .35)), [tuple(range(72))], "slab")
    K.tube([(*c, z), (*c, z + 10.2)], 4.6, "core", 40); [K.tube([(*(c + 10.5 * np.array([math.cos(k), math.sin(k)])), z), (*(c + 10.5 * np.array([math.cos(k), math.sin(k)])), z + 10.8)], .32, "slab", 12) for k in np.linspace(0, 2 * np.pi, 16, endpoint=False)]
    for x, y, w in ((964.8, -270.2, 7.), (996.0, -274.6, 7.), (984.5, -245.6, 7.)):                           # canopies over the doors
        d = np.array([x, y]) - c; d /= np.hypot(*d); m = np.array([-d[1], d[0]]); a_, b_ = c + d * (g + .1) - m * w / 2, c + d * (g + .1) + m * w / 2; o_ = c + d * (g + 3.4); v = [(*a_, z + 4.6), (*b_, z + 4.6), (*(o_ + m * w * .42), z + 3.5), (*(o_ - m * w * .42), z + 3.5), (*(c + d * (g + 1.8)), z + 4.9)]; K.add(v, [(0, 3, 4), (3, 2, 4), (2, 1, 4), (1, 0, 4), (0, 1, 2, 3)], "fold"); K.box((*(c + d * (g + .06)), z), (.12, 3.2, 3.), "tglass", math.atan2(d[1], d[0])); [K.box((*(c + d * (g + .1) + m * i_), z), (.14, .08, 3.05), "drumbar", math.atan2(d[1], d[0])) for i_ in (-1.6, -.55, .55, 1.6)]


# ---------------------------------------------------------------- shops
TRADE = ["KAWIARNIA", "PIEKARNIA", "KSIĘGARNIA", "APTEKA", "OPTYK", "KWIATY", "BAR MLECZNY", "OBUWIE", "FRYZJER", "DELIKATESY", "ZEGARKI", "PAPIERNIA", "LODY", "ANTYKWARIAT", "PIEROGARNIA", "ROWERY"]


def shops(P, K, eyes):
    """Shop windows, doors, fascias with trades instead of names and some awnings along street fronts of the generated buildings (all invented)."""
    o = bpy.data.objects["City | walls"]; me = o.data; ls = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("loop_total", ls); st = np.r_[0, np.cumsum(ls)[:-1]]; vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", vi); v = C_get(me.vertices, "co", 3); q = v[vi[st[ls == 4][:, None] + np.arange(4)]]; x0, y0, x1, y1 = P.box; m = q.mean(1); q = q[(m[:, 0] > x0) & (m[:, 0] < x1) & (m[:, 1] > y0) & (m[:, 1] < y1)]; rng = np.random.default_rng(14); n = 0; T = []; words = [TRADE[k] for _ in range(40) for k in rng.permutation(len(TRADE))]
    for w in q:
        i = np.argsort(w[:, 2]); a, b = w[i[0], :2].astype(float), w[i[1], :2].astype(float); L = np.hypot(*(b - a)); base, top = w[:, 2].min(), w[:, 2].max()
        if L < 7 or top - base < 9: continue
        u = (b - a) / L; d = np.array([-u[1], u[0]]); c = (a + b) / 2; out = [np.mean([P.at(*(a + u * L * f + d * s * r)) != 9 for f in (.2, .5, .8) for r in (2, 5)]) for s in (1, -1)]; tar = [min((r for r in range(3, 26) if P.at(*(c + d * s * r)) in (6, 5)), default=99) for s in (1, -1)]; s = 1 if tar[0] < tar[1] else -1; g = float(P.top(*(c + d * s * 1.5)))
        if min(tar) > 22 or np.hypot(*(c - (981, -263))) < 24 or abs(base - g) > 3 or min(np.hypot(*(c - e[:2])) for e in eyes) > 230: continue
        d = d * s; yaw = math.atan2(u[1], u[0]); k = max(1, int(round(L / 7.5))); W = L / k; H = 3.75; n += 1
        for j in range(k):
            p = a + u * W * (j + .5); z = float(P.top(*(p + d * 1.))); f = lambda t, r: p + u * t + d * r; K.box((*f(0, .04), z + .02), (W - .25, .14, .42), "shopbase", yaw); K.box((*f(0, .03), z + .44), (W - .5, .06, 2.55), "shop", yaw); door = rng.choice([-1, 1]) * (W / 2 - 1.2); K.box((*f(door, .08), z + .05), (1.25, .07, 2.5), "shop", yaw)
            for t in [-W / 2 + .2, W / 2 - .2, door - .65, door + .65] + list(np.arange(-W / 2 + 1.7, W / 2 - 1, 1.6)): K.box((*f(t, .08), z + .05), (.07, .12, 2.95), "dark", yaw)
            K.box((*f(0, .06), z + 2.5), (W - .3, .13, .07), "dark", yaw); K.box((*f(0, .12), z + 3.02), (W - .3, .22, .62), f"sign{rng.integers(6)}", yaw); T.append((f(0, .245), z + 3.17, math.atan2(-d[0], d[1]) if False else yaw if np.cross(u, d) < 0 else yaw + math.pi, words[len(T)], W)); K.box((*f(W / 2, .08), z), (.45, .2, H), "stone", yaw)
            if rng.random() < .35: c_ = f"sign{rng.integers(6)}"; e0, e1 = -W / 2 + .3, W / 2 - .3; K.add([(*f(e0, .2), z + 3.0), (*f(e1, .2), z + 3.0), (*f(e1, 1.5), z + 2.45), (*f(e0, 1.5), z + 2.45), (*f(e1, 1.5), z + 2.25), (*f(e0, 1.5), z + 2.25)], [(0, 1, 2, 3), (3, 2, 4, 5)], c_)
    dg = None; mat = simple("Street | sign letters", (.80, .79, .74), .4, emit=(1, .95, .85), base=.12); V, F, k0 = [], [], 0; done = {}
    for p, z, yaw, word, W in T:                                                # letters as one flat mesh
        if word not in done:
            cu = bpy.data.curves.new("Street | word", "FONT"); cu.body = word; cu.size = .52; cu.align_x = "CENTER"; cu.resolution_u = 2; ob = bpy.data.objects.new("Street | word", cu); bpy.context.scene.collection.objects.link(ob); dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg)); me.calc_loop_triangles(); done[word] = (C_get(me.vertices, "co", 3)[:, :2].astype(float), np.array([t.vertices[:] for t in me.loop_triangles])); bpy.data.objects.remove(ob); bpy.data.curves.remove(cu); bpy.data.meshes.remove(me)
        q, f = done[word]; w = min(1., (W - 1.) / max(np.ptp(q[:, 0]), .1)); c, s = math.cos(yaw), math.sin(yaw); V.append(np.c_[p[0] + q[:, 0] * w * c, p[1] + q[:, 0] * w * s, z + q[:, 1] * w]); F.append(f + k0); k0 += len(q)
    if V: F = np.vstack(F); C.mesh("Street | words", np.vstack(V), np.full(len(F), 3), F, [mat])
    print("STREET shop fronts", n, "signs", len(T), flush=True)


# ---------------------------------------------------------------- all together
def mats():
    s = lambda n, c, r=.6, m=0., **k: simple("Street | " + n, c, r, m, **k); M = dict(kerb=scanned("Street | kerb", "PavingStones115A", 3., (.30, .296, .285), .08, .85, .15, .2), rail=s("rail", (.35, .34, .33), .28, .9), groove=s("groove", (.02, .02, .02), .9), wire=s("wire", (.03, .03, .032), .5), mast=s("mast", (.17, .18, .19), .45, .6), dark=s("dark", (.035, .037, .042), .5, .3), steel=s("steel", (.42, .43, .44), .35, .8), black=s("black", (.014, .014, .016), .45), white=s("white", (.72, .72, .70), .5), yellow=s("yellow", (.72, .46, .035), .38), roof=s("tram roof", (.33, .34, .35), .6), stone=scanned("Street | stone", "Plaster001", 2., (.36, .345, .32), .1, .8, .3, .5), step=scanned("Street | step", "PavingStones115A", 2., (.30, .29, .275), .1, .8, .2, .3), void=s("void", (.012, .012, .013), .9), wood=s("wood", (.26, .15, .075), .6), lens=s("lens", (.75, .75, .72), .15), fold=s("fold", (.60, .63, .66), .30, .35), foldrim=s("fold rim", (.46, .47, .48), .5, .3), drum=drum(), drumbar=s("drum bar", (.30, .32, .33), .4, .7), slab=s("slab", (.40, .41, .39), .8), core=s("core", (.30, .27, .22), .8), shop=shopglass(), shopbase=s("shop base", (.10, .10, .10), .5), dim=s("lamp off", (.03, .025, .02), .2), poster=poster())
    M["red"] = s("red", (.42, .018, .018), .35); M["red on"] = M["red"]; M["amber"] = s("amber", (.9, .35, .03), .4, emit=(1., .4, .03), base=.8); M["glass"] = s("clear glass", (.10, .13, .13), .04); M["tglass"] = s("tram glass", (.012, .015, .018), .05)
    M.update({f"sign{i}": s(f"sign {i}", c, .5) for i, c in enumerate([(.03, .07, .13), (.20, .03, .03), (.04, .10, .06), (.05, .05, .055), (.24, .16, .05), (.12, .05, .11)])})
    for n, L in (("top", TOPS), ("leg", LEGS), ("hair", HAIR), ("skin", SKIN)): M.update({f"{n}{i}": s(f"{n} {i}", c, .8 if n != "skin" else .55) for i, c in enumerate(L)})
    return M


def drum():
    """Green-tinted glass that shows the floors behind it."""
    m, put = material("Street | drum glass"); put(Base_Color=(.030, .075, .058, 1), Roughness=.04, Metallic=0., Alpha=.62, IOR=1.5); m.surface_render_method = "DITHERED"; return m


def shopglass():
    """Shop windows: dark glass over a dim interior with lit patches."""
    m, put = material("Street | shop glass"); x, y, z = split(N(N.node("ShaderNodeNewGeometry").outputs["Position"])); u = x * .8 + y * .75; a, col = C.rand((u * .9).floor(), (z * 1.1).floor(), 4.); n = N(N.node("ShaderNodeTexNoise", {"Vector": vec(x, y, z), "Scale": 1.7, "Detail": 4.}).outputs[0]); e = scale(mix(.35, vec(1., .80, .55), col), ramp(n, .45, .70, .01, .26) * ramp(a, 0., 1., .3, 1.)); return put(Base_Color=(.02, .024, .026, 1), Roughness=.05, Emission_Color=e, Emission_Strength=1.)


def poster():
    """Bright paper with blocks of colour, no readable text."""
    m, put = material("Street | poster"); x, y, z = split(N(N.node("ShaderNodeNewGeometry").outputs["Position"])); u, v = (x + y) * 1.1, z * .75; a, col = C.rand(u.floor(), v.floor(), 3.); b, _ = C.rand((u * 4).floor(), (v * 7).floor(), 5.); e = N.m("MINIMUM", N.m("PINGPONG", u, .5), N.m("PINGPONG", v, .5)); c = mix(.55, col, (.55, .53, .50)); return put(Base_Color=mix((e < .03) * 1., mix((b > .72) * .7, c, (.75, .74, .70)), (.25, .25, .25)), Roughness=.35)


_MADE = {}


def once(f):
    """One material for the same settings, shared by all places of a session."""
    def g(*a, **k):
        key = f.__name__, repr(a), repr(sorted(k.items()))
        if key not in _MADE: _MADE[key] = f(*a, **k)
        return _MADE[key]
    return g


scanned, paint_mat, mats = once(scanned), once(paint_mat), once(mats)


def build(name, eyes):
    """eyes: camera positions, for the amount of detail."""
    P = name if isinstance(name, Place) else Place(name); name = P.name; S = P.S; ground(P); x0, y0, x1, y1 = P.box; K = Kit(); edge(S, P, K); track(P, K); furniture(P, K, eyes); stairs(P, K); name in PLACE and trams(P, K); globals()["GROUND"] = lambda q: float(P.top(*q)); name in PLACE and PLACE[name]["extra"] and globals()[PLACE[name]["extra"]](K); name in PLACE and PLACE[name]["shops"] and shops(P, K, eyes); M = mats(); K.mesh("Street | things", M); H = Kit(); P.light or (people(P, H, eyes), H.mesh("Street | people", M))
    flat(P, S["paint"], "Street | lines", paint_mat(), .022); flat(P, S["arrows"], "Street | arrows", paint_mat(), .024); red = scanned("Street | cycle red", "Asphalt022", 2.4, (.205, .068, .053), .12, .85, .6, .6); tri = []
    for g in S["cycle_cross"]:
        R = [[Vector((*p, 0)) for p in r] for r in g]; q = np.array([p for r in g for p in r]); tri += [q[list(t)] for t in geometry.tessellate_polygon(R)]
    if tri: flat(P, [t for t in tri], "Street | cycle crossings", red, .014)
    if P.light: return P
    planting(P, eyes)
    if "City | squares" in bpy.data.objects: print("STREET old beds", drop_faces(bpy.data.objects["City | squares"], lambda c: (c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 1] > y0) & (c[:, 1] < y1)))
    return P


def names():
    return list(PLACE) + sorted(f.stem for f in (D / "streets").glob("b_*.json"))


def build_all(eyes):
    """All places on one ground: heights are read first, then the old ground, kerbs and marks go in one pass, then each place is built."""
    Ps = [Place(q) for q in names()]; L = [P for P in Ps if P.light]
    if L:
        X0, Y0, X1, Y1 = min(P.box[0] for P in L), min(P.box[1] for P in L), max(P.box[2] for P in L), max(P.box[3] for P in L)
        def hit(c, g=0.):                                                       # the old ground overlaps the new one by g at the rim and round hand-made places
            k = np.zeros(len(c), bool)
            for P in L:
                a, b, d, e = P.box; i = np.flatnonzero((c[:, 0] >= a) & (c[:, 0] < d) & (c[:, 1] >= b) & (c[:, 1] < e)); q = c[i]; m = np.ones(len(i), bool)
                for h in P.hole: f = 0. if [*h] in [[*Q.box] for Q in Ps] else g; m &= ~((q[:, 0] > h[0] - f) & (q[:, 0] < h[2] + f) & (q[:, 1] > h[1] - f) & (q[:, 1] < h[3] + f))
                k[i] = m
            return k & (c[:, 0] > X0 + g) & (c[:, 0] < X1 - g) & (c[:, 1] > Y0 + g) & (c[:, 1] < Y1 - g)
        print("STREET blocks", len(L), "replace", {k: drop_faces(bpy.data.objects[k], (lambda c: hit(c, 3.)) if k == "City | ground" else hit) for k in ("City | ground", "Ground | real paint", "Ground | kerbs", "Ground | marks", "City | squares") if k in bpy.data.objects}, flush=True)
    for P in Ps: build(P, eyes); np.savez_compressed(P.cache, Z=P.Z, lab=P.lab if P.light else P.lab[1::2, 1::2])
    return Ps


def dress_all(Ps):
    """After every rebuild of trees and vehicles for a new camera, all places in one pass over each object: trees that are gone or stand on the road go, vehicles are seated on the new road."""
    from mathutils.kdtree import KDTree
    Q = [q for P in Ps for q in P.S["gone"]]; T = KDTree(len(Q)); [T.insert((*q[:2], 0), i) for i, q in enumerate(Q)]; T.balance(); n = {}
    def within(P, c):
        a, b, d, e = P.box; k = (c[:, 0] > a) & (c[:, 0] < d) & (c[:, 1] > b) & (c[:, 1] < e)
        for h in P.hole: k &= ~((c[:, 0] > h[0]) & (c[:, 0] < h[2]) & (c[:, 1] > h[1]) & (c[:, 1] < h[3]))
        return np.flatnonzero(k)
    for o in list(bpy.data.objects):
        if o.type != "MESH" or "prototype" in o.name or not len(o.data.vertices): continue
        if o.name.startswith(("City | trees", "Real | trees")):
            def test(c):
                out = np.zeros(len(c), bool)
                for P in Ps: i = within(P, c); out[i] = np.isin(P.at(c[i, 0], c[i, 1]), (6, 7, 8)) | np.array([(T.find((*c[j, :2], 0))[2] or 99) < .3 for j in i.tolist()], bool)
                return out
            n["trees"] = n.get("trees", 0) + drop_points(o, test)
        elif o.name.startswith("Fly |"):
            v = C_get(o.data.vertices, "co", 3).copy(); big = "tram" in o.name or "bus" in o.name; out = np.zeros(len(v), bool)
            for P in Ps:
                i = within(P, v)
                if not len(i): continue
                if big and not P.light: out[i] = True; continue
                v[i, 2] = P.top(v[i, 0], v[i, 1]) + .01
                if not big: out[i] = np.isin(P.at(v[i, 0], v[i, 1]), (1, 2, 3, 5, 7, 8))
            o.data.vertices.foreach_set("co", v.astype(np.float32).ravel()); n[o.name[6:]] = drop_points(o, lambda c: out)
    print("STREET dressed", len(Ps), "places, dropped", {k: v for k, v in n.items() if v}, flush=True)


def dress(P):
    """After every rebuild of trees and vehicles for a new camera: drop what no longer stands there and seat the cars on the new road."""
    S = P.S; x0, y0, x1, y1 = P.box; n = {}; gone = np.array(S["gone"]).reshape(-1, 2)
    for o in list(bpy.data.objects):
        if o.name.startswith(("City | trees", "Real | trees")) and "prototype" not in o.name and o.type == "MESH" and len(gone): n["trees"] = n.get("trees", 0) + drop_points(o, lambda c: near_any(c, gone, P))
    for o in list(bpy.data.objects):                                            # vehicles: measured cars stay, simulated trams and buses go
        if o.name.startswith("Fly |") and "prototype" not in o.name and o.type == "MESH" and ("tram" in o.name or "bus" in o.name): n[o.name] = drop_points(o, lambda c: (c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 1] > y0) & (c[:, 1] < y1))
        elif o.name.startswith("Fly |") and "prototype" not in o.name and o.type == "MESH" and len(o.data.vertices):      # seat the cars on the new road; nobody parks on beds or tracks
            v = C_get(o.data.vertices, "co", 3); k = (v[:, 0] > x0) & (v[:, 0] < x1) & (v[:, 1] > y0) & (v[:, 1] < y1)
            if k.any(): v[k, 2] = P.top(v[k, 0], v[k, 1]) + .01; v = v.astype(np.float32); o.data.vertices.foreach_set("co", v.ravel()); n[o.name] = drop_points(o, lambda c: (c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 1] > y0) & (c[:, 1] < y1) & np.isin(P.at(c[:, 0], c[:, 1]), (1, 2, 3, 5, 7, 8)))
    print("STREET dropped", P.name, {k: v for k, v in n.items() if v}, flush=True)
