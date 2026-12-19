"""Candidate A: LiDAR DSM (0.5 m) mesh textured with 5 cm orthophoto (10 cm JPEG). Run: blender -b -P this.py -- out.png"""
import bpy, numpy as np, sys, os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import blender_common as C
out=sys.argv[sys.argv.index("--")+1]; NEUTRAL_WALLS=("neutral" in sys.argv)
W="D:/QGIS/flight_animation/data/work/"
bpy.ops.wm.read_factory_settings(use_empty=True)
z=np.load(W+"dsm_05.npy"); n=z.shape[0]; h=350.0; s=2*h/n
xs=-h+(np.arange(n)+0.5)*s
X,Y=np.meshgrid(xs,xs)
V=np.stack([X,Y,z],-1).reshape(-1,3).astype("float32")
i=np.arange(n-1); a=(i[:,None]*n+i[None,:]).ravel()
F=np.stack([a,a+1,a+n+1,a+n],-1).astype("int32")
me=bpy.data.meshes.new("dsm"); me.vertices.add(len(V)); me.vertices.foreach_set("co",V.ravel())
me.loops.add(F.size); me.loops.foreach_set("vertex_index",F.ravel())
me.polygons.add(len(F)); me.polygons.foreach_set("loop_start",np.arange(0,F.size,4,dtype="int32")); me.polygons.foreach_set("loop_total",np.full(len(F),4,dtype="int32"))
me.update(); me.validate()
uv=me.uv_layers.new(name="uv"); UV=np.stack([(V[:,0]+h)/(2*h),(V[:,1]+h)/(2*h)],-1)[F.ravel()].astype("float32"); uv.data.foreach_set("uv",UV.ravel())
ob=bpy.data.objects.new("dsm",me); bpy.context.scene.collection.objects.link(ob)
m=bpy.data.materials.new("ortho"); m.use_nodes=True; nt=m.node_tree; bsdf=nt.nodes["Principled BSDF"]
t=nt.nodes.new("ShaderNodeTexImage"); t.image=bpy.data.images.load(W+"ortho_10cm.jpg"); t.interpolation='Cubic'
nt.links.new(t.outputs[0],bsdf.inputs["Base Color"]); bsdf.inputs["Roughness"].default_value=0.9
me.materials.append(m)
if NEUTRAL_WALLS:
    m2=bpy.data.materials.new("wall"); m2.use_nodes=True; b2=m2.node_tree.nodes["Principled BSDF"]; b2.inputs["Base Color"].default_value=(0.62,0.62,0.64,1); b2.inputs["Roughness"].default_value=0.85
    me.materials.append(m2)
    zz=V[:,2][F]; steep=(zz.max(1)-zz.min(1))>1.2
    me.polygons.foreach_set("material_index",steep.astype("int32")); print("wall faces %",round(steep.mean()*100,1))
C.setup(out); bpy.ops.render.render(write_still=True); print("RENDER DONE",out)
