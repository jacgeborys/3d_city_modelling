"""Ground from vector data in Blender: sharp asphalt, paving, paths and lawns from the distance maps of city_ground.py, plus painted lines, crossings and rails.

Imported by city_ref_render.py, city_flyover.py and city_aerials.py: ground() replaces the photo-only material, marks() adds the flat quads on the terrain.
The aerial photo still sets the local tone and fills what no map layer covers (yards, building sites, pitches). Surface colours are chosen by eye.
"""
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import city_build as C
from city_build import D, N, material, mix, mix_f, night, ramp, rich, scale, simple, split, vec
import json
G = json.loads((D / "ground.json").read_text())


def sheet(name, x, y):
    w, s, size, _ = G["sheets"][name]; im = C.image("ground_core2.png" if name == "core" and (D / "ground_core2.png").exists() else f"ground_{name}.png", False); im.alpha_mode = "CHANNEL_PACKED"; u, v = (x - w) / size, (y - s) / size
    n = N.node("ShaderNodeTexImage", [vec(u, v, 0.)], image=im, extension="EXTEND"); return N(n.outputs[0]), N(n.outputs[1]), N.m("MAXIMUM", (u - .5).abs(), (v - .5).abs())


def scan(kind, x, y): return 1.                  # city_scans.py swaps in scanned surfaces


def ground():
    m, put = material("Ground | vector"); x, y, z = split(N(N.node("ShaderNodeNewGeometry").outputs["Position"])); p = vec(x, y, 0.)
    noise = lambda s, d=3., r=.6: N(N.node("ShaderNodeTexNoise", {"Vector": p, "Scale": s, "Detail": d, "Roughness": r}).outputs[0])
    photo = C.aerial(x, y); r, g, b = split(photo); lum = r * .3 + g * .55 + b * .15; fine, mid, wide = noise(1.3, 4.), noise(.13, 4.), noise(.018, 3.)
    core, ca, e = sheet("core", x, y); far, fa, _ = sheet("wide", x, y); f = e < .4985; c = mix(f, far, core); a = f * (ca - fa) + fa; R, P, S = split(c)
    d = lambda v: (v * 255 - 128) / G["steps"]                                      # metres inside the edge
    road, pave, soft, lawn = d(R), d(P), d(S) + (mid - .5) * 1.2, d(a) + (mid - .5) * .8; on = lambda v, w=.12: ramp(v, -w, w)
    tone = ramp(lum, .03, .30, .82, 1.16)                                       # the photo keeps large light and dark areas
    green = ramp(g - N.m("MAXIMUM", r, b), .004, .022) * .9
    grass = scale(mix(ramp(wide * .6 + mid * .4, .38, .62), (.052, .078, .024), (.105, .108, .044)), ramp(fine, .3, .7, .82, 1.16) * tone * scan("grass", x, y))
    yard = mix(.45, scale(rich(photo, .85), .44), scale(vec(.20, .19, .172), ramp(mid, .3, .7, .85, 1.12) * tone))
    col = mix(green, yard, grass); col = mix(on(lawn, .3), col, grass)
    earth = scale(vec(.255, .212, .150), ramp(fine, .3, .7, .88, 1.1) * tone); col = mix(on(soft, .3), col, earth)
    slab = scale(mix(ramp(wide, .42, .58), (.262, .250, .232), (.215, .210, .205)), ramp(fine, .3, .7, .92, 1.07) * ramp(mid, .3, .7, .90, 1.08) * tone * scan("slab", x, y)); col = mix(on(pave), col, slab)
    c_, s_ = .932, .3624; u, v = (x * c_ + y * s_) / 6, (y * c_ - x * s_) / 6; tint, _ = C.rand(u.floor(), v.floor(), 1.); joint = N.m("MINIMUM", N.m("PINGPONG", u, .5), N.m("PINGPONG", v, .5)); big = ramp(pave, 5., 6.5)
    col = scale(col, mix_f(big, 1., ramp(joint, .015, .03, .72, 1.) * ramp(tint, 0., 1., .84, 1.0)))      # large squares: 6 m panels along the street grid (invented)
    patch = N(N.node("ShaderNodeTexVoronoi", {"Vector": p, "Scale": .045}).outputs["Color"]); q = split(patch)[0]
    tar = scale(mix(ramp(wide, .4, .6), (.082, .084, .089), (.108, .108, .109)), ramp(fine, .3, .7, .94, 1.06) * ramp(mid, .3, .7, .86, 1.12) * ramp(q, 0., 1., .90, 1.08) * ramp(road, 0., .7, .80, 1.) * scan("tar", x, y)); col = mix(on(road + .20, .06), col, (.33, .325, .31)); col = mix(on(road, .06), col, tar)      # pale kerb round the asphalt
    return put(Base_Color=col, Specular_IOR_Level=.5 - on(road) * .3, Roughness=.94 - on(road) * ramp(mid, .35, .65, .10, .34), Emission_Color=scale(mix(1., col, C.SODIUM, "MULTIPLY"), C.lampglow(x, y) * night() * .80), Emission_Strength=1.)


def thin_trees():
    """Drop the trees city_ground.py found on roads, in walls and on park paths (same split into near / far and four shapes as city_build.py)."""
    import bmesh
    tr = np.load(D / "scatter.npz")["trees"]; keep = np.load(D / "trees_keep.npy"); X, Y = bpy.context.scene["city"][:2]; near = np.maximum(abs(tr[:, 0] - X), abs(tr[:, 1] - Y)) < 2600; gone = 0
    for name, sel in (("near", near), ("far", ~near)):
        for p in range(4):
            me = bpy.data.objects[f"City | trees {name} {p}"].data; k = keep[sel][p::4]; assert len(k) == len(me.vertices), (name, p); b = bmesh.new(); b.from_mesh(me); bmesh.ops.delete(b, geom=[v for v, q in zip(b.verts, k) if not q], context="VERTS"); b.to_mesh(me); b.free(); gone += int((~k).sum())
    print("GROUND trees dropped", gone, flush=True)


def covered(x, y):
    """True where the aerial photo was read for real paint (100 m tiles of city_paint_data.py)."""
    M = np.load(D / "paint.npz"); c, t = M["cover"], float(M["size"]); f = lambda a, b: np.floor((a + 1790) / t).astype(np.int64) * 100003 + np.floor((b + 2480) / t).astype(np.int64); return np.isin(f(np.asarray(x), np.asarray(y)), f(c[:, 0] + 1, c[:, 1] + 1))


def traced():
    """Real markings from the 2025 photo and kerb stones along the traced asphalt."""
    import city_shape as H, city_wz as Z, city_squares as Y
    from mathutils.geometry import tessellate_polygon
    M = np.load(D / "paint.npz"); V, F, K = [], [], []; n = 0; q = M["quads"]; L = np.hypot(*(q[:, 1] - q[:, 0]).T); W = np.hypot(*(q[:, 2] - q[:, 1]).T); q = np.where((L < W)[:, None, None], np.roll(q, -1, 1), q); parts = np.maximum(1, np.ceil(np.maximum(L, W) / 5.)).astype(int)      # long lines in 5 m pieces, so that they follow the ground
    i = np.repeat(np.arange(len(q)), parts); j = np.arange(len(i)) - np.repeat(np.r_[0, np.cumsum(parts)[:-1]], parts); a, b = (j / parts[i])[:, None], ((j + 1) / parts[i])[:, None]; q = q[i]; q = np.stack([q[:, 0] + (q[:, 1] - q[:, 0]) * a, q[:, 0] + (q[:, 1] - q[:, 0]) * b, q[:, 3] + (q[:, 2] - q[:, 3]) * b, q[:, 3] + (q[:, 2] - q[:, 3]) * a], 1); V.append(q.reshape(-1, 2)); f = np.arange(len(q) * 4).reshape(-1, 4); F += [f[:, [0, 1, 2]], f[:, [0, 2, 3]]]; K += [M["qkind"][i]] * 2; n = len(q) * 4
    P, r = M["pts"], np.r_[0, np.cumsum(M["ring"])]; at = 0
    for c, k in zip(M["rings"], M["pkind"]):
        R = [P[r[at + e]:r[at + e + 1]] for e in range(c)]; at += c; t = tessellate_polygon([[Vector((*p, 0)) for p in e.tolist()] for e in R])
        if t: V.append(np.vstack(R)); F.append(np.array(t) + n); K.append(np.full(len(t), k)); n += len(V[-1])
    V, F, K = np.vstack(V).astype(float), np.vstack(F), np.concatenate(K); c = V[F].mean(1); z = H.height(V[:, 0], V[:, 1]); a, b, c_ = (V[F[:, e]] for e in range(3)); turn = np.cross(b - a, c_ - a) < 0; F[turn] = F[turn][:, ::-1]; ok = ~H.under(*c.T) & ~Z.on_route(*c.T) & (np.ptp(z[F], 1) < 1.4) & ((K == 1) | Y.asphalt(*c.T)); F, K = F[ok], K[ok]; V = np.c_[V, z + .09]
    red = np.unique(F[K == 1]); V[red, 2] -= .03; ob = C.mesh("Ground | real paint", V, np.full(len(F), 3), F, [simple("Ground | paint", (.60, .60, .57), .7) if "Ground | paint" not in bpy.data.materials else bpy.data.materials["Ground | paint"], simple("Ground | cycle red", (.27, .085, .060), .85)], K.astype(np.int32)); ob.visible_shadow = False
    k = np.load(D / "kerbs.npz"); p, m = k["p"].astype(float), k["n"]; e = np.arange(len(p) - 1); e = e[~np.isin(e, np.cumsum(m) - 1)]; a, b = p[e], p[e + 1]; l = np.hypot(*(b - a).T); go = l > .05; a, b, l = a[go], b[go], l[go]; w = np.maximum(1, np.ceil(l / 5.)).astype(int); i = np.repeat(np.arange(len(a)), w); j = np.arange(len(i)) - np.repeat(np.r_[0, np.cumsum(w)[:-1]], w); s, t = (j / w[i])[:, None], ((j + 1) / w[i])[:, None]; a, b = a[i] + (b[i] - a[i]) * s, a[i] + (b[i] - a[i]) * t
    u = (b - a) / np.hypot(*(b - a).T)[:, None]; v = np.c_[-u[:, 1], u[:, 0]] * .13; q = np.stack([a - v, b - v, b + v, a + v], 1); z = H.height(q[..., 0], q[..., 1]); c = q.mean(1); ok = ~H.under(*c.T) & ~Z.on_route(*c.T) & (np.ptp(z, 1) < 1.2) & Y.asphalt(*c.T, rim=True); q, z = q[ok], z[ok]; top = np.concatenate([q, (z + .15)[..., None]], 2); low = np.concatenate([q, (z - .1)[..., None]], 2); S = np.concatenate([top, np.stack([low[:, 0], low[:, 1], top[:, 1], top[:, 0]], 1), np.stack([low[:, 2], low[:, 3], top[:, 3], top[:, 2]], 1)])
    C.mesh("Ground | kerbs", S.reshape(-1, 3), np.full(len(S), 4), mats=[simple("Ground | kerb", (.36, .355, .34), .85)]).visible_shadow = False; print("GROUND real paint", len(F), "kerb stones", len(q), flush=True)


def marks():
    """Paint, rails and track beds, dropped on the terrain mesh by ray."""
    o = bpy.data.objects["City | ground"]; me = o.data; v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", v); me.calc_loop_triangles(); t = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", t)
    tree = "wz" not in o and BVHTree.FromPolygons(v.reshape(-1, 3).tolist(), t.reshape(-1, 3).tolist()); M = np.load(D / "marks.npz"); q, k = M["quads"], M["kind"]; down = Vector((0, 0, -1)); z = np.empty(q.shape[:2], np.float32)
    for i, f in enumerate(q.tolist() if "wz" not in o else ()):
        for j, (a, b) in enumerate(f): h = tree.ray_cast(Vector((a, b, 500)), down)[0]; z[i, j] = h.z if h else -999
    if "wz" in o: import city_shape as H; z = H.height(q[..., 0], q[..., 1]).astype(np.float32); ok_ = ~H.under(*q.mean(1).T)
    else: ok_ = True
    ok = ok_ & (z.min(1) > -900) & (np.ptp(z, 1) < 1.4)      # nothing painted on a wall
    if "wz" in o: ok &= ~__import__("city_wz").on_route(*q.mean(1).T)
    traced = (D / "paint.npz").exists() and "wz" in o
    if traced: ok &= ~((k == 0) & covered(*q.mean(1).T))
    q, k, z = q[ok], k[ok], z[ok]; z += np.array([.09, .14, .05, .05])[k][:, None]
    mats = [simple("Ground | paint", (.60, .60, .57), .7), simple("Ground | rail", (.20, .19, .18), .35, .8), simple("Ground | tram bed", (.150, .145, .138), .9), simple("Ground | ballast", (.125, .108, .092), .95)]
    ob = C.mesh("Ground | marks", np.concatenate([q, z[..., None]], 2).reshape(-1, 3), np.full(len(q), 4), mats=mats, face_mat=k.astype(np.int32)); ob.visible_shadow = False; print("GROUND marks", np.bincount(k), flush=True)
    if traced: globals()["traced"]()
