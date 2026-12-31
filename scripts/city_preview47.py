"""Guarded previews. Run py -3.14 scripts/city_preview47.py teatr roofs_north.
Named stills from notes 48 to 52 write to output/renders. Existing comparison controls stay in the audit directories.
Legacy theatre and block names use the audit directory of note 47.
Use --version LABEL for a fresh named comparison in the working directory.
"""
import math
from pathlib import Path
import subprocess
import sys
import time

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
                    print('IMAGE missing',im.name,flush=True)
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
        def local_mesh(mesh, visible):
            return subset(mesh, lambda c, size: visible(c, size) &
                          (np.linalg.norm(c[:, :2]-p[:2], axis=1) < 1050 + (0 if size is None else size)))
        city_cull.subset = local_mesh
        original(p, *args, pad=65., **kwargs)
        bpy.data.batch_remove(ids=[o for o in bpy.data.objects if o.type == 'MESH'
                                   and o.hide_render and len(o.users_collection)
                                   and 'prototype' not in o.name and o.users == 1])

    # Discard distant geometry before site replacements allocate mesh copies.
    if '--shots' in sys.argv:
        from city_roofs48 import SHOTS
        view = sys.argv[sys.argv.index('--shots')+1]
        if view in SHOTS:
            near_eye = SHOTS[view]
            nearby(*near_eye)
            bpy.data.orphans_purge(do_recursive=True)
            city_cull.subset = subset
    city_cull.view = nearby
    runpy.run_path(str(Path(__file__).with_name('city_aerials.py')), run_name='__main__')
    raise SystemExit(0)

import psutil

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/audit47'
BLENDER = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'


def theatre_point(x, y, z):
    a = math.radians(36.3)
    c, s = math.cos(a), math.sin(a)
    return 790+c*x-s*y, 1220+s*x+c*y, z-3.89


VIEWS = {
    'theatre': ('city_teatr', (*theatre_point(59,190,93), *theatre_point(0,-23,14), 40)),
    'rear': ('city_teatr', (*theatre_point(-140,-290,142), *theatre_point(0,-60,18), 45)),
    'block': ('city_block47', (110,-995,175,178,-841,10,36)),
}


def render(view, after):
    module, eye = VIEWS[view]
    batch = 'audit50' if view.startswith('roads_') else 'audit49' if view.startswith(('zacheta','district_')) else 'audit48'
    name = view + ('_after' if after else '_before')
    if view.startswith('paryska'):
        batch = 'audit51'
    if view in ('obozowa','gdanski_east','poniatowski_west'):
        batch = 'audit52'
    if after and view in ('theatre', 'block'):
        name += '_v2'
    master = ROOT/'output/Warsaw_city_v8.blend'
    scene_path = master
    if not master.exists():
        raise FileNotFoundError(master)
    raw = OUT / (name + '_eye1.png')
    result = OUT / (name + '.png')
    if view in SHOTS:
        # Use a separate cache from the initial texture and modelling trials.
        work = ROOT / 'output' / batch
        work.mkdir(exist_ok=True, parents=True)
        version = sys.argv[sys.argv.index('--version')+1] if '--version' in sys.argv else 'final'
        if not version.isalnum():
            raise ValueError('Use an alphanumeric version')
        cache = version
        if after:
            cache = 'v8_'+version
        name += '_'+cache
        raw = work / (name + '_raw.png')
        result = ROOT / 'output/renders' / ('Warsaw_'+view+'.png') if after else work/(view+'_before.png')
        if version!='final':
            result = work/(name+'.png')
    if result.exists():
        return
    if not after:
        raise RuntimeError('This baseline predates v6 and is unavailable. Use a fresh --version label for current stills.')
    if any((p.info['name'] or '').lower() == 'blender.exe' for p in psutil.process_iter(['name'])):
        raise RuntimeError('Another Blender is running')
    start = time.monotonic()
    if not raw.exists():
        log = ROOT/'output/logs'/(batch+'_prepare_' + name + '.log')
        cmd = [sys.executable, 'scripts/ram_guard.py', str(log),
               BLENDER, '-b', str(scene_path), '--python-exit-code', '1',
               '--python', 'scripts/city_preview47.py', '--', (raw.parent/name).as_posix(), '--shots',
               view if view in SHOTS else 'eye1', '--eye1', ','.join(map(str, eye)), '--size', '1920', '--real2',
               '--fog', '1', '--ao', '.9', '--aodist', '30', '--sun', 'auto']

        if view in SHOTS:
            cache_dir = ROOT/'output/archive/view_cache'/batch
            cache_dir.mkdir(exist_ok=True,parents=True)
            scene = cache_dir / (raw.stem+'.blend')
            if not scene.exists():
                subprocess.run(cmd+['--still-scene',str(scene)],check=True,cwd=ROOT)
            if not scene.exists():
                raise RuntimeError(f'No prepared scene, check {log}')
            log = log.with_name(log.name.replace('prepare_', 'render_'))
            cmd = [sys.executable,'scripts/ram_guard.py',str(log),BLENDER,'-b',str(scene),
                   '--python-exit-code','1','--python','scripts/city_preview47.py',
                   '--','--render-local',str(raw)]
        subprocess.run(cmd, check=True, cwd=ROOT)
        if not raw.exists():
            raise RuntimeError(name + ' failed, check guard and Blender log')
    subprocess.run([sys.executable, 'scripts/city_finish.py', str(raw), str(result)], check=True, cwd=ROOT)
    print(name, round(time.monotonic()-start), 'seconds', flush=True)


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True, parents=True)
    from city_roofs48 import SHOTS
    names = sys.argv[1:]
    if '--version' in names:
        i = names.index('--version')
        del names[i:i+2]
    for view in names:
        if view in SHOTS:
            pos, target, lens = SHOTS[view]
            VIEWS[view] = ('city_roofs48', (*pos,*target,lens))
            render(view, '--baseline' not in sys.argv)
            continue
        if view == '--baseline':
            continue
        render(view, True)
