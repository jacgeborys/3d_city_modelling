"""Original vehicle library. Metre-scale lofts shared between all detections."""
import bpy
import math
from math import sin, cos, pi, sqrt
from mathutils import Vector
from blender_cars import _mat, paint, srgb2lin

# length, width, height, wheel radius, roof back, glass back, roof front, glass front
SHAPES = {
    "Compact": (4.01,1.73,1.47,.30,-.332,-.458,.080,.289),
    "Saloon":  (4.62,1.82,1.44,.32,-.243,-.399,.068,.271),
    "Estate":  (4.79,1.85,1.51,.326,-.374,-.465,.079,.257),
    "Crossover": (4.54,1.88,1.67,.35,-.303,-.452,.092,.271),
    "Panel van": (5.24,2.01,2.10,.36,-.462,-.489,.197,.366)
}
PAINT,GLASS,RUBBER,ALLOY,TAIL,HEAD,TRIM,PLATE,DISC,AMBER = range(10)


def materials():
    return [paint(), _mat("Smoked glazing",(.009,.018,.024),.108,IOR=1.56,Metallic=.18),
            _mat("Tyre rubber",(.014,.015,.017),.73),
            _mat("Diamond cut alloy",(.61,.63,.63),.23,Metallic=.83),
            _mat("Rear lenses",(.42,.004,.006),.19,**{"Coat Weight":.9}),
            _mat("Headlamp silver",(.54,.62,.65),.14,Metallic=.56),
            _mat("Black trim",(.007,.009,.012),.32),
            _mat("Reflector white",(.72,.72,.69),.38),
            _mat("Brake rotors",(.095,.106,.11),.38,Metallic=.72),
            _mat("Plate band",(.012,.049,.35),.32)]


class Mesh:
    def __init__(self):
        self.verts=[]
        self.faces=[]
        self.slots=[]
        self.smooth=[]
    def points(self,pts):
        start=len(self.verts)
        self.verts.extend(pts)
        return list(range(start,len(self.verts)))
    def face(self,ids,mi,smooth=False):
        self.faces.append(ids)
        self.slots.append(mi)
        self.smooth.append(smooth)
    def strip(self,a,b,mi,smooth=True,closed=True):
        for j in range(len(a) if closed else len(a)-1):
            k=(j+1)%len(a)
            self.face([a[j],a[k],b[k],b[j]],mi(j) if callable(mi) else mi,smooth)
    def finish(self,name,mats):
        me=bpy.data.meshes.new(name)
        me.from_pydata(self.verts,[],self.faces)
        for mat in mats:
            me.materials.append(mat)
        me.polygons.foreach_set('material_index',self.slots)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        return me

    def oval(self,x,y,z,rx,ry,rz,mi,steps=12):
        last=None
        for a in (-1.55,-1.03,-.52,0,.52,1.03,1.55):
            ring=self.points([(x+rx*cos(t)*cos(a),y+ry*sin(t)*cos(a),z+rz*sin(a))
                              for t in (2*pi*k/steps for k in range(steps))])
            if last:
                self.strip(last,ring,mi)
            last=ring

    def bar(self,p,q,width,mi,n=6):
        vec=Vector(q)-Vector(p)
        cross=vec.normalized().orthogonal().normalized()*width
        side=vec.normalized().cross(cross)
        offsets=[cross*cos(2*pi*i/n)+side*sin(2*pi*i/n) for i in range(n)]
        a,b=[self.points([Vector(v)+d for d in offsets]) for v in (p,q)]
        self.strip(a,b,mi)
        self.face(a[::-1],mi)
        self.face(b,mi)


def wheel(m,x,half,r,side,detail):
    n=36 if detail else 14
    def rim(rad,off):
        return m.points([(x+rad*r*cos(t*side),side*(half+off),r+rad*r*sin(t*side))
                        for t in (i*2*pi/n for i in range(n))])
    last=None
    for rad,off,mi in [( .93,-.218,RUBBER),(1,-.185,RUBBER),(1,-.048,RUBBER),
                       (.94,-.014,RUBBER),(.83,-.006,RUBBER),(.68,-.009,RUBBER),
                       (.67,-.003,ALLOY),(.605,-.003,ALLOY),(.599,-.041,DISC),(.06,-.044,DISC)]:
        nxt=rim(rad,off)
        if last:
            m.strip(last,nxt,mi)
        else:
            m.face(nxt,RUBBER)
        last=nxt
    m.face(last[::-1],DISC)
    m.face(rim(.179,.002)[::-1],ALLOY)
    if detail:
        m.face(rim(.096,.004)[::-1],TRIM)
    for k in range(5):
        a=k*2*pi/5
        for da in ((-.105,.105) if detail else (0,)):
            def point(t,f):
                return (x+cos(t)*f*r,side*(half-.012),r+sin(t)*f*r)
            m.bar(point(a,.115),point(a+da,.643),.014 if detail else .023,ALLOY)


def prototype(kind,detail):
    L,W,H,r,rb,gb,rf,gf=SHAPES[kind]
    van=kind=="Panel van"
    m=Mesh()
    w=W/2
    belt=H*(.545 if van else .645)
    axles=(-.314*L,.309*L)
    # Longitudinal stations include the actual wheel-arch cutouts.
    stations=[-.5,-.498,-.485,-.46,-.44,-.18,0,.18,.44,.459,.482,.496,.5]
    for xc in axles:
        for i in range(17 if detail else 9):
            stations.append((xc+(r+.043)*cos(pi*i/(16 if detail else 8)))/L)
        for sign in (-1,1):
            stations.append((xc+sign*(r+.054))/L)
    def hw(u):
        return w*(1-.025*(2*u)**2-.155*max(0,(abs(u)-.438)/.062)**2)
    def shoulder(u):
        return belt-.105*max(0,(abs(u)-.39)/.11)**1.55-.098*u
    prev=None
    for u in sorted(set(stations)):
        x=u*L
        side=hw(u)
        z=shoulder(u)
        gap=min(abs(x-v) for v in axles)
        low=.149+.048*max(0,(abs(u)-.405)/.095)
        if gap<r+.045:
            low=r+sqrt(max(0,(r+.043)**2-gap**2))
        yz=[(side-.028,low),(side-.003,low+.023),(side,.5*(low+z)),
            (side-.012,z-.074),(side-.023,z-.038),(side-.077,z-.004),
            (.72*side,z+.012),(.38*side,z+.027)]
        def bumper(y,h):
            # Curved valance, softened plan corners and a slight hood overhang.
            f=max(0,(abs(u)-.435)/.065)**1.9
            return x-math.copysign(f*(.041*(y/w)**2+.21*max(0,.35-h)+.18*max(0,h-z+.10)),u)
        ring=m.points([(bumper(y,h),y,h) for y,h in yz+[(0,z+.032)]+[(-y,h) for y,h in yz[::-1]]])
        if prev:
            m.strip(prev,ring,lambda j:TRIM if j in (0,15,16) else PAINT)
        else:
            m.face(ring[::-1],PAINT)
        prev=ring
    m.face(prev,PAINT)
    # Rounded cabin perimeter. The side window uprights are integrated in the glazing.
    prev=None
    for k,(h,inset,mat) in enumerate([(0,0,PAINT),(.084,.01,PAINT),(.117,.025,TRIM),
                                      (.505,.413,GLASS),(.792,.749,GLASS),(.838,.82,TRIM),
                                      (.907,.942,PAINT),(.976,1.11,PAINT),(1,1.31,PAINT)]):
        back=L*(gb+(rb-gb)*inset)
        front=L*(gf+(rf-gf)*inset)
        width=w*(.941-(.09 if van else .165)*h**1.36-.127*max(0,(h-.8)/.2)**2)
        zh=belt-.047+h*(H-belt+.047)
        path=[(front,0),(front-.04,width*.72),(front-.097,width*.916)]
        for t in (.0,.038,.39,.432,.72,.746,.94,1):
            path.append((front-.154-(front-back-.31)*t,width*(1-.034*(2*t-1)**2)))
        path.extend([(back+.086,width*.911),(back+.019,width*.715),(back,0)])
        path+= [(x,-y) for x,y in path[-2:0:-1]]
        ring=m.points([(x,y,zh-.044*(y/width)**2-.043*(x/L)**2-.07*max(0,-x/L-.19)) for x,y in path])
        if prev:
            def slot(j):
                j=min(j,len(path)-1-j)
                if van and j>5:
                    return PAINT
                if mat==GLASS:
                    if j in (2,9,10):
                        return PAINT
                    if j in (3,5,7):
                        return TRIM
                return mat
            m.strip(prev,ring,slot)
        prev=ring
    m.face(prev,PAINT)
    for s in (-1,1):
        for xc in axles:
            wheel(m,xc,w*.985,r,s,detail)
            if detail:
                path=[(xc+(r+.045)*cos(a),s*hw((xc+(r+.045)*cos(a))/L),r+(r+.045)*sin(a))
                      for a in (i*pi/16 for i in range(17))]
                for p,q in zip(path,path[1:]):
                    m.bar(p,q,.012,TRIM if kind=="Crossover" else PAINT)
        # Wraparound lamp clusters, lower air intake, grille & blank registration plates.
        for end in (-1,1):
            z=shoulder(.5*end)
            mi=TAIL if end<0 else HEAD
            # A continuous tapered lens wraps the bumper corners.
            path=[(.5,.40,-.095,.035),(.499,.59,-.085,.067),(.495,.803,-.068,.073),
                  (.49,.871,-.052,.071),(.469,.949,-.011,.052),(.438,.963,.044,.014)]
            if kind=="Crossover":
                path=[(u,.13+.84*y,dh-.034,h*.78) for u,y,dh,h in path]
            if kind=="Compact" and end<0:
                path=[(u,.30+.69*y,dh+.013,h*1.52) for u,y,dh,h in path]
            last=None
            for u,y,dh,size in path:
                ring=m.points([(end*u*L,s*y*w,z+dh+size*f) for f in (-1,-.28,.13,.78,1)])
                rear=m.points([(end*(u*L-.047),s*(y*w-.047),z+dh+size*f) for f in (-1,-.28,.13,.78,1)])
                if last:
                    m.strip(last,ring,lambda j:[mi,HEAD if end<0 else TRIM,mi,TRIM][j],False,False)
                    for j in (0,-1):
                        m.face([last[j],ring[j],rear[j],backing[j]],mi)
                else:
                    m.strip(ring,rear,mi,False,False)
                last=ring
                backing=rear
            m.strip(ring,rear,mi,False,False)
            if detail:
                m.bar((end*.502*L,s*w*.55,.316),(end*.502*L,s*w*.773,.32),.021,TAIL if end<0 else TRIM)
                for y0,y1 in [(0,.45),(.45,.79)]:
                    m.bar((end*(.501*L-.041*y0*y0),s*w*y0,.39),
                          (end*(.501*L-.041*y1*y1),s*w*y1,.39),.006,TRIM)
                if end<0:
                    m.bar((-.501*L,s*.49,.395),(-.501*L,s*.55,z-.15),.005,TRIM)
        if van and detail:
            m.bar((-.495*L,s*.71,belt),(-.474*L,s*.655,H-.12),.009,TRIM)
            m.bar((-.5*L,s*.71,.41),(-.495*L,s*.71,belt),.009,TRIM)
            m.bar((-.481*L,0,H-.075),(-.481*L,s*.20,H-.075),.026,TAIL)
            m.bar((-.493*L,0,belt+.04),(-.475*L,0,H-.12),.008,TRIM)
            m.bar((-.502*L,0,.60),(-.493*L,0,belt+.04),.008,TRIM)
        if detail:
            mx=L*(gf-.094)
            m.bar((mx,.9*s*w,belt+.022),(mx,1.066*s*w,belt+.096),.027,TRIM)
            m.oval(mx,s*1.058*w,belt+.112,.098,.101,.066,PAINT)
            m.oval(mx-.068,s*1.058*w,belt+.111,.035,.086,.051,GLASS)
            for x in (-.201*L,.008*L):
                m.oval(x,s*(hw(x/L)-.005),belt-.116,.085,.016,.018,ALLOY)
            for u in (-.053,.194):
                m.bar((L*u,s*hw(u),.216),(L*u,s*(hw(u)-.008),belt-.06),.005,TRIM)
            if kind in ("Crossover","Estate"):
                a,b=L*(rb+.070),L*(rf-.064)
                y=s*w*.564
                m.bar((a,y,H+.022),(b,y,H+.022),.018,ALLOY)
                for x,dx in ((a,-.096),((a+b)*.5,0),(b,.096)):
                    m.bar((x,y,H+.018),(x+dx,y,H-.108),.026,TRIM)
            # Windshield wipers sited on the lower edge of the glass.
            m.bar((L*gf-.021,s*w*.68,belt+.054),(L*gf-.018,s*w*.096,belt+.071),.009,TRIM)
    for end in (-1,1):
        if end>0:
            for i in range(6):
                y=.297+.009*i
                m.bar((.503*L,-y,shoulder(.5)-.165+.024*i),
                      (.503*L,y,shoulder(.5)-.165+.024*i),.015,TRIM if i<5 else ALLOY)
            m.face(m.points([(.503*L,y,z) for y,z in
                   ((-.5,.216),(.5,.216),(.436,.37),(-.436,.37))]),TRIM)
            for k in range(3):
                m.bar((.504*L,-.426,.245+k*.044),(.504*L,.426,.245+k*.044),.006,DISC)
        def label(y0,y1,h,offset,mi):
            plane=[(end*(.502*L+offset),y,z+(.47 if end>0 else .577)) for y,z in
                   ((y0,-h),(y1,-h),(y1,h),(y0,h))]
            m.face(m.points(plane[::end]),mi)
        label(-.273,.273,.065,0,TRIM)
        label(-.26,.26,.055,.003,PLATE)
        label(-end*.26,-end*.221,.055,.005,AMBER)
        if detail:
            # Indistinct marks only. No real registration is reproduced.
            for i in range(7):
                y=-.188+.058*i+(.023 if i>=2 else 0)
                label(y*end,(y+.013)*end,.033,.005,DISC)
                label((y+.024)*end,(y+.034)*end,.029,.005,DISC)
        if detail:
            m.oval(end*.503*L,0,shoulder(.5*end)-.06,.018,.046,.039,ALLOY)
    return m.finish(kind+(" | close" if detail else " | city"),materials())


def replace(cars,road,views):
    cache={}
    counts=[0,0]
    for i,c in enumerate(cars):
        ob=bpy.data.objects["car%d"%i]
        length=c["L"]
        kind=("Panel van" if length>5.7 or (length>5.25 and min(c["rgb"])>.86) or c["cls"]=="large vehicle" else
              "Compact" if length<4.2 else "Estate" if length>4.75 else
              "Crossover" if i%3==0 else "Saloon")
        L,W,H=SHAPES[kind][:3]
        close=min(math.dist(ob.location,point) for point in views)<92
        counts[int(close)]+=1
        key=kind,close
        if key not in cache:
            cache[key]=prototype(*key)
        ob.data=cache[key]
        ob.scale=(min(max(length/L,.92),1.085), min(max(c["W"]/W,.96),1.023),1)
        if length>6.5:
            ob.scale=(length/L,c["W"]/W,min(1.48,length/L))
        rgb=c["rgb"]
        mean=sum(rgb)/3
        # The ortho tends blue in shade. Keep the sampled livery, reduce sky cast.
        ob.color=(*[srgb2lin(max(.05,min(.95,(v-mean)*1.38+mean+delta)))*.83
                    for v,delta in zip(rgb,(.066,-.006,-.086))],1)
        road.park(ob,c)
    print("Vehicle instances, city / close",counts,"shared meshes",len(cache))
