"""Measure steep and shallow roofs above existing footprints. Run with py -3.14."""
import json
from pathlib import Path
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
from scipy.spatial import Delaunay
from scipy.ndimage import label

ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "data/work/auto"
D = ROOT / "data/work/city"
OUT = ROOT / "output/audit47"
BASE = json.loads((A/"prep.json").read_text())["dsm"]
DSM = np.load(A/"dsm_050.npy", mmap_mode="r")


def distance(r, q):
    out = np.full(len(q), np.inf)
    for a, b in zip(r, np.roll(r, -1, 0)):
        v = b-a
        u = q-a
        t = np.clip((u*v).sum(1)/max(1e-8, v@v), 0, 1)
        out = np.minimum(out, np.linalg.norm(u-t[:, None]*v, axis=1))
    return out


def inside(r, q):
    x, y = q.T
    mask = np.zeros(len(x), bool)
    for (a,b), (c,d) in zip(r, np.roll(r,-1,0)):
        if d != b:
            mask ^= ((y>b)!=(y>d)) & (x < a+(c-a)*(y-b)/(d-b))
    return mask


def simplify(v, h, ring):
    """Keep roof edges, then retain the worst height discrepancy per triangle."""
    keep = np.zeros(len(v),bool)
    keep[:len(ring)] = True
    for _ in range(32):
        tin = Delaunay(v[keep])
        ids = np.flatnonzero(keep)
        i = np.flatnonzero(~keep)
        k = tin.find_simplex(v[i])
        transform = tin.transform[k]
        w = np.einsum("ijk,ik->ij",transform[:,:2],v[i]-transform[:,2])
        z = (np.c_[w,1-w.sum(1)] * h[ids[tin.simplices[k]]]).sum(1)
        err = np.abs(h[i]-z)
        bad = np.flatnonzero((k>=0) & (err>.065))
        if not len(bad):
            return ids[tin.simplices]
        worst = bad[np.argsort(-err[bad])]
        keep[i[worst[np.unique(k[worst],return_index=True)[1]]]] = True
    raise ValueError("Roof reduction failed to converge")


def roof(p, roofs, stacks):
    r = np.array(p.exterior.coords)[:-1]
    a,b,c,d = p.bounds
    i,j = int(2*(a-BASE["x0"]))-2, int(2*(BASE["y1"]-d))-2
    z = DSM[j:j+int(2*(d-b))+6, i:i+int(2*(c-a))+6]
    y,x = np.indices(z.shape)
    q = np.c_[BASE["x0"]+(x.ravel()+i+.5)*.5, BASE["y1"]-(y.ravel()+j+.5)*.5]
    dist = distance(r,q)
    core = inside(r,q) & (dist>.65) & np.isfinite(z.ravel())
    h = z.ravel()[core]
    u = dist[core]
    # Least absolute deviation suppresses dormers, chimneys and tree crowns.
    fits = []
    for slope in np.arange(.05, 1., .01):
        lo = np.median(h-u*slope)
        err = np.abs(h-lo-u*slope)
        fits.append((np.median(err), lo, slope))
    mae, eave, slope = min(fits)
    top = np.percentile(h, 98)
    cover = p.buffer(.34, join_style=2)
    edge = cover.exterior
    samples = np.r_[np.arange(0, edge.length, 2.), np.cumsum(np.linalg.norm(np.diff(np.array(edge.coords),axis=0),axis=1))[:-1]]
    ring = np.array([edge.interpolate(s).coords[0] for s in np.unique(samples)]).round(3)
    v = np.vstack((ring, q[core])).round(3)
    H = np.minimum(top,eave+slope*np.maximum(0,distance(ring,v)-.34))
    tri = simplify(v,H,ring)
    aa, bb, cc = v[tri].transpose(1,0,2)
    twice_area = (bb[:,0]-aa[:,0])*(cc[:,1]-aa[:,1])-(cc[:,0]-aa[:,0])*(bb[:,1]-aa[:,1])
    tri = tri[inside(ring,v[tri].mean(1)) & (twice_area > 1e-8)]
    used, remap = np.unique(tri.ravel(), return_inverse=True)
    roofs.append([np.c_[v,H][used].round(3).tolist(), remap.reshape(-1,3).tolist()])
    excess = z.ravel()-eave-dist*slope
    labels,n = label((core & (excess>.85) & (excess<3.6)).reshape(z.shape))
    for k in range(1,n+1):
        m = labels.ravel()==k
        if not 3 <= m.sum() <= 22: continue
        x,y = q[m].mean(0)
        base = eave+np.median(dist[m])*slope
        stacks.append([round(x,2),round(y,2),round(base,2),round(float(np.percentile(z.ravel()[m],80)),2)])
    print(round(p.area), "m2 eave/slope/median absolute residual", *(round(float(t),2) for t in (eave,slope,mae)))
    return eave


def build():
    B = np.load(D/"buildings.npz")
    idx = B["fid"][B["rb"]]
    v,n = B["rv"],B["rn"]
    start = np.r_[0,np.cumsum(n)[:-1]]
    data = {}
    for fid,ground in [(67553,1.35),(160328,1.25),(161918,1.4),(93044,1.4)]:
        parts = [Polygon(v[start[i]:start[i]+n[i],:2]).buffer(0) for i in np.where(idx==fid)[0]]
        foot = unary_union(parts).buffer(.08,join_style=2).buffer(-.08,join_style=2).simplify(.25)
        levels,roofs,stacks = [],[],[]
        upper = [s.simplify(.25) for s in parts[1:]] if fid==67553 else [foot]
        def level(ps,z,below):
            return dict(polys=[[np.array(p.exterior.coords)[:-1].round(3).tolist()] for p in ps],z=float(z-ground),below=below)
        if fid==67553: levels.append(level([foot],5.9,0))
        h = [roof(p,roofs,stacks) for p in upper]
        levels.append(level(upper,min(h),levels[0]["z"] if levels else 0))
        # Close any difference in eave height at the two ends of the same building.
        for (points,_),h0 in zip(roofs,h):
            for point in points: point[2] -= ground+h0-min(h)
        data[str(fid)] = dict(levels=levels, roofs=roofs, ground=ground, stacks=stacks, near=[], plant=[])
    OUT.mkdir(exist_ok=True,parents=True)
    (OUT/"block.json").write_text(json.dumps(data,separators=(",",":")))
    print("buildings",len(data),"stacks",sum(len(q["stacks"]) for q in data.values()))


if __name__=="__main__":
    build()
