"""Which 3 m cells carry a hand-made building: run in Blender on output/t_city.blend, writes data/work/city/hand.npz for city_rank.py."""
import bpy, numpy as np, collections
G=collections.defaultdict(set); skip=("City |","Real |","Fix |","Ground |","Street |","Fly |","Special |","Karowa","Beyond")
for o in bpy.data.objects:
    if o.type!="MESH" or not len(o.data.vertices) or o.name.startswith(skip) or "prototype" in o.name or "Zones" in o.name: continue
    a=np.empty(len(o.data.vertices)*3,np.float32); o.data.vertices.foreach_get("co",a); M=np.array(o.matrix_world); a=a.reshape(-1,3)@M[:3,:3].T+M[:3,3]
    if len(a)>4e6: print("big",o.name,len(a)); continue
    G[o.name].update(map(tuple,np.unique(np.floor((a[:,:2]+2600)/3).astype(int),axis=0)))
names=sorted(G); rows=[(i,*c) for i,n in enumerate(names) for c in G[n]]; np.savez("D:/QGIS/flight_animation/data/work/city/hand.npz",cells=np.array(rows),names=np.array(names)); print("HAND",len(names),"objects",len(rows)); print("NAMES",names)
