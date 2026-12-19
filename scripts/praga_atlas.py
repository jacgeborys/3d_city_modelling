"""Render linked city and neighbourhood stills in Blender, without saving either scene."""
import os
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


OUT = Path(__file__).resolve().parents[1] / "output"
TAG = os.getenv("ATLAS_TAG", "Atlas")
STREET = (Vector((66.05, -9.50, 0)), Vector((3.06, -59.60, 0)))
CENTER = sum(STREET, Vector()) / 2
BLOCK = (Vector((20, -23, 6)), Vector((52, -175, 186)), 276)


def load(name):
    bpy.ops.wm.open_mainfile(filepath=str(OUT / name), load_ui=False, use_scripts=False)
    sc = bpy.context.scene
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"
    prefs.get_devices()
    for dev in prefs.devices:
        dev.use = dev.type == "CUDA"
    sc.cycles.device = "GPU" if any(dev.use for dev in prefs.devices) else "CPU"
    sc.render.resolution_x = 1920
    sc.render.resolution_y = 1080
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    return sc


def project(sc, cam):
    bpy.context.view_layer.update()
    points = []
    for pos in (CENTER, *STREET, Vector((0, 0, 0))):
        x, y, depth = world_to_camera_view(sc, cam, pos)
        assert 0 < x < 1 and 0 < y < 1 and depth > 0
        points.append((round(100*x, 5), round(100*(1-y), 5)))
    print(cam.name, "from top left (%): center, ends, origin", points, flush=True)
    return points


def render(sc, name, samples):
    sc.cycles.samples = samples
    sc.render.filepath = str(OUT / "renders" / f"{TAG}_{name}.png")
    bpy.ops.render.render(write_still=True)


def shot(sc, name, pose, samples):
    target, offset, width = pose
    cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    sc.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = width
    cam.data.clip_end = 5000
    cam.location = target + offset
    cam.rotation_euler = (-offset).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    points = project(sc, cam)
    render(sc, name, samples)
    return points


def main():
    for name in ("city", "centre", "district", "shells", "detail"):
        dest = OUT / "renders" / f"{TAG}_{name}.png"
        if dest.exists():
            raise FileExistsError(dest)
    city = load("Warsaw_massing.blend")
    # Coplanar road strips can shadow one another at junctions. Keep these
    # ground markings visible to the camera and able to receive shadows.
    for ob in city.objects:
        if ob.name.startswith("R • "):
            ob.visible_shadow = False
            ob.visible_diffuse = False
    city.camera = city.objects["Central Warsaw"]
    project(city, city.camera)
    render(city, "centre", 12)
    # Match the wide view settings used to produce Warsaw_all.png.
    wide = city.objects["Warsaw extent"]
    wide.location.x += 1750
    wide.data.ortho_scale = 41900
    project(city, wide)
    city.camera = wide
    sun = city.objects["Morning"]
    sun.rotation_euler = Vector((.61, .85, -.37)).to_track_quat("-Z", "Y").to_euler()
    sun.data.energy = 6.2
    city.world.color = (.41, .508, .653)
    city.view_settings.exposure = .04
    city.cycles.use_denoising = False
    city.cycles.max_bounces = 1
    render(city, "city", 16)
    for ob in city.objects:
        if ob.name.startswith(("B • ", "R • ")):
            ob.hide_render = ob.location.xy.length > 2850
    city.cycles.max_bounces = 3
    city.cycles.use_denoising = True
    city.world.color = (.56, .655, .78)
    city.view_settings.exposure = -.25
    sun.data.energy = 3.3
    sun.rotation_euler = Vector((-.927, -.361, -.73)).to_track_quat("-Z", "Y").to_euler()
    shot(city, "district", (Vector((-80, -40, 0)), Vector((280, -1670, 1560)), 1540), 16)
    reference = shot(city, "shells", BLOCK, 20)
    local = load("Praga_street.blend")
    local.world.mist_settings.start = 350
    detail = shot(local, "detail", BLOCK, 32)
    assert detail == reference, (reference, detail)
    print("Both cameras agree at all four control points.")


if __name__ == "__main__":
    main()
