"""Per-plane UV registration for ONZ. Inputs are unmodified Warsaw 2022 crops."""
from pathlib import Path
import os
import bpy, bmesh
import numpy as np

FOLDER=Path(__file__).resolve().parents[1]/"output/diagnostics"


def glass(name,direction=None):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    nt=mat.node_tree
    bs=nt.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value=(.042,.075,.088,1)
    bs.inputs["Roughness"].default_value=.31
    bs.inputs["Specular IOR Level"].default_value=.28
    if direction:
        image=bpy.data.images.load(str(FOLDER/("Rondo1_"+direction+".png")))
        if os.getenv("ONZ_SAVE")=="1":
            image.pack()
        tex=nt.nodes.new("ShaderNodeTexImage")
        tex.image=image
        tex.extension="CLIP"
        # A gentle shadow lift for the shaded glass in the obliques.
        gamma=nt.nodes.new("ShaderNodeGamma")
        gamma.inputs[1].default_value=.71 if direction=="E" else .81
        nt.links.new(tex.outputs[0],gamma.inputs[0])
        nt.links.new(gamma.outputs[0],bs.inputs["Base Color"])
    return mat


def panel_map(fit):
    """Bounds in (tower-axis metres, local Z), followed by TL, TR, BR and BL
    on the quarter-size E/N images. Each patch samples only its own wall.
    """
    f,g,w,s,e=[fit[k] for k in ("front","glass","wing","south","wing_end")]
    a,b,c,d=fit["ends"]
    p,l,h,m,k,q,t=fit["roofs"]
    base,roof=fit["base"],fit["main_top"]
    return [
        # Constant U (west-facing) panels run north to south in the E export.
        (0,f,d,c,base,t,[(201,223),(224,217),(229,696),(203,702)]),
        (0,f,c,b,base,m,[(231,355),(251,350),(254,687),(232,694)]),
        (0,f,b,a,base,l,[(258,480),(278,474),(279,680),(257,686)]),
        (0,g,24,d,base,roof,[(109,181),(166,164),(181,612),(126,633)]),
        (0,g,-9,-16,115,roof,[(238,139),(258,133),(258,261),(239,267)]),
        (0,g,-16,s,h,roof,[(258,133),(316,117),(316,346),(258,363)]),
        (0,w,-23,e,p,h,[(287,403),(313,395),(313,541),(286,550)]),
        # South faces seen in the N export. Leave the occluded foot unprojected.
        (1,s,g,14.95,39,roof,[(211,311),(277,295),(285,635),(219,651)]),
        (1,e,w,g,43,h,[(191,536),(217,529),(220,641),(198,648)]),
        (1,c,f,w,m,t,[(102,205),(141,192),(146,300),(110,309)]),
        (1,b,f,w,l,m,[(121,363),(155,355),(159,441),(129,448)]),
        (1,a,f,w,p,l,[(140,529),(176,520),(184,608),(149,616)]),
        (1,c,w,g,k,q,[(151,234),(175,225),(199,305),(161,315)]),
        (1,b,w,g,h,k,[(164,363),(205,347),(211,442),(168,449)]),
    ]


def lift_edges(sc,fit):
    """Narrow corner strips visible on the three fronts. Sections estimated."""
    axes=np.array(fit["axes"])
    origin=np.array(fit["centre"])
    verts,faces=[],[]
    f=fit["front"]
    for i,peak in enumerate([fit["roofs"][j] for j in (1,3,6)]):
        lo=fit["base"] if i==0 else fit["roofs"][2*i-1]
        v=fit["ends"][i]
        for u in (f,fit["wing"]):
            start=len(verts)
            for z in [lo,peak]:
                for du,dv in [(-.115,-.105),(.115,-.105),(.115,.045),(-.115,.045)]:
                    verts.append((*((np.array([u+du,v+dv])@axes)+origin),z))
            for ring in [(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7),(3,2,1,0)]:
                faces.append(tuple(start+k for k in ring))
    data=bpy.data.meshes.new("Lift corner strips")
    data.from_pydata(verts,[],faces)
    metal=glass("Rondo 1 | anodized trim")
    bs=metal.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value=(.23,.26,.27,1)
    bs.inputs["Metallic"].default_value=.5
    data.materials.append(metal)
    obj=bpy.data.objects.new("Rondo 1 | corner strips",data)
    sc.collection.objects.link(obj)
    obj["source"]="Positions from fitted terraces, illustrative metal sections."


def roof_photo(ob,fit):
    """Replace displaced ground imagery on upper horizontal faces only."""
    data=ob.data
    mat=glass("Rondo 1 | upper deck")
    nt=mat.node_tree
    tex=nt.nodes.new("ShaderNodeTexImage")
    tex.image=bpy.data.images["Rondo1_E.png"]
    bs=nt.nodes["Principled BSDF"]
    bs.inputs["Roughness"].default_value=.79
    nt.links.new(tex.outputs["Color"],bs.inputs["Base Color"])
    data.materials.append(mat)
    uv=data.uv_layers.active.data
    axes=np.array(fit["axes"])
    count=0
    for poly in data.polygons:
        if poly.material_index!=1 or poly.center.z<fit["main_top"]-.01:
            continue
        u,v=(np.array(poly.center[:2])-fit["centre"])@axes.T
        if not (-28<u<18 and -40<v<41):
            continue
        if u<-10 or poly.center.z>160:
            # Narrow hardware and the lit lift canopy have no clean ortho.
            poly.material_index=0
            continue
        poly.material_index=len(data.materials)-1
        count+=1
        for i in poly.loop_indices:
            xy=data.vertices[data.loops[i].vertex_index].co[:2]
            u,v=(np.array(xy)-fit["centre"])@axes.T
            t=np.clip((38.65-v)/(38.65-fit["south"]),0,1)
            d=np.clip((u-fit["glass"])/(15-fit["glass"]),0,1)
            # Corners on the roof in the E oblique, in quarter-size pixels.
            x=(1-d)*(75+239*t)+d*(62+236*t)
            y=(1-d)*(167-61*t)+d*(115-65*t)
            uv[i].uv=(x/400,1-y/760)
    print("Rondo 1 oblique roof triangles",count)
    assert count>20


def finish(sc,fit,cams,view):
    axes=np.array(fit["axes"])
    centre=np.array(fit["centre"])
    ob=bpy.data.objects["ONZ | survey envelopes"]
    ob["roof_note"]="Inferred upper profiles retained from ONZ_v2_checks.json"
    # Extract the measured quads only. Leave caps, podium, plant and all
    # other buildings on the original mesh with their existing materials.
    bm=bmesh.new()
    bm.from_mesh(ob.data)
    walls=[]
    removed=[]
    for face in bm.faces:
        if len(face.verts)!=4:
            continue
        x,y,z=face.calc_center_median()
        u,v=(np.array([x,y])-centre)@axes.T
        if not (-28<u<18 and -38<v<40 and fit["base"]<z<fit["main_top"]):
            continue
        pts=np.array([list(vtx.co) for vtx in face.verts])
        lo,hi=pts[:,2].min(),pts[:,2].max()
        if lo<fit["base"]-.01 or hi>fit["roofs"][-1]+.01:
            continue
        line=(pts[:2,:2]-centre)@axes.T
        walls.append((line,lo,hi))
        removed.append(face)
    bmesh.ops.delete(bm,geom=removed,context="FACES")
    bm.to_mesh(ob.data)
    bm.free()
    panels=panel_map(fit)
    verts,faces,slots,coords=[],[],[],[]
    used=set()
    areas=[0.,0.,0.]
    for line,lo,hi in walls:
        delta=line[1]-line[0]
        length=np.linalg.norm(delta)
        if length<.001:
            continue
        active=[]
        ts,zs=[0.,1.],[lo,hi]
        for i,(axis,plane,x0,x1,z0,z1,pixels) in enumerate(panels):
            if max(abs(line[:,axis]-plane))>.002 or min(z1,hi)-max(z0,lo)<.001:
                continue
            ta,tb=(np.array([x0,x1])-line[0,1-axis])/delta[1-axis]
            start,end=max(0,min(ta,tb)),min(1,max(ta,tb))
            if end-start<.0001:
                continue
            ts.extend((start,end))
            zs.extend((max(lo,z0),min(hi,z1)))
            active.append((i,start,end,ta,tb,z0,z1,axis,np.array(pixels)))
        # Split where a photo is masked. Short spans also keep the taper of
        # the hand-picked image quadrilateral smooth on both triangles.
        if active:
            zs.extend(np.linspace(lo,hi,1+int(np.ceil((hi-lo)/5))))
        ts,zs=sorted(ts),sorted(zs)
        for a,b in zip(ts,ts[1:]):
            if b-a<1e-5:
                continue
            for floor,ceil in zip(zs,zs[1:]):
                if ceil-floor<.0001:
                    continue
                sel=[entry for entry in active if entry[1]<(a+b)/2<entry[2] and
                     entry[5]<(floor+ceil)/2<entry[6]]
                assert len(sel)<2
                slot=0
                if sel:
                    i,_,_,ta,tb,z0,z1,axis,px=sel[0]
                    slot=1+axis
                    used.add(i)
                k0=len(verts)
                for t,z in [(a,floor),(b,floor),(b,ceil),(a,ceil)]:
                    verts.append((*((line[0]+delta*t)@axes+centre),z))
                    if sel:
                        w,h=(t-ta)/(tb-ta),(z-z0)/(z1-z0)
                        x,y=h*((1-w)*px[0]+w*px[1])+(1-h)*((1-w)*px[3]+w*px[2])
                        coords.append((x/400,1-y/760))
                    else:
                        coords.append((0,0))
                faces.append((k0,k0+1,k0+2,k0+3))
                slots.append(slot)
                areas[slot]+=(b-a)*length*(ceil-floor)
    print("Rondo 1",len(walls),"walls",len(used),"photo patches. Plain/E/N m2",np.round(areas,1))
    assert len(used)==len(panels),sorted(set(range(len(panels)))-used)
    me=bpy.data.meshes.new("Rondo 1 | curtain walls")
    me.from_pydata(verts,[],faces)
    for mat in [glass("Unverified glass"),glass("West | Warsaw 2022","E"),glass("South | Warsaw 2022","N")]:
        me.materials.append(mat)
    me.polygons.foreach_set("material_index",np.array(slots,np.int32))
    me.uv_layers.new().data.foreach_set("uv",np.array(coords,np.float32).ravel())
    assert not me.validate()
    me.update()
    tower=bpy.data.objects.new("Rondo 1 | measured terraces",me)
    sc.collection.objects.link(tower)
    tower["source"]="2025 GUGiK building returns. 2022 Warsaw obliques, MGGP AERO, E and N. Per-wall registration by inspection."
    tower["limitations"]="Unverified faces have plain tinted glass. Roof equipment and rounded end approximate."
    tower["photo_m2"]=sum(areas[1:])
    tower["plain_m2"]=areas[0]
    sc["sources"]+=" Rondo 1 exception: fitted E/N photographic panels and estimated glass elsewhere."
    roof_photo(ob,fit)
    lift_edges(sc,fit)
    cams["detail"]=view("Rondo 1 | southwest",(-300,-570,280),(97,-28,98),393)
