r"""UE editor Python: build /Game/WarsawModel from /Game/WarsawMain (left untouched) with the imported city on
Google Photorealistic 3D Tiles. Georeference origin = the city's local origin, so every chunk actor sits at
(0,0,0); yaw turns grid north to true north; Google tiles are hidden inside the modelled ground hull and the
Cesium OSM Buildings tileset is removed. Reads output/ue/ue_job.json (glb, dest, georef, rotation, scale).
Log -> output/logs/ue_setup_out.txt
Run in the full editor (commandlets crash on actor edits):
  UnrealEditor.exe PROJECT -ExecCmds="py D:/QGIS/flight_animation/scripts/ue_setup_level.py"
"""
import json
import unreal

ROOT = "D:/QGIS/flight_animation/"
job = json.load(open(ROOT+"output/ue/ue_job.json"))
geo = json.load(open(job["georef"]))
OUT = open(ROOT+"output/logs/ue_setup_out.txt", "w")
log = lambda *a: (OUT.write(" ".join(str(x) for x in a)+"\n"), OUT.flush())

LEVEL = "/Game/WarsawModel"
if unreal.EditorAssetLibrary.does_asset_exist(LEVEL):
    world = unreal.EditorLoadingAndSavingUtils.load_map(LEVEL)
else:                                             # "save as" copy; duplicating then loading leaks the world
    world = unreal.EditorLoadingAndSavingUtils.load_map("/Game/WarsawMain")
    unreal.EditorLoadingAndSavingUtils.save_map(world, LEVEL)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
actors = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Actor)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

for a in actors:
    if a.get_actor_label().startswith("City |") or a.get_class().get_name() == "CesiumCartographicPolygon":
        eas.destroy_actor(a)                      # rerunnable
geo_ref = next(a for a in actors if a.get_class().get_name() == "CesiumGeoreference")
try:
    geo_ref.set_origin_longitude_latitude_height(unreal.Vector(geo["origin_lon"], geo["origin_lat"], geo["origin_h_ellipsoid"]))
except AttributeError:
    geo_ref.set_editor_property("origin_latitude", geo["origin_lat"])
    geo_ref.set_editor_property("origin_longitude", geo["origin_lon"])
    geo_ref.set_editor_property("origin_height", geo["origin_h_ellipsoid"])
log("georef origin", geo_ref.get_editor_property("origin_latitude"), geo_ref.get_editor_property("origin_longitude"), geo_ref.get_editor_property("origin_height"))
tilesets = [a for a in actors if a.get_class().get_name() == "Cesium3DTileset"]
google = next(a for a in tilesets if a.get_editor_property("ion_asset_id") == 2275207)
for t in tilesets:
    if t is not google and t.get_editor_property("ion_asset_id") == 96188:
        eas.destroy_actor(t)
        log("removed Cesium OSM Buildings")

rot = unreal.Rotator(*job["rotation"])          # roll, pitch, yaw order of unreal.Rotator(roll, pitch, yaw)
scale = unreal.Vector(*job["scale"])
reg = unreal.AssetRegistryHelpers.get_asset_registry()
n = 0
for ad in reg.get_assets_by_path(job["dest"], recursive=True):
    if str(ad.asset_class_path.asset_name) != "StaticMesh":
        continue
    mesh = unreal.load_asset(str(ad.package_name))
    a = eas.spawn_actor_from_object(mesh, unreal.Vector(0, 0, 0), rot)
    a.set_actor_scale3d(scale)
    a.set_actor_label(f"City | {ad.asset_name}")
    a.set_folder_path("City")
    n += 1
log("city actors", n, "rotation", job["rotation"], "scale", job["scale"])

# Clip polygon: hull in local grid metres -> lon/lat via the grid rotation and scale (small-area approximation).
import math
g, s = math.radians(geo["grid_north_azimuth_deg"]), geo["grid_scale"]
lat0, lon0 = geo["origin_lat"], geo["origin_lon"]
pts = []
for x, y in geo["clip_hull_local"]:
    e, nn = s*(x*math.cos(g)+y*math.sin(g)), s*(-x*math.sin(g)+y*math.cos(g))
    lat = lat0+nn/111257.0
    lon = lon0+e/(111257.0*math.cos(math.radians(lat0)))*1.00168   # WGS84 prime-vertical vs meridian radius at 52 deg
    pts.append(unreal.Vector(lon, lat, geo["origin_h_ellipsoid"]))
if job.get("clip_reverse"):
    pts = pts[::-1]
poly = eas.spawn_actor_from_class(unreal.CesiumCartographicPolygon, unreal.Vector(0, 0, 0))
poly.set_actor_label("City clip polygon")
try:
    poly.set_polygon_points(unreal.CesiumCoordinateReferenceSystem.LONGITUDE_LATITUDE_HEIGHT, pts)
except Exception as ex:
    log("set_polygon_points failed", ex, unreal.CesiumCartographicPolygon.set_polygon_points.__doc__)
    raise
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
overlays = [c for c in google.get_components_by_class(unreal.CesiumPolygonRasterOverlay)]
if not overlays:
    root = sds.k2_gather_subobject_data_for_instance(google)[0]
    handle, fail = sds.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.CesiumPolygonRasterOverlay))
    log("added overlay", fail)
    overlays = [c for c in google.get_components_by_class(unreal.CesiumPolygonRasterOverlay)]
ov = overlays[0]
ov.set_editor_property("polygons", [poly] if job.get("clip", True) else [])
ov.set_editor_property("exclude_selected_tiles", job.get("exclude_selected_tiles", False))
google.refresh_tileset()
log("clip polygon", len(pts), "points; overlay", ov.get_name())
unreal.EditorLoadingAndSavingUtils.save_map(world, LEVEL)
log("saved", LEVEL, "city actors in world", sum(1 for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor)))
OUT.close()
if job.get("quit", True):
    unreal.SystemLibrary.quit_editor()
