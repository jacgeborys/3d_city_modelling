"""Blender: export a verified scene to one glTF (.glb) for Unreal + Cesium, plus the georeference.
Visible meshes (no trees, cameras or text) are baked to world coordinates and joined into 250 m chunks,
so every Unreal actor sits at the same transform. The .blend is opened read-only and never saved.
  blender -b output/SCENE.blend --python scripts/ue_export_gltf.py -- output/ue/SCENE
  -> output/ue/SCENE_partK.glb (--parts 4, --max-tex 2048) and output/ue/SCENE_georef.json
Georeference: local frame = EPSG:2180 minus (636409, 487105), z = PL-EVRF2007 height minus 113.96136.
Origin ellipsoid height 145.009 m (PROJ, EPSG:2180+9651 -> 4979); grid north is 1.5798 deg east of true north;
grid scale 1.00047 (true metres per grid metre).
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

OUT = Path(sys.argv[sys.argv.index("--")+1]) if "--" in sys.argv else Path(bpy.data.filepath).with_suffix("")
CHUNK = 250.0
SKIP_COLL = {"Broadleaf trees"}
PARTS = int(sys.argv[sys.argv.index("--parts")+1]) if "--parts" in sys.argv else 4
MAX_TEX = int(sys.argv[sys.argv.index("--max-tex")+1]) if "--max-tex" in sys.argv else 2048
GEOREF = dict(origin_epsg2180=[636409, 487105], origin_lon=20.9980956, origin_lat=52.2330679, origin_h_ellipsoid=145.009,
              z0_evrf2007=113.96136474609375, grid_north_azimuth_deg=1.5798, grid_scale=1.00047)


def skipped(ob):
    return any(c.name in SKIP_COLL for c in ob.users_collection) or ob.name.startswith("Canopy")


def main():
    scene = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    obs = [o for o in scene.objects if o.type == "MESH" and not o.hide_render and not skipped(o)]
    groups = {}
    for o in obs:
        bb = [o.matrix_world @ Vector(b) for b in o.bound_box]
        cx, cy = sum(v.x for v in bb)/8, sum(v.y for v in bb)/8
        groups.setdefault((math.floor(cx/CHUNK), math.floor(cy/CHUNK)), []).append(o)
    if "--georef-only" in sys.argv:
        groups = {}
    coll = bpy.data.collections.new("UE export")
    scene.collection.children.link(coll)
    faces = 0
    for (gx, gy), members in sorted(groups.items()):
        mats, bm = [], bmesh.new()
        for o in members:
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
            me.transform(o.matrix_world)
            if o.matrix_world.determinant() < 0:
                me.flip_normals()
            remap = []
            for slot in (me.materials or [None]):
                if slot not in mats:
                    mats.append(slot)
                remap.append(mats.index(slot))
            for p in me.polygons:
                p.material_index = remap[min(p.material_index, len(remap)-1)]
            bm.from_mesh(me)
            bpy.data.meshes.remove(me)
        me = bpy.data.meshes.new(f"chunk_{gx}_{gy}")
        bm.to_mesh(me)
        bm.free()
        for m in mats:
            me.materials.append(m)
        ob = bpy.data.objects.new(me.name, me)
        coll.objects.link(ob)
        faces += len(me.polygons)
        print("chunk", gx, gy, "objects", len(members), "faces", len(me.polygons), "materials", len(mats), flush=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    # Textures capped at MAX_TEX px (in memory only; the .blend is never saved) and the chunks split into
    # PARTS files, so each Unreal import session stays within a few GiB.
    for img in bpy.data.images:
        if img.size[0] > MAX_TEX or img.size[1] > MAX_TEX:
            f = MAX_TEX/max(img.size)
            img.scale(max(1, int(img.size[0]*f)), max(1, int(img.size[1]*f)))
    chunks = sorted(coll.objects, key=lambda o: o.name)
    for k in range(PARTS if groups else 0):
        for o in scene.objects:
            o.select_set(False)
        for o in chunks[k::PARTS]:
            o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=f"{OUT}_part{k}.glb", export_format="GLB", use_selection=True, export_apply=False,
                                  export_image_format="JPEG", export_yup=True, export_cameras=False, export_lights=False)
        print("part", k, len(chunks[k::PARTS]), "chunks", flush=True)
    # Clip polygon for Google tiles: the convex hull of the modelled ground, inset by nothing.
    ground = [o for o in obs if o.name in ("ONZ | terrain, roads and tramways", "Context | Aerial terrain")]
    pts = [(o.matrix_world @ v.co).xy for o in ground for v in list(o.data.vertices)[::7]]
    hull = convex_hull([(p.x, p.y) for p in pts])
    json.dump(dict(GEOREF, chunks=len(groups), faces=faces, objects=len(obs), clip_hull_local=hull,
                   axes="Blender x east (grid), y north (grid), z up, metres; glTF exported +Y up"),
              open(str(OUT)+"_georef.json", "w"), indent=1)
    print("UE export", len(obs), "objects ->", len(groups), "chunks,", faces, "faces ->", str(OUT)+".glb", flush=True)


def convex_hull(p):
    p = sorted(set((round(x, 1), round(y, 1)) for x, y in p))
    cross = lambda o, a, b: (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    lo, hi = [], []
    for q in p:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], q) <= 0:
            lo.pop()
        lo.append(q)
    for q in reversed(p):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], q) <= 0:
            hi.pop()
        hi.append(q)
    return lo[:-1]+hi[:-1]


main()
