"""Shared broadleaf prototypes for the Praga pilot."""
import bpy
import bmesh
import math
import random
from mathutils import Vector
import blender_trees as trees


def prototype(seed):
    """Use a three-unit trunk axis and one-unit crown radius, then scale per LiDAR peak."""
    rng = random.Random(seed+364)
    rand = rng.uniform
    bm = bmesh.new()
    var = bm.faces.layers.float.new("var")
    def offset(xy,z):
        return Vector((rand(-xy,xy),rand(-xy,xy),rand(-z,z)))
    root = Vector((0,0,-.045))
    knee = offset(.045,0) + Vector((0,0,.39))
    fork = knee + offset(.09,.16) + Vector((0,0,.39))
    leader = fork + offset(.16,.06) + Vector((0,0,1.3))
    trees.tube(bm,root,knee,.065,.044,9)
    trees.tube(bm,knee,fork,.045,.04,8)
    trees.tube(bm,fork,leader,.041,.013,7)
    for k in range(23):
        u=(k+.5)/23
        angle=2.4*k+rand(-.38,.38)
        side=Vector((math.cos(angle),math.sin(angle),0))
        start=fork.lerp(leader,u*.93)
        radius=rand(.51,.81)*(1-.66*u**4)
        tip=side*radius+Vector((0,0,1.3+1.36*u))+offset(.09,.13)
        mid=start.lerp(tip,.57)+offset(.11,.12)
        trees.tube(bm,start,mid,.023,.013)
        trees.tube(bm,mid,tip,.013,.005)
        for j in range(9):
            pt=mid.lerp(tip,rand(.46,1.05))+offset(.195,.21)
            trees.tube(bm,mid.lerp(tip,.37),pt,.006,.0025,3)
            tone=rand(.1,.8)
            for _ in range(10):
                cluster=pt+offset(.124,.126)
                for _ in range(8):
                    p=cluster+offset(.069,.065)
                    angle=rand(0,math.tau)
                    c,s=math.cos(angle),math.sin(angle)
                    size=rand(.017,.041)
                    a=Vector((c,s,rand(-.9,.55)))*size
                    b=Vector((-s,c,rand(-.8,.8)))*size*.62
                    f=bm.faces.new([bm.verts.new(v) for v in (p-a,p-b,p+a,p+b)])
                    f[var]=tone+rand(-.1,.2)
    me=bpy.data.meshes.new("Broadleaf %02d"%seed)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(trees.leaf_material())
    me.materials.append(trees.bark_material())
    return me


def place(records):
    protos=[prototype(i) for i in range(8)]
    b=bpy.data.materials["leaf"].node_tree.nodes["Principled BSDF"]
    b.inputs["Specular IOR Level"].default_value=.16
    col=bpy.data.collections.new("Broadleaf trees")
    bpy.context.scene.collection.children.link(col)
    rng=random.Random(938)
    for i,t in enumerate(records):
        h=t["h"]
        r=min(t["r"],.62*h)
        ob=bpy.data.objects.new("Canopy %04d"%i,rng.choice(protos))
        ob.location=t["x"],t["y"],t["zg"]
        ob.scale=(r,r*rng.uniform(.79,1.05),h/3)
        ob.rotation_euler.z=rng.uniform(0,math.tau)
        strength=rng.uniform(.66,1.24)
        hue=rng.uniform(.7,1.36)
        base=(.064*hue,.131,.028/hue)
        ob.color=(*[strength*(.76*x+.24*y**2.2) for x,y in zip(base,t["rgb"])],1)
        col.objects.link(ob)
    print("LiDAR canopy instances",len(records))
