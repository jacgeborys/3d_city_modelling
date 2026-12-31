"""Validate simple deck and hip fits against the central height grid. py -3.14 -B scripts/city_roofs49_data.py"""
from collections import Counter
import json
import numpy as np
import cv2
from scipy.ndimage import label
from scipy.spatial import cKDTree
import shapely
from shapely.geometry import Polygon
from city_block47_data import BASE, DSM, D, ROOT

OUT = ROOT / 'output/audit49/finished'
KEEP = {135683,67553,160328,161918,93044,91060,11584,127759,11585,81816,59271,84204,150282,58583}


def sample(poly):
    a,b,c,d = poly.bounds
    j,i = int((BASE['y1']-d)*2),int((a-BASE['x0'])*2)
    if min(i,j)<0:
        return
    z = DSM[j:j+int(2*(d-b))+2,i:i+int(2*(c-a))+2]
    y,x = np.indices(z.shape)
    X,Y = BASE['x0']+(x+i+.5)/2,BASE['y1']-(y+j+.5)/2
    mask = shapely.contains_xy(poly.buffer(-.85),X,Y)
    good = mask & np.isfinite(z)
    if good.sum()<300 or good.sum()<.98*mask.sum():
        return
    return np.c_[X[good],Y[good]],z[good].astype(float),good,((x+3*y)%5==0)[good]


def interpolate(v,t,q):
    # Test the actual triangles, including ridges and concave boundaries.
    a,b,c = v[t,:2].transpose(1,0,2)
    u,w = b-a,c-a
    cross = lambda x,y: x[...,0]*y[...,1]-x[...,1]*y[...,0]
    det = cross(u,w)
    if np.any(abs(det)<1e-7):
        return
    xy = v[t,:2]
    mid = xy.mean(1)
    rad = np.linalg.norm(xy-mid[:,None,:],axis=2).max(1)
    ids = cKDTree(q).query_ball_point(mid,rad+.00001)
    i = np.repeat(np.arange(len(t)),[len(r) for r in ids])
    j = np.concatenate(ids).astype(int)
    d = q[j]-a[i]
    f,g = cross(d,w[i])/det[i],cross(u[i],d)/det[i]
    ok = (f>=-1e-6)&(g>=-1e-6)&(f+g<=1.000001)
    if len(np.unique(j[ok])) != len(q):
        return
    return t[i[ok]],j[ok],np.c_[1-f-g,f,g][ok]


def fit(poly,v,t,w):
    s = sample(poly)
    if s is None:
        return 'coverage'
    q,h,core,test = s
    if np.ptp(np.percentile(h,[3,97]))>8 or test.sum()<50:
        return 'mixed'
    ds = shapely.distance(shapely.points(q),poly.boundary)
    train = ~test
    a = ds[train]
    z = h[train]
    # Robust slope screen, then refine the intercept on all training cells.
    idx = np.linspace(0,len(a)-1,min(len(a),400)).astype(int)
    slopes = np.r_[0.,np.arange(.05,1.,.025)]
    diff = z[idx,None]-a[idx,None]*slopes
    k = np.argmin(np.median(abs(diff-np.median(diff,axis=0)),axis=0))
    slope = slopes[k]
    lo = float(np.median(z-a*slope))
    base = lo+ds*slope
    if np.mean(abs(h[train]-base[train])<.55)<.73:
        return 'poor_fit'
    new = lo+slope*shapely.distance(shapely.points(v[:,:2]),poly.boundary)
    if np.max(abs(v[:,2]-new))>4.5:
        return 'edge'
    weights = interpolate(v,t,q[test])
    if weights is None:
        return 'topology'
    tri,j,weights = weights
    def error(H):
        e = np.abs((H[tri]*weights).sum(1)-h[test][j])
        return np.median(e),np.percentile(e,90)
    before,p = error(v[:,2])
    after,r = error(new)
    if after>.30 or r>1.55:
        return 'validation'
    # Keep the boundary fixed. Only smooth interiors where the measured surface
    # error does not increase at either the median or the 90th percentile.
    edge = shapely.distance(shapely.points(v[:,:2]),poly.boundary)<.45
    _,index=np.unique(v,axis=0,return_inverse=True)
    tt=index.ravel()[t]
    edges=np.sort(np.vstack((tt[:,[0,1]],tt[:,[1,2]],tt[:,[2,0]])),axis=1)
    pairs,counts=np.unique(edges,axis=0,return_counts=True)
    edge |= np.isin(index.ravel(),pairs[counts==1])
    new[edge] = v[edge,2]
    keep = False
    for fraction in (1.,.65,.35):
        target = (v[:,2]+fraction*(new-v[:,2])).astype('f')
        proposed = error(target)
        if proposed[0]<=before and proposed[1]<=p and max(abs(target-v[:,2]))>.14:
            new,keep = target,True
            break
    if not keep:
        new = v[:,2].copy()
    # Raised clusters, filtered for isolated small vents or chimney stacks.
    mask = np.zeros_like(core)
    mask[core] = (h-base>.66)&(h-base<3.6)
    groups,n = label(mask)
    stacks = []
    for m in range(1,n+1):
        ids = groups[core]==m
        if not 3<=ids.sum()<=45:
            continue
        x,y = q[ids].mean(0)
        size = np.ptp(q[ids],axis=0)+.5
        if max(size)>4 or size.prod()>.7*ids.sum():
            continue
        stacks.append([x,y,np.median(base[ids]),np.percentile(h[ids],80),*size])
    if not stacks and not keep:
        return 'no_gain'
    return new,stacks,(slope,lo,before,after,p,r,*error(new))


def finish(poly, photo, geo):
    # Average perimeter bearings modulo 90 degrees for orthogonal services.
    d = np.diff(np.asarray(poly.exterior.coords),axis=0)
    weights = np.linalg.norm(d,axis=1)
    angle = np.angle(np.sum(weights*np.exp(4j*np.arctan2(d[:,1],d[:,0]))))/4
    q = sample(poly)[0]
    x = ((q[:,0]-geo["x0"])*photo.shape[1]/geo["w"]).astype(int)
    y = ((geo["y1"]-q[:,1])*photo.shape[0]/geo["h"]).astype(int)
    rgb = photo[y,x,::-1].astype(float)/255.
    lo,mid,hi = np.percentile(rgb,[15,50,85],axis=0)
    tone = None
    if np.max(hi-lo)<.24 and mid.min()>.15 and mid.max()<.85 and mid[1]<mid[0]*1.3:
        tone = np.round(np.maximum(.023,.465*mid**2.2),4).tolist()
    return round(float(angle),5),tone


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    b = np.load(D/'buildings.npz')
    z = np.load(D/'lidar_roofs_v2.npz')
    rv,rn,rb,fid = (b[k] for k in ('rv','rn','rb','fid'))
    start = np.r_[0,np.cumsum(rn)[:-1]]
    centre = np.add.reduceat(rv,start,axis=0)/rn[:,None]
    count = np.bincount(rb,minlength=len(fid))
    dist,ix = cKDTree(centre).query(z['gone'])
    gi,ti,wi = z['gi'],z['ti'],z['wi']
    assert all(np.all(np.diff(i)>=0) for i in [gi,ti,wi])
    v,t,w,tint = z['v'],z['t'],z['w'],z['tint']
    rows,why,parts = [],Counter(),[]
    photo = cv2.imread(str(D/'roof_photo.jpg'))
    geo = json.loads((D/'roof_photo.json').read_text())
    palace = b['palace']
    heights = b['height']
    for group,n in enumerate(np.bincount(gi)):
        if n<1 or n>36:
            why['multi_part']+=1
            continue
        k = np.searchsorted(gi,group)
        i = ix[k]
        f = int(fid[rb[i]])
        indices = ix[k:k+n]
        if np.max(dist[k:k+n])>.02 or count[rb[i]]!=n+int(n>1) or np.any(rb[indices]!=rb[i]) or f in KEEP or palace[rb[i]] or not 6<heights[rb[i]]<40:
            why['protected_or_complex']+=1
            continue
        if n>1:
            # Generated hips include a flat support polygon at eave height.
            spare = np.setdiff1d(np.flatnonzero(rb==rb[i]),indices)
            if len(spare)!=1:
                why['complex']+=1
                continue
            j = spare[0]
            base = rv[start[j]:start[j]+rn[j]]
            if np.ptp(base[:,2])>.02:
                why['complex']+=1
                continue
        faces = [Polygon(rv[start[e]:start[e]+rn[e],:2]) for e in indices]
        poly = faces[0] if n==1 else shapely.union_all(faces,grid_size=.005).buffer(.02,quad_segs=1).buffer(-.02,quad_segs=1).simplify(.04)
        if n>1:
            original = Polygon(base[:,:2])
            if not original.is_valid or (original.difference(poly).area>original.area*.025 or poly.difference(original.buffer(1.2)).area>original.area*.01):
                why['mixed_footprint']+=1
                continue
            # Retain the measured roof overhang for distance calculations.
        if poly.geom_type!='Polygon' or poly.interiors or poly.is_empty:
            why['courtyard_or_split']+=1
            continue
        if not poly.is_valid or not 135<poly.area<3200 or poly.area/poly.convex_hull.area<.62 or poly.buffer(-1).geom_type!='Polygon':
            why['outline']+=1
            continue
        a,b1 = np.searchsorted(ti,[group,group+1])
        c,d = np.searchsorted(wi,[group,group+1])
        if c==d or a==b1 or np.any(tint[a:b1]):
            why['protected_mesh']+=1
            continue
        vi,local = np.unique(t[a:b1].ravel(),return_inverse=True)
        vv = v[vi]
        fit0 = fit(poly,vv,local.reshape(-1,3),w[c:d])
        if isinstance(fit0,str):
            why[fit0]+=1
            continue
        new,plant,stats = fit0
        row = dict(smooth=bool(np.any(new!=vv[:,2])),fid=f,group=group,xy=[round(poly.centroid.x,2),round(poly.centroid.y,2)],stats=np.round(stats,4).tolist(),
                   plant=np.round(plant,3).tolist(),faces=int(b1-a),edges=int(d-c))
        row['yaw'],row['tone'] = finish(poly,photo,geo)
        rows.append(row)
        parts.append(np.c_[vv,new])
    print('selected',len(rows),'nonzero slope',sum(r['stats'][0]>0 for r in rows),'clusters',sum(len(r['plant']) for r in rows))
    print(why)
    (OUT/'report.json').write_text(json.dumps(dict(selected=rows,rejected=why),allow_nan=False))
    if rows:
        np.savez(OUT/'fit.npz',v=np.vstack(parts).astype('f'),start=np.cumsum([0]+[len(q) for q in parts]))


if __name__=='__main__':
    main()
