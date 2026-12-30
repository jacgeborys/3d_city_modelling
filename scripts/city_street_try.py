"""Quick stills of a saved, cut-down scene (Blender): city_aerials.py --bake FILE writes it, this adds city_street.py and renders in under a minute.

  blender -b output/t_dmowski.blend --python-exit-code 1 --python scripts/city_street_try.py -- TAG PLACE [--shots dmowski] [--size 1200] [--samples 24] [--plain] [--trim 1500] [--eye x,y,z,ax,ay,az,lens]
Pictures go to output/renders/TAG_SHOT.png. --plain leaves the street as it was.
"""
import sys, time
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parent))
A = sys.argv[sys.argv.index("--") + 1:]; opt = lambda k, d=None: A[A.index(k) + 1] if k in A else d; sys.argv = [sys.argv[0], "--", *A]
import city_build as C, city_flyover as F
t0 = time.time(); sc = bpy.context.scene; S = {k: list(v) for k, v in sc["shots"].items()}
for k in S: S[k] = city = [float(q) for q in S[k]]
import re
src = (Path(__file__).parent / "city_aerials.py").read_text(encoding="utf8")
for k in list(S):                                                               # cameras as they stand in city_aerials.py now
    m = re.search(rf'"{k}": \(\(([^)]*)\), \(([^)]*)\), ([\d.]+)\)', src)
    if m: S[k] = [float(q) for q in f"{m[1]},{m[2]},{m[3]}".split(",")]
if opt("--eye"): S = {"eye": [float(q) for q in opt("--eye").split(",")]}
want = opt("--shots", ",".join(S)).split(",")
import numpy as np, city_street as R
if opt("--trim"):                                                               # once: throw away what lies further than this and shrink the big textures, then save
    near = float(opt("--trim")); c = np.mean([S[k][:2] for k in want], 0); far = lambda v: np.hypot(v[:, 0] - c[0], v[:, 1] - c[1]) > near; gone = 0; kept = []
    for o in list(bpy.data.objects):
        if o.type != "MESH" or "prototype" in o.name: continue
        if o.hide_render or not len(o.data.vertices): bpy.data.objects.remove(o); continue
        v = R.C_get(o.data.vertices, "co", 3)
        if o.name.startswith(("City |", "Ground |", "Real |", "Fly |")):
            if far(v).any() and o.name != "City | ground": gone += R.drop_faces(o, far) if len(o.data.polygons) else R.drop_points(o, far)
        else:
            b = np.array([o.matrix_world @ Vector(q) for q in o.bound_box])
            if far(b).all(): bpy.data.objects.remove(o); continue
        kept.append((len(o.data.polygons) or len(o.data.vertices), o.name))
    bpy.data.orphans_purge(do_recursive=True)
    for im in bpy.data.images:
        if im.size[0] > 4096 and "sky" not in im.name: im.scale(4096, int(4096 * im.size[1] / im.size[0])); im.pack()
    bpy.ops.wm.save_mainfile(compress=False); print("TRY trimmed", gone, "largest", sorted(kept, reverse=True)[:12], round(time.time() - t0), flush=True); sys.exit(0)
if "--plain" not in A: import city_towers4; R.dress(R.build(A[1], [S[k][:3] for k in want])); A[1] == "onz" and city_towers4.build()
cam = sc.camera; r = sc.render; r.resolution_x = int(opt("--size", 1200)); r.resolution_y = r.resolution_x * 9 // 16; sc.eevee.taa_render_samples = int(opt("--samples", 24)); print("TRY ready", round(time.time() - t0), flush=True)
for k in want:
    s = time.time(); q = S[k]; cam.location = q[:3]; cam.rotation_euler = (Vector(q[3:6]) - Vector(q[:3])).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = q[6]; cam.data.clip_start = 20 if q[2] > 60 else .3
    n = sc.compositing_node_group.nodes if getattr(sc, "compositing_node_group", None) else sc.node_tree.nodes
    for a, v in zip(("cx", "cy", "cz"), q): n[a].outputs[0].default_value = v
    r.filepath = str(C.ROOT / f"output/renders/{A[0]}_{k}.png"); bpy.ops.render.render(write_still=True); print("TRY", k, round(time.time() - s), "s", flush=True)
