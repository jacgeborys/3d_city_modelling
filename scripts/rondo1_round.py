"""Wrap Rondo 1's existing curtain grid around two LiDAR-fitted shoulders."""
import json
import math
import random

import bpy
import bmesh
import numpy as np
from mathutils import Vector

GLASS = (0,4,5)
Z = Vector((0,0,1))


def measure(out, fit, levels):
    origin = json.loads((out.parent/'data/work/onz/box.json').read_text())
    points = np.loadtxt(out/'diagnostics/Rondo1_points.csv',delimiter=',',skiprows=1,usecols=(0,1,2))
    xy = points[:,:2]-[origin['X'],origin['Y']]-fit['centre']
    x,y = (xy@np.array(fit['axes']).T).T
    z = points[:,2]-origin['z0']
    high = (z>32)&(z<146)
    result = {}
    for side,sign,edge,mask in [
        ('west',-1,fit['glass'],(x>-5.9)&(x<.60)&(y>25)&(y<38)),
        ('east',1,15.15,(x>7.5)&(x<15.2)&(y>28)&(y<38.5))]:
        # Robust orthogonal distance fit. Constrain the tangent to the side wall.
        mask &= high
        dx = x[mask]-edge
        v,r = 25.,14.
        for _ in range(25):
            a = dx+sign*r
            b = np.maximum(0,y[mask]-v)
            length = np.hypot(a,b)
            residual = length-r
            weight = (1+(residual/.1)**2)**(-.25)
            jac = np.column_stack((-b/length,sign*a/length-1))
            delta = np.linalg.lstsq(weight[:,None]*jac,-weight*residual,rcond=None)[0]
            v,r = np.array([v,r])+delta
        coherence = abs(np.exp(2j*np.pi*(z[mask]-levels[0])/3.7).mean())
        mad = np.median(abs(residual))
        assert len(dx)>280 and 13<r<17 and 24<v<27 and mad<.15 and coherence>.6
        result[side] = dict(centre=[edge-sign*r,float(v)],radius=float(r),
                            points=len(dx),median_error=float(mad),coherence=float(coherence))
    nose = (x>2.65)&(x<6.85)&(y>30)&(y<38)
    lower = y[nose&(z>32)&(z<130)]
    upper = y[nose&(z>141)&(z<149)]
    ledge = z[nose&(z>130)&(z<132)]
    assert min(len(lower),len(upper),len(ledge))>60
    result['nose'] = [float(np.median(t)) for t in (lower,upper,ledge)]
    assert np.allclose(result['nose'],[37.5,34.6,131.6],atol=.32)
    blade = (x>0)&(x<3.2)&(y>30)&(y<40)&(z>159)
    assert blade.sum()>100
    result['blade'] = dict(left=float(np.percentile(x[blade],2)),
                           right=float(np.percentile(x[blade],98)),
                           back=float(np.percentile(y[blade],2)),
                           top=float(np.median(z[blade])),points=int(blade.sum()))
    north = fit['ends'][3]
    for label,a,b,pitch in [('lift',fit['front'],fit['wing'],1.85),
                            ('link',fit['wing'],fit['glass'],3.70)]:
        mask = (x>a)&(x<b)&(abs(y-north)<.75)&(z>26)&(z<146)
        repeat = np.mean(np.exp(2j*np.pi*(z[mask]-levels[0])/pitch))
        assert mask.sum()>750 and abs(repeat)>.27
        result[label] = dict(points=int(mask.sum()),coherence=float(abs(repeat)),
                             phase=float(np.angle(repeat)*pitch/(2*np.pi)),
                             plane=float(np.median(y[mask])))
    return result


def arc(info,sign,tip):
    u,v = info['centre']
    r = info['radius']
    angle = math.acos(sign*(tip-u)/r)
    count = round(angle*r/1.5)
    pts = [(u+sign*r*math.cos(t),v+r*math.sin(t)) for t in np.linspace(0,angle,count+1)]
    return pts if sign<0 else pts[::-1]


def line(a,b,n):
    return [tuple(p) for p in np.linspace(a,b,n+1)]


class Skin:
    def __init__(self,collection,materials,fit):
        self.collection = collection
        self.materials = materials
        self.origin = Vector((*fit['centre'],0))
        self.u,self.v = (Vector((*row,0)) for row in fit['axes'])
        self.rng = random.Random(2612)
        self.records = {}
        self.clear()

    def clear(self):
        self.verts,self.faces,self.slots,self.panes = [],[],[],0

    def point(self,p):
        return self.origin+self.u*p[0]+self.v*p[1]

    def face(self,points,slot):
        self.faces.append(tuple(range(len(self.verts),len(self.verts)+len(points))))
        self.verts.extend(points)
        self.slots.append(slot)

    def save(self,label):
        name = "R1 wrap | "+label
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts,[],self.faces)
        for mat in self.materials:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set('material_index',np.array(self.slots,dtype=np.int32))
        mesh.update()
        assert not mesh.validate()
        ob = bpy.data.objects.new(name,mesh)
        self.collection.objects.link(ob)
        ob['panes'] = self.panes
        self.records[label] = dict(object=name,panes=self.panes,faces=len(self.faces))
        self.clear()

    def solid(self,a,b,left,right,z0,z1,d0,d1,slot):
        # Left and right offsets intersect the adjacent chords at the mitre.
        assert z1>z0 and d1>d0
        start = len(self.verts)
        for z in (z0,z1):
            for p,n,d in ((a,left,d0),(b,right,d0),(b,right,d1),(a,left,d1)):
                self.verts.append(p+n*d+Z*z)
        for ring in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            self.faces.append(tuple(start+i for i in ring))
            self.slots.append(slot)
        if slot in GLASS:
            self.panes+=1

    def strip(self,label,points,levels,base=None,plant=False):
        pts = [self.point(p) for p in points]
        normals = [Z.cross(b-a).normalized() for a,b in zip(pts,pts[1:])]
        joins = [normals[0]]+[(a+b)/(1+a.dot(b)) for a,b in zip(normals,normals[1:])]+[normals[-1]]
        bottom = levels[0] if base is None else base
        top = levels[-1]
        for j,(a,b) in enumerate(zip(pts,pts[1:])):
            u = (b-a).normalized()
            n,m = joins[j:j+2]
            def box(x0,x1,z0,z1,d0,d1,slot):
                self.solid(a+u*x0,b-u*x1,n,m,z0,z1,d0,d1,slot)
            box(0,0,bottom,top,-.045,.009,2)
            for p,joint,sign in ((a,n,1),(b,m,-1)):
                for width,d0,d1,slot in ((.028,.01,.158,2),(.018,.158,.171,3)):
                    self.solid(p+min(sign,0)*u*width,p+max(sign,0)*u*width,
                               joint,joint,bottom,top,d0,d1,slot)
            # Four large dark plant screens visible on the upper east side.
            screen = plant and 13<=j<33
            stop = levels[-4] if screen else top
            if screen:
                box(.001,.001,stop,top,.172,.204,2)
                if (j-13)%5==0:
                    self.solid(a,a+u*.16,n,n,stop,top,.204,.31,3)
            for z in levels:
                lo,hi = max(bottom,z-.44),min(stop,z+.44)
                if hi<=lo:
                    continue
                box(.029,.029,lo,hi,.061,.123,1)
                if bottom<z<stop:
                    box(0,0,z-.037,z+.037,.171,.245,3)
                for edge in (z-.44,z+.44):
                    if bottom<edge<stop:
                        box(.028,.028,edge-.022,edge+.022,.124,.157,2)
            for z,t in zip(levels,levels[1:]):
                lo,hi = max(bottom,z+.445),min(stop,t-.445)
                if hi-lo>.1:
                    slot = self.rng.choices(GLASS,[.58,.22,.20])[0]
                    box(.03,.03,lo,hi,.091,.121,slot)
        self.save(label)
        self.records[label]['bays'] = len(points)-1

    def lift(self,fit,levels,info):
        y = fit['ends'][3]
        lo,top = levels[0],fit['roofs'][-1]
        rails = [lo,*np.arange(lo+info['phase']+1.85,top-1.6,1.85),top]
        # Match the adjoining lift's narrow seals and 145 mm glass offset.
        n = self.v
        pts = [self.point(p) for p in line((fit['front'],y),(fit['wing'],y),4)]
        for p in pts:
            self.solid(p-self.u*.055,p+self.u*.055,n,n,lo,top,.004,.19,2)
            self.solid(p-self.u*.051,p+self.u*.051,n,n,lo,top,.19,.224,3)
        for a,b in zip(pts,pts[1:]):
            l,r = a+self.u*.055,b-self.u*.055
            for h in rails:
                self.solid(l,r,n,n,max(lo,h-.025),min(top,h+.025),.012,.168,2)
            for z,t in zip(rails,rails[1:]):
                self.solid(l,r,n,n,z+.027,t-.027,.117,.145,1 if t==top else 0)
        self.save('north lift')

    def crown(self,old,curves,bottom,top):
        # The retained survey parapet has coarser facets than the curtain.
        # Keep the roof outline and use opaque infill at the plant level.
        for a,b in zip(old,old[1:]):
            n = Z.cross(b-a).normalized()
            u = (b-a).normalized()
            count = max(1,round((b-a).length/1.5))
            for i in range(count):
                p,q = a.lerp(b,i/count),a.lerp(b,(i+1)/count)
                self.solid(p,q,n,n,bottom,top-.24,.006,.068,1)
                self.solid(p,p+u*.046,n,n,bottom,top-.24,.068,.107,2)
            for h in (bottom+.12,bottom+3.7):
                self.solid(a,b,n,n,h-.045,h+.045,.069,.17,3)
            self.solid(a,b,n,n,top-.24,top,-.12,.14,3)
        blade = curves['blade']
        a = self.point((blade['left'],blade['back']))
        b = self.point((blade['right'],blade['back']))
        reach = 38.74-blade['back']
        self.solid(a,b,self.v,self.v,top-.2,blade['top'],0,reach,3)
        self.solid(a,b,self.v,self.v,bottom,top,-.02+reach,reach,3)
        for t in (.03,.5,.97):
            p = a.lerp(b,t)
            self.solid(p,p+self.u*.04,self.v,self.v,bottom,blade['top'],reach,reach+.04,2)
        self.save('parapet')


def prepare_shell(scene,skin,fit,levels):
    """Retain the survey at podium and roof. Replace only the glazing band."""
    tower = scene.objects['Rondo 1 | measured terraces']
    assert tower.matrix_world.is_identity
    mesh = tower.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    dark = mesh.materials.find(skin.materials[2].name)
    if dark<0:
        dark = len(mesh.materials)
        mesh.materials.append(skin.materials[2])
    arc_faces,photos = [],0
    for face in bm.faces:
        p = face.calc_center_median()-skin.origin
        x,y = p.dot(skin.u),p.dot(skin.v)
        if abs(x-fit['glass'])<.002 and fit['ends'][3]<y<24:
            face.material_index = dark
            photos+=1
        elif -5.61<x<15.2 and (y>24 or x>14.94 and -37<y<27):
            heights = [v.co.z for v in face.verts]
            if abs(min(heights)-fit['base'])<.01 and abs(max(heights)-fit['main_top'])<.01:
                arc_faces.append(face)
    assert len(arc_faces)==12 and photos>=20,(len(arc_faces),photos)
    # The original mesh has disjoint quads. Split them only at the two landings.
    for face in arc_faces:
        assert all(len(v.link_faces)==1 for v in face.verts)
        coords = [v.co.copy() for v in face.verts]
        for v in face.verts:
            if v.co.z<levels[0]:
                v.co.z = levels[-1]
        for p in coords:
            if p.z>levels[-1]:
                p.z = levels[0]
        bottom = bm.faces.new([bm.verts.new(p) for p in coords])
        bottom.material_index = face.material_index
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return dict(replaced=len(arc_faces),photo_tiles=photos)


def build(scene,tag,spec,out):
    d = out/'diagnostics'
    fit = json.loads((d/'Rondo1_v3_fit.json').read_text())
    levels = json.loads((d/'Rondo1_curtain.json').read_text())['levels_m']
    curves = measure(out,fit,levels)
    collection = bpy.data.collections.new(tag)
    scene.collection.children.link(collection)
    mats = list(scene.objects['R1 | south curtain'].data.materials)
    assert len(mats)==6
    skin = Skin(collection,mats,fit)
    changes = prepare_shell(scene,skin,fit,levels)
    west = arc(curves['west'],-1,.60)
    east = arc(curves['east'],1,7.50)
    low,high,landing = curves['nose']
    split = min(range(len(levels)),key=lambda i:abs(levels[i]-landing))
    assert .35<landing-levels[split]<.7
    # Continue the exposed west return and close the short span above the lift terrace.
    g = fit['glass']
    start = (g,fit['ends'][3])
    skin.strip('west return',line(start,west[0],11),levels)
    skin.strip('over lifts',line((g,fit['ends'][2]),start,7),levels,fit['roofs'][5])
    skin.strip('northwest',west,levels)
    skin.strip('northeast',east,levels)
    skin.strip('east',line(east[-1],(14.95,fit['south']),41),levels,plant=True)
    skin.strip('nose',line((2.55,low),(6.95,low),3),levels[:split+1])
    skin.strip('upper setback',line((2.55,high),(6.95,high),3),levels[split:],landing)
    skin.lift(fit,levels,curves['lift'])
    y = curves['link']['plane']-.12
    skin.strip('north link',line((fit['wing'],y),(g,y),6),levels[:-1])
    z0,z1,z2 = levels[0],landing,levels[-1]
    # Steps, shadow reveals and the narrow projecting blade beside the recess.
    def trim(a,b,base,top,depth,slot):
        p,q = skin.point(a),skin.point(b)
        n = Z.cross(q-p).normalized()
        skin.solid(p,q,n,n,base,top,-.04,depth,slot)
    for x in (fit['wing'],g):
        trim((x,start[1]),(x,y),z0,levels[-2],.04,2)
    for x,front in [(2.55,38.44),(6.95,38.25)]:
        trim((x,high),(x,front),z1,z2,.045,2)
        trim((x,low),(x,front),z0,z1,.045,2)
    trim((.60,west[-1][1]),(.60,38.44),z0,z2,.045,3)
    trim((.60,38.44),(2.55,38.44),z0,z2,.085,3)
    trim((6.95,38.25),east[0],z0,z2,.07,3)
    for x in (.65,1.56,2.50):
        trim((x-.028,38.44),(x+.028,38.44),z0,z2,.13,2)
    trim((2.55,high),(6.95,high),levels[split],z1,low-high+.2,3)
    # Close the two horizontal transitions to the retained survey perimeter.
    walls = json.loads((d/'Rondo1_v3_geometry.json').read_text())['walls']
    old = [Vector((*walls[i][0],0)) for i in [4249,*range(4226,4238)]]
    assert (old[0]-skin.point((g,24))).length<.01
    assert (old[-1]-skin.point((14.95,fit['south']))).length<.01
    skin.save('reveals')
    skin.crown(old,curves,z2,fit['main_top'])
    for z,centre in ((z0,low),(z2,high)):
        # Horizontal soffits span both outlines. Keep a small overlap behind glass.
        outline = [(g,24),*west,(.60,38.44),(2.55,38.44),(2.55,centre),
                   (6.95,centre),(6.95,38.25),*east,(14.95,fit['south'])]
        path = [skin.point(p) for p in outline]
        inner = skin.point((4,16))
        rim = old if z==z2 else path
        for a,b in zip(rim,rim[1:]):
            skin.face([a+Z*z,b+Z*z,inner+Z*z],1)
        # Close the offset on the east tangent where the new radius starts earlier.
        skin.face([old[-2]+Z*z,path[-2]+Z*z,old[-1]+Z*z],1)
    skin.save('soffits')
    for ob in collection.objects:
        ob['source'] = spec['evidence']
        ob['estimates'] = spec['estimates']
    return dict(manifest=spec,curves=curves,changes=changes,faces=skin.records)


def verify(scene,data):
    for name,count in data['manifest']['preserve'].items():
        assert scene.objects[name]['panes']==count
    lifts = [o for o in scene.objects if o.name.startswith('R1 lifts | ') and o.type=='MESH']
    assert len(lifts)==10 and sum(len(o.data.vertices) for o in lifts)==1205
    deps = bpy.context.evaluated_depsgraph_get()
    deps.update()
    total = 0
    for label,record in data['faces'].items():
        ob = scene.objects[record['object']]
        me = ob.data
        assert ob.matrix_world.is_identity and not me.uv_layers
        assert not any(n.type=='TEX_IMAGE' for m in me.materials for n in m.node_tree.nodes)
        count = 0
        for p in me.polygons:
            if p.material_index not in GLASS or p.index%6!=4:
                continue
            ray = p.normal
            ok,hit,normal,idx,owner,_ = scene.ray_cast(deps,p.center+ray*.65,-ray,distance=.67)
            assert ok and owner==ob and idx==p.index and (hit-p.center).length<.001,(
                label,p.index,p.center,owner,hit)
            count+=1
        assert count==record['panes']==ob['panes']
        total+=count
    print('Batch checked',total,'glass rays',len(lifts),'lift walls',len(data['manifest']['preserve']),'retained counts',flush=True)
