"""Cosmopolitan at Twarda 4, using the local LiDAR fit and oblique photographs.
This module operates only on a new variant of the verified Central v2 scene.
"""
import json
import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector
from onz_q22 import Wall, Z, surface
from onz_landmarks import Parts

NAME="Cosmopolitan | Twarda 4"
OLD="Cosmopolitan | inferred facade"
BASE=19.2505844
ROOF=159.49


def finishes(folder):
    items={}
    def add(key,rgb,rough=.39,metal=.2,glow=0):
        mat=surface(key,rgb,rough,metal,glow)
        mat.name="Twarda 4 | "+key
        items[key]=mat
        return mat
    add("rail",(.40,.49,.535),.26,.59)
    add("ice",(.635,.696,.703),.25,.49)
    add("gunmetal",(.093,.14,.164),.29,.57)
    add("joint",(.009,.015,.022),.42,.15)
    add("enamel",(.027,.078,.115),.23,.41)
    add("teal",(.056,.139,.167),.26,.39)
    add("cement",(.235,.228,.201),.65,.03)
    add("titanium",(.239,.282,.312),.34,.51)
    add("deck",(.19,.178,.165),.55,.14)
    add("duct",(.411,.458,.466),.41,.4)
    add("intake",(.036,.054,.072),.43,.34)
    add("linen",(.46,.416,.35),.71,.015,.065)
    add("cloud",(.235,.317,.352),.63,.02,.055)
    add("sand",(.345,.294,.237),.68,.04,.055)
    add("glint",(.91,.802,.55),.47,.07,.89)
    add("lens",(.755,.075,.025),.24,.17,.7)
    for side in ("west","south","east","north"):
        mat=add(side,(.04,.075,.09),.58,.11,.52)
        tree=mat.node_tree
        picture=tree.nodes.new("ShaderNodeTexImage")
        picture.image=bpy.data.images.load(str(folder/f"Twarda4_{side}_office.png"))
        picture.image.pack()
        picture.image.name=f"Twarda 4 | {side} residential backing"
        node=tree.nodes["Principled BSDF"]
        for socket in ("Base Color","Emission Color"):
            tree.links.new(picture.outputs["Color"],node.inputs[socket])
    # Thin architectural glazing. The interior and the glossy reflection
    # are separate, so reflected skylines remain view-dependent.
    for i,(r,f,colour) in enumerate((
        (.079,.285,(.505,.665,.763)),(.066,.35,(.485,.664,.741)),
        (.077,.42,(.473,.689,.749)),(.083,.485,(.43,.649,.737)),
        (.073,.526,(.466,.692,.79)),(.055,.48,(.405,.704,.742)))):
        m=add("lite"+str(i),colour,r,1)
        tree=m.node_tree
        trans=tree.nodes.new("ShaderNodeBsdfTransparent")
        trans.inputs[0].default_value=(.788,.918,.975,1)
        mix=tree.nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value=f
        tree.links.new(trans.outputs[0],mix.inputs[1])
        tree.links.new(tree.nodes["Principled BSDF"].outputs[0],mix.inputs[2])
        tree.links.new(mix.outputs[0],tree.nodes["Material Output"].inputs[0])
    return items


def prepare(scene):
    assert "Twarda 4 panes" not in scene and "ONZ landmark study" in scene
    survey=scene.objects["ONZ | survey envelopes"]
    assert survey.matrix_world.is_identity
    mesh=survey.data.copy()
    bm=bmesh.new()
    bm.from_mesh(mesh)
    remove=[]
    for f in bm.faces:
        p=f.calc_center_median()
        if math.hypot(p.x-228,p.y-272)>=32:
            continue
        if max(v.co.z for v in f.verts)<=BASE+.002:
            continue
        assert min(v.co.z for v in f.verts)>BASE-.002
        assert max(math.hypot(v.co.x-228,v.co.y-272) for v in f.verts)<26
        remove.append(f)
    assert len(remove)==116
    bmesh.ops.delete(bm,geom=remove,context="FACES")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    survey.data=mesh
    # Keep the older estimated metalwork and the six instanced walls in
    # the file for inspection. Leave the unrelated SKYSAWA mesh intact.
    for name in [OLD]+[f"Northeast tower | wall {i}" for i in range(3980,3986)]:
        ob=scene.objects[name]
        assert all(206<(ob.matrix_world@Vector(c)).x<251 and
                   245<(ob.matrix_world@Vector(c)).y<300 for c in ob.bound_box)
        ob.hide_render=True
        ob.hide_set(True)


def apartment_wall(s,a,b,side,data):
    w=Wall(s,a,b)
    count=20 if side in ("west","east") else 12
    first=data["spandrel0"]
    pitch=data["floor_pitch"]
    cap=first+37*pitch
    # The measured outer plane is at d=0. Interior layer is 36 cm back.
    w.panel(side,0,w.w,BASE,cap,-.361)
    w.panel("gunmetal",0,w.w,BASE,first,-.087)
    w.bar("rail",0,w.w,first,first,-.026,.31,.095)
    w.bar("joint",0,w.w,BASE,BASE,-.04,.21,.23)
    dx=w.w/count
    # Convert measured v to distance from the north corner of the west face.
    oriels={round((w.w-q["center"])/dx-.5):q["projection"] for q in data["west_bays"]} if side=="west" else {}
    if oriels:
        assert len(oriels)==4
    for j in range(count+1):
        x=j*dx
        w.bar("joint",x,x,first,cap,-.137,.077,.28)
        w.bar("gunmetal",x,x,first,cap,.028,.058,.094)
        if j in (0,count):
            w.bar("rail",x,x,BASE,cap,.063,.133,.146)
    rng=s.rng
    for k in range(37):
        z=first+k*pitch
        top=z+pitch
        # Narrow dark slab shadow and an anodised silver drip edge.
        w.bar("joint",0,w.w,z+.012,z+.012,-.082,.27,.15)
        w.bar("rail",0,w.w,z+.032,z+.032,.068,.105,.054)
        w.panel("enamel" if k%5 else "teal",0,w.w,z+.09,z+.429,-.11)
        w.bar("gunmetal",0,w.w,z+.43,z+.43,-.048,.151,.049)
        w.bar("cloud",0,w.w,top-.136,top-.136,-.205,.26,.115)
        tint=rng.choice([1,1,1,2,2,2,3])
        for j in range(count):
            x=j*dx+.036
            y=(j+1)*dx-.036
            d=oriels.get(j,0.)
            # Small groups of curtains at different depths and a few
            # warm interior lights suggest occupied apartments.
            if j%3==0:
                cloth=rng.choice(["cloud","linen","sand","cloud"])
                open_fraction=rng.choice([0,0,0,0,.12,.19,.23,.26,.33])
            if open_fraction:
                amount=dx*open_fraction*rng.uniform(.8,1.15)
                w.panel(cloth,x,x+amount,z+.44,top-.14,-.165)
                w.panel(cloth,y-amount*.63,y,z+.44,top-.14,-.172)
            if rng.random()<.095:
                w.panel("cloud",x+.09,y-.12,top-.18-rng.uniform(.4,1.9),top-.18,-.21)
            if rng.random()<.033:
                w.panel("glint",x+.4,y-.3,top-.361,top-.304,-.14)
            if rng.random()<.17:
                w.panel("joint",x+.14,y-.21,z+.47,z+rng.uniform(.9,1.29),-.26)
            tone=max(0,min(4,tint+rng.choice([-1,0,0,0,0,0,1])))
            if d:
                w.bar("gunmetal",x-.025,y+.025,z+.06,z+.06,d*.49,d+.13,.158)
                for edge in (x,y):
                    s.quad("lite4",w.p(edge,z+.08,0),w.p(edge,z+.08,d),
                           w.p(edge,top-.055,d),w.p(edge,top-.055,0))
                    w.bar("gunmetal",edge,edge,z,top,d,.093,.1)
                w.bar("rail",x-.039,y+.039,z+.125,z+.125,d+.035,.12,.064)
                tone=4 if k%4 else 3
            w.panel("lite"+str(tone),x,y,z+.088,top-.071,d,rng.uniform(-.007,.007))
            s.count+=1
    # Light vertical strip between the paired western oriels.
    if side=="west":
        x=w.w*.4
        w.bar("ice",x,x,first,cap,.104,.34,.118)
        w.bar("rail",x+.185,x+.185,first,cap,.104,.081,.149)
    if side=="east":
        for j in (7,11,15,18):
            x=j*dx
            w.bar("gunmetal",x,x,first,cap,.09,.19,.14)
    w.bar("gunmetal",0,w.w,cap,cap,0,.41,.26)
    return w


def screen(s,wall,side,data):
    cap=data["spandrel0"]+37*data["floor_pitch"]
    w=wall
    width=w.w
    if side in ("north","south"):
        # Three louver banks. Their measured heights continue past the
        # highest glazing and expose the central service well from above.
        w.panel("intake",0,width,cap,153.924,-1.31)
        for x in (0,width/3,width*2/3,width):
            w.bar("ice",x,x,cap,ROOF,-.056,.174,.275)
        for z in data["blades"]:
            w.bar("titanium",0,width,z-.14,z-.14,-.19,.47,.228)
            w.bar("rail",0,width,z,z,.009,.167,.143)
            w.bar("ice",0,width,z+.027,z+.027,.094,.079,.065)
        for i in range(1,24):
            x=i*width/24
            w.bar("gunmetal",x,x,cap,ROOF,-.404,.075,.156)
        w.bar("rail",0,width,cap+.3,cap+.3,-.03,.236,.195)
    else:
        w.panel("teal",0,width,cap,153.89,-.496)
        for i in range(20):
            x=width*i/20
            r=x+width/20
            for z,h in ((cap+.14,148.66),(149.21,153.77)):
                w.panel(s.rng.choice(["teal","teal","gunmetal","enamel"]),
                        x+.038,r-.038,z,h,-.391)
                if i%6 in (0,1,2):
                    w.panel("cloud",x+.11,x+.42,z+.07,h-.12,-.286)
                w.bar("rail",x+.035,r-.035,h-.15,h-.15,-.214,.11,.08)
                w.panel("lite5" if i%4 else "lite3",x+.03,r-.03,z,h,-.052,s.rng.uniform(-.009,.009))
                w.bar("gunmetal",x,x,z,h,-.011,.095,.173)
                s.count+=1
        for z,h in ((148.97,.59),(153.93,.36)):
            w.bar("titanium",0,width,z,z,-.038,.344,h)
            w.bar("rail",0,width,z+.5*h,z+.5*h,.035,.217,.078)
        for i in range(49):
            x=width*i/48
            w.bar("gunmetal",x,x,154.04,ROOF,-.125,.114,.28)
            if i%4==0:
                w.bar("rail",x,x,154.04,ROOF,.004,.094,.085)
        for i in range(48):
            x=width*i/48
            w.panel("lite5",x+.03,x+width/48-.03,154.12,159.35,-.211)
    for x in (0,width):
        w.bar("rail",x,x,cap,ROOF,.005,.251)
    w.bar("ice",0,width,ROOF,ROOF,0,.328,.208)


def rooftop(s,p,w,h,peak):
    """Survey deck at 153.9, service platform near 157.9 and raised steelwork.
    Mechanical layout follows the local E and W obliques, details inferred."""
    def box(key,x0,x1,y0,y1,z0,z1):
        cy=(y0+y1)/2
        cz=(z0+z1)/2
        s.beam(key,p(x0,cy,cz),p(x1,cy,cz),y1-y0,z1-z0)
    def pipe(key,x,y,a,b,r):
        def q(i,z):
            angle=math.tau*i/12
            return p(x+r*math.cos(angle),y+r*math.sin(angle),z)
        for i in range(12):
            s.quad(key,q(i,a),q(i+1,a),q(i+1,b),q(i,b))
            s.tri("intake",p(x,y,b),q(i,b),q(i+1,b))
    # Top catwalks around the light wells, fixed transverse beams and rails.
    box("deck",0,w,0,h,153.72,153.91)
    box("gunmetal",2.5,w-2.5,6.12,h-5.01,153.88,157.73)
    box("cement",2.42,w-2.42,6.01,h-4.9,157.72,157.92)
    for x in (2.12,w-2.12):
        box("titanium",x-.145,x+.145,0,h,157.2,159.51)
        box("rail",x-.168,x+.168,0,h,159.46,159.61)
        for y in range(2,39,2):
            s.beam("titanium",p(x,y,153.9),p(x,y,158.1),.124)
            s.beam("rail",p(0 if x<w/2 else w,y,159.42),p(x,y,159.42),.134)
    for y in (5.7,h-5.12):
        box("rail",2.01,w-2.01,y-.12,y+.12,157.69,159.51)
    for x in (w/3,2*w/3):
        box("rail",x-.069,x+.069,0,h,159.48,159.68)
        for y in (2.7,h-2.7):
            s.beam("titanium",p(x,y,153.9),p(x,y,159.5),.148)
    for j in range(3):
        x=3.08+6.01*j
        box("titanium",x,x+5.25,h-4.91,h-1.11,154.1,159.62)
        box("intake",x+.15,x+5.1,h-4.76,h-1.26,159.6,159.7)
        for k in range(12):
            box("rail",x+.22+k*.42,x+.369+k*.42,h-4.72,h-1.28,159.71,159.89)
    # Duct banks with differing heights, intakes, collars and exhausts.
    for sign,x in enumerate((5.6,17.92)):
        for i,(y,span,top) in enumerate(((7.06,4.41,159.38),(12.51,3.8,159.65),
                                         (17.43,4.3,159.9),(22.58,5.63,159.69),
                                         (28.91,4.6,159.96))):
            a=x+s.rng.uniform(-.45,.41)
            box("titanium",a-1.58,a+1.58,y,y+span,157.89,top)
            box("duct",a-1.64,a+1.64,y-.054,y+span+.054,top,top+.128)
            for k in range(1,4):
                t=y+span*k/4
                box("rail",a-1.63,a+1.63,t-.034,t+.034,top+.127,top+.184)
            b=a+(1.15 if not sign else -1.15)
            c=10.14 if not sign else 14.2
            box("duct",min(b,c),max(b,c),y+.45,y+1.53,158.51,159.38)
            if (i+sign)%3==0:
                pipe("rail",a-.66,y+.95,top+.12,top+.7,.43)
                pipe("rail",a+.68,y+.95,top+.12,top+.7,.43)
        box("rail",x+2.18,x+2.61,8.62,33.16,158.61,159.48)
    # Central maintenance rig with its high point limited by the cloud.
    for x in (11.57,12.85):
        s.beam("duct",p(x,14,161.96),p(x,31.23,161.96),.167,.221)
        s.beam("rail",p(x,14,163.05),p(x,31.23,163.05),.171)
        for j in range(12):
            y=14+j*1.43
            s.beam("titanium",p(x,y,161.99),p(x,y+1.42,163.04),.109)
        for y in (14,19.5,25,30.9):
            s.beam("gunmetal",p(x,y,157.93),p(x,y,163.12),.171)
    box("duct",10.07,14.04,30.62,31.75,161.38,163.19)
    box("titanium",10.67,13.55,13.5,17.67,157.91,163.29)
    box("intake",10.635,10.673,13.75,17.42,159.42,162.97)
    for j in range(13):
        z=159.51+j*.276
        box("rail",10.566,10.684,13.71,17.46,z,z+.108)
    for x in (11.52,12.19):
        s.beam("rail",p(x,13.42,158),p(x,13.42,163.81),.062)
    for j in range(17):
        z=158.19+j*.318
        s.beam("rail",p(11.52,13.42,z),p(12.19,13.42,z),.066)
    for x in (10.91,13.26):
        s.beam("duct",p(x,9.21,158.87),p(x,13.44,158.87),.274)
        pipe("titanium",x,9.21,157.92,159.01,.176)
        for y in (10.27,11.86):
            s.beam("gunmetal",p(x,y,157.92),p(x,y,159.04),.073)
    for y in (9.5,20.2,25.9):
        for x in (6.56,17.34):
            pipe("intake",x,y,159.42,160.14,.412)
            for j in range(6):
                a=math.tau*j/6
                s.beam("rail",p(x,y,160.17),p(x+.367*math.cos(a),y+.367*math.sin(a),160.17),.085,.06)
    pipe("rail",12.75,15.41,163.29,peak-.17,.225)
    pipe("lens",12.75,15.41,peak-.17,peak,.113)


def podium(s,p,w,h):
    """Dress existing survey walls and fit the canopy to the screened run.
    Endpoints are from the lower ONZ shell, not the tower footprint.
    """
    a,b,c,d,e,f=[Vector((x,y,0)) for x,y in (
        (209.72,284.84),(223.22,248.84),(227.72,245.34),
        (274.72,276.34),(245.22,300.34),(213.22,298.84))]
    panes=0
    for start,end,side in ((a,b,"west"),(b,c,"west"),(c,d,"south"),
                           (e,f,"north"),(f,a,"north")):
        wall=Wall(s,start,end)
        length=wall.w
        n=max(2,round(length/1.53))
        wall.panel(side,0,length,.28,16.22,.024)
        for i in range(n+1):
            x=length*i/n
            wall.bar("gunmetal",x,x,.27,16.29,.138,.11,.238)
            wall.bar("rail",x,x,.27,16.29,.261,.071,.062)
        for z0,z1 in zip((.25,4.4,8.36,12.31),(4.4,8.36,12.31,16.28)):
            wall.bar("teal",0,length,z1-.27,z1-.27,.125,.208,.47)
            wall.bar("rail",0,length,z1,z1,.232,.124,.091)
            for i in range(n):
                x,y=length*i/n,length*(i+1)/n
                wall.panel(s.rng.choice(["lite2","lite3","lite5"]),x+.032,y-.032,z0+.05,z1-.06,.17)
                panes+=1
        wall.bar("ice",0,length,16.27,16.27,.203,.33,.171)
        if side=="south":
            # Street canopy visible from the southern oblique, with
            # triangular tie rods above a glazed grid.
            span=round(length*.56/1.45)
            for i in range(span):
                x=1.27+i*1.45
                y=x+1.45
                s.quad("lite5",wall.p(x,4.32,.22),wall.p(x,4.16,2.77),
                       wall.p(y,4.16,2.77),wall.p(y,4.32,.22))
                s.beam("rail",wall.p(x,4.33,.16),wall.p(x,4.14,2.87),.091)
                if i%2==0:
                    s.beam("rail",wall.p(x,5.95,.21),wall.p(x,4.16,2.8),.044)
            wall.bar("rail",1.24,1.27+span*1.45,4.14,4.14,2.84,.151)
        if side in ("south","north"):
            endcap=length*.52
            for i in range(1,1+int(endcap/1.35)):
                x=i*1.35
                wall.bar("rail",x,x,16.26,17.35,.105,.072)
            wall.bar("rail",0,endcap,17.35,17.35,.105,.082)
    # Cappings on the actual stepped terrace walls.
    run=[Vector((x,y,0)) for x,y in [(228.22,293.84),(210.22,289.84),
          (213.22,273.34),(227.72,245.34),(249.72,260.34)]]
    for a,b in zip(run,run[1:]):
        wall=Wall(s,a,b)
        wall.panel("enamel",0,wall.w,16.29,BASE,.045)
        wall.bar("rail",0,wall.w,BASE,BASE,.049,.18,.1)
        for j in range(1,round(wall.w/1.53)):
            x=wall.w*j/round(wall.w/1.53)
            wall.bar("gunmetal",x,x,16.29,BASE,.104,.083)
    # Glazed atrium on the east edge of the podium. It stops short
    # of the low adjoining buildings and follows the terrace pitch.
    def atrium(u,v):
        return p(w+.5+u*12.47,6.11+v*29.12,19.59-.19*u+.10*v)
    for j in range(16):
        a,b=j/16,(j+1)/16
        s.quad("teal",atrium(0,a),atrium(1,a),atrium(1,b),atrium(0,b))
        s.beam("rail",atrium(0,a),atrium(1,a),.118,.114)
    for j in range(9):
        s.beam("rail",atrium(j/8,0),atrium(j/8,1),.093,.125)
    for i in (0,1):
        a,b=atrium(0,i),atrium(1,i)
        s.quad("gunmetal",a,b,b-3.27*Z,a-3.27*Z)
        s.beam("ice",a,b,.179)
    for i in (0,1):
        a,b=atrium(i,0),atrium(i,1)
        s.quad("teal",a,b,b-3.32*Z,a-3.32*Z)
    return panes


def build(scene,folder,settings):
    fit=json.loads((folder/settings["fit"]).read_text())
    assert len(fit["blades"])==13 and abs(fit["floor_pitch"]-3.35)<.012
    prepare(scene)
    group=bpy.data.collections.new(NAME)
    scene.collection.children.link(group)
    origin=Vector((*fit["origin"],0))
    u=Vector((*fit["axis"],0))
    v=Z.cross(u)
    w,h=fit["width"],fit["depth"]
    def p(x,y,z=0):
        return origin+u*x+v*y+Z*z
    s=Parts(finishes(folder),group)
    s.rng.seed(40919)
    sides={"west":(p(0,h),p(0,0)),"south":(p(0,0),p(w,0)),
           "east":(p(w,0),p(w,h)),"north":(p(w,h),p(0,h))}
    s.quad("deck",p(0,h,BASE),p(w,h,BASE),p(w,0,BASE),p(0,0,BASE))
    for label,(a,b) in sides.items():
        wall=apartment_wall(s,a,b,label,fit)
        screen(s,wall,label,fit)
        # Recessed transition to the preserved stepped podium at 19.25 m.
        wall.panel("enamel",0,wall.w,16.15,BASE,-.09)
        wall.bar("gunmetal",0,wall.w,BASE-.105,BASE-.105,.033,.304,.236)
        for j in range(round(wall.w/2)+1):
            t=wall.w*j/round(wall.w/2)
            wall.bar("rail",t,t,16.09,BASE,-.041,.103,.119)
    rooftop(s,p,w,h,fit["roof_peak"])
    podium_panes=podium(s,p,w,h)
    ob=s.commit(NAME,"Twarda4_2025.csv. Fitted west, north, south planes and z21 E/N/W/S residential backings. Upper louver levels from LiDAR.")
    ob["inferred"]="East plane follows measured roof. Glazing subdivisions, curtain positions, tint, extrusion profiles and mechanical equipment details estimated."
    ob["address"]="Twarda 4, Warszawa"
    ob["measured_oriels"]=len(fit["west_bays"])
    ob["louver_levels"]=len(fit["blades"])
    ob["survey_peak"]=fit["roof_peak"]
    scene["Twarda 4 panes"]=s.count
    scene["Twarda 4 podium panes"]=podium_panes
    scene["Twarda 4 faces"]=len(ob.data.polygons)
    scene["Twarda 4 fit"]=settings["fit"]
    for key in settings["focus"]:
        camera=scene.objects.get("Warsaw | "+key)
        if camera:
            camera.data.dof.use_dof=True
            camera.data.dof.focus_distance=(camera.location-p(5,18,settings["focus"][key])).length
            camera.data.dof.aperture_fstop=.155 if key!="cosmo" else .19
            camera.data.dof.aperture_blades=9
    bpy.context.view_layer.update()
    print("Details Twarda 4",s.count,"tower lites,",podium_panes,"podium lites,",len(ob.data.polygons),"faces, 4 measured oriel stacks, 13 louver levels",flush=True)
    verify(scene)


def verify(scene):
    tower=scene.objects[NAME]
    assert not tower.hide_render and not tower.hide_get()
    assert scene["Twarda 4 panes"]==tower["lites"]==37*64+80
    assert len(tower.data.polygons)==scene["Twarda 4 faces"] and not tower.data.validate()
    assert tower["measured_oriels"]==4 and tower["louver_levels"]==13
    pts=[tower.matrix_world@Vector(c) for c in tower.bound_box]
    for axis,location in enumerate((234.61,272.62)):
        assert min(q[axis] for q in pts)<location<max(q[axis] for q in pts)
    assert abs(max(q.z for q in pts)-tower["survey_peak"])<.02
    assert all(scene.objects[n].hide_render for n in
               [OLD]+[f"Northeast tower | wall {i}" for i in range(3980,3986)])
    assert not scene.objects["SKYSAWA | Survey facade"].hide_render
    for side in ("west","south","east","north"):
        photo=bpy.data.images[f"Twarda 4 | {side} residential backing"]
        assert photo.packed_file and photo.size[1]==2738
    print("Verified packed Cosmopolitan at Twarda 4, separate SKYSAWA, four residential references and roof peak",flush=True)
