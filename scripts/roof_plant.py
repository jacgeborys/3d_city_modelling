"""Fit inferred rooftop plant to horizontal survey faces in a tower's local axes."""
import json
import math
import numpy as np

STEP = .25


def rotation(cfg):
    t = math.radians(cfg['angle'])
    return np.array([[math.cos(t), -math.sin(t)], [math.sin(t), math.cos(t)]])


def raster(triangles):
    """Sample highest upward triangle, preserving holes in the projected roof."""
    p = np.array(triangles)
    lo = np.floor(p[:,:,:2].min((0,1))/STEP)-2
    hi = np.ceil(p[:,:,:2].max((0,1))/STEP)+3
    x,y = np.ogrid[lo[0]:hi[0],lo[1]:hi[1]]
    height = np.zeros((len(x), y.size))
    for tri in p:
        a,b,c = tri[:,:2]/STEP
        hit = True
        for u,v in ((a,b),(b,c),(c,a)):
            hit = hit & ((v[0]-u[0])*(y-u[1]) >= (v[1]-u[1])*(x-u[0])-1e-6)
        height[hit] = np.maximum(height[hit], tri[0,2])
    return lo.astype(int),height


def inset(mask):
    return np.logical_and.reduce([np.roll(mask,(i,j),(0,1))
                                  for i in (-1,0,1) for j in (-1,0,1)])


def largest(mask, min_side, anchor=None):
    """Maximal all-true rectangle, optionally constrained to cover a mast."""
    hist = np.zeros(mask.shape[1],int)
    best,rect = 0,None
    for i,row in enumerate(mask):
        hist = (hist+1)*row
        if anchor is not None and i<anchor[0]:
            continue
        stack = []
        for j,h in enumerate(hist.tolist()+[0]):
            left = j
            while stack and stack[-1][1]>h:
                left,t = stack.pop()
                area = t*(j-left)
                if area<=best or min(t,j-left)<min_side:
                    continue
                if anchor is not None and not (i-t+1<anchor[0]<i and left<anchor[1]<j-1):
                    continue
                best,rect = area,(i-t+1,left,i,j-1)
            if h and (not stack or stack[-1][1]<h):
                stack.append((left,h))
    return rect


def fit(triangles, mast, loops):
    origin,z = raster(triangles)
    # Even-odd rule also subtracts inner rings (light wells).
    i,j = np.indices(z.shape)
    x,y = (i+origin[0])*STEP,(j+origin[1])*STEP
    inside = np.zeros_like(z,dtype=bool)
    for loop in loops:
        for (u,v),(s,t) in zip(loop,np.roll(loop,1,axis=0)):
            if t!=v:
                inside ^= ((v>y)!=(t>y)) & (x<u+(y-v)*(s-u)/(t-v))
    z[~inside] = 0
    deck = float(z[z>0].min())
    levels = sorted(set(z[z>deck+.1].tolist()),reverse=True)
    free = inset(z>0)
    rooms = []

    def place(r,h,kind):
        a,b,c,d = r
        xy = (np.array(r)+np.tile(origin,2))*STEP
        rooms.append(dict(bounds=xy.tolist(),top=h,kind=kind))
        free[max(a-1,0):c+2,max(b-1,0):d+2] = False

    if mast:
        assert abs(levels[0]-mast['base'])<.01
        # The shaft is often close to the rim of the scanned housing.
        # Allow a small bearing pad, confined to the measured deck.
        x,y = -origin
        core = z>=levels[0]-.01
        core[:max(0,x-18)] = False
        core[x+19:] = False
        core[:,:max(0,y-18)] = False
        core[:,y+19:] = False
        # Include the plate even where it overhangs its support at a roof edge.
        core[x-2:x+3,y-2:y+3] = True
        r = largest((z>0) & core,4,(x,y))
        if not r:
            raise ValueError('Check mast plate clearance')
        place(r,levels[0],'mast')

    # Work downwards. Never bridge a light well or cover a higher module.
    free &= inset(inset(inside))
    for h in levels:
        mask = inset(z>=h-.01)
        for _ in range(4):
            r = largest(free & mask,9)
            if r is None:
                break
            a,b,c,d = r
            if (c-a)*(d-b)*STEP**2<(10 if mast else 6):
                break
            place(r,h,'room')
    if not rooms:
        raise ValueError('No supported rooftop equipment found')
    # Reserve one broad, accessible patch for a low service hatch.
    hatch = None
    if mast:
        r = largest(inset(free),25)
        if r:
            a,b,c,d = r
            hatch = ((origin+np.array([(a+c)/2,(b+d)/2+5]))*STEP).tolist()
    return deck,rooms,hatch


class Parts:
    """One indexed mesh per roof. All dimensions in the roof frame, in metres."""
    def __init__(self):
        self.vertices,self.faces,self.slots = [],[],[]

    def prism(self,ring,z,h,slot):
        start = len(self.vertices)
        n = len(ring)
        self.vertices.extend((x,y,v) for v in (z,h) for x,y in ring)
        self.faces.append(tuple(reversed(range(start,start+n))))
        self.faces.append(tuple(range(start+n,start+2*n)))
        for j in range(n):
            a,b = start+j-1 if j else start+n-1,start+j
            self.faces.append((a,b,b+n,a+n))
        self.slots.extend([slot]*(n+2))

    def box(self,x,y,u,v,z,h,slot):
        assert u>x and v>y and h>z
        self.prism([(x,y),(u,y),(u,v),(x,v)],z,h,slot)

    def surface(self,loops,deck,hatch):
        # Low membrane seams clipped by even-odd crossings of all terrace rings.
        xy = np.vstack(loops)
        for x in np.arange(xy[:,0].min()+.75,xy[:,0].max(),1.45):
            ys = sorted(v+(x-u)*(t-v)/(s-u) for loop in loops
                        for (u,v),(s,t) in zip(loop,np.roll(loop,1,axis=0))
                        if min(u,s)<=x<max(u,s))
            for a,b in zip(ys[::2],ys[1::2]):
                if b-a>.4:
                    self.box(x-.015,a+.15,x+.015,b-.15,deck-.01,deck+.012,4)
        if not hatch:
            return
        x,y = hatch
        self.box(x-.82,y-1.1,x+.82,y+1.1,deck,deck+.32,4)
        self.box(x-.86,y-1.14,x+.86,y+1.14,deck+.30,deck+.41,2)
        for sign in (-1,1):
            side = x+sign*1.04
            for dy in (-1.25,0,1.25):
                self.box(side-.033,y+dy-.033,side+.033,y+dy+.033,deck,deck+1.05,2)
            for dz in (.56,1.02):
                self.box(side-.032,y-1.28,side+.032,y+1.28,deck+dz,deck+dz+.06,2)
                if sign==1:
                    self.box(x-1.04,y+1.22,x+1.04,y+1.28,deck+dz,deck+dz+.06,2)
        for j in range(5):
            v = y-1.26-.6*j
            self.box(x-.56,v-.555,x+.56,v,deck,deck+.04,0)

    def fan(self,x,y,r,z):
        for size,dz,mat in [(1,.11,2),(.87,.125,1),(.2,.16,3)]:
            ring = [(x+r*size*math.cos(i*math.pi/10),y+r*size*math.sin(i*math.pi/10))
                    for i in range(20)]
            self.prism(ring,z,z+dz,mat)
        for i in range(-4,5):
            q = y+i*.16*r
            w = r*math.sqrt(.81-(.16*i)**2)
            self.box(x-w,q-.016,x+w,q+.016,z+.13,z+.158,4)

    def room(self,idx,room,deck):
        a,b,c,d = room['bounds']
        top = room['top']
        mast = room['kind']=='mast'
        w,l = c-a,d-b
        vertical = l>w
        length,width = max(w,l),min(w,l)
        # Recessed cooling banks, spaced in physical units along the long side.
        fans = not mast and length>=4 and idx%3==1
        duct = not mast and length>=5 and not fans and (idx%3==0 or length>10)
        lid = top-(.27 if fans else .68 if duct else .015)
        room.update(lid=lid,duct=duct)
        self.box(a,b,c,d,deck-.02,lid-.1,0 if mast else (0,4,0,3)[idx%4])
        self.box(a-.055,b-.055,c+.055,d+.055,lid-.12,lid,2 if mast else 3)
        self.box(a-.035,b-.035,c+.035,d+.035,deck,deck+.19,1)
        for edge in (a,c):
            for side in (b,d):
                self.box(edge-.07,side-.07,edge+.07,side+.07,deck+.08,lid-.07,2)
        # Flush cladding on the tall core and shadowed intake screens on modules.
        for axis in (0,1):
            start,end,left,right = (a,c,b,d) if axis==0 else (b,d,a,c)
            def strip(x,y,z,h,depth,t,slot):
                for edge,sign in ((left,-1),(right,1)):
                    u,v = sorted((edge+sign*depth,edge+sign*(depth+t)))
                    bounds = (x,u,y,v) if axis==0 else (u,x,v,y)
                    self.box(*bounds,z,h,slot)
            span = end-start
            if span>1.8:
                z = max(deck+.3,lid-1.6)
                strip(start+.18,end-.18,z,lid-.22,0,.033,1)
                for k in range(1,int((lid-z-.22)/.17)):
                    strip(start+.18,end-.18,z+k*.17,z+k*.17+.047,.028,.064,4)
                bays = math.ceil(span/1.6)
                for j in range(1,bays):
                    x = start+span*j/bays
                    strip(x-.034,x+.034,deck+.17,lid-.11,0,.095,2)
            for k in range(1,math.ceil((lid-deck)/3.2)):
                h = deck+k*(lid-deck)/math.ceil((lid-deck)/3.2)
                strip(start,end,h,h+.09,0,.055,2)
        room['fans'] = 0
        if fans:
            radius = min(.91,width*.37)
            n = min(5,max(1,int((length-.4)/(2*radius+.48))))
            for j in range(n):
                along = (j+.5)*length/n
                x,y = ((a+c)/2,b+along) if vertical else (a+along,(b+d)/2)
                r = radius+.09
                self.box(x-r,y-r,x+r,y+r,lid-.01,lid+.095,0)
                self.fan(x,y,radius,lid+.095)
            room['fans'] = n
        elif duct:
            # Low insulated supply trunk on cross rails with two return legs.
            def trunk(s,t,p,q,z,h,m):
                bounds = (a+p,b+s,a+q,b+t) if vertical else (a+s,b+p,a+t,b+q)
                self.box(*bounds,lid+z,lid+h,m)
            p = width*.26
            for s in (.4,length-1.25):
                trunk(s,s+.85,p,p+.74,-.01,.26,4)
            trunk(.4,length-.4,p,p+.74,.23,.64,2)
            for s in np.arange(.6,length-.5,1.3):
                trunk(s,s+.045,p-.025,p+.765,.21,.67,0)
            for s in np.arange(.55,length-1.6,2.8):
                trunk(s,s+1.23,width-.87,width-.21,-.01,.14,4)
                trunk(s+.06,s+1.17,width-.82,width-.26,.13,.17,2)
        elif not mast:
            # Raised seams on standing-seam roof panels.
            for j in range(1,int(width/.72)):
                s = j*.72
                bounds = (a+s,b,a+s+.026,d) if vertical else (a,b+s,c,b+s+.026)
                self.box(*bounds,lid-.01,lid+.015,4)

    def link(self,name,materials,collection,xy,cfg):
        import bpy
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices,[],self.faces)
        for mat in materials:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set('material_index',np.array(self.slots,dtype=np.int32))
        mesh.update()
        ob = bpy.data.objects.new(name,mesh)
        ob.location.xy = xy
        ob.rotation_euler.z = math.radians(cfg['angle'])
        collection.objects.link(ob)
        return ob


def local(face,xy,rot):
    p = np.array([v.co[:] for v in face.verts])
    p[:,:2] = (p[:,:2]-xy)@rot
    return p


def deck_loops(walls,cfg,xy,radius):
    """Closed rings from the last walls immediately below the new deck."""
    rot = rotation(cfg)
    links = {}
    for a,b,lo,hi in walls:
        if not lo<cfg['deck']-.01<=hi:
            continue
        u,v = (np.mean([a,b],axis=0)-xy)@rot
        if u*u+v*v>radius**2 or not cfg.get('u_min',-100)<u<cfg.get('u_max',100):
            continue
        links.setdefault(tuple(a),[]).append(tuple(b))
        links.setdefault(tuple(b),[]).append(tuple(a))
    if not links or any(len(v)!=2 for v in links.values()):
        raise ValueError('Check survey rings at '+str(cfg))
    loops = []
    while links:
        p = next(iter(links))
        ring = []
        while p in links:
            ring.append(p)
            a,b = links.pop(p)
            p = a if a in links else b
        loops.append((np.array(ring)-xy)@rot)
    return loops


def build(scene,tag,spec,out,finish):
    import bpy,bmesh
    from mathutils.geometry import tessellate_polygon
    from mathutils import Vector
    src = json.loads((out/'diagnostics'/spec['crowns']).read_text())
    walls = json.loads((out/'diagnostics'/src['manifest']['geometry']).read_text())['walls']
    collection = bpy.data.collections.new(tag)
    scene.collection.children.link(collection)
    mats = [finish('weathered zinc',(.24,.27,.29),.44,.35),
            finish('intake',(.021,.028,.034),.64,.18),
            finish('flashing',(.42,.46,.48),.36,.54),
            finish('powder coat',(.48,.50,.51),.58,.22),
            finish('slate',(.135,.16,.18),.52,.38)]
    body = scene.objects['ONZ | survey envelopes']
    assert body.matrix_world.is_identity
    bm = bmesh.new()
    bm.from_mesh(body.data)
    decks = {}
    # Index the high faces once, independent of how many towers are requested.
    minimum = min(cfg['deck'] for cfg in spec['roofs'])-.01
    high = [f for f in bm.faces if max(v.co.z for v in f.verts)>=minimum]
    for cfg in spec['roofs']:
        tower = cfg['tower']
        annex = cfg.get('annex',False)
        name = tower+(' annex' if annex else '')
        mast = src['towers'][tower]
        xy = np.array(mast['xy'])
        rot = rotation(cfg)
        radius = next(t['radius'] for t in src['manifest']['towers'] if t['name']==tower)
        selected,tris,clip = [],[],[]
        for face in high:
            if not face.is_valid:
                continue
            u,v = (np.array(face.calc_center_median()[:2])-xy)@rot
            if u*u+v*v>radius**2 or not cfg.get('u_min',-100)<u<cfg.get('u_max',100):
                continue
            p = local(face,xy,rot)
            lo,hi = min(p[:,2]),max(p[:,2])
            if hi<=cfg['deck']+.01 and lo<cfg['deck']-.01:
                continue
            if lo<cfg['deck']-.01:
                assert abs(face.normal.z)<.01
                clip.append(face)
                continue
            selected.append(face)
            if face.normal.z>.99:
                assert len(p)==3 and hi-lo<.001
                tris.append(p)
        if not annex:
            ob = scene.objects[mast['object']]
            assert ob.matrix_world.is_identity
            plate, = [f for f in ob.data.polygons if f.normal.z>.99 and
                      abs(f.center.z-mast['base'])<.001]
            ring = [ob.data.vertices[i].co.copy() for i in plate.vertices]
            for indices in tessellate_polygon([ring]):
                q = np.array([ring[i][:] for i in indices])
                q[:,:2] = (q[:,:2]-xy)@rot
                tris.append(q)
        loops = deck_loops(walls,cfg,xy,radius)
        deck,rooms,hatch = fit(tris,None if annex else mast,loops)
        assert abs(deck-cfg['deck'])<.01
        parts = Parts()
        parts.surface(loops,deck,hatch)
        # A horizontal cut through the walls avoids projecting overhangs
        # onto the deck. Tessellation accepts holes in the main ring.
        contours = [[Vector((*q,deck)) for q in loop@rot.T+xy] for loop in loops]
        verts = [p for contour in contours for p in contour]
        new = [[verts[i] for i in tri] for tri in tessellate_polygon(contours)]
        for loop in loops:
            for a,b in zip(loop,np.roll(loop,1,axis=0)):
                delta = b-a
                normal = np.array([-delta[1],delta[0]])/np.linalg.norm(delta)
                for width,z,h,slot in [(.085,-.04,.31,4),(.12,.30,.37,2)]:
                    n = normal*width
                    parts.prism([a-n,b-n,b+n,a+n],deck+z,deck+h,slot)
        for f in clip:
            new.append([(v.co.x,v.co.y,min(v.co.z,deck)) for v in f.verts])
        removed = selected+clip
        material = next(f.material_index for f in selected if f.normal.z>.99)
        wall = next(f.material_index for f in selected if abs(f.normal.z)<.01)
        bmesh.ops.delete(bm,geom=removed,context='FACES')
        for coords in new:
            f = bm.faces.new([bm.verts.new(p) for p in coords])
            f.normal_update()
            if f.normal.z<-.9:
                f.normal_flip()
            f.material_index = material if len(coords)==3 else wall
        for idx,r in enumerate(rooms):
            parts.room(idx,r,deck)
        if not annex:
            # Give the retained survey plate a bearing on the new housing.
            outline = (np.array([v[:2] for v in ring])-xy)@rot
            parts.prism(outline,mast['base']-.17,mast['base']-.002,2)
        ob = parts.link(name+' | roof plant',mats,collection,xy,cfg)
        decks[name] = dict(object=ob.name,level=deck,rooms=rooms,hatch=hatch,removed=len(removed),
                           deck_faces=len(new),vertices=len(parts.vertices))
    bm.to_mesh(body.data)
    bm.free()
    body.data.update()
    body['crowns'] = 'Equipment above selected survey decks inferred in '+tag
    return dict(manifest=spec,decks=decks)


def verify(scene,data,out):
    import bpy,onz_crowns,rondo1_round
    from mathutils import Vector
    src = out/'diagnostics'
    spec = data['manifest']
    onz_crowns.verify(scene,json.loads((src/spec['crowns']).read_text()))
    rondo1_round.verify(scene,json.loads((src/spec['curtain']).read_text()))
    deps = bpy.context.evaluated_depsgraph_get()
    deps.update()
    for name,item in data['decks'].items():
        ob = scene.objects[item['object']]
        assert len(ob.data.vertices)==item['vertices']
        fans = 0
        for room in item['rooms']:
            a,b,c,d = room['bounds']
            h = room['lid']
            fans += room['fans']
            centre = ob.matrix_world@Vector(((a+c)/2,(b+d)/2,item['level']+.12))
            ok,q,_,_,owner,_ = scene.ray_cast(deps,centre,(0,0,-1),distance=.16)
            assert ok and abs(q.z-item['level'])<.015,(name,'deck',owner,q)
            # Probe both sides below the lid, clear of the bearing and trim.
            for x in (a+.16,c-.16):
                p = ob.matrix_world@Vector((x,(b+d)/2,h-.23))
                ok,point,_,_,owner,_ = scene.ray_cast(deps,p,(0,0,1),distance=.24)
                expected = [h-.12]
                if room['kind']=='mast':
                    expected.append(room['top']-.17)
                assert ok and owner==ob and min(abs(point.z-z) for z in expected)<.005,(name,owner,point,h)
        print('Batch checked',name,len(item['rooms']),'rooms',fans,'fans',flush=True)
