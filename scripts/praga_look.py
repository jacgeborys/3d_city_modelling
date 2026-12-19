"""Opt-in Praga pilot. All horizontal dimensions and heights in metres."""
import os
import math
import random

import bpy
import numpy as np
from mathutils import Vector

import blender_facades as fac

flat = []


def check(name):
    if name != "zol" or not all(os.getenv(k) for k in ("PROC", "REG", "POLISH")):
        raise ValueError("PRAGA=1 requires zol and PROC=REG=POLISH=1")


def signature(poly):
    # Identical consecutive outlines otherwise leave slabs across the window reveals.
    return frozenset(map(tuple, poly["ext"])), frozenset(
        frozenset(map(tuple, h)) for h in poly["holes"])


def covered_by_next(levels, i):
    if i + 1 == len(levels) or abs(levels[i+1]["z0"] - levels[i]["z1"]) > .01:
        return set()
    return {signature(p) for p in levels[i+1]["polys"]}


def reviewed_decks(levels, folder):
    """Two flat roofs verified on the ortho. Guard against changed input slices."""
    pts = np.load(folder+"bld_pts.npy", mmap_mode="r")
    lower, = (s for s in levels if abs(s["z1"]-15.0) < .01)
    upper, = (s for s in levels if abs(s["z1"]-16.5) < .01)
    for x, y, base, tip, n in [
        (-26, 29, [-44.59,43.13], [-38.7,45.34], 23),
        (57, 27, [55.39,18.14], [39.67,46.25], 27),
    ]:
        deck, = (p for p in lower["polys"] if p["ext"][0] == base)
        cap, = (p for p in upper["polys"] if p["ext"][0] == tip and len(p["ext"]) == n)
        heights = pts[(abs(pts[:,0]-x)<4) & (abs(pts[:,1]-y)<4), 2]
        if len(heights) < 100 or not 15 < np.median(heights) < 16.5:
            raise ValueError("Check LiDAR coverage over reviewed roof")
        deck["deck_z"] = float(np.median(heights))
        upper["polys"].remove(cap)
        print("Reviewed deck", x, y, len(heights), "returns", deck["deck_z"], flush=True)


def register_roofs(bm, faces):
    # Empirical relief displacement estimated from the central block and neighbours.
    # This is local to one source frame. Fade the correction near mosaic seams.
    uv = bm.loops.layers.uv.verify()
    for f in faces:
        for loop in f.loops:
            x, y, z = loop.vert.co
            w = max(0, min(1, (140-abs(x))/55, (155-abs(y))/55))
            loop[uv].uv = ((350+x+w*z*(.374+x/760))/700,
                           (350+y+w*z*(.176+y/760))/700)


def flat_roof(poly, z):
    if z > 7 and all(max(abs(x),abs(y)) < 150 for x,y in poly["ext"]):
        flat.append((poly, z))


def local(a, b, normal):
    o = Vector((*a, 0))
    u = (Vector((*b, 0))-o).normalized()
    n = Vector((*normal, 0))
    return lambda t, z, depth=0: o + u*t + Vector((0,0,z)) - n*depth


def rooftop_details(builder, folder):
    """Fit rectangular vent runs to elevated returns on flat roofs, in roof axes."""
    pts = np.load(folder+"bld_pts.npy", mmap_mode="r")
    pts = pts[(abs(pts[:,0])<150) & (abs(pts[:,1])<150)]
    count = 0
    for poly, z in flat:
        ring = np.array(poly["ext"])
        edges = np.roll(ring, -1, axis=0) - ring
        lens = np.linalg.norm(edges,axis=1)
        if max(lens)<10:
            continue
        i = lens.argmax()
        u = edges[i]/lens[i]
        n = np.array([-u[1],u[0]])
        a = ring[i]
        candidate = pts[(pts[:,2]>z+.16) & (pts[:,2]<z+1.6) &
                        (pts[:,:2]>ring.min(axis=0)).all(axis=1) &
                        (pts[:,:2]<ring.max(axis=0)).all(axis=1)]
        if len(candidate)<10:
            continue
        x,y,h = candidate.T
        inside = np.zeros(len(x), bool)
        for boundary in [poly["ext"]]+poly["holes"]:
            for (x0,y0),(x1,y1) in zip(boundary,boundary[1:]+boundary[:1]):
                if y1!=y0:
                    inside ^= ((y0>y)!=(y1>y)) & (x < x0+(y-y0)*(x1-x0)/(y1-y0))
        data = np.column_stack(((candidate[inside,:2]-a)@np.column_stack((u,n)), h[inside]))
        bins = {}
        for j,key in enumerate(np.floor(data[:,:2]/.42).astype(int)):
            bins.setdefault(tuple(key), []).append(j)
        P = local(a, a+u, n)
        while bins:
            first, idx = bins.popitem()
            stack = [first]
            while stack:
                k,l = stack.pop()
                for key in ((k+1,l),(k-1,l),(k,l+1),(k,l-1)):
                    if key in bins:
                        stack.append(key)
                        idx.extend(bins.pop(key))
            if len(idx)<6:
                continue
            cloud = data[idx]
            lo,hi = np.percentile(cloud[:,:2],[3,97],axis=0)
            if max(hi-lo)>7 or min(hi-lo)>1.4:
                continue
            t0,d0 = lo-.1
            t1,d1 = hi+.1
            top = np.median(cloud[:,2])
            builder.box(P,t0,t1,z-.02,top,d0,d1,4,(.22,.215,.20))
            builder.box(P,t0-.06,t1+.06,top,top+.08,d0-.06,d1+.06,4,(.09,.10,.11))
            count += 1
    print("LiDAR rooftop clusters",count)


METAL = (.088,.09,.087)
IVORY = (.65,.64,.56)


class DetailBuilder(fac.Builder):
    def wall(self, rec, za, zt, party=False):
        a,b = rec["p"]
        P = local(a,b,rec["n"])
        if os.getenv("BRECHTA")=="1" and not party and za<1 and zt>13:
            import praga_bays
            pattern=praga_bays.fit(rec)
            if pattern:
                nw,nb=praga_bays.build(P,rec,za,zt,pattern)
                self.nwin+=nw
                self.nbal+=nb
                return
        if (rec.get("bid")==23 and math.dist(a,(53.49,-3.58))<.1
                and math.dist(b,(-7.46,-52.97))<.1 and za<1 and zt>18 and not party):
            detail=DetailBuilder()
            detail.loggias(P,rec,za,zt)
            wall=detail.finish("Praga | southeast loggias")
            wall["source"]="MGGP AERO, Warsaw 2022 N mosaic + 2025 LiDAR. Inferred bays and illustrative finishes."
            self.nwin+=detail.nwin
            self.nbal+=detail.nbal
            print("Praga measured wall", rec["key"],za,zt)
            return
        super().wall(rec,za,zt,party)
        if party or zt-za<7 or math.hypot(*a)>130:
            return
        # Narrow metal caps break up the bright solid balcony fronts.
        for t0,t1,dep,_,_,levels in (v for v in rec.get("balconies",[]) if len(v)==6):
            dep=min(dep,1.6)
            for level in levels:
                z=rec["zb"]+level
                if za<=z and z+1<zt+.5:
                    self.box(P,t0,t1,z+1,z+1.055,dep-.095,dep+.025,4,METAL)
        L = math.dist(a,b)
        if L>10:
            self.box(P,.18,.29,za,zt-.13,.015,.125,4,(.24,.24,.22))

    def loggias(self,P,rec,za,zt):
        """One surveyed rhythm. Recess depth, joinery, furnishings and finishes inferred."""
        L = rec["L"]
        rng = random.Random(231)
        wall = fac.photo2albedo(rec["bands"][0][2])
        stone = tuple(.77*c for c in wall)
        def panel(a,b,z,h,d,mat=0,color=wall):
            if b-a>.001 and h-z>.001:
                self.quad([P(a,z,d),P(b,z,d),P(b,h,d),P(a,h,d)],mat,color,rng.random())

        def joinery(a,b,z,h,d,panes):
            panel(a,b,z,h,d,1)
            for j in range(panes+1):
                t=a+.034+(b-a-.068)*j/panes
                panel(t-.034,t+.034,z,h,d-.035,2)
            for f in (z,h-.075):
                panel(a,b,f,f+.075,d-.037,2)
            if rng.random()<.45:
                fabric=rng.choice([(.32,.28,.21),(.21,.22,.21),(.42,.42,.39),(.20,.15,.11)])
                panel(a+.07,b-.07,h-rng.uniform(.25,1.15),h-.075,d-.01,4,fabric)
            self.nwin+=1

        def rail(a,b,f,outer,side):
            self.box(P,a,b,f+.985,f+1.04,outer-.055,outer+.015,4,METAL)
            if side:
                for t in (a,b-.045):
                    self.box(P,t,t+.045,f+.985,f+1.04,0,outer,4,METAL)
                    self.box(P,t,t+.045,f+.10,f+.88,0,outer,4,stone)
            shade=rng.choice([(.38,.31,.23),(.25,.215,.175),(.32,.27,.21),(.40,.37,.31)])
            panel(a+.035,b-.035,f+.12,f+.875,-outer,4,shade)
            for t in (a+.04,(a+b)/2,b-.04):
                self.box(P,t-.023,t+.023,f,f+1,outer-.05,outer+.02,4,METAL)
            for i in range(6):
                panel(a,b,f+.12+i*.125,f+.137+i*.125,-outer-.006,4,METAL)
            if rng.random()<.29:
                t=rng.uniform(a+.13,b-.9)
                self.box(P,t,t+.72,f+.84,f+1.04,outer,outer+.19,4,(.31,.10,.052))
                for j in range(6):
                    k=t+j*.116
                    self.box(P,k,k+.138,f+1.04,f+rng.uniform(1.11,1.29),outer-.025,outer+.20,4,(.052,.105,.023))
            self.nbal+=1

        # Five narrow projecting stacks from the point cloud. Double loggias and
        # bathroom windows calibrated against the N mosaic (see project notes).
        bays=[]
        for c in (9.46,24.56,39.75,54.95,70.0):
            bays.extend([(c-3.15,c-1.68,"small"),(c-.88,c+.88,"balcony")])
            for mid in (c-7.06,c+4.03):
                if mid+1.82<72:
                    bays.append((mid-1.82,mid+1.82,"wide"))
        bays.sort()
        base=rec["zb"]+1.07
        step=3.045
        panel(0,L,za,base,0,0,stone)
        for i in range(5):
            f=base+i*step
            top=f+step
            last=0
            for a,b,kind in bays:
                panel(last,a,f,top,0)
                last=b
                deep=kind=="wide" and i>0
                low=f+(.06 if deep or kind=="balcony" else .85)
                high=f+(2.77 if deep else 2.45)
                depth=1.48 if deep else .22
                panel(a,b,f,low,0)
                panel(a,b,high,top,0)
                for t in (a,b):
                    self.quad([P(t,low),P(t,high),P(t,high,depth),P(t,low,depth)],0,stone)
                for z in (low,high):
                    self.quad([P(a,z),P(b,z),P(b,z,depth),P(a,z,depth)],0,stone)
                if deep:
                    panel(a,b,low,high,depth,0,stone)
                    joinery(a+.15,b-.2,low+.02,low+2.32,depth-.04,4)
                    rail(a,b,low,.02,False)
                else:
                    joinery(a,b,low,high,depth,4 if kind=="wide" else 2)
                    if kind=="balcony":
                        self.box(P,a-.09,b+.09,f-.115,low,0,1.08,4,stone)
                        rail(a-.09,b+.09,low,1.08,True)
                        if i==4:
                            self.box(P,a-.12,b+.12,high+.05,high+.13,0,1.16,4,METAL)
                    else:
                        self.box(P,a-.05,b+.05,low-.065,low,-.05,.11,4,IVORY)
            panel(last,L,f,top,0)
            self.box(P,0,71.5,top-.12,top,-.015,.043,4,IVORY)
        panel(0,L,base+5*step,zt,0)
        self.box(P,0,L,zt-.24,zt+.13,-.27,.1,4,stone)
        self.box(P,0,L,zt+.13,zt+.195,-.32,.15,4,METAL)
        for t in (4.72,35.18,65.62):
            self.box(P,t-.07,t+.07,za,zt-.15,.025,.165,4,(.21,.22,.22))


def light_and_materials(sc):
    sky = next(n for n in sc.world.node_tree.nodes if n.type=="TEX_SKY")
    sky.sun_disc = False
    sky.sun_elevation = math.radians(26)
    sky.sun_rotation = math.radians(-145)
    sun = bpy.data.lights.new("Low sun","SUN")
    sun.energy = float(os.getenv("SUNPOWER","23"))
    sun.angle = math.radians(1.3)
    sun.color = (1,.81,.60)
    ob = bpy.data.objects.new("Morning",sun)
    sc.collection.objects.link(ob)
    ob.rotation_euler = Vector((-.98,.22,-.49)).to_track_quat("-Z","Y").to_euler()
    sc.view_settings.exposure = float(os.getenv("EXPO","-2.32"))
    nt=sc.world.node_tree
    bg=next(n for n in nt.nodes if n.type=="BACKGROUND")
    tint=nt.nodes.new("ShaderNodeMix")
    tint.data_type="RGBA"
    tint.blend_type="MULTIPLY"
    tint.inputs[0].default_value=1
    tint.inputs[7].default_value=(1,.92,.79,1)
    nt.links.new(sky.outputs[0],tint.inputs[6])
    nt.links.new(tint.outputs[2],bg.inputs[0])
    sc.cycles.sample_clamp_indirect=7
    sc.world.mist_settings.start=65
    sc.world.mist_settings.depth=530
    for node in sc.compositing_node_group.nodes:
        if node.type=="MIX":
            node.inputs[7].default_value=(1.34,1.52,1.74,1)
    for name in ("ortho","roof","facade","glass_proc"):
        nt=bpy.data.materials[name].node_tree
        bs=nt.nodes["Principled BSDF"]
        if name=="glass_proc":
            bs.inputs["Roughness"].default_value=.105
            ramp=next(n for n in nt.nodes if n.type=="VALTORGB").color_ramp
            ramp.elements[-1].color=(.31,.27,.21,1)
            ramp.elements[0].color=(.012,.025,.036,1)
            continue
        if name=="facade":
            mr=next(n for n in nt.nodes if n.type=="MAP_RANGE")
            mr.inputs["To Min"].default_value=.67
            mr.inputs["To Max"].default_value=1.11
            continue
        ground=name=="ortho"
        hs=next(n for n in nt.nodes if n.type=="HUE_SAT")
        hs.inputs["Value"].default_value=float(os.getenv("GROUNDVAL",.55) if ground else os.getenv("ROOFVAL",.42))
        hs.inputs["Saturation"].default_value=1.18 if ground else 1.15
        cu=next(n for n in nt.nodes if n.type=="CURVE_RGB")
        curve=cu.mapping.curves[3]
        curve.points[0].location=(0,.043 if ground else .01)
        curve.points[1].location=(.25,.285 if ground else .22)
        if ground:
            curve.points.new(.075,.175)
        cu.mapping.update()
        if ground:
            bp=next(n for n in nt.nodes if n.type=="BUMP")
            bp.inputs["Distance"].default_value=.016
            bp.inputs["Strength"].default_value=.35
        else:
            bs.inputs["Roughness"].default_value=.86
            bs.inputs["Specular IOR Level"].default_value=.2


def save_pilot(sc, path):
    """Keep the texture embedded, use a separate path for subsequent F12 outputs."""
    if os.path.exists(path):
        raise FileExistsError("Choose an unused PRAGA_BLEND path: "+path)
    prepare_pilot(sc)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(path),compress=True)


def prepare_pilot(sc):
    sc.camera.name="Praga | overview"
    closer=sc.camera.copy()
    closer.data=sc.camera.data.copy()
    sc.collection.objects.link(closer)
    closer.name="Praga | balcony detail"
    closer.location=(-9,-91,37)
    closer.rotation_euler=(Vector((18,-26,11))-closer.location).to_track_quat("-Z","Y").to_euler()
    closer.data.lens=48
    sc["source"]="GUGiK 2025 LiDAR and ortho, BDOT10k footprints, Warsaw oblique imagery 2022 (MGGP AERO)"
    sc["coordinates"]="EPSG:2180 local origin X 638802 Y 490355 Z 84.192 m"
    sc["scope"]="Visual study. Loggias fitted on one wall. Other windows mostly procedural. See README.md."
    for img in bpy.data.images:
        if img.source=="FILE" and img.users and not img.packed_file:
            img.pack()
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                view=area.spaces.active
                view.region_3d.view_perspective="CAMERA"
                view.overlay.show_overlays=False
                view.clip_end=1600
    bpy.ops.object.select_all(action="DESELECT")
    sc.render.filepath="//renders/praga_working.png"
