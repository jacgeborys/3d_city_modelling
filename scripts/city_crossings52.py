"""Blender -- build from v7, then -- check on v8. Station distances in metres."""
from pathlib import Path
import json
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output'
AUDIT = ROOT / 'data/work/city/current'
MASTER = OUT / 'Warsaw_city.blend'


class Approach:
    def __init__(self, name, origin, degrees, start, end):
        self.name, self.origin = name, np.array(origin)
        self.angle = np.deg2rad(degrees)
        c, s = np.cos(self.angle), np.sin(self.angle)
        self.axes = np.array([[c,s],[-s,c]])
        self.start, self.end = start, end
        self.stations = np.arange(start,end+.25,.5)

    def xy(self,s,v):
        return self.origin + np.stack(np.broadcast_arrays(s,v),-1) @ self.axes

    def local(self,p):
        return ((p[:,:2]-self.origin) @ self.axes.T).T

    def lanes(self,side):
        return 3 if self is OBO or side<0 else 2

    def centre(self,s,side):
        # Local OSM axes, widened at the fork to match the municipal 2021 photoplan.
        if self is OBO:
            mid = np.interp(s,[-150,-120,-80,-60,-40,-20,0,20,40,60,80,100,120,140,160,190],
                            [-12,-9.4,-5.7,-3.9,-2.5,-1.7,-1,-.55,-.4,-.65,-1,-1.75,-2.6,-3.95,-5.5,-8.1])
            return mid+side*6.66
        return side*np.interp(s,[-6,0,10,20,36,52,60,80,100,140,165,184],
                              [3.8,3.8,4.35,6.1,9,12.5,13.9,16.1,16,16,16,15] if side>0
                              else [3.8,3.8,4.6,6.35,9.85,13.6,15,16.7,17.2,16.3,15.7,15.2])

    def width(self,s,side):
        if self is OBO:
            return 5.85
        return np.interp(s,[0,12,42],[3.57,3.75,5.4 if side<0 else 3.78])

    def level(self,s):
        # Deck tops at Obozowa and the abutment of 186, then the upper
        # envelopes of the embankments. Do not follow the tram trench.
        if self is OBO:
            return np.interp(s,[-150,-130,-100,-60,-40,-20,0,20,40,60,85,110,130,160,176,190],
                             [-4.18,-3.64,-2.7,-1.51,-.93,-.62,-.51,-.58,-.8,-1.19,-1.88,-2.53,-3.25,-4.43,-4.74,-4.85])
        return np.interp(s,[-6,0,16,30,50,80,110,140,165,184],
                         [-17.2,-17.16,-17.26,-17.42,-17.72,-18.05,-18.59,-19.43,-20.21,-20.86])

    def lane(self,s,side,j):
        if self is GDA and side<0:
            # The third eastbound lane opens after the bridge.
            return self.centre(s,side) + np.interp(s,[0,12,42],[-1.65,-1.65,-3.4])+3.4*j
        return self.centre(s,side) + (j-(self.lanes(side)-1)/2)*3.48

    def active(self,s,side,j):
        return (s>=43) if self is GDA and side<0 and j==2 else np.ones_like(s,bool)

    def footprint(self,s,v):
        inside = (s>=self.start)&(s<=self.end)
        return inside & ((abs(v-self.centre(s,1))<self.width(s,1)+1.2) |
                         (abs(v-self.centre(s,-1))<self.width(s,-1)+1.2))


OBO = Approach('Obozowa',[-2822,1516],-76,-150,190)
GDA = Approach('Gdanski east',[986,3251],27.5,-6,184)


def conflicts(p):
    s,v = GDA.local(p)
    return (OBO.footprint(*OBO.local(p)) | GDA.footprint(s,v) |
            ((s>0)&(s<184)&(abs(v)<5.3)))


def traffic(groups):
    rng = np.random.default_rng(520)
    new = {k:[] for k in ('car','suv','van')}
    for a in (OBO,GDA):
        for key,q in groups.items():
            s,v = a.local(q)
            along = abs(np.cos(q[:,3]-a.angle))>.79
            replace = a.footprint(s,v)&along
            if a is GDA and key=='tram':
                replace = (s<49)&(s>-20)&(abs(v)<6)
            groups[key] = q[~replace]
        for side in (-1,1):
            for j in range(a.lanes(side)):
                # Independent headways avoid a line of vehicles abreast on
                # every lane. Leave room at the joins with existing traffic.
                positions = a.start+9+np.cumsum(np.r_[rng.uniform(0,53),
                                                      rng.uniform(19,86,20)])
                for s in positions[positions<a.end-9]:
                    if not a.active(s,side,j):
                        continue
                    p = a.xy(s,a.lane(s,side,j))
                    slope = (a.lane(s+1,side,j)-a.lane(s-1,side,j))/2
                    yaw = a.angle+np.arctan(slope)+(np.pi if side>0 else 0)
                    key = rng.choice(list(new),p=[.72,.20,.08])
                    new[key].append([*p,a.level(s),yaw])
    for k,rows in new.items():
        if rows:
            groups[k] = np.vstack([groups[k],np.array(rows,dtype='f')])
    print('CROSSINGS vehicles',sum(map(len,new.values())),flush=True)


def model(a):
    import bpy
    from city_street import Kit,simple
    from city_shape import height
    kit = Kit()
    s = a.stations
    z = a.level(s)

    def band(lo,hi,mat,up=0,depth=0,mask=None,base=z):
        left,right = [np.c_[a.xy(s,v),base+up] for v in (lo,hi)]
        valid = slice(None) if mask is None else mask[:-1]
        def surface(l,r):
            q = np.stack([l[:-1],l[1:],r[1:],r[:-1]],1)[valid].reshape(-1,3)
            if len(q):
                kit.add(q,np.arange(len(q)).reshape(-1,4),mat)
        surface(left,right)
        if depth:
            d = np.array([0,0,depth])
            surface(left-d,left)
            surface(right,right-d)
            surface(right-d,left-d)

    for side in (-1,1):
        m,w = a.centre(s,side),a.width(s,side)
        band(m-w,m+w,'asphalt',depth=.32)
        band(m-w+.15,m+w-.15,'girder',-.31,.74)
        for edge in (-1,1):
            pos = m+edge*(w-.29)
            band(pos-.086,pos+.086,'paint',.029)
            pos = m+edge*(w+.15)
            barrier = ((s>=-63)&(s<=109)) if a is OBO else (s>=12)&(s<=145)
            band(pos-.15,pos+.15,'kerb',.21,.67,barrier)
            band(pos-.09,pos+.09,'rail',.77,.6,barrier)
        for j in range(1,a.lanes(side)):
            line = (a.lane(s,side,j-1)+a.lane(s,side,j))/2
            band(line-.085,line+.085,'paint',.03,mask=(s%9<3.5)&a.active(s,side,j))
    if a is OBO:
        mid = a.centre(s,1)-6.66
        band(mid-.82,mid+.82,'kerb',.09,.52)
        band(mid-.26,mid+.26,'rail',.8,.72)
        for u in (-44,-21,23,48,74,94):
            for side in (-1,1):
                p = a.xy(u,a.centre(u,side))
                kit.box([*p,a.level(u)-10],[1.35,4,9],'kerb',a.angle)
    else:
        lo = a.centre(s,-1)+a.width(s,-1)
        hi = a.centre(s,1)-a.width(s,1)
        band(lo,hi,'kerb',.1,.64,s<42)
        band(lo+.12,hi-.12,'grass',.12,mask=(s>18)&(s<42))
        # Lower tram alignment visible between the two road branches.
        bed = np.interp(s,[42,60,90,120,150,184],[-23.23,-23.38,-23.5,-23.85,-24.4,-24.59])
        band(-3.4,3.9,'bed',mask=s>=42,base=bed)
        for side in (-1,1):
            rail = np.interp(s,[42,80,160,184],[.32,.46,.39,.35])+side*1.93
            for off in (-.72,.72):
                band(rail+off-.065,rail+off+.065,'rail',.09,.12,s>=42,bed)
            edge = hi if side>0 else lo
            band(edge-.14,edge+.14,'girder',-.12,6.8,(s>=42)&(s<154))
        kit.box([*a.xy(42,.25),-24],[.8,8.6,5.6],'portal',a.angle)
    palette = dict(asphalt=(.096,.096,.105),kerb=(.35,.34,.31),paint=(.62,.61,.56),
                   rail=(.245,.26,.27),girder=(.24,.23,.213),grass=(.147,.174,.075),
                   bed=(.195,.172,.143),portal=(.022,.023,.024))
    obj = kit.mesh('Road 52 | '+a.name,{k:simple('Road 52 | '+k,c,.86) for k,c in palette.items()})
    bpy.context.view_layer.update()
    errors,margins = [],[]
    for side in (-1,1):
        for j in range(a.lanes(side)):
            ok = a.active(s,side,j)&(s>a.start)&(s<a.end)
            pts = a.xy(s,a.lane(s,side,j))[ok]
            margins.extend(z[ok]-height(*pts.T))
            for (x,y),h in zip(pts,z[ok]):
                hit,pt,_,_ = obj.ray_cast((x,y,h+5),(0,0,-1),distance=6)
                errors.append(abs(pt.z-h) if hit else 6.)
    stats = dict(samples=len(errors),max_error=float(max(errors)),min_margin=float(min(margins)),
                 grade=float(np.max(abs(np.gradient(z,.5)))),faces=len(obj.data.polygons))
    print(a.name,stats,flush=True)
    assert max(errors)<.08 and min(margins)>0 and stats['grade']<.05
    return stats


def main():
    import bpy
    from city_street import drop_faces
    import city_master50 as master
    sc = bpy.context.scene
    if sys.argv[-1]=='check':
        assert sc.get('crossings52')
        info = json.loads((AUDIT/'profile.json').read_text())
        for a in (OBO,GDA):
            assert len(bpy.data.objects['Road 52 | '+a.name].data.polygons)==info[a.name]['faces']
        master.MASTER,master.AUDIT = MASTER,AUDIT
        master.check()
        return
    assert sys.argv[-1]=='build' and sc.get('paryska51') and not sc.get('crossings52')
    assert Path(bpy.data.filepath).resolve()==OUT/'Warsaw_city_v7.blend'
    if MASTER.exists():
        raise FileExistsError(MASTER)
    AUDIT.mkdir(parents=True,exist_ok=True)
    def obsolete(p):
        u,v = OBO.local(p)
        s,t = GDA.local(p)
        return ((abs(u)<50)&(abs(v)<21)) | ((s>.35)&(s<59)&(abs(t)<16))
    removed = drop_faces(bpy.data.objects['Special | bridges'],obsolete)
    assert removed>0
    stats = {a.name:model(a) for a in (OBO,GDA)}
    stats['removed'] = removed
    sc['crossings52'] = True
    sc.render.filepath = (OUT/'renders/Warsaw_manual.png').as_posix()
    result = bpy.ops.wm.save_as_mainfile(filepath=str(MASTER),copy=True,compress=False,relative_remap=True)
    assert 'FINISHED' in result
    (AUDIT/'profile.json').write_text(json.dumps(stats,indent=2))


if __name__=='__main__':
    sys.path.insert(0,str(ROOT/'scripts'))
    main()
