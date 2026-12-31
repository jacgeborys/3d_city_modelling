"""Progress and validation for the one-scene Warsaw still workflow."""
import argparse
import hashlib
import json
import statistics
from pathlib import Path

from city_project import MASTER, OUTPUT, RENDERS, ROOT, STATE
from city_render import WORKER, validate
from city_views import SHOTS


def summary(verify=False):
    status_path = STATE/'renders.json'
    status = json.loads(status_path.read_text()) if status_path.exists() else {}
    shots = {p.stem[7:]:p for p in RENDERS.glob('Warsaw_*.png')}
    inputs = [MASTER, WORKER, *(ROOT/'scripts'/name for name in (
        'city_render.py','city_aerials.py','city_views.py','city_finish.py','city_roofs48.py'))]
    stamp = max(p.stat().st_mtime_ns for p in inputs)
    done = {name:status[name] for name,p in shots.items()
            if status.get(name,{}).get('stamp')==stamp and status[name]['bytes']==p.stat().st_size}
    todo = sorted(shots.keys()-done.keys())
    elapsed = [s['seconds'] for s in done.values()]
    eta = round(statistics.mean(elapsed)*len(todo)/60,1) if elapsed else None
    print(f'{len(done)}/{len(shots)} current. Estimated remaining minutes: {eta}')
    if todo:
        print('Pending:',', '.join(todo[:8]),'…' if len(todo)>8 else '')
    if not verify:
        return
    masters = list(OUTPUT.glob('*.blend*'))
    if masters!=[MASTER]:
        raise RuntimeError(f'Unexpected top-level scenes: {masters}')
    reference = json.loads((STATE/'verified.json').read_text())
    with MASTER.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=reference['sha256']:
            raise RuntimeError('Master changed since the last Blender check')
    if not shots or shots.keys()-SHOTS.keys() or status.keys()-shots.keys():
        raise RuntimeError('The published images, render log and camera registry disagree')
    for path in shots.values():
        validate(path)
    print(f"Master checksum and {len(shots)} full-resolution PNGs verified")
    if todo:
        raise SystemExit('Some images still need a refresh')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify',action='store_true')
    summary(parser.parse_args().verify)
