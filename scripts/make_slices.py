"""Stacked-slice LiDAR shapes: for each height slice above ground, polygonise cells whose building roof height >= slice top; clean + simplify.
Usage: python -I make_slices.py NAME [SLICE_M=1.5]  -> data/work/NAME/slices.json  [{z0,z1,polys:[{ext,holes}]}] in local coords (z above ground z0)"""
import sys,json,numpy as np,rasterio
from rasterio import features
from scipy import ndimage as ndi
from shapely.geometry import shape,Polygon
name=sys.argv[1]; dz=float(sys.argv[2]) if len(sys.argv)>2 else 1.5
W=f"D:/QGIS/flight_animation/data/work/{name}/"; box=json.load(open(W+"box.json")); X,Y,z0=box["X"],box["Y"],box["z0"]
bm=rasterio.open(W+"bld_max_050.tif"); a=bm.read(1).astype("float32"); a[a==-9999]=np.nan
dtm=rasterio.open(W+"dtm_050.tif").read(1).astype("float32"); dtm[dtm==-9999]=np.nan
dtm=np.where(np.isfinite(dtm),dtm,z0)
H=np.where(np.isfinite(a),a-dtm,0.0); H=ndi.median_filter(H,size=3)          # roof height above ground, denoised
A=np.where(H>=2.5,a-z0,np.nan); A=np.where(np.isfinite(A),ndi.median_filter(np.nan_to_num(A,nan=-999),size=3),np.nan); A=np.where(A>-900,A,np.nan)
lvl0=float(np.nanpercentile((dtm-z0)[np.isfinite(A)],1))-1.0
SIG=2.5; SIMP=0.9; TOL=0.6; CLOSE=1.2   # TOL: m of wall displacement tolerated before an outline is allowed to change
prev=[]
def regular(p):
    # fill narrow notches (mitred closing) then simplify as much as area (2%) allows -> straight flat/diagonal faces
    if p.is_empty: return p
    c=p.buffer(CLOSE,join_style=2,mitre_limit=2).buffer(-CLOSE,join_style=2,mitre_limit=2)
    if c.is_empty or c.geom_type!='Polygon': c=p
    best=c.simplify(SIMP)
    t=SIMP
    while t<2.6:
        t+=0.2; q=c.simplify(t)
        if q.is_empty or q.geom_type!='Polygon' or abs(q.area-c.area)>0.02*c.area+1.0: break
        best=q
    return best
def reuse(q):
    for o in prev:
        if o.intersects(q) and q.symmetric_difference(o).area<TOL*max(q.length,o.length)*0.5+1.0: return o
    return q
tr=bm.transform; out=[]; Amax=float(np.nanmax(A)); n=int((Amax-lvl0)//dz)+1; tot=0
for k in range(n):
    lo=lvl0+k*dz; hi=lo+dz; m=np.nan_to_num(A,nan=-999)>=hi-0.5*dz
    m=ndi.binary_closing(m,iterations=2)
    m=ndi.gaussian_filter(m.astype('float32'),SIG)>0.5           # smooth jagged wall outlines (SIG px, 0.5 m/px)
    m=ndi.binary_opening(m,iterations=1)
    if not m.any(): break
    polys=[]; newprev=[]
    for g,v in features.shapes(m.astype("uint8"),mask=m,transform=tr):
        p=regular(shape(g).buffer(0))
        if p.area<(25 if k<6 else 6): continue
        for q in ([p] if p.geom_type=="Polygon" else list(p.geoms)):
            q=reuse(q); newprev.append(q)
            f=lambda c:[[round(x-X,2),round(y-Y,2)] for x,y in c][:-1]
            polys.append(dict(ext=f(q.exterior.coords),holes=[f(r.coords) for r in q.interiors if Polygon(r).area>8]))
    prev=newprev
    out.append(dict(z0=lo,z1=hi,polys=polys)); tot+=len(polys)
json.dump(dict(slices=out,ground_z0=z0),open(W+"slices.json","w")); print("slices",len(out),"polygons",tot,"roof max (above z0)",round(Amax,1),"start level",round(lvl0,1))
