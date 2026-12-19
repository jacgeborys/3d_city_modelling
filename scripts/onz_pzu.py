"""PZU Tower at al. Jana Pawla II 24 / Grzybowska, from PZU_fit.json (onz_pzu_fit.py).
Works only on a new variant of the verified Central v2 scene (called from onz_context_render.py).
Measured: drum circle, slab planes, floor pitch and phase, roof, box, skylight and crown levels, podium.
Inferred: interiors and blinds, mullion profiles, loggia braces, rooftop plant, fins and boom.
"""
import json
import math
from pathlib import Path
from random import Random
import bpy
import bmesh
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
from onz_q22 import Wall, Z, surface
from onz_landmarks import Parts

NAME = "PZU Tower | Jana Pawla II 24"
CONTEXT = (("Context | BDOT10k footprints", .6), ("Warsaw | Architectural relief", 1.0))
INTERIORS = (("dark", .22), ("olive", .18), ("umber", .16), ("blind", .2), ("slate", .12),
             ("lit", .04), ("rust", .04), ("moss", .04))


def finishes():
    items = {}

    def add(key, rgb, rough=.4, metal=.2, glow=0):
        mat = surface(key, rgb, rough, metal, glow)
        mat.name = "PZU | "+key
        items[key] = mat
        return mat
    add("spandrel", (.31, .38, .46), .16, .74)
    add("spandrel2", (.34, .4, .47), .19, .7)       # light enamelled aluminium, sky-tinted
    add("mullion", (.62, .64, .65), .3, .5)
    add("reveal", (.2, .22, .23), .45, .5)
    add("ceiling", (.42, .42, .4), .8, 0, .02)
    add("floor", (.1, .095, .09), .8, 0)
    add("dark", (.018, .021, .022), .7, 0)
    add("olive", (.075, .07, .045), .7, 0)
    add("umber", (.12, .085, .06), .7, 0)
    add("blind", (.34, .3, .23), .8, 0, .03)
    add("slate", (.2, .23, .25), .8, 0, .02)
    add("lit", (.55, .5, .4), .8, 0, .35)
    add("rust", (.3, .1, .06), .8, 0)
    add("moss", (.1, .17, .09), .8, 0)
    add("louvre", (.55, .57, .57), .35, .55)
    add("cladding", (.5, .52, .52), .42, .45)
    add("screen", (.012, .014, .016), .25, .3)
    add("steel", (.58, .6, .62), .35, .7)
    add("deck", (.21, .2, .185), .85, .05)
    add("roof", (.16, .16, .155), .9, 0)
    add("cooler", (.62, .63, .62), .4, .4)
    add("fan", (.03, .03, .032), .5, .3)
    add("generator", (.75, .52, .04), .45, .1)
    add("canopy", (.02, .07, .3), .3, .3)
    add("stone", (.4, .39, .36), .7, 0)
    add("dome", (.8, .82, .82), .3, 0)
    for i, (r, f, colour) in enumerate(((.06, .30, (.46, .58, .62)), (.07, .36, (.43, .57, .62)),
                                        (.065, .42, (.41, .56, .6)), (.08, .33, (.48, .6, .64)))):
        m = add("lite"+str(i), colour, r, 1)
        tree = m.node_tree
        trans = tree.nodes.new("ShaderNodeBsdfTransparent")
        trans.inputs[0].default_value = (.78, .86, .86, 1)
        mix = tree.nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value = f
        tree.links.new(trans.outputs[0], mix.inputs[1])
        tree.links.new(tree.nodes["Principled BSDF"].outputs[0], mix.inputs[2])
        tree.links.new(mix.outputs[0], tree.nodes["Material Output"].inputs[0])
    return items


class Tower:
    def __init__(self, s, fit):
        self.s, self.fit = s, fit
        f = fit["frame"]
        self.c, self.ua, self.va = Vector((*f["centre"], 0)), Vector((*f["u"], 0)), Vector((*f["v"], 0))
        self.rng = Random(24024)
        p = fit["floor_pitch"]
        self.pitch = p
        self.g0 = fit["spandrel_phase"]+p/2-fit["glass"]/2     # glass sill of band k=0
        self.glass = fit["glass"]

    def P(self, u, v, z=0):
        return self.c+self.ua*u+self.va*v+Z*z

    def band(self, k):
        z0 = self.g0+k*self.pitch
        return z0, z0+self.glass

    def interior(self):
        r, acc = self.rng.random(), 0
        for key, w in INTERIORS:
            acc += w
            if r < acc:
                return key
        return "dark"

    def window(self, w, x0, x1, z0, z1, inset=.06, depth=.75):
        s, q = self.s, w.p
        lite = "lite"+str(self.rng.randrange(4))
        s.quad("reveal", q(x0, z0, 0), q(x1, z0, 0), q(x1, z0, -inset), q(x0, z0, -inset))
        s.quad("reveal", q(x0, z1, -inset), q(x1, z1, -inset), q(x1, z1, 0), q(x0, z1, 0))
        s.quad("floor", q(x0, z0, -inset), q(x1, z0, -inset), q(x1, z0, -depth), q(x0, z0, -depth))
        s.quad("ceiling", q(x0, z1, -depth), q(x1, z1, -depth), q(x1, z1, -inset), q(x0, z1, -inset))
        inner = self.interior()
        if inner not in ("blind", "lit") and self.rng.random() < .4:
            cut = z1-(z1-z0)*self.rng.uniform(.18, .9)      # blind lowered part-way
            w.panel(self.rng.choice(("blind", "blind", "slate")), x0, x1, cut, z1, -depth+.08)
            w.panel(inner, x0, x1, z0, cut, -depth)
        else:
            w.panel(inner, x0, x1, z0, z1, -depth)
        w.panel(lite, x0, x1, z0, z1, -inset)
        s.count += 1

    def spandrel(self, w, n, z0, z1):
        """Enamelled glass spandrels, one per bay, with slight random tilt so reflections break up."""
        for i in range(n):
            tilt = self.rng.uniform(-.012, .012)
            w.panel(self.rng.choice(("spandrel", "spandrel2")), w.w*i/n, w.w*(i+1)/n, z0, z1, -tilt/2, tilt)

    def facade(self, a, b, k0, k1, zlo, zhi, bays=None, end_mullion=True):
        w = Wall(self.s, a, b)
        n = bays or max(1, round(w.w/self.fit["bay"]))
        bw = w.w/n
        prev = zlo
        for k in range(k0, k1+1):
            z0, z1 = self.band(k)
            if z0 < zlo+.25 or z1 > zhi-.2:
                continue
            self.spandrel(w, n, prev, z0)
            for i in range(n):
                self.window(w, i*bw, (i+1)*bw, z0, z1)
            w.bar("mullion", 0, w.w, z0, z0, .025, .045, .05)
            w.bar("mullion", 0, w.w, z1, z1, .025, .045, .05)
            prev = z1
        self.spandrel(w, n, prev, zhi)
        for i in range(n+(1 if end_mullion else 0)):
            w.bar("mullion", i*bw, i*bw, zlo, zhi, .035, .06, .07)
        return w

    def parapet(self, a, b, z0, z1, z2, setback=.45):
        """Solid band z0..z1 flush, upper step z1..z2 set back, coping on top."""
        w = Wall(self.s, a, b)
        w.panel("spandrel", 0, w.w, z0, z1, 0)
        self.s.quad("spandrel", w.p(0, z1, 0), w.p(w.w, z1, 0), w.p(w.w, z1, -setback), w.p(0, z1, -setback))
        w.panel("spandrel", 0, w.w, z1, z2, -setback)
        self.s.quad("mullion", w.p(0, z2, -setback), w.p(w.w, z2, -setback), w.p(w.w, z2, -setback-.5), w.p(0, z2, -setback-.5))
        w.bar("mullion", 0, w.w, z1, z1, .02, .06, .06)
        return w

    def loggia(self, a, b, z0, z1, braces=True):
        """Top-floor loggia: recessed glazing, ledge, roof fascia and V braces on the outer plane."""
        s = self.s
        w = Wall(s, a, b)
        r, top = -1.25, z1-.75
        w.panel("stone", 0, w.w, z0-.35, z0, .04)
        s.quad("deck", w.p(0, z0, .04), w.p(w.w, z0, .04), w.p(w.w, z0, r), w.p(0, z0, r))
        s.quad("ceiling", w.p(0, top, r), w.p(w.w, top, r), w.p(w.w, top, .04), w.p(0, top, .04))
        w.panel("spandrel", 0, w.w, top, z1, .06)
        n = max(1, round(w.w/self.fit["bay"]))
        for i in range(n):
            x0, x1 = w.w*i/n, w.w*(i+1)/n
            w.panel(self.interior(), x0, x1, z0, top, r-.7)
            w.panel("lite"+str(self.rng.randrange(4)), x0, x1, z0, top, r)
            w.bar("mullion", x0, x0, z0, top, r+.03, .05, .06)
            s.count += 1
        if braces:
            m = max(1, round(w.w/7.2))
            for i in range(m+1):
                x = w.w*i/m
                w.bar("steel", x, x, z0, top, -.1, .32, .32)
            for i in range(m):
                x0, x1 = w.w*i/m, w.w*(i+1)/m
                xm = (x0+x1)/2
                w.bar("steel", x0, xm, top-.1, z0+.15, -.1, .22, .26)
                w.bar("steel", xm, x1, z0+.15, top-.1, -.1, .22, .26)
        return w

    def deck(self, key, pts, z):
        loop = [Vector((p.x, p.y, z)) for p in pts]
        for tri in tessellate_polygon([loop]):
            self.s.tri(key, *(loop[i] for i in tri))

    def box(self, key, u0, u1, v0, v1, z0, z1):
        c = [self.P(u0, v0), self.P(u1, v0), self.P(u1, v1), self.P(u0, v1)]
        for i in range(4):
            a, b = c[i], c[(i+1) % 4]
            self.s.quad(key, a+Z*z0, b+Z*z0, b+Z*z1, a+Z*z1)
        self.s.quad(key, *(p+Z*z1 for p in c))


def ccw(pts):
    area = sum(a.x*b.y-b.x*a.y for a, b in zip(pts, pts[1:]+pts[:1]))
    return pts if area > 0 else pts[::-1]


def inside(poly, x, y, margin):
    hit = False
    for (ax, ay), (bx, by) in zip(poly, poly[1:]+poly[:1]):
        if (ay > y) != (by > y) and x < ax+(y-ay)*(bx-ax)/(by-ay):
            hit = not hit
        dx, dy = bx-ax, by-ay
        t = max(0, min(1, ((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy)))
        if math.hypot(x-ax-t*dx, y-ay-t*dy) < margin:
            return True
    return hit


def prepare(scene, fit):
    assert "PZU panes" not in scene and "ONZ landmark study" in scene
    poly = [tuple(p) for p in fit["footprint"]]
    removed = {}
    for name, margin in CONTEXT:
        ob = scene.objects[name]
        mw = ob.matrix_world
        mesh = ob.data.copy()
        bm = bmesh.new()
        bm.from_mesh(mesh)
        kill = [f for f in bm.faces if inside(poly, *(mw@f.calc_center_median()).xy, margin)]
        assert kill, name
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        ob.data = mesh
        removed[name] = len(kill)
        if name == "Warsaw | Architectural relief":
            assert scene["Relief faces"]-len(kill) == len(mesh.polygons)
            scene["Relief faces"] = len(mesh.polygons)     # keeps onz_context_render.verify consistent
    return removed


def build(scene, folder, settings):
    fit = json.loads((folder/settings["fit"]).read_text())
    fit.update(settings.get("override", {}))      # photo-review refinements, recorded in the manifest
    assert abs(fit["floor_pitch"]-3.298) < .01 and 19.2 < fit["circle"]["r"] < 19.6
    removed = prepare(scene, fit)
    group = bpy.data.collections.new(NAME)
    scene.collection.children.link(group)
    s = Parts(finishes(), group)
    s.rng.seed(24)
    t = Tower(s, fit)
    P = t.P
    pod, slab_top, drum_top = fit["podium_top"], fit["slab_roof"], fit["drum_roof"]
    loggia = fit["loggia"]
    cu, cv = fit["circle"]["centre_uv"]
    r = fit["circle"]["r"]
    east_u, b_east, b_south, north = 9.4, 20.5, -13.0, -2.5
    (swu, swv), (seu, sev), _, (nwu, _) = fit["slab_uv"]
    # Drum: CCW arc from the east tangent (u = 20.5) over the north to the west junction.
    a0 = -math.acos((b_east-cu)/r)
    a1 = math.atan2(north-cv, -math.sqrt(r*r-(north-cv)**2))+2*math.pi
    n = round((a1-a0)*r/fit["bay"])
    arc = [(cu+r*math.cos(a0+(a1-a0)*i/n), cv+r*math.sin(a0+(a1-a0)*i/n)) for i in range(n+1)]
    k_drum, k_slab = 25, 23
    z_par = t.band(k_drum)[1]+.35
    for i, ((u0, v0), (u1, v1)) in enumerate(zip(arc, arc[1:])):
        t.facade(P(u0, v0), P(u1, v1), 3, k_drum, pod, z_par, bays=1, end_mullion=i == n-1)
        t.parapet(P(u0, v0), P(u1, v1), z_par, drum_top-1.4, drum_top+.25)
    # Straight east continuation of the drum shell and the stepped wing B below it.
    t.facade(P(b_east, b_south), P(b_east, arc[0][1]), 3, k_slab, pod, loggia-.35)
    t.loggia(P(b_east, b_south), P(b_east, arc[0][1]), loggia, fit["slab_roof"]+.35)
    t.parapet(P(b_east, b_south), P(b_east, arc[0][1]), slab_top+.35, drum_top-1.4, drum_top+.25)
    t.facade(P(east_u, b_south), P(b_east, b_south), 3, k_slab, 34.6, loggia-.35)
    t.loggia(P(east_u, b_south), P(b_east, b_south), loggia, slab_top+.35)
    # Slab A: west, south, east faces with the V-braced loggia; north return as the louvred spine.
    walls = [((nwu, north), (swu, swv)), ((swu, swv), (seu, sev)), ((seu, sev), (east_u, b_south))]
    for (u0, v0), (u1, v1) in walls:
        low = 34.6 if u0 > 0 and u1 > 0 else pod
        t.facade(P(u0, v0), P(u1, v1), 3, k_slab, low, loggia-.35)
        t.loggia(P(u0, v0), P(u1, v1), loggia, slab_top+.35)
    for cu_, cv_ in ((nwu, north), (swu, swv), (seu, sev)):     # light corner frames of the slab
        c0 = P(cu_, cv_)
        s.beam("mullion", c0+Z*pod, c0+Z*(loggia-.35), .55, .55)
    spine = Wall(s, P(arc[-1][0], north), P(nwu, north))
    spine.panel("cladding", 0, spine.w, pod, slab_top+.35, -.25)
    for i in range(int((slab_top-pod)/.42)):
        z = pod+.3+i*.42
        spine.bar("louvre", 0, spine.w, z, z, -.08, .3, .05)
    # Drum wall above the slab and wing roofs.
    for (u0, v0), (u1, v1), z0 in [((east_u, north), (arc[-1][0], north), slab_top),
                                   ((b_east, north), (east_u, north), slab_top+.35)]:
        Wall(s, P(u0, v0), P(u1, v1)).panel("spandrel", 0, (P(u0, v0)-P(u1, v1)).length, z0, drum_top+.25, 0)
    # Roof decks.
    t.deck("roof", [P(*q) for q in arc]+[P(b_east, north)], drum_top-.6)
    t.deck("roof", [P(swu, swv), P(seu, sev), P(east_u, north), P(nwu, north)], slab_top)
    t.deck("roof", [P(east_u, b_south), P(b_east, b_south), P(b_east, north), P(east_u, north)], slab_top+.3)
    # Lower block between slab and the retained 11-storey wing.
    bx = fit["se_block"]
    for (u0, v0), (u1, v1) in [((bx["uv"][0], bx["uv"][2]), (bx["uv"][1], bx["uv"][2]))]:
        t.facade(P(u0, v0), P(u1, v1), 3, 9, pod, bx["top"])
    t.deck("roof", [P(bx["uv"][0], bx["uv"][2]), P(bx["uv"][1], bx["uv"][2]),
                    P(bx["uv"][1], bx["uv"][3]), P(bx["uv"][0], bx["uv"][3])], bx["top"])
    podium(t, fit)
    crown(t, fit)
    ob = s.commit(NAME, "PZU_2025_all.csv (2025 LiDAR class 6): drum circle r=%.2f, slab planes, floor pitch %.3f, roof, box and crown levels. "
                  "BDOT10k 99279 podium. 2022 z21 obliques for bay width, glass height and crown layout." % (r, fit["floor_pitch"]))
    ob["inferred"] = fit["limitations"]
    ob["address"] = "al. Jana Pawla II 24, Warszawa"
    ob["survey_peak"] = fit["survey_peak"]
    scene["PZU panes"] = s.count
    scene["PZU faces"] = len(ob.data.polygons)
    scene["PZU fit"] = settings["fit"]
    scene["PZU replaced context faces"] = sum(removed.values())
    bpy.context.view_layer.update()
    print("Details PZU", s.count, "lites,", len(ob.data.polygons), "faces,", n, "drum bays, removed", removed, flush=True)
    verify(scene)


def podium(t, fit):
    s = t.s
    pts = ccw([Vector((*p, 0)) for p in fit["footprint"]])
    top, par = fit["podium_top"], fit["podium_parapet"]
    west = -t.ua
    for a, b in zip(pts, pts[1:]+pts[:1]):
        if (b-a).length < .6:
            continue
        w = Wall(s, a, b)
        n = max(1, round(w.w/1.61))
        for i in range(n):
            x0, x1 = w.w*i/n, w.w*(i+1)/n
            w.panel(t.interior() if t.rng.random() < .5 else "dark", x0, x1, .1, 4.5, -.9)
            w.panel("lite"+str(t.rng.randrange(4)), x0, x1, .1, 4.5, -.08)
            w.bar("mullion", x0, x0, .1, 4.5, -.04, .07, .09)
            s.count += 1
        plaza = w.normal.dot(west) > .6 or w.normal.dot(-t.va) > .6
        w.panel("canopy" if plaza else "spandrel", 0, w.w, 4.5, 5.4, .9 if plaza else 0)
        if plaza:
            s.quad("ceiling", w.p(0, 4.5, 0), w.p(w.w, 4.5, 0), w.p(w.w, 4.5, .9), w.p(0, 4.5, .9))
        w.panel("spandrel", 0, w.w, 5.4, 6.4, 0)
        for i in range(n):
            t.window(w, w.w*i/n, w.w*(i+1)/n, 6.4, 10.2)
        w.panel("spandrel", 0, w.w, 10.2, par, 0)
        for i in range(n+1):
            w.bar("mullion", w.w*i/n, w.w*i/n, 5.4, par, .035, .06, .07)
    t.deck("deck", pts, top)


def crown(t, fit):
    s, P = t.s, t.P
    u0, u1, v0, v1 = fit["box"]["uv"]
    top, slab = fit["box"]["top"], fit["slab_roof"]
    # Penthouse box, ribbed cladding and the two dark display squares.
    t.box("cladding", u0, u1, v0, v1, slab, top)
    sides = [(P(u0, v0), P(u1, v0)), (P(u1, v0), P(u1, v1)), (P(u1, v1), P(u0, v1)), (P(u0, v1), P(u0, v0))]
    for k, (a, b) in enumerate(sides):
        w = Wall(s, a, b)
        for i in range(1, int(w.w/.9)):
            w.bar("louvre", i*.9, i*.9, slab+.2, top-.2, .03, .06, .04)
        w.bar("steel", 0, w.w, top-.15, top-.15, .05, .2, .3)
        if k in (1, 3):     # east and west faces
            m = w.w/2
            w.panel("screen", m-3.3, m+3.3, slab+1.3, slab+7.8, .08)
    # Dry coolers, fan discs and the generator container on the box.
    for i in range(4):
        vv = -13.5+i*2.3
        t.box("cooler", -8.0, 3.0, vv, vv+1.8, top, top+1.65)
        for j in range(5):
            for side in (0, 1):
                c = P(-7.0+j*2.2, vv+.45+side*.9, top+1.67)
                s.disk(lambda rr, a, z, c=c: c+Vector((rr*math.cos(a), rr*math.sin(a), 0)), .38, 0, "fan", 16)
    t.box("generator", 4.0, 7.2, -20.5, -15.5, top, top+2.4)
    # Sloped skylight over the drum, side glazing and mullions.
    sk = fit["skylight"]
    zt = lambda v: sk["z_at_v0"]+sk["slope"]*v
    su0, su1 = sk["u"]
    sv0, sv1 = sk["v"]
    base = fit["drum_roof"]-.6
    hi0, hi1, lo0, lo1 = P(su0, sv0, zt(sv0)), P(su1, sv0, zt(sv0)), P(su0, sv1, zt(sv1)), P(su1, sv1, zt(sv1))
    s.quad("lite1", lo0, lo1, hi1, hi0)
    s.quad("dark", lo0+Z*-.4, lo1+Z*-.4, hi1+Z*-.4, hi0+Z*-.4)
    s.count += 1
    for uu in (su0, su1):
        s.quad("lite2", P(uu, sv0, base), P(uu, sv1, base), P(uu, sv1, zt(sv1)), P(uu, sv0, zt(sv0)))
    s.quad("lite3", P(su0, sv1, base), P(su1, sv1, base), lo1, lo0)
    nb = round((su1-su0)/1.6)
    for i in range(nb+1):
        uu = su0+(su1-su0)*i/nb
        s.beam("steel", P(uu, sv0, zt(sv0)+.05), P(uu, sv1, zt(sv1)+.05), .07)
    for j in range(8):
        vv = sv0+(sv1-sv0)*j/7
        s.beam("steel", P(su0, vv, zt(vv)+.05), P(su1, vv, zt(vv)+.05), .06)
    # Fin canopy on a frame at the crown level, and the diagonal lattice boom.
    zc = fit["crown_top"]
    for uu in (su0, su1):
        s.beam("steel", P(uu, -2.0, zc), P(uu, sv1-.5, zc), .3, .45)
        s.beam("steel", P(uu, -2.0, top), P(uu, -2.0, zc), .3)
        s.beam("steel", P(uu, sv1-.5, zt(sv1-.5)), P(uu, sv1-.5, zc), .25)
    for vv in (-2.0, 6.0, sv1-.5):
        s.beam("steel", P(su0, vv, zc), P(su1, vv, zc), .25, .35)
    for j in range(8):
        vv = -1.0+j*1.95
        a, b = P(su0+.4, vv, zc-.2), P(su1-.4, vv, zc-.2)
        tilt = t.va*.55+Z*-.95
        s.quad("louvre", a, b, b+tilt, a+tilt)
    a, b = P(-9.5, 15.5, base+1.0), P(7.5, -4.0, fit["survey_peak"]-1.4)
    side = (b-a).cross(Z).normalized()*.9
    chords = [a+side, a-side, a+Z*1.3]
    ends = [b+side, b-side, b+Z*1.3]
    for p, q in zip(chords, ends):
        s.beam("steel", p, q, .16)
    m = 14
    for i in range(m):
        f0, f1 = i/m, (i+1)/m
        for x, y in ((0, 1), (1, 2), (2, 0)):
            s.beam("steel", chords[x].lerp(ends[x], f0), chords[y].lerp(ends[y], f1), .08)
    # Slab roof skylight domes along the west parapet.
    for vv in (-24, -19, -14, -9):
        t.box("dome", -16.8, -15.6, vv, vv+1.6, slab, slab+.65)


def verify(scene):
    ob = scene.objects[NAME]
    assert not ob.hide_render and not ob.hide_get()
    assert scene["PZU panes"] == ob["lites"] > 2000
    assert len(ob.data.polygons) == scene["PZU faces"] and not ob.data.validate()
    pts = [ob.matrix_world@Vector(c) for c in ob.bound_box]
    for axis, loc in enumerate((-34.76, 381.22)):
        assert min(q[axis] for q in pts) < loc < max(q[axis] for q in pts)
    assert abs(max(q.z for q in pts)-ob["survey_peak"]) < 1.0
    print("Verified packed PZU Tower,", scene["PZU panes"], "lites,", scene["PZU replaced context faces"], "context faces replaced", flush=True)
