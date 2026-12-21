r"""UE full-editor Python: render stills of /Game/WarsawModel from the Blender manifest's still cameras.
For each view the editor viewport moves to the camera so Cesium streams the Google tiles for it; once the
tileset reports 100 % (or after a time limit) a 1920x1080 SceneCapture2D is exported as linear HDR (the LDR path came out double-gamma and tinted);
scripts/ue_tonemap.py turns it into the PNG with a chosen exposure.
  UnrealEditor.exe PROJECT -ExecCmds="py D:/QGIS/flight_animation/scripts/ue_render_stills.py"
Reads output/ue/ue_render_job.json: {"manifest": path, "views": [...], "tag": "UE_x", "rotation_yaw": deg,
"scale": s}. Writes output/renders/TAG_VIEW.png. Log -> output/logs/ue_render_out.txt
"""
import json
import math
import os
import unreal

ROOT = "D:/QGIS/flight_animation/"
job = json.load(open(ROOT+"output/ue/ue_render_job.json"))
man = json.load(open(job["manifest"]))
OUT = open(ROOT+"output/logs/ue_render_out.txt", "w")
log = lambda *a: (OUT.write(" ".join(str(x) for x in a)+"\n"), OUT.flush())
YAW, S = math.radians(job["rotation_yaw"]), job["scale"]


def ue(p):
    """Local grid metres (x east, y north, z up) -> Unreal cm in the georeferenced frame (x east, y south)."""
    x, y = p[0]*S*100, -p[1]*S*100
    return unreal.Vector(x*math.cos(YAW)-y*math.sin(YAW), x*math.sin(YAW)+y*math.cos(YAW), p[2]*100)


try:                                              # keep ticking when the window is behind
    unreal.SystemLibrary.execute_console_command(None, "t.IdleWhenNotForeground 0")
    unreal.get_default_object(unreal.load_class(None, "/Script/UnrealEd.EditorPerformanceSettings")).set_editor_property(
        "throttle_cpu_when_not_foreground", False)
except Exception as ex:
    print("throttle setting not changed:", ex)
world = unreal.EditorLoadingAndSavingUtils.load_map("/Game/WarsawModel")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
google = next(a for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Actor)
              if a.get_class().get_name() == "Cesium3DTileset" and a.get_editor_property("ion_asset_id") == 2275207)
queue = list(job["views"])
RT = unreal.RenderingLibrary.create_render_target2d(world, 1920, 1080, unreal.TextureRenderTargetFormat.RTF_RGBA16F)
state = dict(view=None, ticks=0, cam=None, shot=0)


def set_ev(cc, ev):
    """Manual exposure without the physical camera: the exposure compensation acts as EV100 (scene captures have
    no eye-adaptation history, so histogram limits had no effect)."""
    pp = cc.get_editor_property("post_process_settings")
    for k, v in (("override_auto_exposure_method", True), ("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL),
                 ("override_auto_exposure_apply_physical_camera_exposure", True), ("auto_exposure_apply_physical_camera_exposure", False),
                 ("override_auto_exposure_bias", True), ("auto_exposure_bias", ev)):
        pp.set_editor_property(k, v)
    cc.set_editor_property("post_process_settings", pp)


def start(view):
    """Scene capture at the manifest camera (synchronous, unlike high-res screenshots); the editor viewport is
    moved to the same pose so Cesium streams the tiles this view needs."""
    c = man["still_cameras"][view]
    aim = c["aim"]
    pos = [aim[i]+c["offset"][i] for i in range(3)]
    loc, tgt = ue(pos), ue(aim)
    rot = unreal.MathLibrary.find_look_at_rotation(loc, tgt)
    if c.get("top_down"):                         # straight down, north up (Unreal -Y is north)
        rot = unreal.Rotator(roll=0, pitch=-90, yaw=-90+job["rotation_yaw"])
    cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, loc, rot)
    cc = cap.get_editor_property("capture_component2d")
    cc.set_editor_property("fov_angle", math.degrees(2*math.atan(18.0/c["lens"])))
    cc.set_editor_property("texture_target", RT)
    cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_HDR)
    cc.set_editor_property("capture_every_frame", False)
    pp = cc.get_editor_property("post_process_settings")      # fixed exposure: no adaptation in a single capture
    set_ev(cc, job.get("ev100", [15.0])[0])
    cc.set_editor_property("post_process_blend_weight", 1.0)
    ues.set_level_viewport_camera_info(loc, rot)
    # The viewport streams nothing when the editor window is hidden or the screen is locked: register the
    # capture pose with Cesium's camera manager so the tileset loads for it regardless.
    state["ccam"] = None
    try:
        mgr = unreal.CesiumCameraManager.get_default_camera_manager(world)
        cam = unreal.CesiumCamera()
        cam.set_editor_property("viewport_size", unreal.Vector2D(1920, 1080))
        cam.set_editor_property("location", loc)
        cam.set_editor_property("rotation", rot)
        cam.set_editor_property("field_of_view_degrees", math.degrees(2*math.atan(18.0/c["lens"])))
        state["ccam"] = (mgr, mgr.add_camera(cam))
    except Exception as ex:
        log("cesium camera not added", repr(ex))
    state.update(view=view, ticks=0, cam=cap, shot=0)
    log("view", view, "camera", [round(v) for v in (loc.x, loc.y, loc.z)])


def progress():
    """Tileset load percentage where the plugin exposes it, else None (then only the tick limit applies)."""
    for get in (lambda: google.get_load_progress(), lambda: google.get_editor_property("load_progress")):
        try:
            return float(get())
        except Exception:
            pass
    return None


def tick(dt):
    try:
        step()
    except Exception as ex:
        log("tick error", repr(ex))
        state["view"] = None


def step():
    state["n"] = state.get("n", 0)+1
    if state["n"] <= 5 or state["n"] % 300 == 0:
        log("tick", state["n"], state["view"], state["ticks"], "queue", len(queue))
    if state["view"] is None:
        if not queue:
            unreal.unregister_slate_post_tick_callback(handle)
            log("done")
            OUT.close()
            if job.get("quit", True):
                unreal.SystemLibrary.quit_editor()
            return
        start(queue.pop(0))
        return
    state["ticks"] += 1
    prog = progress()
    if state["shot"] == 0 and ((prog is not None and prog >= 99.9 and state["ticks"] > job.get("min_ticks", 400)) or state["ticks"] > job.get("max_ticks", 1500)):
        state["shot"] = state["ticks"]
        cc = state["cam"].get_editor_property("capture_component2d")
        evs = job.get("ev100", [15.0])
        for ev in evs:
            set_ev(cc, ev)
            cc.capture_scene()
            name = f"{job['tag']}_{state['view']}" + (f"_ev{ev:g}" if len(evs) > 1 else "")
            unreal.RenderingLibrary.export_render_target(world, RT, ROOT+"output/renders", name+".hdr")
        log("shot", state["view"], "load", prog, "ticks", state["ticks"])
    elif state["shot"] and state["ticks"] > state["shot"]+90:
        eas.destroy_actor(state["cam"])
        if state.get("ccam"):
            state["ccam"][0].remove_camera(state["ccam"][1])
        state["view"] = None


handle = unreal.register_slate_post_tick_callback(tick)
log("registered tick callback")
