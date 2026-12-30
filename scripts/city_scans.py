"""Scanned surfaces and a photographed sky (Blender; used by city_aerials.py --real2). CC0 files in data/raw/scans (ambientCG) and data/raw/sky (Poly Haven, 48 deg partly cloudy).

The scans only add light and dark detail: every colour still comes from the measured walls, roofs and ground.
"""
import math
import bpy
import city_build as C
from city_build import N, mix, ramp, scale, split, vec
RAW = C.ROOT / "data/raw"
MEAN = {}


def scan(name, u, v, size, gain=1.):
    """Brightness of a scan around 1, one tile = size metres; a second, turned and larger copy hides the repeats."""
    f = RAW / f"scans/{name}/{name}_1K-JPG_Color.jpg"; im = bpy.data.images.load(str(f), check_existing=True)
    if name not in MEAN:
        import numpy as np
        a = np.empty(len(im.pixels), np.float32); im.pixels.foreach_get(a); a = a.reshape(-1, 4)[:, :3]; a = np.where(a < .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4); MEAN[name] = float(a.mean())
    def one(a, b, s): r, g, q = split(N(N.node("ShaderNodeTexImage", [vec(a / s, b / s, 0.)], image=im).outputs[0])); return (r + g + q) * (1 / 3 / MEAN[name])
    a = one(u, v, size); b = one(u * .8 + v * .6, v * .8 - u * .6, size * 3.7); return N.m("MAXIMUM", 1 + (a * .55 + b * .45 - 1) * gain, .25)


def wall(u, z, colour):
    """Plaster on every wall, brick courses where the measured colour is brick red."""
    r, g, b = split(colour); brick = ramp(r - g * 1.28, .0, .05) * ramp(r, .62, .50); return brick * scan("Bricks051", u, z, 2.4, 1.1) + (1 - brick) * scan("Plaster001", u, z, 4., 1.5)


GROUND = {"tar": ("Asphalt022", 7., 1.0), "slab": ("PavingStones115A", 3., .35), "grass": ("Grass004", 6., .6)}


def use(ground):
    C.CLOSE = True; C.scan = wall; ground.scan = lambda k, x, y: scan(GROUND[k][0], x, y, *GROUND[k][1:])


def glass():
    """Tower glass, after city_real.apply(): every pane leans a little and differs in tone; large blank walls get a pane grid (invented: 1.4 m x 3.6 m with a spandrel band)."""
    blank = ("City | Rondo glass", "R1 | unresolved glass", "R1 lifts | backing", "Unverified glass", "R1 | shadow box"); n = []
    for m in bpy.data.materials:
        if not m.use_nodes: continue
        name = m.name; grid = name.startswith(blank); real = name.startswith(("R1 | coated", "R1 lifts | glazing", "LM | pane", "Q22 | September | Solar glass", "Q22 | September | Backpainted"))
        b = next((q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED"), None)
        if not b or not (grid or real): continue
        t = N.tree = m.node_tree; g = N.node("ShaderNodeNewGeometry"); x, y, z = split(N(g.outputs["Position"])); nx, ny, nz = split(N(g.outputs["True Normal"])); h = x * ny * -1 + y * nx; side = nz.abs() < .5
        u, v = h / 1.4, z / 3.6; a, tint = C.rand(u.floor(), v.floor(), (nx * 4 + ny * 9).floor()); f, _ = C.rand(v.floor(), 3., 1.); c = b.inputs["Base Color"]; old = N(c.links[0].from_socket) if c.is_linked else vec(*c.default_value[:3])
        r1 = name.startswith(("R1", "City | Rondo")); col = N(N.node("ShaderNodeVectorMath", [old, (1.30, 1.00, .84) if r1 else (1., 1., 1.)], operation="MULTIPLY").outputs[0]); col = scale(col, ramp(a, 0., 1., .72, 1.30) * ramp(f, 0., 1., .90, 1.10))
        if grid:
            band = (v.fract() < .27) * side; joint = (((u.fract() < .045) + (v.fract() < .02) + ((v.fract() - .27).abs() < .012)) > .5) * side
            col = mix(band * .75, mix(side, old, scale(vec(.062, .100, .108), ramp(a, 0., 1., .70, 1.25))), (.088, .122, .125)); col = mix(joint * .85, col, (.035, .042, .045)); t.links.new((.10 + band * .16 + joint * .4 + (1 - side) * .5).s, b.inputs["Roughness"]); t.links.new((side * .5 * (1 - joint)).s, b.inputs["Metallic"])
        lean = scale(N(N.node("ShaderNodeVectorMath", [tint, (.5, .5, .5)], operation="SUBTRACT").outputs[0]), side * .018); wave = N(N.node("ShaderNodeTexNoise", {"Vector": N(g.outputs["Position"]), "Scale": .35, "Detail": 1.}).outputs[1]); wave = scale(N(N.node("ShaderNodeVectorMath", [wave, (.5, .5, .5)], operation="SUBTRACT").outputs[0]), side * .012)
        nn = N(N.node("ShaderNodeVectorMath", [C.addc(C.addc(N(g.outputs["Normal"]), lean), wave)], operation="NORMALIZE").outputs[0]); t.links.new(nn.s, b.inputs["Normal"]); t.links.new(col.s, c); n.append(name)
    print("GLASS", len(n), n, flush=True)


def skyglass():
    """Glass tints were read from aerial photos, where walls mirror dark streets. A wall seen from below mirrors the sky: the tint turns paler as the mirrored ray rises above the horizon.
    Strength from street photos on Wikimedia Commons (note 42): glass has .2-.45 of the brightness of the sky beside it, Mennica and Rondo 1 .8-1.1."""
    n = 0; LIFT = lambda name: (.50, .54, .56) if "mennica" in name or name.startswith(("R1", "City | Rondo")) else (.24, .28, .315)
    for m in bpy.data.materials:                                                # a city prepared before with another strength
        if m.get("skyglass"):
            for q in m.node_tree.nodes:
                if q.type == "VECT_MATH" and q.operation == "ADD" and max(abs(a - b) for a, b in zip(q.inputs[1].default_value, (.42, .465, .50))) < 1e-4: q.inputs[1].default_value = LIFT(m.name); n += 1
    for m in bpy.data.materials:
        if m.get("skyglass") or not m.use_nodes or not m.name.startswith(("LM | g:", "LM | pane", "LM | winpane", "LM | vglass", "LM | hall", "LM | dcglass", "R1 | coated", "R1 lifts | glazing", "Q22 | September | Solar glass", "Q22 | September | Backpainted", "City | Rondo glass", "R1 | unresolved glass", "Unverified glass")): continue
        t = N.tree = m.node_tree; g = N.node("ShaderNodeNewGeometry"); up = ramp(split(N(g.outputs["Incoming"]))[2] * -1, -.10, .12, 0., 1.)      # height of the ray mirrored by an upright wall
        for b in [q for q in t.nodes if q.type == "BSDF_PRINCIPLED"]:
            c, e = b.inputs["Base Color"], b.inputs["Metallic"]; old = N(c.links[0].from_socket) if c.is_linked else vec(*c.default_value[:3]); me = N(e.links[0].from_socket) if e.is_linked else None; v = e.default_value
            t.links.new(mix(up, old, C.addc(scale(old, .40), LIFT(m.name))).s, c); t.links.new(((me * (1 - up) + up * .92) if me else (1 - up) * v + up * .92).s, e)
        m["skyglass"] = 1; n += 1
    print("GLASS sky tint", n, sum(m.name.startswith("LM | g:") for m in bpy.data.materials), flush=True)


def sky(w, haze, az, gain=1.3, sun_u=.5951):
    """Photographed sky turned so that its sun stands at az (degrees from north); the sun itself is cut out because the sun lamp gives that light."""
    t = N.tree = w.node_tree; x, y, z = split(N(N.node("ShaderNodeTexCoord").outputs["Generated"])); q = sun_u * 2 * math.pi - math.pi; a0 = math.atan2(-math.cos(q), math.sin(q)); k = a0 - math.radians(az); c, s = math.cos(k), math.sin(k)
    im = bpy.data.images.load(str(RAW / "sky/kloofendal_48d_partly_cloudy_puresky_4k.hdr"), check_existing=True); e = N(N.node("ShaderNodeTexEnvironment", [vec(x * c + y * s, y * c - x * s, N.m("MAXIMUM", z, .004))], image=im).outputs[0])
    e = N(N.node("ShaderNodeVectorMath", [scale(e, gain), (2.2, 2.2, 2.2)], operation="MINIMUM").outputs[0]); e = mix(ramp(z, 0., .13), (*haze, 1), e); t.links.new(e.s, t.nodes["Background"].inputs[0])
