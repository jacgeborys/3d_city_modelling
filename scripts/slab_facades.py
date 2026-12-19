"""Repeated recessed glazing on reviewed parts of a combined survey mesh."""
import json
import random
import bpy
from mathutils import Vector
from facade_instances import Wall, palette_group


def distance_switch(group, metres):
    # Object origin is the wall centre. Select on points before instancing.
    # tier = 0 always, 1 near, -1 distant.
    def node(kind,y,x):
        n = group.nodes.new(kind)
        n.location = (x,y)
        return n
    link = group.links.new
    parts = next(n for n in group.nodes if n.type=="INSTANCE_ON_POINTS")
    camera = node("GeometryNodeInputActiveCamera",670,-1290)
    info = node("GeometryNodeObjectInfo",670,-1090)
    info.transform_space = "RELATIVE"
    link(camera.outputs[0],info.inputs["Object"])
    length = node("ShaderNodeVectorMath",670,-880)
    length.operation = "LENGTH"
    link(info.outputs["Location"],length.inputs[0])
    near = node("ShaderNodeMath",670,-680)
    near.operation = "LESS_THAN"
    near.inputs[1].default_value = metres
    link(length.outputs["Value"],near.inputs[0])
    tier = node("GeometryNodeInputNamedAttribute",430,-680)
    tier.data_type = "INT"
    tier.inputs["Name"].default_value = "tier"
    # Compare tier with the excluded sign (+1 far / -1 near).
    excluded = node("ShaderNodeMath",690,-490)
    excluded.operation = "MULTIPLY_ADD"
    excluded.inputs[1].default_value = -2
    excluded.inputs[2].default_value = 1
    link(near.outputs[0],excluded.inputs[0])
    select = node("FunctionNodeCompare",660,-270)
    select.data_type = "FLOAT"
    select.operation = "NOT_EQUAL"
    select.inputs["Epsilon"].default_value = .1
    link(excluded.outputs[0],select.inputs[0])
    link(tier.outputs["Attribute"],select.inputs[1])
    link(select.outputs[0],parts.inputs["Selection"])


def backing(scene,f,a,b,rows):
    # The source mesh has separate vertices on each slice. Keep the surveyed
    # baseline and tuck only protruding upper ledge vertices behind the glass.
    ob = scene.objects["ONZ | survey envelopes"]
    assert ob.matrix_world.is_identity
    mesh = ob.data
    u = (b-a).normalized()
    normal = Vector((u.y,-u.x,0))
    paired = "quads" in f
    quads = f["quads"] if paired else [(a.xy,b.xy,f["lower"],f["upper"])]
    for left,right,lo,hi in quads:
        expected = [Vector((*v,h)) for v in (left,right) for h in (lo,hi)]
        if not any(len(p.vertices)==4 and
                   all(any((mesh.vertices[i].co-v).length<.001 for i in p.vertices) for v in expected)
                   for p in mesh.polygons):
            raise ValueError("No matching survey quad")
    # Paired fronts are two coarse triangles in plan. Flatten their bulge
    # to the measured chord in this derived mesh, including coincident caps.
    # Include the foot of a quad spanning ground and the first balcony.
    lower = -float("inf") if paired else f["upper"]
    limit = 2.1 if paired else 1.2
    margin = .75 if paired else .001  # lower corners can overhang the upper slice
    if "piers" in f or "panel" in f:
        # A low step can run beyond the last bay on a split side. Include
        # its outer endpoint so the interpolated wall stays behind the panes.
        limit,margin = 2.45,1.15
    if "panel" in f:
        # SW 1's lowest survey slice extends 3.5 m past the north end.
        margin = 3.65
    upper = f["first"]-.89+rows*f["pitch"]
    changed = []
    for v in mesh.vertices:
        if not lower-.001<=v.co.z<=upper+1.5:
            continue
        delta = v.co-a
        d = delta.dot(normal)
        if -margin<=delta.dot(u)<=(b-a).length+margin and .015<d<limit:
            changed.append((v.index,d))
    for i,d in changed:
        mesh.vertices[i].co -= normal*(d-.015)
    mesh.update()
    return dict(count=len(changed),max_shift=max((d-.015 for i,d in changed),default=0))


def balcony_rows(wall,part,rng,review,f):
    a,b = f["opening"]
    mid = (a+b)/2
    lo,hi = wall.lo,wall.hi
    part(6,0,wall.width,lo,hi,-.18,.024)
    for l,r in [(0,a),(b,wall.width)]:
        part(3,l,r,lo,hi,-.12,.29)
        part(3,l,r,hi-.18,hi,.29,.39)
    for x in (a,mid,b):
        part(3,x-.085,x+.085,lo,hi,.026,.79)
    for row in range(review["rows"]):
        z = lo+row*f["pitch"]
        top = z+f["pitch"]
        part(3,a,b,z,z+.16,.025,.92)
        part(3,a,b,top-.10,top,.025,.92)
        for l,r in ((a+.085,mid-.085),(mid+.085,b-.085)):
            # Low opaque balcony fascia, raised rail, recessed glazing.
            part(3,l,r,z+.16,z+.95,.735,.875)
            part(5,l,r,z+1.065,z+1.115,.76,.91)
            part(4,l,r,z+.95,z+.985,.72,.89,1)
            shade = rng.choice([0,0,1,2])
            bottom,head = z+.16,top-.10
            part(shade,l,r,bottom,head,.03,.075,-1)
            for col in range(3):
                x = l+col*(r-l)/3
                y = l+(col+1)*(r-l)/3
                part(5,x,x+.065,bottom,head,.026,.17,1)
                part(shade if rng.random()<.75 else 0,x+.065,y-.025,bottom,head,.03,.075,1)
                part(5,x+.01,x+.055,z+.985,z+1.065,.81,.86,1)
            part(5,r-.025,r,bottom,head,.026,.17,1)
            part(5,l,r,head-.07,head,.076,.17,1)


def staggered_rows(wall,part,rng,review,f):
    """Alternating concrete piers, recessed ribbons and inset opening lights."""
    lo,hi = wall.lo,wall.hi
    part(6,0,wall.width,lo,hi,-.42,.022)
    for left,right in ((0,.32),(wall.width-.32,wall.width)):
        part(3,left,right,lo,hi,-.55,.29)
    for row in range(review["rows"]):
        z = lo+row*f["pitch"]
        top = z+f["pitch"]
        part(3,.32,wall.width-.32,z,z+.16,-.02,.315)
        part(3,.32,wall.width-.32,top-.12,top,.025,.29)
        for col in range(review["bays"]):
            left = .32+col*f["bay"]
            right = left+f["bay"]
            axis = left+f["piers"][row%2]["centre"]
            part(3,axis-.36,axis+.36,z+.16,top-.12,.023,.34)
            for a,b in ((left,axis-.36),(axis+.36,right)):
                # The narrow light and wider window alternate across each pier.
                base = z+(.66 if b-a<2 else .91)
                head = top-.17
                part(4,a,b,z+.16,base,.024,.18)
                part(3,a,b,base-.085,base,.18,.27,1)
                part(5,a,b,head,top-.12,.024,.14,1)
                tone = rng.choice([0,0,0,1,2])
                part(tone,a,b,base,head,.03,.075,-1)
                n = max(1,round((b-a)/1.16))
                for j in range(n):
                    x = a+j*(b-a)/n
                    y = a+(j+1)*(b-a)/n
                    part(5,x,x+.055,base,head,.024,.146,1)
                    part(tone if rng.random()<.78 else 2,x+.055,y-.018,base,head,.03,.075,1)
                part(5,b-.018,b,base,head,.026,.148,1)


def balcony_gap(part, left, right, z, top, row):
    """Split the pier between triple windows around a recessed balcony."""
    centre = (left+right)/2 + (.31 if row%2 else -.31)
    a,b = centre-.94,centre+.94
    part(3,left,a,z,top,.023,.24)
    part(3,b,right,z,top,.023,.24)
    part(4,a,b,z,z+.14,.023,.93)
    part(4,a,b,z+.14,z+1.06,.79,.93)
    part(5,a,b,z+1.06,z+1.12,.765,.95)
    for x in (a,b-.085):
        part(4,x,x+.085,z+.14,z+1.06,.23,.79)
    # A shaded door behind the parapet retains depth at oblique angles.
    part(5,a+.16,b-.16,z+.2,top-.24,.024,.046,1)
    part(6,a+.22,b-.22,z+.28,top-.32,.046,.066,1)
    part(5,centre-.03,centre+.03,z+.28,top-.32,.066,.094,1)


def fixed_panels(wall, part, rng, f):
    """Keep opening dimensions fixed at both viewing distances."""
    panel = f["panel"]
    part(6, 0, wall.width, wall.lo, wall.hi, -.42, .022)
    for row in range(panel["rows"]):
        z = wall.lo + row*f["pitch"]
        top = z + f["pitch"]
        course = panel["courses"][row % len(panel["courses"])]
        measured = "z21" in panel
        if not measured:
            part(3, 0, wall.width, z, z+.13, .023, .26)
        base = z if measured else z+.13
        edge = 0
        for col in range(panel["bays"]):
            axis = f["margin"] + col*panel["bay"]
            for name, offset in course:
                opening = panel["openings"][name]
                left = axis + offset
                right = left + opening["width"]
                sill = z + opening["sill"]
                head = sill + opening["height"]
                if measured and col:
                    balcony_gap(part,edge,left,z,top,row)
                else:
                    part(3, edge, left, base, top, .023, .29)
                part(4, left, right, base, sill, .023, .145)
                if measured:
                    part(5,left,right,sill,sill+.06,.024,.14,1)
                    part(5,left,right,head-.06,head,.024,.14,1)
                part(3, left, right, head, top, .023, .21)
                part(3, left, right, sill-.085, sill, .145, .33, 1)
                tone = rng.choice([0,0,0,1,2])
                part(tone, left, right, sill, head, .03, .075, -1)
                x = left
                for width in opening["lights"]:
                    part(5, x, x+.045, sill, head, .024, .142, 1)
                    trim = .06 if measured else 0
                    part(tone, x+.045, x+width-.018, sill+trim, head-trim, .03, .075, 1)
                    x += width
                part(5, right-.018, right, sill, head, .024, .142, 1)
                edge = right
        part(3, edge, wall.width, base, top, .023, .29)


def model(collection,group,key,review,f):
    lo = f["first"]-.89
    h = f["pitch"]
    hi = lo+review["rows"]*h
    paired = "opening" in f
    side = "east" if "piers" in f else "south" if paired else "west"
    wall = Wall(review["name"]+" | "+side,review["start"],review["end"],lo,hi)
    rng = random.Random(key)
    tiers = []
    def part(slot,x0,x1,z0,z1,back,front,tier=0):
        wall.box(slot,x0,x1,z0,z1,back,front)
        tiers.append(tier)
    if "panel" in f:
        fixed_panels(wall,part,rng,f)
    elif "piers" in f:
        staggered_rows(wall,part,rng,review,f)
    elif paired:
        balcony_rows(wall,part,rng,review,f)
    else:
        slab_rows(wall,part,rng,review,f,lo,hi,h)
    return link_rows(wall,collection,group,tiers,lo,hi,review)


def slab_rows(wall,part,rng,review,f,lo,hi,h):
    # Opaque backing and the observed break between the two wings.
    part(6,0,wall.width,lo,hi,-.04,.024)
    left,right = f["wings"][0]["end"],f["wings"][1]["start"]
    for l,r in [(0,f["wings"][0]["start"]),(f["wings"][1]["end"],wall.width)]:
        if r-l>.001:
            part(3,l,r,lo,hi,.025,.32)
    middle = (left+right)/2
    part(3,left,middle,lo,hi,.025,.17)
    part(5,middle,right,lo,hi,.025,.11)
    for wing in f["wings"]:
        a,b,count = wing["start"],wing["end"],wing["bays"]
        width = (b-a)/count
        for i in range(count+1):
            x = a+i*width
            part(3,max(a,x-.14),min(b,x+.14),lo,hi,.025,.34)
        for row in range(review["rows"]):
            z = lo+row*h
            part(3,a,b,z,z+.18,.026,.32)
            part(3,a,b,z+h-.21,z+h,.026,.32)
            for col in range(count):
                x = a+width*col
                l,r = x+.14,x+width-.14
                p,q = x+.18*width,x+.82*width
                bottom,top = z+.18,z+h-.21
                # Shallow spandrel wings and the projecting central parapet.
                part(4,p,q,bottom,z+1.01,.30,.56)
                part(3,l,p,bottom,z+.86,.19,.30)
                part(3,q,r,bottom,z+.86,.19,.30)
                part(5,p,q,z+1.01,z+1.06,.29,.58,1)
                shade = rng.choice([0,0,0,1,2])
                part(shade,l,r,bottom,top,.03,.075,-1)
                cuts = [l,p,(p+q)/2,q,r]
                if width>7:
                    cuts = [l,p,p+(q-p)/3,q-(q-p)/3,q,r]
                for edge in cuts:
                    part(5,max(l,edge-.043),min(r,edge+.043),bottom,top,.028,.18,1)
                for x0,x1 in zip(cuts,cuts[1:]):
                    sill = z+.86 if x0==l or x1==r else bottom
                    part(0 if rng.random()<.32 else shade,x0+.043,x1-.043,sill,top,.03,.075,1)
                part(5,l,r,top-.055,top,.076,.166,1)


def link_rows(wall,collection,group,tiers,lo,hi,review):
    obj = wall.link(collection,group)
    obj.data.attributes.new("tier","INT","POINT").data.foreach_set("value",tiers)
    centre = Vector((wall.width/2,0,(lo+hi)/2))
    for v in obj.data.vertices:
        v.co -= centre
    obj.location += obj.rotation_euler.to_matrix()@centre
    obj.data.update()
    stats = dict(object=obj.name,rows=review["rows"],bounds=[lo,hi])
    for label,sign in [("near",1),("far",-1)]:
        slots = [slot for slot,t in zip(wall.slots,tiers) if t!=-sign]
        stats[label] = dict(parts=len(slots),panes=sum(s<3 for s in slots))
    obj["panes"] = stats["near"]["panes"]
    return obj,stats


def build(scene,tag,spec,out,finish):
    fit = json.loads((out/"diagnostics"/spec["fit"]).read_text())
    assert all(fit["source"].get(k)==spec.get(k) for k in ("walls","cloud","origin","bounds","review","template","pattern","family"))
    assert set(fit["faces"])==set(spec["review"])
    collection = bpy.data.collections.new(tag)
    scene.collection.children.link(collection)
    if "reuse" in spec:
        group = scene.objects[spec["reuse"]].modifiers[0].node_group
        threshold = next(n for n in group.nodes if n.type=="MATH" and n.operation=="LESS_THAN")
        assert threshold.inputs[1].default_value==spec["detail_m"] and len(group["finishes"])==7
    else:
        materials = [finish("blue grey",(.076,.124,.158),.15,.42,.24),
                 finish("sky",(.13,.19,.23),.17,.41,.19),
                 finish("shade",(.041,.062,.083),.19,.44,.28),
                 finish("concrete",(.52,.52,.49),.69,.025),
                 finish("parapet",(.30,.365,.41),.54,.08),
                 finish("frame",(.25,.28,.29),.42,.37),
                 finish("recess",(.019,.024,.027),.61,.01)]
        if "z21" in spec.get("template",{}):
            materials[3:6] = [finish("Warm plaster",(.57,.53,.45),.74,.01),
                              finish("Ochre precast",(.46,.345,.207),.72,.02),
                              finish("Pale joinery",(.67,.66,.59),.42,.16)]
        group = palette_group(tag+" | slab parts",materials)
        distance_switch(group,spec["detail_m"])
    data = dict(manifest=spec,faces={},skipped=fit["skipped"],preserve=spec["preserve"])
    for key,f in fit["faces"].items():
        review = spec["review"][key]
        if "panel" in f:
            review = dict(review, start=f["start"], end=f["end"], rows=f["panel"]["rows"])
        if spec.get("pattern")=="staggered":
            review = dict(review,start=f["start"],end=f["end"])
        a,b = (Vector((*review[k],0)) for k in ("start","end"))
        adjustments = backing(scene,f,a,b,review["rows"])
        ob,stats = model(collection,group,key,review,f)
        ob["source"] = spec["evidence"]+" "+str(review["photo"])
        ob["estimates"] = spec["estimates"]
        data["faces"][key] = dict(stats,fit=f,adjustments=adjustments)
    assert data["faces"]
    print("Batch skipped",data["skipped"],flush=True)
    return data


def verify(scene,data):
    for name,panes in data["preserve"].items():
        assert scene.objects[name]["panes"]==panes
    faces = data["faces"]
    group = scene.objects[next(iter(faces.values()))["object"]].modifiers[0].node_group
    dst = next(n for n in group.nodes if n.type=="GROUP_OUTPUT")
    src = dst.inputs[0].links[0].from_socket
    assert src.node.type=="INSTANCE_ON_POINTS"
    original = scene.camera
    camera = bpy.data.objects.new("Check distance",original.data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    realize = group.nodes.new("GeometryNodeRealizeInstances")
    group.links.new(src,realize.inputs[0])
    group.links.new(realize.outputs[0],dst.inputs[0])
    try:
        for key,f in faces.items():
            ob = scene.objects[f["object"]]
            assert ob.modifiers[0].node_group==group and not ob.data.polygons
            normal = ob.rotation_euler.to_matrix()@Vector((0,-1,0))
            for tier,sign in [("near",1),("far",-1)]:
                camera.location = ob.location+normal*(data["manifest"]["detail_m"]-sign*2)
                deps = bpy.context.evaluated_depsgraph_get()
                deps.update()
                mesh = ob.evaluated_get(deps).data
                assert len(mesh.polygons)==f[tier]["parts"]*6,(key,tier,len(mesh.polygons),f[tier])
                count = 0
                for i,v in enumerate(ob.data.vertices):
                    if ob.data.attributes["tier"].data[i].value==-sign:
                        continue
                    slot = ob.data.attributes["finish"].data[i].value
                    if slot>=3:
                        continue
                    face = ob.matrix_world@v.co+normal*.0225
                    ok,pos,_,idx,owner,_ = scene.ray_cast(deps,face+normal*.6,-normal,distance=.65)
                    assert ok and owner.name==ob.name and (pos-face).length<.001,(key,tier,i,face,pos,owner)
                    assert mesh.materials[mesh.polygons[idx].material_index].name==group["finishes"][slot]
                    count+=1
                assert count==f[tier]["panes"]
                print("Batch checked",key,tier,count,"glass rays",f[tier]["parts"],"parts",flush=True)
    finally:
        group.nodes.remove(realize)
        group.links.new(src,dst.inputs[0])
        scene.camera = original
        bpy.data.objects.remove(camera,do_unlink=True)
