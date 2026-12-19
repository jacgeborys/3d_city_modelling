"""Download 2025 GUGiK LiDAR tiles, ortho sheets and aerotriangulation for the Rondo box.
Resumable (curl -C -), 2 concurrent downloads. Usage: python -I download_2025.py"""
import json,os,subprocess,sys,time
from concurrent.futures import ThreadPoolExecutor
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
idx=json.load(open(os.path.join(R,"data","index_2025.json"),encoding="utf8"))
jobs=[]
for d in idx["lidar2025"]: jobs.append(("lidar_2025",d["url_do_pobrania"]))
for d in idx["orto2025"]: jobs.append(("ortho_2025",d["url_do_pobrania"]))
for d in idx["at"]:
    if d["nr_zglosz"]=="GK-FOTO.6201.5.2025": jobs.append(("aerotriangulation_2025",d["url_do_pobrania"]))
def run(j):
    sub,u=j; out=os.path.join(R,"data","raw",sub,u.rsplit("/",1)[1]); t=time.time()
    subprocess.run(["curl","-sS","-L","-C","-","--retry","5","-A","research-client","-o",out,u],check=True)
    print(f"done {out} {os.path.getsize(out)/1e6:.0f} MB in {time.time()-t:.0f}s",flush=True)
with ThreadPoolExecutor(2) as ex: list(ex.map(run,jobs))
print("ALL DONE")
