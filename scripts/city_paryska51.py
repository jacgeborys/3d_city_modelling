"""Rebuild the Paryska crossing from v6. Blender -- build or check."""
import json
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output'
AUDIT = OUT / 'audit51'
MASTER = OUT / 'Warsaw_city_v7.blend'
NAME = 'Road 51 | Aleja Stanow Zjednoczonych'
ORIGIN = np.array([4150., -508.])
ANGLE = np.deg2rad(24.7)
C, S = np.cos(ANGLE), np.sin(ANGLE)
FRAME = np.array([[C, S], [-S, C]])
START, END = -194, 510


def xy(s, v):
    return ORIGIN + np.stack(np.broadcast_arrays(s, v), -1) @ FRAME


def level(s):
    # Keep the survey's upper samples on span 228. The two endpoints
    # and both connecting ramps were sampled on the lower roadway.
    return np.interp(s, [-194,-175,-141,-101,-65,-5,50,91,117,138,165,200,226,272,330,410,510],
                     [-20.28,-20.56,-21.12,-21.98,-22.72,-24.08,-25.46,-26.61,
                      -27.54,-27.91,-28.31,-29.22,-29.91,-30.41,-30.64,-30.79,-30.97])


def alignment(s):
    # Warsaw municipal photoplan 2021, checked against OSM carriageways.
    mid = np.interp(s, [-194,-162,-105,0,120,204,315,510],
                    [1.35,1.05,.26,0,.3,.85,1.6,1.35])
    half = np.interp(s, [-194,122,165,219,272,312,353,510],
                     [.48,.48,.65,1.62,3.52,4.35,4.5,4.55])
    return mid, half


def traffic(groups):
    rng = np.random.default_rng(5151)
    for k, q in groups.items():
        s,v = ((q[:,:2]-ORIGIN) @ FRAME.T).T
        # Leave cross traffic on Paryska and on the upper transverse deck.
        along = abs(np.cos(q[:,3]-ANGLE)) > .82
        conflict = ((s>START-4)&(s<END+4)&(abs(v)<17)&along)
        groups[k] = q[~conflict]
    cars = {k:[] for k in ('car','suv','van')}
    for side in (-1,1):
        for lane in range(3):
            s = START+rng.uniform(11,54)
            while s < END-10:
                mid, half = alignment(s)
                p = xy(s, mid+side*(half+2+3.45*lane))
                key = rng.choice(list(cars), p=[.71,.23,.06])
                cars[key].append([*p,level(s),ANGLE+(np.pi if side>0 else 0)])
                s += rng.uniform(34,90)
    for k, q in cars.items():
        if q:
            groups[k] = np.vstack([groups[k],np.array(q,dtype='f')])
    print('PARYSKA vehicles',sum(map(len,cars.values())),flush=True)


def build():
    import bpy
    from city_street import Kit, simple, drop_faces
    from city_shape import height
    scene = bpy.context.scene
    assert scene.get('roads50') and not scene.get('paryska51')
    if MASTER.exists():
        raise FileExistsError(MASTER)
    AUDIT.mkdir(exist_ok=True)

    def old(p):
        x,y = p[:,:2].T
        s,v = ((p[:,:2]-ORIGIN) @ FRAME.T).T
        return (((s>-129)&(s<135)&(abs(v)<19)) |
                ((x>3980)&(x<4059)&(y>-558)&(y<-530)) |
                ((x>4025)&(x<4064)&(y>-589)&(y<-551)))
    removed = drop_faces(bpy.data.objects['Special | bridges'],old)
    assert removed>0
    kit = Kit()
    def strip(a,b,mat,mask):
        faces = np.stack([a[:-1],a[1:],b[1:],b[:-1]],1)[mask].reshape(-1,3)
        if len(faces):
            kit.add(faces,np.arange(len(faces)).reshape(-1,4),mat)

    def band(s,a,b,z,mat,dz=0,depth=0,keep=None):
        mask = slice(None) if keep is None else keep[:-1]
        left,right = [np.c_[xy(s,v),z+dz] for v in (a,b)]
        strip(left,right,mat,mask)
        if depth:
            d = np.array([0,0,depth])
            strip(left-d,left,mat,mask)
            strip(right,right-d,mat,mask)
            strip(right-d,left-d,mat,mask)

    s = np.arange(START,END+.25,.5)
    z = level(s)
    mid, half = alignment(s)
    deck = (s>=-146)&(s<=133)
    band(s,mid-half,mid+half,z,'median',.16,.22)
    band(s,mid-.29,mid+.29,z,'concrete',.77,.68,s<171)
    band(s,mid-half+.18,mid+half-.18,z,'grass',.17,keep=s>=171)
    for sign in (-1,1):
        edge = mid+sign*half
        def lane(a,b,*args,**kwargs):
            lo,hi = edge+sign*a, edge+sign*b
            band(s,np.minimum(lo,hi),np.maximum(lo,hi),z,*args,**kwargs)
        lane(0,10.94,'road',0,.28)
        lane(-.07,.08,'concrete',.23,.25)
        lane(.25,.42,'paint',.029)
        for k in (3.77,7.22):
            lane(k-.087,k+.087,'paint',.029,keep=(s+195)%9<3.5)
        merge = (s>(-154 if sign>0 else -147))&(s<(-82 if sign>0 else -92))
        lane(10.49,10.69,'paint',.03,keep=~merge | (s%3<1.5))
        lane(10.94,11.86,'concrete',.14,.47,deck&~merge)
        lane(11.45,11.69,'steel',.84,.71,deck&~merge)
        lane(.1,10.85,'girder',-.27,.84,deck)
        for station in (-119,-86,-53,-20,22,55,88,119):
            at = xy(station,sign*6)
            kit.box([*at,level(station)-11],[1.45,4.25,10],'concrete',ANGLE)

    # The two northern branches converge before meeting the main deck.
    # Use x stations for the curved ramps to preserve the existing west joins.
    def ramp(xs,ys,zs,widths):
        x = np.linspace(xs[0],xs[-1],180)
        y,h,w = [np.interp(x,xs,a) for a in (ys,zs,widths)]
        path = np.c_[x,y]
        tang = np.gradient(path,axis=0)
        n = np.c_[-tang[:,1],tang[:,0]] / np.linalg.norm(tang,axis=1)[:,None]
        u,v = ((path-ORIGIN)@FRAME.T).T
        h = np.where(abs(v)<14,level(u)+.006,h)
        def ribbon(lo,hi,mat,up,depth,mask):
            a,b = [np.c_[path+n*t[:,None],h+up] for t in (lo,hi)]
            strip(a,b,mat,mask[:-1])
            if depth:
                d = np.array([0,0,depth])
                strip(a-d,a,mat,mask[:-1])
                strip(b,b-d,mat,mask[:-1])
                strip(b-d,a-d,mat,mask[:-1])
        ribbon(-w,w,'road',0,1.05,x>0)
        for side in (-1,1):
            outer = side*w
            visible = abs(v+outer)>11.55
            ribbon(outer-side*.51-.08,outer-side*.51+.08,'paint',.032,0,visible)
            ribbon(outer-.13,outer+.13,'steel',.67,.75,visible&(x>4001))

    ramp([3976,3991,4006,4020,4034,4050,4066,4077],
         [-542,-545.6,-548,-549.1,-549.4,-547.8,-543.4,-539.3],
         [-20.51,-20.86,-21.28,-21.5,-21.7,-21.99,-22.28,-22.52],
         [3.7,3.8,4,4,3.9,3.4,2.1,1.15])
    ramp([3976,3986,3997,4008,4022],
         [-535.5,-538.9,-542.5,-545.7,-549.1],
         [-21.02,-21.25,-21.43,-21.5,-21.56],[3.6,3.5,3.25,2.6,1.8])
    ramp([4027,4031,4036,4042,4051,4063,4076],
         [-593,-586,-579,-573,-566.9,-560.5,-554.8],
         [-21.18,-21.37,-21.55,-21.76,-21.99,-22.19,-22.51],
         [3.7,3.85,3.85,3.8,3.65,2.8,1.35])
    colors = dict(road=(.098,.097,.103),paint=(.61,.60,.55),steel=(.25,.27,.28),
                  girder=(.24,.235,.22),concrete=(.39,.38,.35),grass=(.15,.187,.081),
                  median=(.20,.19,.175))
    obj = kit.mesh(NAME,{k:simple('Road 51 | '+k,c,.86) for k,c in colors.items()})
    # Check the completed mesh as well as the terrain under it.
    bpy.context.view_layer.update()
    margins = []
    errors = []
    for offset in (-8.9,-5.45,-2,2,5.45,8.9):
        p = xy(s,mid+np.sign(offset)*half+offset)
        margins.append(z-height(*p.T))
        for (x,y),h in zip(p[1:-1],z[1:-1]):
            hit,point,_,_ = obj.ray_cast((x,y,h+6),(0,0,-1),distance=7)
            errors.append(abs(point.z-h) if hit else 7.)
    clearance = np.min(margins,axis=0)
    stats = dict(faces=len(obj.data.polygons),removed=removed,metres=END-START,
                 max_grade=float(abs(np.gradient(z,.5)).max()),
                 underpass=float(clearance[abs(s)<7].min()-1.11),
                 minimum_surface_margin=float(clearance.min()),buried=int((clearance<0).sum()),
                 lane_samples=len(errors),max_surface_error=float(max(errors)))
    print('PARYSKA',stats,'worst station',s[clearance.argmin()],flush=True)
    assert stats['underpass']>4.5 and stats['max_grade']<.04
    assert not stats['buried'] and max(errors)<.09
    scene['paryska51'] = True
    scene.render.filepath = (OUT/'renders/Warsaw_v7_manual.png').as_posix()
    result = bpy.ops.wm.save_as_mainfile(filepath=str(MASTER),copy=True,compress=False,relative_remap=True)
    assert 'FINISHED' in result
    (AUDIT/'profile.json').write_text(json.dumps(stats,indent=2))


if __name__ == '__main__':
    import bpy
    sys.path.insert(0,str(ROOT/'scripts'))
    if sys.argv[-1]=='build':
        assert Path(bpy.data.filepath).resolve()==OUT/'Warsaw_city_v6.blend'
        build()
    elif sys.argv[-1]=='check':
        import city_master50 as master
        master.MASTER,master.AUDIT = MASTER,AUDIT
        assert bpy.context.scene.get('paryska51')
        assert len(bpy.data.objects[NAME].data.polygons)==json.loads((AUDIT/'profile.json').read_text())['faces']
        master.check()
