"""Aerial stills of the whole city in daylight, one Blender run for all views (Blender 5.2).

  blender -b output/Warsaw_city_v5.blend --python-exit-code 1 --python scripts/city_aerials.py -- TAG [--shots palace,rondo] [--size 1600] [--samples 24] [--cars]
Applies the vector ground, Palace top and realism pass in memory. No vehicles unless --cars. Output output/aerials/TAG/SHOT.png
"""
import sys, time
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parent))
import city_flyover as F
import city_ground_mat, city_palace_top, city_real
C, sc, opt = F.C, F.sc, F.opt
SHOTS = {  # position, aim, lens
    "palace": ((1080, -760, 330), (540, -90, 40), 30), "defilad": ((1030, -430, 260), (610, -90, 55), 25), "rondo": ((190, -230, 210), (10, 0, 0), 28), "saski": ((1000, 330, 250), (720, 900, 0), 30),
    "centre": ((2100, -1500, 620), (450, 0, 0), 32), "oldtown": ((2150, 2500, 280), (900, 1450, -60), 35), "river": ((4350, 1250, 470), (1000, 170, -40), 34), "muranow": ((520, 1250, 240), (100, 1750, 0), 30), "down": ((620, -420, 700), (620, -400, 0), 32)}
DAY = (0., 43., 148., 7.6, (1, .95, .89), .30, (.46, .58, .76), ((.46, .58, .76), (.34, .50, .78), (.17, .34, .70), (.07, .17, .45)), (1.05, 1.05, 1.08), .05)

t0 = time.time()
for o in [o for o in bpy.data.objects if o.type == "LIGHT"]: bpy.data.objects.remove(o)
F.swap("City | ground", city_ground_mat.ground()); city_ground_mat.marks(); city_ground_mat.thin_trees(); F.swap("City | water", F.river()); F.swap("City | concrete", F.deck())
m, put = F.material("Air | beyond"); x, y, _ = F.split(F.N(F.N.node("ShaderNodeNewGeometry").outputs["Position"])); q = F.ramp(F.N.m("SQRT", x * x + y * y), 25000., 80000.)
put(Base_Color=F.mix(q, (.10, .12, .07), (0., 0., 0.)), Roughness=1., Specular_IOR_Level=0., Emission_Color=(*DAY[6], 1), Emission_Strength=q * .77); F.swap("City | beyond", m)      # far edge melts into the haze, no line on the horizon
P = bpy.data.objects["Warsaw | Palace of Culture v2"]; city_palace_top.build(P); F.relight(P); city_real.apply(); print("AIR materials", round(time.time() - t0), flush=True)
cars = F.vehicles() if "--cars" in C.argv else None
if not cars: bpy.data.objects.remove(bpy.data.objects["City | cars"])
w, sun = F.world(); comp = F.compositor(); [setattr(n.inputs["Y"], "default_value", 0) for n in comp.nodes if n.type == "TRANSLATE"]; bpy.data.orphans_purge(do_recursive=True); F.KEYS.clear(); F.KEYS.update({0.: DAY, 1.: DAY})
r = sc.render; r.engine = "BLENDER_EEVEE"; r.use_motion_blur = False; r.image_settings.file_format = "PNG"; r.resolution_percentage = 100; r.resolution_x = int(opt("--size", 1600)); r.resolution_y = r.resolution_x * 9 // 16
sc.view_settings.view_transform = "Khronos PBR Neutral"; sc.view_settings.look = "None"; e = sc.eevee; e.taa_render_samples = int(opt("--samples", 24)); e.use_raytracing = True; e.ray_tracing_options.resolution_scale = "2"; e.shadow_pool_size = "512"; e.shadow_resolution_scale = .8; e.use_shadows = True
cam = bpy.data.objects.new("Air camera", bpy.data.cameras.new("Air camera")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_start, cam.data.clip_end = 20, 400000; cam.data.sensor_width = 36
if "--probe" in C.argv:                                                         # what throws shadows on Marszalkowska
    dg = bpy.context.evaluated_depsgraph_get(); import math, collections; a, q = math.radians(148), math.radians(43); d = Vector((math.sin(a) * math.cos(q), math.cos(a) * math.cos(q), math.sin(q))); n = collections.Counter()
    for i in range(-14, 15, 2):
        for j in range(-260, 0, 5):
            h = sc.ray_cast(dg, Vector((820 + i - (j + 30) * .39, j, 6)), d); 
            if h[0]: n[h[4].name, round(h[1].x, -1), round(h[1].y, -1), round(h[1].z, -1)] += 1
    print("AIR probe", n.most_common(25), flush=True)
out = C.ROOT / "output/aerials" / C.TAG; out.mkdir(parents=True, exist_ok=True); print("AIR ready", round(time.time() - t0), flush=True)
for k in opt("--shots", ",".join(SHOTS)).split(","):
    s = time.time(); p, a, lens = SHOTS[k]; cam.location = p; cam.rotation_euler = (Vector(a) - Vector(p)).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = lens; sc.frame_set(1); F.light(0., 3., w, sun, comp, p)
    if cars: F.pose(cars, 3.)
    for q in ("thin", "ground"): comp.nodes[q].outputs[0].default_value *= .45
    r.filepath = str(out / f"{k}.png"); bpy.ops.render.render(write_still=True); print("AIR", k, round(time.time() - s), "s", flush=True)
