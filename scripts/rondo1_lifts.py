"""Use the packed Rondo1_curtain scene. Build or verify lifts and connecting walls."""
from pathlib import Path
import sys, json, re, time
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from facade_instances import Wall, palette_group

root = Path(__file__).resolve().parents[1]
out = root/"output"
diag = out/"diagnostics"
fit = json.loads((diag/"Rondo1_v3_fit.json").read_text())
base = out/"Rondo1_curtain.blend"
tag,mode,*shots = sys.argv[sys.argv.index("--")+1:]
assert re.fullmatch(r"Rondo1_lifts\w*",tag)
assert mode in ("preview","final","verify")
assert set(shots)<= {"control","detail","tower","west","area"}
target = out/(tag+".blend")
report = diag/(tag+".json")
paths = {s:out/"renders"/(tag+"_"+s+".png") for s in shots}
scene = bpy.context.scene
tower = scene.objects["Rondo 1 | measured terraces"]
F,W,ends = fit["front"],fit["wing"],fit["ends"]
tops = [fit["roofs"][i] for i in (1,3,6)]
origin = Vector((*fit["centre"],0))
U,V = (Vector((*row,0)) for row in fit["axes"])
Z = Vector((0,0,1))
prefix = "R1 lifts | "


def xyz(u,v,z=0):
    return origin+U*u+V*v+Z*z


def bands(x,z,lo,hi):
    # South bands must be supported across most of the visible front strip.
    # Retain gaps, especially the sparse upper section. No snapping to floors.
    tests = np.arange(lo+.45,hi-.45,.04)
    near = abs(z[None,:]-tests[:,None])<.19
    counts = near.sum(axis=1)
    hits = []
    for j in np.argsort(-counts):
        if counts[j]<7:
            break
        if np.ptp(x[near[j]])<4.2:
            continue
        level = float(np.median(z[near[j]]))
        if all(abs(prev-level)>.7 for prev in hits):
            hits.append(level)
    return sorted(round(h,3) for h in hits)


def measure():
    raw = np.loadtxt(diag/"Rondo1_points.csv",delimiter=",",skiprows=1)
    box = json.loads((root/"data/work/onz/box.json").read_text())
    xy = raw[:,:2]-[box["X"],box["Y"]]-fit["centre"]
    u,v = (xy@np.array(fit["axes"]).T).T
    z = raw[:,2]-box["z0"]
    specs = {}
    for i,hi in enumerate(tops):
        start,stop = ends[i:i+2]
        width = stop-start
        lo = fit["base"]
        x = v-start
        m = (abs(u-F)<.35)&(x>0)&(x<width)&(z>lo+.1)&(z<hi-.1)
        head = z[m&(x>3.7)&(x<6.2)&(z>hi-6)]
        assert len(head)>=10 and np.percentile(head,90)-np.percentile(head,10)<.25
        cap = round(float(np.median(head)),3)
        ribs = []
        for a,b in [(2.6,3.9),(5.9,7.2)]:
            hits = x[m&(x>a)&(x<b)&(z<hi-3)]
            assert len(hits)>=10
            ribs.append(round(float(np.median(hits)),3))
        heights = z[m&(x<1)&(z<cap-.2)&(z>21)]
        pitch = np.arange(1700,2001)/1000
        power = abs(np.exp(2j*np.pi*heights[:,None]/pitch).mean(axis=0))
        peak = float(pitch[power.argmax()])
        assert power.max()>.48 and abs(peak-1.85)<.025
        # Use the common half-storey pitch and a phase measured on each rib.
        phase = np.angle(np.exp(2j*np.pi*heights/1.85).mean())*1.85/(2*np.pi)
        grid = np.arange(phase,cap,1.85)
        levels = [lo]+[round(float(h),3) for h in grid if lo+.6<h<cap-.65]+[cap,hi]
        specs["west "+str(i+1)] = dict(start=[F,stop],end=[F,start],lo=lo,hi=hi,
            columns=[0,*[width-r for r in reversed(ribs)],width],levels=levels,
            returns=int(m.sum()),rib_pitch_z=peak,coherence=round(float(power.max()),3),
            head_hits=len(head),kind="west")
        lo = tops[i-1] if i else fit["roofs"][0]
        x = u-F
        m = (abs(v-start)<.35)&(x>0)&(x<W-F)&(z>lo+.1)&(z<hi-.1)
        a = m&(x<7.5)
        rails = bands(x[a],z[a],lo,hi)
        assert len(rails)>=5
        specs["south "+str(i+1)] = dict(start=[F,start],end=[W,start],lo=lo,hi=hi,
            columns=[0,7.5],levels=[lo,*rails,hi],returns=int(m.sum()),kind="south")
    # On the connectors many returns are near edges. Require actual local
    # support per horizontal, even where an omitted band seems likely.
    p,l,h,m,k,q,top = fit["roofs"]
    g,e = fit["glass"],fit["wing_end"]
    records = [
        ("low link",[W,e],[g,e],fit["base"],h),
        ("middle link",[W,ends[1]],[g,ends[1]],h,k),
        ("high link",[W,ends[2]],[g,ends[2]],k,q),
        ("annexe",[W,ends[0]],[W,e],p,h)]
    for label,a,b,lo,hi in records:
        width = float(np.linalg.norm(np.subtract(a,b)))
        x,y = (u-W,v-a[1]) if a[1]==b[1] else (a[1]-v,u-W)
        near = (x>0)&(x<width)&(abs(y)<.35)&(z>lo+.15)&(z<hi-.15)
        lines,counts = [],[]
        for ref in np.arange(23.77,hi,3.7):
            hits = z[near & (abs(z-ref)<.49)]
            if len(hits)>=2 and lo+.3<ref<hi-.3:
                lines.append(round(float(np.median(hits)),3))
                counts.append(len(hits))
        assert len(lines)>=3
        specs[label] = dict(start=a,end=b,lo=lo,hi=hi,columns=[0,width],
            levels=[lo,*lines,hi],hits=counts,returns=int(near.sum()),kind="link")
    return specs


def material(label,color,rough,metal,trans=0):
    mat = bpy.data.materials.new(prefix+label)
    mat.use_nodes = True
    mat.diffuse_color = (*color,1)
    shader = mat.node_tree.nodes["Principled BSDF"]
    for key,value in [("Base Color",(*color,1)),("Roughness",rough),("Metallic",metal),
                      ("Transmission Weight",trans)]:
        shader.inputs[key].default_value = value
    return mat


def build():
    specs = measure()
    collection = bpy.data.collections.new(prefix+"panels")
    scene.collection.children.link(collection)
    mats = [material("glazing",(.068,.123,.14),.106,.48,.32),
            material("seal",(.012,.021,.024),.34,.16),
            material("anodized cap",(.29,.34,.36),.235,.71),
            material("head panel",(.12,.17,.18),.26,.45)]
    group = palette_group(prefix+"shared glass and trim",mats)
    me = tower.data
    me.materials.append(material("backing",(.047,.079,.087),.25,.41))
    for name,s in specs.items():
        a,b = xyz(*s["start"]),xyz(*s["end"])
        wall = Wall(prefix+name,a.xy,b.xy,s["lo"],s["hi"])
        # Reassign only quads inside the fitted face. Preserve roof and other photo masks.
        along = (b-a).normalized()
        normal = along.cross(Z)
        area = 0.
        for p in me.polygons:
            delta = p.center-a
            # Above the low roof the annexe backing extends to the next step.
            left = ends[0]-ends[1] if name=="annexe" and delta.z>tops[0] else 0
            if (abs(delta.dot(normal))<.002 and left<delta.dot(along)<wall.width
                    and wall.lo<delta.z<wall.hi):
                p.material_index = len(me.materials)-1
                area += p.area
        expected = wall.width*(wall.hi-wall.lo)
        if name=="annexe":
            expected += (ends[1]-ends[0])*(wall.hi-tops[0])
        assert abs(area-expected)<.1,(name,area,expected)
        cols,levels = s["columns"],s["levels"]
        if s["kind"]=="west":
            wall.panels(cols,levels,0,1,2,joint=.11,depth=.145,header=3)
            cap = levels[-2]
            wall.box(2,0,wall.width,cap-.075,cap+.075,.17,.239)
        elif s["kind"]=="south":
            wall.ribbons(.115,cols[-1],levels[1:-1],2.35,0,1,2)
            wall.box(2,7.5,7.56,wall.lo,wall.hi,.004,.21)
        else:
            wall.ribbons(.12,wall.width-.12,levels[1:-1],4.35,0,1,2,band=.39)
            for x in [.09,wall.width-.09]:
                wall.box(2,x-.03,x+.03,wall.lo,wall.hi,.004,.211)
        obj = wall.link(collection,group)
        obj["source"] = "Rondo1_points.csv. Estimated profiles, finish, rail reach and western seam continuation."
        s.update(parts=len(wall.slots),glass=wall.slots.count(0),area_m2=round(area,2))
    return dict(faces=specs,prototypes=len(mats),source=base.name,
                limits="No sign reconstruction. South gaps plain. West half-storey joints extrapolated from edge returns. "
                       "Ribbon lengths and frame profiles estimated. Link bands often supported only at the edges.")


def verify(data):
    assert scene.objects["WFC | recessed west windows"]["panes"]==216
    assert sum(scene.objects["R1 | "+side+" curtain"]["panes"] for side in ["west","south"])==768
    deps = bpy.context.evaluated_depsgraph_get()
    objects = [scene.objects[prefix+k] for k in data["faces"]]
    group = objects[0].modifiers[0].node_group
    total = sum(s["parts"] for s in data["faces"].values())
    assert all(o.modifiers[0].node_group==group and not o.data.polygons for o in objects)
    assert sum(len(o.data.vertices) for o in objects)==total
    # Evaluate a temporary realized output to check material order and real dimensions.
    # The saved node tree stays instanced, including after reload verification.
    dst = next(n for n in group.nodes if n.type=="GROUP_OUTPUT")
    src = dst.inputs[0].links[0].from_socket
    realize = group.nodes.new("GeometryNodeRealizeInstances")
    group.links.new(src,realize.inputs[0])
    group.links.new(realize.outputs[0],dst.inputs[0])
    try:
        deps.update()
        glass_count = 0
        for obj,s in zip(objects,data["faces"].values()):
            mesh = obj.evaluated_get(deps).data
            assert len(mesh.polygons)==6*s["parts"],(obj.name,len(mesh.polygons))
            normal = obj.matrix_world.to_3x3()@Vector((0,-1,0))
            for i,v in enumerate(obj.data.vertices):
                slot = obj.data.attributes["finish"].data[i].value
                p = mesh.polygons[6*i]
                mat = mesh.materials[p.material_index]
                assert mat.name==group["finishes"][slot],(i,slot,mat.name)
                assert not any(n.type=="TEX_IMAGE" for n in mat.node_tree.nodes)
                span = obj.data.attributes["span"].data[i].vector
                for j in range(8):
                    delta = mesh.vertices[8*i+j].co-v.co
                    assert all(abs(abs(d)*2-size)<.0001 for d,size in zip(delta,span))
                if slot==0:
                    front = obj.matrix_world@v.co+normal*(span.y/2)
                    ok,pos,_,_,owner,_ = scene.ray_cast(deps,front+normal*.22,-normal,distance=.30)
                    assert ok and owner.name==obj.name and (pos-front).length<.001,(obj.name,i,owner)
                    glass_count += 1
            print("Lift checked",obj.name,s["parts"],"parts",s["glass"],"glass",flush=True)
    finally:
        group.nodes.remove(realize)
        group.links.new(src,dst.inputs[0])
        deps.update()
    assert glass_count==sum(s["glass"] for s in data["faces"].values())
    print("Lift checked",total,"instances",len(objects),"walls",data["prototypes"],"prototypes",
          glass_count,"glass rays",flush=True)


def camera(label,aim,offset,lens):
    cam = scene.objects["R1 curtain | tower"].copy()
    cam.data = cam.data.copy()
    cam.name = prefix+label
    scene.collection.objects.link(cam)
    cam.location = aim+offset
    cam.rotation_euler = (-offset).to_track_quat("-Z","Y").to_euler()
    cam.data.lens = lens
    return cam


def run():
    if mode=="verify":
        assert Path(bpy.data.filepath).resolve()==target
        verify(json.loads(report.read_text()))
        return
    assert Path(bpy.data.filepath).resolve()==base and shots
    for path in [target,report,*paths.values()]:
        if path.exists():
            raise FileExistsError(path)
    detail = camera("detail",xyz(F,ends[1]+1,96),-U*19-V*18+Z*6,48)
    west = camera("west",xyz(F,-5,89),-U*172-V*56+Z*37,42)
    views = dict(detail=detail,control=detail,west=west,
                 tower=scene.objects["R1 curtain | tower"],area=scene.objects["Rondo 1 | southwest"])
    sun = scene.objects["Morning"]
    morning = sun.rotation_euler.copy()
    study = (U*.65+V-Z*.68).to_track_quat("-Z","Y").to_euler()
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"
    prefs.get_devices()
    for device in prefs.devices:
        device.use = device.type=="CUDA"
    scene.cycles.device = "GPU" if any(dev.use for dev in prefs.devices) else "CPU"
    scene.cycles.samples = 8 if mode=="preview" else 48
    def render(s):
        scene.camera = views[s]
        sun.rotation_euler = morning if s=="area" else study
        w,h = (640,960) if s in ("west","tower") else (960,540)
        scale = 1 if mode=="preview" else 2
        scene.render.resolution_x,scene.render.resolution_y = w*scale,h*scale
        scene.render.filepath = str(paths[s])
        start = time.monotonic()
        bpy.ops.render.render(write_still=True)
        print("Lift saved",paths[s],round(time.monotonic()-start,1),"seconds",flush=True)
    if "control" in shots:
        render("control")
    data = build()
    verify(data)
    for s in shots:
        if s!="control":
            render(s)
    if mode=="final":
        scene.camera = views["tower"]
        sun.rotation_euler = morning
        scene.render.resolution_x,scene.render.resolution_y = 1280,1920
        scene.render.filepath = str(out/"renders"/(tag+"_work.png"))
        with report.open("x") as stream:
            json.dump(data,stream,indent=2)
        bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)


if __name__=="__main__":
    run()
