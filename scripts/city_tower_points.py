"""Crop raw 2025 LiDAR around the skyline towers (py -3.8, QGIS pdal.exe) -> data/work/city/tower_points.npz for city_lofts.py."""
import json,subprocess,glob,time,sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3,struct,shapely,numpy as np
IDS=[91041,27164,155435,147421,141019,150677,95400,68509,151099,64451,155928,32407,61848,136468,53423,145958,15387,107306,107307,127865,120813,28258,122547,40206,151809,146817]
d=sqlite3.connect('file:'+glob.glob('D:/QGIS/bdot_basemap/Warszawa/*BUBD_A.gpkg')[0].replace('\\','/')+'?mode=ro',uri=True)
g={i:shapely.from_wkb(bytes(d.execute('select geometria from OT_BUBD_A where id=?',(i,)).fetchone()[0][40:])) for i in IDS}
O=Path('data/work/city/towers_las'); O.mkdir(parents=True,exist_ok=True)
b=[]
for i in IDS:
    x0,y0,x1,y1=g[i].bounds; b.append(f'([{x0-8},{x1+8}],[{y0-8},{y1+8}])')
json.dump({i:shapely.to_wkt(g[i]) for i in IDS},open(O/'footprints.json','w'))
P=r'C:\Program Files\QGIS 3.28.3\bin\pdal.exe'
files=sorted(set(glob.glob('data/raw/lidar_2025_city/*.laz')+glob.glob('data/raw/lidar_2025/*.laz')+glob.glob('data/raw/lidar_2025_onz/*.laz')),key=lambda f:f)
seen=set(); fs=[f for f in files if not (Path(f).name in seen or seen.add(Path(f).name))]
def hd(f):
    r=json.loads(subprocess.run([P,'info','--metadata',f],capture_output=True,text=True).stdout)['metadata']; return r['minx'],r['miny'],r['maxx'],r['maxy']
def one(f):
    mx=hd(f); todo=[(i,q) for i,q in zip(IDS,b) if shapely.box(*mx).intersects(shapely.box(*g[i].bounds).buffer(8))]
    if not todo: return f'{Path(f).stem[-16:]} -'
    out=O/f'{Path(f).stem[-14:]}.las'
    pipe=[f.replace('\\','/'),{'type':'filters.crop','bounds':[q for _,q in todo]},{'type':'filters.merge'},{'type':'writers.las','filename':str(out).replace('\\','/'),'minor_version':4,'dataformat_id':6,'compression':'none','scale_x':.01,'scale_y':.01,'scale_z':.01,'offset_x':0,'offset_y':0,'offset_z':0}]
    r=subprocess.run([P,'pipeline','--stdin'],input=json.dumps({'pipeline':pipe}),capture_output=True,text=True)
    return f'{Path(f).stem[-16:]} {[i for i,_ in todo]} {r.returncode} {r.stderr[-200:]}'
t=time.time()
with ThreadPoolExecutor(4) as e:
    for m in e.map(one,fs): 
        if not m.endswith('-'): print(m)
print(len(fs),time.time()-t)

A=[]
for f in O.glob('*.las'):
    b_=open(f,'rb').read(); off=struct.unpack_from('<I',b_,96)[0]; n=struct.unpack_from('<Q',b_,247)[0]
    q=np.frombuffer(b_,np.dtype([('x','<i4'),('y','<i4'),('z','<i4'),('i','<u2'),('r','u1'),('f','u1'),('c','u1'),('rest','V13')]),n,off)
    A.append(np.stack([q['x']*.01-636409,q['y']*.01-487105,q['z']*.01-113.961,q['c']],1).astype(np.float32))
A=np.vstack(A); A=A[(A[:,3]!=7)&(A[:,3]!=18)]; out={}
for i in IDS:
    x0,y0,x1,y1=np.array(g[i].bounds)-[636409,487105]*2; m=(A[:,0]>x0-8)&(A[:,0]<x1+8)&(A[:,1]>y0-8)&(A[:,1]<y1+8); out[str(i)]=A[m]
    q=A[m]; h=q[:,2].max() if len(q) else 0; print(i,len(q),'max',round(float(h),1),'wall pts 20-80%',int(((q[:,2]>.2*h)&(q[:,2]<.8*h)).sum()),end=' | ')
np.savez_compressed('data/work/city/tower_points.npz',**out)
