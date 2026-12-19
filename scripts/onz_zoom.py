"""Probe successive Warsaw XYZ levels at a target, with an optional capped fetch.
Example: onz_zoom.py --xy -18 313 --layers S --half 25
Only pass --fetch-limit after approval of the tile count and time estimate.
"""
import argparse, io, math, os, subprocess, sys, time
from pathlib import Path

if sys.platform=="win32" and (Path(sys.executable).parents[2]/"bin").exists():
    dll=os.add_dll_directory(str(Path(sys.executable).parents[2]/"bin"))
from PIL import Image, ImageStat
from osgeo import osr
ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/'data/raw/ukosne_tiles'
LAYERS={k:f'u2022_pop/{k}_wymaskowane' for k in 'NESW'}
LAYERS['O']='2022'
a=osr.SpatialReference()
a.ImportFromEPSG(2180)
a.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
b=osr.SpatialReference()
b.ImportFromEPSG(3857)
tr=osr.CoordinateTransformation(a,b)

def tile(x,y,z):
    u,v,_=tr.TransformPoint(636409+x,487105+y)
    return math.floor((.5+u/40075016.68557849)*2**z),math.floor((.5-v/40075016.68557849)*2**z)

def path(k,z,x,y):
    return CACHE/f'onz_z{z}_{k}'/f'{x}_{y}.jpg'

def local(k,z,x,y):
    f=path(k,z,x,y)
    if f.exists():return f
    if z==21:
        old=CACHE/LAYERS[k].replace('/','_')/f.name
        if old.exists():return old

def read(k,z,x,y):
    f=local(k,z,x,y)
    if f: return f.read_bytes()
    url=f'https://ukosne.um.warszawa.pl/Data/{LAYERS[k]}/{z}/{x}/{y}.jpg'
    result=subprocess.run(['curl.exe' if sys.platform=='win32' else 'curl','-sS',
        '--max-time','10','--max-filesize','2000000','-w','%{http_code}',url],capture_output=True)
    if result.returncode:raise OSError(result.stderr.decode(errors='replace').strip())
    code=result.stdout[-3:]
    if code in (b'404',b'410'):return None
    if code!=b'200':raise ValueError(f'HTTP {code!r} for {k} z{z}')
    return result.stdout[:-3]

def validate(data):
    with Image.open(io.BytesIO(data)) as im:
        if im.format!='JPEG' or im.size!=(256,256):raise ValueError('Unexpected tile type or dimensions')
        im.load()
        return ImageStat.Stat(im.convert('L')).stddev[0]

def probe(k,x,y,reader=read,zoom=None):
    last=None
    for z in ([zoom] if zoom is not None else range(21,27)):
        u,v=tile(x,y,z)
        raw=reader(k,z,u,v)
        if raw is None:
            if last is None: raise ValueError(f'{k} has no z{z} baseline')
            return last
        if validate(raw)<1:raise ValueError(f'{k} z{z} is nearly blank, check the layer manually')
        if last and raw==last[3]:raise ValueError('Duplicate response, zoom uncertain')
        last=(z,u,v,raw)
        if zoom is not None:
            return last
    raise ValueError('z26 returned imagery too. Check the service metadata before increasing the ceiling.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--xy',type=float,nargs=2,default=(220,58),help='local metres, include projected roof displacement for high walls')
    p.add_argument('--half',type=float,default=10)
    p.add_argument('--layers',default='NESW')
    p.add_argument('--zoom',type=int,choices=range(21,27),help='Check only the supplied viewer zoom')
    p.add_argument('--fetch-limit',type=int,default=0)
    args=p.parse_args()
    x,y=args.xy;h=args.half
    if not (0<h<=600 and args.layers and set(args.layers)<=set(LAYERS)):p.error('Invalid area or layer')
    jobs=[];total=0
    for k in dict.fromkeys(args.layers):
        z,u,v,sample=probe(k,x,y,zoom=args.zoom)
        xx,yy=zip(*(tile(x+dx,y+dy,z) for dx in [-h,h] for dy in [-h,h]))
        n=0
        for tx in range(min(xx),max(xx)+1):
            for ty in range(min(yy),max(yy)+1):
                if not local(k,z,tx,ty):
                    n+=1
                    jobs.append((k,z,tx,ty,sample if (tx,ty)==(u,v) else None))
        total+=len(sample)*n
        print(k,'requested zoom' if args.zoom else 'highest responding zoom at probe',z,'new tiles',n)
    print(len(jobs),'new tiles, approx',round(total/1e6,2),'MB. Minimum pacing time',round(len(jobs)*.3),'s plus network time.')
    if args.fetch_limit==0:return
    if len(jobs)>args.fetch_limit:raise ValueError('Exceeds fetch limit')
    for k,z,x,y,data in jobs:
        data=data or read(k,z,x,y)
        if data is None:raise ValueError(f'Missing tile {k}/{z}/{x}/{y}')
        validate(data)
        f=path(k,z,x,y)
        f.parent.mkdir(exist_ok=True,parents=True)
        with f.open('xb') as out:out.write(data)
        time.sleep(.3)

if __name__=='__main__':
    try:main()
    except (OSError,ValueError) as exc:raise SystemExit(f'Zoom or coverage unconfirmed. {exc}')
