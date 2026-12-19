"""Blender 5.2. Architectural study from onz_prepare.py. Stills only."""
from pathlib import Path
import os, sys, json, time, math
import bpy
import numpy as np
from mathutils import Vector, geometry

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from road_tiles import terrain
OUT=ROOT/"output"
ENV=os.environ
TAG=ENV["ONZ_TAG"]
DATA=ENV.get("ONZ_DATA","ONZ_v2")
TARGET=OUT/(TAG+".blend")
SHOTS=ENV.get("ONZ_SHOTS","district,junction").split(",")
STILLS={s:OUT/"renders"/(TAG+"_"+s+".png") for s in SHOTS}
for file in [TARGET,*STILLS.values()]:
    if file.exists():
        raise FileExistsError(file)
start=time.monotonic()
doc=json.loads((OUT/"diagnostics"/(DATA+"_geometry.json")).read_text())
centre,height=terrain("onz")
assert list(centre)==doc["stats"]["centre"]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc["origin"]="EPSG:2180 636409 487105. Local height datum 113.961 m."
sc["sources"]="GUGiK 2025 LiDAR and ortho, Warsaw BDOT10k SKJZ_L and SKTR_L. Estimated track offsets. Untextured walls."
im=bpy.data.images.load(str(ROOT/"data/work/onz/ortho_10cm.jpg"))


def material(name,rgb,photo=0,rough=.8):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    nt=mat.node_tree
    bs=nt.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value=(*rgb,1)
    bs.inputs["Roughness"].default_value=rough
    if photo:
        tex=nt.nodes.new("ShaderNodeTexImage")
        tex.image=im
        tex.extension="EXTEND"
        mix=nt.nodes.new("ShaderNodeMixRGB")
        mix.inputs[0].default_value=photo
        mix.inputs[1].default_value=(*rgb,1)
        nt.links.new(tex.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],bs.inputs["Base Color"])
    return mat


def mesh(name,verts,faces,slots,mats,uv=True):
    me=bpy.data.meshes.new(name)
    me.from_pydata(verts,[],faces)
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("material_index",np.asarray(slots,dtype=np.int32))
    if uv:
        layer=me.uv_layers.new()
        idx=np.empty(len(me.loops),dtype=np.int32)
        me.loops.foreach_get("vertex_index",idx)
        coords=(np.asarray(verts,dtype=np.float32)[idx,:2]+350)/700
        layer.data.foreach_set("uv",coords.ravel())
    if me.validate():
        raise RuntimeError("Invalid mesh "+name)
    me.update()
    obj=bpy.data.objects.new(name,me)
    sc.collection.objects.link(obj)
    print(name,len(verts),"vertices",len(faces),"faces")
    return obj


def triangulate(regions,seed=()):
    # Each ring is a separate constraint. Subtract interior ring memberships.
    points=list(seed)
    loops=[]
    weights=[]
    for slot,rings in regions:
        for i,ring in enumerate(rings):
            # Blender's original-face labels refer to the left of each edge.
            if sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(ring,ring[1:]+ring[:1]))<0:
                ring=ring[::-1]
            loops.append(list(range(len(points),len(points)+len(ring))))
            points.extend(ring)
            weights.append(slot if not i else -slot)
    v,e,f,ov,oe,of=geometry.delaunay_2d_cdt([Vector(p) for p in points],[],loops,0,1e-5,True)
    slots=[sum(weights[j] for j in indices) for indices in of]
    return v,f,slots


def surface():
    mats=[material("Ground • ortho",(.135,.158,.147),.78),
          material("Road • ortho",(.062,.074,.086),.42),
          material("Tram bed",(.26,.205,.135),.42),
          material("Tram lines",(.075,.067,.053),0,.41)]
    # A single triangulation per cell makes the road and terrain share edges.
    xy,faces,slots=[],[],[]
    for x,y,regions in doc["cells"]:
        seed=[(a,b) for a in range(x,x+51,2) for b in range(y,y+51,2)]
        v,f,s=triangulate(regions,seed)
        offset=len(xy)
        faces.extend(tuple(offset+i for i in tri) for tri in f)
        xy.extend(v)
        slots.extend(s)
    xy=np.clip(np.array(xy),-350,350)
    a,b,c=xy[np.array(faces)].transpose(1,0,2)
    u,v=b-a,c-a
    areas=.5*(u[:,0]*v[:,1]-u[:,1]*v[:,0])
    assert min(slots)>=0 and max(slots)<=3
    totals=np.bincount(slots,weights=areas)
    print("Projected areas",totals.round(3),"total",areas.sum())
    assert abs(areas.sum()-490000)<.5
    assert np.max(np.abs(totals[1:]-doc["stats"]["surface_m2"]))<.5
    verts=np.column_stack((xy,height(xy)))
    obj=mesh("ONZ | terrain, roads and tramways",verts,faces,slots,mats)
    obj["links"]=len(doc["stats"]["surface_ids"])
    obj["tramways"]=len(doc["stats"]["tram_ids"])
    # Cut edges of the physical study model.
    verts,faces=[],[]
    for i in range(4):
        t=np.arange(-350,351,2)
        q=np.column_stack((t,np.full(len(t),-350)))
        for _ in range(i):
            q=np.column_stack((-q[:,1],q[:,0]))
        for j,(p,z) in enumerate(zip(q,height(q))):
            k=len(verts)
            verts.extend([(*p,-17),(*p,z)])
            if j:
                faces.append((k-2,k,k+1,k-1))
    mesh("ONZ | cut edges",verts,faces,[0]*len(faces),[material("Edge",(.114,.162,.188))],False)


def solids():
    mats=[material("Survey ivory",(.69,.656,.577),0,.68),
          material("Roof • ortho",(.37,.37,.354),.73)]
    verts,faces,slots=[],[],[]
    for a,b,lo,hi in doc["walls"]:
        i=len(verts)
        verts.extend([(*a,lo),(*b,lo),(*b,hi),(*a,hi)])
        faces.append((i,i+1,i+2,i+3))
        slots.append(0)
    measured=drawn=0
    for z,side,rings in doc["caps"]:
        def area(r):
            return abs(sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(r,r[1:]+r[:1])))/2
        expected=area(rings[0])-sum(area(r) for r in rings[1:])
        measured+=expected
        ox,oy=rings[0][0]
        local=[[(x-ox,y-oy) for x,y in r] for r in rings]
        v,f,s=triangulate([(1,local)])
        # Thin ledges can be narrower than CDT merge tolerance. Test triangle
        # centres against the original footprint, independent of edge labels.
        def contains(p,r):
            x,y=p
            return sum((ay>y)!=(by>y) and x<ax+(y-ay)*(bx-ax)/(by-ay)
                       for (ax,ay),(bx,by) in zip(r,r[1:]+r[:1]))%2
        if abs(sum(area([v[i] for i in tri]) for tri,k in zip(f,s) if k)-expected)>.0001:
            s=[sum(contains((v[a]+v[b]+v[c])/3,r) for r in local)%2 for a,b,c in f]
        actual=sum(area([v[i] for i in tri]) for tri,k in zip(f,s) if k)
        assert abs(actual-expected)<.02,(z,ox,oy,expected,actual)
        offset=len(verts)
        verts.extend((p.x+ox,p.y+oy,z) for p in v)
        for tri,inside in zip(f,s):
            if not inside:
                continue
            drawn+=area([v[i] for i in tri])
            faces.append(tuple(offset+k for k in tri[::side]))
            slots.append(int(side==1))
    print("Cap area expected and drawn",round(measured,3),round(drawn,3))
    assert abs(measured-drawn)<1
    obj=mesh("ONZ | survey envelopes",verts,faces,slots,mats)
    obj["highest_local_z"]=doc["stats"]["top_local_m"]
    obj["wall_finish"]="Neutral study material. No inferred window layout."
    obj["roof_note"]="Three upper envelopes estimated from 0.5 m building maxima. See "+DATA+"_checks.json"


def view(name,eye,target,width):
    data=bpy.data.cameras.new(name)
    cam=bpy.data.objects.new(name,data)
    sc.collection.objects.link(cam)
    cam.location=eye
    cam.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat("-Z","Y").to_euler()
    data.clip_end=4000
    data.type="ORTHO"
    data.ortho_scale=width
    return cam


surface()
if "planes" in doc["stats"]:
    from onz_glass import select_panels
    select_panels(doc)
solids()
sc.world=bpy.data.worlds.new("Cool skylight")
sc.world.use_nodes=True
bg=sc.world.node_tree.nodes["Background"]
bg.inputs[0].default_value=(.645,.794,1,1)
bg.inputs[1].default_value=.79
sun=bpy.data.lights.new("Morning","SUN")
sun.energy=3.45
sun.color=(1,.885,.741)
sun.angle=math.radians(4)
light=bpy.data.objects.new("Morning",sun)
sc.collection.objects.link(light)
light.rotation_euler=Vector((-.46,.82,-1.08)).to_track_quat("-Z","Y").to_euler()
bpy.ops.mesh.primitive_plane_add(size=5000,location=(0,0,-17.05))
floor=bpy.context.object
floor.name="ONZ | studio"
floor.data.materials.append(material("Studio",(.47,.529,.56)))
cams={"district":view("ONZ | district",(-650,-945,740),(0,0,39),1240),
      "junction":view("ONZ | crossing",(-196,-273,565),(14,0,15),299),
      "towers":view("ONZ | towers",(-273,-689,483),(60,14,66),489)}
if ENV.get("ONZ_RONDO1")=="1":
    from rondo1_study import finish
    finish(sc,doc["stats"]["rondo1"],cams,view)
sc.camera=cams.get("detail",cams["district"])
if "planes" in doc["stats"]:
    from onz_glass import finish as project_west
    project_west(sc,doc["stats"]["planes"],cams,view)
sc.render.engine="CYCLES"
sc.view_settings.view_transform="AgX"
sc.view_settings.look="AgX - Medium High Contrast"
sc.cycles.max_bounces=4
sc.cycles.use_denoising=True
pref=bpy.context.preferences.addons["cycles"].preferences
pref.compute_device_type="CUDA"
pref.get_devices()
for dev in pref.devices:
    dev.use=dev.type=="CUDA"
sc.cycles.device="GPU" if any(d.use for d in pref.devices) else "CPU"
sc.render.resolution_x=int(ENV.get("ONZ_RES","960"))
sc.render.resolution_y=sc.render.resolution_x*9//16
sc.render.resolution_percentage=100
sc.cycles.samples=int(ENV.get("ONZ_SPP","8"))
sc.render.image_settings.file_format="PNG"
sc.render.filepath=str(OUT/"renders"/(TAG+"_work.png"))
if ENV.get("ONZ_SAVE")=="1":
    im.pack()
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET),compress=True,relative_remap=False)
for key,path in STILLS.items():
    sc.camera=cams[key]
    sc.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)
print("Elapsed",round(time.monotonic()-start,1),"seconds")
