"""Quick look at the buildings of city_towers8.py without the city (Blender): each from two sides on one sheet of tiles.

  blender -b --factory-startup --python-exit-code 1 --python scripts/city_towers8_try.py -- OUTDIR [name+name]      writes OUTDIR/NAME_a.png and NAME_b.png
"""
import json, math, sys
from pathlib import Path
A = sys.argv[sys.argv.index("--") + 1:]; sys.argv = sys.argv[:sys.argv.index("--") + 1] + ["t"]; sys.path.insert(0, str(Path(__file__).parent))
import bpy
import numpy as np
from mathutils import Vector
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
import city_towers8 as T, city_scans
from city_build import D
J = json.loads((D / "towers8.json").read_text()); J["moniuszki"] = T.moniuszki(); names = A[1].split("+") if len(A) > 1 else list(J); T.build("+".join(names)); city_scans.skyglass()
sc = bpy.context.scene; sc.render.engine = "BLENDER_EEVEE"; sc.render.resolution_x, sc.render.resolution_y = 460, 400; sc.eevee.taa_render_samples = 12; sc.view_settings.view_transform = "AgX"; sc.view_settings.exposure = .3
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.50, .62, .80, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .9
l = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); l.data.energy = 4.; l.rotation_euler = (math.radians(48), 0, math.radians(-35)); sc.collection.objects.link(l); c = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); c.data.lens = 50; c.data.clip_end = 3000; sc.collection.objects.link(c); sc.camera = c
m = bpy.data.materials.new("g"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (.20, .20, .19, 1)
for k in names:
    q = J[k]; P = np.vstack([np.array(p[0]) for p in q["levels"][0]["polys"]]); a, b = P.min(0), P.max(0); mid = (a + b) / 2; top = max(q["levels"][-1]["z"], 59 if k == "tarasy" else 0); r = max(np.hypot(*(b - a)) * .62, top * .72); me = bpy.data.meshes.new("g"); me.from_pydata([(mid[0] + i * 400, mid[1] + j * 400, q["ground"]) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [], [(0, 1, 2, 3)]); me.materials.append(m); o = bpy.data.objects.new("g", me); sc.collection.objects.link(o)
    for t, d in (("a", (-.62, -.78, .62)), ("b", (.70, .55, .50))):
        d = Vector(d).normalized(); at = Vector((*mid, q["ground"] + top * .45)); c.location = at + d * r * 3.1; c.rotation_euler = d.to_track_quat("Z", "Y").to_euler(); sc.render.filepath = f"{A[0]}/{k}_{t}.png"; bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(o)
print("TRY ok", len(names))
