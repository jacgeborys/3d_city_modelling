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
import numpy as np

DEPTH = {1: -.12, 2: -.55, 3: .18}


_MATS = {}
TONE = ("wall", "reveal", "ledge", "plinth")


def _mat(name, c, rough=.75, metal=0, glow=0):
    """Materials are shared across buildings: colours are quantised to 0.03, so a city of facades
    needs a few hundred materials instead of seventeen per building (node trees cost RAM)."""
    c = tuple(round(min(1, max(0, v))/.03)*.03 for v in c)
    key = (name, c, rough, metal, glow)
    if key not in _MATS:
        m = surface(name, c, rough, metal, glow)
        m.name = f"Auto | {name} {c[0]:.2f} {c[1]:.2f} {c[2]:.2f}"
        _MATS[key] = m
    return _MATS[key]


def tone_set(rgb):
    return {"wall": _mat("wall", rgb), "reveal": _mat("reveal", [v*.72 for v in rgb]),
            "ledge": _mat("ledge", [min(1, v*1.18+.03) for v in rgb]), "plinth": _mat("plinth", [v*.55 for v in rgb], .8)}


def mats(fid, rgb):
    out = tone_set(rgb)
    out["roof"] = _mat("roof", (.16, .16, .155), .9)
    out["equip"] = _mat("equip", (.42, .42, .41), .7)
    out["interior"] = _mat("interior", (.06, .062, .065), .8)
    out["frame"] = _mat("frame", (.78, .78, .76), .45)
    out["blind"] = _mat("blind", (.33, .3, .24), .8, 0, .02)
    for i, (c, r) in enumerate((((.11, .14, .16), .05), ((.14, .16, .17), .07), ((.09, .12, .15), .04), ((.17, .18, .18), .09))):
        out["glass"+str(i)] = _mat("glass"+str(i), c, r, .75)
    return out


def tone_mats(fid, rgb, tag):
    return {f"{k}@{tag}": m for k, m in tone_set(rgb).items()}


def tones(walls, rgb):
    """Per-wall colour only where the photo hue differs from the building mean after equalising luminance,
    so sun and shade sides keep one colour and genuinely different cladding gets its own."""
    Y = lambda c: .2126*c[0]+.7152*c[1]+.0722*c[2]
    yb, out = max(Y(rgb), 1e-3), {}
    for w in walls:
        c = w.get("colour")
        if not c or w.get("score", 0) <= .35 or Y(c) < 1e-3:
            continue
        c2 = [v*yb/Y(c) for v in c]
        if math.dist(c2, rgb)/yb > .25:
            out[w["index"]] = tuple(round(v, 2) for v in c2)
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


class FlatWall(Wall):
    """Far LOD wall: one backing panel per wall, flush wall pieces are not drawn, openings sit just in front."""
    def panel(self, key, x0, x1, z0, z1, d, tilt=0):
        if key == "wall" and d == 0:
            return
        super().panel(key, x0, x1, z0, z1, d, tilt)


class Builder:
    def __init__(self, s, rng):
        self.s, self.rng = s, rng
        self.measured_gf, self.gf_kind = 0, "shop"
        self.far = False                         # far LOD: no frames, mullions, slab caps or balustrades

    def cell(self, w, k, x0, x1, z0, z1):
        s = self.s
        if self.far:
            if k in (1, 2):
                w.panel("blind" if self.rng.random() < .05 else "glass"+str(self.rng.randrange(4)), x0, x1, z0, z1, .02)
                s.count += 1
            elif k == 3:
                w.panel("ledge", x0, x1, z0, z1, .04)
            return
        if k == 0:
            w.panel("wall", x0, x1, z0, z1, 0)
            return
        d = DEPTH[k]
        if k == 3:
            d = .5 if x1-x0 < 4.5 else d             # short bright runs below openings are balcony slabs
            w.panel("ledge", x0, x1, z0, z1, d)
            if self.far:
                return
            s.quad("ledge", w.p(x0, z1, 0), w.p(x1, z1, 0), w.p(x1, z1, d), w.p(x0, z1, d))
            s.quad("ledge", w.p(x0, z0, d), w.p(x1, z0, d), w.p(x1, z0, 0), w.p(x0, z0, 0))
            return
        if k == 1:
            # Glass inside a light frame (4 flat bars plus a mullion on wide openings), then the reveal.
            f, gd = .06, d+.01
            r = self.rng.random()
            glass = "blind" if r < .05 else "glass"+str(self.rng.randrange(4))
            if self.far:
                w.panel(glass, x0, x1, z0, z1, d)
            else:
                w.panel(glass, x0+f, x1-f, z0+f, z1-f, d)
                w.panel("frame", x0, x1, z0, z0+f, gd); w.panel("frame", x0, x1, z1-f, z1, gd)
                w.panel("frame", x0, x0+f, z0+f, z1-f, gd); w.panel("frame", x1-f, x1, z0+f, z1-f, gd)
                if x1-x0 > 1.3:
                    xm = (x0+x1)/2
                    w.panel("frame", xm-f/2, xm+f/2, z0+f, z1-f, gd+.002)
            s.count += 1
        else:
            # Loggia: dark room behind a glazed back wall, balustrade flush with the facade.
            gz = min(z1-.3, z0+.95)
            if self.far:
                w.panel("glass"+str(self.rng.randrange(4)), x0, x1, z0, z1, d)
            else:
                w.panel("interior", x0, x1, z0, z1, d)
                w.panel("glass"+str(self.rng.randrange(4)), x0+.15, x1-.15, z0+.05, z1-.1, d+.02)
                w.panel("ledge", x0, x1, z0, gz, .02)
                s.quad("ledge", w.p(x0, gz, .02), w.p(x1, gz, .02), w.p(x1, gz, -.06), w.p(x0, gz, -.06))
            s.count += 1
        s.quad("reveal", w.p(x0, z0, 0), w.p(x1, z0, 0), w.p(x1, z0, d), w.p(x0, z0, d))
        s.quad("reveal", w.p(x0, z1, d), w.p(x1, z1, d), w.p(x1, z1, 0), w.p(x0, z1, 0))
        s.quad("reveal", w.p(x0, z0, d), w.p(x0, z1, d), w.p(x0, z1, 0), w.p(x0, z0, 0))
        s.quad("reveal", w.p(x1, z0, 0), w.p(x1, z1, 0), w.p(x1, z1, d), w.p(x1, z0, d))

    def ground_floor(self, w, bays, ground, line, kind):
        lo, hi = (ground+.6, line-.35) if kind == "shop" else (max(ground+.9, line-2.1), line-.5)
        w.panel("plinth", 0, w.w, ground, ground+.6, .03)
        x = 0
        for x0, x1 in bays:
            x0, x1 = max(x0, x), min(x1, w.w)
            if x1-x0 < .5:
                continue
            w.panel("wall", x, x0, ground+.6, line, 0)
            if lo > ground+.6:
                w.panel("wall", x0, x1, ground+.6, lo, 0)
            self.cell(w, 1, x0, x1, lo, hi)
            w.panel("wall", x0, x1, hi, line, 0)
            x = x1
        w.panel("wall", x, w.w, ground+.6, line, 0)

    def parapet(self, w, roof, h=.45, t=.25):
        w.panel("wall", 0, w.w, roof, roof+h, 0)
        w.panel("wall", w.w, 0, roof, roof+h, -t)
        self.s.quad("ledge", w.p(0, roof+h, .03), w.p(w.w, roof+h, .03), w.p(w.w, roof+h, -t-.03), w.p(0, roof+h, -t-.03))

    def wall(self, a, b, ground, roof, spec, ref, pitch, line0):
        w = (FlatWall if self.far else Wall)(self.s, a, b)
        if self.far:
            Wall.panel(w, "wall", 0, w.w, ground, roof+.45, 0)
        self.parapet(w, roof)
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
                z1 = line-r0*cell*sz
                if kind == 1 and r0 == 0 and r1 >= per:
                    z1 -= .35                        # keep a spandrel so floor-high windows do not fuse into ribbons
                self.cell(w, kind, c0*sx, c1*sx, line-r1*cell*sz, z1)
                if z1 < line-r0*cell*sz:
                    w.panel("wall", c0*sx, c1*sx, z1, line, 0)
            line -= pitch
            k += 1
        w.panel("wall", 0, w.w, line0, roof, 0)
        # Ground floor: bays measured on this wall's photo band, else the building's kind at a 3.2 m rhythm.
        gf = spec.get("ground_floor") if src is spec else None
        if gf:
            sx0 = w.w/max(spec.get("length", w.w), 1e-3)
            self.ground_floor(w, [(x0*sx0, x1*sx0) for x0, x1 in gf["bays"]], ground, line, gf["kind"])
            self.measured_gf += 1
        else:
            n = max(1, round(w.w/3.2))
            self.ground_floor(w, [(w.w*i/n+.25, w.w*(i+1)/n-.25) for i in range(n)], ground, line, self.gf_kind)
        return k


def ring_index(rings, pad, cell=50.0):
    """50 m grid of ring bounding boxes, so each face is tested only against nearby footprints."""
    grid = {}
    for r in rings:
        xs, ys = [p[0] for p in r], [p[1] for p in r]
        for i in range(int((min(xs)-pad)//cell), int((max(xs)+pad)//cell)+1):
            for j in range(int((min(ys)-pad)//cell), int((max(ys)+pad)//cell)+1):
                grid.setdefault((i, j), []).append((min(xs)-pad, min(ys)-pad, max(xs)+pad, max(ys)+pad, r))
    return lambda x, y: [r for x0, y0, x1, y1, r in grid.get((int(x//cell), int(y//cell)), ()) if x0 <= x <= x1 and y0 <= y <= y1]


def prune(s):
    """Drop faces with coincident corners (zero-width runs after stretching), which Blender rejects."""
    faces, ids, uv, k, dropped = [], [], [], 0, 0
    for f, m in zip(s.faces, s.ids):
        if len({tuple(round(c, 4) for c in s.points[i]) for i in f}) == len(f) and all(math.isfinite(c) for i in f for c in s.points[i]):
            faces.append(f); ids.append(m); uv.extend(s.uv[k:k+len(f)])
        else:
            dropped += 1
        k += len(f)
    # Keep only referenced points, so dropped faces leave no invalid loose vertices behind.
    used = sorted({i for f in faces for i in f})
    new = {o: n for n, o in enumerate(used)}
    s.points = [s.points[i] for i in used]
    s.faces, s.ids, s.uv = [tuple(new[i] for i in f) for f in faces], ids, uv
    return dropped


def replace_context(scene, rings):
    removed = 0
    for name, margin in CONTEXT:
        near = ring_index(rings, margin)
        ob = scene.objects[name]
        mw = ob.matrix_world
        mesh = ob.data.copy()
        bm = bmesh.new()
        bm.from_mesh(mesh)
        kill = []
        for f in bm.faces:
            x, y = (mw@f.calc_center_median()).xy
            if any(inside(r, x, y, margin*.5) for r in near(x, y)):
                kill.append(f)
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
    # Buildings with no measured wall borrow a neighbour's reference (settings "borrow"), else keep their context model.
    n_borrowed = borrow_references(data["buildings"]) if settings.get("borrow") else 0
    data["buildings"] = [b for b in data["buildings"] if b.get("reference_wall") is not None or b.get("borrowed_ref")]
    group = bpy.data.collections.new("Auto facades")
    scene.collection.children.link(group)
    total_faces = total_lites = 0
    built, failed = [], []
    n_far = 0
    for b in data["buildings"]:
        walls = b["walls"]
        good = [w for w in walls if w.get("score", 0) > .35 and w.get("classes")]
        ref = next((w for w in walls if w["index"] == b["reference_wall"]), None) or b.get("borrowed_ref")
        rgb = [sum(w["colour"][i] for w in good)/len(good) for i in range(3)] if good else b.get("borrowed_colour", [.45, .43, .4])
        tone = tones(walls, rgb)
        m = mats(b["fid"], rgb)
        for i, c in tone.items():
            m.update(tone_mats(b["fid"], c, i))
        s = Parts(m, group)
        bld = Builder(s, Random(b["fid"]))
        cx, cy = sum(p[0] for p in b["ring"])/len(b["ring"]), sum(p[1] for p in b["ring"])/len(b["ring"])
        lod = settings.get("lod")
        bld.far = bool(lod) and math.dist((cx, cy), lod["center"]) > lod["near"]
        n_far += bld.far
        kinds = [w["ground_floor"]["kind"] for w in walls if w.get("ground_floor")]
        bld.gf_kind = max(("shop", "residential"), key=kinds.count) if kinds else "shop"
        ground, roof = b["ground"], b["roof"]
        src = ref or {}
        pitch = src.get("pitch", (roof-ground)/max(1, b["floors"]))
        avail = roof-ground-min(max(src.get("top", .8), 0), 1.5)-src.get("first_line", 0)
        if abs(avail/pitch-(b["floors"]-1)) > 1.5:                 # trust BDOT storeys when the photo scale disagrees
            pitch = avail/max(1, b["floors"]-1)
        line0 = roof-min(max(src.get("top", .8), 0), 1.5)-src.get("first_line", 0)
        floors = 0
        base = dict(s.slots)
        for w in walls:
            if w["index"] in tone:
                s.slots.update({k: base[f"{k}@{w['index']}"] for k in TONE})
            floors = max(floors, bld.wall(Vector((*w["a"], 0)), Vector((*w["b"], 0)), ground, roof, w, ref, pitch, line0))
            s.slots = dict(base)
        for part in b.get("roof_parts", []):
            if not math.isfinite(part["h"]):
                continue
            bot = [Vector((*c, roof)) for c in part["corners"]]
            top = [v+Vector((0, 0, part["h"])) for v in bot]
            s.quad("equip", *top)
            for i in range(4):
                j = (i+1) % 4
                s.quad("equip", bot[i], bot[j], top[j], top[i])
        loop = [Vector((*p, roof)) for p in b["ring"]]
        for tri in tessellate_polygon([loop]):
            s.tri("roof", *(loop[i] for i in tri))
        prune(s)
        try:
            ob = s.commit(f"Auto facade | {b['fid']}", "facade_auto.py: 2022 z21 obliques rectified per wall with DSM occlusion, floor lines "
                          "tracked, two-floor class grid (wall, window, recess, ledge). 2025 LiDAR ground and roof, BDOT10k footprint.")
        except AssertionError:
            mesh = next(m for m in bpy.data.meshes if m.users == 0 and m.name.startswith("Q22"))
            mesh.validate(verbose=True)
            bpy.data.meshes.remove(mesh)
            print("Auto facade", b["fid"], "SKIPPED: invalid mesh, context kept", flush=True)
            failed.append(b["fid"])
            continue
        built.append(b)
        ob["inferred"] = ("Depths of windows, recesses and ledges; glass and interiors; walls without a view reuse the reference wall; "
                          "ground floors without a visible band; 0.45 m parapet; roof structure boxes are DSM blobs squared to the main axis.")
        ob["fid"] = b["fid"]
        ob["measured walls"] = len(good)
        if b.get("borrowed_from"):
            ob["borrowed reference from"] = b["borrowed_from"]
        total_faces += len(ob.data.polygons)
        total_lites += s.count
        print("Auto facade", b["fid"], "walls", len(good), "/", len(walls), "floors", floors, "pitch %.2f" % pitch,
              "tones", len(tone), "measured ground floors", bld.measured_gf, bld.gf_kind, "roof parts", len(b.get("roof_parts", [])),
              "faces", len(ob.data.polygons), flush=True)
    removed = replace_context(scene, [[tuple(p) for p in b.get("bdot_ring", b["ring"])] for b in built])
    scene["Auto facade buildings"] = len(built)
    scene["Auto facade faces"] = total_faces
    scene["Auto facade replaced context faces"] = removed
    scene["Auto facade borrowed"] = n_borrowed
    print("Auto facades", len(built), "buildings,", n_borrowed, "borrowed,", n_far, "far LOD,", len(failed), "skipped,", total_faces, "faces,", total_lites, "lites, removed", removed, flush=True)
    if settings.get("towers"):
        build_towers(scene, folder, settings["towers"])
    verify(scene)


TOWER_TINTS = (((.10, .13, .16), (.62, .64, .66)), ((.08, .10, .12), (.30, .31, .32)),
               ((.12, .15, .17), (.75, .76, .76)), ((.11, .12, .12), (.45, .40, .33)))


def build_towers(scene, folder, settings):
    """Curtain-wall towers rebuilt from facade_towers.py: glass walls whose top follows the LiDAR top measured
    along each wall (so stepped and sloped crowns keep their silhouette), mullions every ~1.5 m and floor spandrel
    bands clipped to the same top, a roof through the wall-corner tops. Context faces inside the footprint are
    replaced (the context towers were lower than the LiDAR). Spacing, depths and tints are inferred."""
    data = json.loads((folder/settings["file"]).read_text())
    group = bpy.data.collections["Auto facades"] if "Auto facades" in bpy.data.collections else bpy.data.collections.new("Auto facades")
    if group.name not in scene.collection.children:
        scene.collection.children.link(group)
    total = 0
    for t in data["towers"]:
        rng = Random(t["fid"])
        glass, frame = TOWER_TINTS[t["fid"] % len(TOWER_TINTS)]
        s = Parts({"frame": _mat("tower frame", frame, .35, .8), "spandrel": _mat("tower spandrel", [v*.8 for v in glass], .12, .6),
                   "glass": _mat("tower glass", glass, .06, .8), "roof": _mat("roof", (.16, .16, .155), .9)}, group)
        g, pitch = t["ground"], t["pitch"]
        lobby = g+max(5.0, 1.6*pitch)
        for wd in t["walls"]:
            w = Wall(s, Vector((*wd["a"], 0)), Vector((*wd["b"], 0)))
            S, Zt = wd["s"], wd["z"]
            for x0, x1, z0, z1 in zip(S, S[1:], Zt, Zt[1:]):
                s.quad("glass", w.p(x0, g, 0), w.p(x1, g, 0), w.p(x1, z1, 0), w.p(x0, z0, 0))
            if w.w < 3:
                continue
            n = max(1, round(w.w/1.5))
            for i in range(n+1):
                x = w.w*i/n
                top = float(np.interp(x, S, Zt))-.3
                if top > g+3:
                    w.bar("frame", x, x, g+.2, top, .1, .09 if i % 4 else .16, .16)
            z = lobby
            while z < t["top"]-1:
                runs, x0 = [], None
                for x, zt in zip(S, Zt):        # wall stretches whose crown is above this band
                    if zt > z+.9 and x0 is None:
                        x0 = x
                    if zt <= z+.9 and x0 is not None:
                        runs.append((x0, x)); x0 = None
                if x0 is not None:
                    runs.append((x0, S[-1]))
                for a_, b_ in runs:
                    if b_-a_ > .5:
                        w.panel("spandrel", a_, b_, z, z+.75, .06)
                z += pitch
        tower_roof(s, t["roof"], g)
        ob = s.commit(f"Auto tower | {t['fid']}", "facade_towers.py: BDOT10k walls, 2025 LiDAR top along each wall, BDOT storeys.")
        ob["inferred"] = "Glass tint, mullion spacing 1.5 m, spandrel bands per storey, depths; roof is the LiDAR heightfield in 1 m cells and 0.25 m steps."
        ob["fid"] = t["fid"]
        total += len(ob.data.polygons)
        print("Auto tower", t["fid"], "floors", t["floors"], "pitch %.2f" % pitch, "faces", len(ob.data.polygons), flush=True)
    scene["Auto tower replaced context faces"] = replace_context(scene, [[tuple(p) for p in t["bdot_ring"]] for t in data["towers"]])
    scene["Auto tower overlays"] = len(data["towers"])
    scene["Auto tower faces"] = total
    print("Auto towers", len(data["towers"]), "faces", total, flush=True)


def tower_roof(s, r, ground):
    """Stepped roof from the LiDAR heightfield: equal-height cells merged into row runs, vertical risers where
    neighbouring cells differ by more than 0.3 m."""
    x0, y0, st, Zg = r["x0"], r["y0"], r["step"], r["z"]
    ny, nx = len(Zg), len(Zg[0])
    for j in range(ny):
        i = 0
        while i < nx:
            z = Zg[j][i]
            if z is None or z < ground+3:
                i += 1
                continue
            k = i
            while k+1 < nx and Zg[j][k+1] == z:
                k += 1
            a, b = x0+i*st, x0+(k+1)*st
            s.quad("roof", Vector((a, y0+j*st, z)), Vector((b, y0+j*st, z)), Vector((b, y0+(j+1)*st, z)), Vector((a, y0+(j+1)*st, z)))
            i = k+1
    for j in range(ny):
        for i in range(nx):
            z = Zg[j][i]
            if z is None:
                continue
            for di, dj in ((1, 0), (0, 1)):
                if i+di >= nx or j+dj >= ny or Zg[j+dj][i+di] is None:
                    continue
                z2 = Zg[j+dj][i+di]
                if abs(z2-z) <= .3:
                    continue
                lo, hi = sorted((z, z2))
                if di:
                    x = x0+(i+1)*st
                    p, q = Vector((x, y0+j*st, 0)), Vector((x, y0+(j+1)*st, 0))
                else:
                    y = y0+(j+1)*st
                    p, q = Vector((x0+i*st, y, 0)), Vector((x0+(i+1)*st, y, 0))
                s.quad("glass", p+Z*lo, q+Z*lo, q+Z*hi, p+Z*hi)


def borrow_references(buildings):
    """Buildings with no measured wall (mostly 3-4 storey courtyard wings hidden from every oblique) borrow the
    reference wall and colour of the nearest measured building with a similar storey count. Inferred."""
    donors = [b for b in buildings if b.get("reference_wall") is not None]
    cen = lambda b: (sum(p[0] for p in b["ring"])/len(b["ring"]), sum(p[1] for p in b["ring"])/len(b["ring"]))
    dc = [(cen(b), b) for b in donors]
    n = 0
    for b in buildings:
        if b.get("reference_wall") is not None or b["roof"]-b["ground"] < 6 or not donors:
            continue
        c = cen(b)
        near = sorted(dc, key=lambda e: math.dist(c, e[0])+40*abs(e[1]["floors"]-b["floors"]))[0][1]
        ref = next(w for w in near["walls"] if w["index"] == near["reference_wall"])
        good = [w for w in near["walls"] if w.get("score", 0) > .35 and w.get("classes")]
        b["borrowed_ref"] = dict(ref, index=-1)
        b["borrowed_from"] = near["fid"]
        b["borrowed_colour"] = [sum(w["colour"][i] for w in good)/len(good) for i in range(3)]
        n += 1
    return n


def verify(scene):
    obs = [o for o in bpy.data.collections["Auto facades"].objects if o.name.startswith("Auto facade |")]
    assert len(obs) == scene["Auto facade buildings"] > 0
    towers = [o for o in bpy.data.collections["Auto facades"].objects if o.name.startswith("Auto tower |")]
    assert len(towers) == scene.get("Auto tower overlays", 0)
    assert sum(len(o.data.polygons) for o in towers) == scene.get("Auto tower faces", 0)
    assert sum(len(o.data.polygons) for o in obs) == scene["Auto facade faces"]
    assert all(not o.data.validate() and not o.hide_render for o in obs)
    print("Verified auto facades", len(obs), "buildings,", scene["Auto facade faces"], "faces", flush=True)
