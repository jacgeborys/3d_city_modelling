r"""UE editor Python probe: actors, georeference and tilesets of a level; quits the editor afterwards.
  UnrealEditor.exe PROJECT -ExecCmds="py D:/QGIS/flight_animation/scripts/ue_probe.py"   (level from env UE_LEVEL)
"""
import collections
import os
import unreal
OUT = open(r"D:/QGIS/flight_animation/output/logs/ue_probe_out.txt", "w")
log = lambda *a: (OUT.write(" ".join(str(x) for x in a)+"\n"), OUT.flush())
world = unreal.EditorLoadingAndSavingUtils.load_map(os.environ.get("UE_LEVEL", "/Game/WarsawModel"))
acts = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Actor)
log("classes", dict(collections.Counter(a.get_class().get_name() for a in acts)))
for a in acts:
    n = a.get_class().get_name()
    if n == "CesiumGeoreference":
        log("georef", a.get_editor_property("origin_latitude"), a.get_editor_property("origin_longitude"), a.get_editor_property("origin_height"),
            a.get_editor_property("origin_placement"))
    if n == "Cesium3DTileset":
        log("tileset", a.get_editor_property("ion_asset_id"), [c.get_name() for c in a.get_components_by_class(unreal.CesiumRasterOverlay)])
    if a.get_actor_label().startswith("City |"):
        log("city actor", a.get_actor_label(), a.get_actor_location(), a.get_actor_rotation())
        break
OUT.close()
unreal.SystemLibrary.quit_editor()
