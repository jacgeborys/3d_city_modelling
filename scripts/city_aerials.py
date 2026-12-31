"""Aerial stills of the whole city in daylight, one Blender run for all views (Blender 5.2).

  blender -b output/Warsaw_city_v6.blend --python-exit-code 1 --python scripts/city_aerials.py -- TAG [--shots palace,rondo] [--size 1600] [--samples 24] [--cars] [--real2] [--fog .45] [--ao 0] [--aodist 12]
Applies the vector ground, Palace top and realism pass in memory. No vehicles unless --cars. Output output/renders/TAG_SHOT.png
"""
import sys, time
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parent))
import city_flyover as F
import city_ground_mat, city_palace_top, city_real, city_special, city_cull
C, sc, opt = F.C, F.sc, F.opt
import city_master50
MASTER50 = '--master50' in C.argv
if sc.get('master50'):
    city_master50.strip_runtime()
SHOTS = {  # position, aim, lens
    "north": ((300, 3600, 330), (250, 300, 50), 40), "east": ((3400, -300, 300), (400, 0, 40), 38), "south": ((500, -3300, 330), (150, 0, 50), 38), "west": ((-3400, 200, 330), (0, 0, 50), 38),      # skyline from four sides, for checking shapes
    "blue": ((560, 980, 105), (255, 1240, 38), 28), "scarp": ((1800, 1150, 105), (1080, 1230, -18), 28), "quay": ((1790, 1330, 45), (1330, 1690, -28), 26), "powisle": ((2650, -1250, 190), (1500, -1150, -10), 30),
    "grzybowska": ((-700, -150, 190), (-250, 250, 20), 28), "b2": ((720, 900, 170), (250, 480, 15), 28), "b3": ((-1250, -350, 170), (-780, 0, 25), 28), "b4": ((1600, -700, 150), (1250, -150, 10), 28), "b5": ((600, 1500, 170), (1000, 1050, 5), 28), "b6": ((0, -1150, 170), (-350, -600, 25), 28),      # facades, batch 1
    "pancer": ((1330, 1555, 45), (1215, 1588, -22), 30), "pancer2": ((1215, 1690, 50), (1195, 1580, -22), 30), "muzeum": ((2060, -60, 45), (1950, 40, -14), 28), "muzeum2": ((1845, 90, 50), (1960, 45, -15), 28), "muzeum3": ((2330, 60, 50), (2200, 130, -18), 28),
    "ponia2": ((2800, 235, 4), (2690, 340, -16), 34), "swieto2": ((2575, 1035, 14), (2475, 1130, 0), 24), "gates": ((2300, 85, 0), (2235, 150, -16), 26), "laz2": ((3500, -860, -16), (3410, -800, -22), 28), "siekier": ((6250, -1750, 60), (6430, -2000, -5), 30), "gdanski": ((880, 2950, 25), (760, 3140, -22), 30), "grota": ((-250, 5800, 45), (-400, 5980, -22), 30), "srednic": ((2840, 700, 15), (2680, 760, -20), 30),
    "slaskow": ((1470, 1650, 60), (1335, 1668, -21), 34), "slaskow2": ((1290, 1545, 62), (1320, 1662, -21), 34), "generation": ((-760, -330, 95), (-872, -243, 58), 30), "mennica": ((-250, -230, 105), (-345, -28, 62), 28), "swieto": ((2620, 760, 32), (2440, 1050, 0), 28), "slasko": ((1620, 1500, 22), (1370, 1690, -24), 28), "wzbank": ((1420, 1590, 25), (1290, 1690, -20), 28), "ponia": ((2960, 40, 12), (2760, 330, -18), 28), "poniatow": ((2560, 60, 25), (2700, 300, -20), 28), "lazlow": ((3420, -1010, 6), (3540, -740, -18), 28), "br1": ((2150, -30, 60), (2330, 185, -14), 28), "br2": ((2330, -1420, 60), (2490, -1218, -18), 28), "lazienkowski": ((3130, -1010, 110), (3330, -780, -20), 28), "br4": ((-440, 2690, 70), (-262, 2855, -7), 28), "br5": ((1330, 3260, 90), (1530, 3465, -24), 28), "interchange": ((3640, -860, 140), (3860, -590, -20), 28),      # Mennica, bridges
    "p1": ((70, 395, 78), (215, 520, 20), 28), "p2": ((-245, 110, 95), (-103, 250, 36), 28), "p3": ((-1095, -65, 100), (-958, 77, 42), 28), "p4": ((-1130, -640, 150), (-910, -480, 55), 28), "p5": ((-490, -190, 140), (-341, -25, 62), 28), "p6": ((120, -450, 95), (242, -301, 28), 28), "p7": ((630, -750, 100), (761, -604, 38), 28), "p8": ((-940, 50, 90), (-809, 191, 26), 28),      # facade pilot
    "dmowski": ((870.5, -221.5, 1.75), (965, -262, 7.5), 22), "dmowski40": ((926, -446, 42), (957, -310, -2), 24),      # street-level test, city_street.py
    "onz": ((64, -14, 1.75), (22, 80, 17), 21), "onz40": ((-82, -60, 46), (45, 45, 4), 24), "atrium": ((-222, -8, 72), (-132, 74, 26), 28), "skysawa": ((22, -8, 78), (108, 92, 28), 28),      # Rondo ONZ from the street and its two office blocks
    "rozdroze": ((2120, -1690, 120), (1850, -1440, 0), 28), "trasa": ((1540, -1520, 75), (1900, -1455, -4), 28),
    "centralny": ((820, -190, 75), (690, -30, 2), 26), "bankowy": ((330, 985, 62), (190, 1105, 2), 26), "ilmet": ((-105, 30, 62), (-18, -88, 26), 28), "gus": ((560, -2010, 105), (690, -1790, 10), 30), "northgate": ((-150, 2235, 72), (-56, 2408, 28), 28), "tradetower": ((-1235, 75, 105), (-1066, 228, 84), 26), "tradetower2": ((-890, 95, 120), (-1062, 236, 100), 26), "central": ((590, 150, 58), (636, 280, 40), 26), "arkady": ((1335, 1712, 34), (1165, 1738, -18), 30), "krasinski": ((365, 1425, 85), (262, 1535, 16), 28), 
    "palace": ((1080, -760, 330), (540, -90, 40), 30), "defilad": ((1030, -430, 260), (610, -90, 55), 25), "rondo": ((190, -230, 210), (10, 0, 0), 28), "saski": ((1000, 330, 250), (720, 900, 0), 30),
    "centre": ((2100, -1500, 620), (450, 0, 0), 32), "oldtown": ((2150, 2500, 280), (900, 1450, -60), 35), "river": ((4350, 1250, 470), (1000, 170, -40), 34), "trinity": ((985, 545, 95), (893, 642, 20), 40), "msn": ((655, -95, 60), (740, 25, 6), 32), "muranow": ((520, 1250, 240), (100, 1750, 0), 30), "stadium": ((2960, 420, 135), (3215, 800, -8), 32), "castle": ((880, 1520, 85), (1010, 1735, 2), 28), "bridge": ((1470, 2010, 60), (1330, 1680, -22), 30), "tunnel": ((1135, 1575, 12), (1030, 1545, -14), 28), "tunnelwest": ((765, 1490, 14), (870, 1522, -11), 28), "overview": ((1800, 2350, 215), (800, 1350, 54), 42), "tower": ((982, 1606, 34), (1058, 1672, 9), 28), "anna": ((1004, 1440, 50), (1046, 1530, 0), 24), "mermaid": ((950, 1842, 34), (888, 1908, -3), 24), "market": ((1010, 1960, 95), (915, 1800, -4), 28), "down": ((620, -420, 700), (620, -400, 0), 32)}
DAY = (0., 43., 148., 7.6, (1, .95, .89), .30, (.46, .58, .76), ((.46, .58, .76), (.34, .50, .78), (.17, .34, .70), (.07, .17, .45)), (1.05, 1.05, 1.08), .05)

if opt("--light", "") == "morning": DAY = (0., 27., 112., 7.2, (1, .86, .70), .30, (.56, .62, .72), ((.62, .65, .70), (.38, .52, .76), (.18, .34, .68), (.07, .17, .44)), (1.08, 1.03, .98), .22)      # low warm sun from the south-east: lights the river side of the city, .45)) > 1: DAY = (*DAY[:3], 8.4, *DAY[4:6], (.60, .67, .76), ((.60, .67, .76), (.42, .55, .77), *DAY[7][2:]), *DAY[8:])      # misty day: paler, greyer air

import city_roofs48
SHOTS.update(city_roofs48.SHOTS)
for i_ in range(1, 9):      # --eye1 x,y,z,ax,ay,az,lens: a free camera, --shots eye1
    if opt(f"--eye{i_}", ""): q_ = [float(v) for v in opt(f"--eye{i_}", "").split(",")]; SHOTS[f"eye{i_}"] = (tuple(q_[:3]), tuple(q_[3:6]), q_[6])
if opt("--sun", ""):                                                             # --sun height,direction in degrees (from north), or auto: a warm sun over the shoulder of the camera, 60 degrees off its axis, within the part of the sky the sun reaches
    if opt("--sun", "") == "auto": import math; p_, a_ = SHOTS[opt("--shots", "").split(",")[0]][:2]; b_ = math.degrees(math.atan2(p_[0] - a_[0], p_[1] - a_[1])) % 360; q_ = [33., min([min(max((b_ + s_) % 360, 112.), 248.) for s_ in (60, -60)], key=lambda v: abs(abs((v - b_ + 180) % 360 - 180) - 60))]; print("SUN", [round(v) for v in q_], "camera looks from", round(b_))
    else: q_ = [float(v) for v in opt("--sun", "").split(",")]
    DAY = (DAY[0], q_[0], q_[1], 10.6, (1, .87, .73), .30, (.50, .59, .73), ((.52, .60, .73), *DAY[7][1:]), (1.07, 1.04, 1.02), DAY[9])
BAKE = opt("--bake", "")      # save the scene cut down to what the --shots cameras see, for quick tries with city_street_try.py
t0 = time.time(); REAL2 = "--real2" in C.argv      # full crowns, scanned surfaces, photographed sky, traffic
if REAL2: import city_scans, city_oldtown, city_market, city_colours; city_scans.use(city_ground_mat); sc.get("ready") or city_colours.apply()
READY = bool(sc.get("ready")); PREPARE = opt("--prepare", "")      # --prepare FILE: save the whole prepared city; a session on that file only adds trees and traffic
cars = None
if not READY:
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]: bpy.data.objects.remove(o)
    F.swap("City | ground", city_ground_mat.ground())
    if REAL2: import city_wz; city_wz.ground(); import city_shape, city_towers2, city_towers3, city_fix; city_shape.seat(); city_shape.bridges(); bpy.data.objects["City | lamps"].hide_render = True      # night markers, seen as floating dots by day
    city_ground_mat.marks(); city_ground_mat.thin_trees(); F.swap("City | water", F.river()); F.swap("City | concrete", F.deck())
    bpy.data.objects.remove(bpy.data.objects["City | beyond"])      # its far edge drew a line on the horizon; the hazy sky below the horizon does the same job
    P = bpy.data.objects["Warsaw | Palace of Culture v2"]; city_palace_top.build(P); F.relight(P); REAL2 and (city_oldtown.clear(), city_market.clear(), city_towers2.clear(), city_towers3.clear()); city_special.apply(); REAL2 and ("--nofix" in C.argv or city_fix.apply(), city_shape.seat_walls(), city_towers2.build(), city_towers3.build(), "--nozones" in C.argv or __import__("city_zones").apply(), __import__("city_towers4").build(), __import__("city_towers5").build(), __import__("city_karowa").build(), __import__("city_towers6").build(), __import__("city_towers7").build(), __import__("city_towers8").build(), __import__("city_mennica").build(), __import__("city_podiums").build(), __import__("city_squares").build()); city_real.apply(); REAL2 and city_scans.glass(); print("AIR materials", round(time.time() - t0), flush=True)
    cars = F.vehicles() if "--cars" in C.argv else None
    if not cars: bpy.data.objects.remove(bpy.data.objects["City | cars"])
one = opt("--shots", "").split(","); FILM = opt("--film", "")
if FILM: import city_film; city_film.AT = [int(i) for i in opt("--at", "").split(",") if i]; ROUTE = city_film.samples(FILM); SHOTS[FILM] = (*ROUTE[0], city_film.LENS); one = [FILM]
if REAL2:
    import city_trees, city_cars, city_stadium
    assert one[0] or PREPARE, "--real2 needs --shots: details follow the camera"
    import city_street
    if READY and opt("--try", ""): [__import__(m).build() for m in opt("--try", "").split(",")]      # new buildings on top of a prepared city
    if not READY: city_stadium.build(city_stadium.terrain()); city_oldtown.build(); city_market.build(); city_wz.build()
    if not (FILM or BAKE or PREPARE or opt("--try", "") or "--base47" in C.argv):
        city_roofs48.build([SHOTS[k] for k in one if k])
    STREETS = [] if BAKE or FILM or "--nostreet" in C.argv else [city_street.Place(q) for q in city_street.names()] if READY else city_street.build_all([v[0] for v in SHOTS.values() if v[0][2] < 90])
    if "--noskyglass" not in C.argv: city_scans.skyglass()
    if PREPARE: sc["ready"] = 1; bpy.data.orphans_purge(do_recursive=True); bpy.ops.wm.save_as_mainfile(filepath=PREPARE, copy=True, compress=False, relative_remap=False); print("AIR prepared", round(time.time() - t0), flush=True); sys.exit(0)
    eye = [p for p, _ in ROUTE] if FILM else [SHOTS[k][0] for k in one] if BAKE else SHOTS[one[0]][0]; plain = set(bpy.data.objects)
    if len(one) == 1 or BAKE: city_trees.build(eye); fleets = city_cars.still(eye, film=bool(FILM)); STREETS and city_street.dress_all(STREETS)
if "--dumpwalls" in C.argv: import city_zones; city_zones.dump()
if "--shapecheck" in C.argv: import city_shape_check; city_shape_check.cast(); sys.exit(0)
w, sun = F.world(); ao = float(opt("--ao", 0)); comp = F.compositor(ao); sc.view_layers[0].eevee.ambient_occlusion_distance = float(opt("--aodist", 12))
if REAL2: city_scans.sky(w, DAY[6], DAY[2])
if not MASTER50 and (len(one) == 1 or BAKE) and one[0]: city_cull.view(*SHOTS[one[0]], path=ROUTE if FILM else [SHOTS[k][:2] for k in one] if BAKE else None)                      # a single view: leave out what it cannot see
bpy.data.orphans_purge(do_recursive=True); F.KEYS.clear(); F.KEYS.update({0.: DAY, 1.: DAY})
bpy.context.preferences.system.gl_texture_limit = "CLAMP_8192"; r = sc.render; r.engine = "BLENDER_EEVEE"; r.use_motion_blur = False; r.image_settings.file_format = "PNG"; r.resolution_percentage = 100; r.resolution_x = int(opt("--size", 1600)); r.resolution_y = r.resolution_x * 9 // 16
sc.view_settings.view_transform = "Khronos PBR Neutral"; sc.view_settings.look = "None"; e = sc.eevee; e.taa_render_samples = int(opt("--samples", 24)); e.use_raytracing = True; e.ray_tracing_options.resolution_scale = "2"; e.shadow_pool_size = opt("--shadows", "256"); e.shadow_resolution_scale = .8; e.use_shadows = True
cam = bpy.data.objects.new("Air camera", bpy.data.cameras.new("Air camera")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_start, cam.data.clip_end = 20, 400000; cam.data.sensor_width = 36
if "--probe" in C.argv:                                                         # what throws shadows on Marszalkowska
    dg = bpy.context.evaluated_depsgraph_get(); import math, collections; a, q = math.radians(148), math.radians(43); d = Vector((math.sin(a) * math.cos(q), math.cos(a) * math.cos(q), math.sin(q))); n = collections.Counter()
    for i in range(-14, 15, 2):
        for j in range(-260, 0, 5):
            h = sc.ray_cast(dg, Vector((820 + i - (j + 30) * .39, j, 6)), d); 
            if h[0]: n[h[4].name, round(h[1].x, -1), round(h[1].y, -1), round(h[1].z, -1)] += 1
    print("AIR probe", n.most_common(25), flush=True)
if FILM:
    def light(t, p):
        F.light(0., t, w, sun, comp, p)
        for q in ("thin", "ground"): comp.nodes[q].outputs[0].default_value *= float(opt("--fog", .45))
    print("AIR ready", round(time.time() - t0), flush=True); city_film.render(FILM, C.TAG, cam, fleets, light, tuple(map(int, opt("--frames", "1:288").split(":"))), int(opt("--step", 1)), C.ROOT); sys.exit(0)
if BAKE:
    F.light(0., 3., w, sun, comp, SHOTS[one[0]][0]); sc["shots"] = {k: [*SHOTS[k][0], *SHOTS[k][1], SHOTS[k][2]] for k in one}
    for q in ("thin", "ground"): comp.nodes[q].outputs[0].default_value *= float(opt("--fog", .45))
    bpy.data.orphans_purge(do_recursive=True); bpy.ops.wm.save_as_mainfile(filepath=BAKE, copy=True, compress=False, relative_remap=False); print("AIR baked", round(time.time() - t0), flush=True); sys.exit(0)
out = C.ROOT / "output/renders"; out.mkdir(parents=True, exist_ok=True); print("AIR ready", round(time.time() - t0), flush=True)
for k in opt("--shots", ",".join(SHOTS)).split(","):
    if REAL2 and len(one) > 1: kept = []; plain = plain if k != one[0] else {o for o in bpy.data.objects if not o.name.startswith("City | trees")}; city_trees.build(SHOTS[k][0]); city_cars.still(SHOTS[k][0], film=False); STREETS and city_street.dress_all(STREETS); city_cull.view(*SHOTS[k], keep=kept); bpy.data.orphans_purge(do_recursive=True)      # several cameras in one session
    s = time.time(); p, a, lens = SHOTS[k]; cam.location = p; cam.data.clip_start = 20 if p[2] > 60 else .3; cam.rotation_euler = (Vector(a) - Vector(p)).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = lens; sc.frame_set(1); F.light(0., 3., w, sun, comp, p)
    if cars: F.pose(cars, 3.)
    for q in ("thin", "ground"): comp.nodes[q].outputs[0].default_value *= float(opt("--fog", .45))
    if MASTER50:
        city_master50.save(plain)
        sys.exit(0)
    if opt("--still-scene", ""):
        assert len(one) == 1
        bpy.ops.wm.save_as_mainfile(filepath=opt("--still-scene", ""), copy=True,
                                    compress=False, relative_remap=False)
        sys.exit(0)
    part = out / f"{C.TAG}_{k}.part.png"; r.filepath = str(part); bpy.ops.render.render(write_still=True); part.replace(out / f"{C.TAG}_{k}.png"); print("AIR", k, round(time.time() - s), "s", flush=True)
    if REAL2 and len(one) > 1: city_cull.back(kept); [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o not in plain]; bpy.data.orphans_purge(do_recursive=True)
