"""Warsaw aerial roads. Run py -3.14 -B scripts/city_roads50.py before building v6."""
from pathlib import Path
import json
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/audit50'
D = ROOT / 'data/work/city'
# Local coordinates follow the bridge survey axis used in city_river.
ORIGIN = np.array([3430.33,-788.38])
ROT = np.array([[.93965,.34214],[-.34214,.93965]])


def prepare():
    """Select continuous primary road shoulders confirmed by the asphalt distance raster."""
    import cv2
    from scipy.ndimage import map_coordinates, gaussian_filter1d
    from scipy.spatial import cKDTree
    import city_traffic as T
    asphalt = cv2.imread(str(D/'ground_core2.png'),cv2.IMREAD_UNCHANGED)[:,:,2].copy()
    west,south,size,n = json.loads((D/'ground.json').read_text())['sheets']['core']
    def sample(xy):
        ij = np.stack([(south+size-xy[...,1])*n/size-.5,(xy[...,0]-west)*n/size-.5])
        return (map_coordinates(asphalt,ij,order=1,output=float,cval=0)-128)/16
    row = T.layer('SKJZ_L','KLASADROGI, SZEROKOSCNAWIERZCHNI, POLOZENIE, KATEGORIAISTNIENIA',4900)
    links = [r for r in row if r[4]=='eksploatowany' and r[3]=='na powierzchni gruntu']
    ends = np.vstack([r[0][[0,-1]] for r in links])
    junctions = cKDTree(ends)
    survey = [json.loads(p.read_text())['box'] for p in (D/'streets').glob('b_*.json')]
    survey += [q['box'] for q in json.loads((D/'street.json').read_text()).values()]
    roads,ids = [],[]
    for idx,(xy,cls,width,*_) in enumerate(links):
        if cls not in list(T.SPEED)[:2] or not width or not 5.7<=width<=17.5:
            continue
        dist = np.r_[0,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
        if dist[-1]<32:
            continue
        step = np.arange(6,dist[-1]-5,2.)
        p = np.column_stack([np.interp(step,dist,z) for z in xy.T])
        t = np.gradient(gaussian_filter1d(p,1,axis=0),axis=0)
        t /= np.maximum(.001,np.linalg.norm(t,axis=1))[:,None]
        side = np.c_[-t[:,1],t[:,0]]
        ok = (sample(p)>1.65)&(junctions.query(p)[0]>7)
        for x0,y0,x1,y1 in survey:
            ok &= ~((p[:,0]>x0-12)&(p[:,0]<x1+12)&(p[:,1]>y0-12)&(p[:,1]<y1+12))
        if not ok.any():
            continue
        # Confirm actual edge within 1.5 m of surveyed half width.
        probe = width/2+np.arange(-1.6,1.81,.2)
        for sign in (-1,1):
            q = side*sign
            samples = sample(p[:,None,:]+probe[None,:,None]*q[:,None,:])
            pos = np.argmax(samples<=0,axis=1)
            offset = gaussian_filter1d(probe[pos]-.1,1.1)
            edge = p+q*(offset-.32)[:,None]
            valid = ok & (pos>0)&(pos<len(probe)-1)&(sample(edge)>.06)
            valid &= (sample(edge+q*1.1)<-.1)&(sample(edge-q*1.6)>1)
            valid &= np.linalg.norm(np.gradient(edge,axis=0),axis=1)<2.35
            for i,j in np.flatnonzero(np.diff(np.r_[False,valid,False])).reshape(-1,2):
                if j-i<9:
                    continue
                a,b = (edge[i:j]+q[i:j]*h for h in (-.075,.075))
                faces = np.stack([a[:-1],a[1:],b[1:],b[:-1]],1)
                roads.append(faces if sign==1 else faces[:,::-1])
                ids.extend([idx]*len(faces))
    OUT.mkdir(exist_ok=True,parents=True)
    quads = np.vstack(roads).astype('f')
    np.savez(OUT/'shoulders.npz',q=quads,ids=ids)
    print('Edge runs',len(roads),'links',len(set(ids)),'line km',round(len(ids)*.002,1))
    c = quads.mean(1)
    bins,count = np.unique(np.floor(c/300).astype(int),axis=0,return_counts=True)
    for k in np.argsort(-count)[:5]:
        print('dense',*(bins[k]*300+150),'segments',count[k])


def shoulders():
    import city_shape as H
    import city_build as C
    data=np.load(OUT/'shoulders.npz')
    q=data['q']
    z=H.height(q[...,0],q[...,1])
    ok=(np.ptp(z,axis=1)<.45)&~H.under(*q.mean(1).T)
    # The hand-aligned approach gets its own markings.
    u,v=((q.mean(1)-ORIGIN)@ROT.T).T
    ok &= ~((u>300)&(u<600)&(abs(v)<32))
    xyz=np.concatenate([q,z[...,None]+.085],2)[ok]
    mat=C.simple('Road 50 | worn edge',(.445,.439,.41),.85)
    C.mesh('Road 50 | outer markings',xyz.reshape(-1,3),np.full(len(xyz),4),mats=[mat])
    print('SHOULDERS',len(np.unique(data['ids'][ok])),'links',
          round(np.linalg.norm(xyz[:,1,:2]-xyz[:,0,:2],axis=1).sum()/1000,2),'km',flush=True)


def centre(u):
    return np.interp(u,[324,358,403,463,512,542,562,583],[0,0,.24,.31,.52,.78,1.15,1.82])
def top(u):
    return np.interp(u,[324,350,360,382,407,430,460,490,510,524,534,541,550,564,583],
                     [-18.44,-18.41,-18.44,-18.46,-18.59,-18.73,-18.83,-18.93,
                      -19,-19.09,-19.19,-19.38,-19.62,-19.98,-20.4])


def traffic(groups):
    """Sparse fixed positions on the east approach outside the simulation area."""
    import math
    rng=np.random.default_rng(501)
    # Preserve through traffic in the trench. Clear conflicting queued vehicles
    # on the old sunken intersection before placing the two approach queues.
    for key,q in groups.items():
        local=(q[:,:2]-CROSS)@BASIS.T
        x,y=local.T
        lower=(abs(y)<11)&(np.abs(np.cos(q[:,3]-.123))>.9)&(q[:,2]<-3)
        groups[key]=q[~((abs(x)<36)&(abs(y)<73)&~lower)]
    occupied=np.vstack([q[:,:2] for q in groups.values()])
    vehicles={k:[] for k in ('car','suv','van')}
    for side in (-1,1):
        for lane in range(3):
            u=329+rng.uniform(0,39)
            while u<549:
                v=centre(u)+side*(2.37+3.55*lane)
                xy=ORIGIN+np.array([u,v])@ROT
                az=math.atan2(ROT[0,1],ROT[0,0])+math.atan((centre(u+2)-centre(u-2))/4)
                if side>0:
                    az+=math.pi
                if np.min(np.linalg.norm(occupied-xy,axis=1))>7.5:
                    vehicles[rng.choice(['car','suv','van'],p=[.72,.21,.07])].append([*xy,top(u),az])
                u+=rng.uniform(32,77)
    for sign,offsets in [(1,[-16.7,-12.1,-7.9]),(-1,[10,13.8,17.7,21.8])]:
        for lane,offset in enumerate(offsets):
            for j in range(int(rng.integers(2,5))):
                y=sign*(37.8+7.6*j+rng.uniform(-.48,.48))
                x=offset+(-.042*(y-38) if sign>0 else -.043*(y+38))
                xy=CROSS+np.array([x,y])@BASIS
                az=np.arctan2(BASIS[1,1],BASIS[1,0])+.042+(np.pi if sign>0 else 0)
                h=crossing_height(np.array([x]),np.array([y]))[0]+.064
                vehicles['suv' if lane==1 and j==1 else 'car'].append([*xy,h,az])
    for k,items in vehicles.items():
        if items:
            groups[k]=np.vstack([groups[k],np.asarray(items,dtype='f')])
    print("APPROACH vehicles",sum(map(len,vehicles.values())),flush=True)


def approach():
    """Eastern bridge approach in bridge-axis metres, fitted to the local ortho and deck joins."""
    import bpy
    from city_street import Kit, simple, drop_faces
    from city_shape import height
    obj=bpy.data.objects['Special | bridges']
    me=obj.data
    mats=np.empty(len(me.polygons),np.int32)
    me.polygons.foreach_get('material_index',mats)
    def material(suffix):
        return mats==me.materials.find('Bridge | '+suffix)
    paint,rail,concrete,walk=map(material,('paint','railing','concrete','walkway'))
    def obsolete(xyz):
        u,v=((xyz[:,:2]-ORIGIN)@ROT.T).T
        near=(u>352)&(u<549)&(xyz[:,2]>-20.45)
        opening=((u<421)&(u>358))|((u>501)&(u<549))
        inside=(abs(v)<12.1)|(opening&(abs(v)<19.8))
        return (paint&(u>324)&(u<550)&(abs(v)<13.3)&(xyz[:,2]>-20.45)) | (
            near&((inside&(rail|(concrete&(xyz[:,2]>-19.56))))|(walk&(abs(v)<21.9)))&(u>359))
    print('APPROACH old faces',drop_faces(obj,obsolete),flush=True)
    kit=Kit()
    # Centreline offsets reflect the shallow bend east of the overpass.
    def point(u,v,up=0.):
        xy=ORIGIN+np.column_stack([u,v])@ROT
        z=top(u)
        east=u>537
        if east.any():
            g=height(*xy[east].T)
            z[east]=np.maximum(z[east],g+.125)
        return np.c_[xy,z+up]
    def band(u,left,right,mat='paint',dz=.041,solid=0.,keep=None):
        a,b=point(u,left,dz),point(u,right,dz)
        good=np.ones(len(u)-1,bool) if keep is None else keep
        def strip(p,q):
            v=np.stack([p[:-1],p[1:],q[1:],q[:-1]],axis=1)[good].reshape(-1,3)
            if len(v):
                kit.add(v,np.arange(len(v)).reshape(-1,4),mat)
        strip(a,b)
        if solid:
            shift=np.array([0,0,solid])
            strip(a-shift,a)
            strip(b,b-shift)
    u=np.linspace(325,582,515)
    mid=centre(u)
    hw=np.interp(u,[325,358,391,427,490,527,548,582],[10.78,10.82,11.02,11.71,11.94,12.12,12,10.5])
    band(u,mid-hw,mid+hw,'road',0.,.26)
    # Low continuous divider with a narrower, lighter coping.
    k=(u>=359)&(u<=580)
    band(u[k],mid[k]-.39,mid[k]+.39,'kerb',.64,.77)
    band(u[k],mid[k]-.29,mid[k]+.29,'cap',.76,.13)
    for side in (-1,1):
        for x,w in [(.65,.075),(hw-.29,.095)]:
            pos=mid+side*x
            omit=((u>371)&(u<415))|((u>493)&(u<553)) if np.ndim(x)>0 else np.zeros(len(u),bool)
            band(u,pos-w,pos+w,keep=~omit[:-1])
        for frac in (1/3,2/3):
            y=mid+side*(.58+(hw-.87)*frac)
            band(u,y-.085,y+.085,keep=((u[:-1]-327)%9<3.5))
        # Taper out the shoulder between the merge and the next diverge.
        k=(u>=411)&(u<=505)
        p=mid[k]+side*hw[k]
        other=p+side*np.interp(u[k],[411,431,482,505],[.08,2.4,2.4,.08])
        band(u[k],np.minimum(p,other),np.maximum(p,other),'shoulder',.012)
    # Four openings traced from the 0.5 m aerial photograph. The outer
    # edge follows the existing ramp, while the inner edge opens gradually.
    ramps=[
        (1,[370,382,392,402,410],[9.1,10.45,12.05,15.92,21.8],[-18.47,-18.49,-18.52,-18.62,-19.12]),
        (-1,[371,387,399,413,425],[9,10.15,12,15.9,20.8],[-18.47,-18.51,-18.64,-18.96,-19.32]),
        (1,[494,508,518,524,533],[9.6,10.48,12.24,14.22,20.7],[-18.9,-18.99,-19.07,-19.2,-19.35]),
        (-1,[505,526,541,557,566],[9,10.1,11,14.4,21.2],[-18.98,-19.12,-19.36,-20.05,-20.48])]
    for side,stations,offsets,levels in ramps:
        s=np.linspace(stations[0],stations[-1],100)
        offset=np.interp(s,stations,offsets)*side
        centreline=ORIGIN+np.c_[s,offset]@ROT
        d=np.gradient(centreline,axis=0)
        normal=np.c_[-d[:,1],d[:,0]]/np.linalg.norm(d,axis=1)[:,None]
        h=np.interp(s,stations,levels)
        width=np.interp(s,[s[0],s[24],s[-1]],[1.68,2.38,2.42])
        def ribbon(lo,hi,mat,raise_by,valid):
            a,b=[np.c_[centreline+normal*y[:,None],h+raise_by] for y in (lo,hi)]
            f=np.stack([a[:-1],a[1:],b[1:],b[:-1]],1)[valid[:-1]].reshape(-1,3)
            if len(f):
                kit.add(f,np.arange(len(f)).reshape(-1,4),mat)
        ribbon(-width,width,'road',.038,s>0)
        for edge in (-1,1):
            y=edge*(width-.19)
            ribbon(y-.084,y+.084,'paint',.061,abs(offset+y-centre(s))>np.interp(s,u,hw)-.13)
        y=side*(np.interp(s,u,hw)-.29)
        band(s,centre(s)+y-.085,centre(s)+y+.085,dz=.074,
             keep=(((s[:-1]-s[0])%4<1.6)|(abs(offset[:-1])>14)))
    mats={'road':(.097,.097,.105),'shoulder':(.145,.141,.135),'paint':(.61,.605,.55),
          'kerb':(.235,.23,.213),'cap':(.46,.45,.426)}
    kit.mesh('Road 50 | Lazienkowski east', {k:simple('Road 50 | '+k,c,.87) for k,c in mats.items()})
    print('APPROACH',len(kit.f),'faces',flush=True)


def build():
    import bpy
    if not bpy.context.scene.get('roads50'):
        shoulders()
        approach()
        crossing()
        bpy.context.scene['roads50']=True


# Aleja Niepodleglosci over the Wawelska / Armii Ludowej cutting.
CROSS=np.array([525.,-1752.])
BASIS=np.array([[.9924,.123],[-.123,.9924]])
BASIS/=np.linalg.norm(BASIS[0])


def crossing_height(x,y):
    from city_shape import height
    q=CROSS+np.stack([x,y],-1)@BASIS
    ground=height(q[...,0],q[...,1])
    # A shared longitudinal grade avoids a long paving triangle bridging
    # across a lower asphalt strip. Only the outer ends follow terrain again.
    grade=np.interp(y,[-72,-55,-37,-20,0,20,40,58,75],
                    [-.29,-.16,-.075,.012,.06,.12,.17,.28,.35])
    blend=np.clip(np.maximum((abs(y)-64)/9,(abs(x)-33)/18),0,1)
    return grade*(1-blend)+(ground+.08)*blend


def crossing():
    import bpy
    from city_street import Kit,simple,drop_faces
    from city_shape import height
    kit=Kit()
    def old(c):
        x,y=((c[:,:2]-CROSS)@BASIS.T).T
        return (abs(x)<36)&(abs(y)<25)
    print('CROSS old deck',drop_faces(bpy.data.objects['Special | bridges'],old))
    def old_paint(c):
        x,y=((c[:,:2]-CROSS)@BASIS.T).T
        return (abs(x)<28)&(abs(y)<61)&(c[:,2]>-2.)
    for name in ('Ground | marks','Ground | real paint','Ground | kerbs','Road 50 | outer markings'):
        if name in bpy.data.objects:
            drop_faces(bpy.data.objects[name],old_paint)
    def points(x,y,dz):
        x,y=np.broadcast_arrays(np.asarray(x,float),np.asarray(y,float))
        xy=CROSS+np.c_[x,y]@BASIS
        return np.c_[xy,crossing_height(x,y)+dz]
    def strip(a,b,key):
        f=np.stack([a[:-1],a[1:],b[1:],b[:-1]],1).reshape(-1,3)
        if len(f):
            kit.add(f,np.arange(len(f)).reshape(-1,4),key)
    def ribbon(y,x0,x1,key,dz):
        strip(points(x1,y,dz),points(x0,y,dz),key)
    def horizontal(x,y0,y1,key,dz):
        strip(points(x,y0,dz),points(x,y1,dz),key)
    def line(x,y,w=.15,dz=.154,key='paint'):
        t=np.gradient(np.c_[x,y],axis=0)
        n=np.c_[-t[:,1],t[:,0]]*(w*.5/np.linalg.norm(t,axis=1))[:,None]
        strip(points(x-n[:,0],y-n[:,1],dz),points(x+n[:,0],y+n[:,1],dz),key)
    def polygon(path,key,dz):
        x,y=np.array(path).T
        kit.add(points(x,y,dz),[tuple(range(len(x)))],key)
    # Slab and portals. Keep the two three-lane carriageways on the terrain.
    x=np.arange(-33.,33.01,1.)
    for j in np.arange(-22.,22.):
        horizontal(x,j,j+1,'paving',.014)
    for sign in (-1,1):
        horizontal(x,sign*12.2,sign*13.,'concrete',-.65)
        strip(points(x,sign*12.6,-7.7),points(x,sign*12.6,-.18),'concrete')
        y=np.arange(-22.,22.1,1.)
        strip(points(sign*33,y,-.78),points(sign*33,y,.014),'concrete')
        # Painted edge on each portal, interrupted at the two side roads.
        strip(points(sign*33,y*.56,.01),points(sign*33,y*.56,.79),'cap')
        ribbon(y*.56,sign*33-.17,sign*33+.17,'cap',.8)
        # Grass behind the portal parapets, outside the tram and traffic lanes.
        island=np.array([(23,-8),(23,8),(29.7,10),(30.4,-9)]) if sign>0 else np.array([(-29.5,-9),(-28.5,8),(-22,7),(-21,-7)])
        polygon(island,'grass',.067)
    x=np.arange(-125.,126.,1.)
    for v in [-10.65,-7.3,-4.,-.65,.65,4.,7.3,10.65]:
        a,b=[CROSS+np.c_[x,np.full(len(x),v+off)]@BASIS for off in (-.08,.08)]
        qa,qb=[np.c_[p,height(*p.T)+.12] for p in (a,b)]
        sel=(np.abs(np.diff(qa[:,2]))<.55)&(qa[:-1,2]<-3)
        if 2<abs(v)<10:
            sel &= (x[:-1]%10)<4
        f=np.stack([qa[:-1],qa[1:],qb[1:],qb[:-1]],1)[sel].reshape(-1,3)
        kit.add(f,np.arange(len(f)).reshape(-1,4),'paint')
    # The upper avenue has two carriageways and a separate central tram reserve.
    y=np.arange(-72.,76.,1.)
    stations=[-72,-52,-31,-13,10,26,52,75]
    def curve(values):
        return np.interp(y,stations,values)
    left=curve([-14,-14,-15,-16,-19,-19,-20,-20])
    inner=curve([-4.4,-5,-5.5,-5.5,-6,-6,-6,-6])
    right=curve([25,24,23,21,19,17,14,12])
    east=curve([8.5,8,7.2,5,4.2,3,2,1.8])
    # Ground below the diverging lane edges and through the central turn pockets.
    ribbon(y,left-1.6,left,'paving',.083)
    ribbon(y,right,right+1.6,'paving',.083)
    ribbon(y,left,inner,'road',.063)
    ribbon(y,east,right,'road',.063)
    ribbon(y,inner,east,'grass',.052)
    ribbon(y,left-.18,left,'cap',.102)
    ribbon(y,right,right+.18,'cap',.102)
    stations2=np.arange(-26.,27.)
    ribbon(stations2,-9,10,'road',.081)
    for side in (-1,1):
        x=np.linspace(7*side,side*52,46)
        for sy in (-1,1):
            # Service lanes run beside the portals, clear of the lower carriageways.
            v=sy*np.interp(abs(x),[7,19,33,52],[13.,15.,17.1,17.4])
            horizontal(x,v-3.85,v+3.85,'road',.092)
            for dx in np.arange(27,48,7):
                xx=np.array([dx,dx+3])*side
                line(xx,sy*np.interp(abs(xx),[19,33,52],[15.,17.1,17.4]))
    for side in (-1,1):
        for sy in (-1,1):
            # Rounded mouths of the service roads.
            xx,yy=side*18,sy*16
            polygon([(xx+side*u,yy+sy*v) for u,v in
                     [(-4,-8),(1,-7),(3,-5),(7,-4),(7,4),(4,5),(2,8),(-4,8)]],'road',.101)
    # Track bed follows the survey alignment from the median across the deck.
    track=curve([.7,.3,-.25,-.6,-1.15,-1.45,-1.95,-2.25])
    ribbon(y,track-3.24,track+3.24,'bed',.109)
    for offset in (-2.32,-.88,.88,2.32):
        line(track+offset,y,.115,.141,'steel')
    for sgn in (-1,1):
        for x0,x1 in ((left,inner),(east,right)):
            for edge in (x0+.29,x1-.29):
                sel=(sgn*y>24)
                line(edge[sel],y[sel])
            for i in range(1,3 if x0 is left else 4):
                xx=x0+(x1-x0)*i/(3 if x0 is left else 4)
                for a in range(6,68,8):
                    if 12<a<24:
                        continue
                    b=3 if a<44 else 4
                    yy=sgn*np.arange(a,a+b+1)
                    line(np.interp(yy,y,xx),yy)
        # Crosswalks, approach stop bars and small refuge islands.
        cy=sgn*31
        for x0,x1 in ((left,inner),(east,right)):
            lo,hi=np.interp(cy,y,x0),np.interp(cy,y,x1)
            for xx in np.arange(lo+.45,hi-.55,1.05):
                ribbon(np.array([cy-2.,cy+2.]),xx,xx+.49,'paint',.169)
            if (x0 is left)==(sgn>0):
                ribbon(np.sort(np.array([cy+sgn*3.4,cy+sgn*3.82])),lo+.22,hi-.22,'paint',.165)
        for sy in (-1,1):
            for yy in np.arange(14,20,.96)*sy:
                horizontal(np.array([25.,29.])*sgn,yy,yy+.44,'paint',.165)
        tip=[(6.7,-9),(9.5,-10),(10.7,-17),(9.7,-18),(7.7,-13)]
        for factor,key,dz in [(1,'cap',.19),(.72,'grass',.212)]:
            center=np.mean(tip,axis=0)
            polygon((center+(np.asarray(tip)-center)*factor)*sgn,key,dz)
    mats={'road':(.096,.097,.104),'paint':(.64,.62,.56),'paving':(.31,.292,.275),
          'cap':(.48,.46,.424),'concrete':(.23,.216,.20),'grass':(.115,.157,.069),
          'bed':(.225,.18,.15),'steel':(.34,.34,.33)}
    kit.mesh('Road 50 | Niepodleglosci crossing',{k:simple('Crossing | '+k,c,.86) for k,c in mats.items()})
    print('CROSS',len(kit.f),'faces',flush=True)


if __name__=='__main__':
    prepare()
