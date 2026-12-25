"""Whole-city model, Blender 5.2 step: data/work/city/*.npz -> scene with procedural facades, day / dusk / night looks, EEVEE stills.

  blender -b --factory-startup --python-exit-code 1 --python scripts/city_build.py -- TAG [--save] [--size 1600] [--samples 48]
          [--shots river:day,river:dusk]
  blender -b output/TAG.blend --python scripts/city_build.py -- TAG --reuse --shots ...   (render only)

scene["night"] (0 day .. 1 night) drives every window, lamp and car light, so a flyover can animate it.
Writes output/renders/TAG_<shot>_<look>.png and, with --save, output/TAG.blend.
"""
import json, math, sys, time
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

T = time.time()
ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data/work/city"
OX, OY = 636409.0, 487105.0
argv = sys.argv[sys.argv.index("--") + 1:]
TAG = argv[0]
opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
HEROES = ["WFC | Survey facade", "Warsaw | Palace of Culture v2", "Spektrum | Survey facade", "SKYSAWA | Survey facade",
          "Q22 | September", "PZU Tower | Jana Pawla II 24", "Cosmopolitan | Twarda 4"]
LANDMARKS = {121719, 105789, 48713, 145958, 15387, 122547, 151809, 146817, 95400, 68509, 151099, 150677, 28391, 151851, 64451, 155435, 147421, 27164, 91041, 61848, 155928, 32407, 127865, 141019, 120813}      # fids drawn by city_landmarks.py
SHOTS = {  # position, aim, lens
    "river": ((4350, 1250, 470), (1000, 170, -40), 34),
    "wola": ((-1500, -1150, 420), (700, 230, -40), 32),
    "low": ((900, -900, 210), (120, 60, 50), 30),
    "onz": ((560, -330, 200), (60, 60, 75), 32),
    "roofs": ((1500, -900, 170), (900, -250, 10), 32),
    "zlota": ((560, -420, 150), (290, -190, 95), 30),
    "spire": ((-640, -330, 170), (-950, -130, 95), 30),
    "castle": ((925, 1500, 85), (1095, 1690, -4), 32),
    "novotel": ((1330, -640, 140), (1010, -330, 40), 32),
    "spire2": ((-690, -430, 190), (-1000, -10, 62), 32),
    "westtowers": ((-420, -620, 210), (-960, -150, 80), 32),
    "oldtown": ((2150, 2500, 280), (900, 1450, -60), 35)}
LOOKS = {  # night, sun elevation, sun azimuth (0 = north, clockwise), sun power, sun colour, exposure, haze colour, haze amount
    "day": (0., 36, 138, 6.8, (1, .89, .73), -.35, (.36, .446, .562), .36),
    "dusk": (.8, 3.5, 292, .35, (1, .45, .25), .55, (.185, .115, .125), .62),
    "night": (1., -8, 292, 0., (1, .5, .3), .5, (.035, .045, .09), .60)}


def log(*a):
    print(f"CITY [{time.time() - T:5.0f}s]", *a, flush=True)


# ---------------------------------------------------------------- node expressions
class N:
    """Tiny expression wrapper so shader maths reads like maths."""
    tree = None

    def __init__(self, s): self.s = s

    @staticmethod
    def node(kind, inputs=(), **props):
        n = N.tree.nodes.new(kind)
        for k, v in props.items(): setattr(n, k, v)
        for i, v in (inputs.items() if isinstance(inputs, dict) else enumerate(inputs)):
            if isinstance(v, N): N.tree.links.new(v.s, n.inputs[i])
            elif v is not None: n.inputs[i].default_value = v
        return n

    @staticmethod
    def m(op, *a): return N(N.node("ShaderNodeMath", a, operation=op).outputs[0])
    def __add__(s, o): return N.m("ADD", s, o)
    def __radd__(s, o): return N.m("ADD", o, s)
    def __sub__(s, o): return N.m("SUBTRACT", s, o)
    def __rsub__(s, o): return N.m("SUBTRACT", o, s)
    def __mul__(s, o): return N.m("MULTIPLY", s, o)
    def __rmul__(s, o): return N.m("MULTIPLY", o, s)
    def __truediv__(s, o): return N.m("DIVIDE", s, o)
    def __rtruediv__(s, o): return N.m("DIVIDE", o, s)
    def __lt__(s, o): return N.m("LESS_THAN", s, o)
    def __gt__(s, o): return N.m("GREATER_THAN", s, o)
    def floor(s): return N.m("FLOOR", s)
    def fract(s): return N.m("FRACT", s)
    def abs(s): return N.m("ABSOLUTE", s)


def attr(name, out="Vector", kind="GEOMETRY"):
    return N(N.node("ShaderNodeAttribute", attribute_name=name, attribute_type=kind).outputs[out])


def split(v):
    n = N.node("ShaderNodeSeparateXYZ", [v]); return [N(o) for o in n.outputs]


def vec(*a): return N(N.node("ShaderNodeCombineXYZ", a).outputs[0])
def rand(*a):
    n = N.node("ShaderNodeTexWhiteNoise", [vec(*a)], noise_dimensions="3D"); return N(n.outputs["Value"]), N(n.outputs["Color"])


def mix(f, a, b, blend="MIX"):
    n = N.tree.nodes.new("ShaderNodeMix"); n.data_type = "RGBA"; n.blend_type = blend
    for i, v in ((0, f), (6, a), (7, b)):
        if isinstance(v, N): N.tree.links.new(v.s, n.inputs[i])
        else: n.inputs[i].default_value = (*v, 1) if isinstance(v, tuple) and len(v) == 3 else v
    return N(n.outputs[2])


def scale(c, f):                 # colour times scalar
    n = N.node("ShaderNodeVectorMath", operation="SCALE"); N.tree.links.new(c.s, n.inputs[0])
    if isinstance(f, N): N.tree.links.new(f.s, n.inputs[3])
    else: n.inputs[3].default_value = f
    return N(n.outputs[0])


def addc(a, b): return N(N.node("ShaderNodeVectorMath", [a, b], operation="ADD").outputs[0])
def rich(c, sat): return N(N.node("ShaderNodeHueSaturation", {"Saturation": sat, "Color": c}).outputs[0])
def clamp01(v): return N(N.node("ShaderNodeClamp", [v]).outputs[0])
def ramp(v, a, b, x=0., y=1.): return N(N.node("ShaderNodeMapRange", [v, a, b, x, y]).outputs[0])


def material(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    N.tree = m.node_tree; b = N.tree.nodes["Principled BSDF"]
    def put(**k):
        for key, v in k.items():
            i = b.inputs[key.replace("_", " ")]
            if isinstance(v, N): N.tree.links.new(v.s, i)
            else: i.default_value = v
        return m
    return m, put


def night(): return attr("night", "Fac", "VIEW_LAYER")


def position():
    return N(N.node("ShaderNodeNewGeometry").outputs["Position"])


def image(name, colour=True):
    f = D / name if (D / name).exists() else ROOT / "data/raw/ortho_city" / name
    im = bpy.data.images.load(str(f), check_existing=True)
    im.colorspace_settings.name = "sRGB" if colour else "Non-Color"
    return im


def aerial(x, y):
    """Orthophoto by world position: 0.5 m sheet in the centre, 2 m sheet outside."""
    def tex(name, w, s, size):
        u, v = (x + (OX - w)) / size, (y + (OY - s)) / size
        n = N.node("ShaderNodeTexImage", [vec(u, v, 0.)], image=image(name), extension="EXTEND")
        return N(n.outputs[0]), u, v
    wide, *_ = tex("wide.jpg", 629000, 480000, 16000)
    core, u, v = tex("core.jpg", 634600, 484600, 6000)
    return mix(((u - .5).abs() < .495) * ((v - .5).abs() < .495), wide, core)


def lampglow(x, y):
    n = N.node("ShaderNodeTexImage", [vec((x - CX) / (2 * H) + .5, (y - CY) / (2 * H) + .5, 0.)], image=image("glow.png", False), extension="EXTEND")
    g = N(n.outputs[0]); r = split(g)[0]
    return r * r * 6


SODIUM = (1., .60, .28)


def shade(dist): return 1.                       # city_real.py swaps in contact shade


CLOSE = False                                    # city_scans.py: frames, sills, blinds, panel joints and drainpipes for close views


def scan(u, z, colour): return 1.             # city_scans.py swaps in scanned plaster and brick


def facade():
    m, put = material("City | facade")
    uv = N(N.node("ShaderNodeUVMap", uv_map="bays").outputs[0]); u, v, _ = split(uv)
    ww, wh, kind = split(attr("p1")); lit, seed, floors = split(attr("p2")); balc, shop, bay = split(attr("p3"))
    wall = scale(rich(attr("wall", "Color"), 1.15), .88); glass, post = attr("glass", "Color"), attr("post", "Color")
    edge, crown, nb = split(attr("p4")); shine, panels, mech = split(attr("p5"))
    x, y, z = split(position())
    cu, cv, fu, fv = u.floor(), v.floor(), u.fract(), v.fract()
    glassy = (kind > 4.5) * (kind < 5.5); shed = (kind > 9.5) * (kind < 10.5)
    _, rc = rand(cu + seed * 913, cv, seed * 37)
    room = mix_f(glassy, cu, (u / 5).floor())                               # office lights switch by room, not by pane
    r1, _ = rand(room + seed * 913, cv, seed * 37); r2, _ = rand(room + seed * 517, cv + 71, seed * 11)
    rcol, _ = rand(cu, seed * 53, 3.); rfl, _ = rand(cv, seed * 91, 7.)
    has = ww > .01
    du, dv = (fu - .5).abs(), (fv - .54).abs()
    upper = (du < ww * .5) * (dv < wh * .5) * (v > 0.) * (v < floors - .02) * has
    ground = (v > 0.) * (v < 1.) * shop * has
    shopw = (du < .43) * ((fv - .44).abs() < .36) * ground
    win = upper * (1 - ground) + shopw
    # frame, mullion and transom in metres
    inner = (du < ww * .5 - .07 / bay) * (dv < wh * .5 - .025) * ((du > .035 / bay) + glassy > .5)
    pane = win * ((inner + glassy + ground) > .5)
    ends = N.m("MINIMUM", u, nb - u) * bay                                   # metres to the nearer wall end
    solid = clamp01((ends < edge) + (v > floors - crown / 3.7) * (crown > .1) + (mech > .5) * ((cv + 3).__truediv__(mech).fract() < 1 / N.m("MAXIMUM", mech, 1.)) * .999 * (mech > .5))
    pane = pane * (1 - solid)
    strip, _ = rand((u * 1.).floor(), (v / 2.5 + rand(u.floor(), 3., seed)[0] * 5).floor(), seed * 19)
    pale = panels * (strip > .5)
    # balconies: whole columns of bays get a slab, a light parapet and a deep, dark recess behind it
    bal = (rcol < balc) * (v > 1.) * (v < floors - .1) * has * (1 - glassy)
    parapet = bal * (fv < .34) * (du < .46); recess = bal * (fv > .34) * (fv < .92) * (du < .46)
    noise = N(N.node("ShaderNodeTexNoise", {"Vector": position(), "Scale": .11, "Detail": 3.}).outputs[0])
    tone = ramp(noise, .3, .7, .86, 1.08) * ramp(v, 0., 2.6, .62, 1.)           # weathering, contact shade near the street
    tone = tone * (1 - .22 * (fv < .045) * has * (1 - glassy)) * (1 + .12 * (v > floors - .16) * (1 - glassy))
    tone = tone * (1 - .16 * shed * ((u * 6).fract() < .12))
    # most Warsaw plaster is off-white or cream (checked against drone photos); strongly coloured walls keep their colour
    lr, lg, lb = split(wall); fresh, _ = rand(seed * 131, 3., 9.); wall = mix((fresh > .35) * (1 - glassy) * ramp(lr - lb, .10, .24, .62, 0.), wall, mix(fresh > .7, (.70, .66, .57), (.78, .775, .76)))
    streak = N(N.node("ShaderNodeTexNoise", {"Vector": vec(x * .9, y * .9, z * .07), "Scale": 1., "Detail": 4., "Roughness": .6}).outputs[0]); tone = tone * ramp(streak, .32, .68, .86, 1.06) * shade(7.)
    tone = tone * scan(u * bay, z, wall); body = scale(wall, tone)
    r3, _ = rand(seed * 77, 5., 1.)
    accent = mix(r3 > .5, scale(wall, .62), (.80, .79, .76))
    body = mix(parapet, body, accent)
    body = mix(recess * (1 - pane) * .85, body, scale(wall, .34))
    frame = win * (1 - pane) * (1 - solid)
    louvre = scale(mix(ends < edge, scale(wall, .72), post), 1 - .25 * ((v * 9).fract() < .4) * (ends > edge))
    body = mix(solid, body, louvre)
    body = mix(frame * .8, body, mix(rcol > .8, (.72, .71, .68), scale(wall, .4)))
    if CLOSE:                                                                # invented, but typical for Warsaw: white PVC frames, tin sills, prefab panel joints
        old = (1 - glassy) * (1 - shed) * has; white, _ = rand(seed * 211, 8., 4.); below = .54 - wh * .5
        body = mix(frame * old * (white < .72) * .85, body, (.70, .70, .68))
        body = mix(old * upper_wall(v, floors) * (1 - win) * (du < ww * .5 + .05) * (fv > below - .035) * (fv < below) * .8, body, scale(wall, 1.18))
        body = scale(body, 1 - .22 * old * (1 - win) * (du < ww * .5 + .05) * (fv > below - .085) * (fv < below - .035))      # shadow and dirt under the sill
        joint = (((fu < .035 / bay) + (fv < .012)) > .5) * (1 - win) * old * (floors > 8.5); body = scale(body, 1 - .38 * joint)
        pipe = ((cu / 7 + seed).fract() < 1 / 7) * (fu < .13 / bay) * old * (floors < 8.5) * (1 - win); body = mix(pipe * .8, body, scale(wall, .50))
    # shade under the lintel gives the windows depth without geometry
    lintel = ramp(fv - .54, wh * .5 - .16, wh * .5, 1., .45)
    curtain = (r1 > .62) * (1 - glassy) * (1 - ground) * .5
    glass = N(N.node("ShaderNodeVectorMath", [glass, mix(glassy, (1., 1., 1.), (.58, .66, .80))], operation="MULTIPLY").outputs[0])
    pic = mix(curtain, mix(pale, scale(glass, ramp(r1, 0., 1., .95, 1.05)), wall), (.42, .39, .34))
    pic = scale(pic, lintel * mix_f(glassy, ramp(r2, 0., 1., .7, 1.3), ramp(r2, 0., 1., .94, 1.06)))
    pic = mix((1 - glassy) * (1 - ground) * ramp(r2, 0., 1., .10, .42), pic, (.17, .19, .215))      # net curtains and sky in ordinary windows: never plain black
    if CLOSE:
        drop, _ = rand(cu + seed * 77, cv, 31.); blind = old * (drop < .42) * (1 - ground) * (fv > .54 + wh * .5 - wh * (.15 + drop * 1.6)); pic = mix(blind * .8, pic, mix(r1, (.56, .53, .47), (.36, .37, .38)))
    base = mix(pane, body, pic)
    # lit windows
    share = lit * .62 * ramp(rfl * rfl, 0., 1., .25, 2.3); share = share + glassy * (rfl > .86) * .25 + ground * .5
    on = pane * (1 - pale) * (r2 < share) * clamp01(night() * 9 - r1 * 7)
    office = ((kind > 4.5) * (kind < 6.5) + (kind > 7.5) * (kind < 9.5)) > .5
    warm = mix(r1, (1., .46, .16), (1., .68, .36)); cool = mix(r1, (1., .62, .32), (1., .84, .66))
    glow = scale(mix(office, warm, cool), on * ramp(r1 * r1, 0., 1., .35, 2.2) * (1 - .74 * glassy) * ramp(fv, 0., 1., .55, 1.15) * (1 + 1.6 * ground))
    street = lampglow(x, y) * night() * ramp(v, 0., 4.5, 1., .05)
    lamp = scale(mix(1., base, SODIUM, "MULTIPLY"), clamp01(street) * .30)
    # every pane of a glass tower leans a little, so reflections break up
    geo = N.node("ShaderNodeNewGeometry")
    lean = scale(N(N.node("ShaderNodeVectorMath", [rc, (.5, .5, .5)], operation="SUBTRACT").outputs[0]), pane * mix_f(glassy, .035, .010))
    nrm = N(N.node("ShaderNodeVectorMath", [addc(N(geo.outputs["Normal"]), lean)], operation="NORMALIZE").outputs[0])
    return put(Base_Color=base, Roughness=mix_f(pane, .85, .10), Metallic=pane * shine * (1 - pale * .6), Normal=nrm,
               Emission_Color=addc(glow, lamp), Emission_Strength=1.)


def upper_wall(v, floors): return (v > 1.) * (v < floors - .1)


def mix_f(f, a, b): return f * (b - a) + a


def roof():
    m, put = material("City | roof")
    x, y, z = split(position()); pitched, seed, height = split(attr("rk")); own = attr("roof", "Color")
    noise = N(N.node("ShaderNodeTexNoise", {"Vector": position(), "Scale": .35, "Detail": 4.}).outputs[0])
    flat = scale(own, ramp(noise, .3, .7, .85, 1.15))
    # photographed roof surface on low flat roofs; towers lean in this ortho, so they keep the plain colour
    photo = (height < 32) * (pitched < .5)
    c = scale(mix(photo * .85, flat, rich(aerial(x, y), 1.25)), .76)
    tiles = 1 - .10 * pitched * ((z * 3.2).fract() < .25)
    c = scale(c, tiles)
    return put(Base_Color=c, Roughness=.88, Emission_Color=scale(mix(1., c, SODIUM, "MULTIPLY"), clamp01(lampglow(x, y)) * night() * .10), Emission_Strength=1.)


def land():
    m, put = material("City | ground")
    x, y, z = split(position()); c = scale(rich(aerial(x, y), 1.25), .50)
    return put(Base_Color=c, Roughness=.92, Emission_Color=scale(mix(1., c, SODIUM, "MULTIPLY"), lampglow(x, y) * night() * .80), Emission_Strength=1.)


def simple(name, colour, rough=.6, metal=0., emit=None, power=0., base=0.):
    m, put = material(name)
    k = dict(Base_Color=(*colour, 1), Roughness=rough, Metallic=metal)
    if emit: k.update(Emission_Color=(*emit, 1), Emission_Strength=night() * power + base)
    return put(**k)


def detail():
    m, put = material("City | detail"); x, y, z = split(position()); c = attr("tone", "Color")
    n = N(N.node("ShaderNodeTexNoise", {"Vector": position(), "Scale": .4, "Detail": 3.}).outputs[0])
    c = scale(c, ramp(n, .3, .7, .88, 1.08))
    return put(Base_Color=c, Roughness=.7, Metallic=.1)


def water_mat():
    m, put = material("City | water")
    big = N.node("ShaderNodeTexNoise", {"Vector": position(), "Scale": .055, "Detail": 6., "Roughness": .65})
    bump = N(N.node("ShaderNodeBump", {"Strength": .22, "Distance": 1.2, "Height": N(big.outputs[0])}).outputs[0])
    return put(Base_Color=(.055, .052, .038, 1), Roughness=.10, Normal=bump)


def leaves(kind="GEOMETRY"):
    m, put = material("City | trees")
    n = N(N.node("ShaderNodeTexNoise", {"Vector": position(), "Scale": .9, "Detail": 5.}).outputs[0])
    c = scale(attr("leaf", "Color", kind), ramp(n, .3, .7, .55, 1.35))
    x, y, z = split(position())
    return put(Base_Color=c, Roughness=.9, Emission_Color=scale(mix(1., c, SODIUM, "MULTIPLY"), clamp01(lampglow(x, y)) * night() * .35), Emission_Strength=1.)


# ---------------------------------------------------------------- meshes
def mesh(name, verts, sizes, loops=None, mats=(), face_mat=None, smooth=False, link=True):
    me = bpy.data.meshes.new(name); verts = np.asarray(verts, np.float32).reshape(-1, 3); sizes = np.asarray(sizes, np.int32)
    loops = np.arange(len(verts), dtype=np.int32) if loops is None else np.asarray(loops, np.int32).ravel()
    me.vertices.add(len(verts)); me.vertices.foreach_set("co", verts.ravel())
    me.loops.add(len(loops)); me.loops.foreach_set("vertex_index", loops)
    me.polygons.add(len(sizes)); me.polygons.foreach_set("loop_start", np.r_[0, np.cumsum(sizes)[:-1]].astype(np.int32))
    for m in mats: me.materials.append(m)
    if face_mat is not None: me.polygons.foreach_set("material_index", np.asarray(face_mat, np.int32))
    me.polygons.foreach_set("use_smooth", np.full(len(sizes), smooth))
    me.update(calc_edges=True)
    ob = bpy.data.objects.new(name, me)
    if link: bpy.context.scene.collection.objects.link(ob)
    return ob


def face_attr(ob, name, data, colour=False, domain="FACE"):
    a = ob.data.attributes.new(name, "FLOAT_COLOR" if colour else "FLOAT_VECTOR", domain)
    data = np.asarray(data, np.float32)
    if colour:
        data = np.c_[data[:, :3] ** 2.2, np.ones(len(data), np.float32)]          # stored linear
        a.data.foreach_set("color", data.ravel())
    else:
        a.data.foreach_set("vector", data.ravel())


BOX = np.array([(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])


def boxes(centre, size, yaw=0.):
    """(n,8,3) corners; centre is the middle of the base; face order: bottom, top, right side, front, left side, back."""
    n = len(centre); size = np.broadcast_to(size, (n, 3)); yaw = np.broadcast_to(yaw, n)
    c = np.array([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)], float)
    p = c[None] * size[:, None] * (.5, .5, 1); s, k = np.sin(yaw)[:, None], np.cos(yaw)[:, None]
    return np.stack([p[..., 0] * k - p[..., 1] * s, p[..., 0] * s + p[..., 1] * k, p[..., 2]], -1) + np.asarray(centre)[:, None]


def scatter(name, v, f, at, size, yaw, colour, mat):
    """One low-poly prototype instanced at many points through geometry nodes."""
    proto = mesh(name + " prototype", v, np.full(len(f), 3), f, [mat], smooth=True, link=False)
    me = bpy.data.meshes.new(name); me.vertices.add(len(at)); me.vertices.foreach_set("co", np.asarray(at, np.float32).ravel())
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    face_attr(ob, "size", size, domain="POINT"); face_attr(ob, "turn", np.c_[np.zeros((len(yaw), 2)), yaw], domain="POINT"); face_attr(ob, "leaf", colour, True, "POINT")
    t = bpy.data.node_groups.new(name, "GeometryNodeTree"); new = t.nodes.new
    t.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry"); t.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    i, o, n, info, pts = new("NodeGroupInput"), new("NodeGroupOutput"), new("GeometryNodeInstanceOnPoints"), new("GeometryNodeObjectInfo"), new("GeometryNodeMeshToPoints")
    info.inputs["Object"].default_value = proto
    t.links.new(i.outputs[0], pts.inputs["Mesh"]); t.links.new(pts.outputs[0], n.inputs["Points"]); t.links.new(info.outputs["Geometry"], n.inputs["Instance"])
    for key, sock in (("turn", "Rotation"), ("size", "Scale")):
        a = new("GeometryNodeInputNamedAttribute"); a.data_type = "FLOAT_VECTOR"; a.inputs["Name"].default_value = key
        t.links.new(next(x for x in a.outputs if x.enabled and x.name == "Attribute"), n.inputs[sock])
    t.links.new(n.outputs[0], o.inputs[0]); ob.modifiers.new("Trees", "NODES").node_group = t
    return ob


def blob(level, seed):
    import bmesh
    b = bmesh.new(); bmesh.ops.create_icosphere(b, subdivisions=level, radius=1)
    v = np.array([p.co[:] for p in b.verts]); f = np.array([[p.index for p in q.verts] for q in b.faces]); b.free()
    r = np.random.default_rng(seed)
    if level > 1:                                      # a crown is several overlapping clumps, not one egg
        w, g = blob(1, 0); V, F = [], []
        for q in range(7):
            a = q * 2.4 + r.uniform(-.3, .3); d = 0 if q == 0 else r.uniform(.38, .62); s = r.uniform(.42, .62) if q else .72
            V.append(w * s * r.uniform(.85, 1.15, (len(w), 1)) + (math.cos(a) * d, math.sin(a) * d, r.uniform(-.45, .40) if q else .1)); F.append(g + q * len(w))
        return np.vstack(V), np.vstack(F)
        k = r.normal(size=(9, 3)); k /= np.linalg.norm(k, axis=1)[:, None]
        v = v * (.80 + .34 * np.max(np.clip(v @ k.T, 0, 1) ** 5, 1))[:, None]
    return v, f


def build():
    global CX, CY, H
    sc = bpy.context.scene
    ter = np.load(D / "terrain.npz"); CX, CY = map(float, ter["centre"]); H = float(ter["half"])
    sc["night"] = 0.; sc["city"] = [CX, CY, H]
    bd = np.load(D / "buildings.npz")

    # landmarks modelled earlier replace the generic buildings under them
    drop = set(np.flatnonzero(bd["palace"]).tolist())
    with bpy.data.libraries.load(str(ROOT / "output/Warsaw_auto_city_v4.blend")) as (a, b):
        b.objects = [o for o in HEROES if o in a.objects] + ["ONZ | survey envelopes"] + [o for o in a.objects if o.startswith(("R1", "Rondo 1"))]
    cen = bd["centre"]
    drop |= set(np.flatnonzero(((cen[:, 0] - 3230) / 165) ** 2 + ((cen[:, 1] - 822) / 148) ** 2 < 1).tolist())      # stadium
    for ob in b.objects: sc.collection.objects.link(ob)
    bpy.context.view_layer.update()
    rondo = [o for o in b.objects if o.name.startswith(("R1", "Rondo 1"))]; body = next(o for o in b.objects if "envelopes" in o.name)
    import bmesh
    bm = bmesh.new(); bm.from_mesh(body.data)                               # keep only Rondo 1's surveyed body
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not (72 < f.calc_center_median().x < 130 and -74 < f.calc_center_median().y < 14)], context="FACES")
    bm.to_mesh(body.data); bm.free(); body.name = "Rondo 1 | body"
    dark = simple("City | Rondo glass", (.05, .065, .07), .12, .6)
    for i, m in enumerate(body.data.materials):
        if m and ("obliques" in m.name or "interior" in m.name): body.data.materials[i] = dark
    light_up(dark)
    drop |= set(np.flatnonzero((bd["fid"] == 101561) | ((cen[:, 0] > 74) & (cen[:, 0] < 128) & (cen[:, 1] > -70) & (cen[:, 1] < 10) & (bd["height"] > 20))).tolist())
    lit = set()
    for ob in rondo + [body]:
        for m in {q.material for q in ob.material_slots if q.material}:
            if m not in lit and m is not dark: lit.add(m); glassy_only(m)
    for ob in [o for o in b.objects if o not in rondo and o is not body]:
        c = np.array([ob.matrix_world @ Vector(p) for p in ob.bound_box]); lo, hi = c.min(0), c.max(0)
        inside = np.all((cen > lo[:2] + 1) & (cen < hi[:2] - 1), 1)
        tall = bd["height"] > (4 if "Palace" in ob.name else .35 * (hi[2] - lo[2]))
        drop |= set(np.flatnonzero(inside & tall).tolist())
        if "Palace" in ob.name:
            for s in ob.material_slots: flood(s.material)
        for s in ob.material_slots:
            if s.material and s.material not in lit: lit.add(s.material); glassy_only(s.material)
    with bpy.data.libraries.load(str(ROOT / "output/Warsaw_landmarks_v2.blend")) as (a, new):
        new.objects = [o for o in a.objects if o.startswith("LM | ")]
    for ob in new.objects: bpy.context.scene.collection.objects.link(ob)
    log("hand-composed towers", len(new.objects))
    log("landmarks", [o.name for o in b.objects], "replace", len(drop), "footprints")
    log("landmark materials", sorted({s.material.name for o in b.objects for s in o.material_slots if s.material})[:60])
    keep = ~np.isin(bd["wb"], list(drop)); rk = ~np.isin(bd["rb"], list(drop))

    walls = mesh("City | walls", bd["wv"][keep], np.full(keep.sum(), 4), mats=[facade()])
    uv = walls.data.uv_layers.new(name="bays"); uv.data.foreach_set("uv", bd["uv"][keep].ravel())
    face_attr(walls, "wall", bd["wc"][keep], True)
    for k in ("p1", "p2", "p3", "p4", "p5"): face_attr(walls, k, bd[k][keep])
    face_attr(walls, "glass", bd["gc"][keep], True); face_attr(walls, "post", bd["cc"][keep], True)
    dm = detail(); tk = ~np.isin(bd["tb"], list(drop)); tv = bd["tv"][tk]
    ob = mesh("City | trim", tv, np.full(len(tv), 4), mats=[dm]); face_attr(ob, "tone", bd["tc"][tk], True)
    ek = ~np.isin(bd["eb"], list(drop)); e = bd["ex"][ek]
    X = boxes(e[:, :3], e[:, 3:6], e[:, 6]); F = BOX[1:][None] + (np.arange(len(X)) * 8)[:, None, None]
    fac = np.isclose(e[:, 4:5], np.outer((.16, .24, .30, .38), (1, .84)).ravel()[None], atol=2e-3).any(1); pier = fac & (e[:, 5] > e[:, 3]); floor = fac & ~pier
    see = np.ones((len(X), 5), bool); see[pier] = (False, True, True, False, True); see[floor] = (True, True, False, False, False)      # only faces that can be seen: memory
    F = F[see]; ob = mesh("City | detail boxes", X, np.full(len(F), 4), F, [dm]); face_attr(ob, "tone", np.repeat(e[:, 7:10], see.sum(1), 0), True)
    log("trim", len(tv), "boxes", len(e), "faces", len(F))
    log("walls", int(keep.sum()))
    rn = bd["rn"]; rv = bd["rv"][np.repeat(rk, rn)]
    V, Nn, C, K = [rv], [rn[rk]], [bd["rc"][rk]], [bd["rk"][rk]]
    for h in json.loads((D / "holes.json").read_text()):
        if h["b"] in drop: continue
        rings = [[Vector((*p, 0)) for p in r] for r in h["rings"]]; flat = [p for r in rings for p in r]
        t = [flat[i] for q in tessellate_polygon(rings) for i in (q if (flat[q[1]] - flat[q[0]]).cross(flat[q[2]] - flat[q[0]]).z > 0 else q[::-1])]
        if t:
            V.append(np.array([(p.x, p.y, h["z"]) for p in t], np.float32)); n = len(t) // 3
            Nn.append(np.full(n, 3)); C.append(np.tile(h["c"], (n, 1))); K.append(np.tile(h["k"], (n, 1)))
    roofs = mesh("City | roofs", np.vstack(V), np.concatenate(Nn), mats=[roof()])
    face_attr(roofs, "roof", np.vstack(C), True); face_attr(roofs, "rk", np.vstack(K))
    log("roofs", len(roofs.data.polygons))

    dem = ter["dem"]; n = dem.shape[0]; ax = np.linspace(-H, H, n); gx, gy = np.meshgrid(ax + CX, ax + CY)
    i = np.arange(n * n).reshape(n, n); q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    mesh("City | ground", np.stack([gx, gy, dem - .15], -1), np.full(len(q), 4), q, [land()], smooth=True)
    big = 200000; z = float(np.median(dem)) - 25
    mesh("City | beyond", [(-big, -big, z), (big, -big, z), (big, big, z), (-big, big, z)], [4], mats=[simple("City | beyond", (.10, .12, .07), 1.)])

    wj = json.loads((D / "water.json").read_text()); V = []
    for w in wj["water"]:
        rings = [[Vector((*p, 0)) for p in r] for r in w["rings"] if len(r) > 2]; flat = [p for r in rings for p in r]
        for t in tessellate_polygon(rings):
            t = t if (flat[t[1]] - flat[t[0]]).cross(flat[t[2]] - flat[t[0]]).z > 0 else t[::-1]
            V += [(flat[k].x, flat[k].y, w["z"]) for k in t]
    mesh("City | water", V, np.full(len(V) // 3, 3), mats=[water_mat()])
    bridges(wj, dem)

    sg = np.load(D / "scatter.npz"); tr = sg["trees"]; rng = np.random.default_rng(3); leaf = leaves(); inst = leaves("INSTANCER")
    near = np.maximum(abs(tr[:, 0] - CX), abs(tr[:, 1] - CY)) < 2600
    for name, sel, level in (("near", near, 2), ("far", ~near, 1)):
        t = tr[sel]; protos = [blob(level, s) for s in range(4)]
        for p, (v, f) in enumerate(protos):
            q = t[p::4]; h = q[:, 3]; r = np.minimum(np.clip(h * .30, 1.8, 5.2), q[:, 7] * .72) * rng.uniform(.85, 1.2, len(q))
            a = rng.uniform(0, 6.28, len(q)); c, s = np.cos(a)[:, None], np.sin(a)[:, None]
            col = np.clip(q[:, 4:7] * rng.uniform(.75, 1.1, (len(q), 1)) * .5 + np.array([.24, .33, .15]) * .5, .02, .6)
            if True:                       # instances: 76 M triangles as plain mesh did not fit in memory
                scatter(f"City | trees {name} {p}", v, f, q[:, :3] + np.c_[np.zeros((len(q), 2)), h * .58], np.stack([r, r, h * .42], 1), a, col, inst)
                continue
            X = np.stack([(v[:, 0] * c - v[:, 1] * s) * r[:, None] + q[:, :1], (v[:, 0] * s + v[:, 1] * c) * r[:, None] + q[:, 1:2],
                          v[:, 2] * (h * .42)[:, None] + (q[:, 2] + h * .58)[:, None]], -1)
            F = (f[None] + (np.arange(len(q)) * len(v))[:, None, None]).reshape(-1, 3)
            ob = mesh(f"City | trees {name} {p}", X, np.full(len(F), 3), F, [leaf], smooth=True)
            face_attr(ob, "leaf", np.repeat(col, len(v), 0), True, "POINT")
        log("trees", name, len(t))

    car = sg["cars"]; car = car[np.hypot(car[:, 0] - CX, car[:, 1] - CY) < 5500]
    c = car[:, [0, 1, 3]] + (0, 0, .35); yaw = car[:, 2]
    fwd = np.stack([np.cos(yaw), np.sin(yaw), np.zeros(len(yaw))], 1)
    X = np.concatenate([boxes(c, (4.4, 1.8, .85), yaw), boxes(c + (0, 0, .85) - fwd * .2, (2.3, 1.6, .6), yaw)])
    F = (BOX[None] + (np.arange(len(X)) * 8)[:, None, None]).reshape(-1, 4)
    paint = rng.choice(5, len(car), p=[.3, .27, .2, .13, .1])
    fm = np.repeat(np.r_[paint, np.full(len(car), 5)], 6).reshape(-1, 6); fm[:len(car), 3] = 6; fm[:len(car), 5] = 7
    mats = [simple(f"City | car {k}", v, .3, .3) for k, v in enumerate(((.55, .55, .56), (.03, .03, .035), (.22, .23, .24), (.05, .09, .2), (.35, .03, .03)))]
    mats += [simple("City | car glass", (.02, .025, .03), .08), simple("City | headlight", (.8, .8, .8), .3, emit=(1, .86, .66), power=26),
             simple("City | tail light", (.3, .02, .02), .3, emit=(1, .04, .02), power=9)]
    mesh("City | cars", X, np.full(len(F), 4), F, mats, fm.ravel())

    lp = sg["lamps"]; o = np.array([(1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]) * .28
    f = np.array([(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)])
    X = lp[:, None, [0, 1, 3]] + o[None] + (0, 0, 8.5); F = (f[None] + (np.arange(len(lp)) * 6)[:, None, None]).reshape(-1, 3)
    mesh("City | lamps", X, np.full(len(F), 3), F, [simple("City | lamp", (.3, .3, .3), .5, emit=SODIUM, power=45)])

    tw = [t for t in json.loads((D / "towers.json").read_text()) if t[0] - 0 > 70 and t[4] not in LANDMARKS]      # the landmarks bring their own masts and beacons
    X = boxes(np.array([(t[1], t[2], t[0] + 1.5) for t in tw]), (.7, .7, .9)); F = (BOX[None] + (np.arange(len(X)) * 8)[:, None, None]).reshape(-1, 4)
    mesh("City | beacons", X, np.full(len(F), 4), F, [simple("City | beacon", (.3, .02, .02), .4, emit=(1, .03, .02), power=60)])
    X = []                                                                   # masts the DSM grid cannot hold (heights approximate)
    for key, tall in (("Varso Tower", 78), ("Warsaw Spire", 28)):
        t = max((t for t in tw if t[3] == key), default=None)
        if t: X += [boxes(np.array([(t[1], t[2], t[0] + tall * i / 6)]), (3 - .45 * i, 3 - .45 * i, tall / 6), 0.)[0] for i in range(6)]
    if X: mesh("City | masts", np.array(X), np.full(6 * len(X), 4), (BOX[None] + (np.arange(len(X)) * 8)[:, None, None]).reshape(-1, 4),
               [simple("City | mast", (.6, .62, .64), .4, .5, emit=(.8, .88, 1.), power=.5)])
    stadium(dem)
    log("scene built")


def glassy_only(m):
    """Lit rooms for materials that are glass by name or by finish."""
    if not m.use_nodes: return
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if any(k in m.name.lower() for k in ("glass", "glaz", "window", "pane")) or (b and not b.inputs["Roughness"].is_linked and b.inputs["Roughness"].default_value < .25):
        light_up(m)


def light_up(m):
    """Give a landmark's glass lit rooms after dark: one random cell per 3 m x 3.6 m."""
    if not m.use_nodes: return
    N.tree = m.node_tree
    for b in [n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"]:
        if b.inputs["Emission Color"].is_linked: continue
        x, y, z = split(position())
        r, _ = rand((x / 3.).floor(), (y / 3.).floor(), (z / 3.6).floor()); c0, _ = rand((x / 3.).floor() + 40, (y / 3.).floor(), (z / 3.6).floor())
        k, _ = rand((z / 3.6).floor(), 4., 2.)
        m.node_tree.links.new(mix(c0, (1., .60, .30), (1., .84, .64)).s, b.inputs["Emission Color"])
        m.node_tree.links.new((night() * (r < ramp(k, 0., 1., .10, .45)) * ramp(c0, 0., 1., .08, .55)).s, b.inputs["Emission Strength"])


def flood(m):
    """Floodlit stone, as the Palace is every night: light rises from below and fades with height."""
    if not m or not m.use_nodes: return
    N.tree = m.node_tree
    for b in [n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"]:
        c = b.inputs["Base Color"]; col = N(c.links[0].from_socket) if c.is_linked else tuple(c.default_value)[:3]
        z = split(position())[2]
        N.tree.links.new(mix(1., (1., .74, .46), col, "MULTIPLY").s, b.inputs["Emission Color"])
        N.tree.links.new((night() * ramp((z / 45.).fract(), 0., 1., .75, .30)).s, b.inputs["Emission Strength"])


def bridges(wj, dem):
    n = dem.shape[0]
    def gz(x, y):
        j, i = int((x - CX + H) / 20), int((y - CY + H) / 20)
        return float(dem[min(max(i, 0), n - 1), min(max(j, 0), n - 1)])
    V, F, M, L = [], [], [], []
    def add(c8, m):
        F.extend((BOX + len(V)).tolist()); V.extend(np.asarray(c8).tolist()); M.extend([m] * 6)
    def beam(p, q, w, h, m):
        p, q = np.array(p, float), np.array(q, float); d = q - p; s = np.array([-d[1], d[0], 0]); s = s / max(np.hypot(*s[:2]), 1e-6) * w / 2
        lo = np.array([0, 0, h])
        add([p - s - lo, q - s - lo, q + s - lo, p + s - lo, p - s, q - s, q + s, p + s], m)
    for d in wj["decks"]:
        c = np.array(d["c"]); a = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]
        if not d["river"]: continue
        z, w = d["z"], max(d["w"], 9)
        for p, q in zip(c[:-1], c[1:]): beam((*p, z), (*q, z), w, 2.2, 0)
        for p, q in ((c[0], c[1]), (c[-1], c[-2])):                         # ramps down to the banks
            u = (p - q) / np.hypot(*(p - q)); e = p + u * 170; beam((*p, z), (*e, max(gz(*e), wj["level"] + 1) + .3), w, 2.2, 0)
        for s in np.arange(35, a[-1], 72):
            x, y = np.interp(s, a, c[:, 0]), np.interp(s, a, c[:, 1]); t = c[-1] - c[0]; yaw = math.atan2(t[1], t[0])
            add(boxes(np.array([(x, y, wj["level"] - 4)]), (3.5, w * .8, z - wj["level"] + 2), yaw)[0], 0)
        t = (c[-1] - c[0]) / np.hypot(*(c[-1] - c[0])); s = np.array([-t[1], t[0]])
        at = lambda f: np.array([np.interp(f * a[-1], a, c[:, 0]), np.interp(f * a[-1], a, c[:, 1])])
        def pylon(f, top, spread, reach, m):
            p = at(f); apex = np.array([*p, z + top])
            for k in (-1, 1):
                foot = p + s * k * (w / 2 + 2)
                head = apex[:2] + s * k * spread
                steps = 10                                                   # leaning leg as a stack of boxes
                for i in range(steps):
                    g = foot + (head - foot) * (i + .5) / steps
                    add(boxes(np.array([(*g, wj["level"] + (z + top - wj["level"]) * i / steps)]), (3.6, 3., (z + top - wj["level"]) / steps + .3), math.atan2(t[1], t[0]))[0], m)
                for r in np.linspace(.18, 1, 9):
                    for way in (-1, 1):
                        g = p + t * way * reach * r
                        if 0 < f + way * reach * r / a[-1] < 1.02:
                            L.append((np.array([*(g + s * k * w / 2), z]), np.array([*(foot + (head - foot) * (.55 + .4 * r)), z + top * (.5 + .45 * r)])))
        name = d["name"]
        if "więtokrzyski" in name: pylon(.62, 75, .8, 170, 1)
        if "iekierkowski" in name:
            for f in (.33, .67): pylon(f, 75, 9, 125, 1)
        if name.startswith("Most Średnic") or "Gdański" in name or "Poniat" in name:
            for k in (-1, 1): beam((*(c[0] + s * k * w / 2), z + 7), (*(c[-1] + s * k * w / 2), z + 7), .7, .8, 1)
    for p, q in L: beam(p, q, .3, .3, 1)
    mesh("City | bridges", V, np.full(len(F), 4), F, [simple("City | concrete", (.42, .41, .39), .8), simple("City | bridge steel", (.72, .74, .76), .4, .3, emit=(.55, .7, 1.), power=.35)], M)


def stadium(dem):
    """Stadion Narodowy: red and white basket around the bowl, white roof ring, needle (dimensions approximate)."""
    cx, cy = 3230., 822.; a, b = 157., 140.
    n = 144; t = np.linspace(0, 2 * np.pi, n + 1)[:-1]; i, j = int((cy - CY + H) / 20), int((cx - CX + H) / 20); z = float(dem[i, j])
    ring = lambda f, zz: np.stack([cx + a * f * np.cos(t), cy + b * f * np.sin(t), np.full(n, z + zz)], 1)
    R = [ring(.90, 0), ring(1., 24), ring(1.03, 40), ring(.99, 42), ring(.62, 36), ring(.40, 33)]
    V = np.vstack(R); F, M = [], []
    for r in range(len(R) - 1):
        for k in range(n):
            q = (k + 1) % n; F.append((r * n + k, r * n + q, (r + 1) * n + q, (r + 1) * n + k)); M.append((0 if (k // 3) % 2 else 1) if r < 2 else 2)
    mesh("City | stadium", V, np.full(len(F), 4), F, [simple("City | stadium red", (.55, .03, .04), .5, emit=(1, .05, .05), power=.5),
         simple("City | stadium white", (.78, .78, .78), .5, emit=(1, .95, .9), power=.45), simple("City | stadium roof", (.72, .73, .74), .6)], M)


# ---------------------------------------------------------------- looks and rendering
def look(name):
    nt, el, az, power, colour, exposure, haze, amount = LOOKS[name]
    sc = bpy.context.scene; sc["night"] = nt
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]: bpy.data.objects.remove(o)
    if power:
        s = bpy.data.lights.new("Sun", "SUN"); s.energy, s.color, s.angle = power, colour, math.radians(.6)
        o = bpy.data.objects.new("Sun", s); sc.collection.objects.link(o)
        e, a = math.radians(el), math.radians(az)
        o.rotation_euler = Vector((-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), -math.sin(e))).to_track_quat("-Z", "Y").to_euler()
    w = bpy.data.worlds.new(f"City {name}"); w.use_nodes = True; sc.world = w; N.tree = w.node_tree
    bg = w.node_tree.nodes["Background"]
    d = N(N.node("ShaderNodeTexCoord").outputs["Generated"]); x, y, z = split(d)
    stops = {"day": [(0, (.50, .62, .78)), (.06, (.38, .55, .80)), (.25, (.20, .40, .74)), (1, (.08, .20, .50))],
             "dusk": [(0, (.185, .115, .125)), (.03, (.27, .125, .09)), (.10, (.15, .10, .15)), (.25, (.050, .068, .16)), (1, (.012, .024, .075))],
             "night": [(0, (.050, .042, .060)), (.1, (.018, .024, .055)), (1, (.004, .007, .02))]}[name]
    r = N.node("ShaderNodeValToRGB", [z]); cr = r.color_ramp
    while len(cr.elements) < len(stops): cr.elements.new(.5)
    for e, (p, c) in zip(cr.elements, stops): e.position, e.color = p, (*c, 1)
    sky = N(r.outputs[0])
    if name == "dusk":                                    # the sky is brightest around the sunset
        a = math.radians(az); toward = x * math.sin(a) + y * math.cos(a)
        sky = mix(ramp(z, 0., .05), sky, mix(ramp(toward, -1., 1., 0., 1.), scale(sky, .55), scale(sky, 1.5)))   # horizon stays equal to the haze
    clouds = N(N.node("ShaderNodeTexNoise", {"Vector": vec(x / (z.abs() + .12), y / (z.abs() + .12), .3), "Scale": 1.1, "Detail": 7., "Roughness": .58}).outputs[0])
    cloud = {"day": (.95, .96, 1.), "dusk": (.20, .10, .11), "night": (.03, .03, .045)}[name]
    sky = mix(ramp(clouds, .52, .78, 0., .7) * ramp(z, .01, .12), sky, cloud)
    N.tree.links.new(sky.s, bg.inputs[0]); bg.inputs[1].default_value = .72 if name == "day" else 1.
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.view_settings.exposure = exposure
    ms = w.mist_settings; ms.use_mist, ms.start, ms.depth, ms.falloff = True, 900, 11000, "LINEAR"
    compositor(haze, amount, name)


def compositor(haze, amount, name):
    sc = bpy.context.scene; sc.view_layers[0].use_pass_mist = True; sc.view_layers[0].use_pass_z = True
    t = bpy.data.node_groups.new(f"City look {name}", "CompositorNodeTree"); sc.compositing_node_group = t
    t.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    N.tree = t; rl = N.node("CompositorNodeRLayers"); out = N.node("NodeGroupOutput")
    # geometry only; ground at the horizon fades fully into the haze colour, which equals the sky there
    mist = N(rl.outputs["Mist"]); far = mist * mist * mist * mist; f = (mist * amount + far * (1 - amount)) * (N(rl.outputs["Depth"]) < 1e6)
    grow = N.node("CompositorNodeDilateErode", {"Mask": f}); grow.inputs["Size"].default_value = 1      # sky pixels that touch the far ground edge: otherwise a thin line on the horizon
    f = f + N(grow.outputs[0]) * (N(rl.outputs["Depth"]) > 1e6)
    im = mix(f, N(rl.outputs["Image"]), haze)
    g = N.node("CompositorNodeGlare", {"Image": im}); g.inputs["Type"].default_value = "Bloom"
    g.inputs["Threshold"].default_value = 1.2 if name == "day" else .9; g.inputs["Strength"].default_value = .08 if name == "day" else .55
    g.inputs["Size"].default_value = .45
    t.links.new(g.outputs[0], out.inputs[0])


def render(shot, name):
    sc = bpy.context.scene; look(name); pos, aim, lens = SHOTS[shot]
    cam = bpy.data.objects.get("City camera")
    if not cam:
        cam = bpy.data.objects.new("City camera", bpy.data.cameras.new("City camera")); sc.collection.objects.link(cam)
    cam.data.lens, cam.data.clip_start, cam.data.clip_end = lens, 5, 400000
    cam.location = pos; cam.rotation_euler = (Vector(aim) - Vector(pos)).to_track_quat("-Z", "Y").to_euler(); sc.camera = cam
    r = sc.render; r.engine = "BLENDER_EEVEE"; w = int(opt("--size", 1600)); r.resolution_x, r.resolution_y, r.resolution_percentage = w, w * 9 // 16, 100
    e = sc.eevee; e.taa_render_samples = int(opt("--samples", 48)); e.use_raytracing = True; e.ray_tracing_options.resolution_scale = "2"
    e.shadow_pool_size = "512"; e.shadow_resolution_scale = .6; e.use_shadows = True
    r.filepath = str(ROOT / f"output/renders/{TAG}_{shot}_{name}.png"); r.image_settings.file_format = "PNG"
    t = time.time(); bpy.ops.render.render(write_still=True); log("render", shot, name, f"{time.time() - t:.0f} s")


if __name__ == "__main__":
    if "--reuse" not in argv:
        for o in list(bpy.data.objects): bpy.data.objects.remove(o)
        build()
    CX, CY, H = bpy.context.scene["city"]
    for s in opt("--shots", "river:day").split(","):
        render(*s.split(":"))
    if "--save" in argv:
        bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / f"output/{TAG}.blend"), compress=True); log("saved")
