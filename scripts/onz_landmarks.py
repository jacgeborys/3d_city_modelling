"""Spektrum, WFC and SKYSAWA, rebuilt on a copy of the Q22 September still.
Coordinates are in metres above the ONZ local datum. See Spektrum_WFC_fit.json.
"""
from pathlib import Path
import math
import json
import bpy
import bmesh
from mathutils import Vector
from onz_q22 import Assembly, Wall, Z, surface

TAG="ONZ | December landmarks"
TAU=math.tau


def materials(folder):
    items={}
    def add(key,color,rough=.39,metal=.28,glow=0):
        m=surface(key,color,rough,metal,glow)
        m.name=TAG+" | "+key
        items[key]=m
        return m
    add("rail",(.42,.47,.49),.25,.58)
    add("fin",(.19,.254,.277),.29,.56)
    add("rim",(.56,.60,.59),.31,.4)
    add("steel",(.12,.154,.18),.34,.64)
    add("gasket",(.012,.019,.027),.49,.18)
    add("stone",(.39,.425,.416),.5,.18)
    add("stoneShade",(.255,.292,.302),.52,.21)
    add("blue",(.064,.142,.173),.23,.43)
    add("deep",(.02,.049,.066),.23,.38)
    add("blind",(.23,.24,.231),.62,.08,.075)
    add("daylight",(.63,.655,.51),.47,.05,.64)
    add("terrace",(.17,.135,.109),.66,.08)
    add("deck",(.139,.15,.154),.67,.05)
    add("concrete",(.40,.389,.353),.62,.08)
    add("cap",(.48,.50,.475),.51,.18)
    add("beacon",(.63,.036,.014),.31,.08,.64)
    for key in ("deck","terrace","concrete","cap","stone"):
        tree=items[key].node_tree
        p=tree.nodes["Principled BSDF"]
        xyz=tree.nodes.new("ShaderNodeTexCoord")
        n=tree.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value=.21 if key!="stone" else .45
        n.inputs["Detail"].default_value=4.8
        tint=tree.nodes.new("ShaderNodeValToRGB")
        rgb=p.inputs["Base Color"].default_value[:3]
        for item,amount in zip(tint.color_ramp.elements,(.63,1.31) if key!="stone" else (.84,1.15)):
            item.color=(*(c*amount for c in rgb),1)
        tree.links.new(xyz.outputs["Object"],n.inputs[0])
        tree.links.new(n.outputs["Fac"],tint.inputs[0])
        tree.links.new(tint.outputs[0],p.inputs["Base Color"])
    for name in ("SpektrumW","SpektrumS","WFCnorth","WFCsouth","SKYSAWA_W","SKYSAWA_S"):
        m=add(name,(.05,.08,.1),.6,.08,.48)
        t=m.node_tree
        n=t.nodes.new("ShaderNodeTexImage")
        n.image=bpy.data.images.load(str(folder/(name+"_office_z21.png")))
        n.image.pack()
        p=t.nodes["Principled BSDF"]
        for socket in ("Base Color","Emission Color"):
            t.links.new(n.outputs[0],p.inputs[socket])
    for key,frac,color in (
            ("a",.29,(.48,.63,.694)),("b",.38,(.46,.63,.705)),
            ("c",.46,(.46,.64,.69)),("d",.52,(.51,.67,.68)),
            ("turquoise",.48,(.34,.675,.69)),("screen",.27,(.45,.82,.814))):
        m=add(key,color,.093,1.)
        t=m.node_tree
        clear=t.nodes.new("ShaderNodeBsdfTransparent")
        clear.inputs[0].default_value=(.82,.91,.94,1)
        mix=t.nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value=frac
        t.links.new(clear.outputs[0],mix.inputs[1])
        t.links.new(t.nodes["Principled BSDF"].outputs[0],mix.inputs[2])
        t.links.new(mix.outputs[0],t.nodes["Material Output"].inputs[0])
    return items


class Parts(Assembly):
    def commit(self,name,note):
        obj=self.finish()
        obj.name=obj.data.name=name
        obj["evidence"]=note
        obj["inferred"]="Regularized glazing pitch and levels, joints, colours, office depth, mechanical screens and roof details."
        obj["lites"]=self.count
        return obj

    def tri(self,key,a,b,c):
        i=len(self.points)
        self.points.extend((tuple(a),tuple(b),tuple(c)))
        self.faces.append((i,i+1,i+2))
        self.uv.extend(((0,0),(1,0),(1,1)))
        self.ids.append(self.slots[key])

    def disk(self,func,r,z,material,n=80):
        a=func(0,0,z)
        for i in range(n):
            self.tri(material,a,func(r,i*TAU/n,z),func(r,(i+1)*TAU/n,z))

    def band(self,func,r,z0,z1,material,n=80,start=0,end=TAU):
        for i in range(n):
            a=start+(end-start)*i/n
            b=start+(end-start)*(i+1)/n
            self.quad(material,func(r,a,z0),func(r,b,z0),func(r,b,z1),func(r,a,z1))

    def ring(self,func,r,z,key,width=.12,n=80):
        for i in range(n):
            self.beam(key,func(r,i*TAU/n,z),func(r,(i+1)*TAU/n,z),width)

    def wall(self,a,b,z,h,texture,cols,levels,kind="glass"):
        """Separate photographic interior, spandrel, mullions and tilted outer lites."""
        wall=Wall(self,a,b)
        w=wall.w
        dx=w/cols
        dy=(h-z)/levels
        rng=self.rng
        stone=kind in ("ribbon","punched")
        punched=kind=="punched"
        wall.panel(texture,0,w,z,h,.012)
        for j in range(cols+1):
            x=j*dx
            if punched:
                wall.bar("stone",x,x,z,h,.125,dx*.46,.235)
            else:
                wall.bar("gasket",x,x,z,h,.091,.092,.146)
                wall.bar("fin" if stone else "rail",x,x,z,h,.205,
                         .061 if stone else (.115 if j%3==0 else .071),.11)
        for i in range(levels):
            low=z+dy*i
            high=low+dy
            sill=low+(1.33 if punched else 1.12 if stone else .64)
            if stone:
                wall.bar("stone",0,w,low+(sill-low)*.5,low+(sill-low)*.5,.145,.284,sill-low)
                wall.bar("rim",0,w,sill-.065,sill-.065,.267,.136,.128)
                wall.bar("steel",0,w,high-.104,high-.104,.128,.26,.192)
            else:
                wall.panel("deep",0,w,low,sill,.082)
                wall.bar("rail",0,w,sill,sill,.198,.13,.073)
                wall.bar("fin",0,w,high-.08,high-.08,.204,.158,.15)
                wall.bar("rim",0,w,low,low,.261,.098,.053)
            tint=rng.choice("abbcccd")
            for j in range(cols):
                edge=dx*.235 if punched else .039
                left=j*dx+edge
                right=(j+1)*dx-edge
                if rng.random()<.14:
                    wall.panel("blind",left,right,high-rng.uniform(.52,1.66),high-.15,.052)
                if rng.random()<.052:
                    wall.panel("daylight",left+.11,right-.11,high-.3,high-.245,.072)
                wall.panel(tint if rng.random()<.76 else rng.choice("abcd"),
                           left,right,sill+.02 if stone else low+.045,high-.135,
                           .145 if stone else .166,rng.uniform(-.007,.007))
                self.count+=1
        for x in (0,w):
            wall.bar("stone" if stone else "rail",x,x,z,h,.17,.285,.28)
        wall.bar("rail",0,w,h,h,.15,.32,.165)


def trim_old_shell(scene):
    # The source mesh is left in the original .blend. Keep podiums, intact
    # lower walls and all other buildings. Two crossing faces end at the deck.
    ob=scene.objects["ONZ | survey envelopes"]
    assert ob.matrix_world.is_identity
    mesh=ob.data.copy()
    bm=bmesh.new()
    bm.from_mesh(mesh)
    removed=[]
    for cx,cy,r,level in ((82,192,34,22.2505844),(239,48,43,125.7505844),(137,97,37.5,40.2505844)):
        faces=[]
        for f in bm.faces:
            p=f.calc_center_median()
            # The two surveyed plant boxes on the neighbouring roof end
            # at x=105.22. The western tip of the wing starts at 107.72.
            if (p.x-cx)**2+(p.y-cy)**2>=r*r or (cx==137 and p.x<106.5):
                continue
            heights=[v.co.z for v in f.verts]
            if min(heights)>=level-.002 and max(heights)>level+.002:
                faces.append(f)
        removed.append(len(faces))
        bmesh.ops.delete(bm,geom=faces,context='FACES')
        for v in bm.verts:
            p=v.co
            if cx==137 and p.x<106.5:
                continue
            if (p.x-cx)**2+(p.y-cy)**2<r*r and p.z>level+.002:
                assert any(e.other_vert(v).co.z<level for e in v.link_edges)
                p.z=level
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    assert removed[0]>250 and removed[1]>45 and removed[2]>130
    ob.data=mesh
    scene["Replaced survey faces"]=removed


def spektrum(s,fit):
    center=Vector((*fit["drum"]["center"],0))
    edge=fit["walls"]["Spektrum"][0]
    axis=Vector((*(Vector(edge["b"])-Vector(edge["a"])),0)).normalized()
    u=Z.cross(axis)
    v=-axis
    def p(x,y,z=0):
        return center+x*u+y*v+z*Z
    def polar(r,t,z):
        return p(r*math.cos(t),r*math.sin(t),z)
    r=fit["drum"]["radius"]
    north=103.2
    south=92.1
    base=32.75
    # The southwest wing stops three storeys below the opposite wing.
    # Tangencies leave the circular core exposed at the shaft splits.
    wings=[
        ((-18.86,16.66),(-18.86,3.52),(-4.9,16.66),north),
        ((-18.86,-16.66),(-5.12,-16.66),(-18.86,-3.52),south),
        ((18.86,16.66),(5.10,16.66),(18.86,-6.50),north)]
    for corner,first,last,top in wings:
        a,b,c=p(*corner),p(*first),p(*last)
        for x,y in ((a,b),(c,a)):
            s.wall(x,y,base,top,"SpektrumW" if abs((y-x).dot(v))>5 else "SpektrumS",
                   round((x-y).length/1.49),round((top-base)/fit["pitch"]))
        for outer in (b,c):
            inner=center+(outer-center).normalized()*(r-.55)
            wall=Wall(s,outer,inner)
            wall.panel("steel",0,wall.w,base,top,.012)
            for i in range(round((top-base)/fit["pitch"])):
                z=base+(top-base)*i/round((top-base)/fit["pitch"])
                wall.bar("rail",0,wall.w,z,z,.06,.12,.1)
        for pt,nxt in ((a,b),(c,a)):
            s.beam("rim",pt+top*Z,nxt+top*Z,.39,.45)
            s.beam("steel",pt+(top+.85)*Z,nxt+(top+.85)*Z,.068)
            for j in range(9):
                q=pt.lerp(nxt,j/9)
                s.beam("rail",q+top*Z,q+(top+.86)*Z,.054)
        s.quad("deck",a+Z*top,b+Z*top,center+Z*top,c+Z*top)
    # Backing and the curved office levels.
    for z0,z1,num,rad in ((base,south,16,r),(south,north,3,r),(north,111.32,2,fit["upper"]["radius"])):
        s.band(polar,rad-.31,z0,z1,"gasket")
        for j in range(num):
            low=z0+(z1-z0)*j/num
            high=z0+(z1-z0)*(j+1)/num
            s.band(polar,rad-.036,low,low+.9,"blue")
            s.ring(polar,rad+.04,low+.89,"rim",.123)
            s.ring(polar,rad+.035,high-.067,"rail",.128)
            for i in range(72):
                a=i*TAU/72
                b=(i+1)*TAU/72
                s.quad(s.rng.choice(["b","c","turquoise"]),
                       polar(rad,a,low+.92),polar(rad,b,low+.92),
                       polar(rad,b,high-.08),polar(rad,a,high-.08))
                s.beam("fin",polar(rad,a,low),polar(rad,a,high),.086)
                s.count+=1
    # External lift strip over the western seam.
    for k in range(9):
        t0=math.pi-.193+.386*k/9
        t1=math.pi-.193+.386*(k+1)/9
        for rad,key in ((19.04,"deep"),(19.22,"turquoise")):
            s.band(polar,rad,32.15,112.3,key,1,t0,t1)
        s.beam("fin",polar(19.27,t0,32.15),polar(19.27,t0,112.3),.131)
    for z in (32.22,54.86,77.35,100.1,111.9):
        s.band(polar,19.29,z,z+.23,"rail",10,math.pi-.197,math.pi+.197)
    s.band(polar,19.33,109.8,113.1,"rim",10,math.pi-.197,math.pi+.197)
    # South fin and podium terrace.
    s.quad("turquoise",p(-1.68,-20.4,15),p(-1.68,-13.7,15),p(-1.68,-13.7,110),p(-1.68,-20.4,110))
    s.beam("rail",p(-1.68,-20.4,15),p(-1.68,-20.4,110),.26)
    # Upper podium: the laser terrace flares westwards around the
    # shaft. Keep the shorter east side under its north wing.
    arc=[polar(29.16,math.radians(134+120*i/40),0) for i in range(41)]
    plan=arc+[p(-2,-22),p(19,-6),p(19,16.9),p(-13.5,16.9)]
    for i,(a,b) in enumerate(zip(plan,plan[1:]+plan[:1])):
        s.tri("terrace",center+Z*32.24,a+Z*32.24,b+Z*32.24)
        w=Wall(s,a,b)
        w.panel("SpektrumS",0,w.w,22.18,32.24,.006)
        for j in range(3):
            low=22.17+3.355*j
            w.panel("turquoise",0,w.w,low+.69,low+3.32,.161)
            w.bar("rim",0,w.w,low+.34,low+.34,.142,.331,.684)
        for j in range(max(1,round(w.w/1.53))):
            pos=w.w*j/max(1,round(w.w/1.53))
            w.bar("rim" if i%7==0 else "fin",pos,pos,22.2,32.24,.188,.18 if i%7==0 else .071)
        w.bar("rim",0,w.w,32.11,32.11,.16,.46,.31)
        w.bar("rail",0,w.w,33.31,33.31,.064,.087)
        w.bar("rail",0,0,32.19,33.31,.064,.086)
    s.band(polar,20.72,32.22,32.81,"steel")
    s.disk(polar,20.72,32.79,"deck")
    for a,b,_,_ in wings:
        s.tri("deck",center+Z*32.74,p(*a,32.74),p(*b,32.74))
    # Open glass screen and maintenance crown. The disk is surveyed at
    # 121.5 m, with a 12.35 m radius. The metal section details are inferred.
    s.disk(polar,16.62,111.35,"deck")
    s.band(polar,14.25,111.37,117.83,"steel")
    s.disk(polar,14.25,117.82,"cap")
    s.band(polar,12.35,117.85,121.44,"fin")
    s.disk(polar,12.35,121.49,"concrete")
    for rad,z,key in ((16.66,111.61,"rail"),(16.65,114.57,"rail"),
                      (16.54,117.66,"rail"),(16.53,120.24,"fin"),(12.36,121.52,"rim")):
        s.ring(polar,rad,z,key,.16)
    for i in range(80):
        t=i*TAU/80
        s.beam("rail",polar(16.56,t,111.32),polar(16.56,t,120.36),.102)
        if i%4==0:
            s.beam("fin",polar(14.1,t,114.52),polar(16.56,t,117.57),.138)
        if i%8==0:
            s.beam("steel",polar(16.54,t,119.95),polar(16.54,t,123.97),.077)
            s.beam("beacon",polar(16.54,t,123.97),polar(16.54,t,124.21),.133)
    s.band(polar,16.58,111.5,117.85,"screen")
    for i in range(36):
        t=TAU*i/36
        s.beam("fin",polar(10.27,t,121.521),polar(12.27,t,121.521),.038,.029)
    s.ring(polar,10.26,121.53,"fin",.058)
    for i in range(-4,5):
        x=i*2.15
        y=math.sqrt(10.24**2-x*x)
        s.beam("cap",p(x,-y,121.502),p(x,y,121.502),.058,.025)
        s.beam("cap",p(-y,x,121.502),p(y,x,121.502),.058,.025)
    for i in range(12):
        t=TAU*i/12
        s.beam("rail",polar(13.45,t,117.86),polar(13.45,t,118.35),.12)
        s.beam("steel",polar(13.45,t,118.35),polar(13.45,t+TAU/12,118.35),.062)
    s.beam("rim",p(-15.9,-1.7,117.9),p(-12.15,-1.7,121.46),1.6,1.22)


def wfc(s,fit,west):
    e=fit["walls"]["WFC"][2]
    base=Vector((*e["b"],0))
    u=(Vector((*e["a"],0))-base).normalized()
    v=Z.cross(u)
    def p(x,y,z=0):
        return base+u*x+v*y+Z*z
    # Match the saved 8-bay recessed western grid. One continuous
    # stone side return on each end and early cornice at the south terrace.
    low=west["bottom"]
    x0,x1=[Vector((*q,0)) for q in west["edge"]]
    for a,b in [(x1,p(0,1.72)),(p(0,28.59),x0)]:
        s.wall(a,b,low,142.58,"WFCnorth",4,28,"punched")
        s.beam("rim",a+142.55*Z,b+142.55*Z,.34)
    for a,b in [(p(0,1.72),p(0,0)),(p(0,31.76),p(0,28.59))]:
        wall=Wall(s,a,b)
        wall.panel("stone",0,wall.w,low,132.54,.18)
    # Continuous horizontal ribbons on both long elevations, tight
    # punched window rhythm on the east. Coloured undersides give depth.
    for a,b,tex,cols,family in [
        (p(0,0),p(50.63,0),"WFCsouth",34,"ribbon"),
        (p(50.63,0),p(50.63,31.76),"WFCsouth",10,"punched"),
        (p(50.63,31.76),p(0,31.76),"WFCnorth",34,"ribbon")]:
        s.wall(a,b,low,132.5,tex,cols,25,family)
        wall=Wall(s,a,b)
        wall.bar("rim",0,wall.w,132.22,132.22,.19,.56,.47)
        for t in (0,wall.w):
            wall.bar("stone",t,t,low,132.31,.21,.65,.49)
        for i in range(1,cols):
            if family=="ribbon" and i%8==0:
                x=wall.w*i/cols
                wall.bar("rail",x,x,low,132.15,.282,.088,.09)
    s.quad("deck",p(0,0,132.48),p(50.63,0,132.48),
           p(50.63,31.76,132.48),p(0,31.76,132.48))
    # Smooth the curved screen to the low percentile of the 142.8 m roof.
    import numpy as np
    roof=np.array([[0,1.72],*fit["blade"],[55.7,31.76]])
    coef=np.polyfit(roof[:,0],roof[:,1],3)
    path=[p(x,float(np.polyval(coef,x))) for x in np.linspace(0,55.7,37)]
    path[0]=p(0,1.72)
    path[-1]=p(55.7,31.76)
    h=142.92
    for a,b in zip(path,path[1:]):
        wall=Wall(s,a,b)
        wall.panel("deep",0,wall.w,132.47,h,.012)
        for i in range(3):
            z=132.46+i*3.48
            wall.panel("b",.025,wall.w-.025,z+.09,z+2.42,.13)
            wall.bar("stoneShade",0,wall.w,z+2.97,z+2.97,.145,.266,1.02)
            wall.bar("rim",0,wall.w,z,z,.14,.302,.13)
            s.count+=1
        wall.bar("rim",0,0,132.46,h,.174,.144,.247)
        wall.bar("rim",0,wall.w,h,h,.13,.48,.35)
        s.tri("deck",p(0,31.76,h-.13),a+Z*(h-.13),b+Z*(h-.13))
    s.wall(path[-1],p(0,31.76),132.39,h,"WFCnorth",18,3,"punched")
    s.quad("stone",p(0,31.76,132.28),p(0,28.59,132.28),p(0,28.59,h),p(0,31.76,h))
    # Recessed west fan well, cladding and parapet.
    s.quad("deck",x1+Z*137.24,p(.12,1.72,137.24),p(.12,28.59,137.24),x0+Z*137.24)
    s.quad("stoneShade",p(0,1.72,137),p(0,28.62,137),p(0,28.62,h),p(0,1.72,h))
    s.beam("rim",x0+142.49*Z,x1+142.49*Z,.52,.52)
    s.beam("rim",p(0,31.76,h),p(55.7,31.76,h),.37)
    for x in (-9.8,-5.7):
        for y in (5.5,10,20,24.5):
            s.beam("steel",p(x,y,137.51),p(x,y,142.37),.24)
    s.beam("deck",p(-6.25,2.1,142.31),p(-6.25,28.31,142.31),11.94,.27)
    for x in (-9.5,-4.8):
        for y in (6,10.5,19.5,24):
            c=p(x,y,143.22)
            s.beam("fin",c-u*1.94,c+u*1.94,3.8,.46)
            def vent(r,t,z):
                return c+u*(r*math.cos(t))+v*(r*math.sin(t))+Z*z
            s.disk(vent,1.47,.24,"gasket",24)
            s.ring(vent,1.49,.27,"rim",.144,24)
            for j in range(7):
                ang=j*TAU/7
                s.tri("rail",vent(.12,ang,.281),vent(1.37,ang,.281),vent(1.25,ang+.46,.283))
    for x in (4,8,12,16,20,24):
        s.beam("fin",p(x,21,143.04),p(x,28,143.04),.26,.19)
    for y in (15,16.22):
        s.beam("rail",p(6,y,146.44),p(26,y,146.44),.17)
    # Low terrace and raised service crane seen on the west-facing photo.
    for dx in (0,1.22):
        s.beam("rail",p(6,15+dx,147.45),p(26,15+dx,147.45),.176)
        for i in range(12):
            x=6+20*i/12
            s.beam("steel",p(x,15+dx,146.44),p(x+20/12,15+dx,147.45),.103)
    for x in (6,13,20,26):
        s.beam("rail",p(x,15.65,142.93),p(x,15.65,147.51),.21)
    # Podium framing around the west face, below the existing measured grid.
    a,b=p(-16.99,32.85),p(-17.19,4.87)
    wall=Wall(s,a,b)
    wall.panel("WFCnorth",0,wall.w,6.6,29.52,.012)
    for i in range(29):
        x=wall.w*i/28
        wall.bar("rail",x,x,6.55,29.7,.18,.152,.27)
    for k in range(7):
        z=6.57+3.82*k
        wall.bar("stone",0,wall.w,z,z,.126,.42,.25)


def skysawa(s,scene,fit):
    """Dark office lites and a folded aluminium plant enclosure."""
    points=[Vector((*q,0)) for q in fit["crown"]]
    points[1]=Vector((*fit["south"]["a"],0))
    points[2]=Vector((*fit["south"]["b"],0))
    center=sum(points,Vector())/len(points)
    def skin(a,b,z0,z1,rows,side):
        w=Wall(s,a,b)
        cols=max(3,round(w.w/1.49))
        dx=w.w/cols
        w.panel("SKYSAWA_S" if side==1 else "SKYSAWA_W",0,w.w,z0,z1,.006)
        for j in range(cols+1):
            x=j*dx
            w.bar("steel",x,x,z0,z1,.145,.122 if j%5==0 else .058,.204)
            if j%5==0:
                w.bar("fin",x,x,z0,z1,.262,.064,.073)
        for k in range(rows):
            z=z0+(z1-z0)*k/rows
            h=z0+(z1-z0)*(k+1)/rows
            w.panel("deep",0,w.w,z,z+.66,.108)
            w.bar("gasket",0,w.w,z+.62,z+.62,.205,.186,.092)
            w.bar("fin",0,w.w,z+.69,z+.69,.247,.098,.052)
            for j in range(cols):
                x=j*dx+.033
                y=(j+1)*dx-.033
                if s.rng.random()<.111:
                    w.panel("blind",x,y,h-s.rng.uniform(.64,2.59),h-.092,.062)
                w.panel(s.rng.choice(["a","a","b","b","c","turquoise"]),
                        x,y,z+.064,h-.033,.18,s.rng.uniform(-.006,.006))
                s.count+=1
        w.bar("steel",0,w.w,z1-.07,z1-.07,.186,.396,.138)
    for i,(a,b) in enumerate(zip(points,points[1:]+points[:1])):
        skin(a,b,40.23,144.89,31,i)
        w=Wall(s,a,b)
        w.panel("stoneShade",0,w.w,144.85,158.82,.016)
        count=round(w.w/.57)
        for j in range(count+1):
            x=w.w*j/count
            w.bar("rim" if j%4 else "fin",x,x,144.96,158.83,.133,.097,.225)
        for z in (144.92,158.79):
            w.bar("rail",0,w.w,z,z,.12,.37,.22)
        w.panel("steel",0,w.w,154.57,158.77,-.064)
        s.tri("deck",center+Z*154.61,a+Z*154.61,b+Z*154.61)
    # Deck, air intakes and suspended maintenance rail. Kept below the
    # surveyed crown except for the small housings visible on the photos.
    direction=(points[2]-points[1]).normalized()
    normal=Z.cross(direction)
    def p(x,y,z):
        return center+x*direction+y*normal+z*Z
    for y in (-4.2,2.7):
        for j in range(4):
            x=-8.5+j*4.3
            z=157.6 if j%2 else 158.04
            s.beam("fin",p(x,y,156.4),p(x+3.82,y,156.4),3.7,3.54)
            for k in range(6):
                s.beam("rail",p(x+.22,y-1.42+.54*k,z+.66),p(x+3.55,y-1.42+.54*k,z+.66),.225,.21)
    s.beam("blue",p(-9,.17,158.22),p(9,.17,158.22),.48,.5)
    wing=[Vector((x,y,0)) for x,y in [(107.9,82.28),(113.03,77.52),(136.09,85.75),
                                      (127.9,92.14),(133.85,105.79)]]
    for i,(a,b) in enumerate(zip(wing,wing[1:]+wing[:1])):
        skin(a,b,40.21,65.8,8,i)
        if i not in (2,3):
            c=Vector((123,88,0))
            s.tri("deck",c+Z*65.76,a+Z*65.76,b+Z*65.76)
        s.beam("rail",a+Z*65.9,b+Z*65.9,.26)
    # Lower tower and adjoining wing below the silver transfer band.
    # Use the lower survey shell rather than projecting the roof to grade.
    low=[Vector((x,y,0)) for x,y in (
        (129.22,99.34),(100.72,89.34),(96.72,90.84),(87.72,114.84))]
    for a,b in zip(low,low[1:]):
        skin(a,b,20.78,39.65,6,0)
    lower=[Vector((x,y,0)) for x,y in (
        (87.22,68.84),(91.72,68.84),(108.72,75.34),(112.72,74.84),
        (117.22,78.34),(163.72,95.34),(161.22,108.34),(155.72,117.84),
        (151.72,117.84),(142.72,108.84),(135.72,110.34),(129.22,99.34))]
    for a,b in zip(lower,lower[1:]):
        skin(a,b,20.78,39.67,6,1)
        s.beam("stoneShade",a+Z*39.99,b+Z*39.99,.53,.73)
    for a,b in zip(wing,wing[1:]+wing[:1]):
        s.beam("fin",a+Z*40.21,b+Z*40.21,.56,.58)
    for i in range(9):
        q=Vector((114.5+i*1.52,94.1+i*.54,39.73))
        s.beam("rail",q,q+Vector((.93,-2.62,0)),.18)
    s.tri("deck",Vector((123,88,65.76)),wing[2]+Z*65.76,wing[3]+Z*65.76)
    s.tri("deck",Vector((123,88,65.76)),wing[3]+Z*65.76,wing[4]+Z*65.76)
    for j in range(4):
        base=Vector((114+3*j,82+1.6*j,66.45))
        s.beam("steel",base,base+direction*2.7,2.39,1.31)
        for k in range(5):
            t=base+normal*(k*.45-.9)+Z*.74
            s.beam("rail",t,t+direction*2.7,.15)


def build(scene,folder,settings):
    assert "Q22 panes" in scene and "ONZ landmark study" not in scene
    fit=json.loads((folder/settings["fit"]).read_text())
    west=json.loads((folder/"WFC_v1_grid.json").read_text())
    c=bpy.data.collections.new(TAG)
    scene.collection.children.link(c)
    trim_old_shell(scene)
    mats=materials(folder)
    specs={}
    for name in ("Spektrum","WFC","SKYSAWA"):
        s=Parts(mats,c)
        if name=="Spektrum":
            spektrum(s,fit)
            note="Spektrum_ONZ.csv, four fitted walls, measured drum and two roof levels. Local Warsaw 2022 E and N z21."
        elif name=="WFC":
            wfc(s,fit,west)
            note="ONZ_pair.csv and WFC_v1_grid.json. Arch fitted to laser roof outline. Local Warsaw 2022 N and S z21."
        else:
            skysawa(s,scene,json.loads((folder/settings.get("skysawa_fit","SKYSAWA_fit.json")).read_text()))
            note="SKYSAWA_ONZ.csv south plane and roof hull, Warsaw 2022 E and N z21. Other walls regularized."
        obj=s.commit(name+" | Survey facade",note)
        specs[name]=[s.count,len(obj.data.polygons)]
        print("Details",name,s.count,"lites",len(obj.data.polygons),"faces",flush=True)
    scene["ONZ landmark study"]=json.dumps(specs)
    scene["ONZ landmark fit"]=settings["fit"]
    cam=scene.objects.get("Warsaw | twarda")
    if cam:
        cam.data.dof.use_dof=True
        cam.data.dof.focus_distance=(cam.location-Vector((69,192,97))).length
        cam.data.dof.aperture_fstop=.155
        cam.data.dof.aperture_blades=9


def verify(scene):
    specs=json.loads(scene["ONZ landmark study"])
    # These site anchors are in local EPSG:2180 metres. Never replace
    # Twarda 4 with the tower on Swietokrzyska 36.
    assert "SKYSAWA" in specs and "Cosmopolitan" not in specs
    cosmo="Cosmopolitan | Twarda 4" if "Twarda 4 panes" in scene else "Cosmopolitan | inferred facade"
    for name,x,y in (("SKYSAWA | Survey facade",133.57,97.05),
                     (cosmo,234.61,272.62)):
        tower=scene.objects[name]
        assert not tower.hide_render and not tower.hide_get()
        corners=[tower.matrix_world@Vector(v) for v in tower.bound_box]
        assert min(v.x for v in corners)<x<max(v.x for v in corners)
        assert min(v.y for v in corners)<y<max(v.y for v in corners)
    for name,(lites,faces) in specs.items():
        ob=scene.objects[name+" | Survey facade"]
        assert len(ob.data.polygons)==faces and not ob.hide_render and not ob.data.validate()
        assert ob["lites"]==lites and lites>1500
    assert sum(1 for im in bpy.data.images if im.name.endswith("_office_z21.png") and im.packed_file)==6
    for name in ("WFC | mast","WFC | roof plant","WFC | recessed west windows"):
        assert not scene.objects[name].hide_render
    assert not scene.objects["ONZ | survey envelopes"].data.validate()
    print("Verified packed WFC, Spektrum and SKYSAWA, six z21 textures and retained west grid",flush=True)
