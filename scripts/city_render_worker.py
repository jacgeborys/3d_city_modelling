"""Blender-only scene preparation and rendering for city_render.py."""
import sys
from pathlib import Path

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
                if np.linalg.norm(bounds.mean(0)[:2]-p[:2]) > 1550 + np.linalg.norm(np.ptp(bounds,axis=0))/2:
                    o.hide_render = True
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
