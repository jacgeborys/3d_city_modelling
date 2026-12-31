"""Trees in three levels of detail around one camera (Blender; used by city_aerials.py --real2). Data: city_trees_data.py.

A crown is 30-70 small leaf puffs carried by a trunk and limbs, not a few large balls. build(camera position) replaces the "City | trees" objects in memory.
"""
import math
import bpy
import numpy as np
import city_build as C
from city_build import D, N, attr, material, mix, position, ramp, scale, split, vec
NEAR, MID = 420., 1500.


def puffs(kind, r, k):
    """Centres and radii of the leaf puffs in a unit crown (radius 1, z -1..1)."""
    d = r.normal(size=(k, 3)); d /= np.linalg.norm(d, axis=1)[:, None]; f = r.uniform(.45, 1., k) ** .5
    if kind == 3:
        z = r.uniform(-1, .95, k); a = r.uniform(0, 6.28, k); w = (1 - z) / 2 * .86 + .04; return np.c_[np.cos(a) * w * .75, np.sin(a) * w * .75, z], .10 + w * .30
    lump = 1 + .16 * np.sin(d[:, 0] * 3 + r.uniform(0, 6)) + .14 * np.sin(d[:, 1] * 4 + r.uniform(0, 6)); c = d * (f * lump * .78)[:, None]; c[:, 2] = np.where(c[:, 2] < 0, c[:, 2] * .85, c[:, 2])
    if kind == 2: c[:, :2] *= np.interp(c[:, 2], [-1, 0, 1], [.8, 1.05, .55])[:, None]
    return c, r.uniform(.17, .31, k) * (.88 if kind == 1 else 1.) * (50 / k) ** .33


def tree(kind, seed, leaves, k, trunk=True):
    r = np.random.default_rng(seed); c, s = puffs(kind, r, k); w = r.choice(k, leaves, p=s ** 2 / (s ** 2).sum()); d = r.normal(size=(leaves, 3)); d[:, 2] += .25; d /= np.linalg.norm(d, axis=1)[:, None]
    p = c[w] + d * (s[w] * r.uniform(.70, 1.12, leaves))[:, None] * (1, 1, .82); q = (math.sqrt(9. * (s ** 2).sum() / leaves) * r.uniform(.55, 1.15, leaves))[:, None]
    n = d * .8 + r.normal(size=(leaves, 3)) * .55; n /= np.linalg.norm(n, axis=1)[:, None]; n *= np.where((n * (p + d)).sum(1) < 0, -1, 1)[:, None]      # front faces outwards: Blender turns the normals of back faces, which made leaves black
    t = np.cross(n, r.normal(size=(leaves, 3))); t /= np.linalg.norm(t, axis=1)[:, None]; b = np.cross(n, t)
    V = np.stack([p - t * q * .55 - b * q * .4, p + t * q * .55 - b * q * .4, p + b * q * .7], 1).reshape(-1, 3); out = p / np.maximum(np.linalg.norm(p, axis=1), .15)[:, None]; m = out * .45 + d * .60 + n * .25 + (0, 0, .12); NN = np.repeat(m, 3, 0)
    depth = np.clip(np.linalg.norm(p, axis=1), 0, 1); tone = np.repeat((.62 + .45 * depth ** 1.5) * (.86 + .14 * d[:, 2]) * r.uniform(.78, 1.22, leaves) * r.uniform(.85, 1.15, k)[w], 3); F = [np.arange(leaves * 3).reshape(-1, 3)]; mat = [np.zeros(leaves, int)]; V = [V]; NN = [NN]; T = [tone]; at = leaves * 3
    def limb(a, e, ra, rb, m=5):
        nonlocal at
        a, e = np.array(a, float), np.array(e, float); x = e - a; x /= np.linalg.norm(x); u = np.cross(x, (1, .3, 0)); u /= np.linalg.norm(u); v = np.cross(x, u); g = np.linspace(0, 2 * math.pi, m + 1)[:-1]; ring = np.cos(g)[:, None] * u + np.sin(g)[:, None] * v; V.append(np.vstack([a + ring * ra, e + ring * rb])); NN.append(np.vstack([ring, ring])); T.append(np.ones(2 * m)); i = np.arange(m); j = (i + 1) % m
        F.append(at + np.vstack([np.c_[i, j, j + m], np.c_[i, j + m, i + m]])); mat.append(np.ones(2 * m, int)); at += 2 * m
    if trunk:
        limb((0, 0, -4), (0, 0, -.55), .075, .060, 6)                      # the lower part is under the ground
        for i in r.choice(k, min(k, 14 if leaves > 2500 else 5), replace=False):
            if kind != 3: limb((0, 0, r.uniform(-.75, -.35)), c[i] * .92, .034, .010, 4)
        if kind == 3: limb((0, 0, -.6), (0, 0, .9), .05, .01, 4)
    V, NN, T, F, mat = (np.concatenate(a) for a in (V, NN, T, F, mat)); me = bpy.data.meshes.new(f"Tree {kind} {leaves}"); me.vertices.add(len(V)); me.vertices.foreach_set("co", V.astype(np.float32).ravel()); me.loops.add(F.size); me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel()); me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, F.size, 3, dtype=np.int32)); me.polygons.foreach_set("material_index", mat.astype(np.int32)); me.polygons.foreach_set("use_smooth", np.ones(len(F), bool)); me.update(calc_edges=True)
    a = me.attributes.new("tone", "FLOAT", "POINT"); a.data.foreach_set("value", T.astype(np.float32)); NN /= np.linalg.norm(NN, axis=1)[:, None]; me.normals_split_custom_set_from_vertices(NN.tolist()); return me


def foliage(name, conifer=False):
    m, put = material(name); u = N(N.node("ShaderNodeObjectInfo").outputs["Random"]); x, y, z = split(position()); base = attr("leaf", "Color", "INSTANCER"); wide = N(N.node("ShaderNodeTexNoise", {"Vector": position(), "Scale": .02, "Detail": 2.}).outputs[0])
    hue = mix(u > .28, (.066, .086, .030), mix(u > .55, (.082, .098, .034), mix(u > .78, (.056, .076, .036), mix(u > .93, (.105, .108, .036), (.105, .098, .036)))))
    if conifer: hue = mix(u > .5, (.034, .058, .028), (.044, .066, .038))
    c = scale(mix(.12 if conifer else .30, hue, base), attr("tone", "Fac") * ramp(wide, .35, .65, .86, 1.12) * ramp(u * 7.3 - (u * 7.3).floor(), 0., 1., .82, 1.18) * 1.85)
    put(Base_Color=c, Roughness=.62, Specular_IOR_Level=.22, Emission_Color=scale(mix(1., c, C.SODIUM, "MULTIPLY"), C.clamp01(C.lampglow(x, y)) * C.night() * .35), Emission_Strength=1.)
    t = N.tree; p = t.nodes["Principled BSDF"]; back = N.node("ShaderNodeBsdfTranslucent", {"Color": scale(mix(1., c, (1.25, 1.35, .60), "MULTIPLY"), 1.)}); s = N.node("ShaderNodeMixShader"); s.inputs[0].default_value = .25; t.links.new(p.outputs[0], s.inputs[1]); t.links.new(back.outputs[0], s.inputs[2]); t.links.new(s.outputs[0], t.nodes["Material Output"].inputs[0])
    return m


def materials():
    return [foliage("Real | foliage"), C.simple("Real | bark", (.085, .070, .055), .9), foliage("Real | needles", True)]


def build(cam):
    for o in [o for o in bpy.data.objects if o.name.startswith("City | trees")]: bpy.data.objects.remove(o)
    T = np.load(D / "trees_v2.npz"); P, h, r, k = T["xyz"], T["h"], T["r"], T["kind"]; H = __import__("city_shape"); P[:, 2] = H.height(P[:, 0], P[:, 1]) + .05; P, ok = __import__("city_wz").trees(P); ok &= ~H.under(P[:, 0], P[:, 1], 1.); ok &= np.hypot(P[:, 0] - 1047, P[:, 1] - 1613) > 9; P, h, r, k, C0 = P[ok], h[ok], r[ok], k[ok], T["rgb"][ok]; on, N_ = __import__("city_squares").trees(P); P, h, r, k, C0 = P[on], h[on], r[on], k[on], C0[on]      # squares rebuilt since the LiDAR flight
    P = np.vstack([P, np.c_[N_[:, :2], H.height(N_[:, 0], N_[:, 1]) + .05]]).astype(np.float32); h, r, k, C0 = np.r_[h, N_[:, 2]].astype(np.float32), np.r_[r, N_[:, 3]].astype(np.float32), np.r_[k, np.zeros(len(N_), k.dtype)], np.vstack([C0, np.tile(np.median(C0, 0), (len(N_), 1))]); dist = np.min([np.linalg.norm(P - q, axis=1) for q in np.atleast_2d(np.array(cam, float))], 0)      # one camera or the points of a path
    if bpy.context.scene.get('crossings52'):
        import city_crossings52
        dist[city_crossings52.conflicts(P)] = np.inf
    mats = materials(); rng = np.random.default_rng(5); size = np.minimum(h * .46, np.where(k == 3, h * .46, np.where(k == 2, r * 1.6, r * 1.32)))
    at = P + np.c_[np.zeros((len(P), 2)), h - size]; col = np.clip(C0 * .5 + np.array([.27, .32, .17]) * .5, .02, .6); yaw = rng.uniform(0, 6.28, len(P)); var = rng.integers(0, 2, len(P)); out = []
    for name, lo, hi, leaves, n in (("near", 0, NEAR, 7500, 72), ("mid", NEAR, MID, 1100, 42), ("far", MID, 1e9, 170, 14)):
        for kind in range(4):
            for v in range(2):
                s = np.flatnonzero((dist >= lo) & (dist < hi) & (k == kind) & (var == v))
                if not len(s): continue
                o = C.scatter(f"Real | trees {name} {kind}{v}", np.zeros((3, 3)), np.array([[0, 1, 2]]), at[s], np.stack([r[s], r[s], size[s]], 1), yaw[s], col[s], mats[0]); pr = o.modifiers[0].node_group.nodes["Object Info"].inputs["Object"].default_value; pr.data = tree(kind, 10 * kind + v, leaves, n, name != "far"); [pr.data.materials.append(q) for q in (mats[2 if kind == 3 else 0], mats[1])]
        out.append((name, int(((dist >= lo) & (dist < hi)).sum())))
    print("TREES", out, flush=True)
