# Second batch of hand-composed buildings and the Royal Castle; executed inside city_landmarks.py (uses its Tower kit).
# Outlines, heights and roof plans: 2025 DSM, 5 cm orthophoto. Facades: 2022 obliques, except The Bridge and Towarowa Towers, which were
# building sites then (facade invented), and the castle, which the obliques do not reach (window rows and mouldings composed freely).


def novotel():
    s = Tower("Novotel", 21); s.lite = True; g0 = -1.2; P = [(1037, -357), (1056.6, -408), (1063.4, -409.4), (1069.4, -406.6), (1071.4, -401), (1052.5, -350.2), (1046.2, -348.4), (1039, -351.4)]
    tile = dict(storey=3.02, bay=2.28, glass="smoke", mull=("pale", 1.05, .30), ledge=("pale", 1.42, .30), sill=.7, span="pale", lit=.42, blind=.4, back=.5)
    for i, w in enumerate(edges(P)):
        long = w.w > 30
        if long: s.curtain(w, g0 + 8, 87, **tile); s.curtain(w, g0, g0 + 8, 4, 2.3, "smoke", sill=0, lit=.8); s.blank("pale", w, 87, 90.6, 1.8, .34, 2.28)
        else: s.blank("pale", w, g0, 90.6, 3.02, .3, 1.5)
        s.edge("pale", w, 0, g0, 90.6, .5)
        if long:                                                                # rooftop frame with the sign, both long sides
            x = w.w * (.42 if i == 0 else .58); s.blank("white", Wall([w.at(x - 11, 0, -.4)[:2], w.at(x + 11, 0, -.4)[:2]]), 89.6, 95.6, 9, .3); s.sign("NOVOTEL", w, x, 92.7, 3.6, .25, (.05, .16, .42))
            for u in np.linspace(x - 11, x + 11, 8): s.beam("alu", w.at(u, 89.5, -4.5), w.at(u, 95.4, -.9), .22)
    for i, side in ((2, .4), (6, .4)):
        w = edges(P)[i]
        for j, c in enumerate("NOVOTEL"): s.sign(c, w, w.w / 2, 80 - 5.2 * j, 3.4, .45, (.05, .16, .42))
    s.roof("novotel", P, 89.4); s.parapet("pale", P, 89.4, 90.8); c = np.array([1054.3, -379.]); u = np.array([-.357, .934]); s.box("graph", *c, 89.4, 94, 22, 7.5, math.atan2(u[1], u[0]))
    for k in np.linspace(-10, 10, 8): s.beam("alu", (*(c + u * k + (3.6, 1.4)), 89.4), (*(c + u * k + (3.6, 1.4)), 97.5), .2); s.beam("alu", (*(c + u * k + (-3.6, -1.4)), 97.5), (*(c + u * k + (3.6, 1.4)), 97.5), .2)
    return s


def crescent(name, seed, outer, inner, rim):
    """The curved side buildings of Warsaw Spire: banded glass, slatted eaves, recessed top floor under an open steel pergola."""
    s = Tower(name, seed); s.lite = True; g0 = -4.1; O, I = curve(outer, 7), curve(inner, 7); parts = [O, [O[-1], I[0]], I, [I[-1], O[0]]]
    for i, p in enumerate(parts): w = Wall(p); s.curtain(w, g0, rim, 3.72, 1.35, "teal", mull=("graph", .06, .2), ledge=("graph", .1, .2), big=3, heavy=("alu", .34, .8), sill=.6, lit=.36, vary=.12); s.edge("steel", w, 0, g0, rim, .4)
    P = np.vstack([O, I]); s.cap("deck", P, rim - .3); L = lambda t: (np.stack([np.interp(t, np.linspace(0, 1, len(O)), O[:, k]) for k in (0, 1)], -1), np.stack([np.interp(1 - t, np.linspace(0, 1, len(I)), I[:, k]) for k in (0, 1)], -1))
    t = np.linspace(0, 1, 64); a, b = L(t); at = lambda f, k=slice(None), z=0.: np.c_[(a + (b - a) * f)[k], np.full(len(a[k]), z)]
    for f0, f1 in ((-.075, .06), (.94, 1.075)):                                   # slatted eaves
        s.beam("alu", at(f0, z=rim + .25), at(f1, z=rim + .25), .16)
        for f in (f0, f1): s.beam("alu", at(f, slice(0, -1), rim + .3), at(f, slice(1, None), rim + .3), .28)
    q = slice(4, -4); A, B = at(.17, q), at(.83, q)
    for w in (Wall(A[:, :2]), Wall([A[-1, :2], B[-1, :2]]), Wall(B[::-1, :2]), Wall([B[0, :2], A[0, :2]])): s.louvres(w, rim - .3, rim + 3.4, "alu", .8, .15, 1)
    s.cap("darkdeck", np.vstack([A[:, :2], B[::-1, :2]]), rim + 1.2)
    for f in np.linspace(.19, .81, 12): s.beam("alu", at(f, slice(4, -5), rim + 3.5), at(f, slice(5, -4), rim + 3.5), .22, .3)
    k = slice(4, -4, 4); s.beam("steel", at(.17, k, rim + 3.3), at(.83, k, rim + 3.3), .3); r = s.rng; m = (a + b) / 2; d = np.gradient(m, axis=0)
    for i in range(7, 58, 4): s.box("plant", *(m[i] + r.uniform(-1.5, 1.5, 2)), rim + 1.2, rim + r.uniform(2.2, 3.1), 3.2, r.uniform(3, 6), math.atan2(d[i, 1], d[i, 0]))
    return s


def spire_n(): return crescent("Warsaw Spire north", 22, [(-1004.2, -112.2), (-993, -108.6), (-983.5, -103.6), (-968.5, -91.4), (-955.4, -70.8), (-951.6, -59.4), (-950, -46.8)], [(-973.7, -43.3), (-977.2, -61), (-985.7, -74), (-996.2, -82.5), (-1013.4, -90)], 51.6)
def spire_e(): return crescent("Warsaw Spire east", 23, [(-899.4, -73.6), (-908.2, -85.5), (-914.7, -99), (-917.8, -110), (-918.6, -121), (-916.8, -136), (-910.8, -154.7)], [(-888, -148.2), (-892.8, -131), (-893.6, -115.5), (-890.2, -103.5), (-879.2, -87)], 51.6)


def generation():      # Generation Park Y at Rondo Daszynskiego (called Mennica by mistake until 29 Dec 2026; the roof keys keep that name)
    s = Tower("Generation Park Y", 24); s.lite = True; g0 = -3.; A = [(-900.7, -233.4), (-889, -274.2), (-842, -260.2), (-847.8, -238.4), (-874.7, -246), (-879.6, -228)]; B = [(-884.2, -219.4), (-877, -245), (-856.6, -239.4), (-862.9, -214)]
    grid = dict(storey=3.62, bay=1.42, glass="coal", mull=("graph", .10, .14), strong=5, heavy=("paleframe", .85, .42), ledge=("paleframe", .95, .38), sill=.55, span="graph", lit=.16, blind=.22, vary=.10)      # pale grid of posts and floor bands with dark windows set back, as on the lower buildings of the complex (2022 obliques)
    for P, top, name in ((B, 124, "mennica2"), (A, 131, "mennica")):
        for w in edges(P): s.curtain(w, g0, top, **grid); s.edge("stone", w, 0, g0, top + (4.6 if P is A else 1.4), .8); (s.louvres(w, top, top + 4.6, "steel", 1.45, .3, 1) if P is A else None)
        z = 133.2 if P is A else 124.; s.roof(name, P, z, "darkdeck" if P is A else "terrace"); s.parapet("stone", P, z, z + 2.3 if P is A else z + 1.5)
    return s


def hilton():
    s = Tower("Hilton", 25); s.lite = True; g0 = -3.5; P = [(-834.2, 51), (-823, 10.9), (-803.2, 16.3), (-813.9, 56.5)]
    for i, w in enumerate(edges(P)):
        tile = dict(storey=3.05, glass="jade", ledge=("aquatile", 1.0, .26), sill=.5, span="aquatile", lit=.42, blind=.4, back=.5, vary=.12)
        if w.w > 30:                                                            # window field between glazed-tile margins
            m = 5.; q = lambda x: w.at(x, 0)[:2]; s.blank("aquatile", Wall([q(0), q(m)]), g0, 90.4, 3.05, .24, 1.25); s.blank("aquatile", Wall([q(w.w - m), q(w.w)]), g0, 90.4, 3.05, .24, 1.25)
            s.curtain(Wall([q(m), q(w.w - m)]), g0, 84.6, bay=2.35, mull=("aquatile", .72, .26), **tile); s.blank("aquatile", Wall([q(m), q(w.w - m)]), 84.6, 90.4, 3.05, .24, 1.25)
        else:
            c = w.w / 2; q = lambda x: w.at(x, 0)[:2]; s.blank("aquatile", Wall([q(0), q(c - 1.2)]), g0, 90.4, 3.05, .24, 1.25); s.blank("aquatile", Wall([q(c + 1.2), q(w.w)]), g0, 90.4, 3.05, .24, 1.25); s.curtain(Wall([q(c - 1.2), q(c + 1.2)]), g0, 90, bay=2.4, mull=("aquatile", .4, .2), **tile)
        s.edge("aquatile", w, 0, g0, 90.4, .4); s.sign("Hilton", w, w.w * .16 if w.w > 30 else w.w * .3, 86.6, 2.6, .5, (.04, .12, .42), serif=True)
    s.roof("hilton", P, 88.6); s.parapet("aquatile", P, 88.6, 90.4)
    for w in edges(P): x = np.arange(0, w.w, 2.); s.beam("alu", w.at(x, 90.3, -.6), w.at(x, 92.6, -.6), .09); s.beam("alu", w.at(0, 92.6, -.6), w.at(w.w, 92.6, -.6), .1)
    return s


def towarowa():
    s = Tower("Towarowa Towers", 26); s.lite = True; g0 = -2.
    for n, P in (("tow1", [(-1029.4, -460.8), (-1024.4, -493), (-1001.6, -489.9), (-1006.6, -457.4)]), ("tow2", [(-1022.3, -510.9), (-1016.6, -544.2), (-993.3, -540), (-998.3, -507.9)])):
        for w in edges(P):
            s.curtain(w, g0 + 8, 97.6, 3.35, 1.7, "smoke", mull=("bronze", .10, .22), strong=4, heavy=("stone", .55, .7), ledge=("stone", .42, .7), sill=.35, lit=.46, blind=.35, back=1.4, vary=.1); s.curtain(w, g0, g0 + 8, 4, 1.7, "smoke", sill=0, mull=("bronze", .3, .5), lit=.8); s.edge("stone", w, 0, g0, 99.6, .7)
            s.blank("stone", w, 97.6, 99.6, 3, .4)
        s.roof(n, P, 98.4); C = np.mean(P, 0) + (np.array(P) - np.mean(P, 0)) * .66
        for w in edges(C): s.louvres(w, 98.4, 102.4, "bronze", .8, .2, 0)
        s.cap("darkdeck", C, 102.2)
    return s


def wtt():
    s = Tower("Warsaw Trade Tower", 27); s.lite = True; g0 = -4.2
    arc = curve([(-1070.6, 211.2), (-1061.2, 212.8), (-1052, 220.6), (-1046.6, 231.5), (-1046.4, 243), (-1050.6, 251), (-1060, 258), (-1071, 260.4), (-1081.4, 259.6)], 5); arc2 = curve([(-1070.8, 213.6), (-1064.6, 213.2), (-1057.6, 216.4), (-1051.8, 223.4), (-1049.4, 233), (-1051, 243), (-1056.8, 250.4), (-1066, 254.8), (-1078.6, 254.4)], 5)
    band = dict(storey=3.72, bay=1.4, glass="steel", mull=("steel", .05, .16), ledge=("alu", .34, .30), sill=1.0, span="steel", lit=.34, vary=.1); stone = dict(storey=3.72, bay=2.7, glass="smoke", mull=("granite", 1.0, .34), ledge=("granite", 1.25, .34), sill=.7, span="granite", lit=.34, blind=.25)
    West = Wall([(-1081.4, 259.6), (-1070.6, 211.2)]); s.curtain(West, g0, 156, big=10, heavy=("alu", 2.2, .32), **band); s.curtain(Wall(arc), 60, 156, big=10, heavy=("alu", 2.2, .32), **band); s.cap("green", np.vstack([arc]), 155.6); s.rail("alu", Wall(arc), Wall(arc).S[:-1], Wall(arc).S[1:], 155.4, 156.9, -.3, .4)
    A = Wall(arc2); s.curtain(A, 156, 176.5, **band); s.curtain(Wall([(-1078.6, 254.4), (-1070.8, 213.6)]), 156, 176.5, **band); s.roof("wtt", arc2, 173.2); s.parapet("alu", arc2[::1], 173.2, 177)
    S = [(-1071.6, 219), (-1067.4, 206), (-1051, 209.8), (-1039, 218.6), (-1048.6, 257.2), (-1059.6, 260.6), (-1066, 259)]
    for i, w in enumerate(edges(S)[:-1]): s.curtain(w, g0, 104, **stone); s.edge("granite", w, 0, g0, 105.2, 1.)
    s.cap("deck", S, 103.8); s.parapet("granite", S, 103.8, 105.2); E = [(-1053, 213.5), (-1039.6, 219), (-1048.8, 256.4), (-1056.4, 255.6)]
    for w in edges(E): s.curtain(w, 104, 146, **band)
    s.cap("deck", E, 145.6); s.parapet("alu", E, 145.6, 146.8)
    for x, y in ((-1072.6, 225.4), (-1073.8, 218.4)): s.drum("alu", x, y, .7, 170, 190, 10, r1=.45); s.drum("white", x, y, .4, 190, 206, 10, r1=.1); s.drum("beacon", x, y, .35, 205.8, 206.4, 8)
    w = West; s.sign("UNIQA", w, w.w * .35, 171, 4., -1.9, (.2, .4, .75)); return s


def bridge():
    s = Tower("The Bridge", 28); s.lite = True; g0 = -4.; M = [(-1012.6, -1), (-999.2, -43.5), (-975.3, -36), (-979.4, -14), (-987, 3.6), (-991, 6.4)]; E = [(-986.4, -40.2), (-985.8, -43), (-967.8, -35.2), (-972.2, -16.3), (-981.4, -12.6)]
    fins = dict(storey=3.85, bay=1.5, glass="steel", mull=("alu", .10, .55), ledge=("graph", .14, .2), sill=.7, lit=.36, vary=.1, big=12, heavy=("graph", 1.3, .24))
    for P, top in ((E, 153), (M, 171)):
        for w in edges(P): s.curtain(w, g0, top, **fins); s.edge("alu", w, 0, g0, top + .4, .4)
    s.cap("deck", E, 152); s.roof("bridge", M, 169, "darkdeck"); s.parapet("alu", M, 169, 171.4); s.sign("THE BRIDGE", edges(M)[1], 12, 167.5, 1.8, .9); return s


# ------------------------------------------------------------------ Royal Castle
def tiles(s, key, a, b, c, d, row=1.1, col=3.2):
    """Roof plane a-b (eave) to d-c (ridge) in small patches with slightly different tones; faces upwards."""
    a, b, c, d = [np.array(v, float) for v in (a, b, c, d)]
    if np.cross(c - a, d - b)[2] < 0: a, b, c, d = b, a, d, c
    n, m = max(1, int(np.linalg.norm(b - a) / col)), max(1, int(np.linalg.norm((d + c - a - b) / 2) / row)); u, v = np.meshgrid(np.linspace(0, 1, n + 1), np.linspace(0, 1, m + 1)); u, v = u[..., None], v[..., None]
    G = (a * (1 - u) + b * u) * (1 - v) + (d * (1 - u) + c * u) * v; k = n * m; t = s.rng.normal(1, .045, (k, 1)) * np.where(np.repeat(np.arange(m), n) % 2, 1.05, .95)[:, None]
    s.add(key, *[q.reshape(-1, 3) for q in (G[:-1, :-1], G[:-1, 1:], G[1:, 1:], G[1:, :-1])], np.c_[np.repeat(t, 3, 1), np.ones(k)])


def front(s, w, z0, z1, rows, bay=4.1, first=0., key="plaster", quoin=True):
    """Plastered wall with framed windows. rows: (sill height, width, height, hood) above z0."""
    s.rail(key, w, w.S[:-1], w.S[1:], z0, z1, -.4, 0.); s.rail("cream", w, w.S[:-1], w.S[1:], z0 - 6, z0, -.4, .16); n = max(1, int((w.w - 1.6) / bay)); x = w.w / 2 + (np.arange(n) - (n - 1) / 2) * bay; r = s.rng
    for h, a, b, hood in rows:
        z = z0 + h; o = np.ones(n) * z; f = lambda key, x0, x1, b0, b1, d, tone=None: s.pane(key, w, x0, x1, b0, b0, b1, b1, d, tone=tone); lit = r.random(n) < .35
        f("pane", x - a / 2, x + a / 2, o, o + b, .02); f("room", x[lit] - a / 2, x[lit] + a / 2, o[lit], o[lit] + b, .03, (.9, .62, .34, .5)) if lit.any() else None
        for q in (-1, 1): s.post("cream", w, x + q * (a / 2 + .14), z - .1, z + b + .1, .28, 0, .14)
        s.rail("cream", w, x - a / 2 - .3, x + a / 2 + .3, z + b, z + b + .3, 0, .18); s.rail("cream", w, x - a / 2 - .4, x + a / 2 + .4, z - .28, z, 0, .26); s.post("white", w, x, z, z + b, .1, .0, .06); s.rail("white", w, x - a / 2, x + a / 2, z + b * .62, z + b * .62 + .1, 0, .06)
        if hood: s.rail("cream", w, x - a / 2 - .5, x + a / 2 + .5, z + b + .55, z + b + .8, 0, .42); s.pane("cream", w, x - a / 2 - .5, x + a / 2 + .5, z + b + .8, z + b + .8, z + b + .85, z + b + .85, .3, .3)
    for z, h, d in ((z0, 1.1, .16), (z0 + (z1 - z0) * .36, .28, .16), (z1 - .75, .3, .3), (z1 - .45, .45, .62)): s.rail("cream", w, w.S[:-1], w.S[1:], z, z + h, 0, d)
    if quoin:
        for x in (0, w.w): s.post("cream", w, x + (.5 if x == 0 else -.5), z0, z1, 1., 0, .12)


def helmet(s, x, y, prof, n=8, key="copper", turn=22.5):
    t = np.radians(np.linspace(0, 360, n + 1) + turn)
    for (r0, z0), (r1, z1) in zip(prof[:-1], prof[1:]):
        a, b = [np.c_[x + r * np.cos(t), y + r * np.sin(t), np.full(n + 1, z)] for r, z in ((r0, z0), (r1, z1))]; s.add(key, a[:-1], a[1:], b[1:], b[:-1], np.c_[np.repeat(s.rng.uniform(.85, 1.1, (n, 1)), 3, 1), np.ones(n)])
    s.drum("gold", x, y, .35, prof[-1][1] - .2, prof[-1][1] + .6, 8); s.drum("gold", x, y, .07, prof[-1][1] + .5, prof[-1][1] + 2.2, 6)


def castle():
    s = Tower("Royal Castle", 30); e, g = 4.4, -12.4; hi, lo_ = 11.4, 13.1
    O = [(1047.3, 1616), (1131.6, 1616), (1140, 1671), (1096.4, 1775.6), (1076, 1766.6), (1098.3, 1712.6), (1049.3, 1712.6)]; I = [(1064.6, 1631.8), (1115.6, 1632), (1122.4, 1664), (1110, 1693.2), (1064.6, 1693)]
    R = [(1056, 1624.2, hi), (1123.4, 1624.2, hi), (1131.2, 1667.4, 12.4), (1114.6, 1703.4, lo_), (1090.2, 1761.5, lo_), (1057.2, 1702.9, hi)]; z = lambda p, h=e: (*p, h)
    three = [(1.9, 1.5, 2.4, 0), (6.9, 1.55, 3.1, 1), (12.1, 1.5, 2.2, 0)]; saxon = [(1.6, 1.6, 2.8, 0), (6.6, 1.8, 4., 1), (12.6, 1.5, 1.9, 0)]
    for i, w in enumerate(edges(O)): front(s, w, g if i not in (1, 2) else g - 3.5, e, [(h + (3.5 if i in (1, 2) else 0), *q) for h, *q in (saxon if i in (1, 2, 3, 4) else three)])
    C = I[::-1]
    for w in edges(C): front(s, w, g, e, three, 4.2)
    for q in ((O[0], O[1], R[1], R[0]), (O[1], O[2], R[2], R[1]), (O[2], O[3], R[4], R[2]), (O[3], O[4], R[4], R[4]), (O[4], O[5], R[3], R[4]), (O[5], O[6], R[5], R[3]), (O[6], O[0], R[0], R[5]), (I[0], I[1], R[1], R[0]), (I[1], I[2], R[2], R[1]), (I[2], I[3], R[3], R[2]), (I[3], I[4], R[5], R[3]), (I[4], I[0], R[0], R[5])):
        tiles(s, "tile", z(q[0]), z(q[1]), q[2], q[3])
    for a, b in zip([R[0], R[1], R[2], R[3], R[3], R[5]], [R[1], R[2], R[3], R[4], R[5], R[0]]): s.beam("tile", a, b, .45, .3, (1.2, 1.2, 1.2, 1))
    # south stub
    T = [(1117.4, 1617.2), (1121.4, 1606.4), (1134.2, 1611), (1131, 1620)]
    for w in edges(T)[:3]: front(s, w, g - 2, e, [(h + 2, *q) for h, *q in three], 3.6)
    ra, rb = (1124, 1622, hi), (1127.2, 1611.6, hi); tiles(s, "tile", z(T[0]), z(T[1]), rb, ra); tiles(s, "tile", z(T[1]), z(T[2]), rb, rb); tiles(s, "tile", z(T[2]), z(T[3]), ra, rb)
    # Saxon front to the river: two side pavilions and the domed centre
    a, b = np.array(O[2]), np.array(O[3]); t = (b - a) / np.hypot(*(b - a)); n = np.array([t[1], -t[0]])
    for y in (1680.5, 1751.):
        c = a + t * (y - a[1]) / t[1]; P = [c - t * 8.8, c - t * 8.8 + n * 6, c + t * 8.8 + n * 6, c + t * 8.8]
        for w in edges(P)[:3]: front(s, w, g - 3.5, e + .6, [(h + 3.5, *q) for h, *q in saxon], 3.7)
        top = (*(c + n * .5), 13.2); back = (*(c - n * 7.), 13.2); q = [(*p, e + .6) for p in P]; tiles(s, "tile", q[0], q[1], top, back); tiles(s, "tile", q[2], q[3], back, top); tiles(s, "copper", q[1], q[2], top, top, 1.4, 2.)
        s.box("cream", *(c + n * 6), e + .6, e + 2.6, .7, 7, math.atan2(n[1], n[0])); s.box("cream", *(c + n * 6), e + 2.6, e + 3.6, .7, 3.4, math.atan2(n[1], n[0]))
    c = a + t * (1713.5 - a[1]) / t[1]; P = [c + t * u + n * d for u, d in ((-12, 0), (-10.5, 5.5), (-5.5, 8.6), (5.5, 8.6), (10.5, 5.5), (12, 0))]; k0, k1 = c - t * 4 + n * .6, c + t * 4 + n * .6
    for w in edges(P)[:5]: front(s, w, g - 3.5, e + 1., [(h + 3.5, *q) for h, *q in saxon], 3.5)
    m = [P[i] + ((c + t * np.clip(np.dot(P[i] - c, t), -5, 5) + n * .5) - P[i]) * .42 for i in range(6)]
    for i in range(5):                                                          # bulging copper dome in two steps
        l0, l1 = [(k0 if i_ < 3 else k1) for i_ in (i, i + 1)]; tiles(s, "copper", z(P[i], e + 1), z(P[i + 1], e + 1), z(m[i + 1], 11.6), z(m[i], 11.6), 1.2, 1.6); tiles(s, "copper", z(m[i], 11.6), z(m[i + 1], 11.6), z(l1, 15.), z(l0, 15.), 1.2, 1.6)
    q = [c - t * 12 - n * 3, c + t * 12 - n * 3]; tiles(s, "copper", z(P[0], e + 1), z(m[0], 11.6), z(k0, 15.), z(q[0], 8.)); tiles(s, "copper", z(P[5], e + 1), z(m[5], 11.6), z(k1, 15.), z(q[1], 8.)); s.beam("copper", z(k0, 15.), z(k1, 15.), .5); tiles(s, "copper", z(k0 - n * 7, 12.6), z(k1 - n * 7, 12.6), z(k1, 15), z(k0, 15))
    # Sigismund's tower
    x, y, h = 1051.3, 1662., 5.75; Q = [(x - h, y + h), (x - h, y - h), (x + h, y - h), (x + h, y + h)]
    for i, w in enumerate(edges(Q)):
        front(s, w, g, 22.6, [(18.5, 1.2, 2.2, 1), (24., 1.1, 1.5, 0)], 5.2); s.rail("cream", w, 0, w.w, 4.4, 5.2, 0, .4); s.rail("cream", w, 0, w.w, 21.4, 22.8, 0, .7)
        u = np.radians(np.linspace(0, 360, 25)); f = lambda r, d: w.at(w.w / 2 + r * np.cos(u), 17.4 + r * np.sin(u), d); m = w.at(w.w / 2, 17.4, .5)
        s.add("gold", f(2.15, .42)[:-1], f(2.15, .42)[1:], f(1.85, .5)[1:], f(1.85, .5)[:-1]); s.add("pane", f(1.85, .48)[:-1], f(1.85, .48)[1:], m, m); s.beam("gold", w.at(w.w / 2, 17.4, .56), w.at(w.w / 2 + .7, 18.5, .56), .16); s.beam("gold", w.at(w.w / 2, 17.4, .56), w.at(w.w / 2 - 1., 16.6, .56), .13)
        for a in range(12): c0, c1 = math.cos(a * math.pi / 6), math.sin(a * math.pi / 6); s.beam("gold", w.at(w.w / 2 + 1.45 * c0, 17.4 + 1.45 * c1, .54), w.at(w.w / 2 + 1.75 * c0, 17.4 + 1.75 * c1, .54), .1)
        px, py = Q[i]; o = (px + (x - px) * .13, py + (y - py) * .13); s.drum("cream", *o, .55, 22.8, 24.2, 8); s.drum("cream", *o, .4, 24.2, 27.4, 4, r1=.06)
        if i in (0, 2): s.pane("cream", w, w.w / 2 - 2.6, w.w / 2 + 2.6, g, g, g + 6.6, g + 6.6, .2); s.pane("pane", w, w.w / 2 - 1.7, w.w / 2 + 1.7, g, g, g + 5.4, g + 5.4, .24)
    s.cap("copper", Q, 22.8); helmet(s, x, y, [(6., 22.8), (5.75, 24.2), (5.35, 26.4), (5.1, 28.2), (4.3, 29.6), (3.1, 30.5), (2.5, 31.2), (2.35, 32.2)]); helmet(s, x, y, [(1.5, 32), (1.5, 36.4)], key="graph")
    for a in range(8): s.beam("copper", (x + 2 * math.cos(a * math.pi / 4 + .39), y + 2 * math.sin(a * math.pi / 4 + .39), 32.2), (x + 2 * math.cos(a * math.pi / 4 + .39), y + 2 * math.sin(a * math.pi / 4 + .39), 36.4), .42)
    helmet(s, x, y, [(2.5, 36.2), (2.55, 37.4), (2.1, 38.8), (1.1, 40.2), (.7, 41.5), (.45, 43.5), (.12, 47.2)])
    # corner turrets and the octagonal Wladyslaw tower in the courtyard
    for x, y, top in ((1051.8, 1709.6, 17.6), (1049.6, 1618.6, 18.4)):
        q = 2.75; w = [(x - q, y + q), (x - q, y - q), (x + q, y - q), (x + q, y + q)]
        for v in edges(w): front(s, v, g, 9.2, [(18, .9, 1.7, 0)], 4)
        s.cap("copper", w, 9.2); d = top - 9.2; helmet(s, x, y, [(3., 9.2), (2.95, 9.2 + d * .14), (2.4, 9.2 + d * .3), (1.2, 9.2 + d * .42), (.95, 9.2 + d * .5), (.95, 9.2 + d * .66), (1.25, 9.2 + d * .72), (.7, 9.2 + d * .84), (.1, top)])
    x, y = 1120.6, 1662.6; u = np.radians(np.arange(8) * 45 + 22.5); w = np.c_[x + 4.5 * np.cos(u), y + 4.5 * np.sin(u)]
    for v in edges(w): front(s, v, g, 14.2, [(5.5, 1., 2., 0), (12, 1., 2., 0), (21.6, 1., 2.6, 0)], 5, quoin=False)
    helmet(s, x, y, [(4.9, 14.2), (4.75, 15.6), (4., 17.2), (2.4, 18.3), (1.6, 18.9), (1.5, 20.9), (1.95, 21.3), (1.5, 22.5), (.5, 23.6), (.12, 25)])
    # copper dormers: centre on the eave side of the roof, facing the courtyard (0, -1) and (0, 1) or the Saxon normals
    def dormer(x, y, d, w, h, zb, key="copper"):
        d = np.array(d, float); p = np.array([-d[1], d[0]]); f, b = np.array([x, y]) + d * 1.5, np.array([x, y]) - d * 1.9; A, B, Cc, D = [np.array([*(q + p * k), zz]) for q, k, zz in ((f, -w / 2, zb), (f, w / 2, zb), (f, w / 2, zb + h), (f, -w / 2, zb + h))]
        if np.dot(np.cross(B - A, D - A)[:2], d) < 0: A, B, Cc, D = B, A, D, Cc
        s.add("cream", A, B, Cc, D); k = d * .06; mid = (A + B) / 2; s.add("pane", *[np.array([*(mid[:2] + (q[:2] - mid[:2]) * .6 + k), zb + (q[2] - zb) * .8 + .15]) for q in (A, B, Cc, D)]); r0, r1 = np.array([*f, zb + h + w * .3]), np.array([*b, zb + h + w * .3]); s.add("copper", D, Cc, r0, r0)
        for q, zt in ((-1, 0), (1, 0)): e0, e1 = np.array([*(f + p * q * (w / 2 + .15)), zb + h]), np.array([*(b + p * q * (w / 2 + .15)), zb + h]); tiles(s, "copper", e0, e1, r1, r0, 2, 2); l0, l1 = e0 - (0, 0, h), e1 - (0, 0, h); s.add("copper", l0, l1, e1, e0); s.add("copper", l1, l0, e0, e1)
    for x in (1069, 1073.5, 1078, 1099.6, 1104, 1108.5): dormer(x, 1695.8, (0, -1), 1.8, 1.8, 6.)
    for x in (1070, 1074, 1078, 1103.4, 1107.8, 1112): dormer(x, 1629., (0, 1), 1.8, 1.8, 6.)
    dormer(1089., 1695.6, (0, -1), 5.6, 3., 5.); dormer(1090.6, 1629.2, (0, 1), 5.6, 3., 5.)
    for x, y in ((1091.2, 1746), (1092.9, 1742), (1094.5, 1738)): dormer(x - 2., y - .9, -n, 2.2, 1.8, 6.4)
    for x, y in ((1112.8, 1736.2), (1117.4, 1728.4), (1128.8, 1698.4), (1132.6, 1689.6)): dormer(x, y, n, 2.2, 1.8, 6.4)
    for x, y, zt in ((1066, 1705.2, 12.4), (1077.6, 1705.6, 12.4), (1102.4, 1706, 12.6), (1110, 1706.4, 13.4), (1075.4, 1701.6, 12.6), (1082, 1701.6, 12.6), (1095.8, 1701.8, 12.6), (1066, 1621, 11.4), (1080, 1620.6, 11.4), (1102.2, 1620.8, 11.4), (1117.6, 1620.6, 11.4), (1066, 1626.6, 12), (1080.6, 1627, 12), (1102.4, 1627, 12), (1053, 1693, 11), (1060, 1693, 11.4), (1059.6, 1679.6, 11.4), (1061, 1673, 11), (1060, 1648.8, 11.4), (1058, 1637.4, 11.6), (1051.6, 1649, 10), (1127, 1637, 12.6), (1133, 1642, 11), (1130, 1652, 12.8), (1120.4, 1677, 11), (1130, 1681, 14), (1126, 1690.4, 14.2), (1122, 1699.8, 14.4), (1114, 1719.4, 14.6), (1110, 1729, 14.6), (1106.4, 1738, 14.6), (1096.4, 1756, 14.6), (1092, 1764.6, 14)):
        s.box("cream", x, y, zt - 3.4, zt, 1.5, .8, .4 if y > 1712 else 0); s.box("tile", x, y, zt, zt + .25, 1.8, 1.1, .4 if y > 1712 else 0)
    return s
