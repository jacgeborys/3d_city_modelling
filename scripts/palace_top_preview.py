"""Fast look at the Palace alone (no city): blender -b --factory-startup --python-exit-code 1 --python scripts/palace_top_preview.py -- TAG [--shots south,east,close,crown,clock,low]
Appends the Palace from output/Warsaw_city_v5.blend, runs city_palace_top.build, writes output/match/TAG/SHOT.png. south/east copy the oblique photo direction.
"""
import math, sys
from pathlib import Path
import bpy
from mathutils import Vector
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "scripts")); A = sys.argv[sys.argv.index("--") + 1:]
import city_palace_top as T
NAME = "Warsaw | Palace of Culture v2"; sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
with bpy.data.libraries.load(str(ROOT / "output/Warsaw_city_v5.blend")) as (src, dst): dst.objects = [NAME]
ob = dst.objects[0]; sc.collection.objects.link(ob); T.build(ob); bpy.context.view_layer.update()
SHOTS = {"south": ((0, -1), 160, 78, None), "east": ((1, 0), 160, 78, None), "close": ((-.45, -1), 158, 0, (120, 172, 42)), "crown": ((-.6, -1), 134, 0, (85, 160, 40)), "clock": ((-.35, -1), 178, 0, (90, 178, 22)), "low": ((1, -.35), 172, 0, (420, 87, 95))}
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (.55, .68, .9, 1); bg.inputs[1].default_value = .55
s = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); s.data.energy = 3.4; s.data.angle = .01; s.data.color = (1, .94, .84); s.rotation_euler = (math.radians(48), 0, math.radians(-35)); sc.collection.objects.link(s)
r = sc.render; r.engine = "BLENDER_EEVEE"; r.resolution_x, r.resolution_y = 900, 1200; sc.eevee.taa_render_samples = 32; sc.eevee.use_shadows = True; sc.view_settings.view_transform = "Khronos PBR Neutral"
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_end = 5000; cam.data.sensor_fit = "VERTICAL"; out = ROOT / "output/match" / A[0]; out.mkdir(parents=True, exist_ok=True)
for k in (A[A.index("--shots") + 1] if "--shots" in A else "south,close,crown,low").split(","):
    d, z, ortho, per = SHOTS[k]; t = ob.matrix_world @ Vector((*T.C, z)); d = Vector(d).normalized()
    if ortho: cam.data.type = "ORTHO"; cam.data.ortho_scale = ortho; p = t + Vector((d.x, d.y, 1 / 1.05)) * 400
    else: cam.data.type = "PERSP"; cam.data.sensor_height = 24; cam.data.lens = 12 / math.tan(math.atan(per[2] / 2 / per[0])); p = Vector((t.x + d.x * per[0], t.y + d.y * per[0], per[1]))
    cam.location = p; cam.rotation_euler = (t - p).to_track_quat("-Z", "Y").to_euler(); r.filepath = str(out / f"{k}.png"); bpy.ops.render.render(write_still=True); print("SHOT", k, flush=True)
