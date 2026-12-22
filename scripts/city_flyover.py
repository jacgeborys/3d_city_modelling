"""Flyover of the saved city scene: moving traffic, changing light, haze, cloud shade, wind on the river (Blender 5.2).

  blender -b output/Warsaw_city_v5.blend --python scripts/city_flyover.py -- flyover_v1 --frames 1:480 [--step 160] [--size 1280] [--samples 16] [--path]

Nothing is saved to the .blend. Frames go to output/flyover/<name>/0001.png ...; existing frames are skipped, so runs can be repeated or split.
Traffic comes from data/work/city/traffic.npz (city_traffic.py). u = 0..1 runs from late afternoon to dusk.
"""
import math, sys, time
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parent))
import city_build as C
from city_build import N, addc, attr, clamp01, material, mix, night, ramp, rich, scale, simple, split, vec
from city_palace_light import relight

ROOT, D, FPS, LAST = C.ROOT, C.D, 24, 480
C.CX, C.CY, C.H = bpy.context.scene["city"]
opt = lambda k, d: C.argv[C.argv.index(k) + 1] if k in C.argv else d
OUT = ROOT / "output/flyover" / C.TAG; sc = bpy.context.scene

# ---------------------------------------------------------------- camera: seconds, position, aim
PATH = np.array([
    (0., 1960, 2300, 128, 1120, 1560, 5), (4.6, 1590, 1960, 92, 1075, 1650, 2), (7.6, 1370, 1640, 84, 980, 1180, 18),
    (11., 1190, 1230, 98, 740, 420, 42), (15.2, 1010, 800, 122, 540, -120, 66), (20., 850, 330, 150, 330, -330, 88)], float)


def spline(t):
    """Smooth curve through the keys (natural cubic), resampled so the speed along it stays even."""
    k, P = PATH[:, 0], PATH[:, 1:]; n = len(k); h = np.diff(k); A = np.eye(n); B = np.zeros((n, P.shape[1]))
    for i in range(1, n - 1):
        A[i, i - 1:i + 2] = h[i - 1], 2 * (h[i - 1] + h[i]), h[i]; B[i] = 6 * ((P[i + 1] - P[i]) / h[i] - (P[i] - P[i - 1]) / h[i - 1])
    M = np.linalg.solve(A, B)
    def at(x):
        x = np.clip(x, k[0], k[-1]); i = np.clip(np.searchsorted(k, x, "right") - 1, 0, n - 2); a, b, hh = (k[i + 1] - x)[:, None], (x - k[i])[:, None], h[i][:, None]
        return M[i] * a ** 3 / (6 * hh) + M[i + 1] * b ** 3 / (6 * hh) + (P[i] / hh - M[i] * hh / 6) * a + (P[i + 1] / hh - M[i + 1] * hh / 6) * b
    fine = np.linspace(0, k[-1], 2000); q = at(fine); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q[:, :3], axis=0), axis=1))]
    return at(np.interp(np.clip(t / k[-1], 0, 1) * s[-1], s, fine))


def camera():
    cam = bpy.data.objects.new("Fly camera", bpy.data.cameras.new("Fly camera")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.lens, cam.data.clip_start, cam.data.clip_end = 30, 5, 400000; cam.rotation_mode = "QUATERNION"; f = np.arange(0, LAST + 2); t = (f - 1) / FPS; q = spline(t); last = None
    sway = lambda a, *w: a * sum(np.sin(2 * math.pi * t / p + o) / (i + 1) for i, (p, o) in enumerate(w))      # a drone is never perfectly still
    q[:, 2] += sway(.5, (5.3, .4), (2.9, 2.)); q[:, 3] += sway(1.1, (4.1, 1.), (1.7, .3)); q[:, 5] += sway(.9, (3.7, 0.), (1.3, 1.1)); roll = np.radians(sway(.22, (6.1, .7), (2.3, 1.9)))
    for i, k in enumerate(f):
        r = (Vector(q[i, 3:]) - Vector(q[i, :3])).to_track_quat("-Z", "Y"); r = r @ Vector((0, 0, 1)).rotation_difference(Vector((0, 0, 1))); r = r @ __import__("mathutils").Quaternion((0, 0, 1), roll[i])
        if last and last.dot(r) < 0: r.negate()
        last = r; cam.location = q[i, :3]; cam.rotation_quaternion = r; cam.keyframe_insert("location", frame=int(k)); cam.keyframe_insert("rotation_quaternion", frame=int(k))
    return q


# ---------------------------------------------------------------- light through the shot
KEYS = {  # u: night, sun elevation, azimuth, power, colour, exposure, haze colour, sky stops (0, .05, .22, 1), cloud, bloom
    0.: (0., 21., 256., 6.4, (1, .82, .60), .0, (.47, .47, .50), ((.47, .47, .50), (.40, .49, .63), (.22, .38, .66), (.085, .19, .46)), (.98, .92, .86), .10),
    .5: (.10, 10., 270., 5.0, (1, .66, .38), .32, (.44, .35, .32), ((.44, .35, .32), (.40, .37, .42), (.19, .27, .47), (.06, .12, .32)), (.90, .66, .52), .18),
    .78: (.5, 4.0, 280., 1.7, (1, .48, .24), .55, (.27, .175, .175), ((.27, .175, .175), (.27, .18, .20), (.115, .13, .25), (.028, .052, .15)), (.42, .23, .21), .35),
    1.: (.85, 1.2, 285., .22, (1, .36, .16), .62, (.165, .108, .125), ((.165, .108, .125), (.18, .115, .14), (.062, .078, .17), (.013, .026, .08)), (.17, .095, .11), .5)}


def state(u):
    k = sorted(KEYS); j = min(max(np.searchsorted(k, u, "right"), 1), len(k) - 1); a, b = k[j - 1], k[j]; f = (u - a) / (b - a)
    return [np.array(x, float) * (1 - f) + np.array(y, float) * f for x, y in zip(KEYS[a], KEYS[b])]


def scene_value(name): return attr(name, "Fac", "VIEW_LAYER")


def side(x, y, sx, sy, warm):
    """Brighter and warmer towards the sun; the same function for the sky and for the haze, so the horizon has no seam."""
    s = ramp(x * sx + y * sy, -1., 1., 0., 1.); s = s * s
    return vec(ramp(s, 0., 1., .74, 1. + .62 * 1) , ramp(s, 0., 1., .78, 1.34), ramp(s, 0., 1., .86, 1.08))


def mul(a, b): return N(N.node("ShaderNodeVectorMath", [a, b], operation="MULTIPLY").outputs[0])


def value(tree, name):
    n = tree.nodes.new("ShaderNodeValue"); n.name = name; return N(n.outputs[0])


def world():
    w = bpy.data.worlds.new("Fly"); w.use_nodes = True; sc.world = w; t = N.tree = w.node_tree; x, y, z = split(N(N.node("ShaderNodeTexCoord").outputs["Generated"]))
    r = N.node("ShaderNodeValToRGB", [z]); r.name = "sky"
    while len(r.color_ramp.elements) < 4: r.color_ramp.elements.new(.5)
    for e, p in zip(r.color_ramp.elements, (0, .05, .22, 1)): e.position = p
    h = N.m("SQRT", N.m("MAXIMUM", x * x + y * y, 1e-4)); sky = mul(N(r.outputs[0]), side(x / h, y / h, value(t, "sx"), value(t, "sy"), 1.))
    drift = value(t, "drift"); k = z.abs() + .10; p = vec(x / k + drift, y / k + drift * .4, drift * .35)
    a = N(N.node("ShaderNodeTexNoise", {"Vector": p, "Scale": .85, "Detail": 9., "Roughness": .60, "Distortion": .25}).outputs[0])
    b = N(N.node("ShaderNodeTexNoise", {"Vector": vec(x / k * .35 + drift, y / k * 1.5, .7), "Scale": 1.3, "Detail": 6., "Roughness": .66}).outputs[0])      # high streaks
    col = N.node("ShaderNodeRGB"); col.name = "cloud"; lit = mul(N(col.outputs[0]), side(x / h, y / h, value(t, "sx2"), value(t, "sy2"), 1.))
    sky = mix(ramp(b, .50, .80, 0., .34) * ramp(z, .02, .16), sky, lit); sky = mix(ramp(a, .50, .70, 0., .80) * ramp(z, .015, .10), sky, scale(lit, ramp(a, .55, .80, 1.02, .74)))
    t.links.new(sky.s, t.nodes["Background"].inputs[0]); ms = w.mist_settings; ms.use_mist, ms.start, ms.depth, ms.falloff = True, 900, 11000, "LINEAR"
    s = bpy.data.lights.new("Fly sun", "SUN"); s.angle = math.radians(1.1); o = bpy.data.objects.new("Fly sun", s); sc.collection.objects.link(o); return w, o


def compositor():
    v = sc.view_layers[0]; v.use_pass_mist = v.use_pass_z = v.use_pass_position = True; t = bpy.data.node_groups.new("Fly look", "CompositorNodeTree"); sc.compositing_node_group = t
    t.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor"); N.tree = t; rl = N.node("CompositorNodeRLayers"); out = N.node("NodeGroupOutput"); val = lambda n: value(t, n)
    im, depth, pos, mist = (N(rl.outputs[k]) for k in ("Image", "Depth", "Position", "Mist")); solid = depth < 1e6; px, py, pz = split(pos); cx, cy, cz = val("cx"), val("cy"), val("cz")
    # drifting cloud shade: broad, soft patches of weaker sunlight
    drift = val("drift"); cloud = N(N.node("ShaderNodeTexNoise", {"Vector": vec((px + drift) * .001, (py + drift * .4) * .001, 4.2), "Scale": 1.15, "Detail": 3., "Roughness": .5}).outputs[0])
    shade = ramp(cloud, .47, .60) * solid * val("shade"); im = mul(im, vec(1 - shade * .36, 1 - shade * .33, 1 - shade * .27))
    # haze: thin everywhere, denser near the ground, a little uneven
    dz = pz - cz; dz = dz + 2 * (dz.abs() < 1.); L = 150.; low = lambda a: N.m("EXPONENT", N.m("MAXIMUM", a, -20.) * (-1 / L)); column = (low(cz) - low(cz + dz)) * L / dz
    patch = N(N.node("ShaderNodeTexNoise", {"Vector": vec(px * .0007, py * .0007, drift * .0004), "Scale": 1.4, "Detail": 3.}).outputs[0])
    dist = N.m("MINIMUM", depth, 30000.); f = 1 - N.m("EXPONENT", dist * (val("thin") + val("ground") * column * ramp(patch, .3, .7, .55, 1.45)) * -1); far = mist * mist * mist * mist; f = (f + (1 - f) * far) * solid
    dx, dy = px - cx, py - cy; h = N.m("SQRT", N.m("MAXIMUM", dx * dx + dy * dy, 1.)); col = N.node("CompositorNodeRGB") if hasattr(bpy.types, "CompositorNodeRGB") else N.node("ShaderNodeRGB"); col.name = "haze"
    air = mul(N(col.outputs[0]), side(dx / h, dy / h, val("sx"), val("sy"), 1.)); air = mix(solid, N(col.outputs[0]), air); im = mix(f, im, air)
    # a band around the far edge of the ground takes the sky just above it: otherwise a thin line shows on the horizon
    grow = N.node("CompositorNodeDilateErode", {"Mask": (depth > 30000.) * solid}); grow.inputs["Size"].default_value = 3; band = N(grow.outputs[0]) * (depth > 30000.)
    up = N.node("CompositorNodeTranslate", {"Image": im}); up.inputs["Y"].default_value = -9; im = mix(band, im, N(up.outputs[0]))
    g = N.node("CompositorNodeGlare", {"Image": im}); g.name = "bloom"; g.inputs["Type"].default_value = "Bloom"; g.inputs["Threshold"].default_value = 1.; g.inputs["Size"].default_value = .5
    t.links.new(g.outputs[0], out.inputs[0]); return t


# ---------------------------------------------------------------- surfaces
def ground():
    m, put = material("Fly | ground"); x, y, z = split(N(N.node("ShaderNodeNewGeometry").outputs["Position"])); c = C.aerial(x, y)
    u, v = (x - 850) / 700, (y - 1240) / 700; near = N(N.node("ShaderNodeTexImage", [vec(u, v, 0.)], image=C.image("oldtown_clean.jpg"), extension="EXTEND").outputs[0])
    e = N.m("MAXIMUM", (u - .5).abs(), (v - .5).abs()); c = mix(ramp(e, .47, .497, 1., 0.), c, near); fine = N(N.node("ShaderNodeTexNoise", {"Vector": vec(x, y, z), "Scale": .9, "Detail": 6., "Roughness": .7}).outputs[0]); c = scale(rich(c, 1.2), ramp(fine, .3, .7, .38, .47))
    r, g, b = split(c); grey = ramp(N.m("MAXIMUM", (r - g).abs(), (g - b).abs()), .008, .03, 1., 0.) * ramp(g, .16, .07); worn = N(N.node("ShaderNodeTexNoise", {"Vector": vec(x, y, z), "Scale": .06, "Detail": 5.}).outputs[0])
    return put(Base_Color=c, Roughness=.92 - grey * ramp(worn, .4, .65, .10, .42), Emission_Color=scale(mix(1., c, C.SODIUM, "MULTIPLY"), C.lampglow(x, y) * night() * .80), Emission_Strength=1.)      # asphalt is polished in places


def river():
    m, put = material("Fly | water"); p = N(N.node("ShaderNodeNewGeometry").outputs["Position"]); x, y, z = split(p); t = scene_value("clock")
    n = lambda s, d, w, q: N(N.node("ShaderNodeTexNoise", {"Vector": q, "W": w, "Scale": s, "Detail": d, "Roughness": .62}, noise_dimensions="4D").outputs[0])
    gust = ramp(n(.006, 3., t * .05, vec(x + t * 6, y, 0.)), .40, .62); wave = n(.055, 5., t * .22, vec(x + t * 1.2, y + t * .5, 0.)); small = n(.45, 3., t * .7, vec(x + t * 1.5, y, 0.))
    bump = N(N.node("ShaderNodeBump", {"Strength": .24, "Distance": 1.2, "Height": wave + small * (.10 + gust * .22)}).outputs[0])
    return put(Base_Color=(.055, .052, .038, 1), Roughness=.07 + gust * .13, Normal=bump)


def deck():
    """Bridge tops: asphalt, kerbs and lane lines along the Slasko-Dabrowski bridge (the one on the route), plain asphalt elsewhere."""
    import json
    c = np.array(next(d for d in json.loads((D / "water.json").read_text())["decks"] if "sko-D" in d["name"] and d["river"])["c"]); a, b = c[len(c) // 4], c[-1]; t = (b - a) / np.hypot(*(b - a))
    m, put = material("Fly | bridge deck"); geo = N.node("ShaderNodeNewGeometry"); x, y, z = split(N(geo.outputs["Position"])); top = split(N(geo.outputs["True Normal"]))[2] > .9
    u = (x - a[0]) * t[0] + (y - a[1]) * t[1]; v = ((y - a[1]) * t[0] - (x - a[0]) * t[1]).abs(); here = v < 14; n = N(N.node("ShaderNodeTexNoise", {"Vector": vec(u * .15, v * 1.2, 0.), "Scale": .5, "Detail": 5.}).outputs[0])
    road = scale(vec(.125, .125, .13), ramp(n, .3, .7, .75, 1.2)); line = ((v - 3.1).abs() < .09) * ((u / 12).fract() < .33) + ((v - 7.0).abs() < .09); road = mix(here * line * .8, road, (.55, .55, .53)); rail = ((v - 1.55).abs() - .72).abs() < .05
    road = mix(here * rail * .6, road, (.05, .05, .055)); walk = here * (v > 7.4); road = mix(walk, road, scale(vec(.33, .32, .30), ramp(n, .3, .7, .9, 1.08))); c = mix(top, (.40, .39, .37), road)
    return put(Base_Color=c, Roughness=.8, Emission_Color=scale(mix(1., c, C.SODIUM, "MULTIPLY"), C.lampglow(x, y) * night() * .8), Emission_Strength=1.)


def swap(old, new):
    o = bpy.data.materials.get(old); print("FLY swap", old, bool(o), flush=True)
    if o: o.user_remap(new)


# ---------------------------------------------------------------- vehicles
class Solid:
    def __init__(s): s.v, s.f, s.m = [], [], []
    def side(s, prof, y0, y1, m):                                             # profile in x, z extruded across the width
        n, k = len(prof), len(s.v); s.v += [(x, y0, z) for x, z in prof] + [(x, y1, z) for x, z in prof]; s.f += [tuple(range(k, k + n)), tuple(range(k + 2 * n - 1, k + n - 1, -1))]; s.f += [(k + (i + 1) % n, k + i, k + n + i, k + n + (i + 1) % n) for i in range(n)]; s.m += [m] * (n + 2)
    def box(s, x0, x1, y0, y1, z0, z1, m): s.side([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], y0, y1, m)


PAINT, GLASS, TYRE, HEAD, TAIL, SECOND = range(6)


def prototype(kind, far=False):
    s = Solid(); wheel = lambda x, w, r: None if far else [s.side([(x + r * math.cos(a), r + r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 9)[:-1]], y - .1, y + .1, TYRE) for y in (-w, w)]
    if kind in ("car", "suv"):
        L, W, zs, zr, k = (4.4, 1.8, .92, 1.45, 0) if kind == "car" else (4.65, 1.86, 1.04, 1.66, 1); h, w = L / 2, W / 2
        s.side([(-h, .28), (h, .28), (h, .62), (h - .12, .74), (h - .95, zs), (-h + .25, zs), (-h, zs - .16)], -w, w, PAINT)
        s.side([(h - 1.05, zs), (h - 1.85, zr - .05), (-h + (.55 if k else .95), zr - .05), (-h + (.18 if k else .35), zs)], -w + .10, w - .10, GLASS)
        s.side([(h - 1.80, zr - .07), (h - 2.05, zr), (-h + (.65 if k else 1.10), zr), (-h + (.50 if k else .85), zr - .07)], -w + .14, w - .14, PAINT); [wheel(x, w - .08, .32) for x in (h - .85, -h + .8)]
    elif kind == "van":
        h, w = 2.8, 1.0; s.side([(-h, .32), (h, .32), (h, .95), (h - .7, 1.25), (h - 1.35, 2.2), (-h, 2.25)], -w, w, PAINT); s.side([(h - .74, 1.27), (h - 1.30, 2.10), (h - 1.9, 2.10), (h - 1.9, 1.27)], -w - .01, w + .01, GLASS); [wheel(x, w - .08, .35) for x in (h - .95, -h + 1.)]
    elif kind == "bus":
        h, w = 6., 1.27; s.box(-h, h, -w, w, .35, 1.05, SECOND); s.box(-h, h, -w, w, 1.05, 1.25, PAINT); s.box(-h + .03, h - .02, -w + .02, w - .02, 1.25, 2.45, GLASS); s.box(-h, h, -w, w, 2.45, 2.95, PAINT); s.box(-h + 1, h - 3, -.8, .8, 2.95, 3.2, PAINT); [wheel(x, w - .08, .48) for x in (h - 2.7, -h + 3.3)]
    else:
        h, w = 5.0, 1.2; s.box(-h, h, -w, w, .25, 1.15, SECOND); s.box(-h + .02, h - .02, -w + .02, w - .02, 1.15, 2.5, GLASS); s.box(-h, h, -w, w, 2.5, 3.1, PAINT); s.box(-h + 1.5, h - 1.5, -.8, .8, 3.1, 3.45, TYRE); s.box(-h - .3, -h, -1., 1., .4, 3., TYRE)
    if kind != "tram":
        z = .62 if kind != "suv" else .72; hl = {"car": 2.2, "suv": 2.33, "van": 2.8, "bus": 6.}[kind]; wl = {"car": .9, "suv": .93, "van": 1., "bus": 1.27}[kind]
        for y in (-1, 1): a, b = sorted((y * (wl - .42), y * (wl - .08))); s.box(hl - .06, hl + .02, a, b, z - .13, z + .02, HEAD); s.box(-hl - .02, -hl + .05, a, b, z + .05, z + .20, TAIL)
    ob = C.mesh(f"Fly | {kind} {'far ' * far}prototype", s.v, [len(f) for f in s.f], np.concatenate([np.array(f) for f in s.f]), MATS[kind], s.m, link=False); ob.data.validate(); return ob


def fleet(name, proto, xyz, yaw, colour):
    """Instances whose place at any (sub)frame is start + velocity x time, so motion blur sees them move."""
    n = len(xyz); me = bpy.data.meshes.new(name); me.vertices.add(n); me.vertices.foreach_set("co", np.asarray(xyz, np.float32).ravel()); ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    C.face_attr(ob, "turn", np.c_[np.zeros((n, 2)), yaw], domain="POINT"); C.face_attr(ob, "vel", np.zeros((n, 3)), domain="POINT"); C.face_attr(ob, "leaf", colour, True, "POINT")
    t = bpy.data.node_groups.new(name, "GeometryNodeTree"); new = t.nodes.new; ln = t.links.new
    for k in ("INPUT", "OUTPUT"): t.interface.new_socket("Geometry", in_out=k, socket_type="NodeSocketGeometry")
    i, o, inst, info, pts, sp, clock, sub, mul_ = (new(k) for k in ("NodeGroupInput", "NodeGroupOutput", "GeometryNodeInstanceOnPoints", "GeometryNodeObjectInfo", "GeometryNodeMeshToPoints", "GeometryNodeSetPosition", "GeometryNodeInputSceneTime", "ShaderNodeMath", "ShaderNodeVectorMath"))
    def named(k):
        a = new("GeometryNodeInputNamedAttribute"); a.data_type = "FLOAT_VECTOR"; a.inputs["Name"].default_value = k; return next(x for x in a.outputs if x.enabled and x.name == "Attribute")
    sub.operation = "SUBTRACT"; sub.name = "t0"; mul_.operation = "SCALE"; ln(clock.outputs["Seconds"], sub.inputs[0]); ln(named("vel"), mul_.inputs[0]); ln(sub.outputs[0], mul_.inputs[3]); info.inputs["Object"].default_value = proto
    ln(i.outputs[0], pts.inputs["Mesh"]); ln(pts.outputs[0], sp.inputs["Geometry"]); ln(mul_.outputs[0], sp.inputs["Offset"]); ln(sp.outputs[0], inst.inputs["Points"]); ln(info.outputs["Geometry"], inst.inputs["Instance"]); ln(named("turn"), inst.inputs["Rotation"]); ln(inst.outputs[0], o.inputs[0])
    ob.modifiers.new("Fleet", "NODES").node_group = t; return ob


def route(xy):
    p = spline(np.linspace(0, PATH[-1, 0], 60))[:, :2]; return np.linalg.norm(np.asarray(xy)[:, None] - p[None], axis=2).min(1)


def vehicles():
    T = np.load(D / "traffic.npz"); rng = np.random.default_rng(4)
    def body(name):
        m, put = material(name); return put(Base_Color=attr("leaf", "Color", "INSTANCER"), Roughness=.42, Metallic=.05, Coat_Weight=.35, Coat_Roughness=.15)
    paint = body("Fly | paint"); glass = simple("Fly | car glass", (.015, .018, .022), .06); tyre = simple("Fly | tyre", (.02, .02, .02), .9); red = simple("Fly | livery red", (.42, .02, .02), .4)
    head = simple("Fly | headlight", (.8, .8, .8), .3, emit=(1, .88, .70), power=26, base=1.2); tail = simple("Fly | tail light", (.3, .02, .02), .3, emit=(1, .04, .02), power=9, base=.25); off = simple("Fly | lamp off", (.6, .6, .58), .2); offr = simple("Fly | tail off", (.25, .02, .02), .3)
    lit = simple("Fly | bus windows", (.02, .025, .03), .08, emit=(1, .82, .58), power=1.6)
    for k in ("car", "suv", "van"): MATS[k] = [paint, glass, tyre, head, tail, paint]
    MATS["bus"] = [paint, lit, tyre, head, tail, red]; MATS["tram"] = [paint, lit, tyre, head, tail, red]
    colours = np.array([(.80, .80, .79), (.60, .61, .62), (.14, .14, .15), (.36, .37, .39), (.12, .20, .36), (.52, .09, .08), (.45, .40, .32), (.16, .26, .20)]); p = np.array([.22, .20, .22, .17, .08, .06, .03, .02]); F = {}
    for k in ("car", "suv", "van", "bus", "tram"):
        q = T[k]; n = q.shape[1]; c = colours[rng.choice(8, n, p=p)] * rng.uniform(.9, 1.1, (n, 1)); 
        if k == "van": c = np.where(rng.random((n, 1)) < .6, .8, c)
        if k in ("bus", "tram"): c = np.tile((.90, .68, .08), (n, 1))
        d = route(q[0, :, :2]); near = d < 800                                 # plain far shapes keep the frame time down
        for tag, m, far in ((k, near, False), (k + " far", ~near, True)): F[tag] = (fleet(f"Fly | {tag}", prototype(k, far), q[0, m, :3], q[0, m, 3], c[m]), q[:, m])
    # the pool of light in front of each car
    m = bpy.data.materials.new("Fly | beam"); m.use_nodes = True; m.surface_render_method = "BLENDED"; t = N.tree = m.node_tree; t.nodes.remove(t.nodes["Principled BSDF"]); x, y, z = split(N(N.node("ShaderNodeUVMap", uv_map="beam").outputs[0]))
    g = ramp(x, 0., .12) * ramp(x, .12, 1., 1., 0.); w = ramp((y - .5).abs(), 0., .5, 1., 0.); em = N.node("ShaderNodeEmission", {"Color": (1, .86, .66, 1), "Strength": g * g * w * w * night() * .55}); add = N.node("ShaderNodeAddShader"); t.links.new(em.outputs[0], add.inputs[0]); t.links.new(N.node("ShaderNodeBsdfTransparent").outputs[0], add.inputs[1]); t.links.new(add.outputs[0], t.nodes["Material Output"].inputs[0])
    beam = C.mesh("Fly | beam prototype", [(2.3, -.9, .14), (17, -2.9, .14), (17, 2.9, .14), (2.3, .9, .14)], [4], [0, 1, 2, 3], [m], link=False); uv = beam.data.uv_layers.new(name="beam"); uv.data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1]); beam.visible_shadow = False
    q = np.concatenate([T["car"], T["suv"], T["van"]], 1); q = q[:, route(q[0, :, :2]) < 1500]; F["beam"] = (fleet("Fly | beams", beam, q[0, :, :3], q[0, :, 3], np.ones((q.shape[1], 3))), q); F["beam"][0].visible_shadow = False
    s = T["parked"]; s = s[route(s[:, :2]) < 800]; n = len(s); suv = rng.random(n) < .35
    for k, mask in (("car", ~suv), ("suv", suv)):
        MATS[k] = [paint, glass, tyre, off, offr, paint]; fleet(f"Fly | parked {k}", prototype(k), s[mask, :3], s[mask, 3], colours[rng.choice(8, mask.sum(), p=p)])
    # painted boxes of the still scene: sink those inside the simulated area
    o = bpy.data.objects["City | cars"]; v = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get("co", v); b = v.reshape(-1, 8, 3); mid = b[:, :, :2].mean(1); X, Y, R = T["region"]; b[(np.abs(mid[:, 0] - X) < R) & (np.abs(mid[:, 1] - Y) < R), :, 2] = -300; o.data.vertices.foreach_set("co", v); o.data.update()
    return F


MATS = {}


def pose(F, t):
    i = min(int(t / .25), 10 ** 6)
    for ob, q in F.values():
        j = min(i, len(q) - 2); f = t / .25 - j; a, b = q[j], q[j + 1]; me = ob.data; p = a + (b - a) * f; p[:, 2] += .04
        me.vertices.foreach_set("co", p[:, :3].astype(np.float32).ravel()); me.attributes["vel"].data.foreach_set("vector", ((b - a)[:, :3] / .25).astype(np.float32).ravel()); me.attributes["turn"].data.foreach_set("vector", np.c_[np.zeros((len(p), 2)), p[:, 3]].astype(np.float32).ravel())
        ob.modifiers[0].node_group.nodes["t0"].inputs[1].default_value = sc.frame_current / FPS; me.update()


def light(u, t, w, sun, comp, cam):
    nt, el, az, power, colour, exposure, haze, stops, cloud, bloom = state(u); sc["night"] = float(nt); sc["clock"] = float(t); a, e = math.radians(az), math.radians(el); sun.data.energy = float(power); sun.data.color = colour
    sun.rotation_euler = Vector((-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), -math.sin(e))).to_track_quat("-Z", "Y").to_euler(); n = w.node_tree.nodes; sc.view_settings.exposure = float(exposure)
    for el_, c in zip(n["sky"].color_ramp.elements, stops): el_.color = (*c, 1)
    n["cloud"].outputs[0].default_value = (*cloud, 1); n["drift"].outputs[0].default_value = t * .010
    for k in ("sx", "sx2"): n[k].outputs[0].default_value = math.sin(a)
    for k in ("sy", "sy2"): n[k].outputs[0].default_value = math.cos(a)
    c = comp.nodes; put = lambda k, v: setattr(c[k].outputs[0], "default_value", float(v)); put("sx", math.sin(a)); put("sy", math.cos(a)); put("drift", t * 14); put("shade", min(1, power / 2.5)); put("thin", .000060 + .00002 * u); put("ground", .00011 + .00016 * u)
    for k, v in zip(("cx", "cy", "cz"), cam): put(k, v)
    c["haze"].outputs[0].default_value = (*haze, 1); c["bloom"].inputs["Strength"].default_value = float(bloom)


def main():
    t0 = time.time(); OUT.mkdir(parents=True, exist_ok=True)
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]: bpy.data.objects.remove(o)
    q = camera()
    if "--path" in C.argv: print(np.round(q[::48], 0)); return
    for i in bpy.data.images:
        if i.name.startswith("core.jpg"): i.filepath = str(D / "core_clean.jpg"); i.reload()
    aerial_image = C.image; C.image = lambda n, colour=True: aerial_image("core_clean.jpg" if n == "core.jpg" else n, colour)
    swap("City | ground", ground()); swap("City | water", river()); swap("City | concrete", deck()); import city_palace_top; city_palace_top.build(bpy.data.objects["Warsaw | Palace of Culture v2"]); relight(bpy.data.objects["Warsaw | Palace of Culture v2"]); import city_real; city_real.apply(); F = vehicles(); w, sun = world(); comp = compositor()
    before = sum(i.size[0] * i.size[1] * 4 for i in bpy.data.images) / 1e6; bpy.data.orphans_purge(do_recursive=True)      # replaced materials and their images only cost memory (nothing is saved)
    print("FLY images MB", round(before), "->", round(sum(i.size[0] * i.size[1] * 4 for i in bpy.data.images) / 1e6), [(i.name[:28], i.size[0], i.users) for i in sorted(bpy.data.images, key=lambda i: -i.size[0] * i.size[1])[:6]], flush=True)
    sc.view_settings.look = "None"; sc.view_settings.view_transform = "Khronos PBR Neutral"; r = sc.render; r.engine = "BLENDER_EEVEE"; wd = int(opt("--size", 1280)); r.resolution_x, r.resolution_y, r.resolution_percentage, r.fps = wd, wd * 9 // 16, 100, FPS
    e = sc.eevee; e.taa_render_samples = int(opt("--samples", 16)); e.use_raytracing = True; e.ray_tracing_options.resolution_scale = "2"; e.shadow_pool_size = "512"; e.shadow_resolution_scale = .6; e.use_shadows = True
    r.use_motion_blur = "--sharp" not in C.argv; r.motion_blur_shutter = .4; e.motion_blur_steps = 1; r.image_settings.file_format = "PNG"; a, b = map(int, opt("--frames", f"1:{LAST}").split(":")); print("FLY ready", round(time.time() - t0), flush=True)
    for f in range(a, b + 1, int(opt("--step", 1))) if "--at" not in C.argv else map(int, opt("--at", "").split(",")):
        file = OUT / f"{f:04d}.png"
        if file.exists() and "--force" not in C.argv: continue
        s = time.time(); sc.frame_set(f); t = (f - 1) / FPS; light((f - 1) / (LAST - 1), t, w, sun, comp, q[f, :3]); pose(F, t); r.filepath = str(file); bpy.ops.render.render(write_still=True); print("FLY frame", f, round(time.time() - s, 1), flush=True)
    return dict(q=q, F=F, w=w, sun=sun, comp=comp)


if __name__ == "__main__": G = main()
