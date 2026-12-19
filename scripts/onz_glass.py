"""Match survey edges once, then texture only the selected wall panels."""
import bpy, numpy as np
from pathlib import Path
import os
from rondo1_study import glass

FOLDER=Path(__file__).resolve().parents[1]/"output/diagnostics"


def select_panels(doc):
    # Index the small photo list, then walk all survey walls once. Edges in
    # the registration are ordered from left to right in their source photo.
    def key(a,b):
        return tuple(sorted((round(x,3),round(y,3)) for x,y in (a,b)))
    pending={}
    for name,r in doc["stats"]["planes"].items():
        if name=="Q22" and "edge" not in r:  # Existing v2 study
            r["edge"]=[[-31.78,297.84],[-21.28,265.84]]
        k=key(*r["edge"])
        if k in pending:
            raise ValueError("Duplicate registration: "+name)
        pending[k]=(name,r)
    remaining=[]
    found=set()
    for wall in doc["walls"]:
        a,b,lo,hi=wall
        match=pending.get(key(a,b))
        if not match:
            remaining.append(wall)
            continue
        name,r=match
        zmin,zmax=r.get("photo_z",[40.,156.])
        # A stepped base may repeat this exact edge in short ledges. The
        # main panel must include the photograph's reference level.
        anchor=r.get("anchor_z",(zmin+zmax)/2)
        if not r["fit"] and not (zmin<=lo<=anchor<hi<=zmax):
            remaining.append(wall)
            continue
        if name in found:
            raise ValueError("Ambiguous wall: "+name)
        found.add(name)
        r["wall"]=wall
    missing=set(doc["stats"]["planes"])-found
    if missing:
        raise ValueError("Missing wall panels: "+str(missing))
    doc["walls"]=remaining


def project(name,r):
    a,b,bottom,top=r["wall"]
    left,right=np.asarray(r["edge"])
    axis=right-left
    u=(np.asarray([a,b])-left)@axis/(axis@axis)
    assert np.allclose(sorted(u),[0,1],atol=.0001)
    u=np.round(u)
    zmin,zmax=(bottom,top) if r["fit"] else r.get("photo_z",[40.,156.])
    assert zmin<=bottom<top<=zmax
    verts,faces,uv=[],[],[]
    x,y,w,h=r["window"]
    tl,tr,br,bl=np.asarray(r["quad"])-[x,y]
    # Preserve the survey winding, even when image order is reversed.
    for z in np.linspace(bottom,top,1+int(np.ceil((top-bottom)/4))):
        v=(z-zmin)/(zmax-zmin)
        for t,point in zip(u,(a,b)):
            pix=v*((1-t)*tl+t*tr)+(1-v)*((1-t)*bl+t*br)
            uv.append((pix[0]/w,1-pix[1]/h))
            verts.append((*point,z))
        k=len(verts)
        if k>2:
            faces.append((k-4,k-3,k-1,k-2))
    print(name,"projected span",round(float(np.linalg.norm(axis)),2),round(bottom,2),round(top,2))
    label=name if " | " in name else name+" | west"
    me=bpy.data.meshes.new(name+" | photo")
    me.from_pydata(verts,[],faces)
    me.uv_layers.new().data.foreach_set("uv",np.asarray(uv,np.float32)[np.asarray(faces)].ravel())
    mat=glass(label)
    nt=mat.node_tree
    tex=nt.nodes.new("ShaderNodeTexImage")
    tex.image=bpy.data.images.load(str(FOLDER/r.get("tile",name+"_ONZ_E.png")),check_existing=True)
    if os.getenv("ONZ_SAVE")=="1" and not tex.image.packed_file:
        tex.image.pack()
    gamma=nt.nodes.new("ShaderNodeGamma")
    gamma.inputs[1].default_value=.82 if r["fit"] else .65
    nt.links.new(tex.outputs[0],gamma.inputs[0])
    nt.links.new(gamma.outputs[0],nt.nodes["Principled BSDF"].inputs["Base Color"])
    me.materials.append(mat)
    me.update()
    panel=bpy.data.objects.new(label,me)
    bpy.context.scene.collection.objects.link(panel)
    panel["source"]="Warsaw 2022 "+r.get("direction","E")+" export, MGGP AERO. Photo bounds estimated."
    panel["geometry"]="2025 LiDAR fitted vertical plane" if r["fit"] else "Provisional texture only. Existing survey facet."


def finish(sc,planes,cams,view):
    for name,r in planes.items():
        project(name,r)
    cams["wfc"]=view("WFC | west",(-343,55,398),(220,44,77),320)
    cams["q22"]=view("Q22 | west",(-572,88,398),(-12,293,98),360)
    cams["pair"]=view("ONZ | west",(-600,-44,495),(103,166,63),617)
    sc.camera=cams["wfc"]
    if "Q22 | southeast" in planes:
        cams["east"]=view("Q22 | east",(520,341,345),(-11,289,99),341)
        sc.camera=cams["east"]
