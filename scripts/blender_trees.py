"""Procedural deciduous tree prototypes for instancing (shared mesh data -> Cycles instances; generic, not species-accurate).
Crown space: radius ~1 horizontally, centre z=0, half-height 1 (object scaled per tree to LiDAR r / crown height).
Each prototype = branch skeleton (tapered tubes) + ~1500 opaque irregular leaf clumps in a lumpy crown shell.
Leaf colour = object colour (Object Info) x per-clump variation (face attribute 'var'). Trunk is a separate shared mesh."""
import bpy, bmesh, random, math
from mathutils import Vector, Matrix, noise

def leaf_material():
    m = bpy.data.materials.get("leaf")
    if m: return m
    m = bpy.data.materials.new("leaf"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; out = nt.nodes["Material Output"]
    oi = nt.nodes.new("ShaderNodeObjectInfo"); at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "var"
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = 0.55; mr.inputs["To Max"].default_value = 1.5
    nt.links.new(at.outputs["Fac"], mr.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs[0].default_value = 1.0
    nt.links.new(oi.outputs["Color"], mul.inputs[6]); nt.links.new(mr.outputs[0], mul.inputs[7])
    nt.links.new(mul.outputs[2], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.65
    try: b.inputs["Specular IOR Level"].default_value = 0.35
    except Exception: pass
    # thin-leaf translucency: mix in a Translucent BSDF
    tl = nt.nodes.new("ShaderNodeBsdfTranslucent"); nt.links.new(mul.outputs[2], tl.inputs["Color"])
    ms = nt.nodes.new("ShaderNodeMixShader"); ms.inputs[0].default_value = 0.25
    nt.links.new(b.outputs[0], ms.inputs[1]); nt.links.new(tl.outputs[0], ms.inputs[2]); nt.links.new(ms.outputs[0], out.inputs["Surface"])
    return m

def bark_material():
    m = bpy.data.materials.get("bark")
    if m: return m
    m = bpy.data.materials.new("bark"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.075, 0.065, 0.055, 1); b.inputs["Roughness"].default_value = 0.95; return m

def envelope(d, rnd_lumps, off):
    """lumpy crown radius in direction d (unit vector)"""
    k = 1.0
    for c, a in rnd_lumps: k += a * max(d.dot(c), 0) ** 4
    k += 0.16 * noise.noise(d * 2.2 + off) + 0.06 * noise.noise(d * 6 + off)
    if d.z < -0.2: k *= 0.8 + 0.2 * (1 + d.z)
    return 0.78 * k

def tube(bm, p0, p1, r0, r1, seg=5):
    ax = p1 - p0; L = ax.length
    if L < 1e-4: return
    q = ax.normalized().to_track_quat('Z', 'Y'); ring0 = []; ring1 = []
    for i in range(seg):
        a = 2 * math.pi * i / seg; v = q @ Vector((math.cos(a), math.sin(a), 0))
        ring0.append(bm.verts.new(p0 + v * r0)); ring1.append(bm.verts.new(p1 + v * r1))
    for i in range(seg):
        j = (i + 1) % seg; f = bm.faces.new([ring0[i], ring0[j], ring1[j], ring1[i]]); f.material_index = 1; f.smooth = True

def clump(bm, c, size, rnd, var_layer):
    """irregular opaque leaf clump: jagged 7-gon, random orientation"""
    n = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.3, 1))).normalized()
    q = n.to_track_quat('Z', 'Y'); vs = []
    for i in range(7):
        a = 2 * math.pi * i / 7 + rnd.uniform(-0.25, 0.25); rr = size * rnd.uniform(0.55, 1.0)
        vs.append(bm.verts.new(c + q @ Vector((math.cos(a) * rr, math.sin(a) * rr, rnd.uniform(-0.25, 0.25) * size))))
    f = bm.faces.new(vs); f.material_index = 0; f[var_layer] = rnd.random(); f.smooth = False

def make_tree(seed, n_branch=26, n_clump=5000):
    rnd = random.Random(seed); bm = bmesh.new(); var = bm.faces.layers.float.new("var")
    lumps = [(Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.5, 1))).normalized(), rnd.uniform(0.2, 0.5)) for _ in range(7)]
    off = Vector((rnd.uniform(0, 50), rnd.uniform(0, 50), rnd.uniform(0, 50)))
    base = Vector((0, 0, -1.25)); fork = Vector((rnd.uniform(-.08, .08), rnd.uniform(-.08, .08), rnd.uniform(-0.55, -0.25)))
    tube(bm, base, fork, 0.07, 0.055)
    tips = []
    for i in range(n_branch):
        d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.35, 1))).normalized()
        tip = d * envelope(d, lumps, off) * rnd.uniform(0.6, 0.85)
        st = fork + Vector((0, 0, rnd.uniform(0, 0.5))); mid = st.lerp(tip, 0.5) + Vector((0, 0, rnd.uniform(0.05, 0.15)))
        tube(bm, st, mid, 0.035, 0.022); tube(bm, mid, tip, 0.022, 0.008); tips.append((st, mid, tip))
        for _ in range(3):   # twigs
            a = mid.lerp(tip, rnd.uniform(0.2, 0.9)); e = a + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.2, 1))).normalized() * 0.25
            tube(bm, a, e, 0.009, 0.004, seg=3)
    made = 0; tries = 0
    while made < n_clump and tries < n_clump * 20:
        tries += 1
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized(); R = envelope(d, lumps, off)
        t = rnd.random() ** 0.3                           # dense towards the shell
        p = d * R * (0.45 + 0.6 * t)
        # holes: thin out where low-frequency noise is low -> see-through gaps between clumps
        if noise.noise(p * 2.6 + off) < -0.12 and rnd.random() < 0.9: continue
        clump(bm, p, rnd.uniform(0.03, 0.055), rnd, var); made += 1
    me = bpy.data.meshes.new(f"tree_proto{seed}"); bm.to_mesh(me); bm.free()
    me.materials.append(leaf_material()); me.materials.append(bark_material()); return me

def trunk_mesh():
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=False, segments=8, radius1=1.0, radius2=0.7, depth=1.0)
    for v in bm.verts: v.co.z += 0.5
    for f in bm.faces: f.smooth = True
    me = bpy.data.meshes.new("trunk_proto"); bm.to_mesh(me); bm.free(); me.materials.append(bark_material()); return me

def prototypes(n=6):
    return [make_tree(s) for s in range(n)], trunk_mesh()
