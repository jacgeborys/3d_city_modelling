"""py -3.14 scripts/city_preview47.py theatre block (prepared city, separate stills)."""
import math
from pathlib import Path
import subprocess
import sys
import time

if 'bpy' in sys.modules or Path(sys.executable).stem.lower() == 'blender':
    import bpy
    import runpy
    import numpy as np
    sys.path.insert(0, str(Path(__file__).parent))
    import city_cull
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
    name = view + ('_after' if after else '_before')
    if after and view in ('theatre', 'block'):
        name += '_v2'
    raw = OUT / (name + '_eye1.png')
    result = OUT / (name + '.png')
    if result.exists():
        return
    if any((p.info['name'] or '').lower() == 'blender.exe' for p in psutil.process_iter(['name'])):
        raise RuntimeError('Another Blender is running')
    start = time.monotonic()
    if not raw.exists():
        cmd = [sys.executable, 'scripts/ram_guard.py', 'output/logs/audit47_local_'+name+'.log',
               BLENDER, '-b', str(ROOT/'output/t_city.blend'), '--python-exit-code', '1',
               '--python', 'scripts/city_preview47.py', '--', (OUT/name).as_posix(), '--shots',
               'eye1', '--eye1', ','.join(map(str, eye)), '--size', '1920', '--real2',
               '--fog', '1', '--ao', '.9', '--aodist', '30', '--sun', 'auto']
        if after:
            cmd.extend(['--try', module])
        subprocess.run(cmd, check=True, cwd=ROOT)
        if not raw.exists():
            raise RuntimeError(name + ' failed, check guard and Blender log')
    subprocess.run([sys.executable, 'scripts/city_finish.py', str(raw), str(result)], check=True, cwd=ROOT)
    print(name, round(time.monotonic()-start), 'seconds', flush=True)


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True, parents=True)
    for view in sys.argv[1:]:
        for after in (False, True):
            render(view, after)
