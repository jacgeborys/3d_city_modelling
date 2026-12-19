"""usage: download_box.py NAME  (reads data/index_NAME.json) -> data/raw/lidar_NAME, data/raw/ortho_NAME. Resumable, 2 parallel."""
import json,os,subprocess,sys,time
from concurrent.futures import ThreadPoolExecutor
n=sys.argv[1]; R="D:/QGIS/flight_animation/"; idx=json.load(open(R+f"data/index_{n}.json",encoding="utf8"))
jobs=[("lidar_"+n,d["url_do_pobrania"],d["bytes"]) for d in idx["lidar"]]+[("ortho_"+n,d["url_do_pobrania"],d["bytes"]) for d in idx["ortho"]]
for s,_,_ in jobs: os.makedirs(R+f"data/raw/{s}",exist_ok=True)
def run(j):
    sub,u,sz=j; out=R+f"data/raw/{sub}/"+u.rsplit("/",1)[1]; t=time.time()
    if os.path.exists(out) and os.path.getsize(out)==sz: print("have",out,flush=True); return
    subprocess.run(["curl","-sS","-L","-C","-","--retry","5","-A","research-client","-o",out,u],check=True); print(f"done {out} {os.path.getsize(out)/1e6:.0f} MB {time.time()-t:.0f}s",flush=True)
with ThreadPoolExecutor(2) as ex: list(ex.map(run,jobs))
print("ALL DONE")
