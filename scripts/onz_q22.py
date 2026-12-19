"""Architectural still study. Keep the existing survey, fit the sloping roof,
and layer mullions, office silhouettes and reflective lites on its wall runs.
All dimensions are local metres. Bay phase, depth, shading and trim inferred.
"""
from pathlib import Path
import math
import json
from random import Random
import bpy
from mathutils import Vector, Matrix

Z = Vector((0,0,1))
KEY = "Q22 | September"
# CCW, base survey runs at 67.4 to 146.6. Source q22_facades.json
# and ONZ | survey envelopes. The narrow end facets are separate returns.
A,B,C,D,E,F,G = [Vector((x,y,0)) for x,y in (
    (-31.78,297.84),(-21.28,265.84),(-5.78,261.84),(4.72,287.84),
    (-1.78,319.84),(-5.78,321.34),(-30.78,304.84))]
H,I,J,K,L,M = [Vector((x,y,0)) for x,y in (
    (-23.78,270.34),(-17.28,261.84),(-10.78,227.84),
    (20.22,235.34),(10.22,273.84),(5.22,274.34))]


def surface(name, rgb, rough=.4, metal=0, glow=0):
    mat=bpy.data.materials.new(KEY+" | "+name)
    mat.use_nodes=True
    p=mat.node_tree.nodes["Principled BSDF"]
    for k,v in (("Base Color",(*rgb,1)),("Roughness",rough),("Metallic",metal),
                ("Emission Color",(*rgb,1)),("Emission Strength",glow)):
        p.inputs[k].default_value=v
    mat.diffuse_color=(*rgb,1)
    return mat


def finishes(folder):
    m={
        "rail":surface("Satin aluminium",(.28,.335,.38),.33,.49),
        "shadow":surface("Graphite reveals",(.011,.019,.026),.55,.18),
        "spandrel":surface("Backpainted glass",(.021,.055,.071),.28,.37),
        "ceiling":surface("Soffits",(.24,.26,.25),.65,.03,.035),
        "fin":surface("Anodised edge",(.115,.16,.19),.28,.61),
        "blind":surface("Pearl screens",(.36,.345,.30),.77,.02,.08),
        "cool":surface("Slate screens",(.115,.204,.23),.58,.12,.1),
        "light":surface("Office strips",(.9,.78,.56),.48,.04,1.3),
        "silver":surface("Crown seams",(.42,.48,.53),.36,.52),
        "letter":surface("Fascia lettering",(.91,.935,.96),.31,.16,.16),
        "green":surface("Lime enamel",(.29,.64,.015),.35,.17,.1),
        "roof":surface("Deck",(.095,.12,.14),.66,.08),
        "cell":surface("Solar glass",(.032,.068,.108),.27,.42),
        "cell2":surface("Solar glass B",(.041,.078,.115),.24,.38),
    }
    for i,frac in enumerate((.29,.36,.43,.475)):
        mat=surface("Insulated lite "+str(i),(.50,.685,.76),.09+.012*i,1)
        tree=mat.node_tree
        glass=tree.nodes.new("ShaderNodeBsdfTransparent")
        glass.inputs[0].default_value=(.75,.91,.94,1)
        mix=tree.nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value=frac
        tree.links.new(glass.outputs[0],mix.inputs[1])
        tree.links.new(tree.nodes["Principled BSDF"].outputs[0],mix.inputs[2])
        tree.links.new(mix.outputs[0],tree.nodes["Material Output"].inputs[0])
        m[i]=mat
    for side in ("west","south","east","north","return"):
        mat=surface("Office "+side,(.04,.07,.095),.61,.12)
        tree=mat.node_tree
        tex=tree.nodes.new("ShaderNodeTexImage")
        tex.image=bpy.data.images.load(str(folder/f"Q22_z21_{side}.png"))
        tex.image.pack()
        p=tree.nodes["Principled BSDF"]
        tree.links.new(tex.outputs["Color"],p.inputs["Base Color"])
        tree.links.new(tex.outputs["Color"],p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value=.49
        m[side]=mat
    return m


class Assembly:
    def __init__(self,mats,collection):
        self.mats=mats
        self.col=collection
        self.slots={k:i for i,k in enumerate(mats)}
        self.points=[]
        self.faces=[]
        self.ids=[]
        self.uv=[]
        self.count=0
        self.rng=Random(22649)

    def quad(self,key,a,b,c,d):
        i=len(self.points)
        self.points.extend((tuple(a),tuple(b),tuple(c),tuple(d)))
        self.faces.append((i,i+1,i+2,i+3))
        self.uv.extend(((0,0),(1,0),(1,1),(0,1)))
        self.ids.append(self.slots[key])

    def beam(self,key,a,b,width,height=None):
        axis=(b-a).normalized()
        n=axis.cross(Z if abs(axis.z)<.99 else Vector((1,0,0))).normalized()
        h=axis.cross(n)*((height or width)*.5)
        n*=width*.5
        i=len(self.points)
        for t in (a,b):
            self.points.extend(tuple(t+p) for p in (-n-h,n-h,n+h,-n+h))
        for ring in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            self.faces.append(tuple(i+j for j in ring))
            self.uv.extend(((0,0),)*4)
            self.ids.append(self.slots[key])

    def finish(self):
        mesh=bpy.data.meshes.new(KEY)
        mesh.from_pydata(self.points,[],self.faces)
        for mat in self.mats.values():
            mesh.materials.append(mat)
        mesh.polygons.foreach_set("material_index",self.ids)
        uv=mesh.uv_layers.new(name="Elevation")
        from array import array
        uv.data.foreach_set("uv",array("f",(v for p in self.uv for v in p)))
        mesh.update()
        assert not mesh.validate(), "Degenerate Q22 detail"
        obj=bpy.data.objects.new(KEY,mesh)
        self.col.objects.link(obj)
        obj["evidence"]="2022 Warsaw z21 photo quadrilaterals, 2025 LiDAR podium plane, retained surveyed wall runs and mast."
        obj["inferred"]="Office depth, occupation, blinds and lights, glazing, framing phase, roof modules, crown trim and lettering."
        return obj


class Wall:
    def __init__(self,s,a,b):
        self.s=s
        self.a=a
        self.axis=(b-a).normalized()
        self.normal=self.axis.cross(Z)
        self.w=(a-b).length
        self.cols=round(self.w/1.35)

    def p(self,x,z,d):
        return self.a+self.axis*x+self.normal*d+Z*z

    def panel(self,key,x0,x1,z0,z1,d,tilt=0):
        self.s.quad(key,self.p(x0,z0,d),self.p(x1,z0,d+tilt),
                    self.p(x1,z1,d+tilt),self.p(x0,z1,d))

    def bar(self,key,x0,x1,z0,z1,d,w,h=None):
        self.s.beam(key,self.p(x0,z0,d),self.p(x1,z1,d),w,h)

    def curtain(self,side,lo,hi):
        r=self.s.rng
        w=self.w
        self.panel(side,0,w,lo,hi,.014)
        bay=w/self.cols
        for i in range(self.cols+1):
            x=i*bay
            # Recessed box mullion, slim exterior snap cap and shadow joint.
            self.bar("shadow",x,x,lo,hi,.129,.114,.213)
            self.bar("rail" if i%4==0 else "fin",x,x,lo,hi,.246,.072,.054)
        for z in [lo,hi]:
            self.bar("rail",0,w,z,z,.14,.27,.12)
        z=lo
        while z<hi-.05:
            end=min(hi,z+3.6)
            if hi-end<.6:
                end=hi
            glass=r.choice([0,1,1,1,2,2,2,3])
            self.panel("spandrel",0,w,z,z+.66,.095)
            self.bar("shadow",0,w,z+.65,z+.65,.14,.21,.115)
            self.bar("rail",0,w,z+.69,z+.69,.247,.07,.049)
            self.bar("ceiling",0,w,end-.17,end-.17,.107,.166,.18)
            self.bar("fin",0,w,end-.04,end-.04,.25,.07,.065)
            shade=0
            kind="cool"
            for i in range(self.cols):
                x=i*bay+.045
                y=(i+1)*bay-.045
                if i%4==0 or r.random()<.14:
                    shade=r.choice([0,0,0,0,0,0,.53,.9,1.3,1.92])
                    kind=r.choice(["blind","cool","cool"])
                if shade:
                    self.panel(kind,x,y,max(z+.74,end-.23-shade*r.uniform(.82,1.1)),end-.2,.064)
                if r.random()<.067:
                    self.panel("light",x+.12,y-.18,end-.36,end-.29,.075)
                if r.random()<.17:
                    self.panel("shadow",x+.16,y-.37,z+.75,z+1.23,.059)
                # Individual almost-flat lites, small installation deviations
                # break up reflected roof lines at the silicone joints.
                g=max(0,min(3,glass+r.choice([-1,0,0,0,0,0,0,1])))
                self.panel(g,x-.009,y+.009,z+.012,end-.065,.218,r.uniform(-.009,.009))
                self.s.count+=1
            z=end

    def crown(self,top0,top1,label=None):
        w=self.w
        # A local return clears the surveyed step at (-31.28, 303.34).
        depth=.418 if self.a==G else .17
        a=self.p(0,146.67,depth)
        b=self.p(w,146.67,depth)
        c=self.p(w,top1,depth)
        d=self.p(0,top0,depth)
        n=self.normal
        if self.a==G:
            for x,y in ((a,d),(b,c)):
                self.s.quad("silver",x,y,y-n*.434,x-n*.434)
            self.s.quad("fin",a,b,b-n*.42,a-n*.42)
        self.s.quad("fin" if label else "silver",a,b,c,d)
        for i in range(self.cols+1):
            t=i/self.cols
            self.s.beam("shadow" if label else "rail",a.lerp(b,t),d.lerp(c,t),.067)
        for x,y in ((a,b),(d,c)):
            self.s.beam("silver",x,y,.29,.16)
        # Seal the top back to the existing stepped survey crown.
        self.s.quad("roof",d,c,c-n*1.12,d-n*1.12)
        if label:
            self.letters(label,(top0+top1)*.5)

    def letters(self,label,top):
        curve=bpy.data.curves.new(KEY+" fascia","FONT")
        curve.body=label
        curve.align_x="CENTER"
        curve.align_y="CENTER"
        curve.extrude=.049
        curve.bevel_depth=.006
        f=Path("C:/Windows/Fonts/arialbd.ttf" if label=="Deloitte" else "C:/Windows/Fonts/arial.ttf")
        if f.exists():
            curve.font=bpy.data.fonts.load(str(f),check_existing=True)
            if not curve.font.packed_file:
                curve.font.pack()
        ob=bpy.data.objects.new(KEY+" | "+label,curve)
        self.s.col.objects.link(ob)
        curve.materials.append(self.s.mats["letter"])
        bpy.context.view_layer.update()
        width=min(self.w*.66,17.4 if label=="Deloitte" else 8.6)
        curve.size=width/ob.dimensions.x
        matrix=Matrix((self.axis,Z,self.normal)).transposed().to_4x4()
        matrix.translation=self.p(self.w*.5,146.7+(top-146.7)*.47,.365)
        ob.matrix_world=matrix
        if label=="Deloitte":
            x=(self.w+width)*.5+.49
            z=matrix.translation.z-1
            for i in range(16):
                a,b=(math.tau*j/16 for j in (i,i+1))
                self.s.quad("green",*(self.p(x+r*math.cos(t),z+r*math.sin(t),.51)
                            for r,t in ((.01,a),(.41,a),(.41,b),(.01,b))))


def podium(s,scene,fit):
    a,b,c=fit["plane"]
    def z(p):
        return a*p.x+b*p.y+c

    # Collapse only the high parts of the old stair-step approximation
    # onto the laser plane. Preserve all original topology and plan extents.
    body=scene.objects["ONZ | survey envelopes"].data
    count=0
    for v in body.vertices:
        p=v.co
        if -18.2<p.x<21 and 227<p.y<274.4 and 49<p.z<67.31:
            if p.y>261.4 and p.x<(.407*(p.y-261.4)-4.5):
                continue
            if p.z>z(p):
                p.z=z(p)
                count+=1
            if 52<p.z and p.y<261.4:
                p.x=max(p.x,J.x+(p.y-J.y)*(I.x-J.x)/(I.y-J.y))
    body.update()
    scene["Q22 roof corrections"]=count
    scene["Q22 plane inliers"]=fit["points"]
    # South edge to the inset of the tower. The upper field is cut at
    # the south-east return, the final two bays continue to the parapet.
    def roof(u,v):
        q=I.lerp(Vector((-.28,261.34,0)),u/.75) if u<=.75 else Vector((-.28,261.34,0)).lerp(L,(u-.75)/.25)
        p=J.lerp(K,u).lerp(q,v)
        p.x+=.26*(2*u-1)
        return p+Z*(z(p)+.095)
    for i in range(24):
        l=i/24
        r=(i+1)/24
        s.quad("roof",roof(l,0),roof(r,0),roof(r,1),roof(l,1))
        s.beam("silver",roof(l,0)+Z*.07,roof(l,1)+Z*.07,.078,.09)
        for t in range(18):
            y=(t+.022)/18
            h=(t+.978)/18
            s.quad("cell" if (t+i)%7 else "cell2",
                   *(roof(u,v)+Z*.055 for u,v in ((l,y),(r,y),(r,h),(l,h))))
        for v in (0,1):
            s.beam("rail",roof(l,v),roof(r,v),.22,.19)
    for u in (0,1):
        for h in (.06,.62):
            s.beam("rail",roof(u,0)+Z*h,roof(u,1)+Z*h,.092)
        for i in range(21):
            p=roof(u,i/20)
            s.beam("rail",p,p+Z*.61,.064)
    # Flashings on the inclined sides of the dark glazed mechanical attic.
    for u in (0,1):
        x,y=roof(u,0),roof(u,1)
        for i in range(24):
            p=x.lerp(y,i/24)
            q=x.lerp(y,(i+1)/24)
            r=Vector((q.x,q.y,51.35))
            t=Vector((p.x,p.y,51.35))
            s.quad("spandrel",p,q,r,t)
            s.beam("fin",t,p,.094)
            s.quad(1,p+Vector((u*2-1,0,0))*.033,q+Vector((u*2-1,0,0))*.033,
                   r+Vector((u*2-1,0,0))*.033,t+Vector((u*2-1,0,0))*.033)
        for level in (54.9,58.5,62.1,65.7):
            if y.z>level:
                s.beam("rail",x.lerp(y,(level-x.z)/(y.z-x.z)),Vector((y.x,y.y,level)),.106)
    return 24*18


def crown_structure(s,scene):
    """Replace the inferred rectangular mast housing on the variant only."""
    import bmesh
    plant=scene.objects["Q22 | roof plant"]
    mesh=plant.data.copy()
    bm=bmesh.new()
    bm.from_mesh(mesh)
    centre=plant.matrix_world.inverted()@Vector((-11.5,293.4,0))
    # Keep the low service deck, fans and ducts. Only the tall case and
    # its attached trim stand in this rectangle.
    case=[v for v in bm.verts if v.co.z>154.50 and
          -1.42<v.co.x-centre.x<1.57 and -1.81<v.co.y-centre.y<2.23]
    assert case and max(v.co.z for v in case)>169
    bmesh.ops.delete(bm,geom=case,context='VERTS')
    bm.to_mesh(mesh)
    bm.free()
    plant.data=mesh
    assert max(v.co.z for v in mesh.vertices)<161
    # Hull of 345 survey hits at z 161..169, simplified at 0.54 m.
    legs=[Vector((x,y,154.45)) for x,y in
          ((-9.60,291.06),(-10.84,295.36),(-14.85,294.25))]
    for a,b in zip(legs,legs[1:]+legs[:1]):
        s.beam("silver",a,a+Z*15.25,.214)
        for i in range(5):
            u,v=a+Z*(i*2.99),b+Z*(i*2.99)
            s.beam("rail",u,v,.115)
            s.beam("silver",u,v+Z*2.99,.11)
            s.beam("silver",v,u+Z*2.99,.11)
        s.beam("rail",a+Z*14.95,b+Z*14.95,.22)
    # Angled metal sun screen above the north service court. The
    # spacing/section of the blades is estimated from the z21 E/W pair.
    a,b,c,d=(Vector(p) for p in [(-30.6,303.9,158.95),(-11.1,294.9,156.6),
                                (3.4,289.0,155.3),(-4.3,319.7,151.55)])
    for j in range(43):
        t=j/42
        x=a.lerp(b,2*t) if t<=.5 else b.lerp(c,2*t-1)
        y=a.lerp(d,2*t) if t<=.5 else d.lerp(c,2*t-1)
        if (x-y).length>.3:
            s.beam("rail",x,y,.17,.205)
    for x,y in ((a,b),(b,c),(b,d),(a,d),(c,d)):
        s.beam("silver",x,y,.25,.24)
    scene["Q22 truss"]="345 high returns, triangular hull. Bracing and sun screen details inferred."


def build(scene,folder,options):
    fit=json.loads((folder/"Q22_z21_registration.json").read_text())["roof"]
    collection=bpy.data.collections.new(KEY)
    scene.collection.children.link(collection)
    s=Assembly(finishes(folder),collection)
    # Retain the prior part instances in the new file, disabled only in
    # this variant. They are still available for the base batch checks.
    old=[o for o in scene.objects if
         (o.name.startswith("Q22 | ") and o.name.endswith(" | glazing"))
         or o.name.startswith("Q22 upper walls | wall ")]
    assert len(old)==6
    for ob in old:
        ob.hide_render=True
        ob.hide_set(True)
    for start,end,side,h1,h2,name in [
            (A,B,"west",158.35,155.0,"Deloitte"),
            (B,C,"south",155.0,155.0,None),
            (C,D,"east",155.0,155.0,"Deloitte"),
            (D,E,"return",155.0,151.0,"Q22"),
            (E,F,"return",151.0,151.0,None),
            (F,G,"north",151.0,159.1,"Q22"),
            (G,A,"west",159.1,158.35,None)]:
        wall=Wall(s,start,end)
        wall.curtain(side,67.4,146.6)
        wall.crown(h1,h2,name)
    for start,end,side,hi in [
            (A,H,"west",67.35),(H,I,"south",65.65),(I,J,"west",51.4),
            (J,K,"south",51.4),(K,L,"east",51.4),(L,M,"return",51.4),
            (D,E,"return",67.35),(E,F,"east",67.35),(F,G,"north",67.35),(G,A,"west",67.35)]:
        Wall(s,start,end).curtain(side,8.2,hi)
    for start,end in ((A,H),(H,I),(F,G),(G,A),(D,E)):
        w=Wall(s,start,end)
        w.bar("rail",0,w.w,67.26,67.26,.2,.39,.19)
    # Two-storey transparent base and entrance transoms.
    for start,end in [(Vector((-32.78,298.84,0)),J),(J,K),(K,L)]:
        wall=Wall(s,start,end)
        wall.curtain("south",.75,7.95)
        wall.bar("silver",0,wall.w,7.92,7.92,.34,.55,.18)
    modules=podium(s,scene,fit)
    crown_structure(s,scene)
    ob=s.finish()
    scene["Q22 panes"]=s.count
    scene["Q22 facade polygons"]=len(ob.data.polygons)
    scene["Q22 roof panels"]=modules
    if options["sun"]:
        september(scene)
    print("Details Q22",s.count,"lites,",modules,"roof modules,",
          scene["Q22 plane inliers"],"LiDAR inliers,",scene["Q22 roof corrections"],"slope vertices",flush=True)


def verify(scene):
    ob=scene.objects[KEY]
    assert not ob.hide_render and not ob.data.validate()
    assert len(ob.data.polygons)==scene["Q22 facade polygons"]
    assert scene["Q22 panes"]>3000 and scene["Q22 plane inliers"]>4500
    assert scene["Q22 roof panels"]==432 and scene["Q22 roof corrections"]>0
    assert sum(1 for image in bpy.data.images
               if image.name.startswith("Q22_z21_") and image.packed_file)==5
    assert not scene.objects["Q22 | mast"].hide_render and "Q22 truss" in scene
    assert not scene.objects["Q22 | roof plant"].data.validate()
    print("Verified packed Q22",scene["Q22 panes"],"lites, fitted roof and five z21 textures",flush=True)


def september(scene):
    """Clear afternoon study. Colour and direction are artistic choices."""
    from blender_common import mist_comp
    sun=scene.objects["Morning"]
    sun.rotation_euler=Vector((.73,.69,-.61)).to_track_quat("-Z","Y").to_euler()
    sun.data.energy=5.45
    sun.data.angle=.018
    sun.data.color=(1,.775,.553)
    tree=scene.world.node_tree
    bg=tree.nodes["Background"]
    bg.inputs["Strength"].default_value=.68
    ramp=next(n for n in tree.nodes if n.type=="VALTORGB").color_ramp
    ramp.elements[0].color=(.91,.944,1.,1)
    ramp.elements[1].color=(.135,.3,.655,1)
    ramp.elements.new(.29).color=(.485,.655,.915,1)
    # World texture coordinates use the incoming direction, sky is negative Z.
    negate=tree.nodes.new("ShaderNodeMath")
    negate.operation="MULTIPLY"
    negate.inputs[1].default_value=-1
    tree.links.new(tree.nodes["Separate XYZ"].outputs["Z"],negate.inputs[0])
    tree.links.new(negate.outputs[0],tree.nodes["Color Ramp"].inputs[0])
    scene.view_settings.exposure=-.12
    scene.cycles.filter_width=1.19
    mist_comp(scene,scene.world,start=340,depth=2350,strength=.175,col=(.30,.433,.633,1))
    assert scene.compositing_node_group and any(n.type=="GROUP_OUTPUT" and n.inputs[0].is_linked
                                      for n in scene.compositing_node_group.nodes)
    scene["Atmosphere"]="September afternoon study, warm SW sun, cool sky, depth-based aerial perspective."
