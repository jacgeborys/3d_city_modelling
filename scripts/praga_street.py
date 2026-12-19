"""Build the Brechta street study from the saved Praga pilot, in Blender 5.2."""
import bpy
import sys
import os
import json
import random
import math
from pathlib import Path
import numpy as np
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from praga_vehicles import Mesh, replace
from blender_cars import _mat

DATA=ROOT/"data/work/zol"
OUT=ROOT/"output"
SC=bpy.context.scene
ENV=os.environ
def read(name):
    return json.loads((DATA/(name+".json")).read_text(encoding="utf-8"))


def link(name,me,col):
    ob=bpy.data.objects.new(name,me)
    col.objects.link(ob)
    return ob


def surface(name,base,rough,fine=46,grain=.021,contrast=.34):
    m=_mat(name,base,rough)
    nt=m.node_tree
    bs=nt.nodes["Principled BSDF"]
    bs.inputs["Specular IOR Level"].default_value=.28
    geo=nt.nodes.new("ShaderNodeNewGeometry")
    def noise(scale):
        n=nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value=scale
        n.inputs["Detail"].default_value=4
        nt.links.new(geo.outputs["Position"],n.inputs["Vector"])
        return n.outputs["Fac"]
    b=nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value=.47
    b.inputs["Distance"].default_value=grain
    nt.links.new(noise(fine),b.inputs["Height"])
    nt.links.new(b.outputs[0],bs.inputs["Normal"])
    mult=nt.nodes.new("ShaderNodeMath")
    mult.operation='MULTIPLY'
    nt.links.new(noise(.44),mult.inputs[0])
    nt.links.new(noise(6),mult.inputs[1])
    ramp=nt.nodes.new("ShaderNodeValToRGB")
    for e,sgn in zip(ramp.color_ramp.elements,(-1,1)):
        e.position=.25+sgn*.17
        e.color=(*[x*(1+sgn*contrast) for x in base],1)
    nt.links.new(mult.outputs[0],ramp.inputs[0])
    nt.links.new(ramp.outputs[0],bs.inputs["Base Color"])
    return m


class Brechta:
    # Orthonormal frame of the BDOT10k SKJZ_L link, station zero at the
    # perpendicular through the start of the slab. Crossfall measured on ortho.
    def __init__(self):
        a,b=Vector((66.05,-9.50)),Vector((3.06,-59.60))
        self.u=(b-a).normalized()
        self.v=Vector((-self.u.y,self.u.x))
        self.o=Vector((53.49,-3.58))
        self.angle=math.atan2(self.u.y,self.u.x)
        self.col=bpy.data.collections.new("Brechta | public realm")
        SC.collection.children.link(self.col)
        self.m=Mesh()
        self.rng=random.Random(236)
        self.parked=0

    def point(self,t,d,h=0):
        p=self.o+float(t)*self.u+float(d)*self.v
        return Vector((p.x,p.y,self.grade(t)+h))

    @staticmethod
    def grade(t):
        return -.411+.0042*t

    def local(self,pt):
        offset=Vector(pt[:2])-self.o
        return offset.dot(self.u),offset.dot(self.v)

    def park(self,ob,c):
        t,d=self.local(ob.location)
        if -3<t<80 and 6.9<d<15.65 and abs(math.cos(c["hd"]-self.angle))>.92:
            # Detection gives an unoriented axis. Near and far rows face opposite
            # ways for visual variety. Nudge away from kerbs on the two margins.
            d=max(8.54,min(14.20,d))
            angle=self.angle+.12*math.asin(math.sin(c["hd"]-self.angle))
            if d<10:
                angle+=math.pi
            ob.rotation_euler=(0,-math.atan(.0042)*math.cos(angle-self.angle),angle)
            ob.location=self.point(t,d,.003)
            self.parked+=1

    def slab(self,t0,t1,d0,d1,h,mat,depth=0):
        xy=((t0,d0),(t1,d0),(t1,d1),(t0,d1))
        ring=self.m.points([self.point(t,d,h) for t,d in xy])
        self.m.face(ring,mat)
        if depth:
            base=self.m.points([self.point(t,d,h-depth) for t,d in xy])
            self.m.strip(base,ring,mat,False)

    def flatten(self):
        # Regrade just the surface under the modelled corridor in the derived scene.
        me=bpy.data.objects["ground"].data
        xyz=np.empty(len(me.vertices)*3,np.float32)
        me.vertices.foreach_get("co",xyz)
        xyz=xyz.reshape(-1,3)
        xy=xyz[:,:2]-np.array(self.o)
        t,d=xy@np.array(self.u),xy@np.array(self.v)
        mask=(t>=-6)&(t<=82)&(d>-1.2)&(d<20)
        xyz[mask,2]=self.grade(t[mask])-.025
        me.vertices.foreach_set("co",xyz.ravel())
        me.update()
        for ob in bpy.data.collections["Broadleaf trees"].objects:
            t,d=self.local(ob.location)
            if -5<t<81 and 2.4<d<20:
                ob.location=self.point(t,max(d,16.58) if d>10 else d,.16)

    def street(self):
        self.flatten()
        mats=[surface("Aggregate • asphalt",(.077,.078,.081),.86,91,.007,.47),
              surface("Granite • kerb",(.37,.354,.322),.75),
              surface("Thermoplastic • ivory",(.67,.654,.564),.68,27,.005,.23),
              surface("Stone dust",(.129,.123,.114),.9),
              surface("Grass verge",(.093,.143,.037),.92,24,.04,.65),
              _mat("Drain • cast iron",(.045,.047,.048),.59,Metallic=.45),
              _mat("Galvanised steel",(.235,.242,.24),.4,Metallic=.67),
              _mat("Lamp diffuser",(.67,.676,.62),.38),
              _mat("Shadow gaps",(.009,.011,.012),.8)]
        for factor in (.84,.94,1,1.08):
            mats.append(surface("Paving %.2f"%factor,tuple(factor*x for x in (.31,.292,.263)),.82,57,.007,.22))
        self.slab(-5,81,7.37,15.4,0,0,.07)
        self.slab(-5,81,-.92,5.62,.148,4,.24)
        self.slab(-5,81,-.90,1.02,.16,3,.04)
        for i in range(-5,81):
            self.slab(i,i+.99,-.92,1.01,.176,self.rng.randrange(9,13),.017)
        self.slab(-5,69.8,16.53,19.74,.158,4,.22)
        self.slab(-5,81,5.52,7.37,.132,3,.18)
        self.slab(-5,69.8,15.4,16.57,.132,3,.18)
        for t in range(-5,81):
            self.slab(t,t+.994,7.23,7.415,.155,1,.21)
            if t<69:
                self.slab(t,t+.994,15.355,15.54,.155,1,.21)
            for d in (7.42,15.19):
                self.slab(t,t+.994,d,d+.16,.007,3)
        for i in range(-9,146):
            t=i*.55
            for k in range(3):
                d=5.56+k*.555
                self.slab(t,t+.543,d,d+.548,.148,self.rng.randrange(9,13),.017)
            if t<69.4:
                for k in range(2):
                    d=15.55+k*.498
                    self.slab(t,t+.543,d,d+.49,.148,self.rng.randrange(9,13),.017)
        # Measured 0.55 m dashes and parking zone limits. No centre line.
        for d,end in ((9.923,69.7),(12.97,68.6)):
            for t in np.arange(-3,end,1.035):
                self.slab(t,t+.55,d,d+.149,.006,2)
        for i in range(3):
            t=69.32+i*.42
            self.m.face(self.m.points([self.point(t+x,d,.006) for x,d in
                         ((0,13.2),(.17,13.2),(-.95,15.13),(-1.12,15.13))]),2)
        for t in (3.4,28.5,53.6,76.4):
            for d in (7.48,14.95):
                self.slab(t,t+.52,d,d+.32,.012,5)
                for i in range(9):
                    self.slab(t+.04+i*.052,t+.065+i*.052,d+.032,d+.288,.015,8)
        for t in (7,35,63):
            p=self.point(t,11.67,.008)
            self.m.face(self.m.points([p+Vector((.32*math.cos(a),.32*math.sin(a),0))
                                      for a in np.arange(0,6.28,math.pi/18)]),5)
            for i in range(-3,4):
                self.slab(t-.194,t+.194,11.66+i*.06,11.68+i*.06,.011,8)
        for t in (8,35,69):
            def pole(d,z,dd,zz,r,slot):
                self.m.bar(self.point(t,d,z),self.point(t,dd,zz),r,slot,12)
            pole(16.85,.13,16.85,.82,.114,5)
            pole(16.85,.18,16.85,6.76,.069,6)
            pole(16.85,6.74,16.48,7.12,.049,6)
            pole(16.48,7.12,15.02,7.37,.046,6)
            self.m.oval(*self.point(t,14.94,7.35),.235,.41,.109,5)
            self.m.oval(*self.point(t,14.94,7.305),.21,.38,.093,7)
        link("Brechta | paving, markings and lamps",self.m.finish("Road profile",mats),self.col)
        self.greenery()

    def greenery(self):
        mats=[_mat("Hedge %d"%i,c,.83) for i,c in enumerate(
            ((.038,.081,.017),(.054,.103,.022),(.071,.13,.024),(.104,.154,.026)))]
        m=Mesh()
        rnd=self.rng.uniform
        for a,b,d in [(2,69.5,4.99),(71.5,80,4.99),(-3,68.8,16.99)]:
            for t in np.arange(a,b,.3):
                h=.87+.065*math.sin(1.7*t)+rnd(-.035,.035)
                m.oval(*self.point(t,d,.55),.27,.32,.346,0,7)
                for _ in range(142):
                    y=rnd(-.402,.402)
                    z=rnd(.22,h+.055) if abs(y)>.3 else h+rnd(-.074,.12)
                    x=t+rnd(-.19,.19)
                    if t-a<.12 or b-t<.32:
                        z=rnd(.20,h+.09)
                        x=t+(-.24 if t-a<.12 else .24)
                    p=self.point(x,d+y,z)
                    u=Vector((rnd(-.07,.07),rnd(-.07,.07),rnd(-.055,.075)))
                    v=Vector((rnd(-.06,.06),rnd(-.06,.06),rnd(-.04,.045)))
                    m.face(m.points((p-u,p+v,p+u,p-v)),self.rng.randrange(4))
        link("Brechta | clipped hedges",m.finish("Leaves",mats),self.col)


def camera(name,eye,target,lens):
    ob=SC.camera.copy()
    ob.data=SC.camera.data.copy()
    ob.name=name
    SC.collection.objects.link(ob)
    ob.location=eye
    ob.rotation_euler=(target-eye).to_track_quat("-Z","Y").to_euler()
    ob.data.lens=lens
    ob.data.clip_start=.08
    return ob


def main():
    tag=ENV.get("STREET_TAG","Brechta")
    blend=OUT/(ENV["STREET_SAVE"]+".blend") if ENV.get("STREET_SAVE") else None
    if blend and blend.exists():
        raise FileExistsError(blend)
    pref=bpy.context.preferences.addons['cycles'].preferences
    pref.compute_device_type='CUDA'
    pref.get_devices()
    for dev in pref.devices:
        dev.use=dev.type=="CUDA"
    road=Brechta()
    sun=bpy.data.objects["Morning"]
    sun.rotation_euler=Vector((-.927,-.361,-.73)).to_track_quat("-Z","Y").to_euler()
    sun.data.energy=19
    sun.data.angle=math.radians(1.95)
    SC.view_settings.exposure=-2.11
    views={"overview":SC.camera,
           "street":camera("Brechta | treetops",road.point(86,16.3,18),road.point(47,6.4,6),38),
           "cars":camera("Brechta | parking",road.point(48,11.7,2.25),road.point(62,11.7,1.68),38),
           "kerb":camera("Brechta | kerb",road.point(71.1,5.84,2.13),road.point(63,10.1,.94),34),
           "corner":camera("Brechta | balcony street",road.point(5,12,6.8),road.point(36,6.4,6),34),
           "row":camera("Brechta | estate cars",road.point(30,11.9,1.79),road.point(42,9.25,1.51),36)}
    if ENV.get("BRECHTA")=="1":
        views["bays"]=camera("Praga | paired loggias",Vector((-12,-9,48)),Vector((-60,77,12)),40)
        views["court"]=camera("Praga | courtyard",Vector((114,105,43)),Vector((44,47,10)),40)
        SC["scope"]="Four fitted facades. Other buildings mostly generic. Vehicle types and street fixtures are illustrative."
    if not ENV.get("STREET_CONTROL"):
        replace(read("cars"),road,[c.location.copy() for c in views.values()])
        road.street()
    print("Cars fitted on pilot link",road.parked)
    w=int(ENV.get("STREET_RES",960))
    SC.render.resolution_x=w
    SC.render.resolution_y=w*9//16
    SC.cycles.samples=int(ENV.get("STREET_SPP","10"))
    for shot in ENV.get("STREET_SHOTS","cars,street").split(","):
        if shot == "roof_test":
            from praga_atlas import BLOCK
            target,offset,width=BLOCK
            views[shot]=camera("Praga | roof check",target+offset,target,41)
            views[shot].data.type="ORTHO"
            views[shot].data.ortho_scale=width
            SC.world.mist_settings.start=350
        SC.camera=views[shot]
        SC.render.filepath=str(OUT/"renders"/(tag+"_"+shot+".png"))
        bpy.ops.render.render(write_still=True)
    if blend:
        SC.camera=views["street"]
        SC.render.filepath="//renders/Brechta_work.png"
        SC["street"]="Brechta • SKJZ_L 45114 with photo-fitted parking, inferred sidewalks and generic fixtures"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend),compress=True)

if __name__=="__main__":
    main()
