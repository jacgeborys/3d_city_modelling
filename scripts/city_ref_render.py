"""Render the city from the cameras of real scenic photos, in similar light, for side-by-side checks (Blender 5.2).

  blender -b output/Warsaw_city_v5.blend --python scripts/city_ref_render.py -- ref_v5 --shots narutowicza,defilad [--plain] [--size 1280] [--samples 24]
--plain keeps the old materials (before city_real.py). Output output/match/TAG/SHOT.png
"""
import json, math, sys, time
from pathlib import Path
import bpy
from mathutils import Matrix
sys.path.insert(0, str(Path(__file__).resolve().parent))
import city_flyover as F
C, sc, opt = F.C, F.sc, F.opt
LIGHT = {  # as KEYS in city_flyover.py; second value: seconds on the clock
    "narutowicza": ((0., 43., 148., 7.6, (1, .95, .89), .30, (.46, .58, .76), ((.46, .58, .76), (.34, .50, .78), (.17, .34, .70), (.07, .17, .45)), (1.05, 1.05, 1.08), .05), 3., .45),
    "defilad": ((.10, 6., 130., .0, (1, .8, .7), 1.35, (.34, .30, .33), ((.34, .30, .33), (.44, .33, .36), (.36, .40, .46), (.24, .33, .42)), (.46, .36, .40), .12), 3., 1.)}


def main():
    t0 = time.time()
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]: bpy.data.objects.remove(o)
    for i in bpy.data.images:
        if i.name.startswith("core.jpg"): i.filepath = str(C.D / "core_clean.jpg"); i.reload()
    im = C.image; C.image = lambda n, colour=True: im("core_clean.jpg" if n == "core.jpg" else n, colour)
    import city_ground_mat as G; F.swap("City | ground", G.ground()); G.marks(); G.thin_trees(); F.swap("City | water", F.river()); F.swap("City | concrete", F.deck()); import city_palace_top; city_palace_top.build(bpy.data.objects["Warsaw | Palace of Culture v2"]); F.relight(bpy.data.objects["Warsaw | Palace of Culture v2"])
    if "--plain" not in C.argv:
        import city_real, city_special; city_special.apply(); city_real.apply()
    else: F.swap("City | facade", C.facade())
    cars = F.vehicles(); w, sun = F.world(); comp = F.compositor(); bpy.data.orphans_purge(do_recursive=True)
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = opt("--look", "AgX - High Contrast"); r = sc.render; r.engine = "BLENDER_EEVEE"; r.resolution_percentage = 100; r.use_motion_blur = False; r.image_settings.file_format = "PNG"
    e = sc.eevee; e.taa_render_samples = int(opt("--samples", 24)); e.use_raytracing = True; e.ray_tracing_options.resolution_scale = "2"; e.shadow_pool_size = "512"; e.shadow_resolution_scale = .8; e.use_shadows = True
    cam = bpy.data.objects.new("Ref camera", bpy.data.cameras.new("Ref camera")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_start, cam.data.clip_end = 5, 400000; cam.data.sensor_fit = "HORIZONTAL"
    J = json.loads((C.ROOT / "data/raw/ref_photos/cameras.json").read_text()); out = C.ROOT / "output/match" / C.TAG; out.mkdir(parents=True, exist_ok=True); print("REF ready", round(time.time() - t0), flush=True)
    for shot in opt("--shots", "narutowicza,defilad").split(","):
        shot, _, view = shot.partition("@"); s = time.time(); sc.view_settings.look = "None"; sc.view_settings.view_transform = "AgX" if view == "agx" else "Khronos PBR Neutral"; sc.view_settings.look = "None" if view != "agx" else opt("--look", "AgX - High Contrast"); c = J[shot]; R = Matrix(c["R"]); cam.matrix_world = Matrix.Translation(c["C"]) @ Matrix((R[0], -R[1], -R[2])).transposed().to_4x4(); W, H = c["size"]; n = int(opt("--size", 1280)); r.resolution_x, r.resolution_y = n, round(n * H / W); cam.data.lens = c["f"] / W * 36; cam.data.sensor_width = 36
        F.KEYS.clear(); key, t, clear = LIGHT[shot]; F.KEYS.update({0.: key, 1.: key}); sc.frame_set(1); F.light(0., t, w, sun, comp, c["C"]); F.pose(cars, t)
        for k in ("thin", "ground"): comp.nodes[k].outputs[0].default_value *= clear
        r.filepath = str(out / f"{shot}{view and chr(95) + view}.png"); bpy.ops.render.render(write_still=True); print("REF", shot, round(time.time() - s), "s", flush=True)


main()
