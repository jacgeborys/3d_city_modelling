"""usage: fetch_ukosne.py NAME HALF_M   -> tiles z21 for box NAME (centre from data/work/NAME/box.json) +-HALF_M, sets N,E,S,W (u2022_pop/*_wymaskowane) + 2022.
Saves data/raw/ukosne_tiles/NAME_<set>/<x>_<y>.jpg ; 3 parallel; skips existing."""
import sys, json, math, os, subprocess
from concurrent.futures import ThreadPoolExecutor
from pyproj import Transformer
name=sys.argv[1]; half=float(sys.argv[2]); R="D:/QGIS/flight_animation/data/"
b=json.load(open(R+f"work/{name}/box.json")); tr=Transformer.from_crs(2180,4326,always_xy=True)
def tile(lon,lat,z=21):
    n=2**z; return (lon+180)/360*n,(1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n
xs=[];ys=[]
for dx in(-half,half):
    for dy in(-half,half):
        lon,lat=tr.transform(b["X"]+dx,b["Y"]+dy); x,y=tile(lon,lat); xs.append(x); ys.append(y)
x0,x1,y0,y1=int(min(xs)),int(max(xs)),int(min(ys)),int(max(ys)); print("tiles x",x0,x1,"y",y0,y1,"->",(x1-x0+1)*(y1-y0+1),"per set")
sets={"N":"u2022_pop/N_wymaskowane","E":"u2022_pop/E_wymaskowane","S":"u2022_pop/S_wymaskowane","W":"u2022_pop/W_wymaskowane","O":"2022"}
jobs=[]
for k,s in sets.items():
    d=R+f"raw/ukosne_tiles/{name}_{k}/"; os.makedirs(d,exist_ok=True)
    for x in range(x0,x1+1):
        for y in range(y0,y1+1):
            f=d+f"{x}_{y}.jpg"
            if not os.path.exists(f) or os.path.getsize(f)==0: jobs.append((s,x,y,f))
print("to fetch",len(jobs)); json.dump(dict(x0=x0,x1=x1,y0=y0,y1=y1),open(R+f"work/{name}/tiles.json","w"))
def run(j):
    s,x,y,f=j; subprocess.run(["curl","-s","-m","40","--retry","3","-A","Mozilla/5.0","-o",f,f"https://ukosne.um.warszawa.pl/Data/{s}/21/{x}/{y}.jpg"])
with ThreadPoolExecutor(3) as ex: list(ex.map(run,jobs))
print("done")
