"""Palace of Culture above the 28th floor, rebuilt from the four local obliques (city_photo.py), the Plac Defilad photo and the 2025 LiDAR ledges.

Imported by city_ref_render.py, city_flyover.py and palace_top_preview.py: build(object) cuts the v2 mesh at Z_CUT and puts the new top on it, in memory.
Measured: half-widths and ledge heights (LiDAR). Read from rectified photos: bay positions, openings, pinnacles, dial, frieze, roof. Inferred: relief depths, dishes, antennas.
Call it before city_palace_light.relight, which bakes light on the finished mesh.
"""
import math
from random import Random
import bmesh, bpy
from mathutils import Vector
from onz_palace2 import Facade, Mesh
from onz_q22 import surface
Z_CUT = 112.3; C = (.15, .2); TAU = math.tau; R2 = math.sqrt(2)
NEW = {  # key: colour, roughness, metal
    "pale": ((.60, .585, .53), .75, 0), "plaster": ((.62, .50, .40), .8, 0), "patina": ((.25, .47, .37), .6, .1), "rust": ((.24, .15, .075), .8, 0), "stain": ((.25, .47, .37), .75, 0), "masonry": ((.31, .287, .24), .8, 0), "seam": ((.035, .05, .045), .6, 0),
    "bulb": ((.045, .042, .038), .45, .3), "goldpaint": ((.62, .43, .09), .45, .3), "steel": ((.33, .35, .37), .55, .5), "dish": ((.78, .78, .76), .5, 0), "deck": ((.20, .21, .22), .85, 0)}
NUM = ["XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI"]


class Top(Mesh):
    def ring(self, h, c=C): return [(c[0] - h, c[1] - h), (c[0] + h, c[1] - h), (c[0] + h, c[1] + h), (c[0] - h, c[1] + h)]
    def walls(self, h): r = self.ring(h); return [Facade(self, r[i], r[(i + 1) % 4]) for i in range(4)]
    def slab(self, key, h, z0, z1): self.prism(key, self.ring(h), z0, z1, bottom=True)

    def bar(self, key, p, q, w):
        p, q = Vector(p), Vector(q); d = (q - p).normalized(); a = d.cross(Vector((0, 0, 1)) if abs(d.z) < .9 else Vector((1, 0, 0))).normalized() * w / 2; b = d.cross(a)
        P, Q = ([e + a * s + b * t for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for e in (p, q))
        for i in range(4): self.face(key, [P[i], P[(i + 1) % 4], Q[(i + 1) % 4], Q[i]])

    def lathe(self, key, c, prof, n=12):
        for (r0, z0), (r1, z1) in zip(prof, prof[1:]): self.frustum(key, c, r0, r1, z0, z1, n)

    def ball(self, key, c, r, z, n=8): self.lathe(key, c, [(max(.01, r * math.sin(a)), z - r * math.cos(a)) for a in (0, .6, 1.2, 1.9, 2.5, math.pi)], n)

    def obelisk(self, key, c, s, z0, z1):
        """Stepped pedestal, tapered shaft and ball, as on every corner of the attic; s = half width of the pedestal."""
        H = z1 - z0; z = lambda f: z0 + f * H; sq = lambda f, a, b: self.prism(key, self.ring(s * f, c), z(a), z(b), bottom=True)
        for f, a, b in ((1, 0, .24), (1.22, .24, .28), (.86, .28, .38), (1.05, .38, .41), (.7, .41, .50), (.92, .50, .53)): sq(f, a, b)
        self.frustum(key, c, .74 * s * R2, .36 * s * R2, z(.53), z(.90), 4, math.pi / 4, True); self.ball(key, c, .42 * s, z1 - .42 * s)

    def dish(self, c, r, z, a, tilt=.15):
        n = Vector((math.cos(a) * math.cos(tilt), math.sin(a) * math.cos(tilt), math.sin(tilt))); u = Vector((-math.sin(a), math.cos(a), 0)); v = n.cross(u); o = Vector((*c, z)); e = [o + (u * math.cos(t) + v * math.sin(t)) * r for t in [TAU * i / 14 for i in range(14)]]
        for i in range(14): self.face("dish", [e[i], e[(i + 1) % 14], o - n * r * .3])
        self.face("dish", e); self.bar("steel", (*c, z - r - .7), (*c, z), .12)


def openings(w, x0, x1, z0, z1, xs, ow, a, b, depth, key, arch, stone="stone", d=0.):
    """Stone wall x0..x1, z0..z1 at depth d with recessed openings centred on xs."""
    w.panel(stone, x0, x1, z0, a, -d); w.panel(stone, x0, x1, b, z1, -d); last = x0
    for x in xs: w.panel(stone, last, x - ow / 2, a, b, -d); w.opening(key, x - ow / 2, x + ow / 2, a, b, d + depth, arch=arch, d0=d, fill=stone); last = x + ow / 2
    w.panel(stone, last, x1, a, b, -d)


def dentils(w, x0, x1, z0, z1, d, step=.62):
    n = max(1, int((x1 - x0) / step))
    for i in range(n): x = x0 + (i + .5) * (x1 - x0) / n; w.block("trim", x - step * .27, x + step * .27, z0, z1, 0, d)


def balustrade(w, key, x0, x1, z0, z1, d0, d1, step=.36):
    w.block(key, x0, x1, z1 - .2, z1, d0 - .06, d1 + .06); w.block(key, x0, x1, z0, z0 + .16, d0, d1); n = max(1, int((x1 - x0) / step)); m = (d0 + d1) / 2
    for i in range(n): x = x0 + (i + .5) * (x1 - x0) / n; w.block(key, x - .09, x + .09, z0 + .16, z1 - .2, m - .09, m + .09)


def gallery(m):
    """Viewing gallery floor: solid corner bays with an arched window, five deep openings between piers, entablature with dentils."""
    h = 19.4; m.slab("trim", h + .25, Z_CUT - .15, Z_CUT + .35); m.slab("trim", h + .5, Z_CUT + .35, Z_CUT + .9)
    for w in m.walls(h):
        L = w.L; mid = L / 2; e = 8.8; rec = .7; za, zb = Z_CUT + .9, 129.6; bays = [mid + k * 4.32 for k in (-2, -1, 0, 1, 2)]
        for x0, x1 in ((0, e), (L - e, L)):
            c = (x0 + x1) / 2; w.panel("stone", x0, x1, za, 116.6); w.block("reveal", c - .5, c + .5, 114.1, 115.7, 0, .02)
            openings(w, x0, x1, 116.6, 125.6, [c], 2.0, 118.9, 124.9, .9, "glass1", True); openings(w, x0, x1, 125.6, zb, [c], 1.5, 126.2, 128.1, .7, "void", False)
            for q in (x0 + .85, x0 + 2.55, x1 - 2.55, x1 - .85): w.block("stone2", q - .62, q + .62, 117.6, zb - .5, 0, .22); w.block("trim", q - .72, q + .72, zb - .5, zb, 0, .32)
            for q in range(3): w.panel("frame", c - 1, c + 1, 120.4 + q * 1.5, 120.47 + q * 1.5, -.86)
            w.panel("frame", c - .04, c + .04, 118.9, 124.8, -.86); balustrade(w, "pale", c - 1.15, c + 1.15, 118.3, 119.5, .05, .35); w.block("trim", c - 1.3, c + 1.3, 117.9, 118.3, 0, .5)
        # returns between the corner bays and the recessed centre
        for x, s in ((e, 1), (L - e, -1)): f = [w.p(x, za, 0), w.p(x, za, -rec), w.p(x, 133, -rec), w.p(x, 133, 0)]; m.face("stone", f if s < 0 else f[::-1])
        w.panel("stone", e, L - e, za, 114.0, -rec); openings(w, e, L - e, 114.0, 116.6, bays, .95, 114.2, 115.9, .3, "glass2", False, d=rec); w.panel("stone", e, L - e, 116.6, 118.4, -rec)
        ow, back = 2.35, rec + 1.7; last = e                                      # open gallery: deep reveals, balustrade, tall dark glazing, hood and a second gap above
        for b in bays + [None]:
            r = b - ow / 2 if b else L - e; w.panel("stone", last, r, 118.4, 129.3, -rec)
            if b: 
                w.opening("void", r, r + ow, 118.4, 129.3, back, d0=rec); w.panel("glass0", r + .12, r + ow - .12, 119.2, 126.2, -back + .05); w.block("stone2", r, r + ow, 126.3, 127.1, -back, -rec - .5)
                a = [w.p(r, 127.1, -rec - .5), w.p(r + ow, 127.1, -rec - .5), w.p(r + ow - .5, 128.4, -back + .1), w.p(r + .5, 128.4, -back + .1)]; m.face("trim", a)
                for q in range(4): w.panel("frame", r + .12, r + ow - .12, 120.6 + q * 1.4, 120.68 + q * 1.4, -back + .08)
                w.panel("frame", b - .05, b + .05, 119.2, 126.2, -back + .08); balustrade(w, "pale", r, r + ow, 118.5, 119.7, -rec - .45, -rec - .15); last = r + ow
        for p in [mid + k * 2.16 for k in (-5, -3, -1, 1, 3, 5)]:
            x0, x1 = max(e, p - .8), min(L - e, p + .8); w.block("stone2", x0, x1, 118.4, 128.8, -rec, -rec + .28); w.block("trim", x0 - .08 * (x0 > e), x1 + .08 * (x1 < L - e), 128.8, 129.3, -rec, -rec + .4)
        for x0, x1, d in ((0, e, 0), (e, L - e, -rec), (L - e, L, 0)):             # fluted band, mouldings, cornice; the centre steps back
            n = int((x1 - x0) / .62)
            for i in range(n):
                q = x0 + (i + .5) * (x1 - x0) / n
                if min(abs(q - b) for b in bays + [e / 2, L - e / 2]) > .7: w.block("stone2", q - .17, q + .17, 113.9, 116.3, d, d + .14)
            ex0, ex1 = x0 - (.5 if x0 == 0 else 0), x1 + (.5 if x1 == L else 0)
            w.block("trim", ex0, ex1, 116.4, 117.0, d, d + .5); w.block("trim", ex0, ex1, 117.0, 117.6, d, d + .3)
            w.panel("stone", x0, x1, 129.3, 133, d); w.block("trim", ex0, ex1, 129.6, 130.2, d, d + .3)
            n = int((x1 - x0) / .85)
            for i in range(n): q = x0 + (i + .5) * (x1 - x0) / n; w.block("trim", q - .24, q + .24, 130.9, 131.6, d, d + .75)
            w.block("trim", ex0 - .5, ex1 + .5, 131.6, 132.2, d, d + .95); w.block("trim", ex0 - .7, ex1 + .7, 132.2, 133.0, d, d + 1.2)


def attic(m):
    """Roof terrace: balustrade with balls and obelisks, a scrolled gable between tall pinnacles on every corner bay."""
    m.slab("terrace", 19.4, 132.6, 133.0); m.slab("terrace", 17.4, 133.0, 135.5); h = 18.95
    for i, w in enumerate(m.walls(h)):
        L = w.L; mid = L / 2; inner = 11.3; x0, x1 = mid - inner + .9, mid + inner - .9
        w.block("pale", x0, x1, 133, 134.5, -1.1, -.5); balustrade(w, "pale", x0, x1, 134.5, 136.3, -1.05, -.6)
        for k in range(-4, 5):
            q = mid + k * 2.17; c = w.p(q, 0, -.82)[:2]; m.box("pale", c, (w.t.x, w.t.y), .42, .42, 133, 136.5)
            if k % 2: m.obelisk("pale", c, .42, 136.5, 139.0)
            else: m.lathe("pale", c, [(.3, 136.5), (.16, 136.8), (.2, 137)], 8); m.ball("pale", c, .37, 137.25)
        for s in (-1, 1):
            m.obelisk("pale", w.p(mid + s * inner, 0, -.35)[:2], .82, 133, 144.0)
            c = mid + s * 14.95; w.block("pale", c - 2.85, c + 2.85, 133, 136.6, -1.1, -.3); w.block("pale", c - 2.95, c + 2.95, 136.6, 136.95, -1.25, -.15); w.block("trim", c - 1.7, c + 1.7, 134.2, 135.9, -.3, -.2)
            arc = [(c + 1.75 * math.cos(t), 136.95 + 2.1 * math.sin(t)) for t in [math.pi * j / 10 for j in range(11)]]
            m.face("pale", [w.p(x, z, -.35) for x, z in arc]); m.face("pale", [w.p(x, z, -2.6) for x, z in arc][::-1])
            for p, q in zip(arc, arc[1:]): m.face("patina", [w.p(*p, -.35), w.p(*q, -.35), w.p(*q, -2.6), w.p(*p, -2.6)][::-1]); m.bar("pale", w.p(*p, -.3), w.p(*q, -.3), .3)
            m.obelisk("pale", w.p(c, 0, -.2)[:2], .36, 137.0, 141.0)
            for t in (-2.35, 2.35): b = w.p(c + t, 0, -.6)[:2]; m.box("pale", b, (1, 0), .3, .3, 136.95, 137.5); m.ball("pale", b, .4, 137.9); m.ball("pale", b, .2, 138.45)
        for q in [1 + j * 1.9 for j in range(int(L / 1.9))]: m.bar("rust", w.p(q, 133, 1.2), w.p(q, 134, 1.2), .06)       # rusty safety rail along the cornice
        for z in (133.5, 134): m.bar("rust", w.p(-1, z, 1.2), w.p(L + 1, z, 1.2), .07)
    for a in (-1, 1):
        for b in (-1, 1): m.obelisk("pale", (C[0] + a * 18.6, C[1] + b * 18.6), .85, 133, 144.2)


def platform(m):
    """Steel antenna deck round the foot of the tower (LiDAR: 137.5 m, half-width 11.5), dishes and lattice masts placed by eye."""
    g = Random(30)
    for w in m.walls(11.5):
        L = w.L; w.block("deck", 0, L, 137.2, 137.5, -3.2, 0)
        for q in [j * L / 9 for j in range(10)]: m.bar("steel", w.p(q, 135.5, -.2), w.p(q, 138.6, -.05), .1)
        for z in (138.05, 138.6): m.bar("steel", w.p(0, z), w.p(L, z), .07)
        for q in range(7): x = g.uniform(1, L - 1); m.dish(w.p(x, 0, -g.uniform(.2, 1.6))[:2], g.choice((.35, .45, .6, .95)), 138.4 + g.uniform(.4, 2.4), math.atan2(w.n.y, w.n.x) + g.uniform(-.7, .7))
        for x in (g.uniform(2, 7), g.uniform(14, 20)):                             # lattice masts
            t = 143 + g.uniform(-1, 1.5); P = [w.p(x + s * .5, 0, -1.2 + u * .5)[:2] for s, u in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; Z = [137.5 + (t - 137.5) * j / 5 for j in range(6)]
            for j in range(4):
                m.bar("steel", (*P[j], 137.5), (*P[j], t), .08)
                for k in range(5): m.bar("steel", (*P[j], Z[k]), (*P[(j + 1) % 4], Z[k + 1]), .05)
    for a, x, y in ((0, 14.6, 9), (1.6, 6, 14.7), (3.3, -14.6, -9), (4.5, -8, -14.8), (2.4, -14, 12)): m.dish((C[0] + x, C[1] + y), 1.15, 137.4, a)


def arcade(m):
    """Blind stage with recessed panels, corbelled balcony, five arches (2 + 1 + 2), double entablature, balustrade with obelisks."""
    h = 8.3; arches = (-5.9, -3.45, 0, 3.45, 5.9); piers = (-7.75, -4.68, -1.73, 1.73, 4.68, 7.75)
    for w in m.walls(h):
        L = w.L; mid = L / 2
        w.panel("masonry", 0, L, 149.6, 151); last = 0
        for c, hw in ((-4.75, 2.35), (0, 1.3), (4.75, 2.35)):                    # nested frames, then blind slits
            x0, x1 = mid + c - hw, mid + c + hw; w.panel("masonry", last, x0, 135.5, 149.6); w.opening("masonry", x0, x1, 135.5, 149.6, .22); last = x1
            for q in ((c,) if hw < 2 else (c - 1.18, c + 1.18)):
                for t in (-1, 1): w.block("stone2", mid + q + t * .8 - .16, mid + q + t * .8 + .16, 135.5, 149.0, -.22, -.04)
                w.block("stone2", mid + q - .96, mid + q + .96, 148.7, 149.1, -.22, -.04); w.block("panel", mid + q - .32, mid + q + .32, 145.6, 147.9, -.22, -.17); w.block("trim", mid + q - .42, mid + q + .42, 147.9, 148.1, -.22, -.05)
        w.panel("masonry", last, L, 135.5, 149.6)
        for q in piers:                                                         # stepped corbels under every pier
            for j in range(4): x = mid + q; k = .42 + .12 * j; w.block("trim", x - k, x + k, 150.6 + j * .42, 151.05 + j * .42, 0, .22 + j * .22)
        w.panel("masonry", 0, L, 151, 153); w.block("trim", -1, L + 1, 152.25, 153.0, 0, 1.0); w.block("trim", -.6, L + .6, 151.8, 152.25, 0, .6)
        openings(w, 0, L, 153, 160.6, [mid + a for a in arches], 1.5, 153.3, 159.6, 1.3, "void", True, "masonry")
        for q in piers: w.block("stone2", max(0, mid + q - .5), min(L, mid + q + .5), 153, 160.3, 0, .3)
        for a in arches: w.block("trim", mid + a - .95, mid + a + .95, 160.0, 160.3, 0, .16); w.block("trim", mid + a - .4, mid + a + .4, 153, 154.75, .3, .8)
        w.block("stone2", -.8, L + .8, 153, 153.9, .5, .8); w.block("trim", -.9, L + .9, 153.9, 154.1, .42, .9)
        c = w.p(mid, 0, 2.0)[:2]; m.box("plaster", c, (w.t.x, w.t.y), 1.5, 1.1, 152.2, 152.5)              # small service balcony on the axis (LiDAR 10.7 m out)
        for z in (153.1, 153.6): m.bar("plaster", w.p(mid - 1.5, z, 3.1), w.p(mid + 1.5, z, 3.1), .08); [m.bar("plaster", w.p(mid + s * 1.5, z, 1), w.p(mid + s * 1.5, z, 3.1), .08) for s in (-1, 1)]
        w.block("trim", -.35, L + .35, 160.6, 161.1, 0, .35); w.block("trim", -.7, L + .7, 161.1, 161.6, 0, .7); w.panel("masonry", 0, L, 160.6, 164.5)
        for q in piers: x0, x1 = mid + q - .55, mid + q + .55; w.block("trim", x0, x1, 160.6, 161.8, 0, 1.0); w.block("stone2", x0 + .08, x1 - .08, 161.8, 163.7, 0, .55); w.block("trim", x0 - .1, x1 + .1, 163.7, 164.6, 0, 1.05)
        for a in arches: w.block("panel", mid + a - .55, mid + a + .55, 162.2, 163.3, 0, .03)
        dentils(w, 0, L, 163.3, 163.7, .3); w.block("trim", -.4, L + .4, 163.7, 164.1, 0, .4); w.block("trim", -.75, L + .75, 164.1, 164.6, 0, .75)
        balustrade(w, "trim", 0, L, 164.6, 165.9, 0, .3, .3)
        for q in piers[1:-1]: c = w.p(mid + q, 0, .15)[:2]; m.box("trim", c, (1, 0), .4, .4, 164.6, 166.1); m.obelisk("trim", c, .38, 166.1, 169.3)
    m.slab("terrace", h, 164.2, 164.6)
    for a in (-1, 1):
        for b in (-1, 1): m.obelisk("trim", (C[0] + a * 8.1, C[1] + b * 8.1), .62, 164.6, 171.2)


def dial(m, w, z, r):
    x = w.L / 2; P = lambda q, a, d: w.p(x + q * math.cos(a), z + q * math.sin(a), d); n = 48; T = [TAU * i / n for i in range(n + 1)]; m.face("dial", [P(r, a, .12) for a in T[:-1]])
    prof = [(r - .02, .12), (r, .34), (r + .25, .46), (r + .5, .36), (r + .7, 0)]
    for a, b in zip(T, T[1:]):
        for (q0, d0), (q1, d1) in zip(prof, prof[1:]): m.face("plaster", [P(q0, a, d0), P(q1, a, d1), P(q1, b, d1), P(q0, b, d0)])
        m.face("hand", [P(r * .5, a, .13), P(r * .515, a, .13), P(r * .515, b, .13), P(r * .5, b, .13)]); m.face("hand", [P(r * .965, a, .13), P(r * .985, a, .13), P(r * .985, b, .13), P(r * .965, b, .13)])
    def stroke(a, u0, v0, u1, v1, wd, d=.14):                                    # u across, v outwards, in the frame turned to angle a
        o, t = Vector((math.cos(a), math.sin(a))), Vector((math.sin(a), -math.cos(a))); p, q = o * v0 + t * u0, o * v1 + t * u1; k = (q - p).normalized() * wd / 2; k = Vector((-k.y, k.x)); m.face("hand", [w.p(x + s.x, z + s.y, d) for s in (p - k, p + k, q + k, q - k)][::-1])
    v0, v1 = r * .69, r * .90
    for i, s in enumerate(NUM):
        a = math.pi / 2 - TAU * i / 12; W = {"I": .17, "V": .32, "X": .34}; u = -sum(W[c] for c in s) / 2
        for c in s:
            g = W[c]; e = .04
            if c == "I": stroke(a, u + g / 2, v0, u + g / 2, v1, .075)
            elif c == "V": stroke(a, u + e, v1, u + g / 2, v0, .085); stroke(a, u + g - e, v1, u + g / 2, v0, .05)
            else: stroke(a, u + e, v1, u + g - e, v0, .085); stroke(a, u + g - e, v1, u + e, v0, .05)
            u += g
    for t, ln, wd, d in ((10 + 9 / 60, r * .56, .24, .2), (9 * 12 / 60, r * .86, .16, .24)): stroke(math.pi / 2 - TAU * t / 12, 0, -r * .16, 0, ln, wd, d)


def clock(m):
    """Stone plinth, plaster box with 6.3 m dials, frieze of piers and triangular niches, dentil cornice with cresting."""
    m.slab("masonry", 5.45, 164.6, 167.9); h = 5.2
    for w in m.walls(h):
        L = w.L; mid = L / 2; w.panel("plaster", 0, L, 167.9, 176.5); dial(m, w, 172.25, 3.15)
        for x in (.0, L - .55): w.block("pale", x, x + .55, 167.9, 176.2, 0, .16)
        w.block("pale", -.16, L + .16, 167.9, 168.1, 0, .2); w.block("trim", -.3, L + .3, 176.2, 176.6, 0, .3); w.block("trim", -.6, L + .6, 176.6, 177.1, 0, .6)
        a, b = 177.1, 182.2; xs = [.3 + i * (L - .6) / 4 for i in range(5)]; dp = -.55
        for i, x in enumerate(xs): w.block("stone2", x - .3, x + .3, a, b, dp, .3); w.block("trim", x - .36, x + .36, a, a + .45, dp, .38); w.block("trim", x - .36, x + .36, b - .35, b, dp, .38)
        for x0, x1 in zip(xs, xs[1:]):                                           # niche: upright triangle at the back, two wings leaning out to the piers
            x0, x1 = x0 + .3, x1 - .3; c = (x0 + x1) / 2; BL, BR, TL, TR, TM = w.p(x0, a, dp), w.p(x1, a, dp), w.p(x0, b, .2), w.p(x1, b, .2), w.p(c, b, dp)
            m.face("plaster", [BL, BR, TM]); m.face("masonry", [BL, TM, TL]); m.face("masonry", [BR, TR, TM]); w.block("trim", x0, x1, a, a + .25, dp, .1)
        w.block("trim", -.45, L + .45, b, b + .4, dp, .45); dentils(w, -.4, L + .4, b + .4, b + .75, .8, .42); w.block("trim", -1.0, L + 1.0, b + .75, b + 1.3, dp, 1.0)
        for i in range(26): x = -1 + (i + .5) * (L + 2) / 26; w.block("rust", x - .1, x + .1, 183.5, 184.05, .85, .98)
        m.bar("rust", w.p(-1, 183.85, .92), w.p(L + 1, 183.85, .92), .1)
    m.slab("trim", 4.7, 177, 183.4)
    for a in (-1, 1):
        for b in (-1, 1): c = (C[0] + a * 6.15, C[1] + b * 6.15); m.ball("patina", c, .32, 183.9); m.frustum("patina", c, .22, .03, 184.1, 186.0, 6)


def roof(m):
    """Concave copper roof (LiDAR profile): paired hip ribs with a dark valley, slit windows in a triangle, rust below the platform."""
    prof = [(183.5, 6.0), (184.1, 5.35), (184.8, 4.6), (185.6, 3.85), (186.6, 3.22), (187.7, 2.75), (188.9, 2.42), (189.9, 2.3)]; at = lambda z: next(r0 + (r1 - r0) * (z - z0) / (z1 - z0) for (z0, r0), (z1, r1) in zip(prof, prof[1:]) if z <= z1 + 1e-6)
    m.prism("trim", m.ring(6.0), 183.4, 183.5)
    for k in range(4):
        n = Vector([(0, -1), (1, 0), (0, 1), (-1, 0)][k]); t = Vector((-n.y, n.x)); P = lambda s, z, d=0.: (C[0] + n.x * (at(z) + d) + t.x * s, C[1] + n.y * (at(z) + d) + t.y * s, z)
        for (z0, r0), (z1, r1) in zip(prof, prof[1:]):
            e0, e1 = r0 * .84, r1 * .84; f0, f1 = (.30 * 6 + (.85 - .30 * 6) * (z - 183.5) / 6.4 for z in (z0, z1))
            m.face("patina", [P(-e0, z0), P(-f0, z0), P(-f1, z1), P(-e1, z1)]); m.face("stain", [P(-f0, z0), P(f0, z0), P(f1, z1), P(-f1, z1)]); m.face("patina", [P(f0, z0), P(e0, z0), P(e1, z1), P(f1, z1)])
            for s in (-1, 1): m.face("seam", [P(s * e0, z0), P(s * r0, z0), P(s * r1, z1), P(s * e1, z1)][::s]); m.bar("patina", P(s * e0, z0, .03), P(s * e1, z1, .03), .24)
        line = lambda s0, z0, s1, z1, c: [m.face("seam", [P(a[0] - a[2], a[1], .04), P(a[0] + a[2], a[1], .04), P(b[0] + b[2], b[1], .04), P(b[0] - b[2], b[1], .04)]) for a, b in [((s0 + (s1 - s0) * i / c, z0 + (z1 - z0) * i / c, .09), (s0 + (s1 - s0) * (i + .78) / c, z0 + (z1 - z0) * (i + .78) / c, .09)) for i in range(c)]]
        for s in (-1, 1): line(s * 2.9, 184.75, s * .85, 189.2, 11)
        for i in range(9): x = -2.9 + 5.8 * i / 9; m.face("seam", [P(x, 184.6, .04), P(x + .5, 184.6, .04), P(x + .5, 184.78, .04), P(x, 184.78, .04)])


def spire(m):
    """Railed platform, dark neck and bulb, gold-painted core in a lattice with antenna rings every ~2.8 m (LiDAR), knot at 226 m, needle to 238.6 m."""
    g = Random(5); circ = lambda r, z, n, o=0.: [(C[0] + r * math.cos(o + TAU * i / n), C[1] + r * math.sin(o + TAU * i / n), z) for i in range(n)]
    m.lathe("bulb", C, [(2.3, 189.7), (3.6, 189.9), (3.6, 190.15), (1.75, 190.2), (1.6, 191.5), (1.45, 194.2), (1.15, 194.8), (1.75, 195.2), (2.25, 196.2), (2.3, 196.9), (2.0, 197.9), (1.3, 198.6), (1.05, 199.0), (1.1, 199.6), (1.9, 199.9), (1.95, 200.6), (1.2, 200.7)], 32)
    for z, r in ((190.8, 3.55), (191.3, 3.55), (193.2, 2.6), (194.4, 2.6)):
        a = circ(r, z, 12); [m.bar("goldpaint", a[i], a[(i + 1) % 12], .08) for i in range(12)]
    for a, b in zip(circ(3.55, 190.1, 12), circ(3.55, 191.3, 12)): m.bar("goldpaint", a, b, .08)
    for a, b in zip(circ(2.6, 190.2, 8), circ(2.6, 194.4, 8)): m.bar("steel", a, b, .1)
    for a in circ(3.1, 191.6, 7, .3): m.lathe("dish", a[:2], [(.22, 190.6), (.22, 192.6), (.02, 192.65)], 8)
    m.lathe("goldpaint", C, [(.72, 200.6), (.62, 214), (.5, 224.6)], 10); Z = [200.7 + i * 1.33 for i in range(19)]; r = lambda z: 1.12 - (z - 200.7) * .017
    for z0, z1 in zip(Z, Z[1:]):
        a, b = circ(r(z0), z0, 6), circ(r(z1), z1, 6)
        for i in range(6): m.bar("goldpaint", a[i], b[i], .15); m.bar("goldpaint", a[i], b[(i + 1) % 6], .08); m.bar("goldpaint", a[i], a[(i + 1) % 6], .1)
    for i in range(9):                                                          # antenna rings, shorter arms near the top
        z = 202.2 + i * 2.55; R = 2.15 if z < 217 else 1.5
        for p, q in zip(circ(.9, z, 8), circ(R, z, 8)): m.bar("steel", p, q, .07); m.bar("steel", (q[0], q[1], z - .75), (q[0], q[1], z + .75), .1)
        a = circ(R * .8, z, 8); [m.bar("steel", a[j], a[(j + 1) % 8], .05) for j in range(8)]
    m.lathe("bulb", C, [(.5, 224.4), (1.05, 225), (1.1, 226), (.6, 226.6), (.75, 227.2), (.4, 228)], 10); m.lathe("goldpaint", C, [(.34, 228), (.3, 234.4)], 8); m.lathe("steel", C, [(.08, 234.4), (.02, 238.6)], 6)
    for z in (229.5, 231, 232.5, 234): a = circ(.55, z, 6); [m.bar("steel", a[j], a[(j + 1) % 6], .07) for j in range(6)]


def textured(mats):
    """Masonry: ashlar blocks of slightly different tone with dark joints. Stain: rust streaks running down the copper."""
    from city_build import N, mix, ramp, rand, scale, split, vec
    for k in ("masonry", "stain"):
        t = N.tree = mats[k].node_tree; b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED"); x, y, z = split(N(N.node("ShaderNodeTexCoord").outputs["Object"])); col = vec(*b.inputs["Base Color"].default_value[:3]); s = x + y
        if k == "masonry":
            row = (z / .42).floor(); q = s / .85 + row * .5; u, _ = rand(q.floor(), row, 3.); edge = N.m("MINIMUM", N.m("PINGPONG", z / .42, .5), N.m("PINGPONG", q, .5) * 2); col = scale(col, ramp(u, 0., 1., .74, 1.14) * ramp(edge, .02, .09, .72, 1.))
        else: f = N(N.node("ShaderNodeTexNoise", {"Vector": vec(x * 1.7, y * 1.7, z * .10), "Scale": 1., "Detail": 5.}).outputs[0]); col = mix(ramp(f, .34, .56), col, (.20, .105, .045))
        t.links.new(col.s, b.inputs["Base Color"])


def build(ob):
    if ob.get("top v3"): return
    me = ob.data; key = lambda n: n.split("v2 ")[-1].split(".")[0]; mats = {key(s.name): s for s in me.materials}
    for k, (c, r, mt) in NEW.items(): mats[k] = surface("Palace v2 " + k, c, r, mt, 0); me.materials.append(mats[k])
    textured(mats); m = Top(mats); m.slot = {key(s.name): i for i, s in enumerate(me.materials)}
    for part in (gallery, attic, platform, arcade, clock, roof, spire): part(m)
    b = bmesh.new(); b.from_mesh(me); n0 = len(b.faces); bmesh.ops.bisect_plane(b, geom=b.verts[:] + b.edges[:] + b.faces[:], plane_co=(0, 0, Z_CUT), plane_no=(0, 0, 1), clear_outer=True, dist=1e-4)
    n1 = len(b.faces); t = bpy.data.meshes.new("Palace top"); t.from_pydata([tuple(p) for p in m.P], [], m.F); t.polygons.foreach_set("material_index", m.M); b.from_mesh(t); bmesh.ops.delete(b, geom=[f for f in b.faces if f.calc_area() < 1e-7], context="FACES")
    b.to_mesh(me); b.free(); bpy.data.meshes.remove(t); me.update(); ob["top v3"] = 1; print("PALACE top: old faces", n0, "kept", n1, "new", len(me.polygons) - n1, "top", round(max(v.co.z for v in me.vertices), 1), flush=True)
