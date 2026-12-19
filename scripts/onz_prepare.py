"""Prepare measured ONZ solids and mutually exclusive surface regions.
Run with the local QGIS Python, isolated. No PATH changes.
"""
import sys, os, json, ctypes.util
from pathlib import Path
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
if os.name == "nt":
    # This Shapely version searches PATH for the library even with DLL dirs set.
    bindir = Path(sys.executable).parents[2]/"bin"
    dll_dir = os.add_dll_directory(str(bindir))
    find = ctypes.util.find_library
    ctypes.util.find_library = lambda name: str(bindir/name) if name=="geos_c.dll" else find(name)
try:
    from shapely.geometry import LineString, Polygon, box, MultiPoint
    from shapely.ops import unary_union
finally:
    if os.name == "nt":
        ctypes.util.find_library = find
import sqlite3
from road_tiles import ROOT, DB, read_links, terrain

CENTRE, height = terrain("onz")
TILE = box(-350,-350,350,350)
SURFACE = "na powierzchni gruntu"


def parts(g):
    if g.is_empty:
        return
    if g.geom_type=="Polygon":
        if g.area>1e-6:
            yield g
    elif hasattr(g,"geoms"):
        for item in g.geoms:
            yield from parts(item)


def rings(poly):
    return [list(r.coords)[:-1] for r in [poly.exterior,*poly.interiors]]


def trams():
    file = next(DB.glob("*__OT_SKTR_L.gpkg"))
    db = sqlite3.connect(file.resolve().as_uri()+"?mode=ro",uri=True)
    try:
        assert db.execute("SELECT srs_id FROM gpkg_contents WHERE table_name='OT_SKTR_L'").fetchone()==(2180,)
        x,y = CENTRE
        query = """SELECT a.id, geometria, liczbaTorow FROM rtree_OT_SKTR_L_geometria b
                   CROSS JOIN OT_SKTR_L a ON a.id=b.id
                   WHERE b.maxx>=? AND b.minx<=? AND b.maxy>=? AND b.miny<=?
                   AND rodzajPojazduSzynowego='tramwaj' AND polozenie=? ORDER BY a.id"""
        for fid,blob,count in db.execute(query,(x-360,x+360,y-360,y+360,SURFACE)):
            assert blob[:4]==b'GP\x00\x03' and blob[40:45]==b'\x01\x02\x00\x00\x00'
            line=LineString(np.frombuffer(blob,'<d',offset=49).reshape(-1,2)-CENTRE)
            if line.intersects(TILE):
                yield fid,line,count
    finally:
        db.close()


def transport(stats):
    strips, missing, other, ids = [], [], [], []
    for fid,xy,w,level,name in read_links(CENTRE,700):
        line = LineString(xy)
        if level!=SURFACE or not w:
            if line.intersects(TILE):
                (other if level!=SURFACE else missing).append(fid)
            continue
        poly=line.buffer(w*.5,resolution=6).intersection(TILE)
        if poly.area>0:
            strips.append(poly)
            ids.append(fid)
    roads = unary_union(strips)
    beds,rails,tracks = [],[],[]
    for fid,line,count in trams():
        tracks.append(fid)
        # SKTR supplies the corridor and count only. Offsets and rail widths
        # are illustrative. No individual turnout or gauge survey is implied.
        beds.append(line.buffer(3.12 if count==2 else 1.55,resolution=6))
        for offset in ((-2.31,-.87,.87,2.31) if count==2 else (-.72,.72)):
            rails.append(line.parallel_offset(abs(offset),"left" if offset>0 else "right",
                                              resolution=6).buffer(.064,resolution=3))
    bed = unary_union(beds).intersection(TILE)
    rail = unary_union(rails).intersection(bed)
    zones = [roads.difference(bed),bed.difference(rail),rail]
    assert all(g.is_valid for g in zones)
    assert abs(sum(g.area for g in zones)-roads.union(bed).area)<.01
    stats.update(surface_ids=ids,missing_width=missing,separate_grade=other,tram_ids=tracks,
                 duplicate_road_m2_removed=round(sum(g.area for g in strips)-roads.area,2),
                 surface_m2=[round(g.area,2) for g in zones])
    cells=[]
    for x in range(-350,350,50):
        for y in range(-350,350,50):
            tile = box(x,y,x+50,y+50)
            regions = [(i,rings(p)) for i,g in enumerate(zones,1) for p in parts(g.intersection(tile))]
            cells.append((x,y,regions))
    return cells


def roof_features(levels,source,stats):
    """Review windows for small clusters lost to the ONZ slice smoothing.
    Heights are local Z. Cross sections and continuity below the tip are inferred.
    """
    from osgeo import gdal
    raster=gdal.Open(str(ROOT/"data/work/onz/bld_max_050.tif"))
    datum=json.loads((ROOT/"data/work/onz/box.json").read_text())["z0"]
    x0,dx,rx,y0,ry,dy=raster.GetGeoTransform()
    assert dx==.5 and dy==-.5 and not rx and not ry
    features=[]
    # XY picks from the raw building maximum raster. No hand-entered heights.
    for px,py in [(103,-18),(-11,295),(220.3,58)]:
        ix=int((CENTRE[0]+px-x0)/dx)-8
        iy=int((CENTRE[1]+py-y0)/dy)-8
        z=raster.ReadAsArray(ix,iy,17,17).astype(float)-datum
        seed=MultiPoint([(px,py)]).centroid
        support=next(i for i in reversed(range(len(levels))) if levels[i].contains(seed))
        base=source[support]["z1"]
        rows,cols=np.where(z>base+9)
        if len(rows)<12:
            raise ValueError("Insufficient returns in roof window")
        xy=np.column_stack((x0-CENTRE[0]+dx*(ix+cols+.5),y0-CENTRE[1]+dy*(iy+rows+.5)))
        hull=MultiPoint(xy).convex_hull
        top=float(np.median(z[rows,cols]))
        if hull.area<.5 or hull.area>15 or np.std(z[rows,cols])>3:
            raise ValueError("Inconsistent roof feature")
        footprint=hull.intersection(levels[support])
        if footprint.geom_type!="Polygon" or footprint.area<hull.area*.4:
            raise ValueError("Unsupported tip")
        features.append(dict(cells=len(rows),xy=xy.mean(axis=0).round(2).tolist(),
                             base=base,top=top,outline=rings(footprint)[0]))
    stats["inferred_tips"]=features
    return features


def buildings(stats,refine=None):
    source=json.loads((ROOT/"data/work/onz/slices.json").read_text())["slices"]
    levels=[]
    for s in source:
        polygons=[Polygon(p["ext"],p["holes"]).buffer(0) for p in s["polys"]]
        levels.append(unary_union(polygons))
    tips=roof_features(levels,source,stats)
    if refine:
        levels,source=refine(levels,source)
    # Keep only exposed caps. Adjacent equal outlines become one wall run.
    caps, walls, active = [],[],{}
    empty=Polygon()
    base=source[0]["z0"]
    extension_count=0
    for i,(s,g) in enumerate(zip(source,levels)):
        above=levels[i+1] if i+1<len(levels) else empty
        below=levels[i-1] if i else empty
        cover=unary_union([above]+[Polygon(t["outline"]) for t in tips if t["base"]==s["z1"]])
        for p in parts(g.difference(cover)):
            caps.append((s["z1"],1,rings(p)))
        if i:
            for p in parts(g.difference(below)):
                caps.append((s["z0"],-1,rings(p)))
        new={}
        for poly in parts(g):
            for loop in rings(poly):
                for a,b in zip(loop,loop[1:]+loop[:1]):
                    key=tuple(sorted((a,b)))
                    if key in active:
                        index=active[key]
                        walls[index][3]=s["z1"]
                    else:
                        index=len(walls)
                        walls.append([a,b,s["z0"],s["z1"]])
                    new[key]=index
        active=new
    # Only bottom contours can descend into excavations. Sample along full
    # edges including ring interiors and place skirts behind the DTM.
    for wall in walls:
        a,b,lo,hi=wall
        if lo==base:
            pts=np.linspace(a,b,2+int(np.linalg.norm(np.subtract(a,b))*2))
            minimum=float(np.min(height(pts)))
            if minimum<base+.15:
                wall[2]=minimum-.35
                extension_count+=1
    stats["slice_peak_local_m"]=max(z for z,d,r in caps if d==1)
    for tip in tips:
        ring=tip["outline"]
        caps.append((tip["top"],1,[ring]))
        for a,b in zip(ring,ring[1:]+ring[:1]):
            walls.append([a,b,tip["base"],tip["top"]])
    highest=max(z for z,d,r in caps if d==1)
    stats.update(source_levels=len(source),nonempty_levels=sum(not g.is_empty for g in levels),
                 wall_runs=len(walls),exposed_caps=len(caps),lowered_base_edges=extension_count,
                 top_local_m=round(highest,3),top_above_100m_m2=round(sum(
                     Polygon(r[0],r[1:]).area for z,d,r in caps if d==1 and z>100),1))
    return walls,caps


if __name__=="__main__":
    tag=sys.argv[1]
    folder=ROOT/"output/diagnostics"
    paths=[folder/(tag+s) for s in ("_geometry.json","_checks.json")]
    if any(p.exists() for p in paths):
        raise FileExistsError(tag)
    stats=dict(centre=CENTRE)
    cells=transport(stats)
    walls,caps=buildings(stats)
    with paths[0].open("x") as f:
        json.dump(dict(cells=cells,walls=walls,caps=caps,stats=stats),f,separators=(",",":"))
    with paths[1].open("x") as f:
        json.dump(stats,f,indent=2)
    print("Surface links",len(stats.pop("surface_ids")),stats)
