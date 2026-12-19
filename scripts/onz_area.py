"""Render stills from the packed ONZ East study, without resaving the scene."""
from pathlib import Path
import re
import sys
import time

import bpy
from mathutils import Vector


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
scene = bpy.context.scene
if Path(bpy.data.filepath).resolve() != OUT / "ONZ_East.blend":
    raise ValueError("Open output/ONZ_East.blend first")

tag, quality, *shots = sys.argv[sys.argv.index("--")+1:]
if not re.fullmatch(r"ONZ_area_[A-Za-z0-9_]+", tag) or not shots:
    raise ValueError("Provide a new ONZ_area_ prefix, quality and view names")
width, samples = {"preview": (960, 8), "final": (3840, 64)}[quality]
views = {
    "centre": ((-800, -195, 808), (112, 52, 75), 738),
    "crossing": ((-830, -241, 1345), (60, 6, 48), 464),
    "district": ((-815, -465, 792), (0, 0, 26), 1300),
}
paths = {shot: OUT / "renders" / f"{tag}_{shot}.png" for shot in shots}
for shot, path in paths.items():
    if shot not in views:
        raise ValueError(shot)
    if path.exists():
        raise FileExistsError(path)

prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "CUDA"
prefs.get_devices()
for device in prefs.devices:
    device.use = device.type == "CUDA"
scene.cycles.device = "GPU" if any(d.use for d in prefs.devices) else "CPU"
scene.cycles.samples = samples
scene.cycles.use_denoising = True
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = .012 if quality == "final" else .05
scene.render.resolution_percentage = 100
scene.render.resolution_x = width
scene.render.resolution_y = width * 9 // 16
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.use_overwrite = False
district = scene.objects["ONZ | district"]
print("ONZ area", quality, width, samples, scene.cycles.device, flush=True)
for shot, path in paths.items():
    start = time.monotonic()
    cam = district
    if views[shot]:
        direction, target, span = views[shot]
        cam = district.copy()
        cam.data = district.data.copy()
        scene.collection.objects.link(cam)
        cam.location = Vector(target) + Vector(direction)
        cam.rotation_euler = (-Vector(direction)).to_track_quat("-Z", "Y").to_euler()
        cam.data.ortho_scale = span
    scene.camera = cam
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    if not path.is_file():
        raise RuntimeError(f"No still at {path}")
    print("ONZ saved", path, round(time.monotonic()-start, 1), "seconds", flush=True)
