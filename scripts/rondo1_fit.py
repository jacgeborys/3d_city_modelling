"""Fit the surveyed Rondo 1 terraces. Run with the ONZ preparation interpreter."""
import sys, json
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import onz_prepare as prep
from shapely.geometry import Polygon, box
from shapely.affinity import affine_transform
from shapely.ops import unary_union
from osgeo import gdal

OUT=prep.ROOT/"output/diagnostics"
centre=np.array([100.,-30.])
# Local east and north approximately parallel to the long BDOT building edges.
axes=np.array([[.934,.357],[-.357,.934]])/np.hypot(.934,.357)
def uv(xy):
    return (np.asarray(xy)-centre)@axes.T

def plan(points):
    return Polygon(np.asarray(points)@axes+centre)

def block(x0,x1,y0,y1):
    return plan([(x0,y0),(x1,y0),(x1,y1),(x0,y1)])


def measurements():
    raw=np.loadtxt(OUT/"Rondo1_points.csv",delimiter=",",skiprows=1)
    points=raw[raw[:,3]==6,:3]
    u,v=uv(points[:,:2]-prep.CENTRE).T
    z=points[:,2]-json.loads((prep.ROOT/"data/work/onz/box.json").read_text())["z0"]
    support={}
    def pick(label,a,mask,near,tol):
        hits=a[mask&(abs(a-near)<tol)]
        if len(hits)<25:
            raise ValueError((label,len(hits)))
        m=float(np.median(hits))
        support[label]=dict(count=len(hits),median=round(m,3),
                            mad=round(float(np.median(abs(hits-m))),3))
        return round(m,3)

    def roof(label,x0,x1,y0,y1,peak):
        return pick(label,z,(u>x0)&(u<x1)&(v>y0)&(v<y1),peak,.55)

    # Windows isolate only the observed planar patches, excluding plant.
    roofs=[roof("south platform",-26,-16,-34,-23,28),
           roof("low lift",-25,-16,-19,-13,72.4),
           roof("south annexe",-13,-7,-34,-21,83.5),
           roof("middle lift",-25,-16,-10,-4,116.8),
           roof("middle link",-13,-7,-10,-4,120.4),
           roof("upper link",-13,-7,-1,8,146.3),
           roof("upper lift",-25,-16,-1,8,157.5)]
    front=pick("lift front",u,(v>-19)&(v<8)&(z>32)&(z<145),-25.7,.45)
    glass=pick("main west",u,(v>-37)&(v<30)&(z>86)&(z<145),-5.6,.38)
    south=pick("main south",v,(u>-6)&(u<15)&(z>33)&(z<145),-37.15,.42)
    ends=[pick(label,v,(u>-27)&(u<-15)&(z>lo)&(z<hi),approx,.44)
          for label,lo,hi,approx in [("low south",32,68,-19.7),("middle south",78,112,-10.7),
                                     ("upper south",124,145,-1.9),("upper north",32,145,8.35)]]
    wing=pick("annexe west",u,(v>-35)&(v<-13)&(z>35)&(z<80),-13.9,.4)
    wing_end=pick("annexe south",v,(u>-14.1)&(u<-6)&(z>30)&(z<80),-35.2,.34)
    return dict(points=len(raw),building_points=len(points),support=support,roofs=roofs,
                front=front,glass=glass,south=south,ends=ends,wing=wing,wing_end=wing_end,
                axes=axes.tolist(),centre=centre.tolist())


def refine(levels,source):
    base=source[16]["z0"]
    top=source[105]["z0"]
    f,g,s,w,e=[fit[k] for k in ("front","glass","south","wing","wing_end")]
    a,b,c,d=fit["ends"]
    # Round northern end sampled at measured across-street extrema. The
    # roof above the main parapet and the original podium remain in situ.
    main=Polygon([(g,s),(14.95,s),(15.15,27),(14.5,31),(13.7,33.7),
               (11.8,36.1),(8.6,38),(5.5,38.65),(2,38.5),(-1,37.3),
               (-3.15,35.15),(-4.65,32.1),(-5.4,28),(g,24)])
    rectangles=[box(-26.9,e,w,a),box(f,a,w,b),box(w,e,g,b),
                box(f,b,w,c),box(w,b,g,c),box(w,c,g,d),box(f,c,w,d)]
    prisms=list(zip(rectangles,fit["roofs"]))+[(main,top)]
    target=block(-30,23,-40,41)
    sections=[]
    removed=0
    for level,slice_ in zip(levels,source):
        lo,hi=slice_["z0"],slice_["z1"]
        if lo<base or lo>=source[107]["z1"]:
            sections.append((lo,hi,level))
            continue
        remain=[]
        for p in prep.parts(level):
            here=target.contains(p)
            # The west lift cap is distinct from the main rooftop plant.
            if here and (lo<top or uv(p.centroid.coords[0])[0]<-10):
                removed+=1
            else:
                remain.append(p)
        cuts=[lo]+[t for t in fit["roofs"] if lo<t<hi]+[hi]
        for z0,z1 in zip(cuts,cuts[1:]):
            # Union orthogonal parts before rotation to avoid sliver walls.
            shell=unary_union([p for p,t in prisms if z0<t])
            if not shell.is_empty:
                shell=affine_transform(shell,[*axes.T.flatten(),*centre])
            else:
                # Keep the original small roof plant supported above the lift.
                shell=unary_union([p for p in prep.parts(levels[108]) if target.contains(p)
                                   and uv(p.centroid.coords[0])[0]<-10])
            result=unary_union(remain+[shell])
            assert result.is_valid
            sections.append((z0,z1,result))
    assert 85<=removed<=105,removed
    fit.update(base=base,main_top=top,replaced_sections=removed)
    return [s[2] for s in sections],[dict(z0=z0,z1=z1) for z0,z1,_ in sections]


def tiles():
    # Unaltered pixels from the local 2022 oblique exports. Coordinates in
    # the material calibration are quarter scale relative to these windows.
    for direction,x,y in [("E",6376,3278),("N",6881,1768)]:
        path=OUT/("Rondo1_"+direction+".png")
        if not path.exists():
            src=prep.ROOT/"data/work/obl2022"/(direction+".jpeg")
            data=gdal.Open(str(src))
            assert (data.RasterXSize,data.RasterYSize)==(14043,9933)
            gdal.Translate(str(path),data,format="PNG",srcWin=[x,y,1600,3040])
        img=gdal.Open(str(path))
        assert (img.RasterXSize,img.RasterYSize)==(1600,3040)


def check_archived_planes():
    """Test registration of old photo rectangles against this slice revision."""
    data=prep.ROOT/"data/work/onz"
    records=json.loads((data/"facades_resolved.json").read_text())
    levels=json.loads((data/"slices.json").read_text())["slices"]
    result={}
    for r in records:
        start=np.asarray(r["A"])
        delta=np.subtract(r["B"],start)
        t=np.linspace(.01,.99,50)
        sample=start+t[:,None]*delta
        residuals=[]
        for layer in levels:
            if not r["z0"]<=(layer["z0"]+layer["z1"])/2<=r["z1"]:
                continue
            dist=np.full(len(t),np.inf)
            for p in layer["polys"]:
                ends=np.array(p["ext"])
                for a,b in zip(ends,np.roll(ends,-1,axis=0)):
                    d=b-a
                    if d@d<1e-8:
                        continue
                    foot=a+np.clip((sample-a)@d/(d@d),0,1)[:,None]*d
                    dist=np.minimum(dist,np.linalg.norm(sample-foot,axis=1))
            residuals.extend(dist)
        rdist=np.asarray(residuals)
        result[r["id"]]=dict(samples=len(rdist),median_m=round(float(np.median(rdist)),2),
                             p95_m=round(float(np.percentile(rdist,95)),2),
                             within_1m_pct=round(float(np.mean(rdist<1)*100),1))
    return result


if __name__=="__main__":
    tag=sys.argv[1]
    out=OUT/(tag+"_geometry.json")
    report=OUT/(tag+"_fit.json")
    if out.exists() or report.exists():
        raise FileExistsError(tag)
    doc=json.loads((OUT/"ONZ_v2_geometry.json").read_text())
    fit=measurements()
    fit["archived_planes"]=check_archived_planes()
    doc["walls"],doc["caps"]=prep.buildings(doc["stats"],refine)
    doc["stats"]["rondo1"]=fit
    tiles()
    with out.open("x") as f:
        json.dump(doc,f,separators=(",",":"))
    with report.open("x") as f:
        json.dump(fit,f,indent=2)
    print("Tower profile",fit["roofs"],"ends",fit["ends"],"sections",fit["replaced_sections"])
