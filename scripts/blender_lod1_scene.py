"""Candidate C: LiDAR-derived LoD1 buildings (footprint extruded to measured roof height) + DTM ground, real ortho on roofs/ground, neutral walls."""
import bpy, bmesh, numpy as np, json, sys, os
from mathutils import Vector, geometry
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import blender_common as C
out=sys.argv[sys.argv.index("--")+1]; W="D:/QGIS/flight_animation/data/work/"; h=350.0
bpy.ops.wm.read_factory_settings(use_empty=True)
def uvset(bm,faces):
    uv=bm.loops.layers.uv.verify()
    for f in faces:
        for l in f.loops: l[uv].uv=((l.vert.co.x+h)/(2*h),(l.vert.co.y+h)/(2*h))
# ground from DTM (0.5 m -> every 2nd = 1 m), rows are north->south in tif
g=np.load(W+"dtm_1m.npy"); n=g.shape[0]
xs=np.linspace(-h,h,n); X,Y=np.meshgrid(xs,xs); V=np.stack([X,Y,g],-1).reshape(-1,3)
i=np.arange(n-1); a=(i[:,None]*n+i[None,:]).ravel(); F=np.stack([a,a+1,a+n+1,a+n],-1)
bm=bmesh.new(); vs=[bm.verts.new(v) for v in V.tolist()]; bm.verts.ensure_lookup_table()
fs=[bm.faces.new([vs[j] for j in f]) for f in F.tolist()]; uvset(bm,fs)
me=bpy.data.meshes.new("ground"); bm.to_mesh(me); bm.free()
mat=bpy.data.materials.new("ortho"); mat.use_nodes=True; nt=mat.node_tree; b=nt.nodes["Principled BSDF"]
t=nt.nodes.new("ShaderNodeTexImage"); t.image=bpy.data.images.load(W+"ortho_10cm.jpg"); t.interpolation='Cubic'
nt.links.new(t.outputs[0],b.inputs["Base Color"]); b.inputs["Roughness"].default_value=0.9
wall=bpy.data.materials.new("wall"); wall.use_nodes=True; wb=wall.node_tree.nodes["Principled BSDF"]; wb.inputs["Base Color"].default_value=(0.45,0.45,0.47,1); wb.inputs["Roughness"].default_value=0.85
me.materials.append(mat); bpy.context.scene.collection.objects.link(bpy.data.objects.new("ground",me))
# buildings
bm=bmesh.new(); roofs=[]
for B in json.load(open(W+"buildings.json")):
    rings=[B["ext"]]+B["holes"]; zr,zb=B["roof"],B["base"]-0.5
    pts=[[Vector((x,y,0)) for x,y in r] for r in rings]
    for tri in geometry.tessellate_polygon(pts):
        flat=[p for r in pts for p in r]
        f=bm.faces.new([bm.verts.new((flat[k].x,flat[k].y,zr)) for k in tri]); f.material_index=0; roofs.append(f)
    for r in rings:
        for k in range(len(r)):
            (x1,y1),(x2,y2)=r[k],r[(k+1)%len(r)]
            f=bm.faces.new([bm.verts.new((x1,y1,zb)),bm.verts.new((x2,y2,zb)),bm.verts.new((x2,y2,zr)),bm.verts.new((x1,y1,zr))]); f.material_index=1
bm.normal_update(); uvset(bm,roofs)
mb=bpy.data.meshes.new("bld"); bm.to_mesh(mb); bm.free(); mb.materials.append(mat); mb.materials.append(wall)
ob=bpy.data.objects.new("bld",mb); bpy.context.scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active=ob; ob.select_set(True)
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.remove_doubles(threshold=0.01); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode='OBJECT')
C.setup(out); bpy.ops.render.render(write_still=True); print("RENDER DONE",out)
