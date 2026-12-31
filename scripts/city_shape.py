"""Measured terrain, river slope and bridges in the city scene (Blender, in memory; used by city_aerials.py --real2, before city_ground_mat.marks()).

height(x, y)   z of the ground mesh itself (same triangles), for paint, trees, cars, walls
fine(v, q, keep)   the 4 m cells of terrain_v2.npz, called by city_wz.ground()
seat()         river tilted as measured, ponds at their measured level; seat_walls() wall bases down to the ground
bridges()      every bridge and viaduct on its measured deck line (bridges.json); W-Z bridge stays with city_wz.py
vehicles(q)    z of vehicles on those decks
Measured: terrain (NMT 1 m, LiDAR 1 m on the riverside), deck lines, pylon places and tops. BDOT: deck widths. Inferred: girder depth, pier places, arches, truss pattern, cables.
"""
import json, math
import bpy
import numpy as np
import city_build as C
_T, _B = {}, []
DROP = .15                                                                       # the ground mesh lies this much under the terrain numbers


def data():
    if not _T:
        _T.update({k: v for k, v in np.load(C.D / "terrain_v2.npz").items()}); n = _T["dem"].shape[0]; _T["n"] = n; _T["west"], _T["south"] = (float(_T["centre"][i]) - float(_T["half"]) for i in (0, 1)); m = np.zeros((n - 1, n - 1), bool); m[_T["cells"][:, 1], _T["cells"][:, 0]] = True; _T["is"] = m
    return _T


def tri(z, a, b):
    """Height on quads split along their (0,0)-(1,1) diagonal, as Blender draws them."""
    i, j = np.clip(np.floor(a).astype(int), 0, z.shape[1] - 2), np.clip(np.floor(b).astype(int), 0, z.shape[0] - 2); f, g = a - i, b - j; p, q, r, s = z[j, i], z[j, i + 1], z[j + 1, i + 1], z[j + 1, i]
    return np.where(f >= g, p + (q - p) * f + (r - q) * g, p + (s - p) * g + (r - s) * f)


def height(x, y):
    import city_wz; t = data(); x, y = np.asarray(x, float), np.asarray(y, float); st, k = float(t["step"]), int(t["k"]); a, b = (x - t["west"]) / st, (y - t["south"]) / st; i, j = np.clip(np.floor(a).astype(int), 0, t["n"] - 2), np.clip(np.floor(b).astype(int), 0, t["n"] - 2)
    z = np.where(t["is"][j, i], tri(t["fine"], a * k, b * k), tri(t["dem"], a, b)) - DROP; w = city_wz.bilinear(x, y); return np.where(np.isfinite(w), w, z)


def fine(v, q, keep, wz):
    """v grid vertices (z replaced), q its faces, keep mask; wz cells stay with the 1 m patch. -> extra vertices, extra faces (indices from 0)."""
    t = data(); n, k, st = t["n"], int(t["k"]), float(t["step"]); v[:, 2] = t["dem"].ravel() - DROP; m = t["is"].copy(); m[wz[:, 1], wz[:, 0]] = False; keep &= ~m.ravel(); j, i = np.nonzero(np.repeat(np.repeat(m, k, 0), k, 1)); w = t["fine"].shape[1]
    f = np.stack([j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i], 1); used, at = np.unique(f, return_inverse=True); return np.c_[t["west"] + used % w * st / k, t["south"] + used // w * st / k, t["fine"].ravel()[used] - DROP], at.reshape(-1, 4)


def seat():
    t = data(); o = bpy.data.objects["City | water"]; v = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get("co", v); v = v.reshape(-1, 3); lv = t["river"]; old, new = t["pond"][:, 0].astype(np.float32), t["pond"][:, 1]; riv = abs(v[:, 2] - float(t["level"])) < .02
    k = np.abs(v[:, 2][:, None] - old[None]).argmin(1); v[:, 2] = np.where(riv, np.interp(v[:, 1], lv[:, 0], lv[:, 1]), new[k]); o.data.vertices.foreach_set("co", v.ravel()); o.data.update()
    print("SHAPE river", lv[:, 1].round(1).tolist(), flush=True)


def seat_walls():
    """Walls that would end above the new ground go down to it. Lowest walls are those that start near the old terrain."""
    t = data(); old = np.load(C.D / "terrain.npz")["dem"]; me = bpy.data.objects["City | walls"].data; v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", v); v = v.reshape(-1, 4, 3); x, y, z = v[:, :2, 0], v[:, :2, 1], v[:, :2, 2]; st = float(t["step"])
    base = (z < tri(old, (x - t["west"]) / st, (y - t["south"]) / st) + .8).all(1) & (z > -60).all(1); g = height(x, y); f = base[:, None] & (z > g - .25); v[:, :2, 2] = np.where(f, g - .5, z); me.vertices.foreach_set("co", v.ravel()); me.update(); print("SHAPE walls brought down to the ground", int(f.any(1).sum()), "of", int(base.sum()), flush=True)


# ---------------------------------------------------------------- bridges
class Bits:
    def __init__(s, keys): s.k = {k: i for i, k in enumerate(keys)}; s.v, s.m = [], []
    def quads(s, key, q): q = np.asarray(q, float).reshape(-1, 4, 3); s.v.append(q); s.m.append(np.full(len(q), s.k[key]))
    def band(s, key, a, b): s.quads(key, np.stack([a[:-1], a[1:], b[1:], b[:-1]], 1))      # between two lines of points
    def tube(s, key, c, t, u0, u1, z0, z1, ends=True):
        """Box sweep along points c (x, y, z) with side vector n from t; u across, z relative."""
        n = np.c_[-t[:, 1], t[:, 0], np.zeros(len(t))]; P = lambda u, z: c + n * u + np.array([0, 0, 1.]) * np.reshape(z, (-1, 1)); a, b, d, e = P(u0, z0), P(u1, z0), P(u1, z1), P(u0, z1); s.band(key, b, a); s.band(key, a, e); s.band(key, e, d); s.band(key, d, b)
        if ends: s.quads(key, [[a[0], b[0], d[0], e[0]], [b[-1], a[-1], e[-1], d[-1]]])
    def beam(s, key, p, q, w):
        p, q = np.array(p, float), np.array(q, float); d = (q - p) / max(np.linalg.norm(q - p), 1e-6); a = np.cross(d, (0, 0, 1.)); a = a / np.linalg.norm(a) if np.linalg.norm(a) > 1e-3 else np.array([1., 0, 0]); b = np.cross(d, a); r = [a + b, b - a, -a - b, a - b]
        s.quads(key, [[p + r[i] * w / 2, p + r[(i + 1) % 4] * w / 2, q + r[(i + 1) % 4] * w / 2, q + r[i] * w / 2] for i in range(4)])
    def block(s, key, p, t, lx, ly, z0, z1, taper=1.):
        n = np.array([-t[1], t[0]]); o = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]) / 2 * (lx, ly); lo = np.array([[*(p + t * a + n * b), z0] for a, b in o]); hi = np.array([[*(p + (t * a + n * b) * taper), z1] for a, b in o]); s.quads(key, [[lo[i], lo[(i + 1) % 4], hi[(i + 1) % 4], hi[i]] for i in range(4)] + [hi])


_WZ = set()                                                                      # deck numbers built by city_wz.py


def tidy(d):
    """Edges and levels without the bites and bumps left by cables, masts, signs and ramps: gaps up to 84 m are closed, the level is smoothed; the ends stay."""
    n = len(d["c"])
    if n < 12: return
    def run(a, k, f): q = np.pad(a, k, mode="edge"); return f(np.stack([q[i:i + n] for i in range(2 * k + 1)]), axis=0)
    soft = lambda a, k: run(a, k, np.mean); wide = min(7, n // 4)
    for e in ("l", "r"): a = np.array(d[e], float); a[0], a[-1] = max(a[0], np.median(a[1:4])), max(a[-1], np.median(a[-4:-1])); a = run(run(a, wide, np.max), wide, np.min); a = run(run(a, 1, np.min), 1, np.max); d[e] = soft(soft(a, 2), 1)
    c = np.array(d["c"], float); z = soft(soft(run(c[:, 2], 3, np.median), 3), 2); f = np.clip(np.minimum(np.arange(n), np.arange(n)[::-1]) / 5, 0, 1); c[:, 2] += (z - c[:, 2]) * f; d["c"] = c


def ease(d, c):
    """River decks without a hand model: one smooth curve in plan and level instead of the ripples of the measurement (robust cubic / quartic fit); the ends stay."""
    n = len(c); x = np.linspace(-1, 1, n); e = c[-1, :2] - c[0, :2]; e = e / np.hypot(*e); q = c[:, :2] - c[0, :2]; v = q @ np.array([-e[1], e[0]]); f = np.clip(np.minimum(np.arange(n), np.arange(n)[::-1]) / 6, 0, 1)
    def fit(y, k):
        w = np.ones(n)
        for _ in range(15): g = np.polyval(np.polyfit(x, y, k, w=w), x); w = 1 / (1 + ((y - g) / .25) ** 2) ** .5
        return g
    g = fit(v, 3); h = fit(c[:, 2], 4)
    if np.median(abs(g - v)) < .6: c[:, :2] += np.outer((g - v) * f * (abs(g - v) < 6), (-e[1], e[0]))
    if np.median(abs(h - c[:, 2])) < .5: c[:, 2] += (h - c[:, 2]) * f * (abs(h - c[:, 2]) < 2.5)


def decks():
    if not _B:
        import city_wz, city_river
        for i, d in enumerate(json.loads((C.D / "bridges.json").read_text())):
            c = np.array(d["c"]); mid = c[len(c) // 2].copy(); d["i"] = i; t = np.gradient(c[:, :2], axis=0); t /= np.hypot(*t.T)[:, None]; ax = city_wz.AX; far = 1e9
            for a, b in zip(ax[:-1], ax[1:]): e = b - a; s = np.clip(((mid[:2] - a) @ e) / (e @ e), 0, 1); far = min(far, np.hypot(*(mid[:2] - a - s * e)))
            along = np.hypot(*(c[-1, :2] - c[0, :2])) > 30 and far < 22 and mid[0] > 1000
            if "sko-D" in d["name"] or along or np.sort(c[:, 2] - c[:, 3])[-2] < 1.2: ("sko-D" in d["name"] or along) and _WZ.add(i); continue
            if d["name"] != "Plac Na Rozdrozu": tidy(d); c = np.array(d["c"])
            if "tokrzyski" in d["name"]:                                          # east end: the measured line rose over ground guessed below the deck; the street comes down to -26.7 at Zamoscie (LiDAR surface)
                k = slice(-7, None); e = c[-1, :2] - c[-8, :2]; e /= np.hypot(*e); c[-1, :2] += e * 9.; s_ = (c[k, :2] - c[-8, :2]) @ e; c[k, 2] = np.interp(s_, [0, s_[-1]], [c[-8, 2], -26.75])
            if d["name"] != "Plac Na Rozdrozu":                                   # line moved to the middle between the measured edges; ends run into the ground
                l, r = np.array(d["l"]), np.array(d["r"]); c[:, :2] += np.c_[-t[:, 1], t[:, 0]] * ((l - r) / 2)[:, None]; t = np.gradient(c[:, :2], axis=0); t /= np.hypot(*t.T)[:, None]; d["h"] = (l + r) / 2; ax_ = city_river.axis(d)
                if d["river"] and not ax_ and len(c) > 30: ease(d, c); t = np.gradient(c[:, :2], axis=0); t /= np.hypot(*t.T)[:, None]
                if ax_:                                                           # river bridges by hand: dead straight axis
                    m_, e_ = np.array(ax_[0]), np.array(ax_[1]); q = c[:, :2] - m_; v = q[:, 0] * -e_[1] + q[:, 1] * e_[0]; c[:, :2] -= np.outer(np.where(abs(v) < 6, v, 0), (-e_[1], e_[0])); t = np.sign(e_ @ (c[-1, :2] - c[0, :2])) * np.tile(e_, (len(c), 1))
                    if "Laz" not in d["name"] and "azienk" not in d["name"]: d["h"] = np.where((np.arange(len(c)) < 73) | ("Poniatow" in d["name"]), 12.8 if "Poniatow" in d["name"] else 15.7, d["h"])
                d["w"] = float(np.median(l + r))
                for k, o in ((0, 1), (len(c) - 1, -1)):
                    e = float(height(*c[k, :2])) + .1 - c[k, 2]; m = min(5, len(c) // 2)
                    if abs(e) < 1.8: c[k + o * np.arange(m), 2] += e * (1 - np.arange(m) / m)
            else: d["h"] = np.full(len(c), d["w"] / 2)
            # The sampled middle of this overpass follows the trench below.
            # Interpolate between the two approach elevations for the upper deck.
            if i==286 and np.linalg.norm(mid[:2]-[525,-1752])<10:
                c[:,2]=np.linspace(c[0,2],c[-1,2],len(c))
            d["c"], d["t"] = c, t; _B.append(city_river.lay(d, height) if city_river.viaduct_(d) else d)
    return _B


def vehicles(q):
    q = np.array(q, np.float32); x, y, yaw = q[..., 0], q[..., 1], q[..., 3]
    for d in decks():
        c, t, w = d["c"], d["t"], float(d["h"].max()) + 1.; near = (x > c[:, 0].min() - w) & (x < c[:, 0].max() + w) & (y > c[:, 1].min() - w) & (y < c[:, 1].max() + w)
        if not near.any(): continue
        X, Y = x[near], y[near]; e = (X[:, None] - c[:, 0]) ** 2 + (Y[:, None] - c[:, 1]) ** 2; k = e.argmin(1); u = (X - c[k, 0]) * t[k, 0] + (Y - c[k, 1]) * t[k, 1]; v = (Y - c[k, 1]) * t[k, 0] - (X - c[k, 0]) * t[k, 1]; go = np.abs(np.cos(yaw[near] - np.arctan2(t[k, 1], t[k, 0]))) > .9; on = go & (abs(v) < d["h"][k] + 1.) & (abs(u) < 5)
        s = np.clip(k + u / 6, 0, len(c) - 1); z = q[..., 2][near]; z[on] = np.interp(s[on], np.arange(len(c)), c[:, 2]) + .14; q[..., 2][near] = z
    return q


def under(x, y, over=2.5):
    """True on ground covered by a deck at least `over` metres above it."""
    hit = np.zeros(np.shape(x), bool)
    for d in decks():
        c, w = d["c"][d["c"][:, 2] - d["c"][:, 3] > over], max(float(d["h"].max()), 3.)
        if not len(c): continue
        near = np.flatnonzero((x > c[:, 0].min() - w) & (x < c[:, 0].max() + w) & (y > c[:, 1].min() - w) & (y < c[:, 1].max() + w))
        if len(near): hit[near] |= ((x[near][:, None] - c[:, 0]) ** 2 + (y[near][:, None] - c[:, 1]) ** 2).min(1) < max(w * w, 16)
    return hit


def pylons(d):
    """Pylons of the cable-stayed bridges from the things standing high over the deck: [(place on the line, top)]."""
    q = [t for t in d["tops"] if t[2] > 5]; out = []
    for t in sorted(q, key=lambda t: -t[2]):
        k = int(np.hypot(d["c"][:, 0] - t[0], d["c"][:, 1] - t[1]).argmin())
        if all(abs(k - o[0]) > 15 for o in out): out.append((k, t[2]))
    return out


def streets(b):
    """Streets, tram and rail tracks over the decks (bridge_roads.json): they carry on the lines of the streets on the ground, so both meet at the bank."""
    import city_wz, city_rozdroze; by = {d["i"]: d for d in decks()}; sq = city_rozdroze.EDGE; n = 0; import city_river; own = {i for i, d in by.items() if city_river.viaduct_(d)}; ax = city_wz.AX; reach = {i: np.full((2, len(d["c"])), np.nan) for i, d in by.items()}
    for q in json.loads((C.D / "bridge_roads.json").read_text()):
        P = np.array([p[:2] for p in q["p"]], float); at = np.array([p[3] for p in q["p"]]); mid = P[len(P) // 2]
        if set(at) & _WZ or np.mean([i in own for i in at]) > .5 or ((P > sq.min(0) - 3) & (P < sq.max(0) + 3)).all(1).any(): continue
        if mid[0] > 1000 and min(np.hypot(*(mid - a - np.clip(((mid - a) @ (e - a)) / ((e - a) @ (e - a)), 0, 1) * (e - a))) for a, e in zip(ax[:-1], ax[1:])) < 22: continue
        t = np.gradient(P, axis=0); t /= np.hypot(*t.T)[:, None]; side = np.c_[-t[:, 1], t[:, 0]]; hw = q["w"] / 2; L, R = np.full(len(P), hw), np.full(len(P), hw); z = np.full((len(P), 2), np.nan)
        for i in set(at) & set(by):
            d = by[i]; m = np.flatnonzero(at == i); D_ = P[m][:, None] - d["c"][None, :, :2]; k = np.hypot(D_[..., 0], D_[..., 1]).argmin(1); o = D_[np.arange(len(m)), k]; f = (o * d["t"][k]).sum(1); v = o[:, 1] * d["t"][k, 0] - o[:, 0] * d["t"][k, 1]; g = np.sign((t[m] * d["t"][k]).sum(1)); room = d["h"][k] - .22
            z[m] = np.interp(np.clip(k + f / 6, 0, len(d["c"]) - 1), np.arange(len(d["c"])), d["c"][:, 2])[:, None] + .11; L[m] = np.clip(room - v * g, .4, hw); R[m] = np.clip(room + v * g, .4, hw)
            for s_, sg in enumerate((1, -1)): np.fmax.at(reach[i][s_], k, v * sg + hw)
        e = [P + side * L[:, None], P - side * R[:, None]]; off = np.isnan(z[:, 0])
        for j in (0, 1): z[off, j] = height(*e[j][off].T) + .13
        A, B = np.c_[e[0], z[:, 0]], np.c_[e[1], z[:, 1]]; at_ = lambda u: B + (A - B) * np.reshape(np.clip((np.asarray(u) + R) / (L + R), 0, 1), (-1, 1)); up = np.array([0, 0, 1.]); n += 1
        def stripe(key, u, half, lift, keep=slice(None)): a, c_ = at_(u - half) + up * lift, at_(u + half) + up * lift; b.quads(key, np.stack([a[:-1], a[1:], c_[1:], c_[:-1]], 1)[keep])
        if q["kind"] == "road":
            stripe("road", (L - R) / 2, (L + R) / 2, 0.)
            if min(L.min(), R.min()) > 1.6: stripe("paint", L - .35, .07, .02); stripe("paint", .35 - R, .07, .02)
            lanes = max(1, int(round(2 * hw / 3.4))); dash = np.arange(len(P) - 1) % 3 == 0
            for i in range(1, lanes): stripe("paint", np.full(len(P), -hw + 2 * hw * i / lanes), .07, .02, dash)
        else:
            stripe("bed", (L - R) / 2, (L + R) / 2, 0.); k = max(1, int(round(q["w"] / 3.1)))
            for i in range(k):
                for g in (-.72, .72): stripe("track", np.full(len(P), (i - (k - 1) / 2) * 3.1 + g), .05, .1)
    return n, reach


def bridges():
    S = C.simple; M = {"road": S("Bridge | asphalt", (.112, .111, .108), .9), "bed": S("Bridge | ballast", (.17, .15, .13), .95), "conc": S("Bridge | concrete", (.40, .39, .365), .85), "steel": S("Bridge | steel", (.17, .20, .22), .5, .3), "stone": S("Bridge | stone", (.40, .37, .32), .85), "rail": S("Bridge | railing", (.30, .32, .33), .5, .4), "paint": S("Bridge | paint", (.62, .62, .59), .7), "walk": S("Bridge | walkway", (.33, .32, .30), .85), "white": S("Bridge | pylon", (.62, .62, .60), .6), "track": S("Bridge | track", (.16, .15, .145), .4, .7),
        "cycle": S("Bridge | cycle path", (.30, .115, .080), .85), "mast": S("Bridge | pylon concrete", (.47, .46, .42), .8), "cable": S("Bridge | cable", (.74, .74, .72), .45), "tram": S("Bridge | tram belt", (.235, .150, .082), .9), "redrail": S("Bridge | red railing", (.21, .062, .050), .6), "arch": S("Bridge | pale steel", (.50, .53, .55), .5, .1), "girder": S("Bridge | grey girder", (.30, .33, .35), .5, .1), "roofing": S("Bridge | brown roofing", (.085, .065, .052), .8), "plaster": S("Bridge | white plaster", (.72, .71, .67), .85), "hole": S("Bridge | opening", (.016, .016, .018), .8)}
    old = bpy.data.objects.get("City | bridges")
    if old: bpy.data.objects.remove(old)
    b = Bits(M); n = 0; done = {}
    import city_rozdroze, city_river; city_rozdroze.build()
    on = {}; Q = json.loads((C.D / "bridge_roads.json").read_text())
    for q in Q:
        for i in {v[3] for v in q["p"]}: on.setdefault(i, set()).add(q["kind"])
    ALL = decks(); n_, wide = streets(b); print("SHAPE streets over decks", n_, flush=True)
    for d in ALL:
        if d["name"] == city_rozdroze.NAME: continue                              # a square, not a road deck
        if city_river.build(b, d): n += 1; done[d["name"] or "Poniatowski viaduct"] = 1; continue          # the three hand-made river bridges
        c, t, w, name = d["c"].copy(), d["t"], d["w"], d["name"]; p = c[:, :3].copy(); p[:, 2] += .05; L = (len(c) - 1) * 6; clear = c[:, 2] - c[:, 3]; h = w / 2; E = d["h"][:, None]; kinds = on.get(d["i"], set()); side = np.c_[-t[:, 1], t[:, 0], np.zeros(len(t))]; up = np.array([0, 0, 1.]); rail = "rednicow" in name or ("Gda" in name and w < 14) or kinds == {"rail"}; arch = "Poniatow" in name; stay = "tokrzyski" in name or "iekierkow" in name
        big = d["river"]; deep = 3.2 if big and not (arch or rail or stay) else 1.9 if clear.max() > 4 else .9; b.tube("bed" if rail else "road", p, t, -E, E, -.5, 0.); n += 1
        for s, joint in ((1, d["jl"]), (-1, d["jr"])):                            # no parapet along the edge shared with a twin deck
            if not joint: b.tube("conc", p, t, *((E - .22, E) if s > 0 else (-E, .22 - E)), -.75, .28); b.tube("rail", p, t, s * (E - .16) - .03, s * (E - .16) + .03, .28, 1.12, False)
        for s, joint, far in ((1, d["jl"], wide[d["i"]][0]), (-1, d["jr"], wide[d["i"]][1])):      # footway where the deck is at least 2 m wider than the street on it; else asphalt up to the parapet
            q = np.isfinite(far)
            if rail or joint or q.sum() < 2: continue
            f = np.interp(np.arange(len(p)), np.flatnonzero(q), far[q])[:, None]
            if np.median(E - f) > 2.: f = np.minimum(np.maximum(f + .3, E - 5.), E - .8); b.tube("walk", p, t, *((f, E - .22) if s > 0 else (.22 - E, -f)), 0., .2)
        ln = lambda u, half, a, z=.03: b.quads("paint", np.stack([p[:-1][a] + side[:-1][a] * (u - half) + up * z, p[1:][a] + side[1:][a] * (u - half) + up * z, p[1:][a] + side[1:][a] * (u + half) + up * z, p[:-1][a] + side[:-1][a] * (u + half) + up * z], 1)); all_ = np.ones(len(p) - 1, bool); dash = np.arange(len(p) - 1) % 2 == 0
        if kinds: pass
        elif rail: [b.tube("track", p, t, u - .05, u + .05, .0, .17, False) for u in ((-h * .5 - .72, -h * .5 + .72, h * .5 - .72, h * .5 + .72) if w > 9 else (-.72, .72))]
        elif w > 6.5:
            e = h - (3. if w > 14 else .9); [ln(s * e, .08, all_) for s in (-1, 1)]; lanes = max(2, int(2 * e / 3.4)); [ln(-e + 2 * e * i / lanes, .07, all_ if i * 2 == lanes else dash) for i in range(1, lanes)]
        for u in ((-.36 * w, -.12 * w, .12 * w, .36 * w) if w > 12 else (-.27 * w, .27 * w)): b.tube("conc" if not big or stay else "steel", p, t, u - .3, u + .3, -deep, -.45)
        gap = 62. if arch else 90. if big and not rail else 82. if rail and big else 27.; ns = max(1, round(L / gap)); ks = np.round(np.linspace(0, len(c) - 1, ns + 1)).astype(int); masts = pylons(d) if stay else []
        for i, k in enumerate(ks):                                                # piers and abutments
            if clear[k] < 3.2 or any(abs(k - m[0]) < 4 for m in masts): continue
            wet = big and c[k, 3] < -36.; g = -46. if big and 0 < i < ns else c[k, 3] - 1.5; q = c[k, :2]
            if arch or (big and rail): b.block("stone", q, t[k], 4.6, w + 3., g, c[k, 2] - (7.5 if arch and big else deep), .93); arch and b.block("stone", q, t[k], 3., w + .6, c[k, 2] - 7.6, c[k, 2] - .5)
            elif big: b.block("conc", q, t[k], 3.4, w * .8, g, c[k, 2] - deep)
            elif w > 12: [b.block("conc", q + np.array([-t[k][1], t[k][0]]) * u, t[k], 1.2, 1.6, g, c[k, 2] - deep) for u in (-.3 * w, 0, .3 * w)]; b.block("conc", q, t[k], 1.4, w * .82, c[k, 2] - deep - 1., c[k, 2] - deep)
            else: b.block("conc", q, t[k], 1.2, w * .42, g, c[k, 2] - deep)
        for k in (0, len(c) - 1):
            if clear[k] > .8: b.block("conc", c[k, :2], t[k], 1.6, w, c[k, 3] - 1.5, c[k, 2] - .5)
        if arch and big:                                                          # steel arches under the deck, spandrel posts
            for a, e in zip(ks[:-1], ks[1:]):
                f = np.linspace(0, 1, 17); X = a + (e - a) * f; P = np.stack([np.interp(X, np.arange(len(c)), c[:, i]) for i in range(3)], 1); N = np.stack([np.interp(X, np.arange(len(c)), side[:, i]) for i in range(3)], 1); rise = 7. * (1 - (2 * f - 1) ** 2) - 8.2
                for u in np.linspace(-.42, .42, 6) * w:
                    R = P + N * u + up * rise[:, None]; [b.beam("steel", R[i], R[i + 1], .75) for i in range(16)]; [b.beam("steel", R[i], P[i] + N[i] * u + up * -1., .3) for i in range(1, 16) if rise[i] < -2]
        if rail and big:                                                          # lattice girders along both sides
            for s in (-1, 1):
                q = p + side * s * (h + .3); m_ = len(q); lo, hi = q + up * -.6, q + up * 7.4; [b.beam("steel", l[i], l[i + 1], .55) for l in (lo, hi) for i in range(m_ - 1)]; [b.beam("steel", lo[i], hi[i + 1], .36) if i % 2 else b.beam("steel", hi[i], lo[i + 1], .36) for i in range(m_ - 1)]; [b.beam("steel", lo[i], hi[i], .3) for i in range(m_)]
            [b.beam("steel", p[i] + side[i] * (h + .3) + up * 7.4, p[i] - side[i] * (h + .3) + up * 7.4, .3) for i in range(0, len(p), 1)]
        for k, top in masts:                                                      # A or H pylon at its measured place and height, cables fanning to the deck edges
            twin = "iekierkow" in name; n_ = side[k]; foot = [np.array([*c[k, :2], -44.]) + n_ * s * (h + (4. if twin else 9.)) for s in (-1, 1)]; head = [np.array([*c[k, :2], top]) + n_ * s * (h * .55 if twin else .8) for s in (-1, 1)]
            for f, g in zip(foot, head): [b.beam("white", f + (g - f) * i / 6, f + (g - f) * (i + 1) / 6, 4.2 - i * .35) for i in range(6)]
            zc = c[k, 2]; tie = lambda z: [f + (g - f) * (z - f[2]) / (g[2] - f[2]) for f, g in zip(foot, head)]; b.beam("white", *tie(zc - 3.4), 3.); twin and b.beam("white", *tie(zc + (top - zc) * .62), 2.6)
            reach = [i for i in range(k - 26, k + 27, 2) if 0 <= i < len(c) and abs(i - k) >= 4]
            for i in reach:
                f = abs(i - k) / 26
                for s, (a, g) in enumerate(zip(foot, head)): z = zc + (top - zc) * (.60 + .37 * f); b.beam("rail", a + (g - a) * (z - a[2]) / (g[2] - a[2]), p[i] + side[i] * (h - .4) * (-1 if s == 0 else 1) + up * .2, .16)
        done[name or "-"] = done.get(name or "-", 0) + 1
    V = np.vstack(b.v); o = C.mesh("Special | bridges", V.reshape(-1, 3), np.full(len(V), 4), mats=list(M.values()), face_mat=np.concatenate(b.m)); print("SHAPE bridges", n, "faces", len(V), "pylons", {d["name"][5:20]: [(int(k), round(t)) for k, t in pylons(d)] for d in decks() if d["river"] and pylons(d)}, flush=True); return o
