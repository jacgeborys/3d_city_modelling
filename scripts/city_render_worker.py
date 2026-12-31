"""Blender-only scene preparation and rendering for city_render.py."""
import sys
from pathlib import Path


def distant_look(scene):
    """High cameras: quieter distant windows, clearer air and a stronger sun, in memory."""
    import bpy
    scene.eevee.taa_render_samples = 48
    # Windows of one or two pixels average to grey noise. Fade them and their reflections.
    for material in bpy.data.materials:
        if not material.name.startswith('City | facade') or not material.node_tree:
            continue
        tree = material.node_tree
        shader = next(q for q in tree.nodes if q.type == 'BSDF_PRINCIPLED')
        fade = tree.nodes.new('ShaderNodeMapRange')
        for key, value in (('From Min', 700), ('From Max', 1800), ('To Min', 1), ('To Max', .45)):
            fade.inputs[key].default_value = value
        tree.links.new(tree.nodes.new('ShaderNodeCameraData').outputs['View Distance'], fade.inputs['Value'])
        mix = shader.inputs['Base Color'].links[0].from_node
        for socket in (next(q for q in mix.inputs if q.name == 'Factor' and q.is_linked), shader.inputs['Metallic']):
            damp = tree.nodes.new('ShaderNodeMath')
            damp.operation = 'MULTIPLY'
            tree.links.new(socket.links[0].from_socket, damp.inputs[0])
            tree.links.new(fade.outputs[0], damp.inputs[1])
            tree.links.new(damp.outputs[0], socket)
    nodes = scene.compositing_node_group.nodes
    nodes['shade'].outputs[0].default_value = 0
    for key, most in (('thin', .000036), ('ground', .000066)):
        haze = nodes[key].outputs[0]
        haze.default_value = min(haze.default_value, most)
    next(o for o in scene.objects if o.type == 'LIGHT').data.energy *= 1.18
    scene.world.node_tree.nodes['Background'].inputs[1].default_value *= .85


if '--render-local' in sys.argv:
    import bpy
    scene = bpy.context.scene
    bpy.context.preferences.system.gl_texture_limit = 'CLAMP_8192'
    for im in bpy.data.images:
        if im.source == 'FILE' and im.users and not im.packed_file and im.filepath:
            path = Path(bpy.path.abspath(im.filepath))
            if not path.exists():
                source = Path(__file__).resolve().parents[1]/'output'
                candidate = source/im.filepath[2:]
                if im.filepath.startswith('//') and candidate.exists():
                    im.filepath = str(candidate.resolve())
                else:
                    raise FileNotFoundError(path)
    if scene.camera.location.z > 150:
        # Full-size aerial photos fill the RAM. High cameras use cached copies.
        cache = Path(__file__).resolve().parents[1]/'data/work/city/current/textures'
        cache.mkdir(parents=True, exist_ok=True)
        limit = 4096 if scene.camera.location.z > 250 else 6000
        for im in bpy.data.images:
            if im.source != 'FILE' or not im.users or im.packed_file or im.is_float or max(im.size) <= limit:
                continue
            source = Path(bpy.path.abspath(im.filepath))
            small = cache/f'{source.stem}_{source.stat().st_mtime_ns}_{limit}{source.suffix}'
            if not small.exists():
                ratio = limit/max(im.size)
                im.scale(round(im.size[0]*ratio), round(im.size[1]*ratio))
                im.save(filepath=str(small), quality=95)
            space = im.colorspace_settings.name
            im.filepath = str(small)
            im.reload()
            im.colorspace_settings.name = space
        distant_look(scene)
    scene.render.filepath = sys.argv[sys.argv.index('--render-local')+1]
    bpy.ops.render.render(write_still=True)
    raise SystemExit(0)

if 'bpy' in sys.modules or Path(sys.executable).stem.lower() == 'blender':
    import bpy
    import runpy
    import numpy as np
    sys.path.insert(0, str(Path(__file__).parent))
    import city_cull, city_master50
    city_master50.strip_runtime()
    original = city_cull.view
    subset = city_cull.subset

    def simplify(ob, eye, aim, lens):
        """Merge distant ground points closer than about 1.5 pixels. Points only merge, so no holes open."""
        mesh = ob.data
        if ob.get('simple'):
            return
        if len(mesh.loops) == 4*len(mesh.polygons):
            # Quads fold when points merge, so split them first.
            quads = city_cull.get(mesh.loops, 'vertex_index', 1, np.int32).reshape(-1, 4)
            slot = np.repeat(city_cull.get(mesh.polygons, 'material_index', 1, np.int32), 2)
            new = bpy.data.meshes.new(mesh.name)
            new.vertices.add(len(mesh.vertices))
            new.vertices.foreach_set('co', city_cull.get(mesh.vertices, 'co', 3, np.float32).ravel())
            new.loops.add(6*len(quads))
            new.loops.foreach_set('vertex_index', quads[:, [0, 1, 2, 0, 2, 3]].ravel())
            new.polygons.add(2*len(quads))
            new.polygons.foreach_set('loop_start', np.arange(0, 6*len(quads), 3, dtype=np.int32))
            new.polygons.foreach_set('material_index', slot)
            for material in mesh.materials:
                new.materials.append(material)
            mesh = new
        if len(mesh.loops) != 3*len(mesh.polygons):
            print('GROUND kept as is', ob.name, flush=True)
            return
        ob['simple'] = True
        v = city_cull.get(mesh.vertices, 'co', 3, np.float32)
        loops = city_cull.get(mesh.loops, 'vertex_index', 1, np.int32)
        world = v @ np.array(ob.matrix_world)[:3, :3].T + np.array(ob.matrix_world)[:3, 3]
        d = world[:, :2]-np.array(eye[:2])
        dist = np.hypot(*d.T)
        ahead = np.array(aim[:2], float)-np.array(eye[:2])
        ahead /= max(np.linalg.norm(ahead), 1e-6)
        along, across = d @ ahead, np.abs(d[:, 0]*ahead[1]-d[:, 1]*ahead[0])
        # Steep views see a wider strip near the camera, covered by the 600 m margin.
        outside = (along < -600) | (across > np.maximum(along, 0)*18/lens*1.25+600)
        pixel = dist*36/lens/1920
        cell = np.exp2(np.floor(np.log2(np.maximum(pixel*1.5, .5))))
        cell[outside] = 16
        fixed = (dist < 1200) & ~outside
        if ob.name.startswith('Street |'):
            lo, hi = world[:, :2].min(0), world[:, :2].max(0)
            fixed |= ((world[:, :2]-lo < .3) | (hi-world[:, :2] < .3)).any(1)
        key = np.c_[np.floor(world[:, :2]/cell[:, None]), cell].astype(np.int64)
        key = (key[:, 0]+2**20)*2**27+(key[:, 1]+2**20)*2**5+key[:, 2]
        key[fixed] = -1-np.flatnonzero(fixed)
        _, first, inverse = np.unique(key, return_index=True, return_inverse=True)
        loops = first[inverse][loops].astype(np.int32)
        a, b, c = loops.reshape(-1, 3).T
        keep = (a != b) & (b != c) & (a != c)
        mesh.loops.foreach_set('vertex_index', loops)
        ob.data, before, after = subset(mesh, lambda centre, size: keep)
        print('GROUND', ob.name, before, after, flush=True)

    def nearby(p, *args, **kwargs):
        bpy.context.view_layer.update()
        # A long view can include much of the city. Keep all building shells.
        # Omit distant detail meshes and instances below useful screen size.
        limits = {}
        for ob in bpy.context.scene.objects:
            if ob.type != 'MESH':
                continue
            limit = {'City | detail boxes': 1250, 'City | trim': 1800,
                     'City | lamps': 1100, 'Real | roof edges': 2000,
                     'Real | roof plant': 1800}.get(ob.name)
            if ob.name.startswith('Real | trees'):
                limit = 3800
            if limit:
                limits[ob.data.name] = limit
        def local_mesh(mesh, visible):
            radius = 1050 if view in LOCAL else limits.get(mesh.name)
            if radius is None:
                return subset(mesh, visible)
            return subset(mesh, lambda c, size: visible(c, size) &
                          (np.linalg.norm(c[:, :2]-p[:2], axis=1) < radius + (0 if size is None else size)))
        city_cull.subset = local_mesh
        original(p, *args, pad=65. if view in LOCAL else 145., **kwargs)
        if view not in LOCAL:
            for o in bpy.context.scene.objects:
                if o.type!='MESH' or not o.name.startswith('Street |'):
                    continue
                from mathutils import Vector
                bounds = np.array([o.matrix_world @ Vector(q) for q in o.bound_box])
                if o.name.startswith('Street | ground'):
                    # It replaces the cut-out city ground: hiding it shows the sky.
                    simplify(o, p, *args[:2])
                elif 'shrubs' in o.name and 'prototype' not in o.name and p[2] > 250:
                    o.hide_render = True      # about a pixel or less from this height
                elif np.linalg.norm(bounds.mean(0)[:2]-p[:2]) > 1550 + np.linalg.norm(np.ptp(bounds,axis=0))/2:
                    o.hide_render = True
            simplify(bpy.data.objects['City | ground'], p, *args[:2])
        bpy.data.batch_remove(ids=[o for o in bpy.data.objects if o.type == 'MESH'
                                   and o.hide_render and len(o.users_collection)
                                   and 'prototype' not in o.name and o.users == 1])

    # Discard distant geometry before site replacements allocate mesh copies.
    if '--shots' in sys.argv:
        from city_views import SHOTS, LOCAL
        view = sys.argv[sys.argv.index('--shots')+1]
        if view in SHOTS:
            near_eye = SHOTS[view]
            nearby(*near_eye)
            bpy.data.orphans_purge(do_recursive=True)
            city_cull.subset = subset
    city_cull.view = nearby
    runpy.run_path(str(Path(__file__).with_name('city_aerials.py')), run_name='__main__')
    raise SystemExit(0)
