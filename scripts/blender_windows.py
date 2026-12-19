"""Replace sticker walls by walls with real window openings (from windows.json, detected in the oblique photo).
Geometry per window: opening in the wall, 4 reveal faces (depth D), glass at depth D (glass shows the photo's own window
pixels, darkened + glossy), white frame ring + central mullion for wide windows (generic detail), and a sill.
uvfun(x, y, z, key, k) -> (u, v) maps a 3D point to the oblique mosaic exactly like the sticker walls."""
import bpy, bmesh, json, math
from mathutils import Vector

D = 0.22; FR = 0.06; SILL = 0.07

def mats(wallcol):
    def mk(name, col, rough, spec=0.5):
        m = bpy.data.materials.get(name)
        if m: return m
        m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
        try: b.inputs["Specular IOR Level"].default_value = spec
        except Exception: pass
        return m
    return mk("frame_white", (0.75, 0.75, 0.73), 0.4), mk("sill", (0.55, 0.55, 0.55), 0.6)

def reveal_mat(wallcol):
    name = "reveal_%02x%02x%02x" % tuple(int(c * 255) for c in wallcol)
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    lin = [((c + 0.055) / 1.055) ** 2.4 for c in wallcol]   # sRGB -> linear
    b.inputs["Base Color"].default_value = (*[c * 0.9 for c in lin], 1); b.inputs["Roughness"].default_value = 0.85; return m

def glass_mat(k, image):
    name = "glass_" + k
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = image; t.extension = 'EXTEND'
    mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs[0].default_value = 1.0
    mul.inputs[7].default_value = (0.35, 0.37, 0.4, 1); nt.links.new(t.outputs[0], mul.inputs[6]); nt.links.new(mul.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.04
    try: b.inputs["Specular IOR Level"].default_value = 1.0
    except Exception: pass
    return m

def remove_wall_faces(ob, p0, p1, n, tol=0.25):
    """delete building faces lying on wall segment p0-p1 with outward normal n; return their z range"""
    me = ob.data; bm = bmesh.new(); bm.from_mesh(me); bm.normal_update()
    a = Vector((p0[0], p0[1])); b_ = Vector((p1[0], p1[1])); d = (b_ - a); L = d.length; d /= L; nn = Vector(n)
    kill = []; zmin = 1e9; zmax = -1e9
    for f in bm.faces:
        if abs(f.normal.z) > 0.1 or Vector((f.normal.x, f.normal.y)).normalized().dot(nn) < 0.95: continue
        ok = True
        for v in f.verts:
            q = Vector((v.co.x, v.co.y)) - a; t = q.dot(d); dist = abs(q.x * d.y - q.y * d.x)
            if dist > tol or t < -tol or t > L + tol: ok = False; break
        if ok:
            kill.append(f)
            for v in f.verts: zmin = min(zmin, v.co.z); zmax = max(zmax, v.co.z)
    bmesh.ops.delete(bm, geom=kill, context='FACES'); bm.to_mesh(me); bm.free()
    return len(kill), zmin, zmax

def build_wall(W_, zlo, zhi, uvfun, mat_wall, mat_glass, mat_rev, mat_frame, mat_sill):
    (x1, y1), (x2, y2) = W_["p"]; L = math.hypot(x2 - x1, y2 - y1); d = Vector(((x2 - x1) / L, (y2 - y1) / L, 0)); n = Vector((W_["n"][0], W_["n"][1], 0))
    o = Vector((x1, y1, 0)); zb = W_["zb"]
    P = lambda t, z, depth=0.0: o + d * t + Vector((0, 0, z)) - n * depth
    wins = [(w[0], w[1], zb + w[2], zb + w[3]) for w in W_["windows"] if zb + w[3] < zhi - 0.2 and zb + w[2] > zlo + 0.2]
    bm = bmesh.new(); uv = bm.loops.layers.uv.verify()
    def quad(ps, mi, uvmode="wall"):
        vs = [bm.verts.new(p) for p in ps]
        try: f = bm.faces.new(vs)
        except ValueError: return
        f.material_index = mi
        for l, p in zip(f.loops, ps):
            if uvmode == "wall": l[uv].uv = uvfun(p.x, p.y, p.z)
            elif uvmode == "glass":  # photo pixels of the window on the wall plane
                q = p + n * D; l[uv].uv = uvfun(q.x, q.y, q.z)
    # wall cells: split at all window edges; skip cells inside a window
    ts = sorted({0.0, L} | {w[0] for w in wins} | {w[1] for w in wins}); zs = sorted({zlo, zhi} | {w[2] for w in wins} | {w[3] for w in wins})
    for i in range(len(ts) - 1):
        for j in range(len(zs) - 1):
            tm = (ts[i] + ts[i + 1]) / 2; zm = (zs[j] + zs[j + 1]) / 2
            if any(w[0] < tm < w[1] and w[2] < zm < w[3] for w in wins): continue
            quad([P(ts[i], zs[j]), P(ts[i + 1], zs[j]), P(ts[i + 1], zs[j + 1]), P(ts[i], zs[j + 1])], 0)
    for (t0, t1, z0, z1) in wins:
        # reveals (normals pointing into the opening)
        quad([P(t0, z0), P(t0, z1), P(t0, z1, D), P(t0, z0, D)], 2, None)
        quad([P(t1, z0), P(t1, z0, D), P(t1, z1, D), P(t1, z1)], 2, None)
        quad([P(t0, z1), P(t1, z1), P(t1, z1, D), P(t0, z1, D)], 2, None)
        quad([P(t0, z0), P(t0, z0, D), P(t1, z0, D), P(t1, z0)], 2, None)
        quad([P(t0, z0, D), P(t0, z1, D), P(t1, z1, D), P(t1, z0, D)], 1, "glass")
        # frame ring (slightly in front of glass) + mullion for wide windows
        fd = D - 0.05
        for (a0, a1, b0, b1) in [(t0, t1, z0, z0 + FR), (t0, t1, z1 - FR, z1), (t0, t0 + FR, z0, z1), (t1 - FR, t1, z0, z1)] + \
                ([((t0 + t1) / 2 - FR / 2, (t0 + t1) / 2 + FR / 2, z0, z1)] if t1 - t0 > 1.1 else []):
            quad([P(a0, b0, fd), P(a1, b0, fd), P(a1, b1, fd), P(a0, b1, fd)], 3, None)
        # sill: thin slab protruding below the opening
        s0, s1 = t0 - 0.05, t1 + 0.05; zt = z0; zs_ = z0 - 0.05; out = -SILL
        quad([P(s0, zt, out), P(s1, zt, out), P(s1, zt, 0.02), P(s0, zt, 0.02)], 4, None)
        quad([P(s0, zs_, out), P(s1, zs_, out), P(s1, zt, out), P(s0, zt, out)], 4, None)
    me = bpy.data.meshes.new("winwall"); bm.to_mesh(me); bm.free()
    for m in (mat_wall, mat_glass, mat_rev, mat_frame, mat_sill): me.materials.append(m)
    # face normals must point outwards (wall) / into the opening (reveals): fix by consistency against viewpoint outside
    ob = bpy.data.objects.new("winwall", me); bpy.context.scene.collection.objects.link(ob)
    for poly in me.polygons:
        c = poly.center; probe = (c + n * 1.0) if poly.material_index in (0, 1, 3, 4) else None
        if probe is not None and poly.normal.dot(probe - c) < 0: poly.flip()
    me.update(); return ob, len(wins)
