"""Generic low-poly vehicles (car / estate-SUV / van) instanced at vehicles detected in the 2025 ortho (cars.json).
Prototype space: length 1 (x -0.5..0.5), width 1 (y -0.5..0.5), z in metres for a 1.45 m tall car (object z-scale = H/1.45).
Paint colour = object colour (ortho colour, saturation-boosted), clear-coat paint; shared glass/tyre materials."""
import bpy, bmesh, math, random, json, os
from mathutils import Vector

def _mat(name, col, rough, **kw):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    for k, v in kw.items():
        try: b.inputs[k].default_value = v
        except Exception: pass
    return m

def paint():
    m = bpy.data.materials.get("car_paint")
    if m: return m
    m = bpy.data.materials.new("car_paint"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    oi = nt.nodes.new("ShaderNodeObjectInfo"); nt.links.new(oi.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.35; b.inputs["Metallic"].default_value = 0.25
    for k, v in (("Coat Weight", 1.0), ("Coat Roughness", 0.05)):
        try: b.inputs[k].default_value = v
        except Exception: pass
    return m

def extrude_profile(bm, prof, y0, y1, mi):
    """side profile (x,z) polygon extruded across y0..y1"""
    a = [bm.verts.new((x, y0, z)) for x, z in prof]; b_ = [bm.verts.new((x, y1, z)) for x, z in prof]
    for f in (bm.faces.new(a[::-1]), bm.faces.new(b_)): f.material_index = mi
    n = len(prof)
    for i in range(n):
        j = (i + 1) % n; f = bm.faces.new([a[i], a[j], b_[j], b_[i]]); f.material_index = mi

def wheel(bm, x, y, r=0.31, w=0.2, seg=10):
    if os.getenv("PRAGA")=="1":
        # Prototype x/y are fractions of body length/width, z is in metres.
        side=1 if y>0 else -1
        for rad,depth,dy,mi in ((r,.20,0,2),(.63*r,.018,.105,3),(.25*r,.021,.12,2)):
            ret=bmesh.ops.create_cone(bm,cap_ends=True,segments=16,radius1=rad,radius2=rad,depth=depth)
            for v in ret["verts"]:
                p=v.co.copy()
                v.co=(x+p.x/4.5,y+(side*dy+p.z)/1.85,r-p.y)
            for f in {f for v in ret["verts"] for f in v.link_faces}:
                f.material_index=mi
        return
    ret = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=w)
    for v in ret["verts"]:
        co = v.co.copy(); v.co = Vector((x + co.x, y + co.z, r + co.y))   # axis along y
    for f in {f for v in ret["verts"] for f in v.link_faces}: f.material_index = 2

def proto(kind):
    bm = bmesh.new()
    if kind == "van":   # boxy van / bus (taller, cabin glass band)
        body = [(-0.5, 0.3), (0.5, 0.3), (0.5, 1.0), (0.47, 1.45), (-0.5, 1.45)]
        glass = [(0.3, 1.0), (0.49, 1.0), (0.46, 1.38), (0.3, 1.38)]
        extrude_profile(bm, body, -0.5, 0.5, 0); extrude_profile(bm, glass, -0.505, 0.505, 1)
        for x in (-0.33, 0.33):
            for y in (-0.42, 0.42): wheel(bm, x, y, r=0.36)
    else:
        tall = kind == "suv"
        zb, zs, zr = 0.3, (0.82 if tall else 0.72), (1.45 if tall else 1.42)
        body = [(-0.5, zb), (0.5, zb), (0.5, zs - 0.1), (0.46, zs), (-0.48, zs), (-0.5, zs - 0.12)]
        cab = [(0.22, zs), (0.02, zr), (-0.36 if tall else -0.3, zr), (-0.47 if tall else -0.44, zs)]
        extrude_profile(bm, body, -0.5, 0.5, 0); extrude_profile(bm, cab, -0.44, 0.44, 1)
        roof = [(0.06, zr - 0.04), (0.02, zr + 0.02), (-0.33 if tall else -0.28, zr + 0.02), (-0.34 if tall else -0.29, zr - 0.04)]
        extrude_profile(bm, roof, -0.42, 0.42, 0)
        for x in (-0.33, 0.33):
            for y in (-0.43, 0.43): wheel(bm, x, y)
    if os.getenv("PRAGA")=="1":
        if kind!="van":
            # Pillars, lamps, grille and lower trim.
            extrude_profile(bm,[(-.16,zs),(-.13,zs),(-.13,zr),(-.16,zr)],-.448,.448,0)
            extrude_profile(bm,[(-.502,.50),(-.48,.5),(-.48,zs-.04),(-.502,zs-.04)],-.49,.49,4)
            extrude_profile(bm,[(.47,.47),(.502,.47),(.502,zs-.1),(.47,zs-.06)],-.49,.49,3)
            extrude_profile(bm,[(.484,.33),(.504,.33),(.504,zs-.1),(.484,zs-.1)],-.29,.29,2)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        edges=[e for e in bm.edges if e.is_manifold and all(f.material_index==0 for f in e.link_faces)]
        bmesh.ops.bevel(bm,geom=edges,offset=.032,segments=3,affect="EDGES",clamp_overlap=True)
    me = bpy.data.meshes.new("car_" + kind); bm.to_mesh(me); bm.free()
    for m in (paint(), _mat("car_glass", (0.01, 0.012, 0.015), 0.05, **{"Specular IOR Level": 1.0}), _mat("tyre", (0.02, 0.02, 0.02), 0.9)):
        me.materials.append(m)
    if os.getenv("PRAGA")=="1":
        me.materials.append(_mat("alloy",(.44,.43,.40),.24))
        me.materials.append(_mat("tail light",(.35,.008,.003),.2))
    return me

def srgb2lin(v): return ((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92

def place(cars):
    P = {k: proto(k) for k in ("car", "suv", "van")}
    col = bpy.data.collections.new("cars"); bpy.context.scene.collection.children.link(col); rnd = random.Random(5)
    for i, c in enumerate(cars):
        kind = "van" if c["L"] > 6.0 or c.get("cls") == "large vehicle" else ("suv" if c["L"] > 4.7 else "car")
        o = bpy.data.objects.new(f"car{i}", P[kind]); o.location = (c["x"], c["y"], c["z"]); o.rotation_euler.z = c["hd"]
        H = 1.45 if kind != "van" else (2.1 if c["L"] < 7 else 3.0)
        o.scale = (c["L"], c["W"], H / 1.45)
        r, g, b = c["rgb"]; m = (r + g + b) / 3; sat = 1.35
        rgb = [min(max(m + (v - m) * sat, 0), 1) * 0.85 for v in (r, g, b)]
        o.color = (*[srgb2lin(v) for v in rgb], 1); col.objects.link(o)
    return len(cars)
