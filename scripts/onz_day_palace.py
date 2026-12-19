"""Local coordinates in the Palace frame. Roof levels from Warsaw_Centre_palace.csv."""
import math
import bpy
from onz_blocks import finish

def build(scene):
    base=scene.objects["Warsaw | Palace of Culture"]
    verts,faces,slots=[],[],[]
    def band(lower,upper,slot,cap=False):
        i=len(verts)
        k=len(lower)
        verts.extend(lower+upper)
        for j in range(k):
            l=(j+1)%k
            faces.append((i+j,i+l,i+l+k,i+j+k))
            slots.append(slot)
        if cap:
            faces.append(tuple(range(i+k,i+2*k)))
            slots.append(slot)
    def circle(r,z):
        return [(-85+r*math.cos(j*math.tau/80),r*math.sin(j*math.tau/80),z) for j in range(80)]
    # Shallow rotunda, perimeter flashing and central roof fixture.
    for r,z,R,Z,slot in [(23.5,28.8,23.5,29.8,0),(23.5,29.8,22,29.8,1),
                          (22,29.8,22,30.6,2),(22,30.6,20,30.6,1),
                          (20,30.6,12,30.7,2),(12,30.7,4,31,2),
                          (4,31,3,33,3)]:
        band(circle(r,z),circle(R,Z),slot,Z==33)
    def box(x,y,w,d,z,h,slot):
        def rect(level):
            return [(x+u*w/2,y+v*d/2,level) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        band(rect(z),rect(h),slot,True)
    for side in (-1,1):
        box(0,side*50,32,31,28.7,32.4,0)
        box(0,side*50,32.9,31.9,32,32.6,1)
        box(0,side*55,23,16,32.6,36.8,0)
        box(0,side*55,24,17,36.8,37.5,1)
        for x in (-9,-6,-3,0,3,6,9):
            box(x,side*55,1.3,14,37.5,39.6,3)
        for x in (-10,10):
            box(x,side*61,2.4,2.5,37.5,40.1,0)
    data=bpy.data.meshes.new("Palace | Congress Hall and wing roofs")
    data.from_pydata(verts,[],faces)
    for name,color in [('stone',(.40,.35,.30)),('coping',(.57,.52,.45)),
                       ('metal',(.145,.147,.147)),('patina',(.088,.185,.16))]:
        data.materials.append(finish("Palace roof "+name,color,.65))
    data.polygons.foreach_set('material_index',slots)
    data.update()
    obj=bpy.data.objects.new(data.name,data)
    scene.collection.objects.link(obj)
    obj.location=base.location
    obj.rotation_euler=base.rotation_euler
    obj["Source"]="2025 Palace point crop. Inferred trim, ribs, colours and edge positions."
    scene["Palace roof faces"]=len(faces)
