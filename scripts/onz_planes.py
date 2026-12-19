"""Fit the WFC west wall and register three observed Q22 facets on the survey shell."""
import json,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).parent.resolve()))
import onz_prepare as prep
import rondo1_fit as r1
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union
from osgeo import gdal
from scipy.ndimage import gaussian_filter1d

OUT=r1.OUT
tag=sys.argv[1]
out=OUT/(tag+"_geometry.json")
report=OUT/(tag+"_planes.json")
if out.exists() or report.exists():
    raise FileExistsError(tag)
data=json.loads((OUT/"Rondo1_v3_geometry.json").read_text())
r1.fit=data["stats"]["rondo1"]
raw=np.loadtxt(OUT/"ONZ_pair.csv",delimiter=",",skiprows=1)
cloud=raw[raw[:,3]==6,:3]-[*prep.CENTRE,113.96136474609375]
pic=gdal.Open(str(prep.ROOT/"data/work/obl2022/E.jpeg"))
assert (pic.RasterXSize,pic.RasterYSize)==(14043,9933)


def register(name,a,b,bounds,window,quad):
    a=np.array(a,float)
    axis=b-a
    axis/=np.linalg.norm(axis)
    normal=np.array([axis[1],-axis[0]])
    t=(cloud[:,:2]-a)@axis
    d=(cloud[:,:2]-a)@normal
    z=cloud[:,2]
    left,right=bounds
    inside=(t>left)&(t<right)&(abs(d)<3)
    wall=inside&(z>42)&(z<122)
    roof=inside&(z>145)&(z<160)
    x,y,w,h=window
    tile=OUT/(name+"_ONZ_E.png")
    if not tile.exists():
        gdal.Translate(str(tile),pic,format="PNG",srcWin=window)
    result=dict(a=a.tolist(),axis=axis.tolist(),normal=normal.tolist(),
                wall_points=int(wall.sum()),upper_points=int(roof.sum()),
                window=window,manual_quad=quad,quad=quad,bounds=bounds,fit=False)
    # No plane extrapolation from sparse glass. Restrict photo to the existing
    # central facets in this case and retain the original building geometry.
    if wall.sum()<300:
        return result
    test=wall&((np.floor(z/5).astype(int)%3)==0)
    train=wall&~test
    # Use one vote per metre of frontage so dense flight strips do not dominate.
    bins=np.arange(np.ceil(left),np.floor(right))
    samples=[(np.median(t[m]),np.median(d[m])) for k in bins
             if (m:=train&(t>=k)&(t<k+1)).sum()>12]
    assert len(samples)>16
    slope,offset=np.polyfit(*np.array(samples).T,1)
    err=abs(slope*t[test]+offset-d[test])/np.hypot(slope,1)
    assert len(err)>200 and np.median(err)<.2 and np.mean(err<.5)>.84
    result.update(fit=True,coeff=[slope,offset],held_out=len(err),
                  median_m=float(np.median(err)),within_half_m=float(np.mean(err<.5)),
                  p90_m=float(np.percentile(err,90)))
    # Seek the strongest coherent intensity boundary near each reviewed edge.
    # Restrict the search to the same tower, never the whole image.
    gray=gdal.Open(str(tile)).ReadAsArray().mean(axis=0)
    grad=abs(gaussian_filter1d(gray,3.0,axis=1,order=1))
    refined=np.array(quad,float)
    for i,j in [(0,3),(1,2)]:
        u=np.linspace(.06,.94,150)
        px,py=(refined[i,:,None]*(1-u)+refined[j,:,None]*u)
        scores=[]
        for da in range(-14,15,2):
            for db in range(-14,15,2):
                ix=np.rint(px+da*(1-u)+db*u-x).astype(int)
                scores.append((np.median(grad[np.rint(py-y).astype(int),ix]),da,db))
        score,da,db=max(scores)
        if score>.6 and max(abs(da),abs(db))<14:
            refined[i,0]+=da
            refined[j,0]+=db
    result["quad"]=refined.tolist()
    return result


# Coordinates picked in the full E export by the rooftop fan array and
# tapering roof (WFC), and the pentagonal crown by Grzybowska (Q22).
planes={
    "WFC":register("WFC",[204.2,50.3],[212.2,24.8],[.65,27.48],
                   [6000,2070,786,2262],[[6220,2460],[6551,2360],[6530,3928],[6212,4027]]),
    "Q22":register("Q22",[-32,304],[-21,266],[5.8,34.8],
                   [2490,4270,1020,2480],[[2750,5130],[3195,5058],[3300,6330],[2844,6398]])}


def shaft(r,edge):
    # Work in the axes recovered by the front fit. Use the same side planes
    # only over the straight part of the slab below the curved roof.
    u=(edge[1]-edge[0])/np.linalg.norm(edge[1]-edge[0])
    v=np.array([-u[1],u[0]])
    t,d=((cloud[:,:2]-edge[0])@np.column_stack((u,v))).T
    z=cloud[:,2]
    def peak(values,mask,near):
        hits=values[mask&(z>50)&(z<117)&(abs(values-near)<.6)]
        if len(hits)<90:
            raise ValueError((near,len(hits)))
        return float(np.median(hits))
    north=peak(t,(d>16)&(d<57),-3.2)
    south=peak(t,(d>16)&(d<57),28.6)
    back=peak(d,(t>8)&(t<23),63.2)
    step=peak(d,(t>-3)&(t<-.3),12.5)
    length=np.linalg.norm(edge[1]-edge[0])
    r["side_fit"]=[north,south,back,step]
    # The two main side-wall offsets start at the shoulder of the western block.
    xy=[edge[0],edge[1]]+[edge[0]+u*x+v*y for x,y in
        [(length,step),(south,step),(south,back),(north,back),(north,step),(0,step)]]
    return Polygon(xy)


def rebuild(levels,source):
    levels,source=r1.refine(levels,source)
    r=planes["WFC"]
    assert r["fit"]
    a,axis,n=map(np.asarray,(r["a"],r["axis"],r["normal"]))
    slope,offset=r["coeff"]
    t=np.array(r["bounds"])
    edge=a+np.outer(t,axis)+np.outer(t*slope+offset,n)
    r["edge"]=edge.tolist()
    body=shaft(r,edge)
    count=0
    for i,s in enumerate(source):
        if s["z0"]<31 or s["z1"]>142.3:
            continue
        new=[]
        for poly in prep.parts(levels[i]):
            if not poly.contains(Point(234,46)):
                new.append(poly)
                continue
            if s["z1"]<=126:
                assert abs(body.area-poly.area)<.14*poly.area
                new.append(body)
                count+=1
                continue
            pts=np.array(poly.exterior.coords[:-1])
            sel=(pts-a)@n>-6
            begin=np.flatnonzero(sel&~np.roll(sel,1))
            assert len(begin)==1 and sel.sum()>=2
            pts=np.roll(pts,-begin[0],axis=0)
            endpoints=edge if (pts[sel.sum()-1]-pts[0])@axis>0 else edge[::-1]
            fitted=Polygon(np.vstack((endpoints,pts[sel.sum():])),poly.interiors)
            assert fitted.is_valid and abs(fitted.area-poly.area)<.1*poly.area
            new.append(fitted)
            count+=1
        levels[i]=unary_union(new)
    assert count>65
    r["sections"]=count
    return levels,source


def opposite_view():
    # One shared west-looking frame. The image edges and vertical extent below
    # the lettering are visual estimates, not independent plane measurements.
    photo=gdal.Open(str(prep.ROOT/"data/work/obl2022/W.jpeg"))
    assert (photo.RasterXSize,photo.RasterYSize)==(14043,9933)
    window=[10900,3260,1040,1580]
    tile=OUT/"Q22_ONZ_W.png"
    if not tile.exists():
        gdal.Translate(str(tile),photo,format="PNG",srcWin=window)
    corners=[[-5.78,261.84],[4.72,287.84],[-1.78,319.84]]
    top=[[11072,3562],[11424,3716],[11820,3650]]
    base=[[10994,4570],[11204,4708],[11738,4560]]
    for i,side in enumerate(("southeast","northeast")):
        planes["Q22 | "+side]=dict(
            edge=corners[i:i+2], direction="W", tile=tile.name, fit=False,
            window=window, photo_z=[40.,156.],
            quad=[top[i],top[i+1],base[i+1],base[i]])


data["walls"],data["caps"]=prep.buildings(data["stats"],rebuild)
planes["Q22"]["edge"]=[[-31.78,297.84],[-21.28,265.84]]
opposite_view()
data["stats"]["planes"]=planes
with report.open("x") as f:
    json.dump(planes,f,indent=2)
with out.open("x") as f:
    json.dump(data,f,separators=(",",":"))
for name,r in planes.items():
    print(name,r.get("wall_points"),r.get("upper_points"),r.get("median_m"),r.get("sections"),r["quad"])
