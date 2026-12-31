"""Zacheta gallery, eastern portico and roof lights measured from local obliques.
The mouldings, sculpture silhouettes, glazing bars and colours are interpretations.
"""
import math
import numpy as np
from city_teatr import Theatre, PALETTE
from city_street import simple
from city_roofs48 import gallery


class Gallery(Theatre):
    def arch(self,x,y,z,w,h,door=False):
        radius = w/2
        for pad,dy,m in [(.22,0,'stone'),(0,.1,'pane')]:
            r = radius+pad
            curve = [(x+r*math.cos(a),z+h+r*math.sin(a)) for a in np.linspace(0,math.pi,19)]
            self.extrude([(x-r,z),(x+r,z)]+curve,y+dy,.16,m)
        for t in (-.48,0,.48):
            self.slab(x+t*radius,y+.22,.06,.09,z,z+h,'frame')
        for t in (.56,1):
            self.slab(x,y+.22,w,.09,z+t*h,z+t*h+.085,'frame')
        for a in np.linspace(.22,math.pi-.22,6):
            self.tube([(x,y+.22,z+h),(x+radius*math.cos(a),y+.22,z+h+radius*math.sin(a))],.031,'frame',5)
        if door:
            self.slab(x,y+.21,w,.12,z,z+h*.66,'bronze')
            self.slab(x,y+.3,.07,.07,z,z+h*.66,'base')

    def elevation(self):
        for side in (-1,1):
            mid = 14.56*side
            self.slab(mid,26.61,14.4,1.67,-.5,17.4)
            self.slab(mid,27.47,14.4,.15,0,3.55,'base')
            for z in np.arange(3.66,9,.49):
                self.slab(mid,27.5,14.5,.16,z,z+.43,'stone')
            for z,d,h in [(3.5,.47,.23),(8.44,.55,.3),(9.05,.44,.28),
                          (15.8,.52,.33),(16.55,.8,.42),(17.3,.96,.27)]:
                self.slab(mid,27.53,14.64,d,z,z+h,'trim')
            for i in range(3):
                x = side*(9.98+i*4.55)
                self.window(x,27.65,1.26,.76,2.38)
                for t in (-.53,.53):
                    self.arch(x+t,27.72,4.27,.79,2.52)
                    self.arch(x+t,27.72,9.96,.88,3.83)
                self.slab(x,27.74,2.89,.59,9.49,9.86,'base')
                self.slab(x,27.76,2.92,.56,14.66,14.95,'stone')
                for t in (-1.13,1.13):
                    self.slab(x+t,27.68,.22,.33,9.91,14.55,'trim')
                self.extrude([(x-1.42,14.92),(x+1.42,14.92),(x,15.55)],27.72,.38,'stone')
            for i in range(27):
                self.slab(mid-6.85+i*.53,27.86,.24,.43,16.23,16.57,'stone')
            for i in range(4):
                x = side*(7.68+i*4.56)
                self.slab(x,27.7,.58,.57,9.26,15.67,'stone')
                self.slab(x,27.77,.86,.75,15.41,15.8,'trim')
        self.slab(0,26.53,15.3,3.42,-.45,17.48)
        for x in (-4.65,0,4.65):
            self.arch(x,28.35,1.83,2.7,4.94,True)
            self.arch(x,28.36,9.12,2.32,4.85)
            self.slab(x,28.48,3.18,.6,8.64,9.04,'stone')
        for x in (-7.02,-2.34,2.34,7.02):
            self.slab(x,28.89,1.62,1.92,.25,2.04,'base')
            self.column(x,29.03,2,15.95,.58)
            for a in np.linspace(0,2*math.pi,12,endpoint=False):
                self.slab(x+.6*math.cos(a),29.03+.6*math.sin(a),.21,.2,15.03,15.61,'stone')
        for i in range(10):
            self.slab(0,31.98-i*.36,15.4,.43,-.35,(i+1)*.178,'base')
        for z,h,w,d,m in [(15.91,.37,16,2.52,'trim'),(16.26,1.27,15.82,2.28,'stone'),
                          (17.49,.38,16.74,2.89,'trim')]:
            self.slab(0,28.84,w,d,z,z+h,m)
        for w,base,peak,y,m in [(8.35,17.85,22.17,29.64,'trim'),(7.16,18.13,21.64,30.05,'base')]:
            self.extrude([(-w,base),(w,base),(0,peak)],y,.75,m)
        for side in (-1,1):
            self.tube([(0,30.1,22.12),(side*8.46,30.1,17.89)],.18,'stone',8)
            # Shallow figurative relief in the tympanum.
            for j in range(4):
                x=side*(.68+1.4*j)
                top=20.84-.58*j
                self.loft([(x,30.44,18.14,.79,.18),(x,30.44,top-.41,.42,.23),
                           (x,30.44,top-.31,.14,.18)],'stone',9)
                self.loft([(x,30.44,top-.34,.13,.11),(x,30.44,top-.16,.23,.21),
                           (x,30.44,top+.07,.11,.08)],'stone',9)
                self.tube([(x-.65,30.48,18.34),(x,30.48,top-.5),
                           (x+.62,30.48,18.42)],.105,'stone',7)
        for x in (-8.4,8.4):
            self.slab(x,30.38,1.15,1.15,-.3,2.2,'base')
            self.column(x,30.38,2.2,4.6,.24)
            self.loft([(x,30.38,4.56,.39,.39),(x,30.38,5.05,.34,.34),
                       (x,30.38,5.4,.03,.03)],'bronze',10)

    def skylight(self,x,y,w,d,z,rise):
        self.slab(x,y,w,d,z-.84,z,'frame')
        for side in (-1,1):
            pts = [(x+u*w/2,y+v*side*d/2,z+(1-v)*rise)
                   for u,v in [(-1,0),(1,0),(1,1),(-1,1)]]
            self.add(pts,[(0,1,2,3) if side==1 else (3,2,1,0)],'glass')
            for xx in np.linspace(x-w/2,x+w/2,int(w/.62)+1):
                self.tube([(xx,y,z+rise+.04),(xx,y+side*d/2,z+.04)],.055,'zinc',5)
            for t in (.33,.66,1.):
                yy,zz=y+side*d*t/2,z+rise*(1-t)+.05
                self.slab(x,yy,w,.085,zz,zz+.07,'frame')
            self.add([(x+side*w/2,y+v*d/2,z+(1-abs(v))*rise) for v in (-1,1,0)],[(0,1,2)],'frame')

    def roof(self):
        # The retained B8 mesh supplies the rear skylight and measured eaves.
        self.slab(0,16.56,16.46,26.7,15.8,17.88,'copper')
        self.extrude([(-8.3,17.86),(8.3,17.86),(0,22.09)],3.14,.31,'copper')
        for side in (-1,1):
            v=[(0,3,22.1),(0,29.64,22.1),(side*8.3,29.64,17.88),(side*8.3,3,17.88)]
            self.add(v,[(0,1,2,3) if side<0 else (3,2,1,0)],'copper')
            for y in np.arange(3,29.65,.74):
                self.tube([(0,y,22.14),(side*8.3,y,17.92)],.045,'zinc',5)
            self.slab(side*14.75,16,14,23,15.68,17.52,'copper')
            self.skylight(side*14.68,20.44,9.7,8.9,18.62,1.14)
            self.skylight(side*14.68,10.32,9.5,7.1,18.6,1.14)
        for y in (11,21):
            self.skylight(0,y,6.65,7,22.14,1.1)


def build():
    import bpy
    ob = bpy.data.objects.get("LM | B8 zacheta roof")
    if ob is None:
        return
    # Lower the old automatic hip only beneath the new projecting roofs.
    angle=math.radians(22.61)
    c,s=math.cos(angle),math.sin(angle)
    mesh=ob.data
    xyz=np.empty((len(mesh.vertices),3),dtype=np.float32)
    mesh.vertices.foreach_get("co",xyz.ravel())
    x,y=xyz[:,0]-892,xyz[:,1]-711
    front,across=c*x+s*y,-s*x+c*y-6
    # Taper the original copper sheet into the new deck. Abrupt height
    # clipping produces alternating ridges at the old triangulation seams.
    roof=np.zeros(len(xyz),bool)
    for face in mesh.polygons:
        material=mesh.materials[face.material_index]
        if material and material.name.startswith("B8 | roof zacheta"):
            roof[list(face.vertices)]=True
    ceiling=15.45+np.clip((5-front)*.38,0,4)
    xyz[roof,2]=np.minimum(xyz[roof,2],ceiling[roof])
    print("GALLERY roof vertices",int(roof.sum()),flush=True)
    mesh.vertices.foreach_set("co",xyz.ravel())
    mesh.update()
    # The prepared city also retains fragments of the measured entrance roof.
    # Restrict the cleanup to the volume now occupied by the new portico.
    from city_street import drop_faces
    def in_portico(v):
        x,y=v[:,0]-892,v[:,1]-711
        along,across=c*x+s*y,-s*x+c*y-6
        return (along>22)&(along<30)&(abs(across)<8.6)&(v[:,2]>13.)
    for name in ('Real | lidar roofs','Real | roof edges'):
        old=bpy.data.objects.get(name)
        if old:
            drop_faces(old,in_portico)
    k=Gallery()
    # The existing rear lantern is centred at (882.5,716), with a 20.2 m sill.
    k.slab(6-9.5*s-5*c,-9.5*c+5*s,17.04,11.54,16.,20.2,'copper')
    k.elevation()
    k.roof()
    mats=dict(PALETTE,glass=((.068,.089,.092),.32,.42))
    ob=k.mesh('LM | Zacheta portico',{m:simple('Gallery | '+m,*mats[m]) for m in k.m})
    ob.location=gallery(0,6,-1.83)
    ob.rotation_euler.z=math.radians(22.61-90)
    print('GALLERY',len(k.f),'faces',flush=True)
