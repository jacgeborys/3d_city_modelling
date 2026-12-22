"""Render the city scene in the exact geometry of the oblique photos, for alignment and colour checks (Blender 5.2).

  blender -b output/Warsaw_city_v5.blend --python scripts/city_match_render.py -- match_v5 --views views.json [--sun 215,48]
views.json: [[name, k, x, y, z, w, h, res], ...] as in city_photo.view; output output/match/TAG/NAME.png with the same pixel size and geometry.
"""
import json, math, sys
from pathlib import Path
import bpy
from mathutils import Matrix, Vector
sys.path.insert(0, str(Path(__file__).resolve().parent))
import city_build as C
S = 1.05; D = {"N": (0, 1), "E": (1, 0), "S": (0, -1), "W": (-1, 0)}; sc = bpy.context.scene; opt = lambda k, d: C.argv[C.argv.index(k) + 1] if k in C.argv else d
C.CX, C.CY, C.H = sc["city"]; C.look("day"); sc.compositing_node_group = None                         # plain light, no haze or bloom
az, el = map(float, opt("--sun", "215,48").split(",")); a, e = math.radians(az), math.radians(el); sun = next(o for o in bpy.data.objects if o.type == "LIGHT")
sun.rotation_euler = Vector((-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), -math.sin(e))).to_track_quat("-Z", "Y").to_euler()
from city_palace_light import relight
relight(bpy.data.objects["Warsaw | Palace of Culture v2"])
cam = bpy.data.objects.new("Match", bpy.data.cameras.new("Match")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = "ORTHO"; cam.data.clip_start, cam.data.clip_end = 10, 6000
r = sc.render; r.engine = "BLENDER_EEVEE"; r.resolution_percentage = 100; ee = sc.eevee; ee.taa_render_samples = 24; ee.use_raytracing = True; ee.shadow_pool_size = "512"; r.image_settings.file_format = "PNG"
out = C.ROOT / "output/match" / C.TAG; out.mkdir(parents=True, exist_ok=True); q = math.sqrt(1 + S * S)
for name, k, x, y, z, w, h, res in json.loads(Path(opt("--views", "")).read_text()):
    d = Vector((*D[k], 0)); f = Vector((d.x * S, d.y * S, -1)).normalized(); right = Vector((d.y, -d.x, 0)); up = right.cross(f); back = -f
    cam.matrix_world = Matrix.Translation(Vector((x, y, z)) + back * 2500) @ Matrix((right, up, back)).transposed().to_4x4()
    # a metre along the ground covers 1/q m of the tilted picture: the photo mosaic is stretched back by q, done here with non-square pixels
    r.resolution_x, r.resolution_y = round(w / res), round(h / res); r.pixel_aspect_x, r.pixel_aspect_y = q, 1.
    r.resolution_x, r.resolution_y = round(w / res), round(h / res); cam.data.sensor_fit = "HORIZONTAL"; cam.data.ortho_scale = w
    r.filepath = str(out / f"{name}.png"); bpy.ops.render.render(write_still=True); print("MATCH", name, flush=True)
