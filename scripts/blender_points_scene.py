"""Candidate D: LiDAR point cloud coloured from the 5 cm orthophoto, rendered as small discs (Geometry Nodes Mesh to Points)."""
import bpy, numpy as np, sys, os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import blender_common as C
out=sys.argv[sys.argv.index("--")+1]; P="D:/QGIS/flight_animation/data/work/points_rgb_dec3.ply"
bpy.ops.wm.read_factory_settings(use_empty=True)
raw=open(P,"rb").read(); k=raw.index(b"end_header\n")+11
a=np.frombuffer(raw,dtype=[("x","<f8"),("y","<f8"),("z","<f8"),("r","<u2"),("g","<u2"),("b","<u2")],offset=k)
print("points",len(a),"rgb max",a["r"].max())
xyz=np.stack([a["x"],a["y"],a["z"]],-1).astype("float32"); sc=255.0 if a["r"].max()<=255 else 65535.0
col=np.stack([a["r"],a["g"],a["b"]],-1).astype("float32")/sc; col=np.concatenate([col**2.2,np.ones((len(a),1),"float32")],-1)
me=bpy.data.meshes.new("pts"); me.vertices.add(len(xyz)); me.vertices.foreach_set("co",xyz.ravel())
at=me.attributes.new("col","FLOAT_COLOR","POINT"); at.data.foreach_set("color",col.ravel())
ob=bpy.data.objects.new("pts",me); bpy.context.scene.collection.objects.link(ob)
m=bpy.data.materials.new("pc"); m.use_nodes=True; nt=m.node_tree; b=nt.nodes["Principled BSDF"]; an=nt.nodes.new("ShaderNodeAttribute"); an.attribute_name="col"
nt.links.new(an.outputs["Color"],b.inputs["Base Color"]); b.inputs["Roughness"].default_value=0.9
g=bpy.data.node_groups.new("pc","GeometryNodeTree"); g.interface.new_socket("Geometry",in_out="INPUT",socket_type="NodeSocketGeometry"); g.interface.new_socket("Geometry",in_out="OUTPUT",socket_type="NodeSocketGeometry")
i=g.nodes.new("NodeGroupInput"); mp=g.nodes.new("GeometryNodeMeshToPoints"); mp.inputs["Radius"].default_value=0.22; sm=g.nodes.new("GeometryNodeSetMaterial"); sm.inputs["Material"].default_value=m; o=g.nodes.new("NodeGroupOutput")
g.links.new(i.outputs[0],mp.inputs["Mesh"]); g.links.new(mp.outputs["Points"],sm.inputs["Geometry"]); g.links.new(sm.outputs[0],o.inputs[0])
md=ob.modifiers.new("gn","NODES"); md.node_group=g
C.setup(out); bpy.ops.render.render(write_still=True); print("RENDER DONE",out)
