"""Fourth batch, by hand from LiDAR 2025 levels and the 2022 obliques (Blender, in memory; used by city_aerials.py --real2).

clear()  takes the generated versions out, before city_special.apply()
build()  Andersa slab by Krasinski Garden, Ilmet, GUS, Focus, North Gate, Warsaw Trade Tower, Kubicki Arcades, City Hall and the former stock exchange on Plac Bankowy with the square
Measured: outlines, levels, arcade lines, arch places, dome profile. Inferred: bay phase, rooms, mouldings, plant shapes. Plac Bankowy was a building site on the 2025 photo: beds follow the kerbs seen there, planting and paving are inferred.
"""
import json, math
import bpy
import numpy as np
import city_build as C
import city_special as T
import city_towers2 as B
L, Wall, Tower, edges = B.L, B.Wall, B.Tower, B.edges
L["GLASS"].update(ochre=(.24, .30, .33), petrol=(.13, .27, .28)); L["FIN"].update(paleframe=((.40, .40, .385), .75, 0), salmon=((.50, .315, .185), .85, 0), brickred=((.36, .145, .095), .85, 0), bluemetal=((.150, .205, .255), .5, .3), brick=((.300, .105, .060), .85, 0), brickband=((.62, .58, .52), .8, 0), chalk=((.66, .64, .59), .75, 0), rib=((.60, .58, .53), .75, 0), umberstrip=((.115, .050, .035), .8, 0), kubred=((.42, .085, .040), .85, 0), kubstone=((.60, .57, .51), .8, 0), turf=((.074, .098, .034), .95, 0), hedge=((.030, .056, .018), .95, 0),
    patina=((.155, .215, .172), .8, 0), bluebar=((.40, .47, .52), .45, .3), roofpink=((.42, .34, .30), .9, 0), seam=((.10, .15, .118), .8, 0), felt=((.105, .112, .125), .9, 0), path=((.40, .36, .29), .95, 0), slabs=((.36, .345, .32), .85, 0), bloom=((.33, .035, .05), .9, 0), bloom2=((.14, .06, .30), .9, 0), tealroof=((.045, .26, .23), .8, 0), sagebar=((.27, .33, .32), .5, .15), oldplaster=((.66, .59, .43), .85, 0), palestone=((.64, .61, .53), .8, 0), dark=((.020, .021, .024), .7, 0), granit=((.365, .305, .265), .6, 0), statue=((.045, .060, .050), .45, .5), basalt=((.10, .10, .105), .7, 0))
IDS = {"slab": [34641], "ilmet": [50470, 161764], "gus": [17905, 28649, 58052, 93192], "focus": [28078], "wtt": [68509, 95400], "north": [15536, 15624], "central": [97334], "pzo": [2094], "poniatowski towers": [154830, 27858, 39103, 39321, 39322, 137902, 164175, 86253, 131319, 160387, 97920, 67705, 83715, 160422], "palaces": [99381, 16753, 51946]}


def clear():
    b = np.load(C.D / "buildings.npz"); ids = np.flatnonzero(np.isin(b["fid"], [i for v in IDS.values() for i in v])); st = np.r_[0, np.cumsum(b["rn"])[:-1]]; n = {}
    for name, c, o in (("City | walls", b["wv"].mean(1), b["wb"]), ("City | trim", b["tv"].mean(1), b["tb"]), ("City | detail boxes", b["ex"][:, :3] + b["ex"][:, 5:6] * [0, 0, .5], b["eb"]), ("City | roofs", np.add.reduceat(b["rv"], st) / b["rn"][:, None], b["rb"])): n[name[7:]] = T.sink(B.same(c[np.isin(o, ids)]), (name,), -40.)
    for o in [o for o in bpy.data.objects if o.name.startswith(("LM | Warsaw Trade Tower", "LM | Mennica"))]: bpy.data.objects.remove(o)
    print("TOWERS3 old parts", n, flush=True)


# ------------------------------------------------------------------ parts
def arcade(s, w, z0, z1, bay, spring, half, key="palestone", deep=1., back="dark", rows=None, trim="palestone", keystone=True):
    """Wall with a row of round arches: true openings with reveals, dark behind."""
    n = max(1, round(w.w / bay)); b = w.w / n; t = np.linspace(math.pi, 0, 13); hs = min(half, b / 2 - .25); ax, az = hs * np.cos(t), spring + hs * np.sin(t)
    s.pane(back, w, w.S[:-1], w.S[1:], z0, z0, z1, z1, -deep)
    for i in range(n):
        c = (i + .5) * b; s.pane(key, w, i * b, c - hs, z0, z0, z1, z1, 0.); s.pane(key, w, c + hs, (i + 1) * b, z0, z0, z1, z1, 0.); x, z = c + ax, z0 + az
        s.pane(key, w, x[:-1], x[1:], z[:-1], z[1:], z1, z1, 0.); p, q = w.at(x, z, 0.), w.at(x, z, -deep); s.add(key, p[1:], p[:-1], q[:-1], q[1:])
        for e in (-1, 1): u = c + e * hs; s.add(key, w.at(u, z0, 0), w.at(u, z0 + spring, 0), w.at(u, z0 + spring, -deep), w.at(u, z0, -deep))
        o, r = hs + .32, hs; s.add(trim, w.at(c + r * np.cos(t[:-1]), z0 + spring + r * np.sin(t[:-1]), .09), w.at(c + r * np.cos(t[1:]), z0 + spring + r * np.sin(t[1:]), .09), w.at(c + o * np.cos(t[1:]), z0 + spring + o * np.sin(t[1:]), .09), w.at(c + o * np.cos(t[:-1]), z0 + spring + o * np.sin(t[:-1]), .09))
        for e in (-1, 1): s.post(trim, w, c + e * (hs + .16), z0 + spring - .3, z0 + spring + .02, .5, 0, .16)
    s.rail(trim, w, w.S[:-1], w.S[1:], z1 - .32, z1, 0, .28); s.rail(trim, w, w.S[:-1], w.S[1:], z0 - 3, z0 + .5, -.3, .08)


def windows(s, w, z0, z1, rows, bay=3.4, key="oldplaster"):
    """Plastered front; rows: (sill, width, height, hood). Narrow leftovers stay plain."""
    if w.w < .25: return
    L_ = w.S[:-1], w.S[1:]; s.rail(key, w, *L_, z0 - 3, z1, -.3, 0.); n = int((w.w - 1.) / bay)
    if w.w > 1.2: s.rail("palestone", w, *L_, z0 - 3, z0 + .9, 0, .1); s.rail("palestone", w, *L_, z1 - .35, z1, 0, .45); s.rail("palestone", w, *L_, z1 - .8, z1 - .6, 0, .2)
    if n < 1: return
    x = w.w / 2 + (np.arange(n) - (n - 1) / 2) * (w.w - 1.) / n
    for h, a, b, hood in rows:
        z = z0 + h
        if z + b > z1 - .7: continue
        o = np.full(n, z); s.pane("pane", w, x - a / 2, x + a / 2, o, o, o + b, o + b, .015); [s.post("palestone", w, x + q * (a / 2 + .1), z - .05, z + b + .08, .2, 0, .1) for q in (-1, 1)]; s.rail("palestone", w, x - a / 2 - .2, x + a / 2 + .2, z + b, z + b + .2, 0, .13); s.rail("palestone", w, x - a / 2 - .25, x + a / 2 + .25, z - .2, z, 0, .2); s.post("white", w, x, z, z + b, .08, 0, .05); s.rail("white", w, x - a / 2, x + a / 2, z + b * .62, z + b * .62 + .08, 0, .05)
        if hood: s.rail("palestone", w, x - a / 2 - .35, x + a / 2 + .35, z + b + .45, z + b + .65, 0, .32)


def columns(s, P, z0, z1, r=.45, key="kubstone"):
    for x, y in P:
        s.box(key, x, y, z0, z0 + .5, r * 2.7, r * 2.7, .5); s.drum(key, x, y, r, z0 + .5, z1 - .55, 14, r1=r * .85); s.drum(key, x, y, r * 1.25, z1 - .55, z1 - .28, 12); s.box(key, x, y, z1 - .28, z1, r * 2.6, r * 2.6, .5)


def between(a, b, n, inset=0.): a, b = np.array(a, float), np.array(b, float); f = np.linspace(inset, 1 - inset, n)[:, None]; return a + (b - a) * f


def balustrade(s, w, z, key="palestone", h=.95):
    n = max(2, round(w.w / .36)); s.rail(key, w, w.S[:-1], w.S[1:], z, z + .18, -.35, .05); s.rail(key, w, w.S[:-1], w.S[1:], z + h - .16, z + h, -.38, .08); s.post(key, w, np.linspace(.2, w.w - .2, n), z + .18, z + h - .16, .17, -.25, -.05)


def solid(s, P, z0, z1, wall, cap="copper"):
    [wall(w) for w in edges(P)]; s.cap(cap, P, z1)


def quad(o, a, b, u0, u1, v0, v1): o, a, b = (np.array(k, float) for k in (o, a, b)); return [tuple(o + a * u + b * v) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]


# ------------------------------------------------------------------ buildings
def slab():
    """Office slab at Krasinski Garden: ribbed long sides, white ends with a brown strip."""
    s = Tower("Krasinski slab", 81); s.lite = True; g = -8.6; P = [(256.9, 1520.1), (280.9, 1537.8), (272.2, 1549.8), (248.3, 1532.1)]; W = edges(P); n = 13; st = 3.62; z0 = -4.4
    for i in (0, 2):
        w = W[i]; s.curtain(w, z0, z0 + st * 12, st, w.w / 18, "smoke", mull=None, ledge=None, sill=0, blind=.45, lit=.2, back=.6); x = np.linspace(0, w.w, 19)
        for k in range(13): z = z0 + st * k; s.rail("rib", w, 0, w.w, z - .28, z + .28, -.3, .34)
        for k in range(12):
            z = z0 + st * k; s.pane("sage", w, x[:-1], x[1:], z + .28, z + .28, z + 1.05, z + 1.05, .14)
            a, b = x[:-1], x[:-1] + .34; q = w.at      # the sculpted ribs: wide at the bottom on one side, wide at the top on the other
            s.add("rib", q(a - .12, z + .28, .05), q(a + .42, z + .28, .05), q(a + .10, z + st - .28, .5), q(a - .12, z + st - .28, .5)); s.add("rib", q(a + .42, z + .28, .05), q(a + .42, z + .28, -.1), q(a + .10, z + st - .28, -.1), q(a + .10, z + st - .28, .5)); s.add("rib", q(a - .12, z + .28, -.1), q(a - .12, z + .28, .05), q(a - .12, z + st - .28, .5), q(a - .12, z + st - .28, -.1))
        s.louvres(w, z0 + st * 12 + .3, 44.4, "graph", .75, .22); s.rail("rib", w, 0, w.w, 44.2, 44.9, -.4, .3); s.rail("dark", w, 0, w.w, g - 1, z0, -2.6, -2.5)
        for k in np.linspace(1.4, w.w - 1.4, 7): s.beam("rib", w.at(k, g - 1, -1.4), w.at(k, z0, -.2), .55, .9)
    for i in (1, 3): w = W[i]; s.rail("chalk", w, 0, w.w, g - 1, 44.9, -.4, .1); s.pane("umberstrip", w, w.w / 2 - .75, w.w / 2 + .75, g + 3, g + 3, 43.6, 43.6, .115)
    s.cap("darkdeck", P, 44.4); c = np.mean(P, 0); a = math.atan2(17.7, 24.); r = np.random.default_rng(3)
    for _ in range(34): u, v = r.uniform(-13, 13), r.uniform(-5.4, 5.4); q = c + np.array([math.cos(a) * u - math.sin(a) * v, math.sin(a) * u + math.cos(a) * v]); k = r.random(); s.box("plant", *q, 44.4, 44.4 + r.uniform(.4, 1.2), r.uniform(.4, 1.4), r.uniform(.4, 1.), a) if k < .6 else s.beam("graph", (*q, 44.4), (*q, 44.4 + r.uniform(2.5, 6.4)), .09)
    s.box("rib", *(c + 2), 44.4, 47.2, 5, 4, a); return s


def ilmet():
    s = Tower("Ilmet", 82); s.lite = True; g = -1.; brick = dict(storey=3.55, bay=2.9, glass="ochre", mull=("brick", 1.25, .16), ledge=("brick", 1.7, .16), sill=0, blind=.3, lit=.25); stone = dict(storey=3.55, bay=1.35, glass="ochre", mull=("chalk", .72, .16), ledge=("chalk", 1.6, .16), sill=0, lit=.25)
    def bands(w, z0, z1): [s.rail("brickband", w, w.S[:-1], w.S[1:], z - .13, z + .13, .1, .24) for z in np.arange(z0, z1, 3.55)]
    P = [(-10.6, -107.6), (-5., -107.6), (-5., -108.4), (5.4, -108.4), (5.4, -105), (7.4, -104.2), (7.4, -102.6), (13., -102.2), (13.8, -91), (13.4, -83.6), (11.6, -79.2), (-8.6, -78.6), (-9.6, -81), (-11.4, -93), (-12.2, -98), (-12.1, -103.4)]
    for i, w in enumerate(edges(P)):
        k = dict(stone if i == 2 else brick)
        if w.w < 2.4: s.blank("brick" if i != 2 else "chalk", w, g, 73.4, 3.55, .16)
        else: s.curtain(w, g + 4.6, 73.2, **k); s.rail("chalk", w, 0, w.w, g - 1, g + 4.6, -.4, .12)
        if i != 2: bands(w, g + 4.6, 73.6)
        s.rail("chalk", w, 0, w.w, 72.9, 74.4, -.5, .3)
    s.cap("deck", P, 73.5); U = [(-5., -108.4), (5.4, -108.4), (5.4, -78.8), (-5., -78.8)]
    for i, w in enumerate(edges(U)): s.blank("chalk" if i in (0, 2) else "pale", w, 73.4, 81.9, 2.8, .1, 2.6); s.rail("chalk", w, 0, w.w, 81.6, 82.9, -.4, .25)
    x = np.linspace(-3.6, 3.6, 7); w = edges(U)[0]; s.pane("pane", w, x + 5.2 - .32, x + 5.2 + .32, 75, 75, 77.2, 77.2, .13)
    s.cap("deck", U, 82.); s.box("plant", .4, -98.5, 82, 86, 6, 5); s.box("plant", .8, -88, 82, 84, 6, 8); s.drum("graph", .6, -98.5, 2.6, 86, 86.3, 20); s.lattice("alu", 1.5, -92, 82, 92, .8, .3, 1.6, .1)
    # the round front to the roundabout, up to 50 m
    t = np.linspace(0, math.pi, 23); N = [(.9 + 12.4 * math.cos(a), -80. + 9.2 * math.sin(a)) for a in t]; w = Wall(N); s.curtain(w, g + 4.6, 50.2, **{**brick, "bay": 1.7, "mull": ("brick", .22, .16)}); bands(w, g + 4.6, 50.4); s.rail("chalk", w, w.S[:-1], w.S[1:], 49.8, 51.3, -.4, .3); s.curtain(w, g, g + 4.4, 4.4, 2., "smoke", sill=0); s.cap("deck", N, 50.3)
    # podium: every side has its own pattern and its own levels (obliques 2022 from four sides, LiDAR 2025)
    zt = 23.5; Q = [(-53.5, -126.3), (-28.8, -117.8), (-28.8, -102.), (-12., -103.), (-10., -80.), (-40.5, -87.2), (-63.8, -92.8), (-68.4, -103.2)]; E = edges(Q); white = "chalk"
    def win(w, U, Z, a=1.5, h=1.9, d=.13):                                       # dark window with a thin pale frame, two leaves
        U, Z = [k.ravel() for k in np.meshgrid(np.asarray(U, float), np.asarray(Z, float))]; s.pane("pane", w, U - a / 2, U + a / 2, Z, Z, Z + h, Z + h, d)
        for q in (-a / 2, 0., a / 2): s.post("umberstrip", w, U + q, Z, Z + h, .09, d - .02, d + .06)
        s.rail(white, w, U - a / 2 - .1, U + a / 2 + .1, Z - .16, Z, d - .1, d + .12)
    grid = dict(storey=3.45, bay=1.7, glass="coal", mull=("graph", .09, .16), ledge=("alu", .13, .2), sill=0, blind=.15, lit=.2); rows = np.array([9.6, 13.05, 16.5, 19.95])
    w = E[0]; s.blank(white, w, g - 1, zt, 3.45, .1); win(w, w.w - np.array([9.6, 6., 2.4]), rows)                          # south: blank, windows only near the court
    w = E[1]; s.blank(white, w, g - 1, zt, 3.45, .1); win(w, [3.5, 7.1, 10.7], rows[:3])
    w = E[2]; s.curtain(w, 10., zt, 3.4, 1.3, "ochre", mull=("alu", .08, .12), ledge=(white, 1.5, .3), sill=0, blind=.35)    # court: ribbon windows
    s.blank(white, E[3], g - 1, zt, 3.45, .1)
    for w in E[4:6]:                                                               # avenue: dark glass wall over a recessed ground floor
        s.curtain(w, 3.6, 22.6, **grid); s.rail("graph", w, 0, w.w, g - 1, 3.6, -3., -2.8); [s.post(white, w, x, g - 1, 3.6, .7, -.8, 0.) for x in np.arange(1., w.w, 6.8)]
    def frame(w, x0, x1, top, deep=2.6):                                          # white box in front of the glass: two rows of windows over a tall double portal
        o = lambda x, d: w.at(np.array([x]), 0., d)[0, :2]; P = [o(x0, deep), o(x1, deep), o(x1, -.2), o(x0, -.2)]; P = P if sum(np.cross(p, q) for p, q in zip(P, P[1:] + P[:1])) > 0 else P[::-1]; F = max(edges(P), key=lambda v: min(np.dot(v.at(np.array([v.w / 2]), 0., 1.)[0, :2] - np.mean(P, 0), o((x0 + x1) / 2, deep) - np.mean(P, 0)), 99) + v.w * .01); l = F.w; k = np.array([.125, .375, .625, .875]) * l
        for v in edges(P): s.rail(white, v, 0, v.w, 9.2, top, -.3, .02); s.rail(white, v, 0, v.w, top - .3, top + .5, -.3, .18)
        s.cap("gravel", P, top); win(F, k, [10.2, 13.6], 2.2, 2.); [s.post(white, F, x, g - 1, 9.4, 1.5, -.6, .02) for x in (.75, l / 2, l - .75)]
        for m in (l * .27, l * .73): s.pane("pane", F, m - l * .19, m + l * .19, g, g, 9.2, 9.2, -.5); [s.post("graph", F, m + q * l * .19, g, 9.2, .12, -.5, -.36) for q in (-.33, .33)]; [s.rail("alu", F, m - l * .19, m + l * .19, z, z + .14, -.5, -.36) for z in (3.4, 6.6)]
    frame(E[4], 3.2, 18.8, 17.); frame(E[5], 1.6, 15.8, 17.)
    m = E[4]; s.rail("brick", m, 25.8, 28.8, 17., 28.4, -1., .5)                       # brick pier through all levels
    for w in (E[6], Wall([E[7].at(np.array([0.]), 0., 0.)[0, :2], E[7].at(np.array([10.]), 0., 0.)[0, :2]])): s.curtain(w, 6.6, 22.6, **{**grid, "mull": ("alu", .12, .2), "ledge": ("alu", .2, .24)}); [s.post(white, w, x, g - 1, 6.6, .8, -.8, 0.) for x in np.arange(1., w.w, 4.5)]      # glazed corner on stilts
    w = E[7]; s.rail(white, w, 10., w.w, g - 1, zt, -.3, .02); win(w, [13.2, 17.4, 21.6], np.r_[2.7, 6.15, rows]); [s.rail(white, w, 0, w.w, zt - .9, zt + 1., -.45, .25) for w in E]; s.cap("gravel", Q, zt)
    U = [(-55., -103.), (-33., -104.), (-27., -100.), (-27., -87.6), (-31., -86.6), (-44., -90.), (-55., -93.4)]
    for i, w in enumerate(edges(U)):
        s.rail("brick" if i in (3, 4, 5) else white, w, 0, w.w, zt - .2, 28.4, -.3, .02); s.rail(white, w, 0, w.w, 28.1, 29.1, -.4, .15)
        if i in (3, 4, 5) and w.w > 6: [s.post("alu", w, x, zt, 28., 1.8, 0, .08) for x in np.arange(2.5, w.w - 1, 5.)]
    s.cap("gravel", U, 28.3); s.box("alu", -41., -97.5, 28.3, 30., 3.2, 2., .2)
    V = [(-26.8, -101.), (-12.5, -101.5), (-11., -84.), (-26.8, -87.4)]; [s.rail(white, w, 0, w.w, zt - .2, 26.4, -.3, .02) for w in edges(V)]; s.cap("deck", V, 24.4)
    for i in range(2):
        for j in range(6): s.box("graph", -22.6 + 7. * i, -98.6 + 2.1 * j, 24.4, 26.1, 4.6, 1.7, .05); [s.drum("pane", -24.1 + 7. * i + 1.5 * k, -98.6 + 2.1 * j, .55, 26.1, 26.16, 10) for k in range(3)]
    # low deck in the court and the white wing between tower and Emilii Plater
    for P, top, rr in (([(-28.7, -102.2), (-12., -103.), (-11.5, -108.6), (5., -107.6), (5., -110.4), (-9., -112.2), (-27., -117.6)], 10.4, [2.4, 5.9]), ([(12.6, -78.8), (30.4, -95.), (21., -100.4), (12.8, -101.)], zt, np.r_[2.7, 6.15, rows])):
        for w in edges(P): s.rail(white, w, 0, w.w, g - 1, top, -.3, .02); s.rail(white, w, 0, w.w, top - .4, top + .6, -.4, .2); w.w > 6 and win(w, np.arange(2.2, w.w - 1.4, 3.1), rr)
        s.cap("gravel", P, top)
    c = np.array([-46.8, -105.5]); a = np.radians(np.arange(6) * 60 + 20); H = np.c_[c[0] + 7. * np.cos(a), c[1] + 7. * np.sin(a)]      # glass lantern
    for i in range(6): p, q = H[i], H[(i + 1) % 6]; s.add(white, (*p, zt), (*q, zt), (*q, zt + 1.4), (*p, zt + 1.4)); s.add("g:aqua", (*p, zt + 1.4), (*q, zt + 1.4), (*c, zt + 3.6), (*c, zt + 3.6)); s.beam("white", (*p, zt + 1.4), (*c, zt + 3.65), .22); [s.beam("white", (*(p + (c - p) * k), zt + 1.42 + 2.2 * k), (*(q + (c - q) * k), zt + 1.42 + 2.2 * k), .12) for k in (0, .25, .5, .75)]; [s.beam("white", (*(p + (q - p) * k), zt + 1.42), (*c, zt + 3.62), .1) for k in (.25, .5, .75)]
    return s


def pzo():
    """Seven-storey block beside the Slasko-Dabrowski bridge: salmon plaster, blue metal hips from the 2024 city model, flat dark middle (2022 obliques). Inferred: window sizes, plant."""
    s = Tower("Slasko-Dabrowski corner block", 91); s.lite = True; g, top = -28.6, -3.9; P = [(1351.2, 1643.7), (1360.2, 1632.4), (1380.5, 1645.2), (1385.9, 1637.7), (1369.3, 1620.4), (1378.2, 1608.0), (1406.8, 1637.3), (1385.5, 1665.8)]
    rows = [(2., 1.2, 1.9, 0)] + [(5.6 + 3.35 * i, 1.15, 1.75, 0) for i in range(5)]
    for w in edges(P): windows(s, w, g, top, rows, 3.3, "salmon"); s.rail("brickred", w, w.S[:-1], w.S[1:], g + 4.4, g + 4.9, 0, .16); [s.post("brickred", w, x, g, top - .8, 1.3, 0, .12) for x in (.7, w.w - .7) if w.w > 8]
    s.cap("felt", P, top + .02); b = np.load(C.D / "buildings.npz"); st = np.r_[0, np.cumsum(b["rn"])[:-1]]
    for k in np.flatnonzero(b["rb"] == np.flatnonzero(b["fid"] == 2094)[0]):
        q = b["rv"][st[k]:st[k] + b["rn"][k]].astype(float)
        if len(q) < 5: s.cap("bluemetal", q, q[:, 2])
    for x, y, lx, ly, h in ((1378, 1652.5, 7, 3.5, 2.6), (1389, 1645, 6, 4, 3.2), (1366, 1644.5, 5, 3, 1.6), (1386, 1628, 6, 3.5, 1.8)): s.box("graph", x, y, -2., -.2 + h, lx, ly, .63 if y > 1640 else .82)
    return s


def gus():
    s = Tower("GUS", 83); s.lite = True; g = -2.4; pre = dict(storey=3.5, bay=3.4, glass="smoke", mull=("chalk", 1.85, .15), ledge=("chalk", 1.65, .15), sill=0, blind=.35, lit=.2)
    A = {"S": [(615.2, -1895.7), (629.4, -1896.5), (633.8, -1814.3), (622.6, -1814.1), (619.2, -1870.8), (616.3, -1874.1)], "E": [(631., -1801.2), (636.2, -1810.9), (692.1, -1782.7), (685.8, -1770.2)], "W": [(622.6, -1799.9), (579.2, -1767.4), (571.2, -1779.5), (619.2, -1812.)]}
    A["W"] = [(571.2, -1779.5), (617.9, -1810.4), (625.2, -1799.0), (579.2, -1767.4)]; hub = [(617.9, -1810.4), (622.6, -1814.3), (633.8, -1814.3), (636.2, -1810.9), (631., -1801.2), (625.2, -1799.)]
    def outline(P, top, zr):
        P = np.array(P); n = len(P)
        for w in edges(P):
            if w.w < 5: s.blank("chalk", w, g - 1, top, 3.5, .15)
            else:
                s.curtain(w, g + 3.2, g + 3.2 + 3.5 * 6, **pre); s.curtain(w, g + 24.4, top - .6, 3., 1.35, "smoke", mull=("chalk", .28, .1), ledge=("chalk", .5, .15), sill=0); s.curtain(w, g, g + 3, 3., 3.4, "smoke", mull=("palestone", 1.6, .2), ledge=("palestone", .8, .2), sill=0)
                for k in range(7): s.rail("chalk", w, 0, w.w, g + 3.0 + 3.5 * k, g + 3.25 + 3.5 * k, .1, .3)
            s.rail("chalk", w, 0, w.w, top - .7, top + .7, -.4, .35)
        s.cap("deck", P, top)
        if zr:
            c = P.mean(0); d = P - c; e = np.array([P[i] - 1.6 * d[i] / np.hypot(*d[i]) * np.array([1, 1]) for i in range(n)])
            for w in edges(e): s.rail("graph", w, 0, w.w, top, zr, -.2, 0); s.pane("g:smoke", w, 1., max(1.2, w.w - 1), top + 1.4, top + 1.4, zr - .9, zr - .9, .05); s.rail("alu", w, 0, w.w, zr - .25, zr + .15, -.4, .3)
            s.cap("darkdeck", e, zr)
    outline(A["S"], 25.9, None); outline(A["E"], 25.9, 30.1); outline(A["W"], 25.9, 30.1); s.cap("darkdeck", hub, 30.1)
    N = [(619.6, -1864.6), (631., -1865.1), (633.6, -1814.5), (622.9, -1814.2)]
    for w in edges(N): s.rail("graph", w, 0, w.w, 25.9, 30.1, -.2, -.6); s.pane("g:smoke", w, 1., max(1.2, w.w - 1), 27.3, 27.3, 29.2, 29.2, -.5); s.rail("alu", w, 0, w.w, 29.9, 30.3, -.8, -.3)
    s.cap("darkdeck", N, 30.1)
    for w in edges(hub): s.blank("chalk", w, g, 30.1, 3.5, .1)
    a, b = np.array(N[0]), np.array(N[3]); u = (b - a) / np.hypot(*(b - a)); m = (np.array(N[0]) + N[1]) / 2
    for k in (-1.9, 1.9): p = m + np.array([u[1], -u[0]]) * k; s.beam("white", (*(p + u * 3), 30.6), (*(p + u * 47), 30.6), .35, 1.)
    for q, l in (((622.4, -1886), 5.), ((622.8, -1878), 4.), ((627, -1838), 9.), ((655, -1791), 9.), ((600, -1789), 9.)): s.box("alu", *q, 25.9 if q[1] < -1870 else 30.1, 28. if q[1] < -1870 else 32., 2.6, l, .1)
    J = [(631., -1896.1), (679., -1899.), (680.7, -1870.6), (632.4, -1869.6)]
    for w in edges(J): s.curtain(w, g, 4., 3.2, 2.7, "smoke", mull=("chalk", .9, .15), ledge=("chalk", .8, .15), sill=0); s.rail("alu", w, 0, w.w, 3.7, 4.8, -.4, .2)
    s.cap("darkdeck", J, 4.1); K = [(642.9, -1891.6), (673.6, -1893.2), (674.6, -1874.9), (643.9, -1873.3)]
    for w in edges(K): s.curtain(w, 4.1, 14., 3.3, 1.5, "ink", mull=("graph", .06, .12), ledge=("alu", .9, .25), sill=0); s.rail("alu", w, 0, w.w, 13.7, 15., -.4, .2)
    s.cap("darkdeck", K, 14.1); [s.box("alu", 649 + 5.2 * i, -1883.2 + 3.4 * (-1) ** i, 14.1, 16.2, 3.6, 5.4, .05) for i in range(5)]; return s


def focus():
    s = Tower("Focus", 84); s.lite = True; g = -.4; x0, x1, y0, y1 = 698., 766., -1687.2, -1619.8; top = 43.6; fl = 3.95; z1 = 7.6
    kw = dict(storey=fl, bay=1.5, glass="petrol", mull=("graph", .06, .14), ledge=("alu", .28, .55), sill=.9, span="aquatile", blind=.45, lit=.3, vary=.14); S_, E_, N_, W_ = edges([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    a0, a1 = 23.5, 44.5                                                          # middle field with its opening onto the atrium
    for l, r in ((0, a0), (a1, S_.w)): w = Wall([S_.at(l, 0)[:2], S_.at(r, 0)[:2]]); s.curtain(w, z1, z1 + 9 * fl, **kw)
    w = Wall([S_.at(a0, 0)[:2], S_.at(a1, 0)[:2]]); s.curtain(w, z1, z1 + 9 * fl, **{**kw, "mull": ("aquatile", 1.5, .2), "bay": 3., "ledge": ("aquatile", 1.9, .2), "sill": 0}); s.pane("dark", w, 3.2, 17.8, z1 + 2.6 * fl, z1 + 2.6 * fl, z1 + 6.6 * fl, z1 + 6.6 * fl, .28)
    for k in range(7): s.post("aquatile" if k in (0, 6) else "graph", w, 3.2 + k * 2.433, z1 + 2.6 * fl, z1 + 6.6 * fl, .5 if k in (0, 6) else .16, .2, .5)
    for z in np.linspace(2.6, 6.6, 5): s.rail("alu", w, 3.2, 17.8, z1 + z * fl - .15, z1 + z * fl + .15, .2, .55)
    for w in (E_, W_): s.curtain(w, z1, z1 + 9 * fl, **kw)
    s.curtain(N_, z1, z1 + 9 * fl, **kw)
    for w in (S_, E_, N_, W_):
        s.curtain(w, g, z1 - 1., 3.4, 2.6, "smoke", mull=("graph", .1, .1), sill=0, back=.8, ledge=("umber" if False else "graph", .4, .1)); s.rail("graph", w, 0, w.w, z1 - 1., z1 - .1, -.4, .6); [s.post("basalt", w, x, g - 1, z1 - .2, .9, 0, 2.4) for x in np.linspace(1.2, w.w - 1.2, 9)]
    s.box("chalk", 732, y0 - 3.4, g + 5.2, g + 6.8, 15, 7)
    # white frame: cornice screen in the south, open white frame along the street in the west and east
    s.rail("white", S_, -1.4, S_.w + 1.4, top + .6, top + 1.7, -.3, 2.); s.rail("white", S_, -1.4, S_.w + 1.4, top - 1.2, top - .3, .4, 2.); [s.post("white", S_, x, top - 1.2, top + 1.7, .5, 1.2, 2.) for x in np.linspace(0, S_.w, 11)]
    for w in (E_, W_): s.rail("white", w, 0, w.w, top + 2.6, top + 3.8, .6, 2.); [s.post("white", w, x, g, top + 3.8, .55, 1.3, 2.) for x in np.linspace(.4, w.w - .4, 9)]; [s.rail("white", w, x - .2, x + .2, top + 2.6, top + 3.6, -.3, 1.4) for x in np.linspace(.4, w.w - .4, 9)]
    # upper roof decks round the open court
    C0, C1, D0, D1 = 714.2, 744., -1676.4, -1625.5; R = {"w": [(x0 + .6, y0 + 3.6), (C0, y0 + 3.6), (C0, -1625.2), (x0 + .6, -1625.2)], "e": [(C1, y0 + 3.6), (x1 - .6, y0 + 3.6), (x1 - .6, -1625.2), (C1, -1625.2)], "s": [(C0, y0 + 3.6), (C1, y0 + 3.6), (C1, D0), (C0, D0)]}
    s.cap("darkdeck", [(x0, y0), (x1, y0), (x1, y0 + 3.6), (x0, y0 + 3.6)], top); s.cap("tealroof", [(x0, -1635.), (x1, -1635.), (x1, y1), (x0, y1)], top)
    for k, P in R.items():
        for w in edges(P): s.rail("pale", w, 0, w.w, top - .5, 49.8, -.4, .1); s.rail("white", w, 0, w.w, 49.4, 50.3, -.4, .25)
        s.cap("tealroof", P, 49.5)
    for w in edges([(C1, D0), (C0, D0), (C0, -1635.), (C1, -1635.)]): s.curtain(w, g + 8, 49., 3.95, 1.5, "petrol", mull=("graph", .06, .12), ledge=("pale", .9, .15), sill=.6)
    s.cap("deck", [(C0, D0), (C1, D0), (C1, -1635.), (C0, -1635.)], g + 8.)
    for cx in (706., 755.):                                                    # cigar-shaped louvre screens round the roof plant
        t = np.linspace(0, 2 * math.pi, 41); q = lambda r, z: np.c_[cx + r * 5.2 * np.cos(t), -1655 + r * 27. * np.sign(np.sin(t)) * np.abs(np.sin(t)) ** .8, np.full(41, z)]
        for z in np.arange(50.4, 54.6, .62): a, b = q(1, z), q(1, z + .34); s.add("alu", a[:-1], a[1:], b[1:], b[:-1])
        for i in range(0, 40, 2): p = q(1, 0)[i]; s.beam("graph", (*p[:2], 49.5), (*p[:2], 54.6), .16)
        for y, l in ((-1672, 7), (-1660, 6), (-1650, 6)): s.box("plant", cx, y, 49.5, 52.6, 6, l)
        s.box("deck", cx, -1640, 49.5, 54.2, 7, 9)
    return s


def north_gate():
    """Tower, glass volume and frame reach different levels on every side: the frame of grey-green metal is 28.6 m high round the west and south but the whole height in the north-east,
    and the north end of the dark west curve comes down to the ground beside it (obliques 2022 from four sides, LiDAR 2025)."""
    s = Tower("North Gate", 85); s.lite = True; g = -11.5; zt = 79.4; st = 3.62; f = g + 28.6; hi = g + 39.
    P = [(-68.2, 2404.), (-60.5, 2405.), (-38.6, 2420.8), (-62.5, 2453.9), (-65.9, 2451.6), (-66.3, 2458.)]; west = [(-74.3, 2457.7), (-74.1, 2451.5), (-73.4, 2442.1), (-72.6, 2434.), (-71.6, 2426.), (-70.2, 2416.), (-69.2, 2410.), (-68.2, 2404.)]
    w = Wall(west); s.curtain(w, g + .6, zt, st, 1.35, "coal", mull=("graph", .045, .05), ledge=("alu", .06, .16), sill=0, blind=.25, lit=.3, vary=.16, back=.6)
    south = Wall(P[:3]); s.curtain(south, hi, zt, st, 1.35, "blue", mull=("alu", .05, .12), ledge=("alu", .22, .14), sill=0, blind=.9, lit=.3, vary=.18)
    def framed(w, z0, z1, bay, n, louvres=True):                                 # wide frame: a beam at every floor, a post every n panes; louvres and a dark recess below
        s.curtain(w, z0, z1, st, bay, "coal", mull=("graph", .06, .06), ledge=("sagebar", .82, .34), sill=0, strong=n, heavy=("sagebar", .95, .4), blind=.3); s.rail("sagebar", w, 0, w.w, z1 - .9, z1 + .35, -.4, .42)
        if louvres: [s.rail("sagebar", w, 0, w.w, z, z + .34, -.1, .3) for z in np.arange(g + 5.6, z0 - .3, .72)]; s.rail("graph", w, 0, w.w, g + 5., z0, -.6, -.3); s.rail("dark", w, 0, w.w, g - 1, g + 5.2, -2.6, -2.4); [s.post("sagebar", w, x, g - 1, z0, .95, -.4, .4) for x in np.linspace(.5, w.w - .5, max(2, round(w.w / (bay * n)) + 1))]
    ne = Wall(P[2:4]); framed(ne, g + 10.5, zt - 1.4, 1.31, 4); [s.post("sagebar", ne, x, g, zt + .4, 2., 0, .4) for x in (.6, ne.w - .6)]
    for i in (3, 4): s.blank("sagebar", Wall(P[i:i + 2]), g, zt, st, .1)
    s.curtain(Wall([P[5], west[0]]), g + 4, zt, st, 1.35, "coal", ledge=("sagebar", .5, .2), sill=0)
    F = [(-75.5, 2450.4), (-74.1, 2438.), (-72.4, 2422.), (-69.6, 2402.), (-66., 2380.), (-62.6, 2363.6), (-20., 2390.4), (-38., 2421.6)]      # the frame: west to the avenue, south, north-east
    framed(Wall(F[:6]), g + 10.9, f, 1.52, 10); framed(Wall(F[5:7]), g + 10.9, f, 1.55, 8); framed(Wall(F[6:8]), g + 10.9, f, 1.5, 8); s.blank("sagebar", Wall([west[1], F[0]]), g, f, st, .1)
    s.cap("gravel", F + [(-60.5, 2405.), (-68.2, 2404.), (-72.6, 2434.), (-74.1, 2450.)], f); v = Wall(F[:6]); s.rail("white", v, v.S[:-1], v.S[1:], f + .3, f + .75, -.7, .5)      # bright flashing along the frame
    I = [(-67.6, 2403.4), (-60.8, 2375.4), (-23.8, 2397.2), (-38.8, 2420.4), (-60.5, 2405.)]
    for w in [Wall(I[k:k + 2]) for k in range(3)]: s.curtain(w, f, hi, 3.6, 1.45, "blue", mull=("alu", .05, .12), ledge=("alu", .16, .14), sill=0, blind=.4, lit=.3, vary=.18); s.rail("palestone", w, 0, w.w, hi - .2, hi + .9, -.4, .15)
    s.cap("slabs", I, hi); d = np.array([.846, .533]); e = np.array([-d[1], d[0]]); o = np.array([-60.8, 2375.4]); at = lambda a, b: o + d * a + e * b
    q = [at(6.5, 21.), at(18., 21.), at(18., 30.), at(6.5, 30.)]; z = [hi + .4, hi + .4, hi + 5.4, hi + 5.4]; s.add("g:aqua", *[(*p, k) for p, k in zip(q, z)]); [s.beam("white", (*(q[0] + (q[1] - q[0]) * k), z[0] + .05), (*(q[3] + (q[2] - q[3]) * k), z[2] + .05), .16) for k in np.linspace(0, 1, 8)]; [s.beam("white", (*(q[0] + (q[3] - q[0]) * k), z[0] + .05 + 5 * k), (*(q[1] + (q[2] - q[1]) * k), z[0] + .05 + 5 * k), .14) for k in np.linspace(0, 1, 6)]
    yaw = math.atan2(d[1], d[0]); B_ = lambda key, a, b, z0, z1, lx, ly: s.box(key, *at(a, b), hi + z0, hi + z1, lx, ly, yaw)
    B_("plant", 30., 10., 0, 5.2, 14., 15.); B_("alu", 30., 10., 5.2, 6.8, 5., 9.); B_("alu", 21., 16., 0, 4., 5., 9.); B_("alu", 24., 8., 5.2, 6.6, 8., 2.4); B_("plant", 11., 4., 0, 3.2, 9., 2.6); B_("turf", 5., 6., .02, .1, 6., 7.)
    for a in np.arange(9, 20, 2.2): x, y = at(a, 18.6); s.drum("alu", x, y, .6, hi, hi + 2.2, 12)
    A = [*P[:4], P[4], P[5], *west[:-1]]; s.cap("darkdeck", A, 76.); [s.rail("alu", v, v.S[:-1], v.S[1:], zt - .2, zt + 1.3, -.35, .12) for v in (Wall(west), south)]
    K = [(-64.3, 2413.3), (-50.3, 2422.1), (-58.8, 2436.5), (-63.6, 2433.3), (-67.6, 2437.), (-68.4, 2424.)]
    for v in edges(K): s.blank("plant", v, 76, 82.8, 2.2, .1, 2.4)
    s.cap("deck", K, 82.8); p, q = np.array((-44.5, 2421.5)), np.array((-61., 2447.)); s.beam("alu", (*p, 82.6), (*q, 82.6), 5.2, 3.6); s.beam("plant", (*(p + (-3.2, -2.1)), 80.2), (*(q + (-3.2, -2.1)), 80.2), .5, 5.6)
    for i in range(9): c = np.array((-71., 2452.)) + (np.array((-67.4, 2411.)) - (-71., 2452.)) * i / 8; s.box("plant", *c, 76, 78.6, 2.6, 3.6, .1); s.drum("graph", *c, .9, 78.6, 78.8, 12)
    s.box("plant", -58, 2426, 82.8, 85.4, 5, 5, .59); return s


def wtt():
    """Warsaw Trade Tower. Granite climbs to a different level on every side: 92 m in the south and on half of the west front, 112 m at the south-east corner, 142 m in the east and north;
    the other half of the west front and the round north side are banded glass down to the ground. Steps and terraces from LiDAR 2025, patterns from the 2022 obliques."""
    s = Tower("Warsaw Trade Tower", 27); s.lite = True; g = -4.2; cu = L["curve"]; st = 3.72
    pts = [(-1070.6, 211.2), (-1061.2, 212.8), (-1052, 220.6), (-1046.6, 231.5), (-1046.4, 243), (-1050.6, 251), (-1060, 258), (-1071, 260.4), (-1081.4, 259.6)]; arc = cu(pts, 5); arc2 = cu([(-1070.8, 213.6), (-1064.6, 213.2), (-1057.6, 216.4), (-1051.8, 223.4), (-1049.4, 233), (-1051, 243), (-1056.8, 250.4), (-1066, 254.8), (-1078.6, 254.4)], 5)
    band = dict(storey=st, bay=1.4, glass="steel", mull=("graph", .05, .10), ledge=("alu", .95, .24), sill=0, blind=.35, lit=.3, vary=.12); dark = {**band, "glass": "coal", "ledge": ("bluebar", .85, .2)}; skin = dict(storey=st, bay=1.4, glass="steel", mull=("bluebar", .06, .05), ledge=("bluebar", .08, .05), sill=0, blind=0., lit=.05, vary=.05)
    stone = dict(storey=st, bay=2.7, glass="coal", mull=("granit", 1.05, .30), ledge=("granit", 1.45, .30), sill=0, blind=.3, lit=.3)
    def heavy(w, zs, k): [s.rail(k[0], w, w.S[:-1], w.S[1:], z - k[1] / 2, z + k[1] / 2, 0, k[2]) for z in zs]
    West = Wall([(-1081.4, 259.6), (-1070.6, 211.2)]); s.curtain(West, g, g + 160, **dark); arc = np.array(arc); i = int(np.argmin(np.hypot(*(arc - (-1046.6, 231.5)).T))); a1, a2 = Wall(arc[:i + 1]), Wall(arc[i:])
    s.curtain(a1, g + 60, g + 150, **band); s.curtain(a2, g, g + 160, **band)
    for w in (West, a1, a2):                                                       # plant floors behind pale panels
        for h, t in ((69., 5.2), (117.5, 7.2)):
            if w is not a1 or h > 100: s.rail("bluebar", w, w.S[:-1], w.S[1:], g + h - t / 2, g + h + t / 2, 0, .3)
        n = np.arange(1.4, w.w, 1.4); s.post("graph", w, n, g + 114, g + 121, .05, .3, .33)
    inner = [(-1062., 236.), (-1076., 236.)]; s.cap("green", [*arc[:i + 1], *inner], g + 150); s.cap("deck", [*arc[i:], *inner[::-1]], g + 160); s.blank("bluebar", Wall([tuple(arc[i]), inner[0]]), g + 150, g + 160.8, st, .1)
    for w, h in ((a1, 150), (a2, 160)): s.rail("bluebar", w, w.S[:-1], w.S[1:], g + h - .4, g + h + 1.1, -.3, .35)
    A = Wall(arc2); s.curtain(A, g + 150, 176.5, **skin); W2 = Wall([(-1081., 257.6), (-1070.8, 213.6)]); s.curtain(W2, g + 160, 183., top=lambda x: 176.5 + 6.5 * (x / W2.w), **skin); s.roof("wtt", arc2, 173.2); s.parapet("alu", arc2[::1], 173.2, 177)
    t = np.linspace(0, A.w, 26); hi = lambda x: 177 + 6. * np.clip(1 - x / (A.w * .55), 0, 1); s.pane("g:steel", A, t[:-1], t[1:], 176.5, 176.5, hi(t[:-1]), hi(t[1:]), .1); s.post("alu", A, t, 176.5, hi(t), .14, 0, .25); s.rail("alu", A, t[:-1], t[1:], hi(t[:-1]) - .2, hi(t[:-1]) + .1, -.2, .3, za=hi(t[1:]) - .2, zb=hi(t[1:]) + .1)      # glass crown that sweeps up to the masts
    for z in (160., 165.5, 171.): x = np.linspace(3., 22., 9); s.rail("bluebar", A, x[:-1], x[1:], z, z + .35, 0, 1.3)      # sun shades on the crown
    def granite(P, h, skip=()):
        for k, w in enumerate(edges(P)):
            if k in skip: continue
            if w.w < 2.4: s.rail("granit", w, 0, w.w, g, g + h, -.3, .3); continue
            s.curtain(w, g + 8.2, g + h, **stone); s.edge("granit", w, 0, g, g + h + 1.2, 1.3); s.curtain(w, g, g + 8, 4., 2.7, "coal", mull=("granit", .8, .3), ledge=("granit", .7, .3), sill=0); heavy(w, (g + 8.2, g + 71.4, g + h), ("granit", 1.6, .5)); n = max(2, round(w.w / 2.7)); x = np.arange(1, n) * w.w / n; s.post("granit", w, x[::2], g + 8, g + h, .5, .3, .5)
        s.cap("deck", P, g + h - .4); s.parapet("granit", P, g + h - .4, g + h + 1.1)
    granite([(-1077.2, 237.8), (-1070.2, 206.2), (-1045.2, 211.6), (-1045.8, 217.4), (-1055., 236.)], 92., (3, 4)); granite([(-1056., 215.4), (-1039.4, 219.2), (-1041.6, 229.2), (-1057., 230.)], 112., (2, 3)); granite([(-1056., 226.), (-1041.4, 228.8), (-1048.6, 257.3), (-1064.5, 261.4), (-1066., 250.)], 142., (3, 4))
    # low part to the west: granite drum, square glass atrium and the quarter fan
    R = cu([(-1104.6, 236.), (-1103.4, 224.), (-1097., 213.4), (-1087., 205.4), (-1074., 201.), (-1063., 201.6), (-1056.4, 207.4)], 5); D_ = [*map(tuple, R), (-1068., 209.), (-1080., 256.6), (-1102.6, 250.4)]; w = Wall([(-1102.6, 250.4), *map(tuple, R)])
    s.curtain(w, g + 4.5, g + 15.4, 3.6, 2.6, "coal", mull=("granit", 1., .3), ledge=("granit", 1.2, .3), sill=0); s.rail("granit", w, w.S[:-1], w.S[1:], g + 15.2, g + 18.2, -.4, .4); s.rail("graph", w, w.S[:-1], w.S[1:], g - 1, g + 4.6, -.8, -.5); s.post("granit", w, np.arange(1, w.w, 5.2), g - 1, g + 4.6, 1., -.5, .2); n = Wall([(-1080., 256.6), (-1102.6, 250.4)]); s.curtain(n, g, g + 17.6, **stone); s.cap("roofpink", D_, g + 17.2)
    Q = [(-1106., 245.6), (-1099.4, 225.4), (-1073.6, 230.2), (-1079.4, 252.8)]
    for w in edges(Q): s.curtain(w, g + 17.2, g + 28.4, 3.7, 2.7, "coal", mull=("granit", 1.2, .3), ledge=("granit", 1.3, .3), sill=0); s.rail("granit", w, 0, w.w, g + 28., g + 30.6, -1., .35)
    z = g + 30.1; q = np.array(Q); s.add("g:smoke", *[(*p, z) for p in q])
    for k in np.linspace(0, 1, 13): s.beam("white", (*(q[0] + (q[1] - q[0]) * k), z + .1), (*(q[3] + (q[2] - q[3]) * k), z + .1), .16); s.beam("white", (*(q[0] + (q[3] - q[0]) * k), z + .1), (*(q[1] + (q[2] - q[1]) * k), z + .1), .16)
    c = np.array([-1073.8, 229.4]); ang = np.radians(np.linspace(190, 283, 16)); ring = lambda r, h: np.array([[c[0] + r * math.cos(k), c[1] + r * math.sin(k), g + h] for k in ang]); pr = [(1., 27.), (9., 25.4), (15., 22.4), (19.5, 17.4)]
    for (r0, h0), (r1, h1) in zip(pr, pr[1:]):
        p, q_ = ring(r0, h0), ring(r1, h1); s.add("g:smoke", q_[:-1], q_[1:], p[1:], p[:-1]); s.beam("alu", p, q_, .2)
        for f in (.33, .66, 1.): m = p + (q_ - p) * f; s.beam("alu", m[:-1], m[1:], .14)
    for x, y in ((-1072.6, 225.4), (-1073.8, 218.4)): s.drum("alu", x, y, .7, 170, 190, 10, r1=.45); s.drum("white", x, y, .4, 190, 206, 10, r1=.1); s.drum("beacon", x, y, .35, 205.8, 206.4, 8)
    s.beam("bluebar", (*West.at(np.array([28.]), 0., .5)[0, :2], g + 125), (*West.at(np.array([28.]), 0., .5)[0, :2], g + 170), .9); s.sign("UNIQA", W2, W2.w * .3, 171, 4., -1.9, (.75, .8, .84)); return s


def central():
    """Central Point (Marszalkowska / Swietokrzyska): dark glass prism whose white cross fins crowd together towards the ground, pale louvred base, a taller blind podium in the north."""
    s = Tower("Central Point", 91); s.lite = True; g = -3.2; top = g + 93; T_ = [(624.2, 257.7), (655., 270.), (643., 300.6), (612.4, 288.2)]; fins = [70., 55., 45., 37.5, 31.5, 27., 23.7, 21.2, 19.2, 17.6]
    for k, w in enumerate(edges(T_)):
        s.curtain(w, g + 16.4, top - .6, 3.65, 1.36, "coal", mull=("alu", .06, .2), ledge=("graph", .22, .05), sill=0, strong=2, heavy=("white", .08, .34), blind=.12, lit=.25, vary=.1)
        for h in fins: s.rail("white", w, 0, w.w, g + h, g + h + .24, 0, .62)
        s.rail("alu", w, 0, w.w, top - .8, top + .7, -.45, .4); s.rail("graph", w, 0, w.w, top - 4.4, top - .8, 0, .16)
        if k in (0, 3):                                                          # pale louvres above the entrance floor, street and garden side
            s.rail("steel", w, 0, w.w, g + 4.8, g + 16.6, -.4, 0); [s.rail("white", w, 0, w.w, z, z + .2, 0, .34) for z in np.arange(g + 5., g + 16.5, .58)]; s.post("alu", w, np.arange(0, w.w + .1, w.w / 12), g + 4.8, g + 16.6, .1, 0, .4)
            s.curtain(w, g, g + 4.8, 4.8, 2.7, "coal", mull=("graph", .1, .1), ledge=("graph", .2, .1), sill=0); s.post("steel", w, np.arange(.6, w.w, 6.), g, g + 5., .8, -.2, .3)
            if k == 0: u = w.w * .42, w.w - .6; s.pane("pane", w, u[0], u[1], g + 1, g + 1, g + 8.4, g + 8.4, .4); s.post("alu", w, np.linspace(*u, 9), g, g + 8.4, .12, .4, .5); s.rail("alu", w, *u, g + 8.4, g + 8.8, 0, .7)
    s.cap("darkdeck", T_, top - 1.6); d = np.array([.929, .371]); e = np.array([-d[1], d[0]]); o = np.array(T_[0]); at = lambda a, b: o + d * a + e * b; yaw = math.atan2(d[1], d[0]); B_ = lambda key, a, b, z0, z1, lx, ly: s.box(key, *at(a, b), top + z0, top + z1, lx, ly, yaw)
    B_("plant", 14.5, 17., -1.6, 2.4, 8., 21.); B_("alu", 24., 18., -1.6, 1.6, 5., 17.); B_("alu", 5.5, 17., -1.6, 1., 4., 22.); [B_("alu", 24. + a, 8 + 5 * b, 1.6, 2.6, 1.4, 3.) for a in (-1, 1) for b in range(4)]; [B_("graph", 9 + 1.6 * a, 2.6, -1.4, .2, 1.3, 2.2) for a in range(12)]
    N_ = [(643.6, 300.8), (641.2, 305.), (614., 293.6), (615.2, 289.4)]; O_ = [(655., 269.4), (659., 270.6), (645.6, 305.8), (641.2, 305.), (643., 300.4)]
    for w in edges(N_): s.rail("steel", w, 0, w.w, g, g + 27, -.3, .05); w.w > 6 and [s.rail("graph", w, 0, w.w, z, z + .06, 0, .09) for z in np.arange(g + 3, g + 27, 1.2)]; w.w > 6 and s.post("graph", w, np.arange(2.4, w.w, 2.4), g, g + 27, .05, 0, .09); s.rail("alu", w, 0, w.w, g + 26.7, g + 27.5, -.3, .15)
    s.cap("gravel", N_, g + 26.8)
    for w in edges(O_):
        if w.w < 6: s.rail("steel", w, 0, w.w, g, g + 16.6, -.3, .05); continue
        s.rail("steel", w, 0, w.w, g + 5., g + 16.8, -.4, 0); [s.rail("alu", w, 0, w.w, z, z + .2, 0, .3) for z in np.arange(g + 5.2, g + 16.6, .58)]; s.curtain(w, g, g + 5., 5., 2.7, "coal", mull=("graph", .1, .1), ledge=("graph", .2, .1), sill=0); s.post("steel", w, np.arange(.6, w.w, 6.), g, g + 5.2, .8, -.2, .3)
    s.cap("gravel", O_, g + 16.4); P = [(655.6, 271.4), (657.4, 271.8), (645., 304.), (643.6, 302.)]; s.cap("turf", P, g + 16.6); return s


# ------------------------------------------------------------------ Kubicki Arcades
def arkady():
    s = Tower("Kubicki Arcades", 86); a, b = np.array([1136., 1823.]), np.array([1213., 1646.]); u = (b - a) / np.hypot(*(b - a)); n = np.array([-u[1], u[0]]); W = np.hypot(*(b - a)); g, top = -29.4, -21.2; P = lambda x, d: a + u * x + n * d; w = Wall([b, a]) if np.dot(Wall([a, b]).N[0], n) < 0 else Wall([a, b]); flip = np.allclose(w.P[0], b); X = lambda x: W - x if flip else x
    C_ = [16, 37, 58, 136, 157, 178]; mid = 97.; t = np.linspace(math.pi, 0, 17); half, spring = 5.2, 1.6; f = lambda x, z, d=0.: w.at(X(np.asarray(x, float)), np.asarray(z, float), d)
    def face(key, x0, x1, z0, z1, d=0.): p = [f(x0, z0, d), f(x1, z0, d), f(x1, z1, d), f(x0, z1, d)]; s.add(key, *(p[::-1] if flip else p))
    def opening(c, half, spring, x0, x1, key, d=0., top=top, deep=9.):
        """Wall between x0 and x1 with one arch at c: reveal, white archivolt, dark hall behind."""
        z0 = g - .6; face(key, x0, c - half, z0, top, d); face(key, c + half, x1, z0, top, d); ax, az = c + half * np.cos(t), g + spring + half * .93 * np.sin(t)
        for i in range(16):
            q = [f(ax[i], az[i], d), f(ax[i + 1], az[i + 1], d), f(ax[i + 1], top, d), f(ax[i], top, d)]; s.add(key, *(q[::-1] if flip else q)); s.add("kubstone", f(ax[i], az[i], d), f(ax[i], az[i], d - deep), f(ax[i + 1], az[i + 1], d - deep), f(ax[i + 1], az[i + 1], d))
            k = 1 + .55 / half; o = [(c + half * m * math.cos(t[j]), g + spring + half * .93 * m * math.sin(t[j])) for m, j in ((1, i), (1, i + 1), (k, i + 1), (k, i))]; q = [f(x, z, d + .16) for x, z in o]; s.add("kubstone", *(q[::-1] if flip else q))
        for e in (-1, 1): x = c + e * half; s.add("kubstone", f(x, z0, d), f(x, g + spring, d), f(x, g + spring, d - deep), f(x, z0, d - deep)); s.box("kubstone", *f(x + e * .28, 0, d + .02)[:2], z0, g + spring, .55, .35, math.atan2(u[1], u[0]))
        face("dark", c - half - .1, c + half + .1, z0, g + spring + half, d - deep); s.box("path", *f(c, 0, d + 4.4)[:2], g - .5, g + .13, half * 2, 8.4, math.atan2(u[1], u[0]))
    cuts = [0, 26.5, 47.5, 76, 118, 146.5, 167.5, W]
    for k, c in enumerate(C_): i = k if k < 3 else k + 1; opening(c, half, spring, cuts[i], cuts[i + 1], "kubred")
    for c in (26.5, 47.5, 146.5, 167.5, 70., 124.):                                # oval windows between the arches
        o = lambda r: [f(c + r * .95 * math.cos(v), g + 5.2 + r * .72 * math.sin(v), .14) for v in np.linspace(0, 2 * math.pi, 21)]; A, B_ = o(1.), o(1.35); [s.add("kubstone", A[i], A[i + 1], B_[i + 1], B_[i]) for i in range(20)]; m = f(c, g + 5.2, .1); [s.add("pane", A[i], A[i + 1], m, m) for i in range(20)]
    # white middle part: its own portal, two flights of stairs down along the wall
    opening(mid, 5.6, 1.8, 76, 118, "kubstone", 3.2, top, 12.); face("kubstone", 76, 118, top - .4, top + .02, 3.2)
    for e in (-1, 1):
        for k in range(16):                                                      # treads from the platform down to the side
            x0, x1 = mid + e * (9.5 + k * 1.0), mid + e * (10.5 + k * 1.0); z = top - (k + 1) * .5; s.box("kubstone", *f((x0 + x1) / 2, 0, 5.)[:2], g - .5, z, 1.02, 3.4, math.atan2(u[1], u[0]))
        lo, hi_ = f(mid + e * 26, g + 1.1, 6.6), f(mid + e * 9.5, top + 1.1, 6.6); s.beam("graph", hi_, lo, .1); [s.beam("graph", hi_ + (lo - hi_) * k, hi_ + (lo - hi_) * k - (0, 0, 1.1), .05) for k in np.linspace(0, 1, 18)]
    s.box("kubstone", *f(mid, 0, 1.6)[:2], top - .6, top + .02, 42, 3.4, math.atan2(u[1], u[0])); s.box("kubstone", *f(mid, 0, 5.)[:2], top - .7, top, 19, 3.4, math.atan2(u[1], u[0])); [s.box("kubstone", *f(mid + e * 7.8, 0, 5.)[:2], g - .5, top - .7, 3.4, 3.4, math.atan2(u[1], u[0])) for e in (-1, 1)]
    for x0, x1, d in ((0, 76, .1), (118, W, .1), (76, 87.5, 3.3), (106.5, 118, 3.3), (87.5, 106.5, 6.6)):      # cornice and railing
        p, q = f(x0, top, d), f(x1, top, d); s.beam("kubstone", p - (0, 0, .15), q - (0, 0, .15), .8, .5); s.beam("graph", p + (0, 0, 1.15), q + (0, 0, 1.15), .07); k = np.linspace(0, 1, max(2, int((x1 - x0) / .9)))[:, None]; m = p + (q - p) * k; s.beam("graph", m, m + (0, 0, 1.15), .04)
    for x in (0, W):                                                             # short ends
        e0, e1 = P(x, 0), P(x, -21); s.add("kubred", (*e0, g - 1), (*e1, g - 1), (*e1, top), (*e0, top)); s.add("kubred", (*e1, g - 1), (*e0, g - 1), (*e0, top), (*e1, top))
    # garden on the roof: promenade, lawns with clipped edges, flower ribbon, fountain
    R = lambda x0, x1, d0, d1: [tuple(P(*q)) for q in ((x0, d0), (x1, d0), (x1, d1), (x0, d1))]; s.cap("path", R(0, W, 0, -23), top + .02); s.cap("slabs", R(0, W, 0, -4.4), top + .05)
    for x0, x1 in ((3, 15), (18, 37), (40, 60), (63, 85), (109, 131), (134, 154), (157, 176), (179, 191)):
        c = 1.6; s.cap("turf", [tuple(P(*q)) for q in ((x0 + c, -6.6), (x1 - c, -6.6), (x1, -6.6 - c), (x1, -16 + c), (x1 - c, -16), (x0 + c, -16), (x0, -16 + c), (x0, -6.6 - c))], top + .10); s.cap("bloom" if int(x0) % 2 else "bloom2", R(x0 + 1, x1 - 1, -18.2, -19.4), top + .12); s.cap("bloom", R(x0, x1, -5.0, -5.6), top + .11)
        for x in (x0 + 2, x1 - 2): s.box("white", *P(x, -4.1), top, top + .5, 1.6, .5, math.atan2(u[1], u[0]))
    s.cap("slabs", R(88, 106, -4, -23), top + .07); c = P(mid, -10); s.drum("kubstone", *c, 2.6, top, top + .7, 28); s.drum("statue", *c, .5, top, top + 1.5, 12, r1=.3); s.drum("statue", *c, 1.3, top + 1.5, top + 1.8, 20, r1=1.6); s.drum("pane", *c, 2.3, top + .7, top + .72, 28); return s


# ------------------------------------------------------------------ Plac Bankowy
def ratusz():
    """City Hall (former Government Commission palace), Minister's palace and Bank Polski with the domed exchange: arcades, porticoes and dome the map outline leaves out."""
    s = Tower("Plac Bankowy palaces", 87); g = -2.3; st = "palestone"
    rows = [(1.1, 1.25, 2., 0), (5.3, 1.35, 2.5, 1), (9.6, 1.25, 1.9, 0), (13.4, 1.1, 1.6, 0)]
    import city_shape as H
    X = lambda px, py: (100 + px / 6.4, 1190 - py / 6.4)                          # places read on the 0.5 m LiDAR sheet (6.4 pixels a metre)
    rows += [(17., 1., 1.3, 0)]
    def block(P, z, cap="felt", rim=.45, z0=None):                               # flat roof with a parapet
        P = [np.array(p, float) for p in P]; P = P if sum(np.cross(p, q) for p, q in zip(P, P[1:] + P[:1])) > 0 else P[::-1]
        for w in edges(P): windows(s, w, g if z0 is None else z0, z, rows if z0 is None else [(.9, 1.2, 1.6, 0)]); s.rail(st, w, 0, w.w, z - .35, z + rim, -.35, .12); s.rail("patina", w, 0, w.w, z + rim, z + rim + .07, -.42, .2)
        s.cap(cap, P, z)
    def wing(a, b, half, eave, ridge, ends=(1, 1)):                              # pitched copper roof on a straight wing; ends: 1 hipped, 0 runs into the next wing
        a, b = np.array(a, float), np.array(b, float); l = np.hypot(*(b - a)); u = (b - a) / l; n = np.array([-u[1], u[0]]) * half; P = [a - n, b - n, b + n, a + n]; m = (a + b) / 2; z0 = max(g, float(H.height(np.array([m[0]]), np.array([m[1]]))[0]) - .3)
        for w in edges(P): windows(s, w, z0, eave, rows); s.rail(st, w, 0, w.w, eave - .5, eave, -.1, .45)
        v = n * (1 + .5 / half); e = u * .5; q = [np.array([*p, eave]) for p in (a - v - e, b - v + e, b + v + e, a + v - e)]; r0, r1 = np.array([*(a + u * half * .9 * ends[0]), ridge]), np.array([*(b - u * half * .9 * ends[1]), ridge]); s.add("patina", q[0], q[1], r1, r0); s.add("patina", q[2], q[3], r0, r1); s.add("patina", q[1], q[2], r1, r1); s.add("patina", q[3], q[0], r0, r0)
        for t in np.arange(1.2, l, 1.8):                                         # standing seams of the sheets
            for o in (-1, 1): i0 = min(max(t, half * .9 * ends[0]), l - half * .9 * ends[1]); s.beam("seam", (*(a + u * t + v * o), eave + .04), (*(a + u * i0), ridge + .04), .1)
        for t in np.arange(4, l - 3, 9.):                                        # chimneys and roof lights beside the ridge
            for o in (-.32, .42): c = a + u * (t + s.rng.uniform(-1.5, 1.5)) + n * o; z = ridge - (ridge - eave) * abs(o); (s.box("oldplaster", *c, z - .5, z + 1.1, .9, .6, math.atan2(u[1], u[0])) if s.rng.random() < .45 else s.box("white", *c, z - .3, z + .25, 1., .7, math.atan2(u[1], u[0])))
    # Government Commission palace: main wing, side wings, low wings to the street
    wing(X(112, 345), X(277, 712), 9.6, 15.3, 20.2); wing(X(262, 698), X(545, 570), 7.4, 15.3, 18.3, (0, 1)); wing(X(75, 325), X(335, 208), 8., 15.3, 18., (1, 0)); wing(X(320, 165), X(500, 82), 4.9, 13.8, 15.8, (0, 0)); wing(X(335, 212), X(505, 135), 3.6, 10., 11.4, (0, 0)); wing(X(452, 70), X(548, 232), 5.4, 10.4, 12.1); block([X(215, 425), X(228, 420), X(292, 545), X(262, 560)], 15.6, "patina", .1)
    # long office slab of the 1950s rebuilding, cross block, terraces
    low = [X(527, 562), X(612, 536), X(888, 988), X(818, 1033), X(772, 958), X(600, 668), X(555, 606)]; high = [X(612, 536), X(663, 508), X(940, 960), X(888, 989)]; block(low, 15.6); block(high, 19.1); block([X(765, 675), X(822, 650), X(886, 758), X(830, 790)], 19.6)
    block([X(672, 520), X(742, 487), X(782, 550), X(715, 585)], 11.2, "path"); block([X(900, 878), X(962, 838), X(997, 900), X(935, 945)], 11.3, "path"); wing(X(530, 548), X(690, 478), 3.4, 9.9, 11.2, (0, 0)); block([X(395, 690), X(470, 655), X(490, 700), X(420, 740)], 9.6, "path")
    for (x0, y0), (x1, y1), z, k in ((X(585, 590), X(835, 990), 15.6, 15), (X(640, 540), X(905, 955), 19.1, 14)):
        for i, (x, y) in enumerate(between((x0, y0), (x1, y1), k, .02)): a_ = math.atan2(y1 - y0, x1 - x0); o = (1.7 if i % 2 else -1.7); s.box("white", x - math.sin(a_) * o, y + math.cos(a_) * o, z, z + .5, 1.5, 1.1, a_)
    # Bank Polski round its two courts
    wing((112., 972.5), (195.5, 1025.), 8., 19.1, 22.7); wing((187.3, 1022.), (211., 979.), 7.6, 19.1, 22.7); wing((104., 995.), (136., 937.), 7.8, 19., 22.6); wing((148.4, 990.), (177., 953.), 7.2, 19., 21.7, (0, 0)); wing((128., 926.), (227., 979.5), 7.6, 15.8, 19.)
    def box(P, z1, wall, cap=st): [wall(w) for w in edges(P)]; s.cap(cap, P, z1)
    # street front from north to south: low arcade, loggia, low arcade, loggia, all in one line
    F = lambda y: np.array([222. + (1104. - y) * .6157, y]); inn = np.array([-.852, -.524])
    for y0, y1, top, two in ((1104., 1091.4, 6., 0), (1091.4, 1072., 12.2, 1), (1072., 1059., 6.1, 0), (1059., 1049., 11.4, 1)):
        a, c = F(y0), F(y1); P = [c, a, a + inn * 5.6, c + inn * 5.6]; P = P if np.cross(np.array(P[1]) - P[0], np.array(P[2]) - P[1]) > 0 else P[::-1]
        for w in edges(P):
            if w.w > 7 or two: arcade(s, w, g, g + 6.4, 3.05, 3.3, 1.05); two and arcade(s, w, g + 6.4, top - 1., 3.05, 2.6, 1.0, deep=1.6)
            else: s.rail(st, w, 0, w.w, g - 1, top, -.3, 0)
            balustrade(s, w, top - .6 if two else g + 6.4, st)
        s.cap("path", P, top - .55 if two else g + 6.45)
    # giant columns on the street wings of the palace
    def pavilion(P, z1, ncol):
        w = edges(P)
        for i, v in enumerate(w):
            n = max(2, round(v.w / 3.)); p = v.at(np.linspace(.7, v.w - .7, n), 0., -.7)[:, :2]; columns(s, p, g, z1 - 1.3, .48); s.rail(st, v, 0, v.w, z1 - 1.3, z1, -1.6, 0.); s.rail(st, v, 0, v.w, z1 - .3, z1 + .1, -.4, .5)
        s.cap("patina", P, z1); c = np.mean(P, 0); s.drum("statue", *c, .9, z1, z1 + 1.1, 8); s.box("statue", *c, z1 + 1., z1 + 3., 1.2, 4., .9)
    pavilion([(195., 1131.), (222., 1104.), (223., 1105.), (206., 1135.5)][:0] or [(204.5, 1127.5), (214.8, 1108.9), (219.9, 1108.), (206., 1135.5), (195.2, 1130.6), (197.6, 1126.4)], 10.9, 7); pavilion([(182., 1151.2), (191.8, 1157.2), (181.4, 1176.4), (178., 1174.), (184.6, 1161.), (179.8, 1156.2)], 10.8, 6)
    # main portico: arcaded terrace, six columns, pediment
    a, c = np.array([150., 1108.6]), np.array([140.8, 1126.4]); u = (c - a) / np.hypot(*(c - a)); n = np.array([u[1], -u[0]]); l = np.hypot(*(c - a)); P = [tuple(a), tuple(c), tuple(c - n * 8), tuple(a - n * 8)]; z1 = g + 5.
    for w in edges(P): arcade(s, w, g, z1, 3.1, 2.7, .95); balustrade(s, w, z1, st)
    s.cap("path", P, z1 + .02); columns(s, between(a - n * .9, c - n * .9, 6, .045), z1, 13.4, .55, "white"); columns(s, [tuple(p - n * 3.6) for p in (a + u * .9 - n * .9, c - u * .9 - n * .9)], z1, 13.4, .55, "white")
    for w in edges(P): s.rail(st, w, 0, w.w, 13.4, 15.2, -1.5, 0); s.rail(st, w, 0, w.w, 15., 15.4, -.4, .6)
    m = (a + c) / 2; pk = lambda p, z: (*p, z); r0, r1 = m + n * .5, m - n * 14; s.add(st, pk(a, 15.3), pk(c, 15.3), pk(m, 18.3), pk(m, 18.3)); s.add(st, pk(c, 15.3), pk(a, 15.3), pk(m, 18.3), pk(m, 18.3))
    for e, o in ((a - u * .6, 1), (c + u * .6, -1)): q = [pk(e + n * .5, 15.3), pk(r0, 18.6), pk(r1, 18.6), pk(e - n * 8.5, 15.3)]; s.add("patina", *q); s.add("patina", *q[::-1]); s.beam(st, pk(e + n * .5, 15.35), pk(r0, 18.65), .35, .4)
    s.beam("alu", (*m, 18.6), (*m, 22.6), .1); s.add("red", (*m, 21.3), (*(m + u * 1.8), 21.3), (*(m + u * 1.8), 22.4), (*m, 22.4))
    for a_, c_, z1 in (((170.4, 1104.4), (180.6, 1110.2), 10.4), ((165.5, 1075.), (175.8, 1081.6), 9.6)):      # two smaller porticoes, court and garden
        a, c = np.array(a_), np.array(c_); u = (c - a) / np.hypot(*(c - a)); n = np.array([-u[1], u[0]]) if a_[1] > 1090 else np.array([u[1], -u[0]]); columns(s, between(a, c, 4, .05), g, z1 - 1.2, .45, "white"); P = [a + n * .8, c + n * .8, c - n * 4.6, a - n * 4.6]; P = P if np.cross(P[1] - P[0], P[2] - P[1]) > 0 else P[::-1]
        for w in edges(P): s.rail(st, w, 0, w.w, z1 - 1.2, z1, -1.2, 0); s.rail(st, w, 0, w.w, z1 - .2, z1 + .15, -.3, .4)
        s.cap("patina" if a_[1] > 1090 else "path", P, z1); s.cap(st, P[::-1], z1 - 1.2)
    # former stock exchange: two storeys of arches round the corner, dome
    A = L["curve"]([(250.6, 1058.6), (257.5, 1047.), (264.5, 1035.4), (271.4, 1024.), (274.6, 1017.6), (276., 1010.6), (274.4, 1003.4), (269.6, 997.8), (262., 992.8), (252.4, 987.2), (241.8, 980.8), (225.4, 970.6)], 4)[::-1]; w = Wall(A); arcade(s, w, g, g + 7.6, 3.7, 4.1, 1.35, "palestone", 3.2); arcade(s, w, g + 7.6, 12.4, 3.7, 3.4, 1.25, "oldplaster", 1.); s.rail(st, w, w.S[:-1], w.S[1:], 12.2, 12.9, -.5, .55)
    q0 = w.at(w.S, 12.9, .4); c = np.array([256.35, 1012.]); t = np.linspace(0, 1, len(q0)); f = lambda P: np.stack([np.interp(t, np.linspace(0, 1, len(P)), k) for k in np.array(P, float).T], 1)
    ridge = f([(221.9, 979.8, 15.6), (239., 993.9, 15.1), (249., 1001., 14.8), (247., 1012., 14.6), (253., 1024., 15.1), (246.9, 1039.2, 15.7)]); west = f([(217.2, 985.3, 12.8), (230.5, 993., 12.8), (231., 996.3, 12.8), (240.6, 1007.2, 12.8), (239.5, 1013.4, 12.8), (243.4, 1022.8, 12.8), (239.1, 1035.3, 12.8)])
    for a, d in ((q0, ridge), (ridge, west)): s.add("patina", a[:-1], a[1:], d[1:], d[:-1])
    W = Wall(west[::-1, :2]); s.rail("oldplaster", W, W.S[:-1], W.S[1:], g - 1, 12.8, -.2, 0); s.add("palestone", *[np.array([*p, z]) for p, z in ((q0[-1][:2], g), (west[-1][:2], g), (west[-1][:2], 13.), (q0[-1][:2], 13.))])
    s.drum("oldplaster", *c, 13., 12.6, 17.6, 60); s.drum(st, *c, 13.45, 17.2, 17.9, 60)
    for k in range(12): t = k * math.pi / 6; p = c + 13.05 * np.array([math.cos(t), math.sin(t)]); s.box("pane", *p, 14.2, 16., .12, 2.4, t)
    pr = [(13.3, 17.9), (12.4, 19.2), (11., 20.15), (10., 20.9), (8., 22.2), (6., 23.1), (4., 23.75), (2., 24.3), (1.3, 24.5)]; t = np.linspace(0, 2 * math.pi, 61)
    for (r0, z0), (r1, z1) in zip(pr[:-1], pr[1:]): p, q = [np.c_[c[0] + r * np.cos(t), c[1] + r * np.sin(t), np.full(61, z)] for r, z in ((r0, z0), (r1, z1))]; s.add("patina", p[:-1], p[1:], q[1:], q[:-1], np.c_[np.repeat(s.rng.uniform(.88, 1.08, (60, 1)), 3, 1), np.ones(60)])
    for k in range(0, 60, 2):
        for (r0, z0), (r1, z1) in zip(pr[:-1], pr[1:]): s.beam("patina", (c[0] + r0 * math.cos(t[k]), c[1] + r0 * math.sin(t[k]), z0 + .05), (c[0] + r1 * math.cos(t[k]), c[1] + r1 * math.sin(t[k]), z1 + .05), .12)
    s.drum("alu", *c, 1.6, 24.3, 25.1, 16, r1=.5); return s


def square():
    """The Slowacki monument; beds, trees and benches of the square come from city_squares.py."""
    import city_shape as H
    s = Tower("Plac Bankowy square", 88); h = lambda p: float(H.height(*[np.array([v]) for v in p])[0])
    c = np.array([256.8, 1096.6]); z = h(c); a = math.radians(29.)
    for k, (l, dz) in enumerate(((11.5, .35), (9.4, .75), (7.4, 1.15), (5.2, 1.55))): s.box("basalt", *c, z - .5, z + dz, l, l * .92, a)
    s.box("basalt", *c, z + 1.5, z + 4.6, 2.5, 2.5, a); s.box("basalt", *c, z + 4.6, z + 4.9, 2.9, 2.9, a)      # monument: plinth, then a cloaked standing figure
    for r0, r1, z0, z1 in ((.95, .8, 4.9, 6.2), (.8, .72, 6.2, 7.6), (.72, .85, 7.6, 8.4), (.85, .3, 8.4, 8.9)): s.drum("statue", *c, r0, z + z0, z + z1, 12, r1=r1)
    s.drum("statue", *c, .3, z + 8.85, z + 9.15, 10, r1=.36); s.drum("statue", *c, .36, z + 9.15, z + 9.5, 10, r1=.15); s.beam("statue", (*(c + (.6, .3)), z + 8.2), (*(c + (1.3, .1)), z + 7.5), .3); return s


_m = (C.ROOT / "scripts/city_landmarks_b.py").read_text(encoding="utf8"); exec("def generation" + _m.split("def generation")[1].split("\ndef ")[0], L)      # corrected facade: replaces the tower stored in the .blend
BUILD = (L["generation"], pzo, slab, ilmet, gus, focus, north_gate, wtt, central, arkady, ratusz, square)


def build():
    L["MATS"].update({k[5:]: bpy.data.materials[k] for k in [m.name for m in bpy.data.materials] if k.startswith("LM | ") and "." not in k[-4:]}); [f().finish() for f in BUILD]
