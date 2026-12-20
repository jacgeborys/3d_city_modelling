r"""UE editor Python (UnrealEditor-Cmd -run=pythonscript): import the exported city .glb into /Game/Warsaw/City
and log each static mesh's bounds, so the axis mapping can be checked before placement.
  UnrealEditor-Cmd.exe D:/Unreal/warsaw_model/warsaw_model.uproject -run=pythonscript -script="scripts/ue_import_city.py"
Reads output/ue/ue_job.json: {"glb": path, "dest": "/Game/Warsaw/City"}. Log -> output/logs/ue_import_out.txt
"""
import json
import unreal

ROOT = "D:/QGIS/flight_animation/"
job = json.load(open(ROOT+"output/ue/ue_job.json"))
OUT = open(ROOT+"output/logs/ue_import_out.txt", "w")
log = lambda *a: (OUT.write(" ".join(str(x) for x in a)+"\n"), OUT.flush())

task = unreal.AssetImportTask()
task.set_editor_property("filename", job.get("glb") or "")
task.set_editor_property("destination_path", job["dest"])
task.set_editor_property("automated", True)
task.set_editor_property("replace_existing", True)
task.set_editor_property("save", True)
if job.get("glb"):        # without "glb" only the bounds are logged
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
log("imported objects", len(task.get_editor_property("imported_object_paths") or []))
reg = unreal.AssetRegistryHelpers.get_asset_registry()
n = 0
for ad in reg.get_assets_by_path(job["dest"], recursive=True):
    if str(ad.asset_class_path.asset_name) != "StaticMesh":
        continue
    m = unreal.load_asset(str(ad.package_name))
    b = m.get_bounding_box()
    n += 1
    log("MESH", ad.asset_name, "min", [round(v) for v in (b.min.x, b.min.y, b.min.z)], "max", [round(v) for v in (b.max.x, b.max.y, b.max.z)])
log("static meshes", n)
OUT.close()
