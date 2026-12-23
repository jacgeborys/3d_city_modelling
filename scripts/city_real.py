"""Realism pass over the saved city scene, tuned against real photos (see city_ref_render.py): foliage, contact shade, plaster, roof plant, Palace spire.

import city_real; city_real.apply()      changes the open scene in memory only. Roof plant, tree species and stains are invented; places, sizes and base colours come from the data.
"""
import math
import bpy, bmesh
import numpy as np
import city_build as C
from city_build import N, attr, clamp01, lampglow, material, mix, night, position, ramp, rand, scale, simple, split, vec


def remap(old, new):
    o = bpy.data.materials.get(old)
    if o: o.user_remap(new)


# ---------------------------------------------------------------- trees
def crown(seed, conifer=False):
    """Leaf tufts on a lumpy crown around a dark core; normals point outwards so the crown is lit as one soft body."""
    r = np.random.default_rng(seed); n = 620; k = 10; a = r.uniform(0, 6.28, k); c = np.c_[np.cos(a), np.sin(a), r.uniform(-.7, .9, k)] * r.uniform(.30, .52, (k, 1)); c[0] = 0; s = r.uniform(.40, .60, k); s[0] = .70
    if conifer: z = np.linspace(-.9, .85, k); c = np.c_[np.zeros((k, 2)), z]; s = np.interp(z, [-.9, .85], [.62, .12])
    d = r.normal(size=(n, 3)); d /= np.linalg.norm(d, axis=1)[:, None]; w = r.choice(k, n, p=s ** 2 / (s ** 2).sum()); p = c[w] + d * s[w][:, None] * r.uniform(.84, 1.14, (n, 1))
    t = np.cross(d, r.normal(size=(n, 3))); t /= np.linalg.norm(t, axis=1)[:, None]; b = np.cross(d, t) + d * r.uniform(-.7, .7, (n, 1)); q = r.uniform(.045, .115, (n, 1)); t, b = t * q, b * q * .8
    V = np.stack([p - t - b * .6, p + t - b * .5, p + b], 1).reshape(-1, 3); nn = p / np.maximum(np.linalg.norm(p, axis=1), .1)[:, None] * .75 + d * .45 + (0, 0, .15); F = [tuple(range(i * 3, i * 3 + 3)) for i in range(n)]
    v, f = C.blob(1, 0); core = [(v * s[i] * .84 + c[i], f + len(V) + j * len(v)) for j, i in enumerate(range(0, k, 2))]; NN = np.vstack([np.repeat(nn, 3, 0)] + [v] * len(core)); V = np.vstack([V] + [x for x, _ in core]); F += [tuple(q) for _, g in core for q in g.tolist()]
    me = bpy.data.meshes.new(f"Crown {seed}"); me.from_pydata(V.tolist(), [], [tuple(int(i) for i in q) for q in F]); me.update(calc_edges=True); me.polygons.foreach_set("use_smooth", np.ones(len(F), bool)); NN /= np.linalg.norm(NN, axis=1)[:, None]; me.normals_split_custom_set_from_vertices([tuple(float(i) for i in q) for q in NN]); return me


def foliage():
    m, put = material("Real | leaves"); x, y, z = split(position()); u = N(N.node("ShaderNodeObjectInfo").outputs["Random"]); base = attr("leaf", "Color", "INSTANCER"); n = N(N.node("ShaderNodeTexNoise", {"Vector": position(), "Scale": .7, "Detail": 4.}).outputs[0])
    kind = mix(u > .30, (.045, .078, .028), mix(u > .62, (.075, .115, .034), mix(u > .90, (.120, .140, .045), (.085, .070, .040)))); c = scale(mix(.62, base, kind), ramp(n, .3, .7, .60, 1.35))
    return put(Base_Color=c, Roughness=.75, Specular_IOR_Level=.25, Emission_Color=scale(mix(1., c, C.SODIUM, "MULTIPLY"), clamp01(lampglow(x, y)) * night() * .35), Emission_Strength=1.)


def trees():
    m = foliage(); k = 0
    for o in list(bpy.data.objects):
        if o.name.startswith("City | trees") and "prototype" in o.name:
            if " near " in o.name: o.data = crown(k, k == 3); k += 1
            o.data.materials.clear(); o.data.materials.append(m)
    print("REAL crowns", k, flush=True)


# ---------------------------------------------------------------- roofs
def roof():
    m, put = material("Real | roof"); x, y, z = split(position()); pitched, seed, height = split(attr("rk")); own = attr("roof", "Color"); noise = N(N.node("ShaderNodeTexNoise", {"Vector": position(), "Scale": .30, "Detail": 6., "Roughness": .65}).outputs[0])
    photo = (height < 32) * (pitched < .5); c = mix(photo * .85, own, C.rich(__import__("city_special").photo(x, y), 1.1)); g = split(c)[1]; c = scale(c, ramp(g, .10, .50, .50, .78) * ramp(noise, .3, .7, .80, 1.14)); tar, _ = rand(seed * 41, 2., 7.); c = mix((tar > .60) * (1 - pitched) * .75, c, scale(vec(.075, .077, .082), ramp(noise, .3, .7, .7, 1.3)))
    c = scale(c, (1 - .16 * pitched * ((z * 3.2).fract() < .22)) * shade(9.)); return put(Base_Color=c, Roughness=.80, Emission_Color=scale(mix(1., c, C.SODIUM, "MULTIPLY"), clamp01(lampglow(x, y)) * night() * .10), Emission_Strength=1.)


def shade(dist): return ramp(N(N.node("ShaderNodeAmbientOcclusion", {"Distance": dist}, samples=8).outputs["AO"]), 0., 1., .30, 1.06)


def plant():
    """Chimneys, vents, air handling units and stair heads on flat roofs within 3 km of the centre."""
    me = bpy.data.objects["City | roofs"].data; n = len(me.polygons); co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3); nz = np.empty(n * 3, np.float32); me.polygons.foreach_get("normal", nz); nz = nz.reshape(-1, 3)[:, 2]
    ar, ls, lt, ce = np.empty(n, np.float32), np.empty(n, np.int32), np.empty(n, np.int32), np.empty(n * 3, np.float32); me.polygons.foreach_get("area", ar); me.polygons.foreach_get("loop_start", ls); me.polygons.foreach_get("loop_total", lt); me.polygons.foreach_get("center", ce); ce = ce.reshape(-1, 3); lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", lv)
    r = np.random.default_rng(8); pick = np.flatnonzero((nz > .985) & (ar > 70) & (np.hypot(ce[:, 0] - 100, ce[:, 1] - 200) < 3000)); P, S, Y, K = [], [], [], []
    for i in pick:
        v = co[lv[ls[i]:ls[i] + lt[i]]]; e = np.roll(v, -1, 0) - v; j = int(np.argmax(np.hypot(e[:, 0], e[:, 1]))); yaw = math.atan2(e[j, 1], e[j, 0]); c = v.mean(0); x, y = v[:, 0], v[:, 1]; x2, y2 = np.roll(x, -1), np.roll(y, -1)
        for _ in range(int(min(ar[i] / 55, 45) * r.uniform(.6, 1.4)) + 1):
            q = r.uniform(v[:, :2].min(0), v[:, :2].max(0)); t = c[:2] + (q - c[:2]) * 1.16; ok = lambda p: np.count_nonzero(((y > p[1]) != (y2 > p[1])) & (p[0] < (x2 - x) * (p[1] - y) / np.where(y2 == y, 1e-6, y2 - y) + x)) % 2 == 1
            if not (ok(q) and ok(t)): continue
            h = r.choice(4, p=[.42, .30, .20, .08]); s = [(.55, r.uniform(.6, 1.6), r.uniform(.5, .9)), (.22, .22, r.uniform(.4, .8)), (r.uniform(.8, 2.), r.uniform(.6, 1.3), r.uniform(.5, .9)), (2.2, 1.6, 1.35)][h]
            if ar[i] < 200 and h == 3: continue
            P.append((*q, c[2] + s[2] * .95)); S.append(s); Y.append(yaw); K.append(h)
    K = np.array(K); col = np.array([(.62, .55, .48), (.55, .56, .57), (.66, .67, .68), (.60, .58, .54)])[K] * r.uniform(.6, 1.12, (len(K), 1)); v = np.array([(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)], float); f = np.array([(4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)])
    m, put = material("Real | roof plant"); put(Base_Color=attr("leaf", "Color", "INSTANCER"), Roughness=.7); o = C.scatter("Real | roof plant", v, f, np.array(P), np.array(S), np.array(Y), col, m); o.modifiers[0].node_group.nodes["Object Info"].inputs["Object"].default_value.data.polygons.foreach_set("use_smooth", np.zeros(len(f), bool)); print("REAL roof plant", len(K), "on", len(pick), "roofs", flush=True)


# ---------------------------------------------------------------- Palace spire
def spire():
    o = bpy.data.objects["Warsaw | Palace of Culture v2"]; me = o.data; names = [m.name.split("v2 ")[-1].split(".")[0] for m in me.materials]; M = o.matrix_world; idx = names.index("spire"); fs = [p for p in me.polygons if p.material_index == idx]; vs = np.array([M @ me.vertices[i].co for p in fs for i in p.vertices]); lo, hi = vs[:, 2].min(), vs[:, 2].max(); cx, cy = vs[vs[:, 2] > hi - 20][:, :2].mean(0)
    print("REAL spire", round(lo, 1), round(hi, 1), "at", round(cx, 1), round(cy, 1), "width", np.ptp(vs[:, 0]).round(1), flush=True); b = bmesh.new(); b.from_mesh(me); I = M.inverted(); bmesh.ops.delete(b, geom=[f for f in b.faces if (M @ f.calc_center_median()).z > lo - .2 and names[f.material_index] in ("spire", "gilt", "metal")], context="FACES"); b.to_mesh(me); b.free()
    V, F, K = [], [], []
    def bar(p, q, w, m):
        p, q = np.array(p, float), np.array(q, float); d = q - p; d /= np.linalg.norm(d); a = np.cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0)); a /= np.linalg.norm(a); c = np.cross(d, a); k = len(V); V.extend([tuple(e + (a * s + c * t) * w / 2) for e in (p, q) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]); F.extend([(k + i, k + (i + 1) % 4, k + 4 + (i + 1) % 4, k + 4 + i) for i in range(4)]); K.extend([m] * 4)
    def lathe(prof, m, n=12):
        k = len(V); V.extend([(cx + r * math.cos(t), cy + r * math.sin(t), z) for r, z in prof for t in np.linspace(0, 2 * math.pi, n + 1)[:-1]]); F.extend([(k + i * n + j, k + i * n + (j + 1) % n, k + (i + 1) * n + (j + 1) % n, k + (i + 1) * n + j) for i in range(len(prof) - 1) for j in range(n)]); K.extend([m] * n * (len(prof) - 1))
    H = hi - lo; z0 = lo + H * .17                                             # dark neck and bulb, then the gilded lattice, a ring near the top and the needle
    lathe([(1.9, lo - .5), (1.5, lo + H * .03), (1.15, lo + H * .06), (1.2, lo + H * .075), (1.95, lo + H * .10), (2.1, lo + H * .12), (1.8, lo + H * .145), (1.0, lo + H * .165), (.9, z0)], 1)
    z1 = lo + H * .80; lev = np.linspace(z0, z1, 19); rad = np.interp(lev, [z0, z1], [1.02, .55]); ring = lambda r, z: [(cx + r * math.cos(t), cy + r * math.sin(t), z) for t in np.linspace(0, 2 * math.pi, 7)[:-1]]
    for i in range(18):
        a, c = ring(rad[i], lev[i]), ring(rad[i + 1], lev[i + 1])
        for j in range(6): bar(a[j], c[j], .20, 0); bar(a[j], c[(j + 1) % 6], .10, 0); bar(a[j], a[(j + 1) % 6], .13, 0)
    lathe([(.42, z0), (.25, z1)], 0, 8); lathe([(.5, z1), (1.05, z1 + .7), (1.05, z1 + 1.4), (.45, z1 + 2.2), (.28, z1 + 3), (.16, hi - .3), (.02, hi)], 0, 10)
    gold = simple("Real | gilt lattice", (.60, .40, .12), .38, .75, emit=(1., .72, .34), power=.16); dark = simple("Real | spire bulb", (.045, .042, .038), .45, .3); C.mesh("Real | Palace spire", V, [4] * len(F), np.array(F), [gold, dark], K)


def glass_and_stone():
    """Tower glass is a dark blue mirror of the sky; the Palace is ochre sandstone and limestone, not grey."""
    n = 0
    for m in bpy.data.materials:
        if not m.use_nodes: continue
        b = next((q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED"), None); name = m.name.lower()
        if not b: continue
        N.tree = m.node_tree; c = b.inputs["Base Color"]; get = lambda: N(c.links[0].from_socket) if c.is_linked else vec(*c.default_value[:3]); mul = lambda k: m.node_tree.links.new(N(N.node("ShaderNodeVectorMath", [get(), k], operation="MULTIPLY").outputs[0]).s, c)
        if "palace v2" in name and not any(k in name for k in ("glass", "void", "hand", "dial", "copper", "metal", "gilt", "patina", "stain", "seam", "bulb", "goldpaint", "steel", "dish")): mul((1.05, 1.0, .87))
        elif not name.startswith(("fly", "city", "real")) and "palace" not in name and any(k in name for k in ("glass", "glaz", "pane")): mul((.50, .58, .70)); n += 1
    print("REAL glass", n, flush=True)


def apply():
    glass_and_stone()
    C.shade = shade; remap("City | facade", C.facade()); remap("City | roof", roof()); trees(); plant()
    if not bpy.data.objects["Warsaw | Palace of Culture v2"].get("top v3"): spire()      # city_palace_top.py brings its own spire
