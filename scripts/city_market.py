"""Houses of the Old Town Market Square, Castle Square and the start of Krakowskie Przedmiescie, the mermaid and St Anne's church, built in memory (Blender; used by city_aerials.py --real2).

Each house is composed by hand from the 2022 obliques (city_market_data.sheet): colour, eave, window rows, gates, gables, attics, dormers. Footprints from BDOT, ridges and all of St Anne's masses from LiDAR. Heights about +-0.7 m; wall paintings and fine ornament left out; backs are plain. Colours on the two shaded sides (SE, SW) are estimates.
"""
import json
import math
import bpy
import numpy as np
import city_build as C
import city_oldtown as T
from city_palace_top import Facade, Top
from city_special import finish
LIFT = {"NW": .7, "NE": 1.3, "SE": 1.6, "SW": 1.6, "KP": 0., "SQ": 0.}                             # photo height -> height above the pavement
# fid: colour (photo RGB), frame w(hite) or d(ark), eave, rows (centre height, windows, window height), ground floor (A arch, D door, W window, S shop, . wall), dormers, extras
H = {
 92156: ((98, 110, 128), "w", 14., ((12.6, 3, 1.5), (9.1, 3, 1.6), (5.6, 3, 1.6)), "W.A", 0, "gable"), 117995: ((212, 206, 188), "d", 14.7, ((13., 3, 1.9), (9.3, 3, 2.2), (5.4, 3, 2.3)), "A.A", 2, ""),
 66860: ((165, 180, 203), "d", 15.2, ((13.1, 4, 1.7), (9.5, 4, 1.8), (5.6, 4, 1.9)), "ADA", 2, "copper"), 66859: ((200, 185, 132), "d", 16.5, ((15., 3, 1.6), (11.6, 3, 1.6), (8.4, 3, 1.6), (5.2, 3, 1.6)), "A.S", 0, ""),
 10357: ((172, 146, 141), "d", 17.2, ((9., 4, 1.6), (5.5, 4, 1.8)), "WDA", 0, "lunette"), 136432: ((126, 136, 115), "d", 17.6, ((15., 5, 1.7), (11., 5, 1.7), (6.7, 5, 1.8)), "S.DA", 0, "attic"),
 125171: ((198, 136, 114), "w", 17.6, ((15.3, 3, 1.8), (10.5, 3, 2.2), (6.1, 3, 2.2)), "SDA", 3, ""), 23159: ((205, 210, 208), "d", 17.6, ((16.6, 3, 1.4), (12.2, 4, 1.7), (7.3, 4, 1.8)), "AWA", 0, "attic ledge"),
 66862: ((208, 188, 138), "w", 16.2, ((14.2, 3, 1.7), (10.8, 3, 1.7), (7., 3, 1.8)), "W.A", 2, "copper"), 137155: ((210, 148, 112), "d", 16., ((14., 3, 1.6), (10.3, 3, 1.9), (6.2, 3, 1.9)), "A.A", 3, ""),
 84008: ((220, 210, 170), "w", 14.9, ((13.4, 4, 1.6), (10.2, 4, 1.8), (6.2, 4, 1.8)), "A..A", 0, "pediment"), 16725: ((205, 170, 124), "w", 13.9, ((12.2, 3, 1.5), (8.9, 3, 1.5), (4.8, 3, 1.7)), "SA", 2, ""),
 81390: ((192, 163, 143), "w", 14.7, ((12.8, 2, 1.7), (9.2, 2, 1.8), (5., 2, 2.)), "S.A", 2, ""), 83942: ((214, 170, 114), "w", 13.9, ((12., 3, 1.6), (8.5, 3, 1.7), (4.8, 3, 1.9)), "WDA", 3, "canopy"),
 83941: ((218, 226, 218), "w", 15.4, ((13.4, 3, 1.9), (9.4, 3, 2.), (5.4, 3, 2.1)), "SDS", 1, "awning balcony"), 12597: ((218, 188, 114), "w", 14.4, ((12.6, 3, 1.3), (9.1, 3, 1.7), (5.6, 3, 1.9)), "DWA", 2, ""),
 130618: ((140, 164, 203), "w", 15.8, ((14.7, 2, .9), (11.9, 2, 1.7), (8.6, 2, 1.8), (5., 2, 1.9)), "S.A", 0, "copper"), 107605: ((172, 162, 148), "w", 16., ((14.8, 2, 1.2), (11.9, 2, 1.7), (8.6, 2, 1.8), (5., 2, 1.9)), "W.A", 2, "copper"),
 31752: ((204, 188, 124), "d", 14.6, ((12.4, 3, 1.8), (8.6, 3, 1.9), (4.9, 3, 1.9)), "WAW", 2, ""),
 79053: ((205, 168, 128), "w", 17.1, ((15.8, 3, 1.), (13.1, 3, 1.8), (9.6, 3, 1.9), (5.6, 3, 2.)), "A.A", 1, ""), 122476: ((206, 190, 156), "d", 13.5, ((11.6, 3, 1.9), (8.6, 3, 2.), (4.9, 3, 2.1)), "A.A", 0, ""),
 62024: ((170, 164, 148), "w", 13.7, ((11.2, 3, 1.7), (8.2, 3, 1.9), (4.7, 3, 2.)), "WDA", 3, "metal"), 40904: ((180, 160, 114), "w", 13.2, ((11.5, 3, 1.7), (8.3, 3, 1.8), (4.8, 3, 1.8)), "A.A", 2, "metal"),
 40903: ((190, 168, 158), "w", 13.6, ((11.9, 3, 1.7), (8.9, 3, 1.8), (5.1, 3, 2.)), "S.A", 2, ""), 62023: ((180, 170, 172), "w", 14.6, ((13.4, 3, 1.4), (10.2, 3, 2.), (7., 3, 2.)), "SDS", 1, ""),
 160505: ((208, 174, 108), "d", 13.2, ((9.6, 2, 1.8), (6., 2, 1.8)), "D.S", 0, "gable"),
 85885: ((158, 66, 50), "w", 13.1, ((10.8, 3, 1.7), (7.4, 3, 1.7), (4., 3, 1.7)), "D.A", 1, ""), 131736: ((200, 170, 124), "w", 13.1, ((11.8, 3, 1.7), (8.8, 3, 1.8), (5.2, 3, 2.1)), "ASS", 3, "metal"),
 140487: ((180, 110, 80), "w", 13.4, ((12.2, 3, 1.3), (9.2, 3, 2.), (5.2, 3, 2.)), "SAS", 3, "metal balcony"), 110999: ((158, 137, 112), "w", 13., ((11.5, 3, 1.5), (8.5, 3, 1.6), (5.2, 3, 1.6)), "A.S", 3, "metal"),
 63953: ((192, 162, 136), "w", 13.1, ((11.6, 3, 1.5), (8.5, 3, 1.8), (5., 3, 1.9)), "ASA", 3, "metal"), 40700: ((186, 121, 84), "w", 16.5, ((15.2, 3, 1.3), (12.2, 3, 1.7), (8.8, 3, 1.7), (5.2, 3, 1.8)), "DSA", 0, ""),
 133250: ((174, 131, 80), "w", 16., ((14.9, 3, 1.3), (12.6, 3, 1.8), (8.9, 3, 1.9), (5.1, 3, 2.1)), "SAS", 1, ""), 131178: ((206, 172, 92), "w", 13., ((11.7, 3, 1.5), (8.9, 3, 1.8), (5.3, 3, 2.)), "SDS", 3, "awning"),
 "84057": ((165, 85, 95), "d", 16.5, ((14.4, 10, 1.9), (11., 10, 2.), (7.2, 10, 2.4)), "SASASASASA", 0, "slate sides"), "69788": ((178, 112, 75), "w", 14., ((12., 3, 1.4), (8.9, 3, 2.), (5.5, 3, 2.)), "S.DA", 0, ""),
 "77067": ((190, 125, 80), "w", 12.6, ((11.2, 4, 1.2), (8.2, 4, 1.8), (5.3, 4, 1.8)), "AWA", 1, "copper"), "82269": ((195, 112, 72), "w", 10.5, ((9.1, 4, 1.4), (6.7, 4, 1.7), (3.9, 4, 1.7)), "SAS", 4, "metal"),
 "163658a": ((205, 185, 192), "w", 10.6, ((8.6, 2, 1.8), (5.1, 2, 1.9)), "S", 1, ""), "163658b": ((212, 208, 192), "d", 13.1, ((11.4, 5, 1.4), (8.4, 5, 1.8), (4.8, 5, 2.)), "SSAAS", 2, "attic"),
 "35483": ((214, 214, 217), "w", 9.6, ((7.6, 4, 1.7), (4.2, 4, 2.)), "SDS", 2, "awning sides"),
 "69616a": ((150, 165, 110), "w", 10.5, ((8.9, 2, 1.6), (5.6, 2, 1.8)), "S", 1, "copper canopy sides"), "69616b": ((160, 160, 165), "w", 12.5, ((11.2, 2, 1.4), (8.1, 2, 1.7), (5., 2, 1.8)), "DW", 2, ""), "69616c": ((215, 160, 70), "w", 13.6, ((12., 4, 1.5), (8.7, 4, 1.8), (5.4, 4, 1.8)), "DSSS", 1, "awning sides"),
 "160188a": ((200, 202, 198), "w", 16.4, ((15.5, 3, 1.1), (12.2, 3, 1.8), (8.2, 3, 2.)), "DAW", 0, "ledge copper sides"), "160188b": ((205, 165, 105), "w", 15.2, ((14.1, 3, 1.1), (11.1, 3, 1.9), (7.9, 3, 2.)), "WA.", 1, "copper"), "160188c": ((160, 78, 60), "w", 13.8, ((12.5, 5, 1.3), (9.9, 5, 1.6), (6.3, 5, 2.)), "SSSS", 3, "copper awning sides"),
 6223: ((208, 208, 208), "d", 12.1, ((10.3, 3, 1.6), (7.5, 3, 1.7), (4.5, 3, 1.8)), "D.W", 0, ""), 1813: ((214, 212, 206), "d", 12.8, ((10.7, 3, 1.4), (7.9, 3, 1.7), (4.5, 3, 1.9)), "A.S", 0, "copper"),
}


def houses(): return json.loads((C.D / "market.json").read_text())


def clear():
    """Before city_special.apply(): take out the generated versions, whole buildings by number."""
    b = np.load(C.D / "buildings.npz"); ids = np.flatnonzero(np.isin(b["fid"], [h["fid"] for h in houses()] + [32116, 20814, 6872])); st = np.r_[0, np.cumsum(b["rn"])[:-1]]; n = {}
    for name, c, o in (("City | walls", b["wv"].mean(1), b["wb"]), ("City | trim", b["tv"].mean(1), b["tb"]), ("City | detail boxes", b["ex"][:, :3] + b["ex"][:, 5:6] * [0, 0, .5], b["eb"]), ("City | roofs", np.add.reduceat(b["rv"], st) / b["rn"][:, None], b["rb"])):
        p = c[np.isin(o, ids)]; lo, hi = p.min(0) - 1, p.max(0) + 1
        def test(q):
            hit = np.zeros(len(q), bool); i = np.flatnonzero(((q > lo) & (q < hi)).all(1))
            for k in range(0, len(i), 4000): hit[i[k:k + 4000]] = (np.abs(q[i[k:k + 4000], None] - p[None]).max(2) < .06).any(1)
            return hit
        n[name[7:]] = (T.sink(test, (name,), -40.), len(p))
    print("MARKET old parts", n, flush=True)


def window(m, F, x, z, w, h, frame):
    F.block("trim", x - w / 2 - .17, x + w / 2 + .17, z - h / 2 - .12, z + h / 2 + .17, 0, .07); F.panel(frame, x - w / 2, x + w / 2, z - h / 2, z + h / 2, .085); q = .075; F.block("trim", x - w / 2 - .24, x + w / 2 + .24, z - h / 2 - .22, z - h / 2 - .10, 0, .18)
    for s in (-1, 1):
        a, b = sorted((x + s * .035, x + s * (w / 2 - q)))
        for z0, z1 in ((z - h / 2 + q, z + h * .16), (z + h * .16 + .07, z + h / 2 - q)): F.panel("dark", a, b, z0, z1, .10)


def recipe(h): return H.get(h["name"]) or H[h["fid"]]


def house(m, h):
    rgb, fr, eave, rows, floor, nd, ex = recipe(h); g = h["ground"]; up = LIFT[h["side"]]; key = "wall " + h["name"]; frame = "white" if fr == "w" else "brown"; e = g + eave + up
    a, b, n = (np.array(h[k]) for k in ("a", "b", "n")); r = h["ridge"] if h["ridge"] is not None else e + 8.; r = max(min(r, e + 10.5), e + 5.); rd, deep = h["rd"], h["deep"]; metal = "metal" in ex; tile = "slate" if "slate" in ex else "orange" if h["fid"] % 3 == 0 else "tile"; q = (rows[-1][0] + up - rows[-1][2] / 2 - .75) / 4.1; gh = min(1., q)
    zf = lambda v: e + (r - e) * min(v / rd, 1.) if v <= rd else r - (r - e) * .85 * (v - rd) / (deep - rd); lift = lambda p, d=0.: (p[0], p[1], zf(max((np.array(p) - a) @ n, 0)) + d)
    for part in ("front", "back"):
        q = h[part]; m.face(tile, [lift(p, .12) for p in q])
        for p, s in zip(q, q[1:] + q[:1]):
            dp, ds = (np.array(p) - a) @ n, (np.array(s) - a) @ n
            if abs(dp - rd) < .05 and abs(ds - rd) < .05: continue                      # the cut under the ridge
            if "sides" in ex and np.hypot(p[0] - s[0], p[1] - s[1]) > 6 and max(dp, ds) > 3:                # street sides: the same window rows, spacing assumed
                K = Facade(m, tuple(p), tuple(s)); k = int(K.L / 3.2); [window(m, K, K.L / 2 + (i - (k - 1) / 2) * 3.2, g + up + z, 1.05, hh, frame) for z, _, hh in rows for i in range(k)]; K.block("trim", 0, K.L, e - .4, e, 0, .3)
            m.face(key if "sides" in ex or min(dp, ds) < .5 and abs(dp - ds) < .5 else "plaster", [(*p, g - 4), (*s, g - 4), lift(s, .1), lift(p, .1)])
    F = Facade(m, tuple(a), tuple(b)); L = F.L; Z = lambda z: g + z + up
    F.panel(key, 0, L, g - 2, e, .01)
    F.block("copper" if "copper" in ex or metal else "trim", -.05, L + .05, e - .35, e + .12, 0, .5); F.block("trim", 0, L, e - .75, e - .35, 0, .22); F.block("trim", 0, L, g + 4.1 * gh, g + 4.1 * gh + .25, 0, .16); F.block("stone", 0, L, g - 2, g + .7, 0, .08)
    for z, k, hh in rows:
        step = L / (k + .25); w = min(1.25, step * .56); [window(m, F, L / 2 + (i - (k - 1) / 2) * step, Z(z), w, hh, frame) for i in range(k)]
    for (z, _, hh), (z1, _, h1) in zip(rows, rows[1:]):
        if z - z1 > 3.2: F.block("trim", 0, L, Z(z - hh / 2 - .75), Z(z - hh / 2 - .6), 0, .1)
    for i, c in enumerate(floor):                                                       # ground floor
        x = L * (i + .5) / len(floor); w = min(1.9, L / len(floor) - .5)
        if c == "A": T.arch(F, "stone", x, w + .6, g - 1, g + 3.6 * gh, .1); T.arch(F, "dark", x, w, g - 1, g + 3.25 * gh, .14)
        if c == "D": F.block("stone", x - .75, x + .75, g - 1, g + 2.9, 0, .1); F.panel("brown", x - .55, x + .55, g - 1, g + 2.6, .13)
        if c == "W": window(m, F, x, g + 2., min(1.5, w), 1.4, frame)
        if c == "S": F.block("stone", x - w / 2 - .2, x + w / 2 + .2, g - 1, g + 3.2 * gh, 0, .1); F.panel("dark", x - w / 2, x + w / 2, g + .5, g + 2.9 * gh, .13)
    s = (r - e) / rd
    for i in range(nd):                                                                 # shed dormers behind the eave
        x, v, z0 = L * (i + .5) / nd if nd > 1 else L / 2, 1.5, zf(1.5) + .05; D = Facade(m, tuple(a + n * v), tuple(b + n * v)); w = .62; z1 = z0 + 1.55; k = min((z1 - z0) / max(s - .22, .15), rd - v - .3); P = lambda q, dv, z: (*(np.array(D.p(q, 0, 0)[:2]) + n * dv), z)
        m.face("plaster", [P(x - w, 0, z0 - .3), P(x + w, 0, z0 - .3), P(x + w, 0, z1), P(x - w, 0, z1)]); window(m, D, x, z0 + .8, .8, 1.1, frame); m.face("metal", [P(x - w - .12, -.25, z1 + .02), P(x + w + .12, -.25, z1 + .02), P(x + w + .12, k, zf(v + k) + .16), P(x - w - .12, k, zf(v + k) + .16)])
        for q in (-w, w): m.face("metal", [P(x + q, 0, z0 - .3), P(x + q, 0, z1), P(x + q, k, zf(v + k))])
    for q in (.22, .8): c = a + (b - a) * q + n * (rd + (1.4 if q > .5 else -1.2)); z = zf((c - a) @ n); t = (b - a) / L; m.prism("plaster", [tuple(c + t * i * .45 + n * j * .8) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], z - 1, r + 1.1); m.prism("orange", [tuple(c + t * i * .3 + n * j * .6) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], r + 1.1, r + 1.5)
    if "gable" in ex or "pediment" in ex:                                             # cross gable over the front
        w = L / 2 - (.1 if "pediment" in ex else .9); t = 4.6 if "gable" in ex else 3.; c = L / 2; back = min(t / s, rd) + .2; B = lambda x, z, dv: (*(np.array(F.p(x, 0)[:2]) + n * dv), z); m.face(key, [F.p(c - w, e, .05), F.p(c + w, e, .05), F.p(c + w * .55, e + t * .55, .05), F.p(c, e + t, .05), F.p(c - w * .55, e + t * .55, .05)])
        for q in (-1, 1): p = [F.p(c + q * (w + .15), e, .3), F.p(c + q * w * .62, e + t * .56, .3), F.p(c, e + t + .15, .3)]; m.face("copper", [p[0], p[1], B(c + q * w * .62, e + t * .56, t * .56 / s + .3), B(c + q * (w + .15), e, .3)]); m.face("copper", [p[1], p[2], B(c, e + t + .15, back), B(c + q * w * .62, e + t * .56, t * .56 / s + .3)])
        if "gable" in ex: [window(m, F, c + q, e + 1.4, .8, 1.2, frame) for q in (-1., 1.)]
        else: F.block("trim", c - 1.1, c + 1.1, e + .5, e + 1.6, .05, .16)
    if "attic" in ex:                                                                   # parapet with a scrolled crest
        F.block(key, 0, L, e, e + 1.3, -.35, .1); F.block("trim", -.05, L + .05, e + 1.3, e + 1.5, -.4, .25); k = max(5, int(L / 1.1))
        for i in range(k): x = L * (i + .5) / k; hh = 1.2 if i % 2 == 0 else .6; T.arch(F, "trim", x, L / k * .9, e + 1.5, e + 1.5 + hh, .05); m.lathe("trim", F.p(x, 0, -.1)[:2], [(.2, e + 1.4 + hh * .7), (.24, e + 1.5 + hh), (.04, e + 2. + hh)], 6)
    if "ledge" in ex: m.face("orange", [F.p(0, Z(rows[0][0] - 2.2), 1.), F.p(L, Z(rows[0][0] - 2.2), 1.), F.p(L, Z(rows[0][0] - 1.2), .02), F.p(0, Z(rows[0][0] - 1.2), .02)])
    if "lunette" in ex:                                                                 # copper hood over a half-round window
        z = Z(12.2); T.arch(F, "dark", L / 2, L * .7, z, z + 2.3, .08, .55); q = np.linspace(0, math.pi, 9); w = L * .42; f = lambda a_, d: F.p(L / 2 + w * math.cos(a_), z + .9 + 2. * math.sin(a_), d); [m.face("copper", [f(i, 1.2), f(j, 1.2), f(j, 0), f(i, 0)]) for i, j in zip(q, q[1:])]; F.block("copper", 0, L, Z(15.6), Z(15.9), 0, .4)
    if "awning" in ex or "canopy" in ex: w = L / 2 - .1 if "awning" in ex else 1.6; m.face("awning" if h["fid"] == 131178 else "copper", [F.p(L / 2 - w, g + 2.7, 1.7), F.p(L / 2 + w, g + 2.7, 1.7), F.p(L / 2 + w, g + 3.9, .1), F.p(L / 2 - w, g + 3.9, .1)])
    if "balcony" in ex: F.block("stone", L / 2 - 1.3, L / 2 + 1.3, Z(rows[-1][0] - 1.4), Z(rows[-1][0] - 1.2), 0, 1.); [F.block("brown", L / 2 + x - .03, L / 2 + x + .03, Z(rows[-1][0] - 1.2), Z(rows[-1][0] - .2), .93, .98) for x in np.linspace(-1.27, 1.27, 11)]; F.block("brown", L / 2 - 1.3, L / 2 + 1.3, Z(rows[-1][0] - .24), Z(rows[-1][0] - .16), .92, 1.)


def mermaid(m):
    c = (909.3, 1885.); g = -10.15; m.lathe("stone", c, [(3.45, g - .5), (3.45, g + .45), (3.05, g + .46), (3.05, g + .2)], 32); m.lathe("sand", c, [(3.05, g + .22), (.01, g + .23)], 32); m.prism("stone", [(c[0] + x, c[1] + y) for x, y in ((-.75, 0), (0, -.75), (.75, 0), (0, .75))], g, g + 1.9)
    b = lambda p, q, w: m.bar("bronze", (c[0] + p[0], c[1] + p[1], g + p[2]), (c[0] + q[0], c[1] + q[1], g + q[2]), w)
    m.lathe("bronze", c, [(.42, g + 1.9), (.45, g + 2.2), (.28, g + 2.7), (.32, g + 3.1), (.12, g + 3.35), (.17, g + 3.55), (.05, g + 3.8)], 8); b((.2, .2, 2.1), (.75, .6, 2.3), .26); b((.75, .6, 2.3), (.85, .75, 2.9), .16); b((-.2, .1, 3.1), (-.45, .3, 3.7), .12); b((-.45, .3, 3.7), (.2, .5, 4.4), .06); m.lathe("bronze", (c[0] + .35, c[1] - .35), [(.02, g + 2.5), (.36, g + 2.8), (.02, g + 3.1)], 8)


def anna(m):
    """u east along the nave, v north; origin at the middle of the front."""
    U, V, O = np.array([.965, .263]), np.array([-.263, .965]), np.array([1040, 1484.]); P = lambda u, v: tuple(O + U * u + V * v); g = -13.
    def box(k, u0, u1, v0, v1, z0, z1): m.prism(k, [P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)], z0, z1)
    def roof(u0, u1, v0, v1, e, r, k="copper", end=None):
        c = (v0 + v1) / 2; q = lambda u, v, z: (*P(u, v), z); m.face(k, [q(u0, v0 - .4, e), q(u1, v0 - .4, e), q(u1, c, r), q(u0, c, r)]); m.face(k, [q(u1, v1 + .4, e), q(u0, v1 + .4, e), q(u0, c, r), q(u1, c, r)])
        if end: m.face(end, [q(u0, v1, e), q(u0, v0, e), q(u0, c, r - .1)]); m.face(end, [q(u1, v0, e), q(u1, v1, e), q(u1, c, r - .1)])
    def wall(u0, v0, u1, v1): return Facade(m, P(u0, v0), P(u1, v1))
    box("cream", 9, 41, -10.7, 11., g, 13.4); roof(8.5, 41.3, -10.7, 11., 13.3, 23.4, end="cream"); box("cream", 41, 52, -6.5, 7., g, 12.6); roof(41, 52.5, -6.5, 7., 12.6, 20.2, end="cream")
    S, N_ = wall(9, -10.7, 41, -10.7), wall(41, 11., 9, 11.)
    for F in (S, N_):
        F.panel("brick", 0, F.L, g, 5., .03); F.block("copper", 0, F.L, 12.9, 13.4, 0, .5)
        for i, x in enumerate(np.linspace(3, F.L - 3, 7)): T.arch(F, "white" if i % 2 else "cream", x, 2.4, -2.5, 4.6, .06); (T.arch(F, "dark", x, 1.7, -2, 4.1, .1) if i % 2 == 0 else None)
        for x in np.linspace(4, F.L - 5, 4): F.block("white", x - .95, x + .95, 7.2, 9.8, 0, .08); F.panel("dark", x - .75, x + .75, 7.4, 9.6, .1)
    box("cream", 1.6, 9.2, -16.6, 17., g, 14.2); box("metal", 2., 8.8, -16.2, 16.6, 14.2, 14.3); q = [(1.6, 17.), (1.6, -16.6), (9.2, -16.6), (9.2, 17.)]
    for i in range(4): F = wall(*q[i], *q[(i + 1) % 4]); F.block("cream", 0, F.L, 14.1, 15.2, -.35, .05); F.block("metal", -.2, F.L + .2, 13., 13.4, 0, .8); F.block("cream", -.1, F.L + .1, 11.6, 13., 0, .35)
    F = wall(1.6, 17., 1.6, -16.6); L = F.L; c = L / 2 - .6                              # classicist front: columns, niches, big arch, pediment
    for x in (c - 13.4, c - 8.6, c - 4.6, c + 4.6, c + 8.6, c + 13.4): F.block("white", x - 1., x + 1., g, -5.8, 0, 1.7); p = F.p(x, 0, .85)[:2]; m.lathe("white", p, [(.95, -5.8), (.75, -5.3), (.72, -1), (.62, 9.8), (.95, 10.2), (1.1, 11.4), (1.1, 11.6)], 14)
    F.block("cream", c - 14.8, c + 14.8, 11.6, 13., 0, 1.9); F.block("metal", c - 15, c + 15, 13., 13.3, 0, 2.2); m.face("cream", [F.p(c - 9.6, 13.3, 1.7), F.p(c + 9.6, 13.3, 1.7), F.p(c, 17., 1.7)])
    for s in (-1, 1): m.face("metal", [F.p(c + s * 10.4, 13.2, 2.4), F.p(c, 17.3, 2.4), F.p(c, 17.3, -1.), F.p(c + s * 10.4, 13.2, -1.)])
    T.arch(F, "white", c, 7.2, 3.2, 10.6, .1, .9); T.arch(F, "cream", c, 6.2, 3.4, 10.1, .14, .9); F.block("white", c - 2.2, c + 2.2, g, -1.2, 0, 1.1); F.block("metal", c - 2.6, c + 2.6, -1.2, -.8, 0, 1.6); F.panel("brown", c - 1.2, c + 1.2, g, -2.6, 1.14)
    for x in (c - 11, c - 6.6, c + 6.6, c + 11): T.arch(F, "white", x, 2.2, -4.6, .9, .08); T.arch(F, "stone", x, 1.5, -4.2, .4, .12); p = F.p(x, 0, .5)[:2]; m.lathe("white", p, [(.35, -4), (.42, -2.6), (.25, -1.6), (.22, -1.1), (.04, -.7)], 8); F.block("white", x - .9, x + .9, 4.6, 7., 0, .12); F.block("stone", x - .6, x + .6, 4.9, 6.7, .12, .16)
    for i, (h, z0, z1) in enumerate(((10.7, 14, 21.6), (8.4, 21.6, 22.7), (6.2, 22.7, 23.7), (4., 23.7, 24.6), (1.4, 24.6, 26.4))): box("white", 7.8, 9.3, .1 - h, .1 + h, z0, z1); box("metal", 7.5, 9.6, -.1 - h, .3 + h, z1, z1 + .22)
    m.bar("bronze", (*P(8.5, .1), 26.5), (*P(8.5, .1), 28.6), .16); m.bar("bronze", (*P(8.5, -.6), 27.8), (*P(8.5, .8), 27.8), .16)
    box("cream", 51.6, 52.8, -6.9, 7.4, g, 14.5); box("cream", 51.6, 52.8, -4, 4.5, 14.5, 19.8); box("cream", 51.6, 52.8, -2, 2.5, 19.8, 22.4); m.face("copper", [(*P(52.9, -2.4), 22.4), (*P(52.9, 2.9), 22.4), (*P(52.9, .25), 24.2)]); [box("copper", 51.4, 53, a - .2, b + .2, z, z + .25) for a, b, z in ((-6.9, 7.4, 14.5), (-4, 4.5, 19.8), (-2, 2.5, 22.4))]; T.arch(wall(52.8, -6.9, 52.8, 7.4), "dark", 7.15, 3.4, 8, 13.4, .08)
    box("brick", 40, 44.4, -10.8, -6.3, g, 13.6); box("cream", 40, 44.4, -10.8, -6.3, 13.6, 19.2); t = P(42.2, -8.55); box("copper", 39.6, 44.8, -11.2, -5.9, 19.2, 19.6); m.lathe("copper", t, [(3.2, 19.6), (1.5, 21.6), (1.2, 22), (1.7, 22.6), (1., 23.4), (1.3, 24), (.7, 24.8), (.9, 25.3), (.4, 26.2), (.06, 29.5)], 8); [T.arch(wall(*w), "dark", 2.2, 1.3, 15.2, 18., .06) for w in ((40, -10.8, 44.4, -10.8), (44.4, -10.8, 44.4, -6.3), (40, -6.3, 40, -10.8))]
    ap = [P(52, -6.), P(60, -6.), P(64.6, -3.2), P(66, .3), P(64.6, 3.8), P(60, 6.6), P(52, 6.6)]; m.prism("brick", ap, g - 3, 3.4); k = (*P(58, .3), 8.6); [m.face("copper", [(*a, 3.4), (*b, 3.4), k]) for a, b in zip(ap, ap[1:] + ap[:1])]; m.lathe("copper", P(58, .3), [(.8, 7.8), (.9, 9.2), (.3, 10.4), (.05, 12.6)], 8)
    for i in range(1, 5): F = Facade(m, ap[i], ap[i + 1]); T.arch(F, "white", F.L / 2, 1.7, -5, 1.6, .06); T.arch(F, "dark", F.L / 2, 1.1, -4.6, 1.2, .1)
    box("white", 27.8, 39.8, 11., 22.3, g, 5.); box("white", 40, 51, 7, 14.3, g, 4.2)
    pt = (*P(33.8, 16.6), 7.4); q = [P(27.4, 10.9), P(40.2, 10.9), P(40.2, 22.7), P(27.4, 22.7)]; [m.face("metal", [(*a, 5.), (*b, 5.), pt]) for a, b in zip(q, q[1:] + q[:1])]; [T.arch(F, "dark", F.L / 2, 2.2, .6, 2.6, .06) for F in (wall(39.8, 22.3, 27.8, 22.3), wall(27.8, 22.3, 27.8, 11.))]
    d = P(45.5, 10.4); m.lathe("metal", d, [(4.6, 4.2), (4.2, 5.6), (3., 7.2), (1.2, 8.2), (.9, 8.4)], 16); m.lathe("white", d, [(.8, 8.2), (.8, 10)], 8); m.lathe("metal", d, [(1., 10), (.6, 10.8), (.05, 12.2)], 8)
    box("cream", 40, 52, -28, -11, g, -.6); roof_v = [(*P(39.6, -28.2), -.6), (*P(52.4, -28.2), 1.), (*P(52.4, -11), 1.), (*P(39.6, -11), -.6)]; r0, r1 = (*P(45, -28.2), 6.), (*P(45, -11), 6.); m.face("orange", [roof_v[0], r0, r1, roof_v[3]]); m.face("orange", [roof_v[1], roof_v[2], r1, r0]); m.face("cream", [roof_v[0], roof_v[1], r0]); box("brick", 21, 40, -15, -10.7, g, -3.8); m.face("brown", [(*P(21, -15.2), -4.2), (*P(40, -15.2), -4.2), (*P(40, -10.6), -3.), (*P(21, -10.6), -3.)])
    F = Facade(m, P(4, 30.), P(4, 17.)); F.block("cream", 0, F.L, g, -1.6, -.8, 0); F.block("metal", 0, F.L, -1.6, -1.3, -1., .3); [T.arch(F, "dark", x, 2.4, g, -3., .05) for x in (2.6, 6.4, 10.2)]
    q = [(1033.2, 1514.1), (1042.6, 1516.4), (1040.6, 1526.9), (1030.5, 1524.8)]; m.prism("cream", q, g, 18.); g0 = -8.4                                      # bell tower
    for i in range(4):
        F = Facade(m, q[i], q[(i + 1) % 4]); L = F.L; [F.block("white", -.2, L + .2, z, z + .45, 0, .35) for z in (-.6, 5.6, 11.8)]; F.block("white", -.4, L + .4, 16.8, 17.6, 0, .7); F.block("copper", -.4, L + .4, 18.9, 19.2, -.2, .5); [F.block("white", x - .12, x + .12, 17.6, 18.9, .1, .4) for x in np.linspace(.2, L - .2, 14)]; [F.block("cream", 0, L, z, z + .08, 0, .05) for z in np.arange(g0, -.8, .8)]
        for z in (.8, 6.9): T.arch(F, "white", L / 2, 2.6, z, z + 4.1, .06); T.arch(F, "dark", L / 2, 1.5, z + .3, z + 3.4, .1); [T.arch(F, "white", L / 2 + s * 3., 1.7, z, z + 3.8, .05) for s in (-1, 1)]
        p = np.linspace(0, 2 * math.pi, 13)[:-1]; m.face("dark", [F.p(L / 2 + .7 * math.cos(t), 14.2 + .7 * math.sin(t), .07) for t in p])
    c = np.mean(q, 0); [m.bar("copper", (c[0] + 2.7 * math.cos(t), c[1] + 2.7 * math.sin(t), 18), (c[0] + 2.7 * math.cos(t), c[1] + 2.7 * math.sin(t), 22.6), .5) for t in np.arange(8) * math.pi / 4]; m.lathe("copper", tuple(c), [(3.3, 22.5), (3.4, 23.1), (3., 23.6), (2.7, 24.8), (1.9, 26), (.8, 26.8), (.3, 27.2), (.05, 29.4)], 8)


def build():
    f = T.material; mats = T.materials(); mats.update(trim=f("trim", (.52, .50, .45)), brown=f("brown wood", (.075, .045, .028), .5), plaster=f("plaster", (.46, .44, .40)), metal=f("sheet metal", (.13, .145, .145), .5, .3), slate=f("slate", (.105, .115, .125), .6, 0, 2.2), sand=f("basin", (.24, .19, .10)), awning=f("awning", (.045, .045, .05)))
    m = Top({**mats, **{"wall %s" % k: f("wall %s" % k, tuple(.60 * ((.72 * q + .28 * sum(v[0]) / 3) / 255) ** 2.2 for q in v[0])) for k, v in H.items()}}); [house(m, h) for h in houses()]; finish(m, "Special | market houses"); print("MARKET houses", len(m.F), flush=True)
    for name, g in (("mermaid", mermaid), ("St Anne", anna)): m = Top(mats); g(m); finish(m, "Special | " + name); print("MARKET", name, len(m.F), flush=True)
