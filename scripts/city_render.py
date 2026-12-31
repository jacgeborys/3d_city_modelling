"""Refresh Warsaw stills sequentially from the current Blender scene."""
import argparse
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psutil
from PIL import Image, ImageStat
from city_project import ROOT, SCRIPTS, OUTPUT, MASTER, RENDERS, LOGS, STATE, BLENDER
from city_views import SHOTS

WORKER = SCRIPTS / 'city_render_worker.py'
STATUS = STATE / 'renders.json'


def guarded(stage, view, scene, args):
    log = LOGS / f'{stage}_{view}.log'
    flags = ['--disable-depsgraph-on-file-load'] if stage == 'prepare' else []
    cmd = [sys.executable, SCRIPTS/'ram_guard.py', log, BLENDER, '-b', '--factory-startup',
           *flags, scene, '--python-exit-code', '1', '--python', WORKER, '--', *args]
    subprocess.run(cmd, check=True, cwd=ROOT)


def validate(path):
    with Image.open(path) as im:
        im.load()
        if im.size != (1920,1080) or ImageStat.Stat(im.convert('L')).stddev[0] < 8:
            raise ValueError(f'Invalid render {path}')


def render(view):
    if any((p.info['name'] or '').lower() == 'blender.exe' for p in psutil.process_iter(['name'])):
        raise RuntimeError('Another Blender is running')
    fog = '.45' if view in ('east','west','north','south') else '.8' if view=='overview' else '1'
    with tempfile.TemporaryDirectory(prefix='preview_', dir=OUTPUT) as tmp:
        work = Path(tmp)
        scene, raw, finished = work/'view.blend', work/'raw.png', work/'finished.png'
        guarded('prepare', view, MASTER, [str(work/view), '--shots', view, '--size', '1920',
                '--real2', '--fog', fog, '--ao', '.85', '--aodist', '30', '--sun', 'auto',
                '--still-scene', scene])
        if not scene.is_file():
            raise RuntimeError(f'Preparation failed. See {LOGS}/prepare_{view}.log')
        guarded('render', view, scene, ['--render-local', raw])
        if not raw.is_file():
            raise RuntimeError(f'Render failed. See {LOGS}/render_{view}.log')
        subprocess.run([sys.executable, SCRIPTS/'city_finish.py', raw, finished], check=True, cwd=ROOT)
        validate(finished)
        finished.replace(RENDERS / f'Warsaw_{view}.png')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('views', nargs='*')
    parser.add_argument('--all', action='store_true', help='Use every published PNG camera')
    parser.add_argument('--refresh', action='store_true', help='Refresh even if already current')
    parser.add_argument('--list', action='store_true', help='Show the selected cameras and exit')
    args = parser.parse_args()
    names = list(dict.fromkeys(args.views))
    if args.all:
        names = [p.stem[7:] for p in sorted(RENDERS.glob('Warsaw_*.png'))]
    if not names or not set(names)<=SHOTS.keys():
        parser.error('Supply --all or valid camera names. Unknown: '+str(set(names)-SHOTS.keys()))
    if args.list:
        print(' '.join(names))
        return
    for folder in (LOGS, STATE, RENDERS):
        folder.mkdir(parents=True,exist_ok=True)
    if not MASTER.is_file() or not BLENDER.is_file():
        raise FileNotFoundError(f'Check {MASTER} and {BLENDER}')
    stamp = max(p.stat().st_mtime_ns for p in (MASTER, WORKER, Path(__file__), SCRIPTS/'city_views.py',
                SCRIPTS/'city_aerials.py', SCRIPTS/'city_finish.py', SCRIPTS/'city_roofs48.py'))
    status = json.loads(STATUS.read_text()) if STATUS.exists() else {}
    failures = []
    for i,name in enumerate(names,1):
        result = RENDERS / f'Warsaw_{name}.png'
        if not args.refresh and result.exists() and status.get(name,{}).get('stamp')==stamp:
            continue
        start = time.monotonic()
        try:
            render(name)
        except (RuntimeError, ValueError, OSError, subprocess.CalledProcessError) as err:
            print(f'FAILED {name} {err}',flush=True)
            failures.append(name)
            status.pop(name,None)
        else:
            elapsed = round(time.monotonic()-start)
            status[name] = dict(stamp=stamp,seconds=elapsed,bytes=result.stat().st_size)
            print(f'{i}/{len(names)} {name} {elapsed}s',flush=True)
        temp = STATUS.with_suffix('.tmp')
        temp.write_text(json.dumps(status,indent=2))
        temp.replace(STATUS)
        if len(failures)>=3:
            break
    if failures:
        raise SystemExit('Retry after checking the logs: '+', '.join(failures))


if __name__ == '__main__':
    main()
