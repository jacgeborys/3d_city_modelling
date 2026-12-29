"""National Stadium (PGE Narodowy) rebuilt in memory (Blender; used by city_aerials.py --real2).

Outline, roof heights, hub and promenade: GUGiK surface model (data/raw/gugik_height/stadium_dsm.tif, whole metres). Opening, bays, masts, panel rows, needle: 2022 obliques (oblique_area.py stadium).
Inferred: order of red and silver panels, cable layout, stairs, the dark concourse behind the masts.
"""
import math
import bpy
import numpy as np
import city_build as C
CX, CY = 3231.7, 803.; BAYS = 60; PROM = -19.
A0 = np.radians(np.arange(0, 181, 15)); R0 = np.array([139, 135, 131, 132.5, 138.5, 146, 151.5, 153, 154, 152.5, 151, 147, 139.])      # rim radius by angle, the same on both halves
CORNER = np.array([(3234.2, 880.3), (3163.5, 834.4), (3228.3, 728.1), (3299.2, 773.2)]); SIDE = (13, 17, 13, 17); BULGE = (9.5, 10.5, 10., 11.5)


def rim(a):
    a = np.mod(a, math.pi); t = np.r_[A0[:-1] - math.pi, A0[:-1], A0 + math.pi]; r = np.r_[R0[:-1], R0[:-1], R0]; d = np.radians(8); return np.mean([np.interp(a + k * d, t, r) for k in (-1, -.5, 0, .5, 1)], 0)


def layout(sub):
    """Inner edge and outer direction for sub points per bay, counterclockwise from the north corner."""
    ca = np.unwrap(np.arctan2(*(CORNER - (CX, CY)).T[::-1])); ca = np.r_[ca, ca[0] + 2 * math.pi]; I, A = [], []
    for s in range(4):
        n = SIDE[s] * sub; t = np.arange(n) / n; p, q = CORNER[s], CORNER[(s + 1) % 4]; o = np.array([(q - p)[1], -(q - p)[0]]); o /= np.linalg.norm(o); I.append(p + (q - p) * t[:, None] + o * (4 * BULGE[s] * t * (1 - t))[:, None]); A.append(ca[s] + (ca[s + 1] - ca[s]) * t)
    return np.vstack(I), np.concatenate(A)


class Kit:
    def __init__(s): s.v, s.m, s.t, s.names = [], [], [], []
    def quads(s, key, a, b, c, d, tone=1.):
        q = np.stack(np.broadcast_arrays(*[np.asarray(x, float).reshape(-1, 3) for x in (a, b, c, d)]), 1); s.v.append(q.reshape(-1, 3)); s.names.append(key) if key not in s.names else None; s.m.append(np.full(len(q), s.names.index(key))); s.t.append(np.broadcast_to(tone, len(q)))
    def band(s, key, a, b, tone=1.): s.quads(key, a, np.roll(a, -1, 0), np.roll(b, -1, 0), b, tone)
    def bars(s, key, p, q, r0, r1=None, n=6):
        p, q = np.asarray(p, float).reshape(-1, 3), np.asarray(q, float).reshape(-1, 3); r1 = r0 if r1 is None else r1; d = q - p; d /= np.linalg.norm(d, axis=1)[:, None]; u = np.cross(d, (.3, .2, 1.)); u /= np.linalg.norm(u, axis=1)[:, None]; w = np.cross(d, u)
        for i in range(n): f = lambda k: u * math.cos(k * 2 * math.pi / n) + w * math.sin(k * 2 * math.pi / n); s.quads(key, p + f(i) * r0, p + f(i + 1) * r0, q + f(i + 1) * r1, q + f(i) * r1)


def materials():
    from city_build import N, attr, material, position, ramp, scale, vec
    def m(name, rgb, rough, metal=0., mesh=False, trans=0.):
        k, put = material("Stadium | " + name); c = scale(vec(*rgb), attr("tone", "Fac"))
        if mesh: x = N(N.node("ShaderNodeTexNoise", {"Vector": position(), "Scale": 1.6, "Detail": 3.}).outputs[0]); c = scale(c, ramp(x, .3, .7, .80, 1.12))
        return put(Base_Color=c, Roughness=rough, Metallic=metal)
    return dict(membrane=m("membrane", (.60, .61, .605), .55), inner=m("inner membrane", (.50, .50, .465), .6), red=m("red mesh", (.135, .009, .017), .50, .25, True), silver=m("silver mesh", (.33, .37, .39), .42, .45, True), steel=m("steel", (.30, .33, .35), .45, .5), dark=m("dark", (.018, .021, .025), .3), white=m("white", (.78, .78, .77), .4),
                paving=m("paving", (.21, .203, .19), .9, 0, True), asphalt=m("asphalt", (.105, .107, .110), .9, 0, True), grass=m("grass", (.085, .098, .034), .95, 0, True), flag=m("flag red", (.62, .02, .03), .5), cable=m("cable", (.25, .27, .29), .5, .4))


def build(ground=None):
    for o in [o for o in bpy.data.objects if o.name == "City | stadium"]: bpy.data.objects.remove(o)
    k = Kit(); rng = np.random.default_rng(12); P = lambda a, r, z: np.c_[CX + np.cos(a) * r, CY + np.sin(a) * r, np.broadcast_to(z, len(a))]
    # roof: ridges on the cables, arched pillows between them
    sub, rows = 8, 40; I, A = layout(sub); R = rim(A); O = P(A, R - 6., 17.); u = np.tile(np.arange(sub) / sub, BAYS); arch = np.sin(math.pi * u); inner = np.c_[I, np.full(len(I), 28.)]; G = []
    for i in range(rows + 1):
        v = i / rows; p = O + (inner - O) * v; p[:, 2] += -2.2 * 4 * v * (1 - v) * .5 + arch * (1.05 * (1 - .45 * v) + .85 * abs(math.sin(math.pi * v * 8))) - .15; G.append(p)
    for a, b in zip(G[:-1], G[1:]): k.band("membrane", a, b)
    edge = P(A, R + .2, 14.8); edge[:, 2] += arch * .4; k.band("membrane", edge, O + np.c_[np.zeros((len(O), 2)), arch * 1.6]); k.band("white", O - (0, 0, .5), O + np.c_[np.zeros((len(O), 2)), np.full(len(O), .1)])
    # retractable centre: a dark glazed gap with scallops, then the folded membrane up to the hub
    hub = np.array([3231.6, 804., 0]); to = hub[:2] - I; L = np.linalg.norm(to, axis=1)[:, None]; gap = I + to / L * (2.2 + 3.6 * arch)[:, None]; k.band("dark", inner - (0, 0, .4), np.c_[gap, np.full(len(I), 28.1)]); last = np.c_[gap, np.full(len(I), 28.6)]
    for v in np.linspace(.1, 1, 10):
        q = gap + (hub[:2] - gap) * v * (1 - 10.3 / np.linalg.norm(hub[:2] - gap, axis=1))[:, None]; z = 28.6 + 11.6 * v ** 1.25; new = np.c_[q, z + np.abs(np.abs(u - .5) * 2) * .35 * (1 - v)]; k.band("inner", last, new, np.where(u < .12, .72, 1.)); last = new
    t = np.linspace(0, 2 * math.pi, 49)[:-1]; ring = lambda r, z: np.c_[hub[0] + np.cos(t) * r, hub[1] + np.sin(t) * r, np.full(48, z)]
    k.band("steel", ring(10.4, 38.8), ring(10.4, 40.8)); k.band("white", ring(10.4, 40.8), ring(5, 42.)); k.band("white", ring(5, 42), ring(.4, 42.5))
    for i, (a, b) in enumerate(zip(np.linspace(42, 77, 10)[:-1], np.linspace(42, 77, 10)[1:])): k.bars("flag" if i % 2 == 0 else "white", (*hub[:2], a), (*hub[:2], b), .62 - .05 * i, .57 - .05 * i, 8)
    f = lambda x, z: (hub[0] - x * .8, hub[1] - x * .6, z); k.quads("white", f(.3, 74), f(7, 72.2), f(7, 73.6), f(.3, 75.4)); k.quads("flag", f(.3, 72.6), f(7, 70.8), f(7, 72.2), f(.3, 74))
    # cables, masts, struts and the ring tube
    J, B = layout(1); Rb = rim(B); foot, tip, ringp = P(B, Rb - 9.5, PROM), P(B, Rb + 6.5, 34.), P(B, Rb - 5.5, 17.8); k.bars("steel", foot, tip, .55, .28); k.bars("steel", foot + (tip - foot) * .80, ringp, .50, .62); k.bars("white", ringp, np.roll(ringp, -1, 0), .38)
    inn = np.c_[J, np.full(BAYS, 28.6)]; k.bars("cable", tip, ringp + (inn - ringp) * .42 + (0, 0, .9), .10, n=3); k.bars("cable", ringp + (0, 0, .3), inn + (0, 0, .2), .13, n=3); k.bars("steel", inn, np.roll(inn, -1, 0), .40)
    k.bars("cable", foot + (0, 0, 3), np.roll(foot + (tip - foot) * .27, -1, 0), .14, n=4)
    # facade: nine rows of leaning mesh panels, two per bay, over a dark drum
    H, E = layout(4); Re = rim(E); z0, z1, n = -5.4, 15., 9; rad = lambda z: Re - 4.2 + 4.4 * (z - z0) / (z1 - z0); k.band("dark", P(E, rad(z0) - 1.6, z0 + .5), P(E, rad(z1) - 1.4, z1 - .1)); k.band("dark", P(E, Re - 15, PROM), P(E, Re - 13., z0 + .5)); k.band("dark", P(E, Re - 13, z0 + .5), P(E, rad(z0) - 1.6, z0 + .5))
    h = (z1 - z0) / n; pan = np.arange(len(E)) // 2; first = np.arange(len(E)) % 2 == 0
    for r in range(n):
        b = z0 + r * h; red = rng.random(BAYS * 2) < np.interp(r, [0, 3, 6, 8], [1.0, .72, .40, .10]); tone = rng.uniform(.82, 1.15, BAYS * 2)[pan]; twist = np.where((pan + r) % 2, 1, -1); lift = lambda e: np.where(e, .24, -.02) * h
        lo = P(E, rad(b) + .15, b); hi = P(E, rad(b + h) + .45, b); hi2 = np.roll(hi, -1, 0); lo2 = np.roll(lo, -1, 0); e0 = np.where(first, -1, 0) * twist; e1 = np.where(first, 0, 1) * twist; hi[:, 2] = b + h * (.80 + .13 * e0); hi2[:, 2] = b + h * (.80 + .13 * e1); lo[:, 2] += h * .07 * e0; lo2[:, 2] += h * .07 * e1
        for key, s in (("red", red[pan]), ("silver", ~red[pan])): k.quads(key, lo[s], lo2[s], hi2[s], hi[s], tone[s])
    k.bars("steel", P(E, rad(z0), z0 - .1), np.roll(P(E, rad(z0), z0 - .1), -1, 0), .25, n=4)
    for z in (-15.5, -9.): k.bars("steel", P(E, Re - 14, z), np.roll(P(E, Re - 14, z), -1, 0), .22, n=4)
    # promenade, grass beds with stairs, ring road, slope down to the terrain
    H, E = layout(8); Re = rim(E); c = [P(E, Re - 16, PROM), P(E, Re + 6, PROM), P(E, Re + 20, PROM - 2.6), P(E, Re + 34, PROM - 2.8)]; low = P(E, Re + 48, -27.)
    if ground: low[:, 2] = [ground(x, y) - .3 for x, y in low[:, :2]]; low[:, 2] = np.minimum(low[:, 2], PROM - 2.9)
    k.band("paving", c[1], c[0]); bed = np.arange(len(E)) % 24 < 18; d1, d2 = np.roll(c[1], -1, 0), np.roll(c[2], -1, 0)
    for key, s in (("grass", bed), ("paving", ~bed)): k.quads(key, c[2][s], d2[s], d1[s], c[1][s])
    k.band("asphalt", c[3], c[2]); k.band("grass", low, c[3])
    mats = materials(); V = np.vstack(k.v); o = C.mesh("Real | stadium", V, np.full(len(V) // 4, 4), mats=[mats[q] for q in k.names], face_mat=np.concatenate(k.m)); a = o.data.attributes.new("tone", "FLOAT", "FACE"); a.data.foreach_set("value", np.concatenate(k.t).astype(np.float32)); print("STADIUM faces", len(V) // 4, flush=True); return o


def terrain():
    T = np.load(C.D / "terrain_v2.npz"); d, s, h, c = T["dem"], float(T["step"]), float(T["half"]), T["centre"]; return lambda x, y: float(d[int((y - c[1] + h) / s), int((x - c[0] + h) / s)])
