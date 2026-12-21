"""Blender: south extension of the Warsaw context (manifest key "south", data from onz_south_data.py).
Replaces the context terrain with the 2025 city-LiDAR ground over the extended bounds, re-seats context wall bottoms,
trees and cars on it, makes the clipped edge buildings whole and adds the strip footprints as masses joined into
"Context | BDOT10k footprints" (so auto facades and towers replace them like any other context building).
"""
import json

import bpy
import numpy as np

import onz_context_render as ocr
from onz_facade_auto import replace_context

FOOTPRINTS = "Context | BDOT10k footprints"
TERRAIN = "Context | Aerial terrain"


def sampler(bounds, step, grid):
    w, s = bounds[0], bounds[1]
    g = np.asarray(grid)

    def z(x, y):
        u = np.clip((np.asarray(x) - w) / step, 0, g.shape[1] - 1.001)
        v = np.clip((np.asarray(y) - s) / step, 0, g.shape[0] - 1.001)
        i, j = u.astype(int), v.astype(int)
        a, b = u - i, v - j
        return (1 - b) * ((1 - a) * g[j, i] + a * g[j, i + 1]) + b * ((1 - a) * g[j + 1, i] + a * g[j + 1, i + 1])
    return z


def build(scene, folder, settings):
    data = json.loads((folder / settings["file"]).read_text())
    old = json.loads((folder / "Warsaw_visible_manifest.json").read_text())
    z_old = sampler(old["bounds"], old["step"], old["terrain"])
    z_new = sampler(data["bounds"], data["step"], data["terrain"])
    col = bpy.data.collections[ocr.COLLECTION]

    image = bpy.data.images.load(str(folder / data["photo"]))
    image.pack()
    ground = ocr.photo_material("Context | Aerial ground 2025 south", image, (.15, .16, .15), .92, .85)
    roof = ocr.photo_material("Context | Aerial roofs 2025 south", image, (.26, .24, .22), .74, .82)

    # 1. Terrain: same grid layout, extended south, measured ground.
    bpy.data.objects.remove(scene.objects[TERRAIN], do_unlink=True)
    faces = ocr.ground_mesh(col, data, ground)

    # 2. Context wall bottoms (min(base, ground) - 0.3 on the old extrapolated ground) follow the new ground down.
    ob = scene.objects[FOOTPRINTS]
    me = ob.data
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    bottom = co[:, 2] <= z_old(co[:, 0], co[:, 1]) - .29
    target = z_new(co[:, 0], co[:, 1]) - .5
    low = bottom & (target < co[:, 2])
    co[low, 2] = target[low]
    me.vertices.foreach_set("co", co.ravel())
    me.update()

    # 3. Trees and cars sit on the ground: shift by the terrain change at their base.
    moved = 0
    for name in ("Broadleaf trees", "cars"):
        if name in bpy.data.collections:
            for o in bpy.data.collections[name].all_objects:
                x, y = o.matrix_world.translation.xy
                dz = float(z_new(x, y) - z_old(x, y))
                if abs(dz) > .05:
                    o.matrix_world.translation.z += dz
                    moved += 1

    # 4. Edge buildings were clipped at the old south edge: remove their pieces, rebuild them whole.
    edge = set(data["edge_ids"])
    rings = [part[0] for b in data["buildings"] if b[0] in edge for part in b[2]]
    removed = replace_context(scene, rings) if rings else 0

    # 5. Strip masses with the context builder, joined into the footprint mesh.
    walls = [ocr.wall_material(i, c) for i, c in enumerate(ocr.PALETTE)]
    fake = dict(bounds=data["bounds"], step=data["step"], terrain=data["terrain"], buildings=data["buildings"])
    n_faces = ocr.block_mesh(col, fake, [roof] + walls)
    new = [o for o in col.objects if o.name.startswith(FOOTPRINTS + ".")]
    assert len(new) == 1, [o.name for o in new]
    with bpy.context.temp_override(active_object=ob, object=ob, selected_objects=[ob, new[0]],
                                   selected_editable_objects=[ob, new[0]]):
        bpy.ops.object.join()
    assert FOOTPRINTS in scene.objects and not any(o.name.startswith(FOOTPRINTS + ".") for o in col.objects)

    scene["South extension"] = (f"Context extended to y {data['bounds'][1]} m: 2025 LiDAR ground "
                                f"({data['ground_observed_percent']}% observed), 2025 orthophoto, "
                                f"{len(data['buildings'])} BDOT10k footprints with DSM roof medians.")
    scene["South terrain faces"] = faces
    scene["Warsaw context footprints"] = scene.get("Warsaw context footprints", 0) + len(data["buildings"]) - len(edge)
    print(f"South: terrain {faces} faces, {int(low.sum())} wall bottoms lowered, {moved} trees/cars re-seated, "
          f"{removed} clipped edge faces removed, {len(data['buildings'])} footprints ({n_faces} faces) added", flush=True)
