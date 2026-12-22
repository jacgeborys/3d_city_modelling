"""Palace of Culture after dark and by day: floodlights that stand on the real ledges, dark recesses, lit offices, weathered stone.

Imported by city_flyover.py: relight(object). Per face it bakes, with rays against the Palace itself:
  "pfl"  x = height of the ledge or ground the light stands on, y = share of floodlight reaching the face, z = openness (soft contact shade)
Light levels and lit rooms are composed by eye, not measured.
"""
import math
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from city_build import N, addc, clamp01, mix, night, ramp, rand, scale, split, vec


def bake(ob, ground):
    me = ob.data; M = ob.matrix_world; R = M.to_3x3().inverted().transposed(); tree = BVHTree.FromPolygons([M @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons]); out = np.zeros((len(me.polygons), 3), np.float32); up = Vector((0, 0, 1)); seen = {}
    ring = [Vector((math.cos(a), math.sin(a), e)).normalized() for e in (.25, .9) for a in np.linspace(0, 2 * math.pi, 7)[:-1]]
    for i, p in enumerate(me.polygons):
        c = M @ p.center; n = (R @ p.normal).normalized(); key = (round(c.x * 2), round(c.y * 2), round(c.z), round(n.x * 4), round(n.y * 4), round(n.z * 2))      # small mouldings share a result
        if key in seen: out[i] = seen[key]; continue
        h = Vector((n.x, n.y, 0)); h = h.normalized() if h.length > .2 else Vector((0, 0, 0)); s = c + n * .15; foot = c + h * 3.5 + up * .3
        down = tree.ray_cast(foot, -up); base = max(down[0].z, ground) if down[0] else ground
        got = 0
        for side in (-7., 0., 7.):                                              # three lamps on that ledge, 4 m out
            lamp = Vector((c.x, c.y, base + .8)) + h * 4.5 + Vector((-h.y, h.x, 0)) * side; d = lamp - s; L = d.length
            if L > .1 and d.dot(n) > 0: got += (tree.ray_cast(s, d / L, L - .3)[0] is None) * (.35 + .65 * min(1, d.dot(n) / L * 3))
        dirs = [r for r in ring if r.dot(n) > .1] or [n]; op = sum(tree.ray_cast(s, r, 14.)[0] is None for r in dirs) / len(dirs)
        seen[key] = out[i] = (base, got / 3, op)
    a = me.attributes.get("pfl") or me.attributes.new("pfl", "FLOAT_VECTOR", "FACE"); a.data.foreach_set("vector", out.ravel()); return out


def relight(ob, ground=-1.):
    b = bake(ob, ground); print("PALACE baked", len(b), "ledges p10/50/90", np.percentile(b[:, 0], [10, 50, 90]).round(), "lit", b[:, 1].mean().round(2), "open", b[:, 2].mean().round(2), flush=True)
    for m in {s.material for s in ob.material_slots if s.material}:
        name = m.name.split("v2 ")[-1].split(".")[0]; t = N.tree = m.node_tree; b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED"); links = t.links; c = b.inputs["Base Color"]
        col = N(c.links[0].from_socket) if c.is_linked else vec(*c.default_value[:3]); x, y, z = split(N(N.node("ShaderNodeNewGeometry").outputs["Position"]))
        base, got, op = split(N(N.node("ShaderNodeAttribute", attribute_name="pfl").outputs["Vector"])); h = N.m("MAXIMUM", z - base, 0.)
        for k in ("Emission Color", "Emission Strength"):
            for l in list(b.inputs[k].links): links.remove(l)
        if name.startswith("glass") or name in ("curtain", "blind", "lit", "void"):
            fl = (z / 3.9).floor(); cell = ((x * .84 + y * .54) / 2.6).floor(), ((y * .84 - x * .54) / 2.6).floor(); r, _ = rand(*cell, fl); q, _ = rand(cell[0] + 31, cell[1], fl); k, _ = rand(fl, 9., 5.)
            on = (r < ramp(k * k, 0., 1., .10, .42)) * clamp01(night() * 9 - q * 7); links.new(mix(q, (1., .56, .26), (1., .80, .56)).s, b.inputs["Emission Color"]); links.new((on * ramp(q, 0., 1., .25, 1.1)).s, b.inputs["Emission Strength"]); continue
        # stone is not one tone: soot under ledges and in recesses, streaks, paler tower
        streak = N(N.node("ShaderNodeTexNoise", {"Vector": vec(x * .55, y * .55, z * .05), "Scale": 1., "Detail": 5., "Roughness": .6}).outputs[0]); blotch = N(N.node("ShaderNodeTexNoise", {"Vector": vec(x, y, z), "Scale": .045, "Detail": 3.}).outputs[0])
        if name not in ("spire", "gilt", "dial", "hand", "copper", "metal", "patina", "goldpaint", "dish", "bulb"):
            tone = ramp(op, .15, .95, .58, 1.04) * ramp(streak, .3, .7, .84, 1.08) * ramp(blotch, .35, .65, .88, 1.06) * ramp(z, 0., 190., .90, 1.06) * ramp(h, 0., 3., .86, 1.); col = scale(col, tone); links.new(col.s, c)
        # lamp pools rise from every ledge and die out; wings stay dim, the shaft is stronger, the crown is brightest
        level = ramp(base, 12., 45., .26, .66) + ramp(base, 60., 150., 0., .06); reach = ramp(base, 10., 60., 12., 34.); fall = N.m("EXPONENT", h * -1 / reach); lamp = N.m("SINE", (x * .84 + y * .54) * .7) * N.m("SINE", (y * .84 - x * .54) * .7)
        glow = level * (got * fall * ramp(lamp, -.6, .6, .72, 1.2) + .05 + .13 * op); 
        glow = glow * ramp(split(N(N.node("ShaderNodeNewGeometry").outputs["True Normal"]))[2], .5, .9, 1., .22)      # flat roofs get no floodlight
        if name in ("spire", "gilt", "dial", "goldpaint"): glow = N.m("MAXIMUM", glow, .42)
        tint = mix(ramp(base, 20., 110.), (1., .62, .32), (1., .84, .62)); links.new(mix(1., tint, col, "MULTIPLY").s, b.inputs["Emission Color"]); links.new((night() * glow * 1.7).s, b.inputs["Emission Strength"])
