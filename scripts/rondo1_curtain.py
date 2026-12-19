"""Blender still study, starting with WFC_windows.blend. No facade image sampling."""
import json
from pathlib import Path
import re
import sys
import time

import bpy
from mathutils import Vector
import numpy as np

root = Path(__file__).resolve().parents[1]
out = root / "output"
diag = out / "diagnostics"
fit = json.loads((diag / "Rondo1_v3_fit.json").read_text())
scene = bpy.context.scene
tag, mode, *shots = sys.argv[sys.argv.index("--")+1:]
assert re.fullmatch(r"Rondo1_curtain\w*", tag)
assert mode in ("preview", "final", "verify")
assert set(shots) <= {"control", "detail", "tower", "area", "south"}
target = out / (tag+".blend")
report = diag / (tag+".json")
paths = {s: out / "renders" / (tag+"_"+s+".png") for s in shots}
U,V = (Vector((*row,0)) for row in fit["axes"])
Z = Vector((0,0,1))
g,b = fit["glass"],fit["south"]
corner = Vector((*fit["centre"],0))+U*g+V*b
width = 14.95-g
annexe,step = fit["roofs"][2],fit["roofs"][4]
short,long = fit["ends"][1]-b,fit["ends"][2]-b
tower = scene.objects["Rondo 1 | measured terraces"]


def measure():
    box = json.loads((root/"data/work/onz/box.json").read_text())
    raw = np.loadtxt(diag/"Rondo1_points.csv",delimiter=",",skiprows=1)
    xy = raw[:,:2]-[box["X"],box["Y"]]-fit["centre"]
    x,y = (xy@np.array(fit["axes"]).T).T - np.array([[g],[b]])
    z = raw[:,2]-box["z0"]
    data = {}
    peaks = []
    # Keep the roof and the bottom of the podium out of the spectral fit.
    for side,t,mask in [
        ("south",x,(abs(y)<.35)&(x>0)&(x<width)&(z>26)),
        ("west",y,(abs(x)<.35)&(y>0)&(y<short)&(z>84))]:
        mask &= z<141
        intensity = np.log1p(raw[mask,4])
        signal = np.clip((intensity-intensity.mean())/intensity.std(),-2,2)
        floor = np.arange(3300,4101,2)/1000
        bay = np.arange(1000,2101,5)/1000
        f = abs(np.exp(2j*np.pi*z[mask,None]/floor).mean(axis=0))
        strength = abs(signal@np.exp(2j*np.pi*t[mask,None]/bay))/np.linalg.norm(signal)
        peaks.append(float(floor[f.argmax()]))
        data[side] = dict(returns=int(mask.sum()),floor_pitch_m=peaks[-1],
            floor_coherence=round(float(f.max()),3),intensity_pitch_m=float(bay[strength.argmax()]))
    assert max(abs(p-3.70) for p in peaks)<.02
    assert all(abs(d["intensity_pitch_m"]-1.5)<.06 for d in data.values())
    # South has two well supported flanks with a weak central strip.
    m = (abs(y)<.35)&(x>0)&(x<width)&(z>26)&(z<151)
    pitch = round(float(np.mean(peaks)),2)
    z0 = round(float(np.median(z[m]-pitch*np.rint((z[m]-27.5)/pitch))),2)
    levels = [round(z0+i*pitch,3) for i in range(34)]
    counts = [int(np.sum(m & (abs(z-h)<.35))) for h in levels]
    assert min(counts)>=10
    data.update(levels_m=levels,south_hits_within_35cm=counts,
        south_central_hits=int(np.sum(m & (x>8.0)&(x<11.95))),
        note="All local returns within 35 cm of fitted planes, including unclassified. "
             "Bay phase, edge widths, frame sections, slab band depth, finishes and backing are estimates. "
             "The central south strip and top parapet have no inferred grid.")
    return data


def material(name,rgb,rough,metal=0,transmission=0):
    mat = bpy.data.materials.new("R1 | "+name)
    mat.use_nodes = True
    mat.diffuse_color = (*rgb,1)
    shader = mat.node_tree.nodes["Principled BSDF"]
    for key,value in [("Base Color",(*rgb,1)),("Roughness",rough),("Metallic",metal),
                      ("Transmission Weight",transmission),("IOR",1.51)]:
        shader.inputs[key].default_value = value
    return mat


def backing():
    # Keep the fitted survey quads as continuous backing. Other wings, the
    # northern return and the roof keep their own material assignments.
    me = tower.data
    me.materials.append(material("shadow box",(.025,.051,.056),.43))
    me.materials.append(material("unresolved glass",(.046,.089,.10),.24,.47))
    totals = [0.,0.]
    for p in me.polygons:
        delta = p.center-corner
        x,y,h = delta.dot(U),delta.dot(V),delta.z
        south = abs(y)<.002 and 0<x<width
        # Above the last terrace the untextured quad spans -9 to +8.348.
        west = abs(x)<.002 and 0<y<fit["ends"][3]-b and h>annexe
        if south or west:
            totals[int(west)] += p.area
            p.material_index = len(me.materials)-(1 if south else 2)
    assert abs(totals[0]-width*(fit["main_top"]-fit["base"]))<.1,totals
    last = fit["roofs"][5]
    expected = short*(step-annexe)+long*(last-step)+(fit["ends"][3]-b)*(fit["main_top"]-last)
    assert abs(totals[1]-expected)<.1,totals
    tower["curtain_study"] = "South and upper southwest backing replaced. Other wall and roof photos retained."
    return totals


def layout(data,side):
    h = data["levels_m"]
    if side=="south":
        # The intensity maximum is about 1 m east of the corner modulo 1.5 m.
        return [(h[0],h[-1],[0,1,2.5,4,5.5,7,8]),
                (h[0],h[-1],[11.95,13.45,14.95,16.45,17.95,19.45,width])]
    # Absorb the remainder in the last lite beside the terrace.
    return [(annexe,step,[1.5*i for i in range(18)]+[short]),
            (step,h[-1],[1.5*i for i in range(24)]+[long])]


def build(side,data,mats):
    south = side=="south"
    tangent,normal = (U,-V) if south else (V,-U)
    verts,faces,slots = [],[],[]
    rng = np.random.default_rng(42+int(south))
    def solid(a,c,lo,hi,d0,d1,slot,mitre=False):
        assert c>a and hi>lo and d1>d0
        start = len(verts)
        tilt = rng.uniform(-.003,.003) if slot in (0,4,5) else 0
        for z in [lo,hi]:
            for x,d in [(a,d0),(c,d0),(c,d1),(a,d1)]:
                # Meet the perpendicular rails on the corner bisector.
                t = -d if mitre and x==a else x
                verts.append(tuple(corner+tangent*t+normal*(d+tilt*(z-(hi+lo)/2))+Z*z))
        for ring in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            faces.append(tuple(start+i for i in (ring[::-1] if south else ring)))
            slots.append(slot)

    levels = data["levels_m"]
    panes = []
    for lo,hi,bays in layout(data,side):
        joint = bays[0]==0
        if joint:
            solid(-.03,.028,lo,hi,.129,.171,3,True)
        for x in bays:
            if x==0:
                solid(-.028,.028,lo,hi,.011,.129,2,True)
                continue
            solid(x-.028,x+.028,lo,hi,.011,.158,2)
            solid(x-.018,x+.018,lo,hi,.158,.171,3)
        for z in levels:
            bottom,top = max(z-.44,lo),min(z+.44,hi)
            if top<=bottom:
                continue
            for a,c in zip(bays,bays[1:]):
                solid(a+.029,c-.029,bottom,top,.061,.123,1)
            if lo<z<hi:
                solid(bays[0]-.029,bays[-1]+.029,z-.037,z+.037,.171,.245,3,joint)
            for edge in [z-.44,z+.44]:
                if lo<edge<hi:
                    solid(bays[0]+.028,bays[-1]-.028,edge-.022,edge+.022,.124,.157,2)
        for z,z1 in zip(levels,levels[1:]):
            sill,head = max(z+.445,lo),min(z1-.445,hi)
            if head-sill<.1:
                continue
            for a,c in zip(bays,bays[1:]):
                slot = int(rng.choice([0,4,5],p=[.58,.22,.20]))
                solid(a+.03,c-.03,sill,head,.091,.121,slot)
                panes.append([(a+c)/2,(sill+head)/2])
    mesh = bpy.data.meshes.new("R1 | "+side)
    mesh.from_pydata(verts,[],faces)
    for mat in mats:
        mesh.materials.append(mat)
    mesh.polygons.foreach_set("material_index",np.array(slots,np.int32))
    assert not mesh.validate()
    mesh.update()
    ob = bpy.data.objects.new("R1 | "+side+" curtain",mesh)
    scene.collection.objects.link(ob)
    ob["panes"] = len(panes)
    ob["source"] = "Rondo1_points.csv and Rondo1_v3_fit.json. "+data["note"]
    ob["finish"] = "Illustrative coating variation and up to 3 mm/m of glazing tilt, fixed seed."
    data[side].update(pane_centres_m=panes,layout=layout(data,side))


def verify(data):
    assert scene.objects["WFC | recessed west windows"]["panes"]==216
    deps = bpy.context.evaluated_depsgraph_get()
    for side,tangent,normal in [("south",U,-V),("west",V,-U)]:
        ob = scene.objects["R1 | "+side+" curtain"]
        me = ob.data
        assert not me.uv_layers and not any(n.type=="TEX_IMAGE" for m in me.materials for n in m.node_tree.nodes)
        fronts = [p for p in me.polygons if p.material_index in (0,4,5) and p.normal.dot(normal)>.999]
        centres = data[side]["pane_centres_m"]
        assert len(fronts)==len(centres)==ob["panes"]
        for x,z in centres:
            start = corner+tangent*x+Z*z+normal*.38
            ok,hit,n,face,owner,_ = scene.ray_cast(deps,start,-normal,distance=.40)
            assert ok and owner.name==ob.name and me.polygons[face].material_index in (0,4,5),(x,z,owner)
            assert abs((hit-corner).dot(normal)-.121)<.0002 and n.dot(normal)>.999
        print("R1 checked",side,len(fronts),"panes",round(sum(p.area for p in fronts),1),
              "m2",len(me.polygons),"faces",flush=True)


def view(name,aim,offset,lens):
    cam = scene.objects["ONZ | district"].copy()
    cam.data = cam.data.copy()
    cam.name = "R1 curtain | "+name
    scene.collection.objects.link(cam)
    cam.location = aim+offset
    cam.rotation_euler = (-offset).to_track_quat("-Z","Y").to_euler()
    cam.data.type = "PERSP"
    cam.data.lens = lens
    return cam


def run():
    if mode=="verify":
        assert Path(bpy.data.filepath).resolve()==target
        verify(json.loads(report.read_text()))
        return
    assert Path(bpy.data.filepath).resolve()==out/"WFC_windows.blend" and shots
    for p in [target,report,*paths.values()]:
        if p.exists():
            raise FileExistsError(p)
    data = measure()
    print("R1 measured",data["south"],data["west"],data["levels_m"][0],flush=True)
    detail = view("detail",corner+V*2+Z*109,-U*16-V*19+Z*6,55)
    views = dict(detail=detail,control=detail,
        south=view("south",corner+U*10+Z*90,-U*7-V*40+Z*5,51),
        tower=view("tower",corner+U*8+V*29+Z*87,-U*120-V*187+Z*61,45),
        area=scene.objects["Rondo 1 | southwest"])
    sun = scene.objects["Morning"]
    original = sun.rotation_euler.copy()
    study = (U*.65+V+Z*(-.68)).to_track_quat("-Z","Y").to_euler()
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"
    prefs.get_devices()
    for dev in prefs.devices:
        dev.use = dev.type=="CUDA"
    scene.cycles.device = "GPU" if any(dev.use for dev in prefs.devices) else "CPU"
    scene.cycles.max_bounces = 6
    scene.cycles.samples = 8 if mode=="preview" else 48
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_percentage = 100
    def render(s):
        sun.rotation_euler = original if s=="area" else study
        scene.camera = views[s]
        w,h = (640,960) if s=="tower" else (960,540)
        scale = 1 if mode=="preview" else 2
        scene.render.resolution_x = w*scale
        scene.render.resolution_y = h*scale
        scene.render.filepath = str(paths[s])
        start = time.monotonic()
        bpy.ops.render.render(write_still=True)
        print("R1 saved",paths[s],round(time.monotonic()-start,1),"seconds",flush=True)
    if "control" in shots:
        render("control")
    data["backing_m2"] = backing()
    mats = [material("coated vision glass",(.072,.153,.17),.095,.56,.27),
            material("spandrel",(.085,.136,.146),.23,.38),
            material("gasket",(.012,.018,.022),.42),
            material("aluminium",(.31,.36,.38),.26,.68),
            material("coated glass light",(.084,.17,.184),.083,.55,.25),
            material("coated glass dark",(.061,.134,.15),.11,.57,.30)]
    for side in ["south","west"]:
        build(side,data,mats)
    verify(data)
    for s in shots:
        if s!="control":
            render(s)
    if mode=="final":
        sun.rotation_euler = original
        scene.camera = views["tower"]
        scene.render.resolution_x,scene.render.resolution_y = 1280,1920
        scene.render.filepath = str(out/"renders"/(tag+"_work.png"))
        with report.open("x") as stream:
            json.dump(data,stream,indent=2)
        bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)


if __name__=="__main__":
    run()
