"""Shared Praga vehicle meshes on surveyed ONZ terrain, with camera-driven detail."""
import math
import json
import bpy
import numpy as np
from mathutils import Vector,Matrix
from praga_vehicles import SHAPES,prototype,srgb2lin


def switch(name,source,threshold):
    group = bpy.data.node_groups.new(name,'GeometryNodeTree')
    for flow in ('INPUT','OUTPUT'):
        group.interface.new_socket(name='Geometry',in_out=flow,socket_type='NodeSocketGeometry')
    link = group.links.new
    def node(t,x,y):
        n = group.nodes.new(t)
        n.location = (x,y)
        return n
    cam = node('GeometryNodeInputActiveCamera',-900,350)
    obj = node('GeometryNodeSelfObject',-900,0)
    distance = node('ShaderNodeVectorMath',-480,350)
    distance.operation = 'DISTANCE'
    for i,src in enumerate((cam,obj)):
        info = node('GeometryNodeObjectInfo',-700,350-i*350)
        link(src.outputs[0],info.inputs['Object'])
        link(info.outputs['Location'],distance.inputs[i])
    test = node('ShaderNodeMath',-270,350)
    test.operation = 'LESS_THAN'
    test.inputs[1].default_value = threshold
    link(distance.outputs['Value'],test.inputs[0])
    close = node('GeometryNodeObjectInfo',-260,-100)
    close.inputs['Object'].default_value = source
    select = node('GeometryNodeSwitch',0,230)
    select.input_type = 'GEOMETRY'
    link(test.outputs[0],select.inputs['Switch'])
    link(node('NodeGroupInput',-260,100).outputs['Geometry'],select.inputs['False'])
    link(close.outputs['Geometry'],select.inputs['True'])
    link(select.outputs[0],node('NodeGroupOutput',200,230).inputs['Geometry'])
    return group


def ground(scene,deps,x,y,angle,kind):
    # Fit the road plane at all four tyre contact patches.
    length,width = SHAPES[kind][:2]
    u = Vector((math.cos(angle),math.sin(angle),0))
    v = Vector((-u.y,u.x,0))
    patches = []
    for axle in (-.314,.309):
        for side in (-.44,.44):
            p = Vector((x,y,9))+u*(axle*length)+v*(side*width)
            hit,pos,_,_,owner,_ = scene.ray_cast(deps,p,(0,0,-1),distance=18)
            if not hit or owner.name!='ONZ | terrain, roads and tramways':
                raise ValueError((x,y,owner))
            patches.append((pos.x-x,pos.y-y,1,pos.z))
    samples = np.array(patches)
    fit = np.linalg.lstsq(samples[:,:3],samples[:,3],rcond=None)[0]
    error = float(abs(samples[:,:3]@fit-samples[:,3]).max())
    assert error<.06 and np.linalg.norm(fit[:2])<.15,(kind,error,fit)
    z = Vector((-fit[0],-fit[1],1)).normalized()
    side = z.cross(u).normalized()
    return Vector((x,y,fit[2])),Matrix((side.cross(z),side,z)).transposed().to_euler(),error


def check_parking(scene,deps,loc,rot,kind,parked):
    length,width = SHAPES[kind][:2]
    u,v = (rot.to_matrix()@Vector(axis) for axis in ((1,0,0),(0,1,0)))
    corners = [loc+u*i*length+v*j*width for i in (-.505,.505) for j in (-.52,.52)]
    for dz in (.38,1.05):
        for i,j in ((0,1),(1,3),(3,2),(2,0)):
            edge = corners[j]-corners[i]
            start = corners[i]+Vector((0,0,dz))
            hit,_,_,_,owner,_ = scene.ray_cast(deps,start,edge.normalized(),distance=edge.length)
            assert not hit,(loc,owner)
    for axes,other in parked:
        for axis in (*axes,u,v):
            p = [axis.dot(c) for c in corners]
            q = [axis.dot(c) for c in other]
            if max(p)<min(q) or max(q)<min(p):
                break
        else:
            raise ValueError('Overlapping vehicles at '+str(loc))
    parked.append(((u,v),corners))


def build(scene,tag,spec):
    coll = bpy.data.collections.new(tag)
    scene.collection.children.link(coll)
    cache,records,parked = {},[],[]
    deps = bpy.context.evaluated_depsgraph_get()
    deps.update()
    for i,(px,py,angle,kind,color) in enumerate(spec['cars']):
        x = (px-spec['origin_px'][0])/spec['pixels_per_m']
        y = (spec['origin_px'][1]-py)/spec['pixels_per_m']
        loc,rot,error = ground(scene,deps,x,y,math.radians(angle),kind)
        check_parking(scene,deps,loc,rot,kind,parked)
        if kind not in cache:
            close = bpy.data.objects.new(tag+' | source '+kind,prototype(kind,True))
            coll.objects.link(close)
            close.hide_render = True
            close.hide_set(True)
            cache[kind] = prototype(kind,False),switch(tag+' | '+kind,close,spec['detail_m']),len(close.data.vertices)
        mesh,group,n = cache[kind]
        car = bpy.data.objects.new(tag+' | '+str(i),mesh)
        coll.objects.link(car)
        car.location,car.rotation_euler = loc,rot
        car.color = (*[srgb2lin(v/255.) for v in bytes.fromhex(color)],1)
        car.modifiers.new('Distance','NODES').node_group = group
        records.append(dict(name=car.name,near=n,far=len(mesh.vertices),road_error=error))
    return dict(manifest=spec,cars=records,types=len(cache))


def verify(scene,data,out):
    import roof_plant
    report = out/'diagnostics'/(data['manifest']['base'].rsplit('.',1)[0]+'.json')
    roof_plant.verify(scene,json.loads(report.read_text()),out)
    original = scene.camera
    camera = bpy.data.objects.new('Vehicle check',original.data)
    scene.collection.objects.link(camera)
    try:
        scene.camera = camera
        for key,distance in [('near',15),('far',180)]:
            camera.location = scene.objects[data['cars'][0]['name']].location+Vector((0,0,distance))
            deps = bpy.context.evaluated_depsgraph_get()
            deps.update()
            for item in data['cars']:
                car = scene.objects[item['name']]
                assert item['near']>item['far']
                assert len(car.evaluated_get(deps).data.vertices)==item[key],(key,car)
    finally:
        scene.camera = original
        bpy.data.objects.remove(camera,do_unlink=True)
    print('Batch checked',len(data['cars']),'vehicles',data['types'],'types, both levels of detail')
