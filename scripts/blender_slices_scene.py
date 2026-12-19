"""Candidate E: stacked-slice LiDAR shapes (full 3D profile of towers) + DTM ground. Real ortho on tops/ground, neutral walls (or oblique photos once cameras are fitted).
Run: blender -b -P this.py -- out.png BOXNAME"""
import bpy, bmesh, numpy as np, json, sys, os
from mathutils import Vector, geometry
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import blender_common as C
out=sys.argv[sys.argv.index("--")+1]; name=sys.argv[sys.argv.index("--")+2]; W=f"D:/QGIS/flight_animation/data/work/{name}/"; h=350.0
bpy.ops.wm.read_factory_settings(use_empty=True)
praga = os.environ.get("PRAGA") == "1"
if praga:
    import praga_look as look
    look.check(name)
def uvset(bm,faces):
    uv=bm.loops.layers.uv.verify()
    for f in faces:
        for l in f.loops: l[uv].uv=((l.vert.co.x+h)/(2*h),(l.vert.co.y+h)/(2*h))
g=np.load(W+"dtm_1m.npy"); n=g.shape[0]; xs=np.linspace(-h,h,n); X,Y=np.meshgrid(xs,xs); V=np.stack([X,Y,g],-1).reshape(-1,3)
i=np.arange(n-1); a=(i[:,None]*n+i[None,:]).ravel(); F=np.stack([a,a+1,a+n+1,a+n],-1)
bm=bmesh.new(); vs=[bm.verts.new(v) for v in V.tolist()]; fs=[bm.faces.new([vs[j] for j in f]) for f in F.tolist()]; uvset(bm,fs)
me=bpy.data.meshes.new("ground"); bm.to_mesh(me); bm.free()
mat=bpy.data.materials.new("ortho"); mat.use_nodes=True; nt=mat.node_tree; b=nt.nodes["Principled BSDF"]
t=nt.nodes.new("ShaderNodeTexImage"); t.image=bpy.data.images.load(W+("ortho_5cm.jpg" if os.path.exists(W+"ortho_5cm.jpg") and not os.environ.get("ORTHO10") else "ortho_10cm.jpg")); t.interpolation='Cubic'
_tc=nt.nodes.new("ShaderNodeTexCoord"); _nz=nt.nodes.new("ShaderNodeTexNoise"); _nz.inputs["Scale"].default_value=6.0; _nz.inputs["Detail"].default_value=10
nt.links.new(_tc.outputs["Object"],_nz.inputs["Vector"]); _bp=nt.nodes.new("ShaderNodeBump"); _bp.inputs["Strength"].default_value=0.25; nt.links.new(_nz.outputs["Fac"],_bp.inputs["Height"]); nt.links.new(_bp.outputs[0],b.inputs["Normal"])   # fine ground relief
nt.links.new(t.outputs[0],b.inputs["Base Color"]); b.inputs["Roughness"].default_value=0.9
wall=bpy.data.materials.new("wall"); wall.use_nodes=True; wb=wall.node_tree.nodes["Principled BSDF"]; wb.inputs["Base Color"].default_value=(0.45,0.45,0.47,1); wb.inputs["Roughness"].default_value=0.85
me.materials.append(mat); bpy.context.scene.collection.objects.link(bpy.data.objects.new("ground",me))
FAC=json.load(open(W+"facades_resolved.json")) if os.path.exists(W+"facades_resolved.json") and not os.environ.get("NOFAC") else []
def fac_match(x1,y1,x2,y2,z0,z1):
    cx,cy,zc=(x1+x2)/2,(y1+y2)/2,(z0+z1)/2
    for k,f in enumerate(FAC):
        A=np.array(f["A"]); B=np.array(f["B"]); d=(B-A)/f["L"]; p=np.array([cx,cy])-A; t=float(p@d); dist=abs(p[0]*d[1]-p[1]*d[0])
        n=np.array([y2-y1,-(x2-x1)]); nl=np.linalg.norm(n)+1e-9; n=n/nl   # outward normal for CCW rings
        if dist<3.0 and -1.0<=t<=f["L"]+1.0 and f["z0"]-0.1<=zc<=f["z1"]+0.1 and abs(n@np.array([d[1],-d[0]]))>0.8: return k
    return -1
bm=bmesh.new(); tops=[]; wallfaces=[]; PROC=bool(os.environ.get("PROC")); WI={}
SLF=W+("slices_reg.json" if os.environ.get("REG") and os.path.exists(W+"slices_reg.json") else "slices.json"); print("slices file",SLF)
levels=json.load(open(SLF))["slices"]
if praga and os.getenv("REVIEWED_DECKS")=="1":
    look.reviewed_decks(levels,W)
for level_index,S in enumerate(levels):
    z0=S["z0"]
    covered=look.covered_by_next(levels,level_index) if praga else set()
    for P in S["polys"]:
        z1=P.get("deck_z",S["z1"])
        rings=[P["ext"]]+P["holes"]; pts=[[Vector((x,y,0)) for x,y in r] for r in rings]; flat=[p for r in pts for p in r]
        hidden=praga and look.signature(P) in covered
        if praga and not hidden: look.flat_roof(P,z1)
        for tri in ([] if hidden else geometry.tessellate_polygon(pts)):
            f=bm.faces.new([bm.verts.new((flat[k].x,flat[k].y,z1)) for k in tri]); f.material_index=0; tops.append(f)
        for r in rings:
            for k in range(len(r)):
                (x1,y1),(x2,y2)=r[k],r[(k+1)%len(r)]
                if PROC:   # walls built later by blender_facades from facades.json
                    a_=(round(x1,1),round(y1,1)); b_=(round(x2,1),round(y2,1)); key=tuple(sorted([a_,b_]))
                    if "sa" not in locals() or sa[0] is not r:
                        A2=sum(r[i][0]*r[(i+1)%len(r)][1]-r[(i+1)%len(r)][0]*r[i][1] for i in range(len(r))); sa=(r,(A2>0)==(r is P["ext"]))
                    Lk=max(((x2-x1)**2+(y2-y1)**2)**.5,1e-6); nn=((y2-y1)/Lk,-(x2-x1)/Lk) if sa[1] else (-(y2-y1)/Lk,(x2-x1)/Lk)
                    e=WI.setdefault("%s"%(key,),dict(iv=[],dirs=set(),p=((x1,y1),(x2,y2)),n=nn)); e["iv"].append((z0,z1)); e["dirs"].add(a_==key[0]); continue
                f=bm.faces.new([bm.verts.new((x1,y1,z0)),bm.verts.new((x2,y2,z0)),bm.verts.new((x2,y2,z1)),bm.verts.new((x1,y1,z1))]); f.material_index=1
                k=fac_match(x1,y1,x2,y2,z0,z1)
                if k>=0: f.material_index=2+k; wallfaces.append((f,k))
uvset(bm,tops)
if praga: look.register_roofs(bm,tops)
uvl=bm.loops.layers.uv.verify()
for f,k in wallfaces:
    fc=FAC[k]; H=np.array(fc["H"]); A=np.array(fc["A"]); B=np.array(fc["B"]); d=(B-A)/fc["L"]
    for l in f.loops:
        t=min(max(float((np.array([l.vert.co.x,l.vert.co.y])-A)@d),0),fc["L"]); z=min(max(l.vert.co.z,fc["z0"]),fc["z1"]); q=H@np.array([t,z,1.0]); l[uvl].uv=(q[0]/q[2],q[1]/q[2])
mb=bpy.data.meshes.new("bld"); bm.to_mesh(mb); bm.free()
if os.environ.get("POLISH"):   # roofs: own material, baked ortho shadows lifted, slightly desaturated; ground too
    roof=bpy.data.materials.new("roof"); roof.use_nodes=True; rn=roof.node_tree; rb=rn.nodes["Principled BSDF"]; rt=rn.nodes.new("ShaderNodeTexImage"); rt.image=t.image; rt.interpolation='Cubic'
    C.lift_shadows(rn,rt.outputs[0],rb.inputs["Base Color"],lift=0.03,sat=float(os.environ.get("ROOFSAT",1.5)),val=float(os.environ.get("ROOFVAL",0.8))); rb.inputs["Roughness"].default_value=0.75
    for l in list(nt.links):
        if l.to_socket==b.inputs["Base Color"]: nt.links.remove(l)
    C.lift_shadows(nt,t.outputs[0],b.inputs["Base Color"],lift=0.02,sat=float(os.environ.get("GROUNDSAT",1.1)),val=float(os.environ.get("GROUNDVAL",0.82)))
    mb.materials.append(roof)
else: mb.materials.append(mat)
mb.materials.append(wall)
for fc in FAC:
    m2=bpy.data.materials.new(fc["id"]); m2.use_nodes=True; nt2=m2.node_tree; b2=nt2.nodes["Principled BSDF"]; t2=nt2.nodes.new("ShaderNodeTexImage"); t2.image=bpy.data.images.load(fc["tex"]); t2.extension='EXTEND'
    nt2.links.new(t2.outputs[0],b2.inputs["Base Color"]); b2.inputs["Roughness"].default_value=0.5; mb.materials.append(m2)
ob=bpy.data.objects.new("bld",mb); bpy.context.scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active=ob; ob.select_set(True)
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.remove_doubles(threshold=0.01); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode='OBJECT')
if PROC:
    import blender_facades as BF, time as _t; _t0=_t.time()
    FJ=json.load(open(W+"facades.json")); BLD=look.DetailBuilder() if praga else BF.Builder(); miss=0
    for key,e in WI.items():
        rec=FJ.get(key)
        if rec is None:   # short wall (< 2 m): plain, colour of the nearest modelled wall
            miss+=1; (x1,y1),(x2,y2)=e["p"]; mx_,my_=(x1+x2)/2,(y1+y2)/2
            if "_mid" not in globals(): _mid=[(((r_["p"][0][0]+r_["p"][1][0])/2,(r_["p"][0][1]+r_["p"][1][1])/2),r_) for r_ in FJ.values()]
            nr=min(_mid,key=lambda q:(q[0][0]-mx_)**2+(q[0][1]-my_)**2)[1]
            rec=dict(p=e["p"],n=e["n"],zb=nr["zb"],top=nr["top"],bands=nr["bands"],windows=[],balconies=[])
        iv=sorted(e["iv"]); merged=[list(iv[0])]
        for a_,b_ in iv[1:]:
            if a_<=merged[-1][1]+0.01: merged[-1][1]=max(merged[-1][1],b_)
            else: merged.append([a_,b_])
        for za,zt in merged: BLD.wall(rec,za,zt,party=len(e["dirs"])>1)
    if os.path.exists(W+"roofs.json") and not os.environ.get("NOROOFS"):   # pitched roofs from LiDAR (make_roofs.py)
        RJ=json.load(open(W+"roofs.json")); rb_=bmesh.new(); nr=0; rcl=rb_.faces.layers.float_color.new("rcol")
        if "_mid" not in globals(): _mid=[(((r_["p"][0][0]+r_["p"][1][0])/2,(r_["p"][0][1]+r_["p"][1][1])/2),r_) for r_ in FJ.values()]
        for R in RJ:
            vs=[rb_.verts.new(v) for v in R["verts"]]
            for t3 in R["tris"]:
                try: f_=rb_.faces.new([vs[i] for i in t3]); f_.smooth=False; f_[rcl]=(*BF.srgb2lin(R.get("col",[0.5,0.45,0.4])),1.0)
                except ValueError: pass
            ring=R["ring"]; cx=sum(p[0] for p in ring)/len(ring); cy=sum(p[1] for p in ring)/len(ring)
            for i in range(len(ring)):   # wall strip from the slice cut up to the roof edge, building colour
                (xa,ya,ha),(xb,yb,hb)=ring[i],ring[(i+1)%len(ring)]
                if max(ha,hb)<=R["zcut"]+0.05: continue
                mx_,my_=(xa+xb)/2,(ya+yb)/2; nr_=min(_mid,key=lambda q:(q[0][0]-mx_)**2+(q[0][1]-my_)**2)[1]
                col=BF.photo2albedo(max(nr_["bands"],key=lambda b:b[1])[2])
                BLD.quad([Vector((xa,ya,R["zcut"])),Vector((xb,yb,R["zcut"])),Vector((xb,yb,hb)),Vector((xa,ya,ha))],0,col)
            nr+=1
        rm=bpy.data.meshes.new("roofs"); uvset(rb_,list(rb_.faces)); rb_.to_mesh(rm); rb_.free()
        rmat=bpy.data.materials.get("roof") or mat
        if rmat.name=="roof" and "steepmix" not in rmat:   # steep faces: ortho has no pixels for them -> dominant roof colour
            rmat["steepmix"]=1; rn2=rmat.node_tree; rb2=rn2.nodes["Principled BSDF"]; src=[l for l in rn2.links if l.to_socket==rb2.inputs["Base Color"]][0].from_socket
            ge=rn2.nodes.new("ShaderNodeNewGeometry"); sz=rn2.nodes.new("ShaderNodeSeparateXYZ"); rn2.links.new(ge.outputs["True Normal"],sz.inputs[0])
            mr2=rn2.nodes.new("ShaderNodeMapRange"); mr2.inputs["From Min"].default_value=0.55; mr2.inputs["From Max"].default_value=0.75; mr2.inputs["To Min"].default_value=1; mr2.inputs["To Max"].default_value=0
            rn2.links.new(sz.outputs["Z"],mr2.inputs["Value"]); at2=rn2.nodes.new("ShaderNodeAttribute"); at2.attribute_name="rcol"
            mx2=rn2.nodes.new("ShaderNodeMix"); mx2.data_type='RGBA'; rn2.links.new(mr2.outputs[0],mx2.inputs[0]); rn2.links.new(src,mx2.inputs[6]); rn2.links.new(at2.outputs["Color"],mx2.inputs[7]); rn2.links.new(mx2.outputs[2],rb2.inputs["Base Color"])
        rm.materials.append(rmat); bpy.context.scene.collection.objects.link(bpy.data.objects.new("roofs",rm)); print("pitched roofs",nr)
    if praga: look.rooftop_details(BLD,W)
    BLD.finish(); print("PROC facades: walls",len(WI),"missing",miss,"windows",BLD.nwin,"balconies",BLD.nbal,"build s %.0f"%(_t.time()-_t0))

# ---- ukosne directional mosaics on walls (georeferenced; roof shift k per metre height) ----
UK=W+"ukosne/shifts.json"
if os.path.exists(UK) and not os.environ.get("NOUK") and not PROC:
    SH=json.load(open(UK)); AF=json.load(open(W+"ukosne/affine.json")); Aff=np.array(AF["A"]); MW,MH=AF["W"],AF["H"]
    names=[k for k in "NESW" if k in SH]; base_idx=len(mb.materials)
    for k in names:
        m3=bpy.data.materials.new("uk_"+k); m3.use_nodes=True; n3=m3.node_tree; b3=n3.nodes["Principled BSDF"]; t3=n3.nodes.new("ShaderNodeTexImage"); t3.image=bpy.data.images.load(W+(f"ukosne/soft_{k}.jpg" if os.environ.get("POLISH") and os.path.exists(W+f"ukosne/soft_{k}.jpg") else f"ukosne/{k}.jpg")); t3.extension='EXTEND'; t3.interpolation='Cubic'
        n3.links.new(t3.outputs[0],b3.inputs["Base Color"]); b3.inputs["Roughness"].default_value=0.6; mb.materials.append(m3)
    SHF=W+("ukosne/shear_reg.json" if "reg" in SLF else "ukosne/shear.json"); SHEAR=json.load(open(SHF)) if os.path.exists(SHF) and not os.environ.get("NOSHEAR") else {}
    uvl2=mb.uv_layers.active; cnt=0
    def ground(x,y):
        fx=min(max((x+h)/(2*h)*(n-1),0),n-1.001); fy=min(max((y+h)/(2*h)*(n-1),0),n-1.001); i0=int(fy); j0=int(fx); ty=fy-i0; tx=fx-j0
        return float(g[i0,j0]*(1-ty)*(1-tx)+g[i0+1,j0]*ty*(1-tx)+g[i0,j0+1]*(1-ty)*tx+g[i0+1,j0+1]*ty*tx)
    for poly in mb.polygons:
        if poly.material_index!=1 or abs(poly.normal.z)>0.25: continue
        nx,ny=poly.normal.x,poly.normal.y; nl=(nx*nx+ny*ny)**0.5
        if nl<1e-6: continue
        nx/=nl; ny/=nl
        best=None;bd=0.3
        for j,k in enumerate(names):
            sx,sy=SH[k]; sl=(sx*sx+sy*sy)**0.5; d=-(nx*sx+ny*sy)/sl      # wall faces camera when normal opposes roof shift
            if d>bd: bd=d; best=j
        if best is None: continue
        sx,sy=SH[names[best]]; uvs=[]; ok=True
        pts=sorted({(round(mb.vertices[mb.loops[li].vertex_index].co.x,1),round(mb.vertices[mb.loops[li].vertex_index].co.y,1)) for li in poly.loop_indices})
        if len(pts)==2:
            e=SHEAR.get("%.1f,%.1f,%.1f,%.1f"%(pts[0][0],pts[0][1],pts[1][0],pts[1][1]))
            if e and e["set"]==names[best]: sx+=e["dl"]*e["d"][0]; sy+=e["dl"]*e["d"][1]
        for li in poly.loop_indices:
            v=mb.vertices[mb.loops[li].vertex_index].co; zr=max(v.z-ground(v.x,v.y),2.0 if os.environ.get('POLISH') else 0.0)
            u_,v_=np.array([v.x+sx*zr,v.y+sy*zr,1.0])@Aff
            if not(0<=u_<MW and 0<=v_<MH): ok=False; break
            uvs.append((u_/MW,1-v_/MH))
        if not ok: continue
        poly.material_index=base_idx+best; cnt+=1
        for li,uv in zip(poly.loop_indices,uvs): uvl2.data[li].uv=uv
    print("UKOSNE textured wall faces",cnt)
    if os.environ.get("WINDOWS") and os.path.exists(W+"windows.json"):
        import blender_windows as BW
        WJ=json.load(open(W+"windows.json")); nwin=0; nwall=0
        for W_ in WJ:
            k=W_["set"]
            if k not in names: continue
            kk=W_["key"]; e=SHEAR.get("%.1f,%.1f,%.1f,%.1f"%(kk[0][0],kk[0][1],kk[1][0],kk[1][1])); sx,sy=SH[k]
            if e and e["set"]==k: sx+=e["dl"]*e["d"][0]; sy+=e["dl"]*e["d"][1]
            def uvfun(x,y,z,sx=sx,sy=sy):
                zr=max(z-ground(x,y),2.0 if os.environ.get('POLISH') else 0.0); u_,v_=np.array([x+sx*zr,y+sy*zr,1.0])@Aff; return (u_/MW,1-v_/MH)
            nk,zlo,zhi=BW.remove_wall_faces(ob,W_["p"][0],W_["p"][1],W_["n"])
            if nk==0: continue
            mw=bpy.data.materials["uk_"+k]; img=[nd for nd in mw.node_tree.nodes if nd.type=='TEX_IMAGE'][0].image
            fr,si=BW.mats(W_["wallcol"])
            _,nw=BW.build_wall(W_,zlo,zhi,uvfun,mw,BW.glass_mat(k,img),BW.reveal_mat(W_["wallcol"]),fr,si); nwin+=nw; nwall+=1
        print("WINDOW walls",nwall,"windows",nwin)

# ---- 3D tree blobs from LiDAR vegetation (soft Google-3D style) ----
if praga and not os.environ.get("NOTREES"):
    import praga_trees
    praga_trees.place(json.load(open(W+"trees.json")))
elif os.path.exists(W+"trees.json") and os.environ.get("POLISH") and not os.environ.get("NOTREES"):
    import random; random.seed(3); TR=json.load(open(W+"trees.json"))
    import blender_trees as BT   # prototype tree meshes (unit crown: radius 1, centre z=0, half-height 1) + trunk
    protos,trunk=BT.prototypes(n=int(os.environ.get("TREEVARS",6)))
    tc=bpy.data.collections.new("trees"); bpy.context.scene.collection.children.link(tc)
    for i,t in enumerate(TR):
        r=min(t["r"],5.0); ch=min(0.78*t["h"],2.4*r); cz=t["zg"]+t["h"]-ch/2
        base=(0.075,0.15,0.04); k0=random.uniform(0.8,1.25); c=[min(max((0.75*base[j]+0.25*t["rgb"][j]*0.6)*k0,0),1) for j in range(3)]
        o=bpy.data.objects.new(f"crown{i}",protos[i%len(protos)]); o.location=(t["x"],t["y"],cz); o.scale=(r,r,ch/2); o.rotation_euler.z=random.uniform(0,6.283); o.color=(c[0],c[1],c[2],1); tc.objects.link(o)
        th=max(t["h"]-ch*0.7,1.0); o2=bpy.data.objects.new(f"trunk{i}",trunk); o2.location=(t["x"],t["y"],t["zg"]); o2.scale=(0.12+0.02*r,0.12+0.02*r,th); tc.objects.link(o2)
    print("trees placed (instanced)",len(TR))
if os.path.exists(W+"cars.json") and os.environ.get("POLISH") and not os.environ.get("NOCARS"):   # vehicles detected in the 2025 ortho
    import blender_cars as BC; print("cars placed",BC.place(json.load(open(W+"cars.json"))))
C.setup(out)
if praga: look.light_and_materials(bpy.context.scene)
if praga and os.getenv("BRECHTA")=="1":
    import praga_street
    look.prepare_pilot(bpy.context.scene)
    praga_street.main()
else:
    bpy.ops.render.render(write_still=True); print("RENDER DONE",out)
    if praga and os.getenv("PRAGA_BLEND"):
        look.save_pilot(bpy.context.scene,os.environ["PRAGA_BLEND"])
