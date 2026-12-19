"""Inferred facade details in BDOT edge coordinates, optional daylight variant."""
import math
import bpy
from mathutils import Vector
from onz_blocks import finish, clear_roof


class Relief:
    def __init__(self):
        self.v, self.f, self.slots = [], [], []
        self.ids = set()
        self.windows = self.units = 0

    def select(self, fid, outline, courses):
        if fid == 40260 or (courses >= 6 and any(-420<x<780 and -440<y<780 for x,y in outline)):
            self.ids.add(fid)
            return True
        return False

    def frame(self, x,y,X,Y):
        length=math.hypot(X-x,Y-y)
        u,v=(X-x)/length,(Y-y)/length
        def box(a,b,d,e,z,h,slot):
            n=len(self.v)
            for level in (z,h):
                for s,t in ((a,e),(b,e),(b,d),(a,d)):
                    self.v.append((x+s*u+t*v,y+s*v-t*u,level))
            self.f.extend([(n+3,n+2,n+1,n),(n+4,n+5,n+6,n+7)])
            for j in range(4):
                k=(j+1)%4
                self.f.append((n+j,n+k,n+k+4,n+j+4))
            self.slots.extend([slot]*6)
        return length,box

    def roof(self,fid,rings,top):
        ring=rings[0]
        edges=zip(ring,ring[1:]+ring[:1])
        x,y,X,Y=max(((x,y,X,Y) for (x,y),(X,Y) in edges),key=lambda p:math.dist(p[:2],p[2:]))
        if (X-x)*(sum(b for a,b in ring)/len(ring)-y)<(Y-y)*(sum(a for a,b in ring)/len(ring)-x):
            x,y,X,Y=X,Y,x,y
        L,box=self.frame(x,y,X,Y)
        if L<12:
            return
        for frac in ((.24,.72) if L>39 else (.47,)):
            s=L*frac
            for t in (7,5,10):
                if clear_roof(x+(s*(X-x)-t*(Y-y))/L,y+(s*(Y-y)+t*(X-x))/L,rings,3.8):
                    h=top+1.25+.3*(fid%4)
                    box(s-3,s+3,-t-1.9,-t+1.9,top-.05,h,3)
                    box(s-3.1,s+3.1,-t-2,-t+2,h,h+.19,0)
                    for i in (-2,0,2):
                        box(s+i-.62,s+i+.62,-t-.75,-t+.75,h+.19,h+.35,2)
                    self.units+=1
                    break

    def edge(self,fid,x,y,X,Y,base,top,rows,pitch,bays):
        L,box=self.frame(x,y,X,Y)
        if L<.45:
            return
        if fid==40260:
            box(0,L,-.3,.55,top-.78,top,1)
            box(0,L,-.18,.27,top-1.55,top-.79,3)
            box(0,L,-.12,.34,base+6.6,base+7.1,1)
            if L<1.6:
                return
            n=max(1,round(L/3.5))
            w=L/n
            for i in range(n):
                s=(i+.5)*w
                box(s-.29*w,s+.29*w,0,.13,base+.5,base+6.5,2)
                for j in range(5):
                    z=base+7.35+j*(top-base-9)/5
                    box(s-.24*w,s+.24*w,0,.11,z,z+(top-base-9)*.145,2)
                self.windows+=6
                box(s-.48*w,s-.35*w,-.08,.51,base+7.1,top-1.6,1)
                box(s-.49*w,s-.33*w,-.08,.76,base,base+6.6,1)
            return
        box(0,L,-.28,.14,top-.44,top+.23,0)
        if L<8:
            return
        box(0,L,-.06,.22,base+pitch,base+pitch+.32,3)
        w=L/bays
        for i in range(0,bays,3+fid%3):
            s=i*w
            box(s,s+.32,-.05,.24,base+pitch,top-.44,0)
        if L>19 and rows>=8:
            for j in range(1,rows):
                z=base+j*pitch
                box(0,L,-.03,.22,z-.07,z+.13,0)
                if fid%3:
                    for i in range(1,bays-1,5):
                        a=i*w
                        box(a,a+w,-.03,.96,z,z+.16,0)
                        box(a,a+w,.84,.96,z+.16,z+.95,4)
                        box(a,a+w,.81,1,z+.95,z+1.06,0)

    def flush(self,scene):
        data=bpy.data.meshes.new("Warsaw | Architectural relief")
        data.from_pydata(self.v,[],self.f)
        for label,c in [('cast concrete',(.48,.49,.5)),('sandstone',(.48,.405,.32)),
                        ('recess',(.044,.059,.084)),('flashing',(.19,.2,.225)),('rail',(.13,.18,.22))]:
            data.materials.append(finish("Relief "+label,c,.67))
        data.polygons.foreach_set('material_index',self.slots)
        data.update()
        obj=bpy.data.objects.new(data.name,data)
        scene.collection.objects.link(obj)
        obj["Source"]="Inferred bays, bands, balconies and equipment on existing footprint edges."
        scene["Relief faces"]=len(self.f)
        scene["Relief counts"]=f"{len(self.ids)} footprints, {self.windows} wing openings, {self.units} roof groups"
        print("Details",scene["Relief counts"],flush=True)


def lighting(scene,cam):
    sun=scene.objects["Morning"]
    sun.rotation_euler=Vector((.44,.88,-.78)).to_track_quat("-Z","Y").to_euler()
    sun.data.color=(1,.855,.7)
    sun.data.energy=3.85
    sun.data.angle=.045
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value=.73
    cam.data.lens *= .94
    cam.data.shift_y=.034
    scene["Comparison"]="Late afternoon, reference lens shortened 6% and shifted vertically for spire."
    for mat in bpy.data.materials:
        if mat.name.startswith("Context | Inferred facade"):
            mix=next(n for n in mat.node_tree.nodes if n.type=="MIX_RGB")
            c=mix.inputs[1].default_value
            c[:]=(.78*c[0],.81*c[1],.88*c[2],1)
        if mat.name in ("Palace | Limestone","Palace | Trim"):
            c=mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value
            c[:]=(.68*c[0],.7*c[1],.76*c[2],1)
