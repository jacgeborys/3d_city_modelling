"""Build and validate the single working Warsaw scene. Run with Blender -- build or check."""
from pathlib import Path
import sys
import json
import bpy

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output'
AUDIT = OUT / 'audit50'
MASTER = OUT / 'Warsaw_city_v6.blend'
sc = bpy.context.scene
sys.path.insert(0,str(ROOT/'scripts'))


def inventory():
    missing = [im.name for im in bpy.data.images if im.source=='FILE' and im.users and
               not im.packed_file and im.filepath and not Path(bpy.path.abspath(im.filepath)).exists()]
    print('SCENE',len(sc.objects),'ready',sc.get('ready'),'linked',len(bpy.data.libraries),
          'missing images',len(missing),missing[:2],'camera',sc.camera,'sun',sum(o.type=='LIGHT' for o in sc.objects))
    return missing


def strip_runtime():
    """Only the disposable in-memory camera population is replaced per still."""
    if sc.get('master50'):
        dynamic=[ob for ob in bpy.data.objects if ob.get('view50')]
        if dynamic:
            bpy.data.batch_remove(ids=dynamic)
            bpy.data.orphans_purge(do_recursive=True)
            print('MASTER replaced camera population',len(dynamic),flush=True)


def save(plain):
    """Called after setting up the preview camera, before any render."""
    if MASTER.exists():
        raise FileExistsError(MASTER)
    for o in sc.objects:
        if o not in plain:
            o['view50']=True
    sc['master50']=True
    sc['ready']=1
    sc['view50_count']=sum(bool(o.get('view50')) for o in sc.objects)
    sc['source50']='Prepared city with architecture, roads and a replaceable daytime population'
    sc.render.filepath=(OUT/'renders/Warsaw_v6_manual.png').as_posix()
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active
                space.clip_end=50000
                space.clip_start=.5
                space.shading.type='SOLID'
                space.region_3d.view_perspective='CAMERA'
    bpy.data.orphans_purge(do_recursive=True)
    if bpy.data.libraries:
        raise RuntimeError('Check linked libraries before archiving')
    if inventory():
        raise RuntimeError('Missing source images')
    result=bpy.ops.wm.save_as_mainfile(filepath=str(MASTER),copy=True,compress=False,relative_remap=True)
    assert 'FINISHED' in result
    print('MASTER saved',MASTER,'population',sc['view50_count'],flush=True)


def check():
    from city_archive50 import digest
    assert Path(bpy.data.filepath).resolve()==MASTER.resolve()
    assert not inventory()
    assert not bpy.data.libraries
    flags=['ready','master50','teatr48','south48','north48','gallery49','roofs49','roads50']
    assert all(sc.get(k) for k in flags),[k for k in flags if not sc.get(k)]
    assert sc.camera and sc.world and any(o.type=='LIGHT' for o in sc.objects)
    assert any(o.name.startswith('Real | trees') for o in sc.objects)
    assert any(o.name.startswith('Fly | car') for o in sc.objects)
    tracked=['Road 50 | outer markings','Road 50 | Lazienkowski east','LM | Teatr Wielki trial',
             'LM | Zacheta portico','LM | Roof details 49','Special | bridges','City | ground',
             'Road 50 | Niepodleglosci crossing']
    counts={name:len(bpy.data.objects[name].data.polygons) for name in tracked}
    assert min(counts.values())>0 and counts['City | ground']>10000
    assert sum(bool(o.get('view50')) for o in sc.objects)==sc['view50_count']>1
    info=dict(reopened=True,sha256=digest(MASTER),size=MASTER.stat().st_size,
              counts=counts,objects=len(sc.objects),runtime=sc['view50_count'])
    (AUDIT/'verified.json').write_text(json.dumps(info,indent=2))
    print('MASTER verified',len(sc.objects),'objects',sum(counts.values()),'tracked faces',flush=True)


if __name__=='__main__' and sys.argv[-1]=='build':
    import runpy
    if MASTER.exists():
        raise FileExistsError(MASTER)
    sys.argv.extend(['--shots','defilad','--size','1920','--real2','--sun','auto',
                     '--fog','1','--ao','.9','--aodist','30','--master50'])
    import city_roofs48,city_roads50
    assert sc.get('ready') and not sc.get('master50')
    city_roofs48.build([])
    city_roads50.build()
    runpy.run_path(str(ROOT/'scripts/city_aerials.py'),run_name='__main__')
elif __name__=='__main__' and sys.argv[-1]=='check':
    check()
