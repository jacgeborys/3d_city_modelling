"""Rebuild three rough ONZ survey tips using the local LiDAR shaft returns."""
import json
import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector


def measure(points,tip):
    base,top = tip["base"],tip["top"]
    dist = np.linalg.norm(points[:,:2]-tip["xy"],axis=1)
    cloud = points[(dist<2.1)&(points[:,2]>base)&(points[:,2]<top+.5)]
    # Exclude roof plant and wider end fittings when estimating shaft thickness.
    mid = cloud[(cloud[:,2]>base+3)&(cloud[:,2]<top-4)]
    mid = mid[np.linalg.norm(mid[:,:2]-tip["xy"],axis=1)<.9]
    crown = cloud[cloud[:,2]>top-2]
    if len(mid)<8 or len(crown)<4 or abs(cloud[:,2].max()-top)>.45:
        raise ValueError("Check mast coverage")
    centre = np.median(mid[:,:2],axis=0)
    radius = np.median(np.linalg.norm(mid[:,:2]-centre,axis=1))
    if not .09<radius<.5:
        raise ValueError("Check measured shaft radius")
    samples = np.histogram(cloud[:,2],np.linspace(base,top+.5,5))[0]
    if min(samples)<2:
        raise ValueError("Gap in mast returns")
    # Extents inferred from horizontal spread. No equipment type is assumed.
    _,vec = np.linalg.eigh(np.cov(crown[:,:2].T))
    reach = np.percentile(abs((crown[:,:2]-centre)@vec[:,-1]),90)
    return dict(xy=centre.tolist(),radius=float(radius),base=base,top=top,
                counts=samples.tolist(),shaft_points=len(mid),end_points=len(crown),
                reach=float(reach),axis=vec[:,-1].tolist(),highest=float(cloud[:,2].max()))


def mast(collection,name,fit,ring,materials):
    bm = bmesh.new()
    x,y = fit["xy"]
    base,top,r = fit["base"],fit["top"],fit["radius"]
    # Close the exact hole in the cap left by the former survey prism.
    outline = [Vector((*p,base)) for p in ring]
    edge = [v for i,v in enumerate(outline) if (v-outline[i-1]).length>.0001]
    cover = bm.faces.new([bm.verts.new(v) for v in edge])
    cover.normal_update()
    if cover.normal.z<0:
        cover.normal_flip()
    cover.material_index = 0
    def tube(a,b,r1,r2,slot):
        direction = b-a
        matrix = direction.to_track_quat("Z","Y").to_matrix().to_4x4()
        matrix.translation = (a+b)*.5
        verts = bmesh.ops.create_cone(bm,cap_ends=True,segments=16,radius1=r1,
                      radius2=r2,depth=direction.length,matrix=matrix)["verts"]
        for face in {f for v in verts for f in v.link_faces}:
            face.material_index = slot
            face.smooth = len(face.verts)==4
    def at(z):
        return Vector((x,y,z))
    tube(at(base-.04),at(base+1.25),r*1.65,r*1.39,1)
    tube(at(base+1.24),at(top-.4),r*1.1,r*.84,2)
    tube(at(top-.42),at(top),r*1.25,r*1.25,1)
    if fit["reach"]>1.5*r:
        offset = Vector((*fit["axis"],0))*fit["reach"]
        c = at(top-.25)
        tube(c-offset,c+offset,r*.62,r*.62,1)
    mesh = bpy.data.meshes.new(name)
    for m in materials:
        mesh.materials.append(m)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    ob = bpy.data.objects.new(name,mesh)
    collection.objects.link(ob)
    ob["method"] = "2025 LiDAR. Shaft section, base sleeve, end fittings and grey finishes inferred."
    return ob


def build(scene,tag,spec,out,finish):
    d = out/"diagnostics"
    tips = json.loads((d/spec["geometry"]).read_text())["stats"]["inferred_tips"]
    anchor = json.loads((out.parent/spec["datum"]).read_text())
    materials = [finish("roof zinc",(.19,.205,.22),.51,.35),
                 finish("graphite",(.064,.074,.086),.42,.43),
                 finish("steel",(.245,.264,.28),.38,.55)]
    collection = bpy.data.collections.new(tag)
    scene.collection.children.link(collection)
    body = scene.objects["ONZ | survey envelopes"]
    assert body.matrix_world.is_identity
    mesh = body.data
    start = len(mesh.materials)
    for m in materials:
        mesh.materials.append(m)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    data = dict(manifest=spec,towers={})
    cache = {}
    for item in spec["towers"]:
        tip, = [t for t in tips if math.dist(t["xy"],item["xy"])<1]
        file = item["cloud"]
        if file not in cache:
            cache[file] = np.loadtxt(d/file,delimiter=",",skiprows=1,usecols=(0,1,2))
            cache[file] -= [anchor["X"],anchor["Y"],anchor["z0"]]
        fit = measure(cache[file],tip)
        centre = Vector(fit["xy"])
        remove = []
        cap = []
        for face in bm.faces:
            pos = face.calc_center_median()
            if pos.z<item["cap"]-.001 or (pos.xy-centre).length>item["radius"]:
                continue
            z = [v.co.z for v in face.verts]
            if abs(max(z)-fit["top"])<.001 and (pos.xy-centre).length<3:
                remove.append(face)
            elif min(z)>=item["cap"]-.001:
                cap.append(face)
        walls = sum(abs(f.normal.z)<.1 for f in remove)
        if walls!=len(tip["outline"]) or len(remove)<=walls or not cap:
            raise ValueError((item["name"],len(remove),walls,len(tip["outline"]),len(cap)))
        bmesh.ops.delete(bm,geom=remove,context="FACES")
        for face in cap:
            face.material_index = start+(0 if face.normal.z>.5 else 1)
        ob = mast(collection,item["name"]+" | mast",fit,tip["outline"],materials)
        data["towers"][item["name"]] = dict(fit,object=ob.name,removed=len(remove),
                                             cap_faces=len(cap),source=file)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    body["crowns"] = "Survey roof geometry in grey. Original estimated tip prisms replaced in "+tag
    return data


def verify(scene,data):
    for name,count in data["manifest"]["preserve"].items():
        assert scene.objects[name]["panes"]==count
    deps = bpy.context.evaluated_depsgraph_get()
    deps.update()
    for key,f in data["towers"].items():
        ob = scene.objects[f["object"]]
        assert abs(max(v.co.z for v in ob.data.vertices)-f["top"])<.001
        assert all(not any(n.type=="TEX_IMAGE" for n in m.node_tree.nodes) for m in ob.data.materials)
        for fract in [.22,.5,.75]:
            centre = Vector((*f["xy"],f["base"]+fract*(f["top"]-f["base"])))
            for v in [(1,0,0),(-1,0,0),(0,1,0),(0,-1,0)]:
                ray = Vector(v)
                ok,point,_,_,owner,_ = scene.ray_cast(deps,centre+ray*2.6,-ray,distance=2.6)
                assert ok and owner==ob and abs((point-centre).length-f["radius"])<.08,(key,owner)
        print("Batch checked",key,"roof faces",f["cap_faces"],"mast diameter",
              round(f["radius"]*2,2),"top",round(f["top"],2),"12 rays",flush=True)
