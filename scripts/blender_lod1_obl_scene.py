"""Candidate C2 (C + facades sampled from oblique mosaics via relief displacement). Based on C: LiDAR-derived LoD1 buildings (footprint extruded to measured roof height) + DTM ground, real ortho on roofs/ground, neutral walls."""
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
K={"N":(1.2,0,1),"E":(1.0,1,0),"S":(0.84,0,-1),"W":(0.84,-1,0)}   # k, ux, uy = roof shift per m height, direction away from camera
OBL=os.environ.get("OBL_PREFIX","obl2018_"); wm={}
for d in "NESW":
    mt=bpy.data.materials.new("wall"+d); mt.use_nodes=True; nn=mt.node_tree; bb=nn.nodes["Principled BSDF"]
    ti=nn.nodes.new("ShaderNodeTexImage"); ti.image=bpy.data.images.load(W+OBL+d+".jpg"); ti.extension='EXTEND'; ti.interpolation='Cubic'
    nn.links.new(ti.outputs[0],bb.inputs["Base Color"]); bb.inputs["Roughness"].default_value=0.85; wm[d]=mt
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
    zbase=B["base"]
    for ri,r in enumerate(rings):
        area=sum(r[k][0]*r[(k+1)%len(r)][1]-r[(k+1)%len(r)][0]*r[k][1] for k in range(len(r)))/2; sg=1 if area>0 else -1
        if ri>0: sg=-sg
        for k in range(len(r)):
            (x1,y1),(x2,y2)=r[k],r[(k+1)%len(r)]; L=((x2-x1)**2+(y2-y1)**2)**.5
            if L<0.05: continue
            nx,ny=sg*(y2-y1)/L,-sg*(x2-x1)/L
            d=min(K,key=lambda q:nx*K[q][1]+ny*K[q][2]); kk,ux,uy=K[d]
            vs=[(x1,y1,zb),(x2,y2,zb),(x2,y2,zr),(x1,y1,zr)]
            f=bm.faces.new([bm.verts.new(v) for v in vs]); f.material_index="NESW".index(d)+1
            uvl=bm.loops.layers.uv.verify()
            for l in f.loops:
                v=l.vert.co; zz=max(0.0,v.z-zbase); l[uvl].uv=((v.x+kk*zz*ux+500)/1000.0,(v.y+kk*zz*uy+500)/1000.0)
bm.normal_update(); uvset(bm,roofs)
mb=bpy.data.meshes.new("bld"); bm.to_mesh(mb); bm.free(); mb.materials.append(mat)
for d in 'NESW': mb.materials.append(wm[d])
ob=bpy.data.objects.new("bld",mb); bpy.context.scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active=ob; ob.select_set(True)
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.remove_doubles(threshold=0.01); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode='OBJECT')
C.setup(out); bpy.ops.render.render(write_still=True); print("RENDER DONE",out)
