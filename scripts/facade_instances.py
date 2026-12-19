"""Reusable vertical walls in metres. Walk start to end with the exterior on the right."""
import math
import bpy
from mathutils import Vector


def palette_group(name, materials):
    """One unit box per finish, shared by every wall using this node group."""
    group = bpy.data.node_groups.new(name, "GeometryNodeTree")
    for direction in ("INPUT", "OUTPUT"):
        group.interface.new_socket(name="Geometry", in_out=direction, socket_type="NodeSocketGeometry")
    def node(kind, x, y):
        n = group.nodes.new(kind)
        n.location = (x,y)
        return n
    link = group.links.new
    src = node("NodeGroupInput", -550, 160)
    cube = node("GeometryNodeMeshCube", -810, -80)
    choices = node("GeometryNodeGeometryToInstance", -300, -60)
    # Multi-input links are prepended. Index zero selects the first finish.
    for i,mat in reversed(list(enumerate(materials))):
        finish = node("GeometryNodeSetMaterial", -570, -80-i*180)
        finish.inputs["Material"].default_value = mat
        link(cube.outputs["Mesh"],finish.inputs["Geometry"])
        link(finish.outputs["Geometry"],choices.inputs["Geometry"])
    parts = node("GeometryNodeInstanceOnPoints", 80, 160)
    parts.inputs["Pick Instance"].default_value = True
    link(src.outputs["Geometry"],parts.inputs["Points"])
    link(choices.outputs["Instances"],parts.inputs["Instance"])
    for key,kind,socket,y in [("finish","INT","Instance Index",-230),("span","FLOAT_VECTOR","Scale",-420)]:
        attr = node("GeometryNodeInputNamedAttribute",-150,y)
        attr.data_type = kind
        attr.inputs["Name"].default_value = key
        link(attr.outputs["Attribute"],parts.inputs[socket])
    dst = node("NodeGroupOutput",360,160)
    link(parts.outputs["Instances"],dst.inputs["Geometry"])
    group["finishes"] = [m.name for m in materials]
    return group


class Wall:
    """One point per part. X follows the baseline, Z is absolute, depth projects out."""
    def __init__(self, name, start, end, lower, upper):
        self.name = name
        self.origin = Vector((*start,0))
        along = Vector((*end,0))-self.origin
        self.width = along.length
        self.angle = math.atan2(along.y,along.x)
        self.lo,self.hi = lower,upper
        self.positions,self.spans,self.slots = [],[],[]
        if self.width<.01 or upper<=lower:
            raise ValueError(name)

    def box(self,slot,left,right,base,top,back,front):
        if not (-.001<=left<right<=self.width+.001 and
                self.lo-.001<=base<top<=self.hi+.001 and back<front):
            raise ValueError((self.name,left,right,base,top,back,front))
        self.positions.append(((left+right)/2,-(front+back)/2,(base+top)/2))
        self.spans.extend((right-left,front-back,top-base))
        self.slots.append(slot)

    def panels(self,columns,levels,glass,frame,cap,joint=.055,depth=.12,header=None):
        """A nonuniform grid with continuous mullions and rails between them."""
        for x in columns:
            a,b = max(0,x-joint/2),min(self.width,x+joint/2)
            self.box(frame,a,b,self.lo,self.hi,.004,depth+.045)
            self.box(cap,a+.004,b-.004,self.lo,self.hi,depth+.045,depth+.079)
        for a,b in zip(columns,columns[1:]):
            left,right = a+joint/2,b-joint/2
            for z in levels:
                self.box(frame,left,right,max(self.lo,z-.025),min(self.hi,z+.025),.012,depth+.023)
            for lo,hi in zip(levels,levels[1:]):
                slot = header if header is not None and hi==levels[-1] else glass
                self.box(slot,left+.002,right-.002,lo+.027,hi-.027,depth-.028,depth)

    def ribbons(self,left,right,levels,max_gap,glass,frame,cap,band=.09):
        """Only bridge consecutive measured rails where the span is supported."""
        for z in levels:
            self.box(frame,left,right,z-band/2,z+band/2,.012,.162)
            self.box(cap,left,right,z-.019,z+.019,.162,.209)
        for bottom,top in zip(levels,levels[1:]):
            if top-bottom<=max_gap:
                self.box(glass,left+.002,right-.002,bottom+band/2+.001,top-band/2-.001,.112,.14)

    def flush_glass(self,columns,levels,glazing,seal,slab,joint,depth,seed):
        """One solid per lite, recessed seals and shadow bands behind the glazing."""
        from random import Random
        rng = Random(seed)
        if not (0<joint<depth and depth>.047 and columns[0]==0
                and abs(columns[-1]-self.width)<.001):
            raise ValueError("Check facade dimensions")
        for x in columns:
            self.box(seal,max(0,x-joint/2),min(self.width,x+joint/2),
                     self.lo,self.hi,.002,depth-.006)
        for z in levels:
            self.box(slab,0,self.width,max(self.lo,z-.20),min(self.hi,z+.20),.001,.014)
        for x0,x1 in zip(columns,columns[1:]):
            left,right = x0+joint/2,x1-joint/2
            for z in levels:
                self.box(seal,left,right,z-joint/2,z+joint/2,.016,depth-.006)
            for a,b in zip(levels,levels[1:]):
                self.box(rng.choice(glazing),left,right,a+joint/2,b-joint/2,depth-.03,depth)

    def link(self,collection,group):
        if not self.slots or min(self.slots)<0 or max(self.slots)>=len(group["finishes"]):
            raise ValueError(self.name)
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.positions,[],[])
        mesh.attributes.new("span","FLOAT_VECTOR","POINT").data.foreach_set("vector",self.spans)
        mesh.attributes.new("finish","INT","POINT").data.foreach_set("value",self.slots)
        mesh.update()
        obj = bpy.data.objects.new(self.name,mesh)
        collection.objects.link(obj)
        obj.location = self.origin
        obj.rotation_euler.z = self.angle
        obj.modifiers.new("Shared facade parts","NODES").node_group = group
        return obj
