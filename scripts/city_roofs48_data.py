"""Fit simple flat roofs and locate raised clusters. py -3.14 scripts/city_roofs48_data.py"""
import json
import numpy as np
from scipy.ndimage import label
from shapely.geometry import Polygon
import city_block47_data as R
from city_roofs48 import theatre

OUT = R.ROOT / "output/audit48"
# FID, estimated street elevation. Mixed levels and courtyards deliberately excluded.
SITES = {91060:-1.6,11584:-.8,127759:-.6,11585:-.5,81816:-.7,59271:-1.}


def measure(r, ground):
    x,y = r.min(0)
    a,b = r.max(0)
    m = R.BASE
    j,k = int((m["y1"]-b)*2)-6,int((x-m["x0"])*2)-6
    z = R.DSM[j:j+int(2*(b-y))+13,k:k+int(2*(a-x))+13]
    yy,xx = np.indices(z.shape)
    q = np.c_[m["x0"]+(k+xx.ravel()+.5)*.5,m["y1"]-(j+yy.ravel()+.5)*.5]
    core = R.inside(r,q) & (R.distance(r,q) > .85) & np.isfinite(z.ravel())
    # Reserve a spatially distributed fifth of the interior for a height check.
    test = ((xx+3*yy).ravel()%5 == 0)
    roof = float(np.median(z.ravel()[core & ~test]))
    residual = float(np.median(abs(z.ravel()[core & test]-roof)))
    if residual > .65:
        raise ValueError(f'Check mixed levels, error {residual:.2f} m')
    rel = z.ravel()-roof
    groups,n = label((core & (rel>.58) & (rel<4.2)).reshape(z.shape))
    plant = []
    for group in range(1,n+1):
        ids = groups.ravel()==group
        if not 3 <= ids.sum() <= 240:
            continue
        shape = Polygon(q[ids]).convex_hull.buffer(.23).minimum_rotated_rectangle
        corners = np.array(shape.exterior.coords)[:4]
        u,v = corners[1]-corners[0],corners[2]-corners[1]
        if shape.area > ids.sum()*.55 or not Polygon(r).covers(shape):
            continue
        plant.append([*corners.mean(0),np.linalg.norm(u),np.linalg.norm(v),
                      np.arctan2(u[1],u[0]),roof-ground,
                      roof-ground+float(np.percentile(rel[ids],80))])
    return dict(ground=ground,levels=[dict(z=roof-ground,below=0.,polys=[[r.tolist()]])],
                plant=np.round(plant,4).tolist(),near=[],roofs=[],validation=round(residual,3))


def build():
    B = np.load(R.D/'buildings.npz')
    ix = B['fid'][B['rb']]
    start = np.r_[0,np.cumsum(B['rn'])[:-1]]
    data = {}
    for fid,g in SITES.items():
        i, = np.flatnonzero(ix==fid)
        ring = B['rv'][start[i]:start[i]+B['rn'][i],:2]
        p = Polygon(ring).simplify(.22)
        assert p.is_valid and not p.interiors
        entry = measure(np.asarray(p.exterior.coords)[:-1],g)
        print(fid,round(entry['levels'][0]['z'],1),entry['validation'],len(entry['plant']))
        data[fid] = entry
    OUT.mkdir(exist_ok=True,parents=True)
    (OUT/'roofs.json').write_text(json.dumps(data,allow_nan=False))



def equipment():
    for x0,x1,y0,y1,base in [(-15,21,-99,-71,46.35),(-44,-27,-69,-47,21.5),(-44,-17,-42,-26,27),(35,50,-65,-55,22.6),(-31,34,-116,-105,32.25),(-45,51,-130,-128,21.3),(-78,-24,-14,-2,17.85),(24,77,-14,-2,17.85)]:
        y,x = np.mgrid[y0:y1:.5,x0:x1:.5]
        X,Y,_=theatre(x,y,0)
        h=R.DSM[((R.BASE['y1']-Y)*2).astype(int),((X-R.BASE['x0'])*2).astype(int)]+3.89-base
        l,n=label((h>.48)&(h<3.4))
        for i in range(1,n+1):
            m=l==i
            if 3<=m.sum()<=68:
                yield [round(float(t),2) for t in (x[m].mean(),y[m].mean(),base,np.ptp(x[m])+.5,np.ptp(y[m])+.5,np.median(h[m]))]


if __name__ == '__main__':
    build()
    (OUT/'teatr.json').write_text(json.dumps(list(equipment()),allow_nan=False))
