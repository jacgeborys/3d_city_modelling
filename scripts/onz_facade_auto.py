"""Blender builder for facade_auto.py output: measured facade class grids extruded into geometry.
Called from onz_context_render.py when a manifest has an "auto_facades" key, on a copy of a verified scene.
Each class-grid cell run becomes wall (flush), window (recessed glass), recess (deep loggia or balcony door)
or ledge (protruding slab edge or sill). Walls without their own view reuse the building's reference wall,
tiled by its measured bay unit. Context faces inside each footprint are replaced.
"""
import json
import math
from random import Random
import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
from onz_q22 import Wall, Z, surface
from onz_landmarks import Parts
from onz_pzu import inside, CONTEXT
import bmesh

DEPTH = {1: -.12, 2: -.55, 3: .18}


def mats(fid, rgb):
    out = {}

    def add(key, c, rough=.75, metal=0, glow=0):
        m = surface(key, tuple(min(1, max(0, v)) for v in c), rough, metal, glow)
        m.name = f"Auto {fid} | {key}"
        out[key] = m
    add("wall", rgb)
    add("reveal", [v*.72 for v in rgb])
    add("ledge", [min(1, v*1.18+.03) for v in rgb])
    add("plinth", [v*.55 for v in rgb], .8)
    add("roof", (.16, .16, .155), .9)
    add("interior", (.06, .062, .065), .8)
    add("frame", (.78, .78, .76), .45)
    add("blind", (.33, .3, .24), .8, 0, .02)
    for i, (c, r) in enumerate((((.11, .14, .16), .05), ((.14, .16, .17), .07), ((.09, .12, .15), .04), ((.17, .18, .18), .09))):
        add("glass"+str(i), c, r, .75)
    return out


def rectangles(grid):
    """Row-run rectangles extended downwards, per class (same as facade_auto.rectangles)."""
    H, W = len(grid), len(grid[0])
    seen = [[False]*W for _ in range(H)]
    out = []
    for r in range(H):
        c = 0
        while c < W:
            k = grid[r][c]
            if seen[r][c]:
                c += 1
                continue
            c1 = c
            while c1 < W and grid[r][c1] == k and not seen[r][c1]:
                c1 += 1
            r1 = r+1
            while r1 < H and all(grid[r1][j] == k and not seen[r1][j] for j in range(c, c1)):
                r1 += 1
            for rr in range(r, r1):
                for j in range(c, c1):
                    seen[rr][j] = True
            out.append((k, r, r1, c, c1))
            c = c1
    return out


def tile_grid(ref, length, cell):
    """Repeat the reference wall's measured bay unit (or the whole grid) along a wall of this length."""
    G = ref["classes"]
    unit = ref.get("unit") or len(G[0])
    n = max(1, int(round(length/cell)))
    start = (len(G[0])-unit)//2
    return [[row[start+(j % unit)] for j in range(n)] for row in G]


class Builder:
    def __init__(self, s, rng):
        self.s, self.rng = s, rng

    def cell(self, w, k, x0, x1, z0, z1):
        s = self.s
        if k == 0:
            w.panel("wall", x0, x1, z0, z1, 0)
            return
        d = DEPTH[k]
        if k == 3:
            d = .5 if x1-x0 < 4.5 else d             # short bright runs below openings are balcony slabs
            w.panel("ledge", x0, x1, z0, z1, d)
            s.quad("ledge", w.p(x0, z1, 0), w.p(x1, z1, 0), w.p(x1, z1, d), w.p(x0, z1, d))
            s.quad("ledge", w.p(x0, z0, d), w.p(x1, z0, d), w.p(x1, z0, 0), w.p(x0, z0, 0))
            return
        if k == 1:
            # Glass inside a light frame (4 flat bars plus a mullion on wide openings), then the reveal.
            f, gd = .06, d+.01
            r = self.rng.random()
            w.panel("blind" if r < .05 else "glass"+str(self.rng.randrange(4)), x0+f, x1-f, z0+f, z1-f, d)
            w.panel("frame", x0, x1, z0, z0+f, gd); w.panel("frame", x0, x1, z1-f, z1, gd)
            w.panel("frame", x0, x0+f, z0+f, z1-f, gd); w.panel("frame", x1-f, x1, z0+f, z1-f, gd)
            if x1-x0 > 1.3:
                xm = (x0+x1)/2
                w.panel("frame", xm-f/2, xm+f/2, z0+f, z1-f, gd+.002)
            s.count += 1
        else:
            # Loggia: dark room behind a glazed back wall, balustrade flush with the facade.
            w.panel("interior", x0, x1, z0, z1, d)
            gz = min(z1-.3, z0+.95)
            w.panel("glass"+str(self.rng.randrange(4)), x0+.15, x1-.15, z0+.05, z1-.1, d+.02)
            w.panel("ledge", x0, x1, z0, gz, .02)
            s.quad("ledge", w.p(x0, gz, .02), w.p(x1, gz, .02), w.p(x1, gz, -.06), w.p(x0, gz, -.06))
            s.count += 1
        s.quad("reveal", w.p(x0, z0, 0), w.p(x1, z0, 0), w.p(x1, z0, d), w.p(x0, z0, d))
        s.quad("reveal", w.p(x0, z1, d), w.p(x1, z1, d), w.p(x1, z1, 0), w.p(x0, z1, 0))
        s.quad("reveal", w.p(x0, z0, d), w.p(x0, z1, d), w.p(x0, z1, 0), w.p(x0, z0, 0))
        s.quad("reveal", w.p(x1, z0, 0), w.p(x1, z1, 0), w.p(x1, z1, d), w.p(x1, z0, d))

    def wall(self, a, b, ground, roof, spec, ref, pitch, line0):
        w = Wall(self.s, a, b)
        src = spec if spec.get("classes") and spec.get("score", 0) > .35 else ref
        if w.w < 4 or src is None:
            w.panel("wall", 0, w.w, ground, roof, 0)
            w.panel("plinth", 0, w.w, ground, ground+.9, .02)
            return 0
        cell = src["cell"]
        grid = src["classes"] if src is spec else tile_grid(src, w.w, cell)
        pf = src.get("period_floors", 1)
        rows = len(grid)
        per = rows//pf
        sx = w.w/len(grid[0])                       # stretch grid columns to the exact wall length
        sz = pitch/(per*cell)
        blocks = [rectangles(grid[i*per:(i+1)*per]) for i in range(pf)]
        k, line = 0, line0
        while line-pitch >= ground+2.6:
            for kind, r0, r1, c0, c1 in blocks[k % pf]:
                self.cell(w, kind, c0*sx, c1*sx, line-r1*cell*sz, line-r0*cell*sz)
            line -= pitch
            k += 1
        w.panel("wall", 0, w.w, line0, roof, 0)
        # Ground floor: plinth with shopfront glazing in the measured bay rhythm.
        w.panel("plinth", 0, w.w, ground, ground+.6, .03)
        n = max(1, round(w.w/3.2))
        for i in range(n):
            x0, x1 = w.w*i/n+.25, w.w*(i+1)/n-.25
            self.cell(w, 1, x0, x1, ground+.6, line-.35)
            w.panel("wall", w.w*i/n, x0, ground+.6, line, 0)
            w.panel("wall", x1, w.w*(i+1)/n, ground+.6, line, 0)
        w.panel("wall", 0, w.w, line-.35, line, 0)
        return k


def replace_context(scene, rings):
    removed = 0
    for name, margin in CONTEXT:
        ob = scene.objects[name]
        mw = ob.matrix_world
        mesh = ob.data.copy()
        bm = bmesh.new()
        bm.from_mesh(mesh)
        kill = [f for f in bm.faces if any(inside(r, *(mw@f.calc_center_median()).xy, margin*.5) for r in rings)]
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        ob.data = mesh
        removed += len(kill)
        if name == "Warsaw | Architectural relief" and "Relief faces" in scene:
            scene["Relief faces"] = len(mesh.polygons)
    return removed


def build(scene, folder, settings):
    data = json.loads((folder/settings["file"]).read_text())
    rings = [[tuple(p) for p in b["ring"]] for b in data["buildings"]]
    removed = replace_context(scene, rings)
    group = bpy.data.collections.new("Auto facades")
    scene.collection.children.link(group)
    total_faces = total_lites = 0
    for b in data["buildings"]:
        walls = b["walls"]
        good = [w for w in walls if w.get("score", 0) > .35 and w.get("classes")]
        ref = next((w for w in walls if w["index"] == b["reference_wall"]), None)
        rgb = [sum(w["colour"][i] for w in good)/len(good) for i in range(3)] if good else [.45, .43, .4]
        s = Parts(mats(b["fid"], rgb), group)
        bld = Builder(s, Random(b["fid"]))
        ground, roof = b["ground"], b["roof"]
        src = ref or {}
        pitch = src.get("pitch", (roof-ground)/max(1, b["floors"]))
        avail = roof-ground-min(max(src.get("top", .8), 0), 1.5)-src.get("first_line", 0)
        if abs(avail/pitch-(b["floors"]-1)) > 1.5:                 # trust BDOT storeys when the photo scale disagrees
            pitch = avail/max(1, b["floors"]-1)
        line0 = roof-min(max(src.get("top", .8), 0), 1.5)-src.get("first_line", 0)
        floors = 0
        for w in walls:
            floors = max(floors, bld.wall(Vector((*w["a"], 0)), Vector((*w["b"], 0)), ground, roof, w, ref, pitch, line0))
        loop = [Vector((*p, roof)) for p in b["ring"]]
        for tri in tessellate_polygon([loop]):
            s.tri("roof", *(loop[i] for i in tri))
        ob = s.commit(f"Auto facade | {b['fid']}", "facade_auto.py: 2022 z21 obliques rectified per wall with DSM occlusion, floor lines "
                      "tracked, two-floor class grid (wall, window, recess, ledge). 2025 LiDAR ground and roof, BDOT10k footprint.")
        ob["inferred"] = "Depths of windows, recesses and ledges; glass and interiors; walls without a view reuse the reference wall; ground floor."
        ob["fid"] = b["fid"]
        ob["measured walls"] = len(good)
        total_faces += len(ob.data.polygons)
        total_lites += s.count
        print("Auto facade", b["fid"], "walls", len(good), "/", len(walls), "floors", floors, "pitch %.2f" % pitch,
              "faces", len(ob.data.polygons), flush=True)
    scene["Auto facade buildings"] = len(data["buildings"])
    scene["Auto facade faces"] = total_faces
    scene["Auto facade replaced context faces"] = removed
    print("Auto facades", len(data["buildings"]), "buildings,", total_faces, "faces,", total_lites, "lites, removed", removed, flush=True)
    verify(scene)


def verify(scene):
    obs = [o for o in bpy.data.collections["Auto facades"].objects]
    assert len(obs) == scene["Auto facade buildings"] > 0
    assert sum(len(o.data.polygons) for o in obs) == scene["Auto facade faces"]
    assert all(not o.data.validate() and not o.hide_render for o in obs)
    print("Verified auto facades", len(obs), "buildings,", scene["Auto facade faces"], "faces", flush=True)
