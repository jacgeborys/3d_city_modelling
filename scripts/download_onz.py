"""Download 2025 LiDAR tiles + missing ortho sheet for the Rondo ONZ box (index: data/index_onz_2025.json). Resumable, 2 parallel."""
import json,os,subprocess,time
from concurrent.futures import ThreadPoolExecutor
R="D:/QGIS/flight_animation/"; idx=json.load(open(R+"data/index_onz_2025.json",encoding="utf8"))
jobs=[("lidar_2025_onz",d["url_do_pobrania"]) for d in idx["lidar2025"]]+[("ortho_2025",d["url_do_pobrania"]) for d in idx["orto2025"]]
def run(j):
    sub,u=j; out=R+f"data/raw/{sub}/"+u.rsplit("/",1)[1]; t=time.time()
    if os.path.exists(out) and sub=="ortho_2025" and os.path.getsize(out)>1e9: print("have",out,flush=True); return
    subprocess.run(["curl","-sS","-L","-C","-","--retry","5","-A","research-client","-o",out,u],check=True); print(f"done {out} {os.path.getsize(out)/1e6:.0f} MB {time.time()-t:.0f}s",flush=True)
with ThreadPoolExecutor(2) as ex: list(ex.map(run,jobs))
print("ALL DONE")
