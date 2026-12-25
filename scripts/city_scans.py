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
    C.scan = wall; ground.scan = lambda k, x, y: scan(GROUND[k][0], x, y, *GROUND[k][1:])


def sky(w, haze, az, gain=1.3, sun_u=.5951):
    """Photographed sky turned so that its sun stands at az (degrees from north); the sun itself is cut out because the sun lamp gives that light."""
    t = N.tree = w.node_tree; x, y, z = split(N(N.node("ShaderNodeTexCoord").outputs["Generated"])); q = sun_u * 2 * math.pi - math.pi; a0 = math.atan2(-math.cos(q), math.sin(q)); k = a0 - math.radians(az); c, s = math.cos(k), math.sin(k)
    im = bpy.data.images.load(str(RAW / "sky/kloofendal_48d_partly_cloudy_puresky_4k.hdr"), check_existing=True); e = N(N.node("ShaderNodeTexEnvironment", [vec(x * c + y * s, y * c - x * s, N.m("MAXIMUM", z, .004))], image=im).outputs[0])
    e = N(N.node("ShaderNodeVectorMath", [scale(e, gain), (2.2, 2.2, 2.2)], operation="MINIMUM").outputs[0]); e = mix(ramp(z, 0., .13), (*haze, 1), e); t.links.new(e.s, t.nodes["Background"].inputs[0])
