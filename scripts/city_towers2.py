"""Third batch of tall buildings, fitted to measured outlines (Blender, in memory; used by city_aerials.py --real2).

clear()  takes the generated versions out, before city_special.apply()
build()  Blekitny Wiezowiec by hand, twelve others from tiers.json (city_tiers_data.py) with the facade type read from the 2022 obliques
Uses the wall and tower toolkit of city_landmarks.py. Measured: outlines, setbacks, heights, mast tops (LiDAR 2025). Inferred: bay phase, storey lines, rooms, plant shapes.
"""
import json, math
import bpy
import numpy as np
import city_build as C
import city_special as T
_s = (C.ROOT / "scripts/city_landmarks.py").read_text(encoding="utf8").split("\nexec(compile(")[0]; L = {"__file__": str(C.ROOT / "scripts/city_landmarks.py"), "__name__": "landmarks"}; exec(compile(_s, "city_landmarks.py", "exec"), L); Tower, Wall, edges = L["Tower"], L["Wall"], L["edges"]
L["GLASS"].update(ink=(.20, .29, .40), sea=(.10, .30, .24), coal=(.17, .21, .25)); L["FIN"].update(seatrim=((.03, .22, .24), .5, .1), riviera=((.050, .120, .235), .55, 0), sash=((.62, .64, .64), .6, 0), shell=((.60, .62, .63), .6, 0), gravel=((.33, .29, .25), .9, 0), barrel=((.035, .040, .046), .18, .5))
S = json.loads((C.D / "tiers.json").read_text())
STYLE = {  # curtain() arguments, crown finish
    "Intraco": (dict(storey=2.75, bay=1.5, glass="sea", mull=("seatrim", .05, .12), ledge=("seatrim", .22, .10), sill=.5, lit=.2), "seatrim", 1.6),
    "North Gate": (dict(storey=3.6, bay=1.5, glass="coal", mull=("graph", .06, .14), ledge=("graph", .3, .12), sill=.6, strong=2, heavy=("sash", .22, .22)), "alu", 1.6),
    "Plac Unii": (dict(storey=3.8, bay=1.35, glass="coal", mull=("shell", .38, .55), ledge=None, sill=0, big=2, heavy=("shell", .85, .62), blind=.3), "shell", 2.4),
    "Babka Tower": (dict(storey=3.3, bay=2.4, glass="smoke", mull=("sash", .85, .22), ledge=("sash", 1.25, .22), sill=0), "sash", 1.8),
    "Bliska Wola A": (dict(storey=2.95, bay=3.2, glass="coal", mull=("graph", .35, .2), ledge=("shell", .95, 1.15), sill=0), "shell", 1.3), "Gdanski Business Center": (dict(storey=3.7, bay=1.35, glass="sea", mull=("graph", .07, .16), ledge=("graph", .35, .14), sill=.6), "graph", 1.2),
    "Inflancka": (dict(storey=2.85, bay=2.8, glass="smoke", mull=("shell", 1.35, .2), ledge=("shell", 1.35, .2), sill=0), "shell", 1.2), "Metropol": (dict(storey=3.7, bay=1.4, glass="coal", mull=("graph", .07, .18), ledge=("graph", .2, .14), sill=.6, big=3, heavy=("sash", .3, .4)), "graph", 1.2),
    "Riviera": (dict(storey=2.8, bay=2.5, glass="smoke", mull=("riviera", 1.2, .22), ledge=("riviera", 1.3, .22), sill=0), "riviera", 2.6), "Twin slabs Al. Jerozolimskie": (dict(storey=3.6, bay=1.5, glass="coal", mull=("graph", .08, .16), ledge=("sash", .3, .14), sill=.6), "alu", 1.4), "Widok Towers": (dict(storey=3.8, bay=1.6, glass="coal", mull=("graph", .12, .25), ledge=("graph", .3, .2), sill=.5, strong=3, heavy=("alu", .16, .4)), "alu", 1.2)}
STYLE["Bliska Wola B"] = STYLE["Bliska Wola C"] = STYLE["Bliska Wola A"]; MAST = {"Intraco": (.2, .5), "Babka Tower": (0, 0)}


def clear():
    b = np.load(C.D / "buildings.npz"); ids = np.flatnonzero(np.isin(b["fid"], [i for q, d in S.items() if q in STYLE or q.startswith("Blek") for i in d["ids"]])); st = np.r_[0, np.cumsum(b["rn"])[:-1]]; n = {}
    for name, c, o in (("City | walls", b["wv"].mean(1), b["wb"]), ("City | trim", b["tv"].mean(1), b["tb"]), ("City | detail boxes", b["ex"][:, :3] + b["ex"][:, 5:6] * [0, 0, .5], b["eb"]), ("City | roofs", np.add.reduceat(b["rv"], st) / b["rn"][:, None], b["rb"])): n[name[7:]] = (T.sink(same(c[np.isin(o, ids)]), (name,), -40.), int(np.isin(o, ids).sum()))
    print("TOWERS old parts", n, flush=True)


def same(p):
    """Test for faces whose centre is one of the points p (6 cm)."""
    lo, hi = p.min(0) - 1, p.max(0) + 1; f = lambda q, s: np.floor(q * 8 + s).astype(np.int64) @ np.array([1, 4000037, 16000057000003 % (1 << 61)]); K = [np.unique(f(p, s)) for s in (0., .5)]
    def test(q):
        hit = np.zeros(len(q), bool); i = np.flatnonzero(((q > lo) & (q < hi)).all(1)); hit[i] = np.isin(f(q[i], 0.), K[0]) | np.isin(f(q[i], .5), K[1]); return hit
    return test


def walls(P):
    """Closed outline -> walls, one per side; bends under 30 degrees stay in one curved wall."""
    P = np.array(P, float); n = len(P); d = np.roll(P, -1, 0) - P; a = np.arctan2(d[:, 1], d[:, 0]); turn = np.abs((a - np.roll(a, 1) + np.pi) % (2 * np.pi) - np.pi); c = np.flatnonzero(turn > .52)
    if not len(c): c = np.array([0])
    return [Wall([P[j % n] for j in range(i, (k if k > i else k + n) + 1)]) for i, k in zip(c, np.roll(c, -1))]


def box_roof(s, key, r, z0, z1, share=.8):
    """A plant block in the smallest rectangle round an outline."""
    P = np.array(r, float); best = None
    for i in range(len(P)):
        d = P[(i + 1) % len(P)] - P[i]; a = math.atan2(d[1], d[0]); q = P @ np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]); e = np.ptp(q, 0)
        if best is None or e[0] * e[1] < best[0]: m = (q.min(0) + q.max(0)) / 2; best = (e[0] * e[1], a, e, m)
    _, a, e, m = best; c = np.array([m[0] * math.cos(a) - m[1] * math.sin(a), m[0] * math.sin(a) + m[1] * math.cos(a)]); s.box(key, c[0], c[1], z0, z1, e[0] * share, e[1] * share * .8, a)
    u = np.array([math.cos(a), math.sin(a)])
    for t in np.arange(-.5 * share * e[0] + 2, .5 * share * e[0] - 1, 3.2): s.box("graph", *(c + u * t), z1, z1 + .5, 1.8, e[1] * share * .55, a)


def tower(name, seed):
    d = S[name]; kw, crown, up = STYLE[name]; s = Tower(name, seed); s.lite = True; g = d["ground"] - 1.; area = lambda r: abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1]))) / 2; tiers = d["tiers"]; main = max(tiers, key=lambda q: (q["z"] - g) * sum(map(area, q["rings"]))); low = g
    for k, q in enumerate(tiers):
        z = q["z"]; plant = q is not main and z > main["z"] and z - main["z"] < 7
        for r in q["rings"]:
            if plant: box_roof(s, "plant", r, main["z"], z + .6); continue
            for w in walls(r):
                if w.w < .4: continue
                if w.w < 1.6: s.blank(crown, w, low if q is main else g, z, 4, .1); continue
                s.curtain(w, g + 1.2 if q is not main else max(low, g + 1.2), z - .6, **kw); s.rail(crown, w, w.S[:-1], w.S[1:], z - .7, z + (up if q is main else 1.), -.35, .3); s.rail("graph", w, w.S[:-1], w.S[1:], g - 3, g + 1.3, -.3, .1)
            s.cap("darkdeck" if q is main else "gravel", r, z)
    if name in MAST:
        c = np.array(tiers[-1]["rings"][0]).mean(0); s.lattice("alu", c[0], c[1], main["z"], d["top"], 1.3, .4, 2., .16, stripes=True); s.drum("beacon", c[0], c[1], .35, d["top"], d["top"] + .6, 8)
    if name == "Plac Unii": pass
    return s


def blue():
    """Blekitny Wieżowiec, Plac Bankowy 2. Frame u, v along its sides, origin (262, 1243), 28.2 degrees; all levels from the 2025 LiDAR."""
    s = Tower("Blekitny Wiezowiec", 61); a = math.radians(28.2); U, V = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)]); o = np.array([262., 1243.]); W = lambda q: [tuple(o + U * u + V * v) for u, v in q]; g = -4.6
    def oct_(u0, u1, v0, v1, c): return [(u0 + c, v0), (u1 - c, v0), (u1, v0 + c), (u1, v1 - c), (u1 - c, v1), (u0 + c, v1), (u0, v1 - c), (u0, v0 + c)]
    kw = dict(storey=3.55, bay=1.5, glass="ink", mull=("graph", .06, .10), ledge=("graph", .07, .10), sill=.0, lit=.3, blind=.05, vary=.05)
    for u0, u1, v0, v1, c, z0, z in ((-25.6, 11.4, -64, 31, 1.8, g, 12.8), (-25.6, 6.9, 16., 23.6, 1.6, 12.8, 17.4), (-25.6, 10.9, -61.2, -34, 1.8, 12.8, 17.4), (-25.6, 6.9, -34.5, 16.6, 1.6, 12.8, 22.2)):      # podium with its terraces
        P = W(oct_(u0, u1, v0, v1, c))
        for w in edges(P): s.curtain(w, z0 + (.4 if z0 < 0 else 0), z, **{**kw, "storey": 3.4}); s.rail("graph", w, 0, w.w, z - .1, z + 1., -.4, .12)
        s.cap("gravel", P, z)
    for k in range(-3, 4): s.box("white", *(o + U * 11.9 + V * (k * 12. - 14)), g, g + 5., .5, .5, a); s.box("white", *(o + U * 11.9 + V * (k * 12. - 9)), g, g + 5., .5, .5, a); s.box("white", *(o + U * 11.9 + V * (k * 12. - 11.5)), g + 4.6, g + 5.1, .5, 5.4, a)
    def vault(c, along, across, half, r, z, n=14):
        t = np.linspace(0, np.pi, n + 1); q = lambda h: np.array([[*(c + along * h + across * r * math.cos(k)), z + r * math.sin(k)] for k in t]); A, B = q(-half), q(half); s.add("barrel", A[:-1], A[1:], B[1:], B[:-1])
        for e, f in ((A, 1), (B, -1)): m = np.array([[*(e[:, :2].mean(0)), z]]); s.add("barrel", e[:-1], e[1:], m, m)
        for h in np.arange(-half, half + .1, 1.5): e = q(h); e = np.c_[c + along * h + (e[:, :2] - c - along * h) * 1.012, z + (e[:, 2] - z) * 1.012]; s.beam("graph", e[:-1], e[1:], .09)
    vault(o + U * -7. + V * -45., U, V, 18.6, 3.1, 17.9); [vault(o + U * -6.6 + V * -44.8, V, U, h, r, 17.9) for h, r in ((3.4, 8.4), (5., 7.3), (6.4, 6.2))]
    P = W(oct_(-22.9, 14.2, -20.9, 3., 3.7)); w_ = [Wall([P[i], P[(i + 1) % 8]]) for i in range(8)]
    for w in w_: s.curtain(w, 12.8, 86.2, **kw); s.rail("bronze", w, 0, w.w, 86.0, 87.6, -.6, .22)
    s.cap("darkdeck", P, 87.2); Q = W(oct_(-21.2, 12.5, -19.2, 1.3, 3.4))
    for i in range(8): w = Wall([Q[i], Q[(i + 1) % 8]]); s.blank("joint", w, 87.2, 89.0, 5, -.5); s.curtain(w, 89.0, 97.3, **{**kw, "storey": 2.8, "lit": .1}); s.rail("graph", w, 0, w.w, 97.2, 97.5, -.35, .14); s.pane("graph", w, w.w, 0., 92.5, 92.5, 97.3, 97.3, -.8)
    s.cap("deck", W(oct_(-20.6, 11.9, -18.6, .7, 3.2)), 94.0); s.box("white", *(o + U * -3 + V * -9), 94., 96.4, 21, 12.5, a); s.box("deck", *(o + U * -3 + V * -9), 96.4, 96.6, 20.6, 12.1, a); t = np.linspace(0, 2 * np.pi, 33); c = o + U * 3 + V * -9; R = lambda r: np.c_[c + np.outer(np.cos(t), U) * r + np.outer(np.sin(t), V) * r, np.full(33, 96.66)]; s.add("sign", R(4.4)[:-1], R(4.4)[1:], R(4.)[1:], R(4.)[:-1])
    for k in (-1.1, 1.1): s.box("sign", *(c + V * k), 96.62, 96.68, 3., .4, a)
    s.box("sign", *c, 96.62, 96.68, .4, 2.2, a)
    for u, v, h, r in ((-17, -10, 115, 1.1), (-15.6, -5, 107, .5), (-15.6, -14.6, 106, .5), (-18.4, -6, 104, .4)): q = o + U * u + V * v; s.lattice("alu", q[0], q[1], 94, h, r, r * .5, 1.8, .12, stripes=h > 110)
    q = o + U * -17 + V * -10; s.drum("beacon", *q, .35, 115, 115.6, 8); return s


def build():
    L["MATS"].update({k[5:]: bpy.data.materials[k] for k in [m.name for m in bpy.data.materials] if k.startswith("LM | ") and "." not in k[-4:]}); blue().finish(); [tower(n, 70 + i).finish() for i, n in enumerate(S) if n in STYLE and n not in ("North Gate", "Metropol")]      # North Gate: city_towers3.py
