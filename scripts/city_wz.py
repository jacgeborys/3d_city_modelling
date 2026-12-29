"""W-Z route: tunnel under Castle Square, Pancera viaduct and Slasko-Dabrowski bridge (Blender, in memory; used by city_aerials.py --real2).

ground()  puts the 1 m LiDAR ground of city_wz_data.py into the terrain, with openings at both tunnel mouths. Call before city_ground_mat.marks().
build()   portals, tunnel tube, retaining walls, viaduct, bridge. height(q) gives vehicles the level of the road they are on; trees(P) the same for trees.
Measured (LiDAR, 2025 orthophoto, 2022 obliques): axis, road and deck levels, deck width, pier places and noses, lamp places, portal arches. BDOT: length, width.
Inferred: girder depth and stiffeners, steel colour, railing pattern, tunnel lining and lights, piers of the two eastern spans (no LiDAR there; same spacing).
"""
import math
import bpy
import numpy as np
import city_build as C
AX = np.array([[770, 1503], [850, 1519], [996, 1540], [1043, 1547], [1056, 1549], [1171, 1564], [1221, 1584], [1266, 1614], [1356, 1681], [1424.68, 1731.28], [1786.87, 2000.], [1923.5, 2101.3]], float)
A = np.array([1424.68, 1731.28]); T = np.array([1786.87, 2000.]) - A; T /= np.hypot(*T); N_ = np.array([-T[1], T[0]])      # bridge frame: u along, v to the left (upstream is negative)
WEST, EAST = np.array([851.4, 1517.0]), np.array([1043.2, 1547.6]); RW, RE = -14.6, -20.0; HALF, SPRING, APEX = 8.4, 3.6, 6.7          # portals on the road axis, road levels, arch
END = 451.; RAMP = 170.; PIERS = [54.3, 133.7, 213.2, 292.7, 372.2]; WATER = -37.3
DECK = np.array([(-262, -20.65), (-200, -20.73), (-140, -20.98), (-100, -21.14), (0, -21.06), (100, -20.98), (300, -21.03), (END, -21.03)])
_P = {}


def patch():
    if not _P: _P.update({k: v for k, v in np.load(C.D / "wz.npz").items()}); steps(_P)
    return _P


WALL = np.array([(-119, -29.), (-118.9, -22.6), (-112, -22.), (-98, -21.3), (-90, -20.3), (-70, -13.6), (-62, -13.1)])      # u, v of the retaining wall beside the south ramp (LiDAR 2025)


def plateau(u): return np.interp(u, [-119, -98, -78], [-22.5, -22., -21.45])


def steps(p):
    """The LiDAR ground is smoothed across the retaining walls at the old-town end: put the drop back where the wall stands."""
    z = p["z"]; j, i = np.mgrid[:z.shape[0], :z.shape[1]]; q = np.stack([i + float(p["x0"]) - A[0], j + float(p["y0"]) - A[1]], -1); u, v = q @ T, q @ N_; line = np.interp(u, *WALL[1:].T)
    z = np.where((u > -119) & (u < -62) & (v < line) & (v > -27.5), np.minimum(z, -28.6), z); z = np.where((u > -119) & (u < -66) & (v >= line) & (v < -12.5), np.maximum(z, plateau(u)), z)
    z = np.where((u > -76) & (u < -63) & (abs(v) < 13), np.maximum(z, -21.3), z); z = np.where((u >= -63) & (u < -56) & (abs(v) < 13), np.minimum(z, -28.4), z); p["z"] = z.astype(p["z"].dtype)


def bilinear(x, y):
    p = patch(); z = p["z"]; m = p["mask"]; a, b = np.asarray(x, float) - float(p["x0"]), np.asarray(y, float) - float(p["y0"]); i, j = np.floor(a).astype(int), np.floor(b).astype(int); ok = (i >= 0) & (j >= 0) & (i < m.shape[1]) & (j < m.shape[0]); i, j = np.where(ok, i, 0), np.where(ok, j, 0); ok &= m[j, i]; f, g = a - i, b - j
    return np.where(ok, __import__("city_shape").tri(z, i + f, j + g), np.nan)


def east_ground(): t = np.load(C.D / "terrain_v2.npz"); p = A + T * (END + RAMP); s, h, c = float(t["step"]), float(t["half"]), t["centre"]; return float(t["dem"][int((p[1] - c[1] + h) / s), int((p[0] - c[0] + h) / s)])


def height(q):
    """Vehicles (..., x y z yaw): a copy with z on the bridge, in the tunnel (when driving along the axis) or on the new ground."""
    q = np.array(q, np.float32); x, y, yaw = q[..., 0], q[..., 1], q[..., 3]; g = bilinear(x, y); q[..., 2] = np.where(np.isfinite(g), g + .12, q[..., 2]); best = np.full(x.shape, 1e9); lane = np.zeros(x.shape); at = np.zeros(x.shape); s0 = 0.
    for a, b in zip(AX[:-1], AX[1:]):
        t = b - a; L = np.hypot(*t); t = t / L; s = np.clip((x - a[0]) * t[0] + (y - a[1]) * t[1], 0, L); d = np.hypot(x - a[0] - s * t[0], y - a[1] - s * t[1]); near = d < best; best = np.where(near, d, best); at = np.where(near, s0 + s, at); lane = np.where(near, np.abs(np.cos(yaw - math.atan2(t[1], t[0]))), lane); s0 += L
    on = (best < 10.5) & (lane > .85); f = ((x - WEST[0]) * (EAST - WEST)[0] + (y - WEST[1]) * (EAST - WEST)[1]) / ((EAST - WEST) @ (EAST - WEST)); q[..., 2] = np.where(on & (f > 0) & (f < 1), RW + (RE - RW) * f + .05, q[..., 2])
    u = (x - A[0]) * T[0] + (y - A[1]) * T[1]; over = on & (u > -262) & (u < END + RAMP); z = np.where(u < END, np.interp(u, *DECK.T), DECK[-1, 1] + (east_ground() + .3 - DECK[-1, 1]) * np.clip((u - END) / RAMP, 0, 1)); q[..., 2] = np.where(over, z + .1, q[..., 2]); return q


def trees(P):
    """Trees on the new ground; those standing on the carriageway or on a deck are reported as not ok."""
    g = bilinear(P[:, 0], P[:, 1]); P = P.copy(); P[:, 2] = np.where(np.isfinite(g), g, P[:, 2]); d = np.full(len(P), 1e9)
    for a, b in zip(AX[:-1], AX[1:]): t = b - a; s = np.clip(((P[:, :2] - a) @ t) / (t @ t), 0, 1); d = np.minimum(d, np.hypot(*(P[:, :2] - a - s[:, None] * t).T))
    f = ((P[:, :2] - WEST) @ (EAST - WEST)) / ((EAST - WEST) @ (EAST - WEST)); return P, ((d > 11.5) | (f > .03) & (f < .97)) & (np.hypot(P[:, 0] - 1037, P[:, 1] - 1520.5) > 11)      # nor against the bell tower of St Anne's, which the photos show free


def ground():
    p = patch(); o = bpy.data.objects["City | ground"]; me = o.data; n = int(round(math.sqrt(len(me.vertices)))); v = np.empty(n * n * 3, np.float32); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3); q = np.empty((n - 1) ** 2 * 4, np.int32); me.loops.foreach_get("vertex_index", q); q = q.reshape(-1, 4); keep = np.ones(len(q), bool); keep[p["cells"][:, 1] * (n - 1) + p["cells"][:, 0]] = False
    z, m = p["z"], p["mask"]; j, i = np.nonzero(m); w = z.shape[1]; at = np.full(z.size, -1); f = np.stack([j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i], 1); x, y = i + float(p["x0"]) + .5, j + float(p["y0"]) + .5; h = z.ravel()[f]; mouth = np.zeros(len(f), bool)
    for c, d in ((WEST, WEST - EAST), (EAST, EAST - WEST)):                       # the steep faces across the road at each portal make room for the arch
        d = d / np.hypot(*d); a, b = (x - c[0]) * d[0] + (y - c[1]) * d[1], (y - c[1]) * d[0] - (x - c[0]) * d[1]; mouth |= (abs(b) < HALF + .5) & (abs(a) < 6) & (h.min(1) < c_level(c) + 5) & (np.ptp(h, 1) > 1.)
    more, extra = __import__("city_shape").fine(v, q, keep, p["cells"]); f = f[~mouth]; used = np.unique(f); at[used] = np.arange(len(used)); nv = np.c_[used % w + float(p["x0"]), used // w + float(p["y0"]), z.ravel()[used]]; mat = list(me.materials); name = me.name; faces = np.vstack([q[keep], at[f] + len(v), extra + len(v) + len(nv)])
    new = C.mesh("WZ ground", np.vstack([v, nv, more]), np.full(len(faces), 4), faces, mat, smooth=True); o.data = new.data; bpy.data.objects.remove(new); bpy.data.meshes.remove(me); o.data.name = name; o["wz"] = 1; print("WZ ground cells", int((~keep).sum()), "faces", len(f), "opened at the portals", int(mouth.sum()), flush=True)


def c_level(c): return RW if c is WEST else RE


class Parts:
    def __init__(s, keys): s.v, s.n, s.m, s.k = [], [], [], {k: i for i, k in enumerate(keys)}
    def face(s, key, pts): s.v.extend([tuple(map(float, p)) for p in pts]); s.n.append(len(pts)); s.m.append(s.k[key])
    def box(s, key, o, a, b, u0, u1, v0, v1, z0, z1):
        """Box in the frame origin o, axis a, side b (2D unit vectors)."""
        P = lambda u, v, z: (o[0] + a[0] * u + b[0] * v, o[1] + a[1] * u + b[1] * v, z); c = [P(u0, v0, z0), P(u1, v0, z0), P(u1, v1, z0), P(u0, v1, z0), P(u0, v0, z1), P(u1, v0, z1), P(u1, v1, z1), P(u0, v1, z1)]
        [s.face(key, [c[i] for i in f]) for f in C.BOX]
    def beam(s, key, p, q, w, h):
        """Box along p -> q (3D points on its top line)."""
        p, q = np.array(p, float), np.array(q, float); d = q[:2] - p[:2]; k = np.array([-d[1], d[0]]) / np.hypot(*d) * w / 2; e = [(*(p[:2] - k), p[2] - h), (*(q[:2] - k), q[2] - h), (*(q[:2] + k), q[2] - h), (*(p[:2] + k), p[2] - h), (*(p[:2] - k), p[2]), (*(q[:2] - k), q[2]), (*(q[:2] + k), q[2]), (*(p[:2] + k), p[2])]
        [s.face(key, [e[i] for i in f]) for f in C.BOX]
    def finish(s, name, mats): return C.mesh(name, s.v, s.n, mats=mats, face_mat=s.m)


def stone(name, rgb, course=.55):
    from city_build import N, material, position, ramp, scale, split, vec
    m, put = material(name); x, y, z = split(position()); n = N(N.node("ShaderNodeTexNoise", {"Vector": position(), "Scale": .45, "Detail": 7., "Roughness": .7}).outputs[0]); drip = N(N.node("ShaderNodeTexNoise", {"Vector": vec(x * .9, y * .9, z * .12), "Scale": 1., "Detail": 4.}).outputs[0]); r = (z / course).floor(); a, _ = C.rand(r, ((x + y) * .9 + r * .5).floor(), 3.)
    return put(Base_Color=scale(vec(*rgb), ramp(n, .3, .7, .70, 1.18) * ramp(drip, .35, .65, .82, 1.06) * ramp(a, 0., 1., .88, 1.08) * (1 - .22 * ((z / course).fract() < .07))), Roughness=.85)


def rail(m, key, p, q, z, h=1.1, step=.42, w=.16, solid=False):
    p, q = np.array(p, float), np.array(q, float); L = np.hypot(*(q - p)); a = (q - p) / L; b = np.array([-a[1], a[0]]); m.box(key, p, a, b, 0, L, -.2, .2, z + h - .2, z + h); m.box(key, p, a, b, 0, L, -.2, .2, z, z + .2)
    for s in np.arange(step / 2, L, step): m.box(key, p, a, b, s - w / 2, s + w / 2, -w / 2, w / 2, z + .2, z + h - .2)
    for s in np.arange(0, L + .1, L / max(1, round(L / 6))): m.box(key, p, a, b, s - .3, s + .3, -.26, .26, z, z + h + .1)


def portal(m, c, out, road, top, left, right, D0=1.3):
    """Wall across the cutting with a flat basket arch. out = direction out of the tunnel; left/right = extent of the wall along the side vector."""
    b = np.array([-out[1], out[0]]); D1 = -1.6; P = lambda d, v, z: (*(c + out * d + b * v), z); t = np.linspace(0, math.pi, 25); arch = [(-HALF, road)] + [(-HALF * math.cos(k), road + SPRING + (APEX - SPRING) * math.sin(k)) for k in t] + [(HALF, road)]
    for (v0, z0), (v1, z1) in zip(arch, arch[1:]):
        if v1 - v0 > 1e-6: m.face("wall", [P(D0, v0, z0), P(D0, v1, z1), P(D0, v1, top), P(D0, v0, top)])
        m.face("dim", [P(D0, v0, z0), P(D0, v1, z1), P(D1, v1, z1), P(D1, v0, z0)])
    e = [(v * 1.075, road + (z - road) * 1.075 if z > road else z) for v, z in arch]                 # dressed ring round the arch
    for i in range(len(arch) - 1): m.face("trim", [P(D0 + .18, *arch[i]), P(D0 + .18, *arch[i + 1]), P(D0 + .18, *e[i + 1]), P(D0 + .18, *e[i])]); m.face("trim", [P(D0 + .18, *e[i]), P(D0 + .18, *e[i + 1]), P(D0, *e[i + 1]), P(D0, *e[i])])
    for v0, v1 in ((left, -HALF), (HALF, right)): m.box("wall", c, out, b, D1, D0, v0, v1, road - 1.5, top)
    m.box("trim", c, out, b, D1 - .1, D0 + .25, left, right, top, top + .3); rail(m, "trim", c + out * .7 + b * left, c + out * .7 + b * right, top + .3)


def tunnel(m):
    t = (EAST - WEST) / np.hypot(*(EAST - WEST)); L = float(np.hypot(*(EAST - WEST))); b = np.array([-t[1], t[0]]); k = np.linspace(0, math.pi, 13); ring = [(-HALF, -.4)] + [(-HALF * math.cos(a), SPRING + (APEX - SPRING) * math.sin(a)) for a in k] + [(HALF, -.4)]; S = [1.5, 5, 10, 18, 30, L / 2, L - 30, L - 18, L - 10, L - 5, L - 1.5]
    P = lambda s, v, z: (*(WEST + t * s + b * v), RW + (RE - RW) * s / L + z)
    for s0, s1 in zip(S, S[1:]):
        d = min((s0 + s1) / 2, L - (s0 + s1) / 2); key = "dim" if d < 5 else "dark" if d < 12 else "black"                 # sky light is not blocked underground by the renderer, so the lining gets darker inwards
        for (v0, z0), (v1, z1) in zip(ring, ring[1:]): m.face(key, [P(s0, v0, z0), P(s0, v1, z1), P(s1, v1, z1), P(s1, v0, z0)])
        m.face("road" if d < 5 else key, [P(s0 - 8 * (s0 < 2), -HALF, .06), P(s1 + 8 * (s1 > L - 2), -HALF, .06), P(s1 + 8 * (s1 > L - 2), HALF, .06), P(s0 - 8 * (s0 < 2), HALF, .06)])
    for v in (-4.6, 4.6):
        for s in np.arange(6, L - 5, 6): m.face("lamp", [P(s, v - .12, 6.0), P(s + 2.4, v - .12, 6.0), P(s + 2.4, v + .12, 6.0), P(s, v + .12, 6.0)])


def cutting(m, pts, railing):
    """Retaining wall along an edge seen in the LiDAR: top and foot are read from the ground on both sides."""
    for p, q in zip(pts, pts[1:]):
        p, q = np.array(p, float), np.array(q, float); L = np.hypot(*(q - p)); a = (q - p) / L; b = np.array([-a[1], a[0]]); s = np.linspace(0, L, max(2, int(L / 4) + 1)); h = np.array([[float(np.nanmedian(bilinear(*(p + a * np.clip(k + np.linspace(-1.5, 1.5, 5), 0, L)[:, None] + b * e * o).T))) for k in s] for e, o in ((1, 2.6), (-1, 2.6))]); e = 1 if h[0].mean() < h[1].mean() else -1; lo, hi = (h[0], h[1]) if e > 0 else (h[1], h[0]); hi = hi + .25; W = lambda i, d, z: (*(p + a * s[i] + b * e * d), z)
        for i in range(len(s) - 1):
            j = i + 1; m.face("wall", [W(i, 1.5, lo[i] - 1.5), W(j, 1.5, lo[j] - 1.5), W(j, 1.5, hi[j]), W(i, 1.5, hi[i])]); m.face("trim", [W(i, 1.65, hi[i]), W(j, 1.65, hi[j]), W(j, -1.2, hi[j]), W(i, -1.2, hi[i])]); m.face("trim", [W(i, 1.65, hi[i] - .3), W(j, 1.65, hi[j] - .3), W(j, 1.65, hi[j]), W(i, 1.65, hi[i])])
            if railing: rail(m, "trim", W(i, .6, 0)[:2], W(j, .6, 0)[:2], (hi[i] + hi[j]) / 2)


def on_route(x, y):
    """True above the tunnel: rails and paint of the road below do not belong on the square."""
    d = EAST - WEST; f = ((x - WEST[0]) * d[0] + (y - WEST[1]) * d[1]) / (d @ d); v = ((y - WEST[1]) * d[0] - (x - WEST[0]) * d[1]) / np.hypot(*d); return (f > 0) & (f < 1.005) & (abs(v) < 9.5)


def bridge(m):
    P = lambda u, v, z: (*(A + T * u + N_ * v), z); zt = lambda u: float(np.interp(u, *DECK.T)); W = 10.75; box = lambda key, u0, u1, v0, v1, z0, z1: m.box(key, A, T, N_, u0, u1, v0, v1, z0, z1); g = east_ground() + .3
    def slab(u0, u1, z0, z1, w=W, t=.45): m.face("deck", [P(u0, -w, z0), P(u1, -w, z1), P(u1, w, z1), P(u0, w, z0)]); m.face("steel", [P(u0, -w, z0 - t), P(u0, w, z0 - t), P(u1, w, z1 - t), P(u1, -w, z1 - t)]); [m.face("fascia", [P(u0, s * w, z0 - t), P(u1, s * w, z1 - t), P(u1, s * w, z1 + .12), P(u0, s * w, z0 + .12)]) for s in (-1, 1)]
    def handrail(u0, u1, w=W):
        for s in (-1, 1):
            for h, k in ((1.1, .09), (.62, .04), (.2, .05)): m.beam("rail", P(u0, s * w, zt(u0) + h), P(u1, s * w, zt(u1) + h), k, k)
            for u in np.arange(u0 + 1, u1, 2.): box("rail", u - .04, u + .04, s * w - .04, s * w + .04, zt(u), zt(u) + 1.1)
    def surface(u0, u1, w):                                                       # tram tracks in the middle, one lane each way, wide footways
        for a, b in zip(np.arange(u0, u1, 20.), np.r_[np.arange(u0 + 20., u1, 20.), u1]):
            z = lambda u, h: zt(u) + h; strip = lambda key, v0, v1, h: m.face(key, [P(a, v0, z(a, h)), P(b, v0, z(b, h)), P(b, v1, z(b, h)), P(a, v1, z(a, h))]); strip("asph", -7.6, 7.6, .12)
            for s in (-1, 1): e = sorted((s * 7.6, s * (w - .1))); strip("walk", *e, .26); m.face("walk", [P(a, s * 7.6, z(a, .1)), P(b, s * 7.6, z(b, .1)), P(b, s * 7.6, z(b, .26)), P(a, s * 7.6, z(a, .26))]); strip("line", s * 3.35 - .07, s * 3.35 + .07, .135); strip("line", s * 7.35 - .07, s * 7.35 + .07, .135); [strip("track", s * 1.6 + g - .05, s * 1.6 + g + .05, .15) for g in (-.72, .72)]
    surface(-262, -192, 11.6); surface(-66, -26, 12.9); surface(-26, END, W)
    for s in (-1, 1):                                                             # embankment between the viaduct and the river street: low walls with parapet up to the mouths of the ramps
        for a in np.arange(-192, -98, 7.): b = min(a + 7., -98); box("wall", a, b, s * 12.6 - .3, s * 12.6 + .3, zt(a) - 3.5, zt(a) + .3); box("trim", a, b, s * 12.6 - .4, s * 12.6 + .4, zt(a) + .3, zt(a) + .5); m.beam("rail", P(a, s * 12.6, zt(a) + 1.3), P(b, s * 12.6, zt(b) + 1.3), .08, .08); [box("rail", u - .04, u + .04, s * 12.6 - .04, s * 12.6 + .04, zt(a) + .5, zt(a) + 1.3) for u in np.arange(a, b, 1.75)]
    for (a, v), (b, w_) in zip(WALL, WALL[1:]):
        h = lambda u: float(plateau(u)); m.beam("wall", P(a, v, h(a) + .7), P(b, w_, h(b) + .7), .9, 9.); m.beam("trim", P(a, v, h(a) + .9), P(b, w_, h(b) + .9), 1.1, .25); m.beam("rail", P(a, v, h(a) + 1.6), P(b, w_, h(b) + 1.6), .08, .08)
    m.beam("wall", P(-70, 13.2, -20.9), P(-62, 13.2, -20.9), .8, 9.)
    for u0, u1 in ((-262, -192), (-66, -26)):                                     # Pancera viaduct, and the opening over the boulevards
        slab(u0, u1, zt(u0) + .06, zt(u1) + .06, 11.6 if u0 < -200 else 12.9); [box("steel", u0, u1, v - .3, v + .3, zt(u0) - 1.6, zt(u0) - .4) for v in (-9, -5.4, -1.8, 1.8, 5.4, 9)]; handrail(u0, u1, 11.6 if u0 < -200 else 12.9)
        for u in (u0 + .8, u1 - .8): box("pier", u - 1.1, u + 1.1, *((-11.2, 11.2) if u0 < -200 else (-12.8, 12.8)), -36, zt(u) - 1.6 if u0 < u < u1 else zt(u))
    for u in (-238, -215): [box("pier", u - .6, u + .6, v - .6, v + .6, -34, zt(u) - 1.6) for v in (-8, -2.7, 2.7, 8)]
    U = np.r_[-26., PIERS, END]
    for u0, u1 in zip(U, U[1:]):
        n = 4
        for i in range(n): a, b = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n; slab(a, b, zt(a) + .06, zt(b) + .06)
        for v in (-7.4, 7.4):                                                     # two plate girders with flanges and stiffeners
            box("steel", u0, u1, v - .06, v + .06, zt(u0) - 4., zt(u0) - .4); box("steel", u0, u1, v - .42, v + .42, zt(u0) - 4.1, zt(u0) - 3.98)
            for u in np.arange(u0 + 2, u1, 4.): box("steel", u - .05, u + .05, v - .28, v + .28, zt(u) - 4., zt(u) - .4)
        for u in np.arange(u0 + 2, u1, 8.): box("steel", u - .12, u + .12, -W + .3, W - .3, zt(u) - 1.3, zt(u) - .4)
    handrail(-26, END)
    for u in PIERS:                                                               # stone piers of the older bridge: pointed noses upstream and downstream, rubble at the foot
        z = zt(u); box("pier", u - 1.7, u + 1.7, -9.2, 9.2, -29, z - 4.5); [box("steel", u - .6, u + .6, v - .6, v + .6, z - 4.5, z - 4.1) for v in (-7.4, 7.4)]; o = [(-2.1, -10.5), (-1.3, -12.6), (0, -13.6), (1.3, -12.6), (2.1, -10.5), (2.1, 10.5), (1.3, 12.6), (0, 13.6), (-1.3, 12.6), (-2.1, 10.5)]; k = len(o)
        for z0, z1, w in ((WATER - 3, -29.3, 1.), (-29.3, -28.7, 1.09)): [m.face("pier", [P(u + o[i][0] * w, o[i][1] * w, z0), P(u + o[(i + 1) % k][0] * w, o[(i + 1) % k][1] * w, z0), P(u + o[(i + 1) % k][0] * w, o[(i + 1) % k][1] * w, z1), P(u + o[i][0] * w, o[i][1] * w, z1)]) for i in range(k)]; m.face("pier", [P(u + a * w, b * w, z1) for a, b in o])
        r = np.random.default_rng(int(u))
        for i in range(260):
            a, d = r.uniform(0, 6.28), abs(r.normal(0, .35)) + .95; q = (u + math.cos(a) * 3.8 * d, math.sin(a) * 15.2 * d); s = r.uniform(.3, .95); h = WATER + 1.7 - (d - .9) * 2.6 + r.uniform(-.2, .3); c = r.uniform(0, 3.14); e = np.array([math.cos(c), math.sin(c)]); m.box("rock", np.array(P(*q, 0)[:2]), e, np.array([-e[1], e[0]]), -s, s, -s * .7, s * .7, h - 2, h)
    for u in (-28.5, END + 1.5): box("pier", u - 2.5, u + 2.5, -11.3, 11.3, -40, zt(u) - (0 if u > 0 else .6))
    n = 6                                                                          # east approach: embankment between walls, down to the street
    for i in range(n):
        a, b = END + RAMP * i / n, END + RAMP * (i + 1) / n; z0, z1 = (zt(END) + (g - zt(END)) * k / n for k in (i, i + 1)); slab(a, b, z0 + .06, z1 + .06); [m.face("pier", [P(a, s * (W - .3), -40), P(b, s * (W - .3), -40), P(b, s * (W - .3), z1 - .3), P(a, s * (W - .3), z0 - .3)]) for s in (-1, 1)]
        for s in (-1, 1): m.beam("rail", P(a, s * W, z0 + 1.1), P(b, s * W, z1 + 1.1), .1, .1)
    for u in [-235, -215, -189, -163, -130, -99, -67, -34] + list(np.arange(-6, END, 39.7)):
        for s in (-1, 1):
            v = s * (10. if u < -30 else 7.6); z = zt(u); box("mast", u - .1, u + .1, v - .1, v + .1, z, z + 11.3); m.beam("mast", P(u, v, z + 11.3), P(u, v - s * 2.3, z + 11.6), .1, .1); box("mast", u - .14, u + .14, v - s * 2.3 - .45, v - s * 2.3 + .45, z + 11.5, z + 11.68)


def quay(m):
    """Boulevards: river wall and the wall between promenade and street on their measured lines, with coping; benches of stone steps are left out."""
    q = patch()["quay"]; ok = q[:, 6] > .5; ok &= np.isfinite(bilinear(q[:, 0], q[:, 1])) & np.isfinite(bilinear(q[:, 2], q[:, 3]))
    for i in np.flatnonzero(ok[:-1] & ok[1:]):
        a, b = q[i], q[i + 1]
        for k, z0, za, zb, w in ((0, -41., a[4], b[4], 1.5), (2, min(a[4], b[4]) - 1., a[5], b[5], 1.3)):
            m.beam("wall", (*a[k:k + 2], za + .1), (*b[k:k + 2], zb + .1), w, max(za, zb) - z0); m.beam("trim", (*a[k:k + 2], za + .32), (*b[k:k + 2], zb + .32), w + .3, .3)
            if k: [m.beam("rail", (*a[k:k + 2], za + h), (*b[k:k + 2], zb + h), .06, .06) for h in (.85, 1.3)]; m.beam("rail", (*a[k:k + 2], za + 1.35), (a[k] + .06, a[k + 1], za + 1.35), .07, 1.1)


def remove_old():
    if "City | bridges" not in bpy.data.objects: return 0
    o = bpy.data.objects["City | bridges"]; v = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get("co", v); b = v.reshape(-1, 8, 3); c = b.mean(1)[:, :2] - A; u, w = c @ T, c @ N_; hit = (u > -260) & (u < END + RAMP + 10) & (abs(w) < 16); b[hit, :, 2] = -300; o.data.vertices.foreach_set("co", v); o.data.update(); return int(hit.sum())


def build():
    S = C.simple; deck = bpy.data.materials.get("Fly | bridge deck") or S("WZ | deck", (.2, .2, .19), .8); M = {"wall": stone("WZ | stone wall", (.36, .335, .29)), "trim": stone("WZ | dressed stone", (.46, .43, .375), 5.), "pier": stone("WZ | pier", (.33, .31, .275), .7), "rock": stone("WZ | rubble", (.33, .32, .29), 9.), "steel": S("WZ | girder", (.27, .30, .30), .55, .2), "fascia": S("WZ | fascia", (.44, .44, .42), .7), "rail": S("WZ | railing", (.16, .18, .18), .5, .3), "mast": S("WZ | mast", (.38, .39, .39), .45, .4), "deck": deck, "road": S("WZ | tunnel road", (.075, .074, .072), .85),
        "asph": S("WZ | asphalt", (.112, .111, .108), .9), "walk": S("WZ | footway", (.31, .30, .275), .85), "line": S("WZ | line", (.62, .62, .59), .7), "track": S("WZ | track", (.17, .16, .155), .4, .7), "dim": S("WZ | lining near", (.10, .095, .085), .8), "dark": S("WZ | lining", (.022, .021, .019), .9), "black": S("WZ | lining deep", (.004, .004, .004), 1.), "lamp": S("WZ | tunnel lamp", (.8, .7, .5), .5, 0., (1., .80, .52), 3., 1.6)}
    n = remove_old(); m = Parts(M); d = (EAST - WEST) / np.hypot(*(EAST - WEST)); e = np.array([.9946, .1033]); w = np.array([-.986, -.167]); portal(m, EAST, e, RE, -8.9, -12.5, 21., 3.2); portal(m, WEST, w, RW, -7.2, -14.5, 17.5); tunnel(m)
    b = np.array([-e[1], e[0]]); m.box("black", EAST, e, b, 3.15, 3.26, 11.2, 18.7, RE, RE + 2.9); m.box("trim", EAST, e, b, 3.15, 3.7, 10.8, 19.1, RE + 2.9, RE + 3.3); m.box("wall", EAST, e, b, -1.6, 3.3, 21., 31., RE - 1, -9.9); m.box("trim", EAST, e, b, -1.7, 3.5, 21., 31., -9.9, -9.6); rail(m, "trim", EAST + e * 2.6 + b * 21, EAST + e * 2.6 + b * 31, -9.6)      # way into the escalator hall
    cutting(m, [(849, 1532.5), (832, 1541.5), (812, 1552.5)], True); cutting(m, [(853.5, 1500), (846, 1487), (839, 1474.5)], True); cutting(m, [(1046.5, 1537.4), (1064, 1536.6), (1080, 1534.8), (1094, 1531.8), (1111, 1522)], False); m.finish("Special | W-Z tunnel", list(M.values())); k = Parts(M); bridge(k); quay(k); k.finish("Special | Slasko-Dabrowski bridge", list(M.values())); print("WZ old bridge boxes", n, "tunnel faces", len(m.n), "bridge faces", len(k.n), flush=True)
