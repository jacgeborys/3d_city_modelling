"""Corrections to single buildings and LiDAR roofs, applied in memory before city_real.apply (Blender; used by city_aerials, city_ref_render, city_flyover).

roofs():   surfaces from city_lidar_roofs.py replace the generic roofs in the centre, coloured with the 2025 orthophoto.
trinity(): Holy Trinity church, pl. Malachowskiego. Radii and heights: LiDAR profile. Windows, porticos, lantern: 2022 obliques.
msn():     Museum of Modern Art. Outline and height: LiDAR. Blank white walls, the few windows, strip and colonnade: three 2024-2026 photos (Commons), positions within about 2 m.
skysawa(): its panes were blue mirrors; the obliques show near-black glass with a green cast.
"""
import json, math
import bpy
import numpy as np
import city_build as C
from city_build import D, N, material, mix, night, ramp, scale, split, vec
from city_palace_top import Facade, Top
from onz_q22 import surface


def sink(inside, names=("City | walls", "City | trim", "City | detail boxes", "City | roofs"), low=-2.5):
    """Move whole faces (or boxes) whose centre passes the test far below the ground."""
    n = 0
    for k in names:
        me = bpy.data.objects[k].data; v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3)
        if k == "City | roofs": s = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("loop_total", s)
        else: q = 8 if "boxes" in k else 4; s = np.full(len(v) // q, q)
        st = np.r_[0, np.cumsum(s)[:-1]]; c = np.add.reduceat(v, st) / s[:, None]; hit = inside(c) & (c[:, 2] > low); v[np.repeat(hit, s), 2] = -300; me.vertices.foreach_set("co", v.ravel()); me.update(); n += int(hit.sum())
    return n


def photo(x, y):
    """2025 orthophoto: 0.2 m in the centre, 0.4 m in the rest of the LiDAR area, the older sheets outside."""
    c = C.aerial(x, y)
    for k in ("roof_photo", "roof_near"):
        J = json.loads((D / (k + ".json")).read_text()); u, v = (x - J["x0"]) / J["w"], (y - (J["y1"] - J["h"])) / J["h"]; n = N.node("ShaderNodeTexImage", [vec(u, v, 0.)], image=C.image(k + ".jpg"), extension="EXTEND"); c = mix(((u - .5).abs() < .498) * ((v - .5).abs() < .498), c, N(n.outputs[0]))
    return c


def roof_mat():
    m, put = material("Real | lidar roof"); x, y, z = split(N(N.node("ShaderNodeNewGeometry").outputs["Position"])); c = C.rich(photo(x, y), .95); g = split(c)[1]; f = N(N.node("ShaderNodeTexNoise", {"Vector": vec(x, y, z), "Scale": .5, "Detail": 5.}).outputs[0])
    c = scale(c, ramp(g, .05, .50, .50, .42) * ramp(f, .3, .7, .88, 1.10)); own = C.attr("tint", "Color"); r = split(own)[0]      # Old Town: clean tile or sheet metal in the colour of each roof instead of the blurred photo
    p = N(N.node("ShaderNodeTexNoise", {"Vector": vec(x, y, z), "Scale": 2.2, "Detail": 3.}).outputs[0]); tile = scale(own, ramp(f, .3, .7, .74, 1.24) * ramp(p, .3, .7, .80, 1.18) * (1 - .20 * ((z * 3.4).fract() < .24)))
    return put(Base_Color=mix(r > .001, c, tile), Roughness=.8)


KEEP = [58583]                                                                   # Copper-Roof Palace: the hipped roofs of the city model are better than the crumpled LiDAR surface


def roofs(m):
    Z = np.load(D / ("lidar_roofs_v2.npz" if (D / "lidar_roofs_v2.npz").exists() else "lidar_roofs.npz")); key = lambda c: set(map(tuple, np.round(c * 20).astype(int).tolist())); gone = key(Z["gone"]); seen = set(); L_ = np.load(D / "buildings.npz"); own = np.isin(L_["rb"], np.flatnonzero(np.isin(L_["fid"], KEEP))); gone -= key((np.add.reduceat(L_["rv"], np.r_[0, np.cumsum(L_["rn"])[:-1]]) / L_["rn"][:, None])[own])
    def hit(c): q = [tuple(k) for k in np.round(c * 20).astype(int).tolist()]; h = np.fromiter((k in gone for k in q), bool, len(q)); seen.update(k for k, j in zip(q, h) if j); return h
    n = sink(hit, ("City | roofs",)); ok = np.zeros(Z["gi"].max() + 1, bool); ok[Z["gi"][[tuple(q) in seen for q in np.round(Z["gone"] * 20).astype(int).tolist()]]] = True      # buildings replaced by a landmark have no old roof: skip them
    old = set(map(tuple, np.round(Z["parts"][:, :2] * 20).astype(int).tolist())); top = float(Z["parts"][:, 2].min()); low = sink(lambda c: (c[:, 2] > top) & np.fromiter((tuple(q) in old for q in np.round(c[:, :2] * 20).astype(int).tolist()), bool, len(c)), ("City | walls", "City | trim", "City | detail boxes")); print("SPECIAL old gables and chimneys", low, "of", len(Z["parts"]))
    t = Z["t"][ok[Z["ti"]]]; r = C.mesh("Real | lidar roofs", Z["v"], np.full(len(t), 3), t, [m]); C.face_attr(r, "tint", Z["tint"][ok[Z["ti"]]] ** (1 / 2.2) if "tint" in Z.files else np.zeros((len(t), 3)), True); w = Z["w"][ok[Z["wi"]]]; o = C.mesh("Real | roof edges", w.reshape(-1, 3), np.full(len(w), 4), mats=[bpy.data.materials["City | detail"]]); C.face_attr(o, "tone", __import__("city_colours").tone(np.maximum(Z["wc"][ok[Z["wi"]]].astype(float), .01), 1.12, .22), True); print("SPECIAL roofs: old polygons", n, "of", len(gone), "roofs skipped", int((~ok).sum()), "new triangles", len(t), flush=True)


def finish(m, name):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in m.P], [], m.F); [me.materials.append(q) for q in m.mats.values()]; me.polygons.foreach_set("material_index", m.M); me.update(); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


def trinity():
    c = (895.33, 640.48); n = sink(lambda q: np.hypot(q[:, 0] - c[0], q[:, 1] - c[1]) < 25); g = -1.5
    S = {k: surface("Trinity " + k, *v) for k, v in {"plaster": ((.62, .61, .58), .75), "line": ((.50, .49, .47), .8), "dome": ((.066, .050, .046), .42, .35), "rib": ((.10, .076, .066), .45, .35), "dark": ((.022, .026, .028), .15), "stone": ((.42, .44, .41), .7), "brown": ((.10, .052, .038), .5), "sheet": ((.15, .165, .16), .6), "gold": ((.75, .55, .16), .3, .9), "reveal": ((.40, .39, .37), .8)}.items()}
    m = Top(S); P = lambda r, a, z: (c[0] + r * math.cos(a), c[1] + r * math.sin(a), z); rad = math.radians
    prof = [(17.5, g), (17.5, 1.2)]                                             # rusticated drum
    for i in range(24): z = 1.2 + i * .9; prof += [(17.2, z), (17.2, z + .80), (17.08, z + .81), (17.08, z + .89)]
    m.lathe("plaster", c, prof + [(17.2, 22.8), (17.6, 22.9), (17.6, 23.2), (18.2, 23.4), (18.3, 23.8), (17.3, 24.0), (17.1, 24.4)], 96)
    m.lathe("dome", c, [(17.1, 24.4), (16.75, 25.2), (16.25, 26.5), (15.75, 27.9), (15.25, 29.0), (14.25, 30.6), (13.25, 31.9), (12.25, 32.9), (11.25, 33.7), (10.25, 34.4), (9.25, 35.0), (8.0, 35.5), (6.5, 36.1), (5.9, 36.3)], 96)
    d = [(17.12, 24.5), (16.27, 26.5), (15.27, 29.0), (13.27, 31.9), (11.27, 33.7), (8.0, 35.52), (6.2, 36.2)]
    for k in range(48):
        for (r0, z0), (r1, z1) in zip(d, d[1:]): m.bar("rib", P(r0, rad(k * 7.5), z0), P(r1, rad(k * 7.5), z1), .07)
    def disc(a, z, r, h=0., key="dark", R=17.24):                               # round, or arched when h > 0
        p = [(r * math.cos(t), z + h + r * math.sin(t)) for t in np.linspace(0, math.pi if h else 2 * math.pi, 13 if h else 25)[:None if h else -1]] + ([(-r, z), (r, z)] if h else []); T = (-math.sin(a), math.cos(a)); m.face(key, [(c[0] + math.sqrt(R * R - s * s) * math.cos(a) + s * T[0], c[1] + math.sqrt(R * R - s * s) * math.sin(a) + s * T[1], w) for s, w in p])
    for k in range(12): disc(rad(30 * k), 20.2, 1.6, key="line", R=17.23); disc(rad(30 * k), 20.2, 1.25, R=17.27)
    for k in range(4):
        for s in (-13, 13): a = rad(75 + 90 * k + s); disc(a, 4.6, 1.75, 6.6, "line", 17.23); disc(a, 4.9, 1.35, 6.4, "dark", 17.27)
    m.lathe("stone", c, [(6.0, 36.2), (6.0, 37.0), (5.4, 37.2), (5.4, 38.0), (4.3, 38.1)], 32); m.lathe("dark", c, [(4.0, 38.0), (4.0, 47.0)], 24)
    for k in range(12):                                                         # lantern: glazing between twelve piers
        a = rad(30 * k); m.box("brown", P(4.15, a, 0)[:2], (-math.sin(a), math.cos(a)), .42, .35, 38.0, 47.0); [m.bar("stone", P(4.06, a + rad(q), 38), P(4.06, a + rad(q), 47), .06) for q in (10, 20)]
    for z in np.arange(39.5, 47, 1.5): m.lathe("stone", c, [(4.05, z), (4.05, z + .07)], 24)
    m.lathe("dome", c, [(4.2, 46.8), (5.6, 47.4), (5.7, 48.0), (5.0, 48.35), (4.9, 48.75), (4.2, 48.9), (4.1, 49.35), (3.4, 49.5), (3.3, 50.0), (2.6, 50.15), (2.5, 50.6), (1.7, 50.75), (1.6, 51.2), (.9, 51.7), (.5, 52.8), (.28, 54.2), (.2, 55.4)], 32)
    m.ball("gold", c, .42, 55.7, 12); m.bar("gold", (*c, 56), (*c, 58.6), .18); m.bar("gold", (c[0] - .75, c[1] - .43, 57.7), (c[0] + .75, c[1] + .43, 57.7), .18)
    for k, a in enumerate((30, 120, 210, 300)):                                 # four gabled porches, columns towards the square (north-west)
        a = rad(a); o, t = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)]); Q = lambda r, s, z: (*(np.array(c) + o * r + t * s), z); w, r0, r1, e, top = 7.0, 13., 23.0, 13.0, 16.4; porch = k == 1; rb = 19.3 if porch else r1
        ring = [Q(rb, -w, 0)[:2], Q(rb, w, 0)[:2]]; F = Facade(m, *ring); f = m.face
        for s, u in ((-w, -1), (w, 1)): W = Facade(m, *([Q(r0, s, 0)[:2], Q(rb, s, 0)[:2]][::-u])); W.panel("plaster", 0, W.L, g, e); [W.block("line", 0, W.L, z, z + .08, 0, .01) for z in np.arange(1, e, .9)]; 
        F.panel("plaster", 0, F.L, g, e); [F.block("line", 0, F.L, z, z + .08, 0, .01) for z in np.arange(1, e, .9)]
        if porch:
            m.prism("line", [Q(rb, -w, 0)[:2], Q(r1 + .4, -w, 0)[:2], Q(r1 + .4, w, 0)[:2], Q(rb, w, 0)[:2]], g, .3)
            for s in np.linspace(-6.2, 6.2, 6): m.lathe("plaster", Q(r1 - .7, s, 0)[:2], [(.75, .3), (.75, .7), (.58, .8), (.50, 10.6), (.62, 10.8), (.8, 11.2)], 16)
            m.prism("plaster", [Q(rb, -w, 0)[:2], Q(r1, -w, 0)[:2], Q(r1, w, 0)[:2], Q(rb, w, 0)[:2]], 11.2, e, bottom=True); F.opening("dark", F.L / 2 - 1.3, F.L / 2 + 1.3, .3, 6.5, .1)
        else: F.opening("dark", F.L / 2 - .9, F.L / 2 + .9, .2, 4.2, .1, d0=-.03, fill="plaster"); F.opening("dark", F.L / 2 - 1.1, F.L / 2 + 1.1, 5.6, 10.0, .1, arch=True, d0=-.03, fill="plaster")
        f("plaster", [Q(r1, -w, e), Q(r1, w, e), Q(r1, 0, top)]); G = Facade(m, Q(r1, -w, 0)[:2], Q(r1, w, 0)[:2]); G.block("plaster", -.3, G.L + .3, e - .5, e, 0, .35)
        for s in (-1, 1): p = [Q(r0, s * (w + .5), e - .1), Q(r1 + .5, s * (w + .5), e - .1), Q(r1 + .5, 0, top + .15), Q(r0, 0, top + .15)]; f("sheet", p if s < 0 else p[::-1]); m.bar("plaster", Q(r1 + .25, s * (w + .4), e - .15), Q(r1 + .25, 0, top), .4)
    finish(m, "Special | Holy Trinity"); print("SPECIAL Trinity: old faces", n, "new", len(m.F), flush=True)


def msn(roof):
    o = np.array([744.6, -31.8]); e, f = np.array([.934, .358]), np.array([-.358, .934]); W, L, g, top, band = 40.0, 103.3, -1.6, 25.9, 12.6
    def inside(q): d = q[:, :2] - o; a, b = d @ e, d @ f; return (a > -13) & (a < W + 1.2) & (b > -1.2) & (b < L + 5) & ((a > -1.2) | (b > L - 14))
    n = sink(inside); S = {k: surface("MSN " + k, *v) for k, v in {"white": ((.69, .69, .675), .7), "shade": ((.60, .60, .59), .8), "glass": ((.03, .045, .045), .08), "frame": ((.07, .075, .08), .5), "inside": ((.05, .05, .05), .8), "reveal": ((.62, .62, .61), .8)}.items()}; S["roof"] = roof; m = Top(S); at = lambda a, b: tuple(o + e * a + f * b)
    def wall(p, q, upper, lower, strips, arcade, joints, portal=()):
        w = Facade(m, p, q); w0 = .5                                            # upper storeys overhang the lower ones by half a metre
        def field(z0, z1, holes, d):                                            # wall with rectangular windows, column by column
            xs = sorted({0., w.L, *[v for h in holes for v in h[:2]]})
            for x0, x1 in zip(xs, xs[1:]):
                z = z0
                for a, b, lo, hi, deep in sorted([h for h in holes if h[0] <= x0 + 1e-6 and h[1] >= x1 - 1e-6], key=lambda h: h[2]):
                    w.panel("white", x0, x1, z, lo, -d); z = hi
                w.panel("white", x0, x1, z, z1, -d)
            for a, b, lo, hi, deep in holes:
                w.opening("glass", a, b, lo, hi, d + deep, d0=d)
                for x in np.arange(a + 1.5, b - .5, 1.5): w.block("frame", x - .04, x + .04, lo, hi, -d - deep, -d - deep + .1)
        field(band, top, [(*h, .7) for h in upper], 0.); w.panel("shade", 0, w.L, band, band, 0); m.face("shade", [w.p(0, band, 0), w.p(0, band, -w0), w.p(w.L, band, -w0), w.p(w.L, band, 0)])
        field(3.4 if arcade else g, band, [(*h, .7) for h in lower] + [(a, b, band - 1.0, band - .02, .4) for a, b in strips] + [(*h, 1.6) for h in portal], w0)
        if arcade:                                                              # recessed ground floor behind wide piers
            a, b = arcade; w.panel("white", 0, a, g, 3.4, -w0); w.panel("white", b, w.L, g, 3.4, -w0); w.panel("glass", a, b, g, 3.4, -5.5); m.face("shade", [w.p(a, 3.4, -w0), w.p(a, 3.4, -5.5), w.p(b, 3.4, -5.5), w.p(b, 3.4, -w0)])
            for x in np.linspace(a, b, max(2, int((b - a) / 7.2) + 1)): w.block("white", max(a, x - 1), min(b, x + 1), g, 3.4, -2.6, -w0)
        for x in joints: w.block("shade", x - .05, x + .05, g if not arcade else 3.4, top, -w0, .004 - (0 if True else 0))
    SW, SE, NE, NW = at(0, 0), at(W, 0), at(W, L), at(0, L)
    wall(NW, SW, [(12.5, 23, 15, 20)], [(12.5, 19.5, 5, 9.2)], [(0.5, 11.5), (35, 93)], (13, L), [], [(26, 35, g + .02, 10.4)][:0])
    wall(SW, SE, [(26.5, 32, 15, 20.2)], [(26, 29.2, 7, 11.4)], [], (0, W), []); wall(SE, NE, [(62, 71, 14, 19.5), (84, 89.5, 14.8, 20)], [], [(8, 58), (64, 101)], None, []); wall(NE, NW, [(5, 10.5, 15, 20.2)], [], [(4, 36)], None, [])
    P = Facade(m, NW, SW); P.block("frame", 26, 35, g, 10.2, -.5, -.42); P.panel("inside", 26.3, 34.7, g, 9.9, -.40)      # entrance portal
    m.face("roof", [(*p, top - .5) for p in (SW, SE, NE, NW)])
    for p, q in ((SW, SE), (SE, NE), (NE, NW), (NW, SW)): w = Facade(m, p, q); w.block("white", 0, w.L, top - .5, top, -.5, 0)
    m.prism("white", [at(-10.5, L - 8.5), at(0, L - 8.5), at(0, L + 2.5), at(-10.5, L + 2.5)], g, top - .3); finish(m, "Special | MSN"); print("SPECIAL MSN: old faces", n, "new", len(m.F), flush=True)


def skysawa():
    dark = {}
    for s in bpy.data.objects["SKYSAWA | Survey facade"].material_slots:
        k = s.material.name.split("| ")[-1].split(".")[0]
        if k in ("a", "b", "c", "d", "turquoise", "screen", "blue", "deep", "fin", "steel", "gasket"):
            if k not in dark:
                q = dark[k] = s.material.copy(); b = next(n for n in q.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); pane = k not in ("fin", "steel", "gasket"); [q.node_tree.links.remove(l) for l in list(b.inputs["Base Color"].links)]
                b.inputs["Base Color"].default_value = (.012, .022, .020, 1) if pane else (.020, .023, .025, 1); b.inputs["Metallic"].default_value = 0 if pane else .3; b.inputs["Roughness"].default_value = .07 if pane else .4; q.name = "SKYSAWA dark " + k
            s.link = "OBJECT"; s.material = dark[k]
    print("SPECIAL SKYSAWA", sorted(dark), flush=True)


def shrink():
    """Halve sheets that are only a backdrop: makes room in RAM and graphics memory for the sharp roof photo."""
    for i in bpy.data.images:
        k = {"core": 2, "wide": 2, "glow": 4, "ground_wide": 2, "ONZ_wall_quality": 4, "ortho_10cm": 4}.get(i.name.split(".")[0], 1)
        if k > 1: i.scale(i.size[0] // k, i.size[1] // k)


def apply():
    m = roof_mat(); roofs(m); trinity(); msn(m); skysawa(); shrink()
