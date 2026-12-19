"""Blender 5.2: build a lightweight Warsaw context model from the local BDOT10k GPKGs.
No extensions, downloads or reprojection. Strict reader for these EPSG:2180 2D layers.
"""
from pathlib import Path
import math
import sqlite3
import struct
import os
import json
from collections import defaultdict
import bpy
from mathutils import Vector, geometry

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"output"
DB=Path(os.environ.get("WARSAW_BDOT","D:/QGIS/bdot_basemap/Warszawa"))
ORIGIN=(638802,490355)
CELL=500
NAME=os.environ.get("CITY_NAME","Warsaw_massing")


def features(code,fields=""):
    path=next(DB.glob("*__OT_"+code+".gpkg"))
    db=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)
    try:
        table="OT_"+code
        if db.execute("SELECT srs_id FROM gpkg_contents WHERE table_name=?",(table,)).fetchone()!=(2180,):
            raise ValueError("Expected EPSG:2180 in "+str(path))
        for fid,blob,*attrs in db.execute("SELECT id, geometria"+fields+" FROM "+table+" ORDER BY id"):
            if blob[:4]!=b'GP\x00\x03' or blob[40]!=1:
                raise ValueError((table,fid,"unexpected GPKG geometry header"))
            left,right,bottom,top=struct.unpack_from("<4d",blob,8)
            tile=(math.floor((left+right)/(2*CELL)),math.floor((bottom+top)/(2*CELL)))
            kind,count=struct.unpack_from("<II",blob,41)
            rings=[]
            pos=49
            if kind==2:
                rings=[list(struct.iter_unpack("<dd",blob[pos:]))]
                assert len(rings[0])==count
            elif kind==3:
                for _ in range(count):
                    n=struct.unpack_from("<I",blob,pos)[0]
                    pos+=4
                    points=list(struct.iter_unpack("<dd",blob[pos:pos+n*16]))
                    if points[0]==points[-1]:
                        points.pop()
                    rings.append(points)
                    pos+=n*16
            else:
                raise ValueError((table,fid,kind))
            yield fid,tile,rings,attrs
    finally:
        db.close()


def material(name,color):
    m=bpy.data.materials.new(name)
    m.diffuse_color=(*color,1)
    m.use_nodes=True
    bs=m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value=(*color,1)
    bs.inputs["Roughness"].default_value=.92
    return m


def key(tile):
    return "%d_%d"%(tile[0]*CELL,tile[1]*CELL)


def collection(name):
    col=bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def mesh(col,name,verts,faces,mat,origin):
    me=bpy.data.meshes.new(name)
    me.from_pydata(verts,[],faces)
    me.materials.append(mat)
    me.update()
    ob=bpy.data.objects.new(name,me)
    ob.location=(origin[0]-ORIGIN[0],origin[1]-ORIGIN[1],0)
    col.objects.link(ob)
    return ob


def polygon(verts,faces,rings,origin,z,extrude):
    """Planar polygon with openings. Share all side and roof vertices."""
    loops=[]
    for i,ring in enumerate(rings):
        pts=[(x-origin[0],y-origin[1],z) for x,y in ring]
        if len(pts)<3:
            continue
        if (sum(p[0]*q[1]-q[0]*p[1] for p,q in zip(pts,pts[1:]+pts[:1]))<0)==(i==0):
            pts.reverse()
        loops.append(pts)
    if not loops:
        return
    start=len(verts)
    if not extrude:
        # Long land-cover boundaries with dozens of holes can produce overlapping
        # triangles with the simple ear-clipping path. Triangulate in a local frame
        # and retain odd-coverage regions only (outer ring minus clearings).
        ox,oy,_=loops[0][0]
        pts=[]
        outlines=[]
        for loop in loops:
            outlines.append(list(range(len(pts),len(pts)+len(loop))))
            pts.extend(Vector((x-ox,y-oy)) for x,y,_ in loop)
        p,_,tri,_,_,covered=geometry.delaunay_2d_cdt(pts,[],outlines,1,.0005,True)
        verts.extend((v.x+ox,v.y+oy,z) for v in p)
        faces.extend([start+i for i in f] for f,ids in zip(tri,covered) if len(ids)%2)
        return
    for loop in loops:
        verts.extend(loop)
    end=len(verts)
    if len(loops)==1 and len(loops[0])<64:
        faces.append(list(range(start,end)))
    else:
        tris=geometry.tessellate_polygon([[Vector(v) for v in loop] for loop in loops])
        for tri in tris:
            faces.append([start+i for i in tri])
    count=end-start
    verts.extend([(x,y,0) for x,y,_ in verts[start:end]])
    for loop in loops:
        for i in range(len(loop)):
            a=start+i
            b=start+(i+1)%len(loop)
            faces.append((a+count,b+count,b,a))
        start+=len(loop)


def buildings(manifest):
    col=collection("01 • Building shells | 500 m")
    mat=material("Limestone",(.77,.726,.645))
    groups=defaultdict(list)
    skipped=missing=0
    for fid,tile,rings,(floors,status) in features("BUBD_A",", LICZBAKONDYGNACJI,KATEGORIAISTNIENIA"):
        if status=="zniszczony":
            skipped+=1
            continue
        if not floors:
            missing+=1
        height=3.1*max(1,floors or 1)+.65
        groups[tile].append((fid,height,rings))
    total=0
    for tile in sorted(groups):
        origin=tuple(CELL*n for n in tile)
        verts,faces,owned=[],[],[]
        for fid,z,rings in groups.pop(tile):
            polygon(verts,faces,rings,origin,z,True)
            owned.append(fid)
        manifest[key(tile)]["buildings"]=owned
        ob=mesh(col,"B • "+key(tile),verts,faces,mat,origin)
        ob["buildings"]=len(owned)
        total+=len(owned)
    print("Buildings",total,"tiles",len(col.objects),"destroyed excluded",skipped,"floor fallback",missing,flush=True)


def roads(manifest):
    col=collection("02 • Carriageways | 500 m")
    mat=material("Roads",(.51,.49,.444))
    groups=defaultdict(list)
    for fid,tile,rings,(width,level) in features("SKJZ_L",", SZEROKOSCNAWIERZCHNI,POLOZENIE"):
        manifest[key(tile)]["roads"].append(fid)
        if level and "pod powierzchni" in level:
            continue
        groups[tile].append((rings[0],width or 5))
    for tile in sorted(groups):
        origin=tuple(CELL*n for n in tile)
        verts,faces=[],[]
        for pts,width in groups.pop(tile):
            for (x,y),(xx,yy) in zip(pts,pts[1:]):
                dx,dy=xx-x,yy-y
                length=math.hypot(dx,dy)
                if length<.01:
                    continue
                a,b=-dy*width/(2*length),dx*width/(2*length)
                faces.append(tuple(range(len(verts),len(verts)+4)))
                verts.extend([(u-origin[0],v-origin[1],.12) for u,v in
                              [(x-a,y-b),(xx-a,yy-b),(xx+a,yy+b),(x+a,y+b)]])
        if faces:
            mesh(col,"R • "+key(tile),verts,faces,mat,origin)
    print("Carriageway tiles",len(col.objects),flush=True)


def context():
    col=collection("03 • Landscape")
    for code,name,color,height in [
        ("PTLZ_A","Tree cover",(.232,.344,.25),.036),
        ("PTWP_A","Water",(.053,.169,.205),.078)]:
        verts,faces=[],[]
        for fid,tile,rings,attrs in features(code):
            polygon(verts,faces,rings,ORIGIN,height,False)
        mesh(col,name,verts,faces,material(name,color),ORIGIN)
    mesh(col,"Ground",[(-25000,-25000,0),(25000,-25000,0),(25000,25000,0),(-25000,25000,0)],
         [(0,1,2,3)],material("Sandstone",(.634,.601,.524)),ORIGIN)


def camera(sc,name,target,span,offset):
    ob=bpy.data.objects.new(name,bpy.data.cameras.new(name))
    sc.collection.objects.link(ob)
    ob.location=Vector(target)+Vector(offset)
    ob.rotation_euler=(-Vector(offset)).to_track_quat("-Z","Y").to_euler()
    ob.data.type='ORTHO'
    ob.data.ortho_scale=span
    ob.data.clip_end=120000
    return ob


def configure(sc):
    sc.world=bpy.data.worlds.new("Soft overcast")
    sc.world.color=(.56,.655,.78)
    sun=bpy.data.lights.new("Morning","SUN")
    sun.energy=3.3
    sun.angle=.043
    sun.color=(1,.913,.795)
    ob=bpy.data.objects.new("Morning",sun)
    sc.collection.objects.link(ob)
    ob.rotation_euler=Vector((.68,.78,-.93)).to_track_quat("-Z","Y").to_euler()
    sc.render.engine="CYCLES"
    sc.cycles.samples=6
    sc.cycles.max_bounces=2
    sc.cycles.use_denoising=True
    sc.cycles.use_adaptive_sampling=True
    pref=bpy.context.preferences.addons["cycles"].preferences
    pref.compute_device_type="CUDA"
    pref.get_devices()
    for dev in pref.devices:
        dev.use=dev.type=="CUDA"
    sc.cycles.device='GPU' if any(d.use for d in pref.devices) else 'CPU'
    sc.view_settings.view_transform="AgX"
    sc.view_settings.look="AgX - Medium High Contrast"
    sc.view_settings.exposure=-.25
    sc.render.resolution_x=1920
    sc.render.resolution_y=1080
    sc.render.resolution_percentage=100
    sc.camera=camera(sc,"Central Warsaw",(-1850,-2150,0),8750,(2900,-10200,7500))
    camera(sc,"Warsaw extent",(-300,-3300,0),44500,(0,-33000,30700))
    camera(sc,"Praga context",(0,0,0),1590,(280,-1670,1260))
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                view=area.spaces.active
                view.region_3d.view_perspective="CAMERA"
                view.overlay.show_overlays=False
                view.shading.color_type="MATERIAL"
                view.clip_end=120000
                view.clip_start=1


def main():
    save=OUT/(NAME+".blend")
    if save.exists():
        raise FileExistsError(save)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc["source"]="Warsaw BDOT10k BUBD_A, SKJZ_L, PTLZ_A, PTWP_A. Simplified visual context only."
    sc["origin"]="EPSG:2180 X 638802 Y 490355 | flat ground | cells 500 m"
    sc["heights"]="3.10 m per storey plus 0.65 m. Unknown floors default to one."
    manifest=defaultdict(lambda:dict(buildings=[],roads=[]))
    buildings(manifest)
    roads(manifest)
    context()
    for layer in ("buildings","roads"):
        ids=[i for cell in manifest.values() for i in cell[layer]]
        assert len(ids)==len(set(ids))
        print("Unique owner count",layer,len(ids),flush=True)
    (OUT/(NAME+"_index.json")).write_text(json.dumps(dict(crs="EPSG:2180",origin=ORIGIN,
        size_m=CELL,owner="bbox midpoint",tiles=manifest),separators=(',',':')),encoding="utf-8")
    configure(sc)
    sc.render.filepath="//renders/Warsaw_work.png"
    bpy.ops.wm.save_as_mainfile(filepath=str(save),compress=True)
    # Keep the entire city in the file. Limit GPU work for the central preview.
    for ob in sc.objects:
        if ob.name.startswith(("B • ","R • ")):
            ob.hide_render=math.hypot(ob.location.x+1850,ob.location.y+2150)>7600
    sc.render.filepath=str(OUT/"renders"/(NAME+".png"))
    bpy.ops.render.render(write_still=True)
    if os.getenv("CITY_WIDE")=="1":
        for ob in sc.objects:
            if ob.name.startswith(("B • ","R • ")):
                ob.hide_render=False
        sc.camera=bpy.data.objects["Warsaw extent"]
        sc.camera.location.x+=1750
        sc.camera.data.ortho_scale=41900
        sc.cycles.samples=12
        sc.cycles.use_denoising=False
        sc.cycles.max_bounces=1
        bpy.data.objects["Morning"].rotation_euler=Vector((.61,.85,-.37)).to_track_quat("-Z","Y").to_euler()
        bpy.data.lights["Morning"].energy=6.2
        sc.world.color=(.41,.508,.653)
        sc.view_settings.exposure=.04
        sc.render.filepath=str(OUT/"renders"/(NAME+"_wide.png"))
        bpy.ops.render.render(write_still=True)

if __name__=="__main__":
    main()
