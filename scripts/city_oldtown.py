"""Old Town landmarks built in memory (Blender; used by city_aerials.py --real2): St John's Cathedral, Jesuit church, St Martin's church, Sigismund's Column, castle fronts.

Plans: BDOT footprints. Heights, colours and main divisions: 2022 obliques (oblique_area.py oldtown), about +-1 m. Small ornament is simplified, hidden sides are inferred.
"""
import math
import bpy
import numpy as np
import city_build as C
from city_palace_top import Facade, Top
from city_special import finish, sink
O = np.array([985., 1785.]); Q = 2 ** -.5; G = -8.                              # frame along the churches: u to the north-east, v to the north-west; walls start below the pavement


def P(u, v, z=None): x, y = O[0] + (u - v) * Q, O[1] + (u + v) * Q; return (x, y) if z is None else (x, y, z)


def material(name, rgb, rough=.8, metal=0., rows=0., seam=False):
    from city_build import N, material, position, ramp, scale, split, vec
    k, put = material("Old Town | " + name); x, y, z = split(position()); n = N(N.node("ShaderNodeTexNoise", {"Vector": position(), "Scale": .55, "Detail": 6., "Roughness": .65}).outputs[0]); c = scale(vec(*rgb), ramp(n, .3, .7, .78, 1.16))
    if rows: c = scale(c, 1 - .22 * ((z * rows).fract() < .22))
    if seam: c = scale(c, 1 - .20 * (((x + y) * (Q / .62)).fract() < .14))
    return put(Base_Color=c, Roughness=rough, Metallic=metal)


def materials():
    m = material; return dict(brick=m("brick", (.27, .105, .050)), white=m("white", (.50, .49, .46)), copper=m("copper", (.080, .165, .130), .6, 0, 0., True), tile=m("tile", (.165, .058, .036), .8, 0, 2.6), orange=m("orange tile", (.33, .105, .042), .8, 0, 2.6), pink=m("pink", (.39, .180, .145)), cream=m("cream", (.50, .46, .37)),
                yellow=m("yellow", (.46, .32, .135)), dark=m("dark", (.022, .025, .030), .2), stone=m("stone", (.30, .285, .26)), bronze=m("bronze", (.055, .065, .050), .5, .5), gold=m("gold", (.65, .42, .10), .35, .8))


def wall(m, a, b): return Facade(m, P(*a), P(*b))                          # outward on the right of a -> b


def arch(F, key, x, w, z0, z1, d=.06, round_=.9):
    h = w / 2 * round_ * 1.25; t = np.linspace(0, math.pi, 9); F.m.face(key, [F.p(x - w / 2, z0, d), F.p(x + w / 2, z0, d)] + [F.p(x + w / 2 * math.cos(q), z1 - h + h * math.sin(q), d) for q in t])


def box(m, key, u0, u1, v0, v1, z0, z1): m.prism(key, [P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)], z0, z1)


def gable_roof(m, key, u0, u1, v0, v1, e, r, over=.5, ends=None):
    """Ridge along u; ends: wall key for the two gables."""
    c = (v0 + v1) / 2; s = (r - e) / (c - v0); d = over * s; m.face(key, [P(u0, v0 - over, e - d), P(u1, v0 - over, e - d), P(u1, c, r), P(u0, c, r)]); m.face(key, [P(u1, v1 + over, e - d), P(u0, v1 + over, e - d), P(u0, c, r), P(u1, c, r)])
    if ends: m.face(ends, [P(u0, v1, e), P(u0, v0, e), P(u0, c, r - .1)]); m.face(ends, [P(u1, v0, e), P(u1, v1, e), P(u1, c, r - .1)])


def hip(m, key, u0, u1, v0, v1, e, r, cut=None):
    c = (v0 + v1) / 2; k = (v1 - v0) / 2 if cut is None else cut; k = min(k, (u1 - u0) / 2 - .01); a, b = P(u0 + k, c, r), P(u1 - k, c, r); q = [P(u0 - .4, v0 - .4, e), P(u1 + .4, v0 - .4, e), P(u1 + .4, v1 + .4, e), P(u0 - .4, v1 + .4, e)]
    m.face(key, [q[0], q[1], b, a]); m.face(key, [q[1], q[2], b]); m.face(key, [q[2], q[3], a, b]); m.face(key, [q[3], q[0], a])


def windows(m, F, zs, step=3.1, w=1.05, h=1.7, frame="white"):
    n = max(1, int((F.L - 1.4) / step))
    for x in F.L / 2 + (np.arange(n) - (n - 1) / 2) * step:
        for z in zs: F.block(frame, x - w / 2 - .16, x + w / 2 + .16, z - .18, z + h + .18, 0, .07); F.panel("dark", x - w / 2, x + w / 2, z, z + h, .09); F.panel(frame, x - .05, x + .05, z, z + h, .11)


def cathedral(m):
    u0, u1, v0, v1, e, r = -11.3, 34., -31., 0., 11., 36.; c = (v0 + v1) / 2; box(m, "brick", u0, u1, v0, v1, G, e); gable_roof(m, "copper", u0 + .6, u1 - .5, v0, v1, e, r, .7)
    S, N_, W = wall(m, (u0, v0), (u1, v0)), wall(m, (u1, v1), (u0, v1)), wall(m, (u0, v1), (u0, v0))
    for F in (S, N_):                                                           # buttresses and tall windows
        for x in np.linspace(1, F.L - 1, 7): F.block("brick", x - .55, x + .55, G, 7.5, 0, 1.8); m.face("copper", [F.p(x - .6, 7.4, 1.9), F.p(x + .6, 7.4, 1.9), F.p(x + .6, 9.4, 0), F.p(x - .6, 9.4, 0)])
        for x in np.linspace(1, F.L - 1, 7)[:-1] + (F.L - 2) / 12: arch(F, "white", x, 2.9, -3.2, 8.6, .05, 1.2); arch(F, "dark", x, 1.9, -2.6, 8., .09, 1.2); [F.block("stone", x + q - .06, x + q + .06, -2.6, 7.2, .09, .14) for q in (-.35, .35)]
        F.block("copper", 0, F.L, e - .5, e, 0, .5)
    top = lambda v: e + (r - e) * (1 - abs(v - c) / (c - v0)); n = 12; w = (v1 - v0) / n                                  # stepped west gable: brick piers, white niches in tiers
    for i in range(n):
        a = v1 - i * w; mid = a - w / 2; t = top(mid) + 1.3; X = i * w; W.block("brick", X, X + w, e - .2, t, -.7, .1); W.block("stone", X - .05, X + w + .05, t, t + .22, -.8, .2); z = e + .8
        while z < t - 2.2: hh = min(4.6, t - .8 - z); arch(W, "white", X + w / 2, 1.05, z, z + hh, .14, 1.1); z += 5.3
    for i in range(n + 1): v = v1 - i * w; t = max(top(v - w / 2 if v > c else v + w / 2), e) + 2.7; x = i * w; W.block("brick", x - .3, x + .3, e - .5, t, -.5, .75); W.block("white", x - .36, x + .36, t, t + .3, -.55, .85)
    W.block("stone", 0, W.L, e - .7, e - .3, 0, .8)
    for x in (.8, 9.8, 21.2, 30.2): W.block("brick", x - .8, x + .8, G, 3.5, 0, 2.2); m.face("copper", [W.p(x - .9, 3.4, 2.3), W.p(x + .9, 3.4, 2.3), W.p(x + .9, 6.6, 0), W.p(x - .9, 6.6, 0)])
    for x in (5.2, 25.8): arch(W, "white", x, 2.2, -3, 8.4, .05, 1.2); arch(W, "dark", x, 1.3, -2.4, 7.8, .09, 1.2)
    arch(W, "white", 15.5, 3.4, .5, 9., .05, 1.2); arch(W, "dark", 15.5, 2.4, 1., 8.5, .09, 1.2); arch(W, "stone", 15.5, 4.6, G, -.6, .1, 1.2); arch(W, "dark", 15.5, 3., G, -1.6, .15, 1.2)
    E = wall(m, (u1, v0), (u1, v1)); m.face("brick", [P(u1, v0, e), P(u1, v1, e), P(u1, c, r + .3)]); m.face("brick", [P(u1 - .5, v1, e), P(u1 - .5, v0, e), P(u1 - .5, c, r + .3)])
    for k in (-3, -2, -1, 1, 2, 3): v = k * 3.3; t = top(c + v) - 2.4; arch(E, "white", 15.5 + v, 1.3, e - 1, t, .08, 1.2)
    box(m, "brick", u1, 47, -25, -6, G, 9); gable_roof(m, "copper", u1, 47, -25, -6, 9, 21, .5, "brick"); box(m, "white", 25.4, 43.4, -36.2, -31, G, 2); hip(m, "copper", 25.4, 43.4, -36.2, -31, 2, 5); box(m, "white", 36, 43.5, -6, 4.4, G, 3); hip(m, "copper", 36, 43.5, -6, 4.4, 3, 8)
    m.lathe("copper", P(41, -15.5), [(.7, 20), (.7, 23.5), (1., 24), (.6, 25.2), (.2, 26.5), (.06, 30)], 8)
    a, b, p, q = -15.6, -6., -42., -31.6; box(m, "white", a, b, p, q, G, 17.4); hip(m, "orange", a, b, p, q, 17.4, 24.5); ring = [(a, p), (b, p), (b, q), (a, q)]                               # bell tower over the passage
    for i in range(4): F = wall(m, ring[i], ring[(i + 1) % 4]); F.block("copper", -.2, F.L + .2, 8.4, 8.9, 0, .4); F.block("copper", -.3, F.L + .3, 17., 17.5, 0, .5); arch(F, "stone", F.L / 2, 2.4, 10.6, 15.2, .05); arch(F, "dark", F.L / 2, 1.9, 10.8, 14.9, .09)


def jesuits(m):
    u0, u1, v0, v1, e, r = -15., 12., 3.9, 17., 16.5, 27.5; c = (v0 + v1) / 2; box(m, "pink", u0, u1, v0, v1, G, e); gable_roof(m, "tile", u0 + .5, u1, v0, v1, e, r, .5, "pink")
    for F in (wall(m, (u0, v0), (u1, v0)), wall(m, (u1, v1), (u0, v1))):
        F.block("copper", 0, F.L, e - .5, e + .1, 0, .6)
        for x in np.linspace(.6, F.L - .6, 6): F.block("cream", x - .5, x + .5, G, e - .5, 0, .35)
        for x in np.linspace(.6, F.L - .6, 6)[:-1] + (F.L - 1.2) / 10: F.panel("dark", x - .75, x + .75, 11.6, 13.4, .05); arch(F, "dark", x, 1.7, 1.5, 7.5, .05)
    W = wall(m, (u0, v1), (u0, v0)); L = W.L                                       # mannerist front: pilasters, cornices, scrolled gable with obelisks
    for z, d in ((-7, 1.), (4.6, .9), (16.2, 1.), (17.2, .7)): W.block("cream", -.3, L + .3, z, z + .6, 0, d); W.block("copper", -.4, L + .4, z + .6, z + .8, 0, d + .1)
    for x in (.7, 3.9, L - 3.9, L - .7):
        for z0, z1 in ((-7, 4.6), (5.4, 16.2)): W.block("cream", x - .55, x + .55, z0, z1, 0, .6)
    arch(W, "cream", L / 2, 3.2, G, -.5, .1); arch(W, "dark", L / 2, 2.1, G, -1.5, .15); arch(W, "cream", L / 2, 2.6, 6.6, 13.6, .1); arch(W, "dark", L / 2, 1.8, 7.2, 13., .15); [arch(W, "cream", x, 1.3, a, b, .08) for x in (2.3, L - 2.3) for a, b in ((-4, 1.5), (7.5, 12))]
    z = 17.9; tiers = ((5.7, 21.2), (4., 24.4), (2.3, 27.2), (1., 29.2))
    for h, t in tiers:
        W.block("pink", L / 2 - h, L / 2 + h, z, t, -.5, .15); W.block("copper", L / 2 - h - .3, L / 2 + h + .3, t, t + .3, -.6, .45)
        for x in np.linspace(-h + .35, h - .35, max(2, int(h * .9) + 1)): W.block("cream", L / 2 + x - .28, L / 2 + x + .28, z, t, .1, .4)
        for s in (-1, 1): p = W.p(L / 2 + s * (h + .1), 0, 0); m.lathe("copper", p[:2], [(.32, t + .3), (.32, t + .8), (.42, t + .9), (.05, t + 2.6)], 6)
        z = t + .3
    m.bar("gold", W.p(L / 2, 29.4, 0), W.p(L / 2, 31.4, 0), .14)
    box(m, "pink", -19.4, -.5, v1, 24.5, G, 4.5); hip(m, "copper", -10, -.5, v1, 24.5, 4.5, 8.); hip(m, "orange", -19.4, -10, v1, 24.5, 4.5, 8.5); windows(m, wall(m, (-19.4, 24.5), (-19.4, v1)), (-4.5, .5))
    box(m, "pink", -.5, 18.4, v1, 28.4, G, 6); hip(m, "copper", -.5, 18.4, v1, 28.4, 6, 12); [windows(m, wall(m, a, b), (-5, -1.2, 2.6)) for a, b in (((18.4, v1), (18.4, 28.4)), ((18.4, 28.4), (-.5, 28.4)))]
    box(m, "pink", u1, 22.4, v0, 14.2, G, 8); gable_roof(m, "copper", u1, 22.4, v0, 14.2, 8, 13., .4, "pink"); [windows(m, wall(m, a, b), (-5, -1.2, 2.6)) for a, b in (((u1, v0), (22.4, v0)), ((22.4, v0), (22.4, 14.2)))]
    d = P(13.8, 8.8); m.lathe("pink", d, [(4.3, 8), (4.3, 14.6)], 8); m.lathe("copper", d, [(4.9, 14.4), (4.9, 15.)], 8); m.lathe("cream", d, [(4.1, 15), (4.1, 20.6), (4.7, 20.8), (4.7, 21.4)], 8); m.lathe("copper", d, [(4.6 * math.cos(a), 21.4 + 5.6 * math.sin(a)) for a in np.linspace(0, 1.35, 9)] + [(.95, 27.3), (.95, 29.6), (1.5, 30), (1.1, 31), (.35, 32.6), (.05, 35)], 16)
    for k in range(8): a = math.pi / 4 * k; s = np.array([math.cos(a), math.sin(a)]); t = np.array([-s[1], s[0]]); q = np.array(d) + s * 4.02; F = Facade(m, tuple(q - t * 1.6), tuple(q + t * 1.6)); arch(F, "dark", 1.6, 1.4, 15.8, 19.8, .0)
    t = 13.9, 16.; h = 3.1                                                      # tower: square shaft, octagonal belfry, two open lanterns
    box(m, "pink", t[0] - h, t[0] + h, t[1] - h, t[1] + h, G, 27); ring = [(t[0] - h, t[1] - h), (t[0] + h, t[1] - h), (t[0] + h, t[1] + h), (t[0] - h, t[1] + h)]
    for i in range(4):
        F = wall(m, ring[i], ring[(i + 1) % 4])
        for z in (14, 20.4, 26.6): F.block("copper", -.4, F.L + .4, z, z + .5, 0, .5)
        for x in (.45, F.L - .45): F.block("cream", x - .4, x + .4, 8, 26.6, 0, .25)
        F.panel("dark", F.L / 2 - .7, F.L / 2 + .7, 15.6, 19.4, .05); F.panel("dark", F.L / 2 - .7, F.L / 2 + .7, 21.8, 25., .05)
    c = P(*t); m.lathe("pink", c, [(2.75, 27), (2.75, 36)], 8); [m.lathe("copper", c, [(3.4, z), (3.5, z + .5), (2.8, z + .9)], 8) for z in (27, 35.6)]
    for k in range(8): a = math.pi / 4 * k + math.pi / 8; s = np.array([math.cos(a), math.sin(a)]); w = np.array([-s[1], s[0]]); q = np.array(c) + s * 2.62; F = Facade(m, tuple(q - w), tuple(q + w)); arch(F, "cream", 1, 1.6, 28.4, 34.8, -.04); arch(F, "dark", 1, 1.05, 28.8, 34.2, 0)
    m.lathe("copper", c, [(3.1, 36.4), (3., 38), (2.1, 39.3), (1.75, 39.6)], 8); [m.bar("copper", (c[0] + 1.6 * math.cos(a), c[1] + 1.6 * math.sin(a), 39.4), (c[0] + 1.45 * math.cos(a), c[1] + 1.45 * math.sin(a), 43.), .42) for a in np.arange(8) * math.pi / 4]
    m.lathe("copper", c, [(2.1, 42.8), (2.1, 43.4), (1.4, 44.6), (.8, 45.2), (.8, 47), (1.1, 47.3), (.6, 48.6), (.12, 50)], 8); m.bar("gold", (*c, 49.8), (*c, 52.2), .14)


def martin(m):
    box(m, "yellow", -104, -70, -4.5, 9, G, 9); gable_roof(m, "copper", -104, -70.5, -4.5, 9, 9, 16.5, .5, "yellow"); box(m, "yellow", -114, -74, -14, -4.5, G, 4.5); hip(m, "copper", -114, -74, -14, -4.5, 4.5, 8.5)
    windows(m, wall(m, (-114, -14), (-74, -14)), (-5, -1), 3.4, frame="cream")
    F = wall(m, (-70, -4.5), (-70, 9)); L = F.L; F.block("yellow", 0, L, G, 12, 0, .8); F.block("yellow", 2.4, L - 2.4, 12, 18, 0, .8)
    for z, a in ((1.5, 0), (11.6, 0), (17.8, 2.2)): F.block("copper", a - .3, L - a + .3, z, z + .5, 0, 1.4)
    for x in (.7, 4, L - 4, L - .7): F.block("cream", x - .45, x + .45, G, 11.6, .8, 1.1)
    arch(F, "dark", L / 2, 2.2, G, -2.5, .86); arch(F, "dark", L / 2, 2., 3.6, 9.6, .86)
    F = wall(m, (-104, -4.5), (-70, -4.5)); [arch(F, "dark", x, 1.6, 5.2, 8.4, .05) for x in np.arange(3, 32, 5.5)]
    u, v = ((947.5 - O[0]) + (1716 - O[1])) * Q, ((1716 - O[1]) - (947.5 - O[0])) * Q; h = 2.6; box(m, "yellow", u - h, u + h, v - h, v + h, G, 25); ring = [(u - h, v - h), (u + h, v - h), (u + h, v + h), (u - h, v + h)]
    for i in range(4):
        F = wall(m, ring[i], ring[(i + 1) % 4]); [F.block("copper", -.3, F.L + .3, z, z + .45, 0, .45) for z in (11, 17.6, 24.8)]; [F.block("cream", x - .35, x + .35, 9, 24.8, 0, .2) for x in (.4, F.L - .4)]; arch(F, "dark", F.L / 2, 1.3, 19, 23.4, .05)
    m.lathe("copper", P(u, v), [(3.5, 25.2), (3.2, 27), (2.3, 28.8), (1.3, 29.8), (1.2, 32.2), (1.7, 32.8), (1.3, 34.4), (.4, 36), (.08, 39)], 8)


def column(m):
    c = (999.5, 1606.); g = -9.3; m.lathe("stone", c, [(4.6, g - 1), (4.6, g + .35), (3.7, g + .36), (3.7, g + .75), (2.8, g + .76), (2.8, g + 1.2)], 32); s = lambda h: [(c[0] - h, c[1] - h), (c[0] + h, c[1] - h), (c[0] + h, c[1] + h), (c[0] - h, c[1] + h)]
    m.prism("stone", s(1.5), g + 1.1, g + 5.6); m.prism("white", s(1.8), g + 5.6, g + 6.1); m.lathe("stone", c, [(1., g + 6.1), (.8, g + 6.6), (.68, g + 6.9), (.60, g + 15.6), (.95, g + 16), (1.05, g + 16.8)], 16); m.prism("bronze", s(.6), g + 16.8, g + 17.8)
    m.lathe("bronze", c, [(.55, g + 17.8), (.62, g + 19), (.45, g + 19.9), (.24, g + 20.3), (.26, g + 20.8), (.05, g + 21.1)], 10); m.bar("bronze", (c[0] - .5, c[1] - .3, g + 18.4), (c[0] - .9, c[1] - .5, g + 22.8), .1); m.bar("bronze", (c[0] - 1.25, c[1] - .7, g + 21.9), (c[0] - .55, c[1] - .3, g + 21.9), .1)


def market(m, ground):
    """Cafe parasols on the Old Town Market Square: groups and sizes from the obliques."""
    g = ground(910, 1885); r = np.random.default_rng(3)
    for x, y, nu, nv in ((890, 1878, 3, 5), (904, 1861, 3, 3), (928, 1857, 5, 3)):
        for i in range(nu):
            for j in range(nv):
                a, b = (i - (nu - 1) / 2) * 4.5, (j - (nv - 1) / 2) * 4.5; c = np.array([x + (a - b) * Q, y + (a + b) * Q]); k = [(*(c + np.array([(p - q) * Q, (p + q) * Q]) * 2.2), g + 2.7) for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; t = (*c, g + 3.9); [m.face("cream", [k[n], k[(n + 1) % 4], t]) for n in range(4)]; m.bar("stone", (*c, g), (*c, g + 3.8), .12)
    for i in range(7):
        for s in ((0, 1) if i not in (2, 3) else (0,)): c = np.array([907 + 4. * i, 1919 - 4. * i]) + np.array([-3.2, -3.2]) * s; m.lathe("cream", tuple(c), [(2.5, g + 2.6), (1.3, g + 3.3), (.05, g + 3.8)], 8); m.bar("stone", (*c, g), (*c, g + 3.6), .12)


def clock_tower(m):
    """Sigismund's Tower: masses and copper profile from LiDAR and the silhouettes in four obliques; mouldings simplified."""
    c = np.array([1051.3, 1661.7]); g = -13.

    def sides(h): q = [(c[0] - h, c[1] - h), (c[0] + h, c[1] - h), (c[0] + h, c[1] + h), (c[0] - h, c[1] + h)]; return q, [Facade(m, q[i], q[(i + 1) % 4]) for i in range(4)]
    def band(h, z0, z1, d, key="cream"): q = sides(h)[0]; m.prism(key, [(c[0] + (x - c[0]) * (h + d) / h, c[1] + (y - c[1]) * (h + d) / h) for x, y in q], z0, z1)
    def skirt(key, h0, z0, h1, z1): a, b = sides(h0)[0], sides(h1)[0]; [m.face(key, [(*a[i], z0), (*a[(i + 1) % 4], z0), (*b[(i + 1) % 4], z1), (*b[i], z1)]) for i in range(4)]
    def win(F, x, z, w, h): F.block("cream", x - w / 2 - .28, x + w / 2 + .28, z - .3, z + h + .3, 0, .12); F.block("cream", x - w / 2 - .45, x + w / 2 + .45, z + h + .3, z + h + .55, 0, .35); F.panel("dark", x - w / 2, x + w / 2, z, z + h, .14); F.block("white", x - .05, x + .05, z, z + h, .14, .19); F.block("white", x - w / 2, x + w / 2, z + h * .62, z + h * .62 + .09, .14, .19)
    q, S = sides(5.6); m.prism("plaster", q, g, 3.4); band(5.6, -5.9, -5.3, .3); band(5.6, 2.7, 3.4, .45); skirt("copper", 6.2, 3.4, 4.75, 4.7)                             # gate stage with paired pilasters
    for F in S:
        L = F.L; [F.block("cream", x - .32, x + .32, -5.3, 2.7, 0, .28) for x in (.5, 1.7, L - 1.7, L - .5)]; [F.block("cream", x - .42, x + .42, z, z + .4, 0, .4) for x in (.5, 1.7, L - 1.7, L - .5) for z in (-5.3, 2.3)]; win(F, L / 2, -.2, 1.3, 2.); F.block("cream", 0, L, g, -11, 0, .15)
        for z in np.arange(-11, -6, .9): [F.block("cream", x - .55, x + .55, z, z + .78, 0, .14) for x in (.55, L - .55)]
    q, S = sides(4.7); m.prism("plaster", q, 3.4, 13.4)                                 # shaft
    for F in S:
        L = F.L; F.block("cream", 0, L, 4.7, 5.3, 0, .2); [F.block("plaster", x - .45, x + .45, 5.3, 13., 0, .16) for x in (.45, L - .45)]; [F.block("trim", a, b, z0, z1, 0, .07) for a, b, z0, z1 in ((1.3, 1.42, 5.8, 12.6), (L - 1.42, L - 1.3, 5.8, 12.6), (1.3, L - 1.3, 12.5, 12.6))]; win(F, L / 2, 6., 1.3, 2.)
        p = np.linspace(0, 2 * math.pi, 13)[:-1]; m.face("cream", [F.p(L / 2 + (.62 + .12 * math.cos(3 * t)) * math.cos(t), 10.9 + 1.25 * math.sin(t), .16) for t in p])
    band(4.7, 12.9, 13.35, .35); band(4.7, 13.35, 13.75, .65)
    for F in sides(5.2)[1]:                                                             # gallery with an iron railing
        L = F.L; F.block("iron", 0, L, 14.75, 14.87, -.08, .06); F.block("iron", 0, L, 13.85, 13.93, -.05, .03); [F.block("iron", x - .025, x + .025, 13.75, 14.8, -.03, .02) for x in np.arange(.1, L, .22)]; [F.block("iron", x - .09, x + .09, 13.75, 15.1, -.12, .08) for x in np.linspace(.05, L - .05, 5)]
    q, S = sides(4.05); m.prism("plaster", q, 13.4, 22.7); band(4.05, 13.75, 14.9, .2); band(4.05, 15.9, 16.2, .16); band(4.05, 22.3, 22.9, .45)                       # clock stage
    for F in S:
        L = F.L; o = L / 2; [F.block("plaster", x - .36, x + .36, 16.2, 21.7, 0, .2) for x in (.45, 1.45, L - 1.45, L - .45)]; [F.block("cream", x - .42, x + .42, z, z + .3, 0, .28) for x in (.45, 1.45, L - 1.45, L - .45) for z in (16.2, 21.6)]; win(F, o, 15.6, 1.15, 2.1); [F.block("gold", x - .12, x + .12, 21.95, 22.3, .05, .3) for x in np.linspace(.3, L - .3, 12)]
        F.block("clock", o - 1.6, o + 1.6, 18.45, 21.65, 0, .12); z = 20.05; ring = lambda r0, r1, d: [m.face("gold", [F.p(o + r * math.cos(t), z + r * math.sin(t), d) for r, t in ((r0, t0), (r1, t0), (r1, t1), (r0, t1))]) for t0, t1 in zip(np.linspace(0, 2 * math.pi, 33), np.linspace(0, 2 * math.pi, 33)[1:])]
        ring(1.40, 1.50, .16); ring(.92, .98, .16); ring(.0, .16, .2)
        for k in range(12): t = k * math.pi / 6; u = (math.cos(t), math.sin(t)); v = (-u[1], u[0]); m.face("gold", [F.p(o + u[0] * r + v[0] * w, z + u[1] * r + v[1] * w, .16) for r, w in ((1.03, -.07), (1.34, -.10), (1.34, .10), (1.03, .07))])
        for t, r, w in ((1.05, 1.25, .06), (2.7, .85, .09)): u = (math.cos(t), math.sin(t)); v = (-u[1], u[0]); m.face("gold", [F.p(o + u[0] * a + v[0] * b, z + u[1] * a + v[1] * b, .22) for a, b in ((-.25, -w), (r, -w * .4), (r, w * .4), (-.25, w))])
    skirt("copper", 5., 22.9, 4.25, 23.9); skirt("copper", 4.25, 23.9, 4.1, 24.4); m.prism("copper", sides(4.1)[0], 24.2, 24.45)                                          # copper: square skirt, eight-sided bell
    turn = math.pi / 8 ; k8 = 1 / math.cos(turn); prof = [(4., 24.4), (3.95, 24.9), (3.45, 25.3), (3.3, 25.5), (3.3, 25.9), (3.6, 26.1), (3.55, 26.35), (3.68, 27.2), (3.62, 28.2), (3.3, 29.2), (2.8, 30.1), (2.2, 31.2), (1.62, 32.6), (1.15, 34.), (.78, 35.3), (.55, 36.2)]; ringp = lambda r, z, n, o: [(c[0] + r * math.cos(o + 2 * math.pi * i / n), c[1] + r * math.sin(o + 2 * math.pi * i / n), z) for i in range(n)]
    def turned(key, prof, n, o, s=1.):
        for (r0, z0), (r1, z1) in zip(prof, prof[1:]): a, b = ringp(r0 * s, z0, n, o), ringp(r1 * s, z1, n, o); [m.face(key, [a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]]) for i in range(n)]
    turned("copper", prof, 8, turn, k8)
    for i in range(8):                                                                  # standing ribs on the edges
        t = turn + i * math.pi / 4; [m.bar("copper", (c[0] + r0 * k8 * math.cos(t), c[1] + r0 * k8 * math.sin(t), z0), (c[0] + r1 * k8 * math.cos(t), c[1] + r1 * k8 * math.sin(t), z1), .17) for (r0, z0), (r1, z1) in zip(prof[6:], prof[7:])]
    turned("copper", [(.55, 36.2), (.62, 36.4), (.95, 36.7), (1.02, 37.2), (.9, 37.8), (.5, 38.3), (.4, 38.9), (.62, 39.2), (.66, 39.6), (.42, 40.2), (.3, 40.7), (.46, 41.), (.48, 41.4), (.28, 42.), (.22, 42.5), (.34, 42.8), (.32, 43.1), (.17, 43.7), (.1, 45.6)], 14, 0.); turned("gold", [(.02, 45.5), (.27, 45.75), (.3, 45.95), (.2, 46.2), (.02, 46.35)], 10, 0.); m.bar("gold", (*c, 46.2), (*c, 47.9), .07); m.bar("gold", (c[0] - .1, c[1], 47.2), (c[0] + .7, c[1] + .2, 47.2), .22)
    for d in ((1, 0), (0, 1), (-1, 0), (0, -1)):                                       # dormers on four sides of the bell
        d = np.array(d, float); w = np.array([-d[1], d[0]]); pt = lambda r, s, z: (*(c + d * r + w * s), z); f, b = 4.05, 2.9
        m.face("copper", [pt(f, -.72, 26.4), pt(f, .72, 26.4), pt(f, .72, 28.2), pt(f, -.72, 28.2)]); m.face("dark", [pt(f + .03, -.5, 26.7), pt(f + .03, .5, 26.7), pt(f + .03, .5, 28.05), pt(f + .03, -.5, 28.05)]); m.face("copper", [pt(f + .1, -.95, 28.15), pt(f + .1, .95, 28.15), pt(f + .1, 0, 28.95)])
        for s_ in (-1, 1): m.face("copper", [pt(f, s_ * .72, 26.4), pt(f, s_ * .72, 28.2), pt(b, s_ * .72, 28.2), pt(b, s_ * .72, 26.4)]); m.face("copper", [pt(f + .25, s_ * .98, 28.1), pt(f + .25, 0, 28.98), pt(b - .6, 0, 28.98), pt(b - .3, s_ * .98, 28.1)])
        for z in (27.,): m.face("copper", [pt(f + .1, -.8, 26.3), pt(f + .1, .8, 26.3), pt(3.3, .8, 26.2), pt(3.3, -.8, 26.2)])


def castle(white):
    """The river front, the north wing and the long west side of the Saxon wing are white; only the town side and the south front are pink."""
    o = next((o for o in bpy.data.objects if "Royal Castle" in o.name and o.type == "MESH"), None)
    if not o: print("OLDTOWN no castle object"); return
    me = o.data; k = next((i for i, q in enumerate(me.materials) if q and "plaster" in q.name.lower()), None); print("OLDTOWN castle materials", [q.name for q in me.materials], k, flush=True)
    if k is None: return
    new = {"plaster": material("castle plaster", (.355, .150, .105)), "tile": material("castle tile", (.27, .092, .044), .8, 0, 2.6), "copper": material("castle copper", (.105, .225, .175), .6, 0, 0., True), "cream": material("castle stone", (.47, .43, .35)), "room": me.materials["LM | pane"]}      # `room` were lit windows for night views: blank panels by day
    for i, q in enumerate(me.materials):
        n = q.name.split("| ")[-1]
        if n in new: me.materials[i] = new[n]
    m = Top({**{k_: new[k_] for k_ in ("plaster", "copper", "cream")}, "white": white, "trim": material("castle line", (.25, .105, .075)), "iron": material("iron", (.03, .032, .035), .5, .5), "clock": material("clock", (.045, .032, .025), .6), "gold": material("clock gold", (.62, .40, .09), .35, .7), "dark": bpy.data.materials["LM | pane"]}); clock_tower(m); finish(m, "Special | castle tower")
    m = Top({"stone": material("court slabs", (.17, .175, .18)), "dark": bpy.data.materials["LM | pane"], "gate": new["cream"]}); from city_stadium import terrain; g = terrain()
    for a, b in (((1086, 1692), (1086, 1634)), ((1066, 1662), (1119, 1662)), ((1084, 1690), (1066, 1664)), ((1088, 1690), (1118, 1664)), ((1066, 1660), (1084, 1636)), ((1118, 1660), (1088, 1636))):      # courtyard paving, from the obliques
        a, b = np.array(a, float), np.array(b, float); t = (b - a) / np.hypot(*(b - a)); w = np.array([-t[1], t[0]]) * .8; k_ = int(np.hypot(*(b - a)) / 4) + 1; q = [a + (b - a) * i / k_ for i in range(k_ + 1)]; [m.face("stone", [(*p, g(*p) + .1) for p in (c - w, d - w, d + w, c + w)]) for c, d in zip(q, q[1:])]
    F = Facade(m, (1045.25, 1667.7), (1045.25, 1656.3)); z = g(1042, 1662); arch(F, "gate", F.L / 2, 5.4, z - 1, z + 6.6, .1); arch(F, "dark", F.L / 2, 3.1, z - 1, z + 5., .16); finish(m, "Special | castle court")
    M = np.array(o.matrix_world); n = len(me.polygons); mi, c, f = np.empty(n, np.int32), np.empty(n * 3, np.float32), np.empty(n * 3, np.float32); me.polygons.foreach_get("material_index", mi); me.polygons.foreach_get("center", c); me.polygons.foreach_get("normal", f); c = c.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]; f = f.reshape(-1, 3) @ M[:3, :3].T
    x, y = c[:, 0], c[:, 1]; tower = np.hypot(x - 1051.3, y - 1662) < 11; hit = (mi == k) & ~tower & ((y > 1714) | ((f[:, 0] > .5) & (x > 1126)) | ((abs(y - 1693) < 1.6) & (f[:, 1] < -.5)) | ((x > 1100) & (y > 1672) & (f[:, 0] > -.2))); me.materials.append(white); mi[hit] = len(me.materials) - 1; me.polygons.foreach_set("material_index", mi); me.update(); print("OLDTOWN castle white faces", int(hit.sum()), flush=True)
    import bmesh                                                                        # the first version of the main tower goes: every face but the roof tiles and the long walls centred on it
    tiles_ = next(i for i, q in enumerate(me.materials) if "castle tile" in q.name); old = (abs(x - 1051.3) < 7) & (abs(y - 1662) < 7) & (mi != tiles_) & ((c[:, 2] > 4.9) | (abs(x - 1051.3) < 6.4) & (abs(y - 1662) < 6.4))
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); near = lambda q: all(abs((o.matrix_world @ v.co).x - 1051.3) < 7.6 and abs((o.matrix_world @ v.co).y - 1662) < 7.6 for v in q.verts); gone = [q for q in (bm.faces[int(i)] for i in np.flatnonzero(old)) if near(q)]; bmesh.ops.delete(bm, geom=gone, context="FACES"); bm.to_mesh(me); bm.free(); me.update(); print("OLDTOWN old tower faces", len(gone), "long walls kept", int(old.sum()) - len(gone), flush=True)


def clear():
    """Before city_special.apply(): hide the generic buildings, so they get no LiDAR roof either."""
    def inside(c): u, v = ((c[:, 0] - O[0]) + (c[:, 1] - O[1])) * Q, ((c[:, 1] - O[1]) - (c[:, 0] - O[0])) * Q; r = lambda a, b, p, q: (u > a) & (u < b) & (v > p) & (v < q); return r(-13.5, 52, -36.8, 2.4) | r(-16.2, -5.5, -42.6, -30) | r(36, 44, 2, 5) | r(-20, 23, 3, 29) & ~((u > 18.8) & (v > 14.6)) | r(-115, -69, -14.6, 9.6)
    print("OLDTOWN old faces", sink(inside, low=-14.), flush=True)
    b = np.load(C.D / "buildings.npz"); i = int(np.flatnonzero(b["fid"] == 20887)[0]); w = b["wv"][b["wb"] == i].mean(1); lo, hi = w[:, :2].min(0) - .4, w[:, :2].max(0) + .4      # Jezuicka street row: the generator made it an office block, the obliques show plain tenements
    me = bpy.data.objects["City | walls"].data; n = len(me.polygons); c = np.empty(n * 3, np.float32); me.polygons.foreach_get("center", c); c = c.reshape(-1, 3); key = set(map(tuple, np.round(w * 10).astype(int).tolist())); near = np.flatnonzero(((c[:, :2] > lo) & (c[:, :2] < hi)).all(1)); k = np.array([j for j in near if tuple(np.round(c[j] * 10).astype(int).tolist()) in key], int)
    s = int(np.flatnonzero(b["fid"] == 122476)[0]); src = b["wb"] == s
    for name, q in (("p1", "p1"), ("p5", "p5"), ("glass", "gc"), ("post", "cc"), ("wall", "wc")):
        a = me.attributes[name]; f = "color" if "COLOR" in a.data_type else "vector"; m = 4 if f == "color" else 3; d = np.empty(n * m, np.float32); a.data.foreach_get(f, d); d = d.reshape(-1, m); d[k, :3] = (.40, .52, 1.) if q == "p1" else np.median(b[q][src], 0); a.data.foreach_set(f, d.ravel())
    for name, v, o in (("City | trim", b["tv"].mean(1), b["tb"]), ("City | detail boxes", b["ex"][:, :3] + b["ex"][:, 5:6] * [0, 0, .5], b["eb"])): e = set(map(tuple, np.round(v[o == i] * 5).astype(int).tolist())); print("OLDTOWN office parts", name, sink(lambda c: np.fromiter((tuple(q) in e for q in np.round(c * 5).astype(int).tolist()), bool, len(c)), (name,), -20.), "of", len(e), flush=True)
    print("OLDTOWN office walls", len(k), flush=True)


def build(city=True):
    mats = materials()
    if city: castle(mats["white"])
    from city_stadium import terrain
    for name, f in (("market", lambda m: market(m, terrain())), ("cathedral", cathedral), ("Jesuits", jesuits), ("St Martin", martin), ("column", column)): m = Top(mats); f(m); finish(m, "Special | " + name); print("OLDTOWN", name, len(m.F), flush=True)
