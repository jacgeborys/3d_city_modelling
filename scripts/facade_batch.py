"""Batch reviewed facades in a packed scene, using a local JSON manifest."""
import json
import math
from pathlib import Path
import re
import sys
import time
import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from facade_instances import Wall, palette_group

out = Path(__file__).resolve().parents[1]/"output"
config,tag,mode,*shots = sys.argv[sys.argv.index("--")+1:]
spec = json.loads(Path(config).read_text(encoding="utf-8"))
assert re.fullmatch(r"[a-zA-Z0-9_]+",tag) and mode in ("preview","final","verify")
assert set(shots)<=set(spec["views"])|{"control"}
scene = bpy.context.scene
target = out/(tag+".blend")
report = out/"diagnostics"/(tag+".json")
paths = {s:out/"renders"/(tag+"_"+s+".png") for s in shots}


def finish(name,rgb,rough,metal,trans=0):
    mat = bpy.data.materials.new(tag+" | "+name)
    mat.use_nodes = True
    mat.diffuse_color = (*rgb,1)
    shader = mat.node_tree.nodes["Principled BSDF"]
    for key,value in [("Base Color",(*rgb,1)),("Roughness",rough),("Metallic",metal),
                      ("Transmission Weight",trans),("IOR",1.51)]:
        shader.inputs[key].default_value = value
    return mat


def plan(b,f):
    """Validate a dedicated mesh against its survey edge before changing anything."""
    ob = scene.objects[f["panel"]]
    if ob.type!="MESH" or ob.data.users!=1 or ob.modifiers:
        raise ValueError("Expected a dedicated static backing mesh")
    start,end = map(Vector,f["edge"])
    direction = (end-start).normalized()
    length = (end-start).length
    points = [ob.matrix_world@v.co for v in ob.data.vertices]
    lo,hi = min(p.z for p in points),max(p.z for p in points)
    for p in points:
        delta = p.xy-start
        if abs(delta.cross(direction))>.002 or not -.002<=delta.dot(direction)<=length+.002:
            raise ValueError("Panel is off the registered baseline")
    area = sum(p.area for p in ob.data.polygons)
    if abs(area-length*(hi-lo))>.1 or (ob.matrix_world.to_scale()-Vector((1,1,1))).length>.0001:
        raise ValueError("Nonrectangular or scaled panel")
    wall = Wall(f["panel"]+" | glazing",start,end,lo,hi)
    bay,storey,z0 = b["bay"],b["storey"],b["level_origin"]
    n = round(length/bay)
    if n<2 or abs(length-n*bay)>.35*bay:
        raise ValueError("End cut needs review")
    trim = (length-n*bay)/2
    columns = [0]+[bay*i+trim for i in range(1,n)]+[length]
    first = math.ceil((lo+b["joint"]-z0)/storey)
    last = math.floor((hi-b["joint"]-z0)/storey)
    if last<=first:
        raise ValueError("No complete storey")
    levels = [z0+i*storey for i in range(first,last+1)]
    return ob,wall,columns,levels


def build():
    batch = bpy.data.collections.new(tag)
    scene.collection.children.link(batch)
    mats = [finish("clear",(.105,.16,.19),.078,.53,.36),
            finish("cool",(.096,.15,.184),.086,.55,.37),
            finish("light",(.115,.17,.196),.075,.52,.33),
            finish("silicone",(.009,.013,.017),.33,.12),
            finish("slab edge",(.16,.18,.19),.36,.18)]
    dark = finish("interior",(.012,.019,.027),.48,.08)
    group = palette_group(tag+" | unit parts",mats)
    data = dict(manifest=spec,faces={},skipped={})
    for b in spec["buildings"]:
        for f in b["faces"]:
            key = f["panel"]
            if key in data["faces"] or key in data["skipped"]:
                raise ValueError("Duplicate panel "+key)
            if not f.get("reviewed") or not b.get("evidence") or b["profile"]!="flush_glass":
                data["skipped"][key] = "Review geometry and evidence first"
                continue
            try:
                ob,wall,cols,levels = plan(b,f)
            except (KeyError,ValueError) as err:
                data["skipped"][key] = str(err)
                continue
            wall.flush_glass(cols,levels,[0,0,0,1,2],3,4,b["joint"],b["depth"],key)
            obj = wall.link(batch,group)
            obj["source"] = json.dumps(b["evidence"])
            obj["estimates"] = b["estimates"]
            ob.data.materials.clear()
            ob.data.materials.append(dark)
            ob["source"] = "Survey backing for "+obj.name
            ob["geometry"] = b["estimates"]
            count = (len(cols)-1)*(len(levels)-1)
            obj["panes"] = count
            data["faces"][key] = dict(object=obj.name,parts=len(wall.slots),panes=count,
                columns=cols,levels=levels,bounds=[wall.lo,wall.hi],depth=b["depth"])
    print("Batch skipped",data["skipped"],flush=True)
    if not data["faces"]:
        raise ValueError("No supported panels")
    return data


def verify(data):
    for label,count in data["manifest"].get("preserve",{}).items():
        assert scene.objects[label]["panes"]==count
    faces = data["faces"]
    group = scene.objects[next(iter(faces.values()))["object"]].modifiers[0].node_group
    dst = next(n for n in group.nodes if n.type=="GROUP_OUTPUT")
    src = dst.inputs[0].links[0].from_socket
    assert src.node.type=="INSTANCE_ON_POINTS"
    # Realize solely while checking each pane in world space, including on reload.
    realize = group.nodes.new("GeometryNodeRealizeInstances")
    group.links.new(src,realize.inputs[0])
    group.links.new(realize.outputs[0],dst.inputs[0])
    try:
        deps = bpy.context.evaluated_depsgraph_get()
        deps.update()
        for key,f in faces.items():
            ob = scene.objects[f["object"]]
            assert ob.modifiers[0].node_group==group
            me = ob.evaluated_get(deps).data
            assert len(me.polygons)==f["parts"]*6 and not ob.data.polygons
            for mesh in (me,scene.objects[key].data):
                for idx in {p.material_index for p in mesh.polygons}:
                    m = mesh.materials[idx]
                    assert m and not any(n.type=="TEX_IMAGE" for n in m.node_tree.nodes)
            normal = ob.matrix_world.to_3x3()@Vector((0,-1,0))
            count = 0
            for i,v in enumerate(ob.data.vertices):
                slot = ob.data.attributes["finish"].data[i].value
                assert me.materials[me.polygons[6*i].material_index].name==group["finishes"][slot]
                if slot>2:
                    continue
                face = ob.matrix_world@Vector((v.co.x,-f["depth"],v.co.z))
                ok,pos,_,_,owner,_ = scene.ray_cast(deps,face+normal*.2,-normal,distance=.25)
                assert ok and owner.name==ob.name and (pos-face).length<.001,(key,i,owner)
                count+=1
            assert count==f["panes"]==ob["panes"]
            print("Batch checked",key,len(f["columns"])-1,"x",len(f["levels"])-1,
                  count,"glass rays",f["parts"],"parts",flush=True)
    finally:
        group.nodes.remove(realize)
        group.links.new(src,dst.inputs[0])


def run():
    make,check = build,verify
    if spec.get("profile")=="profiles":
        import onz_profiles
        make = lambda: onz_profiles.build(scene,tag,spec,out,finish)
        check = lambda data: onz_profiles.verify(scene,data)
    elif spec.get("profile")=="district":
        import onz_district
        make = lambda: onz_district.build(scene,tag,spec,out)
        check = lambda data: onz_district.verify(scene,data)
    elif spec.get("profile")=="residential_slabs":
        import slab_facades
        make = lambda: slab_facades.build(scene,tag,spec,out,finish)
        check = lambda data: slab_facades.verify(scene,data)
    elif spec.get("profile")=="parking":
        import onz_parking
        make = lambda: onz_parking.build(scene,tag,spec)
        check = lambda data: onz_parking.verify(scene,data,out)
    elif spec.get("profile")=="roof_plant":
        import roof_plant
        make = lambda: roof_plant.build(scene,tag,spec,out,finish)
        check = lambda data: roof_plant.verify(scene,data,out)
    elif spec.get("profile")=="round_curtain":
        import rondo1_round
        make = lambda: rondo1_round.build(scene,tag,spec,out)
        check = lambda data: rondo1_round.verify(scene,data)
    elif spec.get("profile")=="tower_crowns":
        import onz_crowns
        make = lambda: onz_crowns.build(scene,tag,spec,out,finish)
        check = lambda data: onz_crowns.verify(scene,data)
    if mode=="verify":
        assert Path(bpy.data.filepath).resolve()==target
        check(json.loads(report.read_text()))
        return
    assert Path(bpy.data.filepath).resolve()==out/spec["base"] and shots
    for p in [report,target,*paths.values()]:
        if p.exists():
            raise FileExistsError(p)
    sun = scene.objects["Morning"]
    morning = sun.rotation_euler.copy()
    previous = scene.camera
    views = {}
    for label,v in spec["views"].items():
        if "camera" in v:
            views[label] = scene.objects[v["camera"]]
            continue
        cam = previous.copy()
        cam.data = previous.data.copy()
        scene.collection.objects.link(cam)
        cam.name = tag+" | "+label
        offset = Vector(v["offset"])
        cam.location = Vector(v["aim"])+offset
        cam.rotation_euler = (-offset).to_track_quat("-Z","Y").to_euler()
        cam.data.type = "PERSP"
        cam.data.lens = v["lens"]
        views[label] = cam
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"
    prefs.get_devices()
    for dev in prefs.devices:
        dev.use = dev.type=="CUDA"
    scene.cycles.device = "GPU" if any(dev.use for dev in prefs.devices) else "CPU"
    scene.cycles.samples = 8 if mode=="preview" else 48
    if mode=="final" and "tile_size" in spec:
        scene.cycles.use_auto_tile = True
        scene.cycles.tile_size = spec["tile_size"]
        scene.render.use_persistent_data = False
        scene.render.threads_mode = "FIXED"
        scene.render.threads = 3
        if "raw_samples" in spec:
            # Avoid the full-frame denoiser's extra working buffers.
            scene.cycles.use_denoising = False
            scene.cycles.samples = spec["raw_samples"]
    def render(label):
        view = "detail" if label=="control" else label
        v = spec["views"][view]
        scene.camera = views[view]
        sun.rotation_euler = (morning if "camera" in v else
            Vector(v.get("light",[-.87,.35,-.73])).to_track_quat("-Z","Y").to_euler())
        w,h = (640,960) if v.get("portrait") else (960,540)
        scale = 1 if mode=="preview" else 2
        scene.render.resolution_x,scene.render.resolution_y = w*scale,h*scale
        scene.render.filepath = str(paths[label])
        start = time.monotonic()
        bpy.ops.render.render(write_still=True)
        print("Batch saved",paths[label],round(time.monotonic()-start,1),"seconds",flush=True)
    if "control" in shots:
        render("control")
    data = make()
    check(data)
    for label in shots:
        if label!="control":
            render(label)
    if mode=="final":
        default = spec.get("default_view","tower")
        settings = spec["views"].get(default,{})
        sun.rotation_euler = (Vector(settings["light"]).to_track_quat("-Z","Y").to_euler()
                              if "default_view" in spec and "light" in settings else morning)
        scene.camera = views.get(default,previous)
        portrait = settings.get("portrait")
        scene.render.resolution_x,scene.render.resolution_y = (1280,1920) if portrait else (1920,1080)
        scene.render.filepath = str(out/"renders"/(tag+"_work.png"))
        with report.open("x") as stream:
            json.dump(data,stream,indent=2)
        bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)


if __name__=="__main__":
    run()
