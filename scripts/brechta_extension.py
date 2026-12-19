"""Extend the saved Brechta study. Run in Blender on Praga_street.blend only."""
from pathlib import Path
import os
import sys
import time
import math
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
from road_tiles import read_links, terrain, corridor, strip
from praga_vehicles import Mesh
from praga_street import link, read, camera
from mathutils import Vector

OUT = ROOT/"output"
SC = bpy.context.scene
PILOT = "Brechta | paving, markings and lamps"
LIMITS = ((-37,-5),(81,215))
SOURCE = (3114,45114,22709,23029,16763)


class Extension:
    def __init__(self):
        centre, ground = terrain("zol")
        links = {r[0]:r for r in read_links(centre)}
        a,b = links[45114][1][[0,-1]]
        self.o = np.array([53.49,-3.58])
        self.u = (a-b)/np.linalg.norm(a-b)
        self.v = np.array([-self.u[1],self.u[0]])
        self.m = Mesh()
        self.faces = []
        self.t,axis,width,dtm = corridor([links[i] for i in SOURCE],self.o,self.u,ground,-37,215)
        # Photo-fitted offsets relative to the official 6 m carriageway.
        # Retain exactly the pilot cross section and slope at the two joins.
        distance = np.maximum(0,np.maximum(-5-self.t,self.t-81))
        blend = np.clip((distance-1)/10,0,1)
        blend = blend**2*(3-2*blend)
        self.z = (1-blend)*(-.411+.0042*self.t)+blend*dtm
        self.lo = (1-blend)*7.37+blend*(axis-width/2-2.1)
        self.hi = (1-blend)*15.40+blend*(axis+width/2-.06)
        # Parking tapers before the crossing at Namysłowska.
        self.lo += np.clip((-self.t-30)/4,0,1)*2.1
        self.mouths = []
        for fid,pts,w,level,name in links.values():
            if fid in SOURCE or level != "na powierzchni gruntu" or not w:
                continue
            for tip,nxt in ((pts[0],pts[1]),(pts[-1],pts[-2])):
                t = (tip-self.o)@self.u
                if not -37<t<215 or abs((tip-self.o)@self.v-np.interp(t,self.t,axis))>.15:
                    continue
                side = np.sign((nxt-tip)@self.v)
                self.mouths.append((t,side,w/2+.8))
        print("Side links",[(round(float(t),1),int(s)) for t,s,w in self.mouths])

    def at(self,t,d,h):
        return (*map(float,self.o+t*self.u+d*self.v),float(np.interp(t,self.t,self.z)+h))

    def band(self,a,b,d0,d1,h,slot):
        # Edges are offsets from the low or high kerb, or full-width profiles.
        if b<=a:
            return
        ts = np.r_[a,self.t[(self.t>a)&(self.t<b)],b]
        def edge(profile):
            ds = np.interp(ts,self.t,profile)
            return [self.at(t,d,h) for t,d in zip(ts,ds)]
        strip(self.m.verts,self.faces,edge(d0),edge(d1),slot)

    def path(self,a,b,side):
        kerb = self.hi if side>0 else self.lo
        width = 1.17 if side>0 else 1.85
        def band(x,y,h,slot):
            self.band(a,b,kerb+min(side*x,side*y),kerb+max(side*x,side*y),h,slot)
        band(.14,width,.144,11)
        band(-.04,.14,.155,1)
        # Vertical risers close pavement edges and both ends of each run.
        ts = np.r_[a,self.t[(self.t>a)&(self.t<b)],b]
        for off,h in ((-.04,.155),(width,.144)):
            edge = np.interp(ts,self.t,kerb)+side*off
            top = [self.at(t,d,h) for t,d in zip(ts,edge)]
            base = [self.at(t,d,-.08) for t,d in zip(ts,edge)]
            strip(self.m.verts,self.faces,base,top,1)
        for t in (a,b):
            k = np.interp(t,self.t,kerb)
            offsets = [k-.04*side,k+width*side]
            strip(self.m.verts,self.faces,[self.at(t,d,-.06) for d in offsets],
                  [self.at(t,d,.144) for d in offsets],1)
        # Paving joints are reserved for these near blocks.
        for t in np.arange(a+.8,b-.02,.8):
            self.band(t,t+.012,kerb+min(.15*side,width*side),
                      kerb+max(.15*side,width*side),.146,3)

    def transitions(self, mesh):
        # A short edge fade reveals the existing orthophoto on the ground
        # beneath each outgoing link. Leave the two pilot joins fully opaque.
        xy = np.array(self.m.verts)[:,:2]
        t,d = ((xy-self.o)@np.column_stack((self.u,self.v))).T
        alpha = np.minimum((t+37)/1.82,(215-t)/5.5)
        outside = np.maximum(np.interp(t,self.t,self.lo)-d,d-np.interp(t,self.t,self.hi))
        alpha = np.minimum(alpha,1-np.maximum(0,outside)/1.95)
        attr = mesh.attributes.new("street_coverage","FLOAT","POINT")
        attr.data.foreach_set("value",np.clip(alpha,0,1).astype(np.float32))
        asphalt = mesh.materials[0].copy()
        mesh.materials[0] = asphalt
        asphalt.name = "Brechta | asphalt at junctions"
        nt = asphalt.node_tree
        node = nt.nodes.new("ShaderNodeAttribute")
        node.attribute_name = attr.name
        nt.links.new(node.outputs["Fac"],nt.nodes["Principled BSDF"].inputs["Alpha"])

    def build(self):
        for a,b in LIMITS:
            self.band(a,b,self.lo,self.hi,0,0)
            for side in (-1,1):
                edge = self.hi if side>0 else self.lo
                self.band(a,b,edge+min(-.20*side,-.04*side),edge+max(-.20*side,-.04*side),.005,3)
                begin = a
                for t,s,r in sorted(self.mouths):
                    if s!=side or t+r<=a or t-r>=b:
                        continue
                    if t-r>begin:
                        self.path(begin,t-r,side)
                    start,end = max(a,t-r),min(b,t+r)
                    self.band(start,end,edge+min(0,side*1.95),edge+max(0,side*1.95),0,0)
                    begin = max(begin,end)
                if begin<b:
                    self.path(begin,b,side)
        # Only where markings are visible on the 2025 orthophoto.
        for a,b,side in ((93,125,-1),(136,157,-1),(168,192,-1),(92,125,1),(136,157,1)):
            d = self.lo+2.55 if side<0 else self.hi-2.43
            for t in np.arange(a,b-.56,1.035):
                self.band(t,t+.55,d,d+.14,.006,2)
        for a,b in ((-35,-32),(127.5,130.7)):
            for j in range(6):
                d = self.hi-5.8+j*.97
                self.band(a,b,d,d+.49,.008,2)
        for face,slot in self.faces:
            self.m.face(face,slot)
        pilot = bpy.data.objects[PILOT]
        mesh = self.m.finish("Brechta extensions",list(pilot.data.materials))
        if mesh.validate():
            raise ValueError("Invalid extension geometry")
        self.transitions(mesh)
        ob = link("Brechta | adjoining blocks",mesh,pilot.users_collection[0])
        ob["source"] = "BDOT10k SKJZ_L "+str(SOURCE)+", DTM, 2025 ortho. Estimated parking, kerbs, paths and markings."
        print("Added",len(mesh.vertices),"vertices",len(mesh.polygons),"faces, 1 mesh")

    def align(self):
        me = bpy.data.objects["ground"].data
        xyz = np.empty(3*len(me.vertices),np.float32)
        me.vertices.foreach_get("co",xyz)
        xyz = xyz.reshape(-1,3)
        t,d = ((xyz[:,:2]-self.o)@np.column_stack((self.u,self.v))).T
        lo,hi = [np.interp(t,self.t,v) for v in (self.lo,self.hi)]
        inside = ((t>=-38)&(t<=-5)) | ((t>=81)&(t<=216))
        mask = inside & (d>lo-2.7)&(d<hi+2.7)
        xyz[mask,2] = np.interp(t[mask],self.t,self.z)-.024
        me.vertices.foreach_set("co",xyz.ravel())
        me.update()
        cars = trees = 0
        for ob in bpy.data.collections["Broadleaf trees"].objects:
            t,d = (np.array(ob.location[:2])-self.o)@np.column_stack((self.u,self.v))
            if not any(a<t<b for a,b in LIMITS):
                continue
            l,h = [np.interp(t,self.t,v) for v in (self.lo,self.hi)]
            if l-2.7<d<h+2.7:
                ob.location = self.at(t,min(d,l-2.05) if d<(l+h)/2 else max(d,h+1.4),-.03)
                trees += 1
        for i,c in enumerate(read("cars")):
            ob = bpy.data.objects["car%d"%i]
            t,d = (np.array(ob.location[:2])-self.o)@np.column_stack((self.u,self.v))
            if not any(a<t<b for a,b in LIMITS):
                continue
            l,h = [np.interp(t,self.t,v) for v in (self.lo,self.hi)]
            if l-.25<d<h+.25:
                d = np.clip(d,l+1.17,h-1.20)
                ob.location = self.at(t,d,.003)
                slope = np.interp(t,self.t,np.gradient(self.z))
                ob.rotation_euler.y = -math.atan(slope)*math.cos(ob.rotation_euler.z-math.atan2(self.u[1],self.u[0]))
                cars += 1
        print("Ground vertices",int(mask.sum()),"cars",cars,"trees",trees)


def main():
    started = time.monotonic()
    if Path(bpy.data.filepath).name!="Praga_street.blend":
        raise ValueError("Start from Praga_street.blend")
    tag = os.environ["EXT_TAG"]
    shots = {"street":"Brechta | treetops","corner":"Brechta | balcony street","cars":"Brechta | parking"}
    tasks = [s for s in os.getenv("EXT_SHOTS","street,corner").split(",") if s]
    paths = {s:OUT/"renders"/(tag+"_"+s+".png") for s in tasks}
    blend = OUT/(tag+".blend")
    for path in [*paths.values(),blend]:
        if path.exists():
            raise FileExistsError(path)
    ext = Extension()
    ext.build()
    ext.align()
    if "blocks" in tasks:
        target = Vector(ext.at(89,11,0))
        eye = Vector(ext.at(89,-80,175))
        view = camera("Brechta | adjoining blocks",eye,target,40)
        view.data.type = "ORTHO"
        view.data.ortho_scale = 278
        shots["blocks"] = view.name
    SC.render.filepath = str(OUT/"renders"/(tag+"_work.png"))
    if os.getenv("EXT_SAVE")=="1":
        bpy.ops.wm.save_as_mainfile(filepath=str(blend),compress=True,relative_remap=False)
    pref = bpy.context.preferences.addons["cycles"].preferences
    pref.compute_device_type = "CUDA"
    pref.get_devices()
    for dev in pref.devices:
        dev.use = dev.type=="CUDA"
    SC.render.resolution_x = int(os.getenv("EXT_RES","960"))
    SC.render.resolution_y = SC.render.resolution_x*9//16
    SC.render.resolution_percentage = 100
    SC.cycles.samples = int(os.getenv("EXT_SPP","8"))
    for s,path in paths.items():
        SC.camera = bpy.data.objects[shots[s]]
        SC.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
    print("Elapsed seconds",round(time.monotonic()-started,1))


if __name__=="__main__":
    main()
