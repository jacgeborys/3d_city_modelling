"""Procedural facades (PROC=1): walls coloured from the photo's dominant colours (facades.json), real window openings,
simple balconies from LiDAR protrusions. No photo pixels are stuck on walls.
Face attributes: 'fcol' (FLOAT_COLOR, base colour), 'wvar' (FLOAT, per-window variation 0..1).
Material slots: 0 facade, 1 glass, 2 frame, 3 sill/slab concrete, 4 parapet."""
import bpy, bmesh, math, random
from mathutils import Vector

D = 0.22; FR = 0.06

def facade_material():
    m = bpy.data.materials.get("facade")
    if m: return m
    m = bpy.data.materials.new("facade"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "fcol"
    tc = nt.nodes.new("ShaderNodeTexCoord")
    # large soft blotches (weathering) + fine grain, +-8 %
    n1 = nt.nodes.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 0.15; n1.inputs["Detail"].default_value = 3
    n2 = nt.nodes.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 4.0; n2.inputs["Detail"].default_value = 8
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"]); nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    mx = nt.nodes.new("ShaderNodeMath"); mx.operation = 'ADD'; nt.links.new(n1.outputs["Fac"], mx.inputs[0]); nt.links.new(n2.outputs["Fac"], mx.inputs[1])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.6; mr.inputs["From Max"].default_value = 1.4
    mr.inputs["To Min"].default_value = 0.9; mr.inputs["To Max"].default_value = 1.06; nt.links.new(mx.outputs[0], mr.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs[0].default_value = 1.0
    nt.links.new(at.outputs["Color"], mul.inputs[6]); nt.links.new(mr.outputs[0], mul.inputs[7]); nt.links.new(mul.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.88
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.15; nt.links.new(n2.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs[0], b.inputs["Normal"])
    return m

def glass_material():
    m = bpy.data.materials.get("glass_proc")
    if m: return m
    m = bpy.data.materials.new("glass_proc"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "wvar"
    ramp = nt.nodes.new("ShaderNodeValToRGB"); cr = ramp.color_ramp
    cr.elements[0].color = (0.015, 0.018, 0.022, 1); cr.elements[1].color = (0.07, 0.07, 0.068, 1)   # dark interior .. curtains
    e = cr.elements.new(0.75); e.color = (0.03, 0.035, 0.04, 1)
    nt.links.new(at.outputs["Fac"], ramp.inputs[0]); nt.links.new(ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.03
    try: b.inputs["Specular IOR Level"].default_value = 1.0; b.inputs["IOR"].default_value = 1.52
    except Exception: pass
    return m

def simple(name, col, rough):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; return m

import os as _os
GAIN = float(_os.environ.get("FACGAIN", 0.8)); SATB = float(_os.environ.get("FACSAT", 1.15))
def photo2albedo(c):
    """photo colour already contains sunlight: boost saturation a bit (lost in medians), scale down, -> linear"""
    m = sum(c) / 3; c = [min(max(m + (v - m) * SATB, 0), 1) for v in c]; return [v * GAIN for v in srgb2lin(c)]
def srgb2lin(c): return [((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c]

class Builder:
    def __init__(s):
        s.bm = bmesh.new(); s.fcol = s.bm.faces.layers.float_color.new("fcol"); s.wvar = s.bm.faces.layers.float.new("wvar")
        s.rnd = random.Random(7); s.nwin = 0; s.nbal = 0

    def quad(s, ps, mi, col=(0.7, 0.7, 0.7), wv=0.0):
        vs = [s.bm.verts.new(p) for p in ps]
        try: f = s.bm.faces.new(vs)
        except ValueError: return None
        f.material_index = mi; f[s.fcol] = (*col, 1.0); f[s.wvar] = wv; return f

    def box(s, P, t0, t1, z0, z1, d0, d1, mi, col):
        """axis-aligned box in wall coords (t along wall, z up, depth d: + = outward)"""
        c = [P(t, z, -d) for t in (t0, t1) for z in (z0, z1) for d in (d0, d1)]   # P(t,z,depth) uses +depth inward
        idx = lambda a, b_, cc: c[a * 4 + b_ * 2 + cc]
        faces = [((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)),   # front (outer)
                 ((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)),   # back
                 ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)),   # top
                 ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)),   # bottom
                 ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)),   # side t0
                 ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1))]   # side t1
        for f in faces: s.quad([idx(*v) for v in f], mi, col)

    def wall(s, rec, za, zt, party=False):
        (x1, y1), (x2, y2) = rec["p"]; L = math.hypot(x2 - x1, y2 - y1)
        if L < 0.05: return
        d = Vector(((x2 - x1) / L, (y2 - y1) / L, 0)); n = Vector((rec["n"][0], rec["n"][1], 0)); o = Vector((x1, y1, 0)); zb = rec["zb"]
        P = lambda t, z, depth=0.0: o + d * t + Vector((0, 0, z)) - n * depth
        bands = [(zb + b0, zb + b1, photo2albedo(c)) for b0, b1, c in rec["bands"]]
        def colat(z):
            if z < zb + 0.6: return [v * 0.62 for v in colat2(z + 0.7)]   # darker plinth (generic)
            return colat2(z)
        def colat2(z):
            best = bands[0][2]; bd = 1e9
            for b0, b1, c in bands:
                if b0 <= z <= b1: return c
                dd = min(abs(z - b0), abs(z - b1))
                if dd < bd: bd = dd; best = c
            return best
        wins = [] if party else [(w[0], w[1], zb + w[2], zb + w[3]) for w in rec["windows"] if zb + w[2] > za + 0.15 and zb + w[3] < zt - 0.15]
        ts = sorted({0.0, L} | {w[0] for w in wins} | {w[1] for w in wins})
        zs = sorted({za, zt} | ({zb + 0.6} if za < zb + 0.6 < zt else set()) | {w[2] for w in wins} | {w[3] for w in wins} | {b[0] for b in bands if za < b[0] < zt})
        for i in range(len(ts) - 1):
            for j in range(len(zs) - 1):
                tm = (ts[i] + ts[i + 1]) / 2; zm = (zs[j] + zs[j + 1]) / 2
                if any(w[0] < tm < w[1] and w[2] < zm < w[3] for w in wins): continue
                s.quad([P(ts[i], zs[j]), P(ts[i + 1], zs[j]), P(ts[i + 1], zs[j + 1]), P(ts[i], zs[j + 1])], 0, colat(zm))
        for (t0, t1, z0, z1) in wins:
            c = colat((z0 + z1) / 2); cr = [v * 0.82 for v in c]
            s.quad([P(t0, z0), P(t0, z1), P(t0, z1, D), P(t0, z0, D)], 0, cr)
            s.quad([P(t1, z0), P(t1, z0, D), P(t1, z1, D), P(t1, z1)], 0, cr)
            s.quad([P(t0, z1), P(t1, z1), P(t1, z1, D), P(t0, z1, D)], 0, [v * 0.7 for v in c])
            s.quad([P(t0, z0), P(t0, z0, D), P(t1, z0, D), P(t1, z0)], 0, cr)
            s.quad([P(t0, z0, D), P(t1, z0, D), P(t1, z1, D), P(t0, z1, D)], 1, wv=s.rnd.random())
            fd = D - 0.05
            bars = [(t0, t1, z0, z0 + FR), (t0, t1, z1 - FR, z1), (t0, t0 + FR, z0, z1), (t1 - FR, t1, z0, z1)]
            if t1 - t0 > 1.1: bars.append(((t0 + t1) / 2 - FR / 2, (t0 + t1) / 2 + FR / 2, z0, z1))
            if z1 - z0 > 1.3 and t1 - t0 > 0.6: bars.append((t0, t1, z1 - 0.45, z1 - 0.45 + FR))   # transom
            for (a0, a1, b0, b1) in bars: s.quad([P(a0, b0, fd), P(a1, b0, fd), P(a1, b1, fd), P(a0, b1, fd)], 2)
            if z0 - zb > 0.5 and z1 - z0 < 2.0:   # sill (not under balcony doors)
                s.box(P, t0 - 0.05, t1 + 0.05, z0 - 0.05, z0, -0.02, 0.07, 3, (0.5, 0.5, 0.5))
            s.nwin += 1
        if party: return
        if zt - zb > 2.5: s.box(P, -0.04, L + 0.04, zt - 0.3, zt + 0.12, -0.02, 0.06, 3, (0.5, 0.5, 0.5))   # roof-edge flashing (generic)
        # balconies: per floor slab + front/side parapets, from LiDAR protrusion segments
        hs = rec.get("floor_h") or 2.9; nf = int(rec.get("floors") or round(rec["top"] / 2.9))
        for bal in rec.get("balconies", []):
            if len(bal) < 5: continue
            t0, t1, dep, zlo, zhi = bal[:5]; dep = min(dep, 1.6)
            pc = srgb2lin([0.78, 0.77, 0.74]) if s.rnd.random() < 0.7 else srgb2lin([0.62, 0.64, 0.66])
            # slab at the lowest LiDAR return of the cluster; stacked balconies repeat every storey up to the top return
            if len(bal) > 5: levels = bal[5]
            else:
                levels = [zlo]
                while levels[-1] + hs <= zhi - 0.6: levels.append(levels[-1] + hs)
            for lv in levels:
                fl = zb + lv
                if fl < za or fl + 1.0 > zt + 0.5: continue
                s.box(P, t0, t1, fl - 0.15, fl, 0.0, dep, 3, (0.45, 0.45, 0.45))
                s.box(P, t0, t1, fl, fl + 1.0, dep - 0.06, dep, 4, pc)
                s.box(P, t0, t0 + 0.06, fl, fl + 1.0, 0.0, dep - 0.06, 4, pc)
                s.box(P, t1 - 0.06, t1, fl, fl + 1.0, 0.0, dep - 0.06, 4, pc)
                s.nbal += 1

    def finish(s, name="facades"):
        me = bpy.data.meshes.new(name); s.bm.to_mesh(me); s.bm.free()
        for m in (facade_material(), glass_material(), simple("frame_white", (0.78, 0.78, 0.76), 0.4), simple("concrete", (0.42, 0.42, 0.41), 0.8)):
            me.materials.append(m)
        pm = bpy.data.materials.get("parapet") or bpy.data.materials.new("parapet"); pm.use_nodes = True; nt = pm.node_tree
        at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "fcol"; nt.links.new(at.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
        nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.7; me.materials.append(pm)
        ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); return ob
