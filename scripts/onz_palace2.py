"""Palace of Culture and Science v2, from Palace_fit.json (onz_palace_fit.py). Called by onz_context_render.py
(manifest key "palace") on a copy of a verified city scene; replaces the v1 Palace objects and the context inside.

Measured (2025 LiDAR): plan of every roof plateau, roof heights, exposed wall bands, shaft planes, stage widths and
levels of the upper tower and spire.
Inferred (2022 z21 obliques, regularised): bay and floor rhythm (4.85 m / 3.85 m on the shaft), window sizes,
lesenes, cornices, attics and pinnacles, arcades, clock dials, copper roof and spire finish, colours.
"""
import json
import math
from random import Random

import bmesh
import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

from onz_pzu import CONTEXT, inside
from onz_q22 import surface

NAME = "Warsaw | Palace of Culture v2"
OLD = ("Warsaw | Palace of Culture", "Palace | Congress Hall and wing roofs")
TAU = math.tau


def finishes():
    out = {}

    def add(key, rgb, rough=.8, metal=0, glow=0):
        m = surface("Palace v2 "+key, rgb, rough, metal, glow)
        out[key] = m
    add("stone", (.46, .43, .365))
    add("stone2", (.435, .405, .345))
    add("trim", (.52, .49, .415), .7)
    add("reveal", (.25, .235, .2))
    add("roof", (.30, .29, .27), .9)
    add("terrace", (.24, .24, .23), .85)
    add("glass0", (.030, .036, .042), .16, .35)
    add("glass1", (.045, .05, .052), .2, .3)
    add("glass2", (.06, .058, .05), .3, .2)
    add("blind", (.36, .33, .27), .8, 0, .02)
    add("lit", (.62, .55, .42), .7, 0, .25)
    add("frame", (.22, .2, .17), .6, .1)
    add("void", (.02, .02, .02), .9)
    add("copper", (.19, .35, .29), .45, .35)
    add("spire", (.47, .41, .27), .35, .8)
    add("dial", (.86, .84, .76), .5, 0, .03)
    add("hand", (.03, .03, .03), .5, .3)
    add("gilt", (.7, .56, .25), .3, .9)
    add("metal", (.45, .46, .46), .4, .6)
    return out


class Mesh:
    def __init__(self, mats):
        self.mats = mats
        self.slot = {k: i for i, k in enumerate(mats)}
        self.P, self.F, self.M = [], [], []

    def face(self, key, pts):
        i = len(self.P)
        self.P.extend(tuple(p) for p in pts)
        self.F.append(tuple(range(i, i+len(pts))))
        self.M.append(self.slot[key])

    def prism(self, key, ring, z0, z1, cap=True, bottom=False):
        """Vertical prism over a CCW ring (list of (u, v))."""
        n = len(ring)
        for i in range(n):
            (ax, ay), (bx, by) = ring[i], ring[(i+1) % n]
            self.face(key, [(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)])
        if cap:
            self.face(key, [(x, y, z1) for x, y in ring])
        if bottom:
            self.face(key, [(x, y, z0) for x, y in ring[::-1]])

    def box(self, key, c, ax, hx, hy, z0, z1):
        """Box centred on c (u, v) with unit axis ax for the hx half-size."""
        ux, uy = ax
        nx, ny = uy, -ux
        ring = [(c[0]+sx*hx*ux+sy*hy*nx, c[1]+sx*hx*uy+sy*hy*ny)
                for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        if (ring[1][0]-ring[0][0])*(ring[2][1]-ring[0][1])-(ring[1][1]-ring[0][1])*(ring[2][0]-ring[0][0]) < 0:
            ring = ring[::-1]
        self.prism(key, ring, z0, z1)

    def pyramid(self, key, c, h, z0, z1, ax=(1, 0)):
        ux, uy = ax
        nx, ny = uy, -ux
        b = [(c[0]+sx*h*ux+sy*h*nx, c[1]+sx*h*uy+sy*h*ny, z0) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        t = (c[0], c[1], z1)
        for i in range(4):
            self.face(key, [b[i], b[(i+1) % 4], t])

    def frustum(self, key, c, r0, r1, z0, z1, n=4, rot=0, cap=False):
        a = [(c[0]+r0*math.cos(rot+i*TAU/n), c[1]+r0*math.sin(rot+i*TAU/n), z0) for i in range(n)]
        b = [(c[0]+r1*math.cos(rot+i*TAU/n), c[1]+r1*math.sin(rot+i*TAU/n), z1) for i in range(n)]
        for i in range(n):
            j = (i+1) % n
            self.face(key, [a[i], a[j], b[j], b[i]])
        if cap:
            self.face(key, b)

    def commit(self, collection, frame):
        mesh = bpy.data.meshes.new(NAME)
        mesh.from_pydata(self.P, [], self.F)
        for m in self.mats.values():
            mesh.materials.append(m)
        mesh.polygons.foreach_set("material_index", self.M)
        mesh.update()
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.002)
        bad = [f for f in bm.faces if f.calc_area() < 1e-7]
        bmesh.ops.delete(bm, geom=bad, context="FACES")
        bm.to_mesh(mesh)
        bm.free()
        mesh.validate()
        obj = bpy.data.objects.new(NAME, mesh)
        collection.objects.link(obj)
        obj.location = (frame["cx"], frame["cy"], 0)
        obj.rotation_euler.z = math.radians(frame["theta_deg"])
        return obj


class Facade:
    """Wall from a to b (palace frame), outward normal on the right."""

    def __init__(self, m, a, b):
        self.m = m
        self.a = Vector((*a, 0))
        d = Vector((b[0]-a[0], b[1]-a[1], 0))
        self.L = d.length
        self.t = d/self.L
        self.n = Vector((self.t.y, -self.t.x, 0))

    def p(self, x, z, d=0):
        q = self.a+self.t*x+self.n*d
        return (q.x, q.y, z)

    def panel(self, key, x0, x1, z0, z1, d=0):
        if x1-x0 > 1e-3 and z1-z0 > 1e-3:
            self.m.face(key, [self.p(x0, z0, d), self.p(x1, z0, d), self.p(x1, z1, d), self.p(x0, z1, d)])

    def block(self, key, x0, x1, z0, z1, d0, d1):
        """Box against the wall: x0..x1 along, z0..z1 up, d0..d1 out (d1 > d0)."""
        P = self.p
        f = self.m.face
        f(key, [P(x0, z0, d1), P(x1, z0, d1), P(x1, z1, d1), P(x0, z1, d1)])
        f(key, [P(x0, z1, d0), P(x0, z1, d1), P(x1, z1, d1), P(x1, z1, d0)])
        f(key, [P(x0, z0, d0), P(x1, z0, d0), P(x1, z0, d1), P(x0, z0, d1)])
        f(key, [P(x0, z0, d0), P(x0, z0, d1), P(x0, z1, d1), P(x0, z1, d0)])
        f(key, [P(x1, z0, d1), P(x1, z0, d0), P(x1, z1, d0), P(x1, z1, d1)])

    def opening(self, key, x0, x1, z0, z1, depth, arch=False):
        """Recessed opening: reveals plus a back panel (glass or void). The wall around it is drawn by grid()."""
        P = self.p
        f = self.m.face
        if arch:
            r = (x1-x0)/2
            zc = z1-r
            pts = [(x0, z0), (x1, z0)]+[(x0+r+r*math.cos(math.pi*i/8), zc+r*math.sin(math.pi*i/8)) for i in range(9)]
            back = [P(x, z, -depth) for x, z in pts]
            f(key, back)
            for i in range(len(pts)):
                (xa, za), (xb, zb) = pts[i], pts[(i+1) % len(pts)]
                f("reveal", [P(xa, za, 0), P(xb, zb, 0), P(xb, zb, -depth), P(xa, za, -depth)])
            arc = pts[2:]                                  # angle 0 (right) .. pi (left)
            f("stone", [P(x, z) for x, z in arc[:5]]+[P(x1, z1)])
            f("stone", [P(x0, z1)]+[P(x, z) for x, z in arc[4:]])
            return
        f(key, [P(x0, z0, -depth), P(x1, z0, -depth), P(x1, z1, -depth), P(x0, z1, -depth)])
        f("reveal", [P(x0, z0, 0), P(x0, z0, -depth), P(x1, z0, -depth), P(x1, z0, 0)])
        f("reveal", [P(x1, z1, 0), P(x1, z1, -depth), P(x0, z1, -depth), P(x0, z1, 0)])
        f("reveal", [P(x0, z1, 0), P(x0, z1, -depth), P(x0, z0, -depth), P(x0, z0, 0)])
        f("reveal", [P(x1, z0, 0), P(x1, z0, -depth), P(x1, z1, -depth), P(x1, z1, 0)])


class Builder:
    def __init__(self, fit):
        self.fit = fit
        self.mats = finishes()
        self.m = Mesh(self.mats)
        self.rng = Random(1955)
        self.windows = 0
        self.pinnacles = 0

    def glass(self):
        r = self.rng.random()
        return "lit" if r < .03 else "blind" if r < .12 else "glass%d" % self.rng.randrange(3)

    # ---------- facade grammar ----------
    def style(self, h):
        if h > 100:
            return dict(bay=4.85, pitch=3.85, ww=1.15, pair=True, wh=.62, lesene=(.75, .45), ground=0)
        if h > 45:
            return dict(bay=4.2, pitch=3.8, ww=1.1, pair=True, wh=.6, lesene=(.7, .4), ground=6.0)
        if h > 12:
            return dict(bay=3.7, pitch=4.15, ww=1.25, pair=False, wh=.58, lesene=(.6, .3), ground=5.6)
        return dict(bay=3.4, pitch=3.6, ww=1.5, pair=False, wh=.55, lesene=(.5, .2), ground=0)

    def grid(self, w, x0, x1, z0, z1, st, ground):
        """Stone wall with a regular window grid between x0..x1 and z0..z1; lesenes at bay lines."""
        L = x1-x0
        H = z1-z0
        if L < 2.2 or H < 2.8:
            w.panel("stone", x0, x1, z0, z1)
            return
        nb = max(1, round(L/st["bay"]))
        bay = L/nb
        cols = []
        for k in range(nb):
            c = x0+(k+.5)*bay
            if st["pair"] and bay > 3.4:
                g = min(st["ww"], bay*.26)
                cols += [(c-g*1.55, c-g*.45), (c+g*.45, c+g*1.55)]
            else:
                g = min(st["ww"], bay*.42)
                cols.append((c-g/2, c+g/2))
        rows = []
        z = z0
        if ground and z0 < .5 and H > st["ground"]+2:
            g1 = st["ground"]
            rows.append((max(z0, 0)+.9, g1-1.0, True))
            z = g1
        n = max(1, round((z1-z)/st["pitch"]))
        p = (z1-z)/n
        top = z1-(.9 if n > 1 else .3)                 # frieze under the cornice
        for i in range(n):
            a = z+i*p+p*(1-st["wh"])*.55
            b = min(a+p*st["wh"], top)
            if b-a > .8:
                rows.append((a, b, False))
        # spandrel strips and piers
        last = z0
        for a, b, big in rows:
            w.panel("stone", x0, x1, last, a)
            xs = x0
            for c0, c1 in cols:
                if big:
                    c0, c1 = c0-.25, c1+.25
                w.panel("stone", xs, c0, a, b)
                key = self.glass() if not big else ("glass1" if self.rng.random() < .7 else "lit")
                w.opening(key, c0, c1, a, b, .32 if not big else .45, arch=big and (c1-c0) > 1.6)
                if not big:
                    w.block("trim", c0-.1, c1+.1, a-.16, a, 0, .12)          # sill
                self.windows += 1
                xs = c1
            w.panel("stone", xs, x1, a, b)
            last = b
        w.panel("stone", x0, x1, last, z1)
        lw, ld = st["lesene"]
        for k in range(nb+1):
            x = x0+k*bay
            lo, hi = max(x0, x-lw/2), min(x1, x+lw/2)
            if hi-lo > .2:
                w.block("stone2", lo, hi, z0 if z0 > .5 else 0, top, 0, ld)

    def crown(self, w, x0, x1, z, h, big, grand=False):
        """Cornice, attic and pinnacles along a wall top."""
        L = x1-x0
        if big:
            w.block("trim", x0-.6, x1+.6, z-.9, z-.15, 0, .75)
            w.block("trim", x0-.3, x1+.3, z-1.5, z-.9, 0, .35)
        else:
            w.block("trim", x0-.4, x1+.4, z-.7, z, 0, .5)
        if h < 12:
            return
        at = 2.6 if grand else 1.4 if big else 1.0
        w.block("stone", x0, x1, z, z+at, -.45, 0)
        w.block("trim", x0, x1, z+at, z+at+.18, -.55, .1)
        sp = 2.45 if big else 3.3
        n = max(1, int(L/sp))
        s = .26 if big else .19
        ph = 4.2 if grand else 2.4 if big else 1.1
        s = .36 if grand else s
        for i in range(n+1):
            x = x0+L*i/n
            c = w.p(x, 0, -.2)
            self.m.box("trim", (c[0], c[1]), (w.t.x, w.t.y), s, s, z+at, z+at+ph)
            self.m.pyramid("trim", (c[0], c[1]), s*1.2, z+at+ph, z+at+ph+(1.3 if big else .6), (w.t.x, w.t.y))
            self.pinnacles += 1

    def block(self, b):
        h = b["h"]
        st = self.style(h)
        loops = b["loops"]
        for lp in loops:
            ring = lp["ring"]
            n = len(ring)
            for i in range(n):
                a, c = ring[i], ring[(i+1) % n]
                w = Facade(self.m, a, c)
                if w.L < .05:
                    continue
                for t0, t1, hn in lp["runs"][i]:
                    x0, x1 = t0*w.L, t1*w.L
                    if hn >= h-.4:
                        continue
                    z0 = hn if hn > .5 else -1.5
                    self.grid(w, x0, x1, z0, h, st, ground=hn <= .5)
                    if h-hn > 2:
                        self.crown(w, x0, x1, h, h, big=h > 45, grand=h > 100)
        # roof cap with holes
        outer = [x for x in loops if x["outer"]]
        holes = [x for x in loops if not x["outer"]]
        for o in outer:
            pts = [Vector((u, v, h)) for u, v in o["ring"]]
            hs = [[Vector((u, v, h)) for u, v in x["ring"]] for x in holes]
            allp = pts+[p for q in hs for p in q]
            for tri in tessellate_polygon([pts]+hs):
                self.m.face("terrace" if b["tower"] else "roof", [allp[k] for k in tri][::-1]
                            if self._cw(allp, tri) else [allp[k] for k in tri])

    @staticmethod
    def _cw(p, tri):
        a, b, c = (p[k] for k in tri)
        return (b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x) < 0

    # ---------- tower above the shaft ----------
    def square(self, c, half):
        return [(c[0]-half, c[1]-half), (c[0]+half, c[1]-half), (c[0]+half, c[1]+half), (c[0]-half, c[1]+half)]

    def stage(self, c, half, z0, z1, kind):
        ring = self.square(c, half)
        for i in range(4):
            w = Facade(self.m, ring[i], ring[(i+1) % 4])
            L = w.L
            if kind == "arcade":
                n = 3
                ow = 2.5
                xs = [L*(k+.5)/n for k in range(n)]
                a, b = z0+1.6, z1-1.6
                last = 0
                w.panel("stone", 0, L, z0, a)
                w.panel("stone", 0, L, b, z1)
                for x in xs:
                    w.panel("stone", last, x-ow/2, a, b)
                    w.opening("void", x-ow/2, x+ow/2, a, b, 1.2, arch=True)
                    # spandrel above the arch springing: fill corners
                    r = ow/2
                    last = x+ow/2
                w.panel("stone", last, L, a, b)
                for x in [0]+[L*k/n for k in range(1, n)]+[L]:
                    w.block("stone2", max(0, x-.45), min(L, x+.45), z0, z1-.4, 0, .35)
            elif kind == "clock":
                w.panel("stone", 0, L, z0, z1)
                for x in (.6, L-.6):
                    w.block("stone2", x-.6, x+.6, z0, z1-.3, 0, .3)
            else:
                st = dict(bay=L/3, pitch=3.6, ww=.9, pair=True, wh=.55, lesene=(.6, .35), ground=0)
                self.grid(w, 0, L, z0, z1, st, ground=False)
        self.m.face("terrace", [(x, y, z1) for x, y in ring])

    def dial(self, c, half, zc, r):
        for i in range(4):
            ring = self.square(c, half)
            w = Facade(self.m, ring[i], ring[(i+1) % 4])
            x = w.L/2
            n = 32
            pts = [w.p(x+r*math.cos(TAU*k/n), zc+r*math.sin(TAU*k/n), .12) for k in range(n)]
            self.m.face("dial", pts)
            for k in range(n):
                a = TAU*k/n
                b = TAU*(k+1)/n
                self.m.face("gilt", [w.p(x+r*math.cos(a), zc+r*math.sin(a), .12), w.p(x+r*math.cos(b), zc+r*math.sin(b), .12),
                                     w.p(x+(r+.28)*math.cos(b), zc+(r+.28)*math.sin(b), .2),
                                     w.p(x+(r+.28)*math.cos(a), zc+(r+.28)*math.sin(a), .2)])
            for k in range(12):
                a = TAU*k/12
                q0, q1 = r*.82, r*.95
                wd = .09
                ca, sa = math.cos(a), math.sin(a)
                self.m.face("hand", [w.p(x+q0*ca-wd*sa, zc+q0*sa+wd*ca, .14), w.p(x+q1*ca-wd*sa, zc+q1*sa+wd*ca, .14),
                                     w.p(x+q1*ca+wd*sa, zc+q1*sa-wd*ca, .14), w.p(x+q0*ca+wd*sa, zc+q0*sa-wd*ca, .14)])
            for ang, ln, wd in ((math.radians(90-(10*30+10*.5)), r*.55, .14), (math.radians(90-10*6), r*.82, .09)):
                ca, sa = math.cos(ang), math.sin(ang)
                self.m.face("hand", [w.p(x-wd*sa, zc+wd*ca, .16), w.p(x+ln*ca-wd*sa, zc+ln*sa+wd*ca, .16),
                                     w.p(x+ln*ca+wd*sa, zc+ln*sa-wd*ca, .16), w.p(x+wd*sa, zc-wd*ca, .16)])

    def corner_turrets(self, c, half, z0, z1, s, cap):
        for sx in (-1, 1):
            for sy in (-1, 1):
                q = (c[0]+sx*(half-s), c[1]+sy*(half-s))
                self.m.box("stone", q, (1, 0), s, s, z0, z1)
                self.m.box("trim", q, (1, 0), s+.2, s+.2, z1, z1+.4)
                self.m.pyramid("trim", q, s*.8, z1+.4, z1+.4+cap)
                self.pinnacles += 1

    def tower(self):
        sh = self.fit["shaft"]
        c = (sh["cu"], sh["cv"])
        m = self.m
        # terrace roof inside the shaft attic, and corner turrets of the crown (measured peaks ~143-144)
        m.face("terrace", [(x, y, sh["roof"]) for x, y in self.square(c, sh["half"]-.4)])
        self.corner_turrets(c, sh["half"]+.1, sh["top"], 139.6, 1.5, 4.0)
        self.stage(c, 8.3, sh["roof"]-.5, 151.5, "plain")
        m.box("trim", c, (1, 0), 10.7, 10.7, 151.5, 152.6)                     # balcony slab (measured 10.6-10.9)
        for i in range(4):
            ring = self.square(c, 10.7)
            w = Facade(m, ring[i], ring[(i+1) % 4])
            self.crown(w, 0, w.L, 152.6, 20, big=False)
        self.stage(c, 8.45, 152.6, 163.8, "arcade")
        m.box("trim", c, (1, 0), 9.2, 9.2, 163.8, 164.7)                       # cornice (measured 9.23 at 164)
        self.stage(c, 8.5, 164.7, 170.3, "plain")
        for i in range(4):
            ring = self.square(c, 8.5)
            w = Facade(m, ring[i], ring[(i+1) % 4])
            self.crown(w, 0, w.L, 170.3, 50, big=True)
        self.corner_turrets(c, 8.7, 170.3, 173.2, .9, 2.2)
        self.stage(c, 5.4, 170.3, 182.2, "clock")
        self.dial(c, 5.4, 177.3, 3.15)                                          # 6.3 m dials
        m.box("trim", c, (1, 0), 6.4, 6.4, 182.2, 183.6)                       # cornice (measured 6.3-6.5)
        self.corner_turrets(c, 6.4, 183.6, 185.2, .55, 1.6)
        m.frustum("copper", c, 6.0*math.sqrt(2), 3.1*math.sqrt(2), 183.6, 188.2, 4, math.pi/4)
        m.frustum("copper", c, 3.1*math.sqrt(2), 3.1*math.sqrt(2), 188.2, 189.4, 4, math.pi/4)
        m.frustum("gilt", c, 3.9, 3.9, 189.4, 190.4, 16)                       # ring measured 3.9 at 190
        m.frustum("copper", c, 3.3, 2.6, 190.4, 196.8, 8, math.pi/8)
        m.frustum("spire", c, 2.4, 2.3, 196.8, 216.0, 8, math.pi/8)
        m.frustum("spire", c, 2.3, 1.5, 216.0, 217.5, 8, math.pi/8)
        m.frustum("spire", c, 1.5, 1.3, 217.5, 228.0, 8, math.pi/8)
        m.frustum("spire", c, 1.3, .85, 228.0, 229.5, 8, math.pi/8)
        m.frustum("spire", c, .85, .7, 229.5, 234.5, 8, math.pi/8)
        m.frustum("gilt", c, .7, .02, 234.5, 238.6, 8, math.pi/8, cap=True)
        for z in (205.0, 222.0):                                                 # spire bands
            m.frustum("gilt", c, 2.55 if z < 216 else 1.6, 2.55 if z < 216 else 1.6, z, z+.7, 8, math.pi/8)
        # rooftop masts on the terrace (photo: antenna cluster)
        rng = Random(7)
        for k in range(10):
            q = (c[0]+rng.uniform(-14, 14), c[1]+rng.uniform(-14, 14))
            if max(abs(q[0]-c[0]), abs(q[1]-c[1])) < 9.5:
                continue
            m.box("metal", q, (1, 0), .08, .08, sh["roof"], sh["roof"]+rng.uniform(3, 7))

    def build(self):
        for b in self.fit["blocks"]:
            self.block(b)
        self.tower()


def replace_context(scene, outline):
    removed = {}
    for name, margin in CONTEXT:
        ob = scene.objects.get(name)
        if ob is None:
            continue
        mw = ob.matrix_world
        mesh = ob.data.copy()
        bm = bmesh.new()
        bm.from_mesh(mesh)
        kill = [f for f in bm.faces if inside(outline, *(mw@f.calc_center_median()).xy, margin)]
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        ob.data = mesh
        removed[name] = len(kill)
        if name == "Warsaw | Architectural relief" and "Relief faces" in scene:
            scene["Relief faces"] = len(mesh.polygons)
    return removed


def build(scene, folder, settings):
    fit = json.loads((folder/settings["file"]).read_text())
    gone = []
    for name in OLD:
        ob = scene.objects.get(name)
        if ob is not None:
            gone.append(name)
            bpy.data.objects.remove(ob, do_unlink=True)
    removed = replace_context(scene, [tuple(p) for p in fit["outline"]])
    b = Builder(fit)
    b.build()
    obj = b.m.commit(scene.collection, fit["frame"])
    obj["evidence"] = "2025 LiDAR plateaus, roof heights, shaft planes and tower stage widths (Palace_fit.json)."
    obj["inferred"] = "Bay and floor rhythm, windows, lesenes, cornices, attics, pinnacles, arcades, dials, finishes."
    scene["Palace v2 faces"] = len(obj.data.polygons)
    scene["Palace v2 windows"] = b.windows
    print(f"Palace v2: {len(fit['blocks'])} plateaus, {b.windows} windows, {b.pinnacles} pinnacles, "
          f"{len(obj.data.polygons)} faces; removed {gone} and context {removed}", flush=True)


def verify(scene):
    obj = scene.objects[NAME]
    n = len(obj.data.polygons)
    assert n == scene["Palace v2 faces"] and n > 50000, n
    assert all(o not in scene.objects for o in OLD)
    zs = [v.co.z for v in obj.data.vertices]
    assert 238 < max(zs) < 239.5 and min(zs) > -3, (min(zs), max(zs))
    print(f"Palace v2 verified: {n} faces, top {max(zs):.1f} m", flush=True)
