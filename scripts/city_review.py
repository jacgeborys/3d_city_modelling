"""Screen cached building and road inputs by area. Never edits the scene."""
from collections import defaultdict
import csv
import json
import os
from pathlib import Path
import subprocess

import numpy as np
from city_project import RENDERS, ROOT, STATE
from city_views import SHOTS

DATA = ROOT/'data/work/city'
QGIS = os.environ.get('WARSAW_QGIS_PYTHON','C:/Program Files/QGIS 3.28.3/apps/Python39/python.exe')
TILE = 500


def terrain(x,y):
    """Same local datum and interpolation as city_bridges_data.nmt."""
    from scipy.ndimage import map_coordinates
    with np.load(DATA/'dtm4.npz') as dt:
        grid = np.nan_to_num(dt['z'],nan=-20.)+.21
        indices = [(y-float(dt['y0']))/4,(x-float(dt['x0']))/4]
    return map_coordinates(grid,indices,order=1,mode='nearest')


def roofs():
    """Compare one large roof face per building with stable 5 m LiDAR patches."""
    with np.load(DATA/'buildings.npz') as z:
        v,n,b = z['rv'],z['rn'],z['rb']
        ids,heights,palace = z['fid'],z['height'],z['palace']
    start = np.r_[0,np.cumsum(n)[:-1]]
    end = start+n-1
    j = np.arange(len(v))+1
    j[end] = start
    xy = v[:,:2].astype(float)
    cross = xy[:,0]*xy[j,1]-xy[:,1]*xy[j,0]
    area = np.abs(np.add.reduceat(cross,start))/2
    order = np.lexsort((-area,b))
    k = order[np.r_[True,np.diff(b[order])!=0]]
    k = k[area[k]>=100]
    centre = (np.add.reduceat(xy,start)/n[:,None])[k]
    x,y = np.floor(centre).astype(int).T
    grid = np.load(DATA/'heights_1m.npy',mmap_mode='r')
    # city_fix_data.grid uses a south-up grid with lower left (-4900,-4600).
    i,j = y+4600,x+4900
    inside = (i>=2)&(j>=2)&(i<grid.shape[0]-2)&(j<grid.shape[1]-2)
    k,i,j,x,y,centre = (a[inside] for a in (k,i,j,x,y,centre))
    samples = np.stack([grid[i+dy,j+dx] for dy in range(-2,3) for dx in range(-2,3)],1)
    observed = np.median(samples,axis=1)
    stable = np.isfinite(samples).all(1)&(np.ptp(samples,axis=1)<3)&(observed>4)
    protected = set(map(int,json.loads((DATA/'zones.json').read_text())))
    for row in json.loads((DATA/'tiers.json').read_text()).values():
        protected.update(row['ids'])
    hand = np.load(DATA/'hand.npz')['cells']
    cells = set(map(tuple,hand[:,1:3]))
    exclude = palace[b[k]] | (heights[b[k]]>=40) | np.isin(ids[b[k]],list(protected))
    exclude |= np.array([((a+2600)//3,(d+2600)//3) in cells for a,d in zip(x,y)])
    usable = stable & ~exclude
    face_z = np.maximum.reduceat(v[:,2],start)[k]
    delta = face_z-terrain(x,y)-observed
    rows = []
    import cv2
    for q in np.flatnonzero(usable & (abs(delta)>=8)):
        # A vertex mean can fall in a courtyard. Test the actual polygon.
        face = k[q]
        poly = xy[start[face]:end[face]+1]
        if cv2.pointPolygonTest((poly-centre[q]).astype('f'),(0.,0.),True)<3.5:
            continue
        rows.append(('roof',int(ids[b[face]]),x[q],y[q],float(delta[q]),float(face_z[q])))
    return rows,dict(building_records=len(ids),large_roofs_in_grid=len(k),
                     stable_unmasked=int(usable.sum()),roof_candidates=len(rows))


def streets():
    """Find contiguous gaps along at-grade BDOT arterials and collectors."""
    from PIL import Image
    spec = json.loads((DATA/'ground.json').read_text())['sheets']
    masks = []
    for name in ('wide','core'):
        w,s,size,n = spec[name]
        filename = 'ground_core2.png' if name=='core' else 'ground_wide.png'
        with Image.open(DATA/filename) as im:
            assert im.size==(n,n)
            masks.append((w,s,size,n,np.asarray(im.getchannel('R'))))
    rows = []
    total = length = 0
    command = [QGIS,'-B',str(Path(__file__).with_name('city_road_source.py'))]
    with subprocess.Popen(command,stdout=subprocess.PIPE) as source:
        for line in source.stdout:
            fid,kind,coords = json.loads(line)
            if not (kind or '').startswith(('droga główna','droga zbiorcza','droga ekspresowa','autostrada')):
                continue
            p = np.array(coords)
            d = np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
            u = np.arange(1,d[-1],2)
            x,y = [np.interp(u,d,v) for v in p.T]
            margin = np.full(len(u),np.nan)
            for w,s,size,n,mask in masks:
                # The ground shader uses the inner 99.7 percent of the core.
                edge = .0015*size if size==spec['core'][2] else 0
                ok = (x>w+edge)&(x<w+size-edge)&(y>s+edge)&(y<s+size-edge)
                c = ((x[ok]-w)*n/size).astype(int)
                r = ((s+size-y[ok])*n/size).astype(int)
                margin[ok] = (mask[r,c].astype(float)-128)/16
            total += 1
            length += 2*np.isfinite(margin).sum()
            changes = np.diff(np.r_[False,margin < -1,False].astype(int))
            for begin,end in zip(np.flatnonzero(changes==1),np.flatnonzero(changes==-1)):
                if end-begin>=8:
                    mid = (begin+end)//2
                    rows.append(('street',fid,x[mid],y[mid],2*(end-begin)))
    if source.returncode or not total:
        raise RuntimeError('No valid BDOT scan. Check QGIS and WARSAW_BDOT.')
    if rows:
        xyz = np.array([r[2:4] for r in rows])
        rows = [(*r,z) for r,z in zip(rows,terrain(*xyz.T))]
    return rows,dict(road_parts=total,road_km=round(float(length)/1000,1),street_candidates=len(rows))


def camera(x,y,z):
    """Projected size of ten metres. Occlusion needs a Blender check."""
    best = (0,'')
    for name,(pos,aim,lens) in SHOTS.items():
        if not (RENDERS/f'Warsaw_{name}.png').exists():
            continue
        f = np.subtract(aim,pos)
        f = f/np.linalg.norm(f)
        right = np.cross(f,[0,0,1])
        right /= np.linalg.norm(right)
        v = np.subtract([x,y,z],pos)
        depth = v@f
        if depth>0 and abs(v@right)<depth*18/lens and abs(v@np.cross(right,f))<depth*10.125/lens:
            best = max(best,(round(1920*lens*10/(36*depth)),name))
    return best


def main():
    buildings,stats = roofs()
    roads,counts = streets()
    stats.update(counts)
    tiles = defaultdict(list)
    for kind,fid,x,y,error,z in buildings+roads:
        tiles[(kind,int(x//TILE)*TILE,int(y//TILE)*TILE)].append((abs(error),fid,x,y,error,z))
    result = []
    for (kind,w,s),items in tiles.items():
        _,fid,x,y,error,z = max(items)
        pixels,view = camera(x,y,z)
        result.append((kind,w,s,len(items),fid,round(x),round(y),round(error,1),view,pixels))
    result.sort(key=lambda r:(-r[-1],-r[3],r[0],r[1],r[2]))
    stats.update(tile_size_m=TILE,review_groups=len(result))
    STATE.mkdir(exist_ok=True,parents=True)
    with (STATE/'review.csv').open('w',newline='',encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['kind','west','south','count','example_fid','x','y','difference_or_gap_m','camera','px_per_10m'])
        writer.writerows(result)
    (STATE/'review.json').write_text(json.dumps(stats,indent=2))
    print(stats)


if __name__=='__main__':
    main()
