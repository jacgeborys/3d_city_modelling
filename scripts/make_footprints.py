"""LiDAR building class -> cleaned footprints with roof/base heights (local coords) -> data/work/buildings.json"""
import numpy as np, rasterio, json
from rasterio import features
from scipy import ndimage as ndi
from shapely.geometry import shape, Polygon
W="D:/QGIS/flight_animation/data/work/"
ox,oy=635477.0,486738.0
cnt=rasterio.open(W+"bld_count_05.tif"); m=(cnt.read(1)>0)
m=ndi.binary_closing(m,iterations=2); m=ndi.binary_opening(m,iterations=1); m=ndi.binary_fill_holes(ndi.binary_closing(m,iterations=1)) if False else m
dsm=np.load(W+"dsm_05.npy")            # rows south->north, 1400x1400, local z, cell centres from -350
dtm=rasterio.open(W+"dtm_050.tif"); g=dtm.read(1).astype("float32"); g[g==-9999]=np.nan
tr=cnt.transform; polys=[]
for geom,val in features.shapes(m.astype("uint8"),mask=m,transform=tr):
    p=shape(geom).buffer(0).simplify(0.6)
    if p.area<40: continue
    polys.append(p)
print("footprints",len(polys))
H=cnt.height
def mask_for(p):
    return features.rasterize([(p,1)],out_shape=(H,cnt.width),transform=tr).astype(bool)
out=[]
dsm_n=np.flipud(dsm)                    # to north-up rows, 1400x1400 -> pad to 1401 shape by edge
dsm_n=np.pad(dsm_n,((0,1),(0,1)),mode="edge")
for p in polys:
    mk=mask_for(p)
    if mk.sum()<20: continue
    roof=float(np.nanpercentile(dsm_n[mk],85))
    ring=ndi.binary_dilation(mk,iterations=6)&~ndi.binary_dilation(mk,iterations=1)
    gv=g[ring]; gv=gv[np.isfinite(gv)]
    base=float(np.nanpercentile(gv,10))-104.0 if gv.size else 0.0
    if roof-base<2.5: continue
    def loc(c): return [[x-ox,y-oy] for x,y in c]
    for q in ([p] if p.geom_type=="Polygon" else list(p.geoms)):
        out.append(dict(ext=loc(q.exterior.coords)[:-1],holes=[loc(r.coords)[:-1] for r in q.interiors if Polygon(r).area>15],roof=roof,base=base))
json.dump(out,open(W+"buildings.json","w"))
hs=[b["roof"]-b["base"] for b in out]; print("buildings",len(out),"height min/med/max",round(min(hs),1),round(float(np.median(hs)),1),round(max(hs),1))
