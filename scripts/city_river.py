"""Three Vistula bridges and the Poniatowski viaduct modelled by hand (Blender, in memory; called by city_shape.bridges()).

build(b, d, z)   b: city_shape.Bits, d: deck from city_shape.decks(). True when the bridge is one of these three.
Frame of each bridge: u metres along the axis from its west end, v to the left (north), z local altitude.
Measured on the straightened 2022 oblique photos (axis, piers, towers, cable anchors, tram belt, paths) and the 0.5 m height raster (levels, pylon top, tower plans and heights).
Published: Swietokrzyski spans 180 + 140 m and 40 + 40 + 30 m; Lazienkowski spans 76.5 + 3 x 90 + 76.5 m, two box girders 2.8 x 3.6 m, 15.7 m apart, new cycle decks below the cantilevers.
Inferred: depth of slabs and cross beams, arch rise, leg thickness, cable heads on the pylon, tower ornaments, lamp spacing, piers of the west approach of Lazienkowski.
"""
import math
import numpy as np
AXIS = {"tokrzyski": ((2417.63, 1030.70), (.79771, .60304), -220.1), "Poniatow": ((2942.98, 407.77), (.93901, .3439), -276.9), "azienk": ((3430.33, -788.38), (.93965, .34214), -346.2)}


def axis(d):
    """(centre, direction, start) of a hand-modelled bridge or None. Only the river decks: the approaches keep the general model."""
    if viaduct_(d): return AXIS["Poniatow"]
    return next((v for k, v in AXIS.items() if k in d["name"]), None) if d["river"] and len(d["c"]) > 60 else None


def viaduct_(d):
    """The unnamed 700 m deck between the National Museum and the Poniatowski bridge."""
    if d.get("viaduct"): return True
    c = np.array(d["c"])[:, :2]; return not d["name"] and len(c) > 100 and min(np.hypot(*(c[[0, -1]] - (2628.7, 293.3)).T)) < 15


LEVEL = np.array([(-805, -10.72), (-798, -10.62), (-775, -10.8), (-760, -10.85), (-720, -11.3), (-680, -11.95), (-640, -12.5), (-600, -13.1), (-560, -13.75), (-520, -14.25), (-480, -14.75), (-440, -14.95), (-400, -15.15), (-360, -15.75), (-320, -16.4), (-280, -16.95), (-220, -17.1), (-160, -17.6), (-100, -18.2), (-60, -18.5), (2, -18.5)])      # u, level (0.5 m height raster)


def lay(d, height):
    """Viaduct deck on the axis of the bridge, from Aleje Jerozolimskie to the towers of the bridge."""
    m, e, s0 = AXIS["Poniatow"]; m, e = np.array(m), np.array(e); u = np.arange(-805., 1., 5.); p = m + e * (u[:, None] + s0); d["c"] = np.c_[p, np.interp(u, *LEVEL.T), height(*p.T)]; d["t"] = np.tile(e, (len(u), 1)); d["h"] = np.interp(u, [-774, -771, -283, -279, -72, -66], [10.95, 12.2, 12.2, 14.9, 14.9, 12.2]); d["w"] = 24.4; d["viaduct"] = True; return d


class Frame:
    def __init__(s, b, d):
        m, e, s.s0 = axis(d); s.b, s.m, s.e = b, np.array(m), np.array(e); s.n = np.array([-e[1], e[0]]); u = (d["c"][:, :2] - s.m) @ s.e - s.s0; o = np.argsort(u); s.u, s.z, s.h, s.g = u[o], d["c"][o, 2], d["h"][o], d["c"][o, 3]
    def deck(s, u): return np.interp(u, s.u, s.z)
    def half(s, u): return np.interp(u, s.u, s.h)
    def P(s, u, v, z): u, v, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(z, float)); return np.concatenate([s.m + s.e * (u[..., None] + s.s0) + s.n * v[..., None], z[..., None]], -1)
    def sweep(s, key, U, v0, v1, z0, z1, ends=True):
        """Box along the deck; z relative to the deck level. All arguments may vary with U."""
        U = np.asarray(U, float); zd = s.deck(U); a, b, c, d = (s.P(U, v, zd + z) for v, z in ((v0, z0), (v1, z0), (v1, z1), (v0, z1))); s.b.band(key, b, a); s.b.band(key, a, d); s.b.band(key, d, c); s.b.band(key, c, b)
        if ends: s.b.quads(key, [[a[0], b[0], c[0], d[0]], [b[-1], a[-1], d[-1], c[-1]]])
    def box(s, key, u0, u1, v0, v1, z0, z1, u2=0., v2=0.):
        """Upright box, absolute z; u2, v2: how much each side draws in at the top."""
        v0, v1 = min(v0, v1), max(v0, v1); lo = s.P([u0, u1, u1, u0], [v0, v0, v1, v1], z0); hi = s.P([u0 + u2, u1 - u2, u1 - u2, u0 + u2], [v0 + v2, v0 + v2, v1 - v2, v1 - v2], z1); s.b.quads(key, [[lo[i], lo[(i + 1) % 4], hi[(i + 1) % 4], hi[i]] for i in range(4)] + [hi, lo[::-1]])
    def boxes(s, key, U, du, v0, v1, z0, z1):
        """Many equal boxes along the deck, z relative to the deck."""
        U = np.asarray(U, float); z = s.deck(U); lo = [s.P(U + a * du / 2, v, z + z0) for a, v in ((-1, v0), (1, v0), (1, v1), (-1, v1))]; hi = [s.P(U + a * du / 2, v, z + z1) for a, v in ((-1, v0), (1, v0), (1, v1), (-1, v1))]; q = [np.stack([lo[i], lo[(i + 1) % 4], hi[(i + 1) % 4], hi[i]], 1) for i in range(4)] + [np.stack(hi, 1), np.stack(lo[::-1], 1)]; s.b.quads(key, np.concatenate(q))
    def drum(s, key, u, v, r0, r1, z0, z1, n=16, half=0, long=1.):
        """Round shaft, or half of one (half = +1/-1: only the side facing that way across the bridge)."""
        t = np.linspace(0, 2 * math.pi, n + 1) if not half else np.linspace(0, math.pi, n + 1) * half; a = s.P(u + r0 * np.cos(t), v + r0 * long * np.sin(t), z0); c = s.P(u + r1 * np.cos(t), v + r1 * long * np.sin(t), z1); s.b.band(key, a, c)
        o = s.P(u, v, z1); s.b.quads(key, [[o, c[i], c[i + 1], c[i + 1]] for i in range(n)])
    def rail(s, key, U, v, h=1.1, step=2., z=0., wide=.06):
        for k in (h, h * .55, h * .15): s.sweep(key, U, np.asarray(v) - wide / 2, np.asarray(v) + wide / 2, z + k - .035, z + k + .035, False)
        x = np.arange(U[0], U[-1], step); w = np.interp(x, U, np.broadcast_to(v, len(U))); s.boxes(key, x, .07, w - .035, w + .035, z, z + h)
    def lamps(s, U, v, arm, h=10.5):
        """Slim poles; arm: ends of the arms across the bridge."""
        for u in U:
            z = float(s.deck(u)); s.b.beam("rail", s.P(u, v, z), s.P(u, v, z + h), .17)
            for a in arm: s.b.beam("rail", s.P(u, v, z + h), s.P(u, v + a, z + h + .35), .09); s.box("rail", u - .16, u + .16, v + a - .4, v + a + .4, z + h + .26, z + h + .4)


# ---------------------------------------------------------------- Swietokrzyski
PYL, WEST, EAST = 312.5, 158 + 12.82 * np.arange(12), 326 + 12.7 * np.arange(11)


def swieto(f):
    U = np.arange(0., f.u[-1] + .1, 3.); U[-1] = f.u[-1]; H = np.maximum(15.7, np.where(U > 440, f.half(U), 0)) + 1.7 * np.clip(1.6 - abs(U - PYL - 2) / 13, 0, 1); inn = H - 15.7; both = (-1, 1)      # the paths swing round the pylon legs
    f.sweep("road", U, -10.2, 10.2, -.4, .02)
    for s in both:
        lo = np.where(inn > .01, 10.2 + np.minimum(inn, 1.7), 10.2); f.sweep("conc", U, s * 10.0, s * H, -.42, .10); f.sweep("cycle", U, s * lo, s * (lo + 2.3), .10, .13, False); f.sweep("conc", U, s * (H - .05), s * (H + .12), -.75, .28); f.rail("rail", U, s * (H - .1), 1.2, 2., .1)
        f.sweep("conc", U, s * 8.75, s * 10.0, 0., .2); f.sweep("rail", U, s * 8.85, s * 8.95, .55, .85, False); f.boxes("rail", np.arange(2, U[-1], 4.), .12, s * 8.95, s * 9.1, .2, .85); f.rail("rail", U, s * 9.95, 1.1, 2.5, .15)      # crash barrier, strip with the anchors, railing of the path
        f.sweep("conc", U, s * .15, s * 1.15, 0., .2); f.sweep("rail", U, s * .95, s * 1.05, .55, .85, False); f.boxes("rail", np.arange(2, U[-1], 4.), .12, s * .8, s * .95, .2, .85)
        f.sweep("steel", U[(U >= 20) & (U <= 455)], s * 9.2 - .45, s * 9.2 + .45, -2.1, -.4)                                                                                   # edge girders in the cable planes
    f.boxes("steel", np.arange(24, 453, 4.25), .3, -9.2, 9.2, -1.55, -.4); [f.boxes("steel", np.arange(24, 453, 4.25), .22, s * 9.4, s * 15.3, -.85, -.4) for s in both]
    for u in (22.5, 52.5, 92.5, 132.5, 452.5):                                    # pairs of concrete blades under the girders
        z = float(f.deck(u)); g = min(float(np.interp(u, f.u, f.g)), z - 3.) - 2.5
        for s in both: f.box("mast", u - .95, u + .95, s * 5.9, s * 11., g if u != 132.5 else -46., z - 2.1, .1, .5)
    zd = float(f.deck(PYL)); top = 53.; bend = 23.; leg = lambda z: np.interp(z, [-40, zd, bend, top], [15.2, 11.6, 1.95, 1.75])
    for s in both:                                                                # legs lean in, meet at the bend and go on as two shafts
        Z = np.array([-40, zd - 3, zd, 0., bend, bend + 3, 38, top]); W = np.array([4.6, 4.3, 4.2, 3.8, 3.3, 3.2, 3.0, 2.9]); T = np.array([1.5, 1.4, 1.35, 1.2, 1.0, .85, .8, .8]); c = leg(Z); r = [f.P(PYL + a * W / 2, s * c + b * T, Z) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4): f.b.band("mast", r[i], r[(i + 1) % 4])
        f.b.quads("mast", [[r[i][-1] for i in range(4)]]); f.box("conc", PYL - 5, PYL + 5, s * 15.2 - 3.4, s * 15.2 + 3.4, -46, -36.2)
    f.box("mast", PYL - 1.6, PYL + 1.6, -12, 12, zd - 4.6, zd - 2.2); f.box("steel", PYL - .75, PYL + .75, -1., 1., bend + 1, top - .8); [f.box("mast", PYL - 1.2, PYL + 1.2, -1.2, 1.2, z, z + .8) for z in np.arange(bend - .5, top, 4.2)]; f.box("rail", PYL - 1., PYL + 1., -.9, .9, top - .8, top + 1.3)
    for A in (WEST[::-1], EAST):                                                  # nearest anchor first: lowest head
        for i, u in enumerate(A):
            zh = bend + 4.5 + (47.6 - bend - 4.5) * i / (len(A) - 1); z = float(f.deck(u)); e = np.sign(PYL - u)
            for s in both:
                p, q = f.P(u, s * 9.45, z + .1), f.P(PYL - e * 1.35, s * 1.9, zh); d = (q - p) / np.linalg.norm(q - p); f.b.beam("cable", p, p + d * 3.2, .5); f.b.beam("cable", p + d * 3., q, .22); f.b.beam("cable", q - d * 1.2, q, .4)
    f.lamps(np.arange(18, 500, 36.), 0., (-2.2, 2.2))


# ---------------------------------------------------------------- Poniatowski
PIERS = (52., 116.3, 190., 275.5, 350., 416.5, 482.); ENDS = (19., 521.)


def crown(f, u0, u1, v0, v1, z, h=1.3, size=.75, gap=1.55):
    """Cornice and pointed merlons round the top of a tower or gallery."""
    v0, v1 = sorted((v0, v1)); f.box("plaster", u0 - .3, u1 + .3, v0 - .3, v1 + .3, z - .7, z)
    for a, b, along in ((u0, u1, 1), (v0, v1, 0)):
        n = max(2, round((b - a) / gap) + 1)
        for x in np.linspace(a, b, n):
            for y in ((v0, v1) if along else (u0, u1)):
                p, q = (x, y) if along else (y, x); f.box("plaster", p - size / 2, p + size / 2, q - size / 2, q + size / 2, z, z + h * .6); f.box("plaster", p - size / 2, p + size / 2, q - size / 2, q + size / 2, z + h * .6, z + h + .3, size * .42, size * .42)


def opening(f, u, v, z0, w, h, side, along=True):
    """Dark round-headed opening with a raised surround on a face looking along +-v (along) or +-u."""
    t = np.linspace(math.pi, 0, 9); X = np.r_[-w / 2, w / 2 * np.cos(t), w / 2]; Z = np.r_[0., h - w / 2 + w / 2 * np.sin(t), 0.]; o = lambda k, d: f.P(u + X * k, v + side * d, z0 + Z * (1 + (k - 1) * w / h)) if along else f.P(u + side * d, v + X * k, z0 + Z * (1 + (k - 1) * w / h))
    f.b.band("plaster", o(1.28, .10), o(1., .10)); a = o(1., .05); c = a[[0, -1]].mean(0); f.b.quads("hole", [[c, a[i], a[i + 1], a[i + 1]] for i in range(len(a) - 1)])


def tower(f, u0, u1, a0, a1, s, v0, v1, top, low, g):
    """Bridge tower (u0-u1) with its gallery (a0-a1) on side s; v0-v1 distance from the axis."""
    z = float(f.deck((u0 + u1) / 2)); V0, V1 = s * v0, s * v1; cu, cv = (u0 + u1) / 2, (V0 + V1) / 2; f.box("stone", min(u0, a0) - .5, max(u1, a1) + .5, V0 - s * .15, V1 + s * .5, g, z - .3, .1, .1); f.box("plaster", u0, u1, V0, V1, z - .3, z + top); f.box("plaster", u0 - .15, u1 + .15, V0 - s * .15, V1 + s * .15, z + top * .62, z + top * .62 + .5); crown(f, u0, u1, V0, V1, z + top)
    for x in (-1, 0, 1):                                                          # three small windows under the cornice on every face
        for q, d in ((V0, -s), (V1, s)): opening(f, cu + x * 1.25, q, z + top - 4.2, .7, 2.2, d)
        for q, d in ((u0, -1), (u1, 1)): opening(f, q, cv + x * 1.25, z + top - 4.2, .7, 2.2, d, False)
    opening(f, cu, V0, z, 1.3, 2.9, -s)
    if a1 - a0 < 1: return
    [opening(f, cu, q, z + top * .45, .6, 1.3, d) for q, d in ((V0, -s), (V1, s))]; W = s * (v1 - .6); f.box("plaster", a0, a1, V0, W, z - .3, z + low); crown(f, a0, a1, V0, W, z + low, 1.1, .6, 1.4); n = 3
    for i in range(n):
        x = a0 + (a1 - a0) * (i + .5) / n
        for q, d in ((V0, -s), (W, s)): opening(f, x, q, z + .1, 2.2, 3.9, d)


def ponia(f):
    U = np.unique(np.r_[np.arange(0., f.u[-1], 3.), f.u[-1]]); H = np.interp(U, [0, 19, 24, f.u[-1]], [10.9, 10.9, 12.8, 12.8]); both = (-1, 1); f.sweep("road", U, -H, H, -.5, .02); f.sweep("tram", U, -4.9, 4.9, .02, .135)
    for t in (-1.65, 1.65): [f.sweep("track", U, t + g - .05, t + g + .05, .13, .17, False) for g in (-.72, .72)]
    for s in both:
        f.sweep("walk", U, s * (H - 1.9), s * (H - .1), 0., .2); f.sweep("redrail", U, s * (H - .06), s * (H + .16), -.95, .22); f.rail("redrail", U[U >= 18], s * (H[U >= 18] - .02), 1.15, 1.5, .2, .1)
        [f.sweep("arch", U[(U >= 19) & (U <= 521)], s * v - .22, s * v + .22, -1.7, -.45, False) for v in (3., 7.4, 11.6)]
    f.boxes("arch", np.arange(21, 520, 3.7), .25, -12.2, 12.2, -1.25, -.45); E = (ENDS[0], *PIERS, ENDS[1])
    for i, (a, e) in enumerate(zip(E, E[1:])):                                    # steel arches: springing low at the piers, crown under the deck
        t = np.linspace(0, 1, 25); x = a + (e - a) * t; end = i in (0, len(E) - 2); x = np.clip(x, a + (0 if a == E[0] else 2.3), e - (0 if e == E[-1] else 2.3)); rise = 5. if end else 7.6; y = -1.9 - rise * (2 * t - 1) ** 2
        if i == 0: y = -1.9 - rise * t ** 2
        if i == len(E) - 2: y = -1.9 - rise * (1 - t) ** 2
        for v in (-11.6, -7.4, -3., 3., 7.4, 11.6):
            f.sweep("arch", x, v - .3, v + .3, y - .95, y, False)
            for k in range(1, 24, 2 if end else 1):
                if y[k] < -2.6: f.boxes("arch", x[k:k + 1], .28, v - .14, v + .14, y[k], -1.6)
    for u in PIERS:                                                               # masonry piers with round noses, a drum on each side up to the parapet
        z = float(f.deck(u)); wet = 100 < u < 300; g = -46. if wet else float(np.interp(u, f.u, f.g)) - 2.5; mid = z - 8.9; W = 13.4
        for w0, w1, z0, z1 in ((3.5, 2.95, g, mid), (3.3, 3.3, mid, mid + .7), (2.35, 2.25, mid + .7, z - 1.7)):
            f.box("stone", u - w0, u + w0, -W, W, z0, z1, w0 - w1, 0.); [f.drum("stone", u, s * W, w0, w1, z0, z1, 10, s) for s in both]
        cap = u in (52., 116.3, 416.5, 482.)
        for s in both:
            f.drum("stone", u, s * (W + .6), 2.05, 1.9, mid + .7, z + .6 if cap else z - 2.2, 18)
            if cap: f.drum("stone", u, s * (W + .6), 2.25, 2.25, z + .6, z + .95, 18); f.drum("stone", u, s * (W + .6), 2.1, .25, z + .95, z + 2., 18)
        if wet:
            r = np.random.default_rng(int(u))
            for _ in range(150): a = r.uniform(0, 2 * math.pi); q = r.uniform(.95, 1.25); w = r.uniform(.4, 1.); f.box("stone", u + math.cos(a) * 5.4 * q - w, u + math.cos(a) * 5.4 * q + w, math.sin(a) * 18.5 * q - w, math.sin(a) * 18.5 * q + w, -41, -36.7 + r.uniform(-.7, .5) - (q - .95) * 3, w * .3, w * .3)
    for u, k in ((17.5, 0), (522.5, 1)): z = float(f.deck(u)); f.box("stone", u - 2.5, u + 2.5, -12.8, 12.8, float(np.interp(u, f.u, f.g)) - 3., z - .5)
    for s in both: tower(f, 4.9, 9.5, 9.5, 19., s, 11., 15.6, 15., 6.1, -33.); tower(f, 531., 536., 521., 531., s, 13.1, 18., 15., 6.1, -33.)
    for u in np.arange(30, 520, 33.):                                             # poles between tram belt and road carry wires and lamps
        z = float(f.deck(u))
        for s in both: f.b.beam("rail", f.P(u, s * 5.2, z), f.P(u, s * 5.2, z + 9.), .2); f.b.beam("rail", f.P(u, s * 5.2, z + 8.9), f.P(u, s * 8., z + 9.4), .1); f.box("rail", u - .16, u + .16, s * 8. - .4, s * 8. + .4, z + 9.3, z + 9.45)
        f.b.beam("rail", f.P(u, -5.2, z + 6.6), f.P(u, 5.2, z + 6.6), .05)
    for t in (-1.65, 1.65): f.sweep("rail", U, t - .025, t + .025, 5.9, 5.95, False)


# ---------------------------------------------------------------- Poniatowski viaduct
GATES = ((-495.6, -481.7), (-457.2, -443.9), (-279.3, -265.9), (-217.4, -204.0))      # pavilions over the streets, on both sides
FEET = ((-757, -731, -705, -679, -653, -627, -601, -575, -549, -523, -496), (-481, -457.5), (-444, -423, -397, -371, -345, -319, -293, -279.5), (-266, -241.5, -217.5), (-204, -178, -152, -126, -100, -74))


def viaduct(f):
    U = np.unique(np.r_[np.arange(-805., 0., 3.), -774., -771., 0., -283., -279., -72., -66.]); H = f.half(U); both = (-1, 1); f.sweep("road", U, -H, H, -.7, .05); f.sweep("tram", U, -4.9, 4.9, .05, .15); W = U[U <= -66]; h = f.half(W); R = W[W >= -774]; k = f.half(R)
    for t in (-1.65, 1.65): [f.sweep("track", U, t + g - .05, t + g + .05, .15, .19, False) for g in (-.72, .72)]
    for s in both:
        f.sweep("paint", U, s * 5.2 - .06, s * 5.2 + .06, .05, .07, False); f.sweep("paint", U, s * 10.2 - .06, s * 10.2 + .06, .05, .07, False); f.boxes("paint", np.arange(-802, 0, 6.), 2.6, s * 7.7 - .06, s * 7.7 + .06, .05, .07)
        f.sweep("walk", W, s * 10.4, s * (h - .3), .05, .22); f.sweep("plaster", R, s * (k - .32), s * (k + .06), -1.1, .35); f.sweep("plaster", R, s * (k - .36), s * (k + .1), 1.05, 1.22); x = np.arange(-772, -68, 1.1); q = f.half(x); f.boxes("plaster", x, .5, s * (q - .28), s * (q + .0), .35, 1.05)      # balustrade
    g_ = lambda u, v: min(float(np.interp(u, f.u, f.g)), float(f.deck(u)) - 5.) - 3.
    for feet in FEET:
        for a, e in zip(feet, feet[1:]):                                          # vault with closed spandrels, drawn between two piers
            t = np.linspace(0, 1, 21); x = a + .8 + (e - a - 1.6) * t; rise = min(5.2, (e - a) * .24); y = f.deck(x) - 1.5 - rise * np.abs(2 * t - 1) ** 2.4; w = f.half(x) - .6; L, R = f.P(x, w, y), f.P(x, -w, y); f.b.band("conc", R, L)
            for s in both: f.b.band("conc", *((f.P(x, s * w, y), f.P(x, s * w, f.deck(x) - .6))[::s])); f.b.band("plaster", f.P(x, s * (w + .12), y), f.P(x, s * (w + .12), y + .55))
        for u in feet:
            w = float(f.half(u)) - .6; z = float(f.deck(u)); f.box("conc", u - .85, u + .85, -w, w, -31.5, z - .7); [f.box("conc", u - 1.05, u + 1.05, s * w - .5, s * w + .5, -31.5, z - .7) for s in both]
    f.box("conc", -775, -757, -11.8, 11.8, -26, float(f.deck(-770)) - .6); f.box("conc", -798, -775, -10.9, 10.9, -26, float(f.deck(-775)) - .5)
    for u0, u1 in GATES:
        f.box("conc", u0 + .3, u1 - .3, -12.5, 12.5, -31.5, float(f.deck((u0 + u1) / 2)) - .7)
        for s in both:
            z = float(f.deck((u0 + u1) / 2)); V0, V1 = s * 10.9, s * 15.2; top = z + 5.5; f.box("plaster", u0, u1, V0, V1, -31., top); crown(f, u0, u1, V0, V1, top, 1.1, .65, 1.45); f.box("plaster", u0 - .15, u1 + .15, V0 + s * .1, V1 + s * .15, z - .5, z); n = 4
            for i in range(n):
                x = u0 + (u1 - u0) * (i + .5) / n
                for q, d in ((V0, -s), (V1, s)): opening(f, x, q, z + .4, 1.5, 3.4, d)
                if 0 < i < n - 1: opening(f, x, V1, z - 5.2, .8, 2.6, s)
            opening(f, (u0 + u1) / 2, V1, -28.4, 3.4, 4.6, s); [opening(f, x, V1, -27.6, 1.2, 3.0, s) for x in (u0 + 2., u1 - 2.)]
    # National Museum: two stair towers, arcade and stair gallery on the south side, station hall with its saddle roof on the north side
    tower(f, -778.5, -773., -791.6, -778.5, -1, 11., 17., 13.7, 7., -25.5); tower(f, -778., -773., -778., -778., 1, 11.5, 17.5, 13.7, 0., -25.5)
    f.box("plaster", -777.7, -773., -17., -33., -26., -8.2); crown(f, -777.7, -773., -17.5, -33., -8.2, 1., .6, 1.5); [opening(f, -773., v, -14., 1.3, 3.6, 1, False) for v in np.arange(-19.5, -32, -3.)]; f.box("plaster", -778.6, -772.4, -33., -38., -26., -4.4); crown(f, -778.6, -772.4, -33., -38., -4.4, 1.1, .65, 1.5); [opening(f, -772.4, v, z, 1.1, 2.6, 1, False) for v in (-34.4, -36.6) for z in (-23.6, -16., -9.)]
    a, c = np.array([-794., -788, -782, -777.5, -773.5]), np.array([18.3, 25., 32.]); K = np.array([[-4., -5.2, -6.3, -7.4, -7.6], [-5., -6., -7., -8.2, -6.6], [-4.4, -5.6, -7.8, -7.6, -6.9]]); fine = lambda q, k: np.interp(np.linspace(0, len(q) - 1, k), np.arange(len(q)), q); A, B = fine(a, 17), fine(c, 9); Z = np.array([[np.interp(v, c, [np.interp(u, a, K[i]) for i in range(3)]) for u in A] for v in B]); G = f.P(*np.meshgrid(A, B), Z)
    for d, key in ((0., "roofing"), (-.5, "roofing")): q = G + [0, 0, d]; f.b.quads(key, np.stack([q[:-1, :-1], q[:-1, 1:], q[1:, 1:], q[1:, :-1]], 2).reshape(-1, 4, 3))
    for e in (G[0], G[-1], G[:, 0], G[:, -1]): f.b.band("roofing", e - [0, 0, .5], e)
    I = f.P(*np.meshgrid(np.clip(A, -791, -775), np.clip(B, 20.5, 30.5)), Z - .4); lo = I.copy(); lo[..., 2] = -11.2
    for e, k in ((I[0], lo[0]), (I[-1], lo[-1]), (I[:, 0], lo[:, 0]), (I[:, -1], lo[:, -1])): f.b.band("hole", k, e)
    f.box("conc", -793, -773.5, 19., 32., -26., -10.9)
    for u in np.arange(-757, -20, 26.):
        z = float(f.deck(u))
        for s in both: f.b.beam("rail", f.P(u, s * 5.05, z), f.P(u, s * 5.05, z + 9.), .2); f.b.beam("rail", f.P(u, s * 5.05, z + 8.9), f.P(u, s * 8., z + 9.4), .1); f.box("rail", u - .16, u + .16, s * 8. - .4, s * 8. + .4, z + 9.3, z + 9.45)
        f.b.beam("rail", f.P(u, -5.05, z + 6.6), f.P(u, 5.05, z + 6.6), .05)


# ---------------------------------------------------------------- Lazienkowski
SPANS = (283.5, 360., 450., 540., 630., 706.); APPROACH = (24., 66., 100., 172., 209., 246.)


def laz(f):
    U = np.unique(np.r_[np.arange(0., f.u[-1], 3.), f.u[-1]]); H = f.half(U); both = (-1, 1); f.sweep("road", U, -H, H, -.4, 0.); R = U[(U >= 283) & (U <= 706)]; Q = U[U <= 285]
    f.sweep("conc", U, -.32, .32, 0., .85)
    for s in both:
        f.sweep("conc", U, s * (H - .35), s * (H + .05), -.7, .35); f.rail("rail", U, s * (H - .15), 1.15, 2., .3); f.sweep("conc", U, s * (H - 1.75), s * (H - .35), 0., .16)
        f.sweep("girder", R, s * 7.85 - 1.4, s * 7.85 + 1.4, -3.95, -.4); f.sweep("arch", R, s * 7.85 - 1.55, s * 7.85 + 1.55, -4.0, -3.9); x = np.arange(285, 705, 4.5); f.boxes("girder", x, .25, s * 9.2, s * 13.9, -1.0, -.4); f.boxes("girder", x, .16, s * 14., s * 14.16, -3.6, -.4)      # box girders, brackets, hangers
        f.sweep("cycle", R, s * 10.6, s * 14.6, -3.62, -3.5); f.sweep("conc", R, s * 10.5, s * 14.75, -3.85, -3.62); f.rail("rail", R, s * 14.65, 1.25, 2.25, -3.5)                                                       # cycle deck under the cantilever
        [f.sweep("conc", Q, s * v - .55, s * v + .55, -2.1, -.4) for v in (3.2, 9.)]
    f.boxes("girder", np.arange(285, 705, 9.), .35, -6.5, 6.5, -2.4, -.4)
    for u in SPANS:                                                               # one tapered blade under each girder on a common foot
        z = float(f.deck(u)); wet = 340 < u < 560; g = -46. if wet else float(np.interp(u, f.u, f.g)) - 2.5
        for s in both: lo = f.P([u - 1.3, u + 1.3, u + 1.3, u - 1.3], [s * 4.6, s * 4.6, s * 8.6, s * 8.6], g); hi = f.P([u - 1.5, u + 1.5, u + 1.5, u - 1.5], [s * 5.6, s * 5.6, s * 10.6, s * 10.6], z - 4.2); f.b.quads("conc", [[lo[i], lo[(i + 1) % 4], hi[(i + 1) % 4], hi[i]] for i in range(4)] + [hi]); f.box("steel", u - .6, u + .6, s * 7.1, s * 8.6, z - 4.25, z - 3.9)
        if wet: f.box("stone", u - 3., u + 3., -11.5, 11.5, -46, -36.4); [f.drum("stone", u, s * 11.5, 3., 3., -46, -36.4, 10, s) for s in both]
    for u in APPROACH:
        z = float(f.deck(u)); g = float(np.interp(u, f.u, f.g)) - 2.5
        for v in (-9., -3.2, 3.2, 9.): f.box("conc", u - .7, u + .7, v - .7, v + .7, min(g, z - 4), z - 3.);
        f.box("conc", u - .9, u + .9, -10.5, 10.5, z - 3.2, z - 2.1)
    f.lamps(np.arange(16, 700, 38.), 0., (-2.4, 2.4), 11.5)


def build(b, d):
    if axis(d) is None: return False
    f = Frame(b, d); (swieto if "tokrzyski" in d["name"] else ponia if "Poniatow" in d["name"] else viaduct if viaduct_(d) else laz)(f); return True
