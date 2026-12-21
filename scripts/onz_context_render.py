"""Extend the saved ONZ survey scene with local aerial and BDOT10k context."""

import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

sys.path.insert(0, str(Path(__file__).resolve().parent))
from warsaw_tiles import polygon
from onz_palace import build_palace
from onz_blocks import BlockDetails, finish

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
VIEWS = {
    "aerial": ((140, 230, 48), (-855, -300, 900), 36),
    "skyline": ((190, 110, 97), (-915, -405, 590), 44),
    "repeat": ((-868, 750, 12), (-130, -70, 76), 39),
    "apartments": ((703, 459, 7), (87, 12, 49), 32),
}
COLLECTION = "Warsaw | Surrounding blocks"
PALETTE = [
    (.47, .44, .39), (.53, .52, .48), (.39, .40, .39),
    (.57, .56, .53), (.45, .36, .29), (.32, .36, .38),
]


def mesh(collection, name, verts, faces, materials):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    if data.validate():
        raise ValueError(f"Invalid mesh data for {name}")
    data.update()
    for mat in materials:
        data.materials.append(mat)
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    return data


def photo_material(name, image, neutral, fraction, roughness):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    uv = tree.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "Orthophoto"
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.extension = "EXTEND"
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.inputs[0].default_value = fraction
    mix.inputs[1].default_value = (*neutral, 1)
    bsdf = tree.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = roughness
    tree.links.new(uv.outputs[0], tex.inputs[0])
    tree.links.new(tex.outputs["Color"], mix.inputs[2])
    tree.links.new(mix.outputs[0], bsdf.inputs["Base Color"])
    return mat


def wall_material(index, color):
    mat = bpy.data.materials.new(f"Context | Inferred facade {index + 1}")
    mat.use_nodes = True
    tree = mat.node_tree
    uv = tree.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "Facade bays"
    separate = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(uv.outputs[0], separate.inputs[0])
    axes = []
    for component, width in [("X", .30 + .025 * (index % 3)), ("Y", .29)]:
        repeat = tree.nodes.new("ShaderNodeMath")
        repeat.operation = "FRACT"
        tree.links.new(separate.outputs[component], repeat.inputs[0])
        mask = tree.nodes.new("ShaderNodeMath")
        mask.operation = "COMPARE"
        mask.inputs[1].default_value = .53
        mask.inputs[2].default_value = width
        tree.links.new(repeat.outputs[0], mask.inputs[0])
        axes.append(mask)
    window = tree.nodes.new("ShaderNodeMath")
    window.operation = "MULTIPLY"
    for axis, socket in zip(axes, window.inputs):
        tree.links.new(axis.outputs[0], socket)
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.inputs[1].default_value = (*color, 1)
    mix.inputs[2].default_value = (.085, .105, .122, 1)
    tree.links.new(window.outputs[0], mix.inputs[0])
    bsdf = tree.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = .78
    tree.links.new(mix.outputs[0], bsdf.inputs["Base Color"])
    return mat


def photo_uv(data, bounds):
    w, s, e, n = bounds
    layer = data.uv_layers.new(name="Orthophoto")
    coords = [(v.co.x - w, v.co.y - s) for v in data.vertices]
    layer.data.foreach_set("uv", [
        value for loop in data.loops
        for value in (coords[loop.vertex_index][0] / (e - w), coords[loop.vertex_index][1] / (n - s))
    ])


def ground_mesh(collection, manifest, material):
    w, s, _, _ = manifest["bounds"]
    step = manifest["step"]
    core = manifest["core"]
    grid = manifest["terrain"]
    width = len(grid[0])
    verts = [(w + step * col, s + step * row, z)
             for row, values in enumerate(grid) for col, z in enumerate(values)]
    faces = []
    for row in range(len(grid) - 1):
        for col in range(width - 1):
            x, y = w + col * step, s + row * step
            if -core <= x < core and -core <= y < core:
                continue
            i = row * width + col
            faces.append((i, i + 1, i + width + 1, i + width))
    data = mesh(collection, "Context | Aerial terrain", verts, faces, [material])
    photo_uv(data, manifest["bounds"])
    return len(faces)


def block_mesh(collection, manifest, materials):
    relief = None
    if manifest.get("relief"):
        from onz_relief import Relief
        relief = Relief()
    reviewed = set(manifest.get("reviewed_block_ids", []))
    completed=set()
    detail_type = BlockDetails
    if manifest.get("amber"):
        from onz_amber import detail_class
        detail_type = detail_class(BlockDetails)
    details = detail_type(collection, mesh) if reviewed else None
    w, s, _, _ = manifest["bounds"]
    step = manifest["step"]
    grid = manifest["terrain"]

    def ground(x, y):
        u, v = (x - w) / step, (y - s) / step
        i, j = min(int(u), len(grid[0]) - 2), min(int(v), len(grid) - 2)
        a, b = u - i, v - j
        return (1 - b) * ((1 - a) * grid[j][i] + a * grid[j][i + 1]) + b * (
            (1 - a) * grid[j + 1][i] + a * grid[j + 1][i + 1])

    verts, faces, slots, windows = [], [], [], []
    for fid, floors, parts, *roof_level in manifest["buildings"]:
        apartment=manifest.get("inferred_apartments",{}).get(str(fid))
        if fid == 8121:
            build_palace(collection, mesh)
            continue
        wall_slot = 1 + fid % len(PALETTE)
        for rings in parts:
            outline = rings[0]
            base = sorted(ground(x, y) for x, y in outline)[len(outline) // 2]
            top = base + 3.1 * floors + .65
            if roof_level and roof_level[0] > base + 2.3:
                top = roof_level[0]
            courses = max(1, round((top - base - .65) / 3.1))
            if apartment:
                courses=int(floors)
                assert 2.45 < (top-base)/courses < 3.9
            spacing = (top - base) / (courses + .21)
            enrich = relief and fid not in reviewed and relief.select(fid, outline, courses)
            if enrich and fid != 40260:
                relief.roof(fid, rings, top)
            if fid in reviewed and fid != 40260:
                details.roof(fid, rings, top, courses)
            first = len(faces)
            polygon(verts, faces, rings, (0, 0), top, extrude=False)
            slots.extend([0] * (len(faces) - first))
            windows.extend([None] * (len(faces) - first))
            for ring_index, ring in enumerate(rings):
                edges = list(zip(ring, ring[1:] + ring[:1]))
                signed_area = sum(x * yy - y * xx for ((x, y), (xx, yy)) in edges)
                if (signed_area > 0) != (ring_index == 0):
                    edges = [(b, a) for a, b in edges]
                for edge_index,((x, y), (xx, yy)) in enumerate(edges):
                    length = math.hypot(xx - x, yy - y)
                    if length < .005:
                        continue
                    za = min(base, ground(x, y)) - .3
                    zb = min(base, ground(xx, yy)) - .3
                    bays = max(1, round(length / 3.15))
                    start = len(verts)
                    verts.extend([(x, y, za), (xx, yy, zb), (xx, yy, top), (x, y, top)])
                    faces.append((start, start + 1, start + 2, start + 3))
                    shared=edge_index in manifest.get("shared_edges",{}).get(str(fid),[])
                    if enrich and not shared:
                        relief.edge(fid, x,y,xx,yy,base,top,courses,spacing,bays)
                    glazed = fid in reviewed and not shared and details.wall(fid, x, y, xx, yy, base, top, courses, spacing, apartment)
                    if glazed:
                        completed.add(fid)
                    slots.append(wall_slot + len(PALETTE) if glazed or shared or (enrich and fid==40260) else wall_slot)
                    windows.append(((0, (za - base) / spacing), (bays, (zb - base) / spacing),
                                    (bays, courses + .21), (0, courses + .21)))
    if details:
        assert completed==reviewed, reviewed-completed
        collection["Reviewed IDs"]=sorted(reviewed)
        details.flush()
        collection["Geometric panes"] = details.panes
        if manifest.get("amber"):
            collection["Balcony screens"]=details.screens
            print("Details",details.screens,"balcony screens",flush=True)
        collection["Detailed walls"] = details.walls
        collection["Roof groups"] = details.plants
        print(f"Details {details.panes} panes, {details.walls} walls, {details.plants} roof groups", flush=True)
    data = mesh(collection, "Context | BDOT10k footprints", verts, faces, materials)
    data.polygons.foreach_set("material_index", slots)
    photo_uv(data, manifest["bounds"])
    layer = data.uv_layers.new(name="Facade bays")
    for face, coords in zip(data.polygons, windows):
        if coords:
            for index, uv in zip(face.loop_indices, coords):
                layer.data[index].uv = uv
    if relief:
        relief.flush(bpy.context.scene)
    return len(faces)


def camera(scene, name, view):
    aim, offset, lens = VIEWS[view]
    cam = scene.camera.copy()
    cam.data = scene.camera.data.copy()
    cam.name = "Warsaw | " + name
    scene.collection.objects.link(cam)
    cam.location = Vector(aim) + Vector(offset)
    cam.rotation_euler = (-Vector(offset)).to_track_quat("-Z", "Y").to_euler()
    cam.data.type = "PERSP"
    cam.data.lens = lens
    cam.data.shift_x = cam.data.shift_y = 0
    cam.data.clip_end = 10000
    return cam


def build(scene, manifest_path):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    collection = bpy.data.collections.new(COLLECTION)
    scene.collection.children.link(collection)
    image = bpy.data.images.load(str(manifest_path.parent / manifest["photo"]))
    image.pack()
    ground = photo_material("Context | Aerial ground", image, (.15, .16, .15), .92, .85)
    roof = photo_material("Context | Aerial roofs", image, (.26, .24, .22), .74, .82)
    ground_faces = ground_mesh(collection, manifest, ground)
    block_faces = block_mesh(collection, manifest, [roof] + [
        wall_material(i, color) for i, color in enumerate(PALETTE)
    ] + [
        finish(f"Masonry {i}", color, .79) for i, color in enumerate(PALETTE) if manifest.get("reviewed_block_ids")
    ])
    for name in ("ONZ | studio", "ONZ | cut edges"):
        ob = scene.objects[name]
        ob.hide_render = True
        ob.hide_set(True)
    scene["Warsaw context"] = (
        "GUGiK 2025 orthophoto and classified LiDAR. Terrain outside LiDAR coverage is "
        "extrapolated. BDOT10k footprints with LiDAR roof levels where sampled and "
        "floor-based height estimates elsewhere. Facade bays are inferred."
    )
    scene["Warsaw context footprints"] = len(manifest["buildings"])
    scene["Warsaw context LiDAR roof levels"] = manifest.get("lidar_roof_levels", 0)
    scene["Warsaw context ground faces"] = ground_faces
    scene["Warsaw context building faces"] = block_faces
    print(f"Context {len(manifest['buildings'])} footprints, "
          f"{scene['Warsaw context LiDAR roof levels']} LiDAR roof levels, {ground_faces} terrain faces, "
          f"{block_faces} building faces", flush=True)


def verify(scene):
    if "Palace v2 faces" in scene:
        from onz_palace2 import verify as check_palace
        check_palace(scene)
    if "Auto facade buildings" in scene:
        from onz_facade_auto import verify as check_auto
        check_auto(scene)
    if "PZU panes" in scene:
        from onz_pzu import verify as check_pzu
        check_pzu(scene)
    if "Twarda 4 panes" in scene:
        from onz_twarda4 import verify as check_twarda
        check_twarda(scene)
    if "ONZ landmark study" in scene:
        from onz_landmarks import verify as check_landmarks
        check_landmarks(scene)
    if "Q22 panes" in scene:
        from onz_q22 import verify as check_q22
        check_q22(scene)
    if "Relief faces" in scene:
        ob=scene.objects["Warsaw | Architectural relief"]
        assert len(ob.data.polygons)==scene["Relief faces"]>0 and not ob.data.validate()
        print("Verified packed relief",scene["Relief counts"],flush=True)
    if "Estimated cars" in scene:
        assert len(bpy.data.collections["cars"].objects)==scene["Estimated cars"]>0
    if "Estimated crowns" in scene:
        if "Palace v2 faces" not in scene:      # v2 replaces the v1 Palace and its roofs
            assert len(scene.objects["Palace | Congress Hall and wing roofs"].data.polygons)==scene["Palace roof faces"]
        assert len(bpy.data.collections["Broadleaf trees"].objects)==scene["Estimated crowns"]>0
        print("Verified packed trees",scene["Estimated crowns"],flush=True)
    if "Afternoon details" in scene:
        for label in ("Cosmopolitan","Zlota 44"):
            ob=scene.objects[label+" | inferred facade"]
            retired=label=="Cosmopolitan" and "Twarda 4 panes" in scene
            assert len(ob.data.polygons)==ob["panel count"]>0 and ob.hide_render==retired
            assert not ob.data.validate()
        print("Verified packed tower metalwork",flush=True)
    collection = bpy.data.collections[COLLECTION]
    blocks = [obj for obj in collection.objects if obj.name.startswith("Blocks | Windows and roofs")]
    assert len(collection.objects) == 2 + len(blocks) + int("Warsaw | Palace of Culture" in collection.objects)
    if "Geometric panes" in collection:
        assert "Warsaw | Palace of Culture" in collection.objects or "Palace v2 faces" in scene
        assert len(collection["Reviewed IDs"])>0
        if scene.get("Verified ONZ panels"):
            report=json.loads((OUT/"diagnostics/ONZ_panel_z21.json").read_text())
            import slab_facades
            slab_facades.verify(scene,report)
            print("Verified packed core with 4 west and 8 prior slab faces",flush=True)
        counts = [0] * 7
        for obj in blocks:
            for face in obj.data.polygons:
                counts[face.material_index] += 1
        assert sum(counts[:4])-collection.get("Balcony screens",0) == collection["Geometric panes"] > 0
        assert counts[6] == 5 * collection["Roof groups"]
    assert scene["Warsaw context footprints"] > 0
    assert scene.camera.name.startswith("Warsaw |")
    for name in ("ONZ | studio", "ONZ | cut edges"):
        assert scene.objects[name].hide_render
    assert any(image.packed_file for image in bpy.data.images if image.name.endswith("_ortho.jpg"))
    print(f"Verified packed imagery, camera and {scene['Warsaw context footprints']} footprints", flush=True)


def use_render_textures():
    paths = {
        "ONZ_wall_quality.jpg": OUT / "diagnostics/Warsaw_ONZ_context_texture_wall.jpg",
        "ortho_10cm.jpg": OUT / "diagnostics/Warsaw_ONZ_context_texture_ground.jpg",
    }
    copies = {name: bpy.data.images.load(str(path)) for name, path in paths.items()}
    restore = []
    for material in bpy.data.materials:
        if not material.node_tree:
            continue
        for node in material.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image and node.image.name in copies:
                original = node.image
                restore.append((node, original))
                node.image = copies[original.name]
    for original in {original for _, original in restore}:
        original.buffers_free()
    return restore, copies.values()


def complete_png(path):
    with path.open("rb") as stream:
        stream.seek(-12, 2)
        return stream.read() == b"\x00\x00\x00\x00IEND\xaeB`\x82"


def main(manifest, tag, mode, *views):
    scene = bpy.context.scene
    if mode == "verify":
        verify(scene)
        return
    target = OUT / f"{tag}.blend"
    paths = {v: OUT / "renders" / f"{tag}_{v}.png" for v in views}
    if target.exists() and mode != "stills":
        raise FileExistsError(target)
    for path in paths.values():
        if path.exists() and (mode != "resume" or not complete_png(path)):
            raise FileExistsError(path)
    spec=json.loads(Path(manifest).read_text(encoding="utf-8"))
    for key, study in spec.get("still_cameras", {}).items():
        assert key not in VIEWS
        VIEWS[key]=(study["aim"],study["offset"],study["lens"])
    if mode == "stills":
        assert Path(bpy.data.filepath).resolve() == target
        cameras = {v: scene.objects["Warsaw | " + v] for v in views}
    elif spec.get("landmark_study") or spec.get("twarda4") or spec.get("pzu") or spec.get("auto_facades") or spec.get("palace"):
        assert Path(bpy.data.filepath).resolve()==(OUT/spec["base"]).resolve()
        cameras = {v: scene.objects["Warsaw | " + v] for v in spec["views"]
                   if v not in spec["still_cameras"]}
        for key in spec["still_cameras"]:
            cameras[key]=camera(scene,key,key)
            cameras[key].data.dof.use_dof=False
        if spec.get("twarda4"):
            from onz_twarda4 import build as add_twarda
            add_twarda(scene,Path(manifest).parent,spec["twarda4"])
        elif spec.get("landmark_study"):
            from onz_landmarks import build as add_landmarks
            add_landmarks(scene,Path(manifest).parent,spec["landmark_study"])
        if spec.get("pzu"):
            from onz_pzu import build as add_pzu
            add_pzu(scene,Path(manifest).parent,spec["pzu"])
        if spec.get("south"):
            from onz_south import build as add_south
            add_south(scene,Path(manifest).parent,spec["south"])
        if spec.get("auto_facades"):
            from onz_facade_auto import build as add_auto
            add_auto(scene,Path(manifest).parent,spec["auto_facades"])
        if spec.get("palace"):
            from onz_palace2 import build as add_palace
            add_palace(scene,Path(manifest).parent,spec["palace"])
    else:
        build(scene, Path(manifest))
        if Path(bpy.data.filepath).stem=="ONZ_panel_z21":
            scene["Verified ONZ panels"]=True
        amber=spec.get("amber")
        if "comparison" in spec:
            x,y,z,az,el,f=spec["comparison"]
            direction=Vector((math.cos(az)*math.cos(el),math.sin(az)*math.cos(el),-math.sin(el)))
            offset=-1200*direction
            VIEWS["comparison"]=(Vector((x,y,z))-offset,offset,36*f/1620)
        if amber:
            VIEWS["centre"]=((167,-31,104),(-720,-405,414),53)
        cameras = {v: camera(scene, v, v) for v in VIEWS}
        for key, study in spec.get("still_cameras", {}).items():
            if "focus" in study:
                body=cameras[key]
                optics=body.data
                optics.sensor_fit="HORIZONTAL"
                optics.sensor_width=36
                optics.dof.use_dof=True
                optics.dof.focus_distance=(body.location-Vector(study["focus"])).length
                optics.dof.aperture_fstop=study["fstop"]
                optics.dof.aperture_blades=9
        scene.objects["Morning"].rotation_euler = Vector((.85, .65, -.75)).to_track_quat("-Z", "Y").to_euler()
        if amber:
            from onz_amber import light
            light(scene)
        if "comparison" in spec:
            cameras["comparison"].data.sensor_width=36
            cameras["comparison"].data.sensor_fit="HORIZONTAL"
            sun=scene.objects["Morning"]
            sun.rotation_euler=Vector((.57,.82,-1.03)).to_track_quat("-Z","Y").to_euler()
            sun.data.color=(1,.965,.91)
            sun.data.energy=3.15
            scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value=.69
            scene["Comparison"]="Approximate screenshot alignment, six landmark anchors. Neutral daylight."
        if spec.get("trees"):
            from onz_day_palace import build as palace_roofs
            palace_roofs(scene)
            from onz_day_cars import build as cars
            cars(scene)
            from praga_trees import place
            records=json.loads((Path(manifest).parent/spec["trees"]).read_text())
            place(records)
            scene["Estimated crowns"]=len(records)
        if spec.get("relief"):
            from onz_relief import lighting
            lighting(scene,cameras["comparison"])
        if spec.get("prism"):
            from onz_q22 import build as build_q22
            build_q22(scene, Path(manifest).parent, spec["prism"])
    scene.render.resolution_x, scene.render.resolution_y = (960, 540) if mode == "preview" else (1920, 1080)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    if mode == "save":
        scene.camera = cameras["aerial"]
        scene.render.filepath = str(OUT / "renders" / f"{tag}_work.png")
        verify(scene)
        bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
        return
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"
    prefs.get_devices()
    for dev in prefs.devices:
        dev.use = dev.type == "CUDA"
    scene.cycles.device = "GPU" if any(dev.use for dev in prefs.devices) else "CPU"
    scene.cycles.samples = 8 if mode == "preview" else 48
    scene.cycles.use_denoising = True
    scene.cycles.denoising_use_gpu = scene.cycles.device == "GPU"
    scene.cycles.use_preview_denoising = False
    scene.cycles.use_auto_tile = True
    scene.cycles.tile_size = 256
    scene.render.use_simplify = True
    scene.cycles.texture_limit_render = "2048" if mode == "preview" else spec.get("texture_limit", "4096")   # big scenes: cap RAM
    scene.render.use_persistent_data = False
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 3
    restore, copies = use_render_textures()
    for view, path in paths.items():
        if path.exists():
            continue
        scene.camera = cameras[view]
        bpy.context.view_layer.update()
        check_aim = view in ("repeat","apartments") or view in spec.get("still_cameras", {})
        aim = VIEWS[view][0] if check_aim else spec.get("saved_aims", {}).get(view,(0,0,40))
        centre = world_to_camera_view(scene, scene.camera, Vector(aim))
        assert 0 < centre.x < 1 and 0 < centre.y < 1
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
    if mode in {"final", "resume"}:
        for node, original in restore:
            node.image = original
        for copy in copies:
            bpy.data.images.remove(copy)
        scene.camera = cameras[views[0]]
        scene.render.filepath = str(paths[views[0]])
        verify(scene)
        bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)


if __name__ == "__main__":
    main(*sys.argv[sys.argv.index("--") + 1:])
