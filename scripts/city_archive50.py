"""Inventory or reversibly archive superseded output scenes. Originals retain their paths in the manifest."""
from pathlib import Path
import hashlib
import json
import sys

BASE = Path(__file__).resolve().parents[1]/'output'
ARCHIVE = BASE/'archive/2026-12-31'
MASTER = BASE/'Warsaw_city_v6.blend'
MANIFEST = ARCHIVE/'manifest.json'
CHECK = BASE/'audit50/verified.json'


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def locations(name):
    src,dst=BASE/name,ARCHIVE/name
    if not src.resolve().is_relative_to(BASE.resolve()) or not dst.resolve().is_relative_to(ARCHIVE.resolve()):
        raise ValueError(name)
    if src == MASTER or src.parent not in (BASE,BASE/'audit48',BASE/'audit49'):
        raise ValueError(name)
    return src,dst


def inventory():
    if MANIFEST.exists():
        raise FileExistsError(MANIFEST)
    ARCHIVE.mkdir(exist_ok=True,parents=True)
    records=[]
    for parent in (BASE,BASE/'audit48',BASE/'audit49'):
        for src in sorted(parent.glob('*.blend*')):
            if src == MASTER or src.suffix not in ('.blend','.blend1') or not src.is_file():
                continue
            name=src.relative_to(BASE).as_posix()
            _,dst=locations(name)
            if dst.exists() or src.is_symlink():
                raise FileExistsError(src)
            records.append(dict(path=name,size=src.stat().st_size,sha256=digest(src)))
    MANIFEST.write_text(json.dumps(records,indent=2))
    print('Inventory',len(records),'files',sum(r['size'] for r in records),'bytes')


def move(restore=False):
    if not restore:
        check=json.loads(CHECK.read_text())
        if digest(MASTER)!=check['sha256'] or not check['reopened']:
            raise RuntimeError('Master has not passed verification')
    items=json.loads(MANIFEST.read_text())
    plan=[]
    for item in items:
        src,dst=locations(item['path'])
        if restore:
            src,dst=dst,src
        if not src.exists() and dst.is_file() and digest(dst)==item['sha256']:
            continue
        if dst.exists() or src.stat().st_size!=item['size'] or digest(src)!=item['sha256']:
            raise RuntimeError(f'Preserving changed or conflicting file {src}')
        plan.append((src,dst))
    for src,dst in plan:
        dst.parent.mkdir(exist_ok=True,parents=True)
        src.rename(dst)
    print('Restored' if restore else 'Archived',len(plan),'of',len(items))


if __name__=='__main__':
    command=sys.argv[1]
    if command=='inventory':
        inventory()
    elif command in ('archive','restore'):
        move(command=='restore')
    elif command=='verify':
        items=json.loads(MANIFEST.read_text())
        for item in items:
            src,dst=locations(item['path'])
            if src.exists() or digest(dst)!=item['sha256']:
                raise RuntimeError(item['path'])
        print('Verified archive',len(items))
    else:
        raise ValueError(command)
