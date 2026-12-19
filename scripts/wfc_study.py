"""Blender 5.2 still study. Start with the unmodified packed ONZ East scene."""
from pathlib import Path
import json
import re
import sys
import time

import bpy
from mathutils import Vector


OUT = Path(__file__).resolve().parents[1] / "output"
scene = bpy.context.scene
tag, grid, quality, *shots = sys.argv[sys.argv.index("--")+1:]
if not all(re.fullmatch(r"WFC_[A-Za-z0-9_]+", s) for s in (tag,grid)):
    raise ValueError("Supply new WFC_ output names")
settings = json.loads((OUT/"diagnostics"/(grid+"_grid.json")).read_text())
target = OUT/(tag+".blend")
paths = {s: OUT/"renders"/(tag+"_"+s+".png") for s in shots}
origin, end = [Vector((*p,0)) for p in settings["edge"]]
u = (end-origin).normalized()
inward = Vector((-u.y,u.x,0))
up = Vector((0,0,1))
label = "WFC | recessed west windows"


def point(x, depth, z):
    return origin + u*x + inward*depth + up*z


def finish(name, rgb, roughness, metallic=0, transmission=0):
    mat = bpy.data.materials.new("WFC | "+name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*rgb,1)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Transmission Weight"].default_value = transmission
    if transmission:
        shader.inputs["IOR"].default_value = 1.49
    mat.diffuse_color = (*rgb,1)
    return mat


def make_wall():
    old = scene.objects["WFC | west"]
    p = settings
    # Match the four limits of the original wall before detaching its photo.
    for x in (0,p["width"]):
        for z in (p["bottom"],p["top"]):
            corner = point(x,0,z)
            if min((old.matrix_world @ v.co - corner).length for v in old.data.vertices) > .001:
                raise ValueError("Survey limits changed")
    materials = [
        finish("silver grey cladding",(.262,.30,.335),.41,.26),
        finish("reveal",(.22,.249,.27),.41,.29),
        finish("satin aluminium",(.36,.405,.439),.29,.73),
        finish("graphite seal",(.014,.02,.026),.54),
        finish("coated glass",(.067,.135,.18),.037,.46,.39),
        finish("shadow behind glazing",(.013,.021,.029),.71),
    ]
    verts, indices, faces, slots = [], {}, [], []

    def ring(left, right, low, high, depth):
        assert left<right and low<high
        loop = []
        for x,z in [(left,low),(right,low),(right,high),(left,high)]:
            key = (x,depth,z)
            if key not in indices:
                indices[key] = len(verts)
                verts.append(point(*key))
            loop.append(indices[key])
        return loop

    def face(loop, slot):
        faces.append(loop)
        slots.append(slot)

    def bridge(a,b,slot):
        for i in range(4):
            j = (i+1)%4
            face([a[i],a[j],b[j],b[i]],slot)

    def divisions(centres, first, last):
        return [first]+[(a+b)/2 for a,b in zip(centres,centres[1:])]+[last]

    xs = divisions(p["x"],0,p["width"])
    zs = divisions(p["z"],p["top"],p["bottom"])
    depth = p["setback"]
    for j,(z,height) in enumerate(zip(p["z"],p["opening_heights"])):
        for i,x in enumerate(p["x"]):
            loop = ring(xs[i],xs[i+1],zs[j+1],zs[j],0)
            w,h = p["opening_width"]/2,height/2
            assert xs[i] < x-w-.11 < x+w+.11 < xs[i+1]
            assert zs[j+1] < z-h-.11 < z+h+.11 < zs[j]

            def aperture(extra,d):
                return ring(x-w-extra,x+w+extra,z-h-extra,z+h+extra,d)

            # Fitted dark opening plus inferred section, in metres. Four-sided
            # rings leave true holes in the wall and a stepped return at each pane.
            for extra,d,slot in [(.100,0,0),(.085,.015,0),(.085,depth-.044,1),
                                 (.075,depth-.044,2),(.065,depth-.054,2),
                                 (.025,depth-.054,2),(.015,depth-.044,2),
                                 (.015,depth-.014,2),(0,depth-.009,3),
                                 (0,depth+.045,3)]:
                inner = aperture(extra,d)
                bridge(loop,inner,slot)
                loop = inner
            face(loop,5)
            # A separate 8 mm pane with outward normals. The seal hides its edge.
            front,back = aperture(.005,depth),aperture(.005,depth+.008)
            face(front,4)
            bridge(back,front,4)
            face(back[::-1],4)
    mesh = bpy.data.meshes.new(label)
    mesh.from_pydata(verts,[],faces)
    for mat in materials:
        mesh.materials.append(mat)
    mesh.polygons.foreach_set("material_index",slots)
    if mesh.validate():
        raise ValueError("Mesh needed repair")
    mesh.update()
    obj = bpy.data.objects.new(label,mesh)
    scene.collection.objects.link(obj)
    obj["survey"] = p["source"]
    obj["estimates"] = p["estimates"]
    obj["grid"] = grid+"_grid.json"
    obj["recess_m"] = depth
    obj["panes"] = len(p["x"])*len(p["z"])
    scene.collection.objects.unlink(old)
    return obj


def verify():
    obj = scene.objects[label]
    mesh = obj.data
    assert "WFC | west" not in scene.objects and not mesh.uv_layers
    assert not any(n.type=="TEX_IMAGE" for m in mesh.materials for n in m.node_tree.nodes)
    panes = [f for f in mesh.polygons if f.material_index==4]
    fronts = [f for f in panes if f.normal.dot(-inward)>.999]
    assert len(panes)==216*6 and len(fronts)==216 and obj["panes"]==216
    assert all(abs((f.center-origin).dot(inward)-settings["setback"])<.0001 for f in fronts)
    area = sum(f.area for f in fronts)
    expected = sum((settings["opening_width"]+.01)*(h+.01) for h in settings["opening_heights"])*8
    assert abs(area-expected)<.05
    clear = sum(f.area for f in mesh.polygons if f.material_index==5)
    assert abs(clear-settings["opening_width"]*sum(settings["opening_heights"])*8)<.05
    assert all(s in scene.objects for s in ["Q22 | west","Q22 | southeast","Q22 | northeast"])
    # Test the assembled scene for an accidental backing wall across the holes.
    deps = bpy.context.evaluated_depsgraph_get()
    for z in settings["z"]:
        for x in settings["x"]:
            ok, hit, _, face, owner, _ = scene.ray_cast(deps,point(x,-1,z),inward,distance=1.5)
            assert ok and owner.name==label and mesh.polygons[face].material_index==4
            assert abs((hit-origin).dot(inward)-settings["setback"])<.0001
    print("WFC checked",len(fronts),"panes",round(area,2),"m2 glass",round(clear,2),"m2 clear",len(mesh.polygons),"faces",
          "no facade image or UV",flush=True)


def view(name, z, width, side, elevation):
    cam = scene.objects["ONZ | district"].copy()
    cam.data = cam.data.copy()
    cam.name = "WFC windows | "+name
    scene.collection.objects.link(cam)
    target_point = point(settings["width"]/2,0,z)
    direction = (-inward+side*u+up*elevation).normalized()
    cam.location = target_point + direction*80
    cam.rotation_euler = (-direction).to_track_quat("-Z","Y").to_euler()
    cam.data.ortho_scale = width
    return cam


def run():
    if quality=="verify":
        verify()
        return
    if Path(bpy.data.filepath).resolve()!=OUT/"ONZ_East.blend":
        raise ValueError("Start from ONZ_East.blend")
    for path in [target,*paths.values()]:
        if path.exists():
            raise FileExistsError(path)
    if not shots or quality not in ("preview","final"):
        raise ValueError("Choose preview or final and specify views")
    detail = view("detail",94,12,.87,.49)
    aim = point(settings["width"]/2,0,94)
    detail.location = aim + (detail.location-aim).normalized()*17
    detail.data.type = "PERSP"
    detail.data.lens = 53
    glass = view("reflection",90,18,-.21,.23)
    aim = point(settings["width"]/2,0,90)
    glass.location = aim + (glass.location-aim).normalized()*22
    glass.data.type = "PERSP"
    glass.data.lens = 47
    views = {"detail":detail, "control":detail, "reflection":glass,
             "west":view("west",94,142,.27,.29),
             "area":next(o for o in scene.objects if o.type=="CAMERA" and o.name.startswith("WFC | west"))}
    # A study light from the southwest reveals the shallow returns. Restore
    # the survey sun for the district comparison and when saving the file.
    sun = scene.objects["Morning"]
    morning = sun.rotation_euler.copy()
    grazing = Vector((.24,1.,-.73)).to_track_quat("-Z","Y").to_euler()
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"
    prefs.get_devices()
    for dev in prefs.devices:
        dev.use = dev.type=="CUDA"
    scene.cycles.device = "GPU" if any(dev.use for dev in prefs.devices) else "CPU"
    scene.cycles.max_bounces = 6
    scene.cycles.samples = 8 if quality=="preview" else 48
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_percentage = 100

    def render(s):
        sun.rotation_euler = morning if s=="area" else grazing
        scene.camera = views[s]
        w,h = (640,960) if s=="west" else (960,540)
        scale = 1 if quality=="preview" else 2
        scene.render.resolution_x = w*scale
        scene.render.resolution_y = h*scale
        scene.render.filepath = str(paths[s])
        start = time.monotonic()
        bpy.ops.render.render(write_still=True)
        print("WFC saved",paths[s],round(time.monotonic()-start,1),"seconds",flush=True)

    if "control" in shots:
        render("control")
    make_wall()
    verify()
    for shot in shots:
        if shot!="control":
            render(shot)
    if quality=="final":
        sun.rotation_euler = morning
        scene.camera = views["west"]
        scene.render.resolution_x,scene.render.resolution_y = 1280,1920
        scene.render.filepath = str(OUT/"renders"/(tag+"_work.png"))
        bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)


if __name__=="__main__":
    run()
