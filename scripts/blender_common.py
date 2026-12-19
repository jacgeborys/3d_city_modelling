"""Shared shot: same camera, sun and render settings for every candidate. Local coords: origin = Rondo (EPSG:2180 635477, 486738), z = ASL - 104 m."""
import bpy, math, mathutils
CAM_LOC=(-300.0,-380.0,140.0); CAM_TARGET=(10.0,20.0,40.0); LENS=24.0
import os as _os
if _os.environ.get('CAMLOC'): CAM_LOC=tuple(float(v) for v in _os.environ['CAMLOC'].split(','))
if _os.environ.get('CAMTGT'): CAM_TARGET=tuple(float(v) for v in _os.environ['CAMTGT'].split(','))
if _os.environ.get('LENS'): LENS=float(_os.environ['LENS'])
RES=tuple(int(v) for v in _os.environ.get("RES","1280,720").split(","))
def mist_comp(sc,w,start=250.0,depth=1500.0,strength=0.45,col=(0.78,0.84,0.93,1)):
    """Aerial perspective in the compositor: mix toward haze colour by the mist pass (replaces the black world volume)."""
    try:
        sc.view_layers[0].use_pass_mist=True; w.mist_settings.start=start; w.mist_settings.depth=depth; w.mist_settings.falloff='LINEAR'
        ng=bpy.data.node_groups.new("comp","CompositorNodeTree"); sc.compositing_node_group=ng
        ng.interface.new_socket("Image",in_out='OUTPUT',socket_type='NodeSocketColor')
        rl=ng.nodes.new("CompositorNodeRLayers"); rl.scene=sc; go=ng.nodes.new("NodeGroupOutput")
        m=ng.nodes.new("ShaderNodeMath"); m.operation='MULTIPLY'; m.inputs[1].default_value=strength
        mx=ng.nodes.new("ShaderNodeMix"); mx.data_type='RGBA'; mx.blend_type='MIX'
        ng.links.new(rl.outputs["Mist"],m.inputs[0]); ng.links.new(m.outputs[0],mx.inputs[0])
        ng.links.new(rl.outputs["Image"],mx.inputs[6]); mx.inputs[7].default_value=col
        ng.links.new(mx.outputs[2],go.inputs[0]); print("mist compositor on")
    except Exception as e: print("MIST COMP FAILED",e)
def lift_shadows(nt,tex_out,dst,lift=0.10,sat=0.85,val=1.0):
    """ortho has baked shadows: lift the dark end, desaturate a bit and scale brightness (val) before feeding Base Color"""
    cu=nt.nodes.new("ShaderNodeRGBCurve"); c=cu.mapping.curves[3]; c.points[0].location=(0,lift); c.points.new(0.25,0.25+lift*0.6); cu.mapping.update()
    hs=nt.nodes.new("ShaderNodeHueSaturation"); hs.inputs["Saturation"].default_value=sat; hs.inputs["Value"].default_value=val
    nt.links.new(tex_out,cu.inputs["Color"]); nt.links.new(cu.outputs[0],hs.inputs["Color"]); nt.links.new(hs.outputs[0],dst); return hs
def setup(out, samples=48):
    import os; samples=int(os.environ.get('SAMPLES',samples))
    sc=bpy.context.scene
    sc.render.engine='CYCLES'; sc.cycles.samples=samples; sc.cycles.use_denoising=True
    sc.render.resolution_x,sc.render.resolution_y=RES; sc.render.resolution_percentage=100
    sc.render.filepath=out; sc.render.image_settings.file_format='PNG'
    try:
        p=bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type='CUDA'; p.get_devices()
        for d in p.devices: d.use=(d.type=='CUDA')
        sc.cycles.device='GPU' if any(d.type=='CUDA' for d in p.devices) else 'CPU'
    except Exception as e: print("GPU setup failed",e); sc.cycles.device='CPU'
    print("device",sc.cycles.device)
    cam=bpy.data.objects.new("cam",bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera=cam
    cam.data.lens=LENS; cam.data.clip_start=1; cam.data.clip_end=5000; cam.location=CAM_LOC
    d=mathutils.Vector(CAM_TARGET)-mathutils.Vector(CAM_LOC); cam.rotation_euler=d.to_track_quat('-Z','Y').to_euler()
    w=bpy.data.worlds.new("w"); w.use_nodes=True; sc.world=w; nt=w.node_tree; nt.nodes.clear()
    sky=nt.nodes.new("ShaderNodeTexSky"); sky.sky_type='MULTIPLE_SCATTERING'; sky.sun_elevation=math.radians(48); sky.sun_rotation=math.radians(-30); sky.sun_size=math.radians(0.6); sky.sun_intensity=0.6
    bg=nt.nodes.new("ShaderNodeBackground"); o=nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(sky.outputs[0],bg.inputs[0]); nt.links.new(bg.outputs[0],o.inputs[0])
    try: sc.view_settings.view_transform='AgX'
    except Exception: pass
    sc.view_settings.exposure=-2.4
    if _os.environ.get('FAST'):
        sc.render.resolution_percentage=75; sc.cycles.samples=int(os.environ.get('SAMPLES',12))
    if _os.environ.get('POLISH'):
        sky.sun_size=math.radians(float(_os.environ.get('SUNSIZE',3.0))); sky.sun_intensity=0.5; sc.view_settings.exposure=float(_os.environ.get('EXPO',-2.5)); sky.sun_elevation=math.radians(40)
        try: sc.view_settings.look='AgX - Medium High Contrast'
        except Exception as e: print("look",e)
        sc.cycles.max_bounces=6; sc.cycles.diffuse_bounces=3; sc.cycles.glossy_bounces=2; sc.cycles.transparent_max_bounces=16
        if _os.environ.get('HAZE'):   # world volume: renders black in Cycles here - kept only for experiments
            vs=nt.nodes.new("ShaderNodeVolumeScatter"); vs.inputs["Density"].default_value=float(_os.environ['HAZE']); nt.links.new(vs.outputs[0],o.inputs["Volume"])
        mist_comp(sc,w)
        import bmesh as _bm; _b=_bm.new(); _R=4500.0; _r=349.0   # far ground: 9 km plane with a hole over the data box (terrain dips below it otherwise)
        _o=[_b.verts.new(v) for v in ((-_R,-_R,-0.6),(_R,-_R,-0.6),(_R,_R,-0.6),(-_R,_R,-0.6))]; _i=[_b.verts.new(v) for v in ((-_r,-_r,-0.6),(_r,-_r,-0.6),(_r,_r,-0.6),(-_r,_r,-0.6))]
        for k in range(4): _b.faces.new([_o[k],_o[(k+1)%4],_i[(k+1)%4],_i[k]])
        _me=bpy.data.meshes.new("far_ground"); _b.to_mesh(_me); _b.free(); gp=bpy.data.objects.new("far_ground",_me); sc.collection.objects.link(gp); gm=bpy.data.materials.new("far_ground"); gm.use_nodes=True
        gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value=(0.20,0.23,0.16,1); gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value=1.0; gp.data.materials.append(gm)
