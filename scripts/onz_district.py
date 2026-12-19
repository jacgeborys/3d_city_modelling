"""Apply a calibrated district atlas to the unmodelled survey walls only."""
import bpy
import json
import numpy as np
from pathlib import Path

NAME="ONZ | survey envelopes"
SLOT="ONZ | Warsaw 2022 obliques"
def export_input(path):
    ob=bpy.data.objects[NAME]
    data=[[p.index,[list(ob.data.vertices[j].co) for j in p.vertices]] for p in ob.data.polygons
          if p.material_index==0 and abs(p.normal.z)<.1]
    with Path(path).open("x") as stream:json.dump(data,stream)

def build(scene,tag,spec,out):
    d=out/"diagnostics"
    doc=json.loads((d/(spec["atlas"]+".json")).read_text())
    w,h=doc["size"]
    raw=json.loads((d/"ONZ_district_input.json").read_text())
    mesh=scene.objects[NAME].data
    assert len(raw)==len(doc["records"])
    img=bpy.data.images.load(str(d/(spec["atlas"]+".jpg")))
    assert tuple(img.size)==(w,h)
    img.pack()
    mat=bpy.data.materials.new(SLOT)
    mat.use_nodes=True
    nt=mat.node_tree
    bs=nt.nodes["Principled BSDF"]
    bs.inputs["Roughness"].default_value=.79
    bs.inputs["Specular IOR Level"].default_value=.14
    tex=nt.nodes.new("ShaderNodeTexImage")
    tex.image=img
    tex.location=(-720,200)
    tex.extension="EXTEND"
    # Reduce the double shading from the 2022 shadows and the scene sun.
    mix=nt.nodes.new("ShaderNodeMixRGB")
    mix.inputs[0].default_value=.075
    mix.inputs[2].default_value=(.24,.25,.26,1)
    mix.location=(-410,200)
    nt.links.new(tex.outputs["Color"],mix.inputs[1])
    nt.links.new(mix.outputs[0],bs.inputs["Base Color"])
    nt.links.new(mix.outputs[0],bs.inputs["Emission Color"])
    bs.inputs["Emission Strength"].default_value=.34
    mesh.materials.append(mat)
    index=len(mesh.materials)-1
    layer=mesh.uv_layers.active
    counts=dict(clear=0,partial=0,hidden=0,off_frame=0)
    area=dict.fromkeys(counts,0.)
    for j,corners in raw:
        p=mesh.polygons[j]
        assert p.material_index==0 and p.loop_total==4
        if not np.allclose([mesh.vertices[k].co for k in p.vertices],corners,atol=.001):raise ValueError(j)
        x,y,a,b,k,f,_,_=doc["records"][str(j)]
        group="off_frame" if k=="-" else "hidden" if f==0 else "clear" if f==1 else "partial"
        counts[group]+=1
        area[group]+=p.area
        if f==0:continue
        p.material_index=index
        for loop,(u,v) in zip(p.loop_indices,((x,y+b),(x+a,y+b),(x+a,y),(x,y))):
            layer.data[loop].uv=(u/w,1-v/h)
    mesh.update()
    scene.objects[NAME]["wall_finish"]="Warsaw / MGGP AERO 2022. Estimated registration. Partial walls repeat visible material. Off-frame and hidden walls remain neutral."
    scene["sources"]="GUGiK 2025 LiDAR and ortho, Warsaw BDOT10k, Warsaw / MGGP AERO 2022 oblique exports. Review stills."
    return dict(counts=counts,area=area,atlas=spec["atlas"],size=[w,h],materials=len(mesh.materials),objects=len(scene.objects))

def verify(scene,data):
    mesh=scene.objects[NAME].data
    mat=mesh.materials[SLOT]
    assert len(mesh.materials)==data["materials"] and len(scene.objects)==data["objects"]
    tex=next(n.image for n in mat.node_tree.nodes if n.type=="TEX_IMAGE")
    assert tex.packed_file and list(tex.size)==data["size"]
    counts=data["counts"]
    polygons=[p for p in mesh.polygons if p.material_index==len(mesh.materials)-1]
    assert len(polygons)==counts["partial"]+counts["clear"]
    layer=mesh.uv_layers.active
    for p in polygons:
        uv=np.array([layer.data[i].uv for i in p.loop_indices])
        assert (uv>0).all() and (uv<1).all() and (uv[2]>uv[0]).all()
    print("Batch checked",len(polygons),"packed photo quads",counts,flush=True)
