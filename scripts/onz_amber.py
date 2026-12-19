"""Optional afternoon still. All additional openings and equipment are inferred."""
import json
import math
from pathlib import Path

def prepare():
    import onz_context_data as context
    d=Path(__file__).resolve().parents[1]/"output/diagnostics"
    m=json.loads((d/"Warsaw_visible_manifest.json").read_text())
    profiles={
        96110:[3.02,2.56,2.09,3],
        127704:[2.78,1.59,1.52,2],136745:[2.90,2.45,1.25,3],
        73828:[2.48,1.27,1.85,2],126567:[2.48,1.27,1.85,2],
        20944:[2.91,1.68,1.78,2],140920:[3.10,1.48,1.61,2],
        99189:[2.86,1.52,1.93,2]}
    db=context.ogr.Open(str(next(context.DB.glob("*__OT_BUBD_A.gpkg"))))
    layer=db.GetLayer()
    for fid,n,parts,*_ in m["buildings"]:
        if fid not in profiles:
            continue
        ring=parts[0][0]
        assert fid not in m["reviewed_block_ids"]
        m["reviewed_block_ids"].append(fid)
        m["inferred_apartments"][str(fid)]=profiles[fid]
        blocked=[]
        for j,(a,b) in enumerate(zip(ring,ring[1:]+ring[:1])):
            if math.dist(a,b)<5:
                continue
            segment=context.ogr.Geometry(context.ogr.wkbLineString)
            for f in (.015,.985):
                segment.AddPoint_2D(*(o+x*(1-f)+y*f for o,x,y in zip(m["origin"],a,b)))
            layer.SetSpatialFilter(segment.Buffer(.22))
            if any(other.GetFID()!=fid and other["KATEGORIAISTNIENIA"]!="zniszczony" for other in layer):
                blocked.append(j)
        m["shared_edges"][str(fid)]=blocked
    assert set(profiles)<=set(m["reviewed_block_ids"])
    m["amber"]=True
    m["views"]["centre"]=None
    m["source_note"]+=" Warsaw_amber_refs.jpg informs typology only. Bay sizes, railings and colours estimated."
    with (d/"Warsaw_amber3_manifest.json").open("x") as out:
        json.dump(m,out,separators=(",",":"))
    print(len(m["reviewed_block_ids"]),"blocks",sum(len(m["shared_edges"][str(k)]) for k in profiles),"additional edges excluded")

def detail_class(parent):
    class Afternoon(parent):
        screens=0
        def wall(self,fid,x,y,xx,yy,base,top,rows,pitch,apartment=None):
            ok=super().wall(fid,x,y,xx,yy,base,top,rows,pitch,apartment)
            length=math.hypot(xx-x,yy-y)
            if not ok or fid!=96110 or length<24:
                return ok
            u,v=(xx-x)/length,(yy-y)/length
            if v>=0:
                return ok
            def at(s,d,z):
                return x+u*s+v*d,y+v*s-u*d,z
            for row in range(1,rows):
                self.screens+=1
                z=base+row*pitch
                a,b=.32,length-.32
                self.panel([at(a,0,z),at(a,1,z),at(b,1,z),at(b,0,z)],4)
                for lo,hi,slot in [(-.16,0,4),(0,.88,2),(.88,.96,5)]:
                    self.panel([at(a,1,z+lo),at(b,1,z+lo),at(b,1,z+hi),at(a,1,z+hi)],slot)
            return ok
    return Afternoon

def towers(scene):
    import bpy
    from mathutils import Vector
    from onz_blocks import finish
    survey=scene.objects["ONZ | survey envelopes"].data
    for label,ids,pitch,bay,origin in [
        ("Cosmopolitan",range(3980,3986),3.35,1.52,18.75),
        ("Zlota 44",[906,7949,8175,8171,8173,8174,8525,8569,8571,8573,8641,8642,8644,8646,8650,8723,8725,8727,8729,8730,8735,8739,8742,8766,8779,8790],3.48,1.28,1.25)]:
        pale=label=="Zlota 44"
        verts,faces,slots=[],[],[]
        for idx in ids:
            p=survey.polygons[idx]
            a,b,c,e=[survey.vertices[i].co.copy() for i in p.vertices]
            assert abs(a.z-b.z)<.001 and c.z>a.z and (c.xy-b.xy).length<.001
            u=(b-a).normalized()
            n=Vector((-u.y,u.x,0))
            centre=Vector((287,-201,0) if pale else (229,273,0))
            assert n.dot(p.center-centre)>0,idx
            length=(b-a).length
            low=max(12,a.z)
            high=c.z
            def panel(x0,x1,z0,z1,offset,slot):
                if x0>=x1 or z0>=z1:
                    return
                first=len(verts)
                for x,z in [(x0,z0),(x0,z1),(x1,z1),(x1,z0)]:
                    v=a+x*u+offset*n
                    verts.append((v.x,v.y,z))
                faces.append(tuple(range(first,first+4)))
                slots.append(slot)
            # Use a common datum across successive LiDAR slices.
            for j in range(math.floor((low-origin)/pitch),math.ceil((high-origin)/pitch)+1):
                z=origin+j*pitch
                panel(0,length,max(low,z-.07),min(high,z+.07),.054,0)
                if pale:
                    panel(0,length,max(low,z+.80),min(high,z+.87),.052,0)
            count=round(length/bay)
            for i in range(1,count):
                x=i*length/count
                width=.065 if pale else .105
                panel(x-width/2,x+width/2,low,high,.067,0)
                if pale and i%13 in (2,6,9,11):
                    for j in range(0,55,4):
                        z=origin+j*pitch
                        w=(.31,.61,1.03,.79)[(i+j//4)%4]
                        panel(x-w/2,x+w/2,max(low,z),min(high,z+4*pitch),.078,1)
                elif not pale and i%5==0:
                    panel(x-.13,x+.13,low,high,.09,1)
        mesh=bpy.data.meshes.new(label+" | metalwork")
        mesh.from_pydata(verts,[],faces)
        mesh.materials.append(finish(label+" mullions",(.37,.48,.55) if pale else (.046,.06,.073),.32))
        mesh.materials.append(finish(label+" fins",(.65,.75,.81) if pale else (.32,.35,.37),.29))
        mesh.polygons.foreach_set("material_index",slots)
        mesh.update()
        obj=bpy.data.objects.new(label+" | inferred facade",mesh)
        scene.collection.objects.link(obj)
        obj["reference"]="Warsaw_amber_towers.jpg"
        obj["survey faces"]=list(ids)
        obj["panel count"]=len(faces)
        print("Details",label,len(faces),"metal strips",flush=True)

def light(scene):
    import bpy
    from mathutils import Vector
    towers(scene)
    sun=scene.objects["Morning"]
    sun.rotation_euler=Vector((.93,.19,-.68)).to_track_quat("-Z","Y").to_euler()
    sun.data.energy=4.2
    sun.data.color=(1,.81,.62)
    sun.data.angle=.035
    scene.world=bpy.data.worlds.new("Afternoon skylight")
    scene.world.use_nodes=True
    sky=scene.world.node_tree
    bg=sky.nodes.get("Background")
    bg.inputs["Strength"].default_value=.76
    direction=sky.nodes.new("ShaderNodeTexCoord")
    elevation=sky.nodes.new("ShaderNodeSeparateXYZ")
    sky.links.new(direction.outputs["Normal"],elevation.inputs[0])
    horizon=sky.nodes.new("ShaderNodeValToRGB")
    horizon.color_ramp.elements[0].color=(.82,.91,1,1)
    horizon.color_ramp.elements[1].color=(.23,.43,.78,1)
    sky.links.new(elevation.outputs["Z"],horizon.inputs[0])
    sky.links.new(horizon.outputs[0],bg.inputs["Color"])
    scene.view_settings.exposure=-.08
    scene["Afternoon details"]="Inferred windows, balcony screens and roof equipment. See Warsaw_amber3_manifest.json"
    for mat in bpy.data.materials:
        if not mat.name.startswith("Context | Inferred facade"):
            continue
        t=mat.node_tree
        def node(kind):
            return t.nodes.new("ShaderNode"+kind)
        uv=next(n for n in t.nodes if n.type=="UVMAP")
        mix=next(n for n in t.nodes if n.type=="MIX_RGB")
        grid=node("VectorMath")
        grid.operation="FLOOR"
        t.links.new(uv.outputs[0],grid.inputs[0])
        noise=node("TexWhiteNoise")
        noise.noise_dimensions="4D"
        t.links.new(grid.outputs[0],noise.inputs["Vector"])
        noise.inputs["W"].default_value=float(mat.name.split()[-1])
        ramp=node("ValToRGB")
        stops=ramp.color_ramp.elements
        stops[0].color=(.029,.046,.066,1)
        stops[1].color=(.32,.32,.29,1)
        stops.new(.81).color=(.104,.153,.187,1)
        t.links.new(noise.outputs[0],ramp.inputs[0])
        t.links.new(ramp.outputs[0],mix.inputs[2])
        rough=node("MapRange")
        rough.inputs[3].default_value=.79
        rough.inputs[4].default_value=.29
        t.links.new(mix.inputs[0].links[0].from_socket,rough.inputs[0])
        t.links.new(rough.outputs[0],t.nodes["Principled BSDF"].inputs["Roughness"])

if __name__=="__main__":
    prepare()
