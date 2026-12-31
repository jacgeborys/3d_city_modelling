"""Apply validated local fits to intact original LiDAR roofs in memory."""
import json
from pathlib import Path
import numpy as np
import bpy
from mathutils.bvhtree import BVHTree
from city_street import Kit, simple

DATA = Path(__file__).resolve().parents[1]/'output/audit49/finished'


def keys(x):
    return np.ascontiguousarray(x,dtype=np.float32).view('V12').ravel()


def build(views):
    ob = bpy.data.objects.get('Real | lidar roofs')
    if not ob or not (DATA/'fit.npz').exists() or bpy.context.scene.get('roofs49'):
        return
    rows = json.loads((DATA/'report.json').read_text())['selected']
    candidates = [i for i,row in enumerate(rows) if not views or
                  any(np.linalg.norm(np.array(row['xy'])-p[:2])<540 for _,p,_ in views)]
    if not candidates:
        return
    mesh = ob.data
    xyz = np.empty((len(mesh.vertices),3),np.float32)
    mesh.vertices.foreach_get('co',xyz.ravel())
    if not len(xyz):
        return
    # Match exact float32 XYZ triples, then check every triangle is still present.
    data = np.load(DATA/'fit.npz')
    verts,start = data['v'],data['start']
    values = keys(xyz)
    order = np.argsort(values)
    sorted_keys = values[order]
    loops = np.empty(len(mesh.loops),np.int32)
    mesh.loops.foreach_get('vertex_index',loops)
    if len(loops)!=3*len(mesh.polygons):
        return
    triangles = loops.reshape(-1,3)
    owner = np.full(len(xyz),-1,np.int32)
    matched = {}
    for i in candidates:
        v = verts[start[i]:start[i+1]]
        query = keys(v[:,:3])
        # Coplanar sections store a separate vertex for each incident triangle.
        # Pair equal coordinates one-to-one, requiring identical multiplicities.
        values0,n = np.unique(query,return_counts=True)
        begin = np.searchsorted(sorted_keys,values0)
        end = np.searchsorted(sorted_keys,values0,side='right')
        if not np.array_equal(n,end-begin):
            continue
        rank = np.arange(len(query))-np.repeat(np.cumsum(n)-n,n)
        ids = np.empty(len(query),dtype=int)
        ids[np.argsort(query)] = order[np.repeat(begin,n)+rank]
        if np.any(owner[ids]>=0):
            continue
        owner[ids] = i
        matched[i] = ids
    face = owner[triangles]
    kit = Kit()
    applied = []
    moved = coloured = 0
    attr = mesh.attributes.get('tint')
    colours = np.empty((len(mesh.polygons),4),np.float32)
    if attr:
        attr.data.foreach_get('color',colours.ravel())
    for i,ids in matched.items():
        row = rows[i]
        test = (face==i)
        if test.any(1).sum()!=row['faces'] or test.all(1).sum()!=row['faces']:
            continue
        mask = test.all(1)
        t = triangles[mask]
        if attr and row['tone'] and not np.any(colours[mask,0]>.001):
            colours[mask,:3] = row['tone']
            coloured += 1
        yaw = row['yaw']
        if row['smooth']:
            # Also freeze the exact boundary of the live mesh.
            positions = keys(xyz[ids])
            unique = np.unique(positions)
            tt = np.searchsorted(unique,keys(xyz[t])).reshape(-1,3)
            edges = np.sort(np.vstack((tt[:,[0,1]],tt[:,[1,2]],tt[:,[2,0]])),axis=1)
            e,n = np.unique(edges,axis=0,return_counts=True)
            interior = ~np.isin(np.searchsorted(unique,positions),e[n==1])
            target = verts[start[i]:start[i+1],3]
            if np.array_equal(xyz[ids[~interior],2],target[~interior]):
                xyz[ids,2] = target
                moved += 1
        # A proposed cap must meet the real roof. Skip hidden or floating details.
        keep,local = np.unique(t.ravel(),return_inverse=True)
        surface = BVHTree.FromPolygons(xyz[keep].tolist(),local.reshape(-1,3).tolist(),all_triangles=True)
        count = 0
        for x,y,z,top,w,d in row['plant']:
            hit = surface.ray_cast((x,y,top+6),(0,0,-1),10)[0]
            if hit is None or hit.z>top+.30 or hit.z<z-.65:
                continue
            w,d = max(.43,w*.59),max(.43,d*.59)
            h = max(top,hit.z+.12)
            base = min(hit.z,z)-.35
            kit.box((x,y,base),(w,d,h-base),'metal' if max(w,d)>1.35 else 'stone',yaw)
            kit.box((x,y,h),(w+.11,d+.11,.12),'edge',yaw)
            if min(w,d)>1.12:
                for offset in np.arange(-.35*d,.36*d,.29):
                    kit.box((x-np.sin(yaw)*offset,y+np.cos(yaw)*offset,h+.12),
                            (w*.8,.13,.06),'metal',yaw)
            count+=1
        applied.append((row['fid'],count))
    if coloured:
        attr.data.foreach_set('color',colours.ravel())
    if moved:
        mesh.vertices.foreach_set('co',xyz.ravel())
        mesh.update()
    if kit.f:
        palette={'metal':(.153,.162,.169),'stone':(.293,.269,.229),'edge':(.083,.088,.089)}
        kit.mesh('LM | Roof details 49',{k:simple('R49 | '+k,c,.74) for k,c in palette.items()})
    bpy.context.scene['roofs49'] = True
    print('ROOFS49',len(candidates),'nearby',len(applied),'matched',moved,'smoothed',coloured,'tinted',
          sum(n for _,n in applied),'details',json.dumps(applied),flush=True)
