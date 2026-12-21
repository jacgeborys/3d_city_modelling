"""Plan or resume Warsaw z21 oblique imagery. Default is a cache-only dry run."""
import argparse
import json
import math
import sys
import subprocess
import tempfile
from statistics import median
from email.utils import parsedate_to_datetime
import time
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import onz_zoom as zoom

D=zoom.ROOT/"output/diagnostics"
SHIFTS={"N":(0,1),"E":(1,0),"S":(0,-1),"W":(-1,0)}


def plan(scope,bounds=None,relief=0):
    if bounds:
        # Custom local box; each oblique layer is widened by the relief height in its viewing shift.
        return _jobs([(*bounds,relief)],0)
    m=json.loads((D/"Warsaw_visible_manifest.json").read_text())
    ids={r["id"] for r in json.loads((D/"Warsaw_visible_v1.json").read_text())}
    if scope=="remaining":
        ids-=set(m["reviewed_block_ids"])
    boxes=[]
    if scope=="scene":
        boxes.append((*m["bounds"],0))
    else:
        for fid,n,parts,*_ in m["buildings"]:
            if fid not in ids:
                continue
            x,y=zip(*(p for rings in parts for p in rings[0]))
            boxes.append((min(x),min(y),max(x),max(y),math.ceil(3.6*n+4)))
        assert len(boxes)==len(ids)
    return _jobs(boxes,0 if scope=="scene" else 12)


def _jobs(boxes,pad):
    jobs=set()
    for k,(dx,dy) in SHIFTS.items():
        for w,s,e,n,h in boxes:
            # Approximate roof relief in each oblique, plus one tile for alignment.
            xs,ys=zip(*(zoom.tile(x,y,21)
                        for x in (w-pad+min(0,h*dx),e+pad+max(0,h*dx))
                        for y in (s-pad+min(0,h*dy),n+pad+max(0,h*dy))))
            jobs.update((k,x,y) for x in range(min(xs),max(xs)+1)
                        for y in range(min(ys),max(ys)+1))
    return sorted(jobs)


def transfer(batch,workers):
    # Keep TLS connections open across a batch. Publish only validated JPEGs.
    config="".join(f'url = "https://ukosne.um.warszawa.pl/Data/{zoom.LAYERS[k]}/21/{x}/{y}.jpg"\noutput = "{i}.part"\n'
                   for i,(k,x,y) in enumerate(batch))
    with tempfile.TemporaryDirectory(dir=zoom.CACHE) as scratch:
        result=subprocess.run(["curl.exe","-sS","--parallel","--parallel-max",str(workers),
            "--max-time","20","--max-filesize","2000000","-w",
            "%{urlnum} %{http_code} %{exitcode} %header{retry-after}\\n","--config","-"],
            cwd=scratch,input=config,text=True,capture_output=True)
        statuses={}
        for line in result.stdout.splitlines():
            index,status,code,*delay=line.split()
            seconds=0
            if delay:
                try:
                    seconds=int(delay[0]) if delay[0].isdigit() else math.ceil(parsedate_to_datetime(" ".join(delay)).timestamp()-time.time())
                except (TypeError,ValueError,OverflowError):
                    seconds=60
            statuses[int(index)]=(int(status),int(code),seconds)
        retry=[]
        pause=0
        size=0
        for i,job in enumerate(batch):
            status,code,delay=statuses.get(i,(0,1,0))
            if status in (401,403):
                raise RuntimeError(f"Access denied ({status}) at {job}")
            if status!=200 or code:
                retry.append(job)
                pause=max(pause,delay,60 if status in (429,503) else 0)
                continue
            tmp=Path(scratch)/f"{i}.part"
            try:
                raw=tmp.read_bytes()
                if zoom.validate(raw)<1:
                    raise ValueError("Blank tile")
            except (OSError,ValueError):
                retry.append(job)
                continue
            dest=zoom.path(job[0],21,*job[1:])
            if not dest.exists():
                tmp.rename(dest)
                size+=len(raw)
        return retry,pause,size


class Pool:
    """Compare median completed tiles/sec, including the pacing limit."""
    levels=(1,2,4,6,8)

    def __init__(self):
        self.rate=20
        self.workers=1
        self.cooldown=0
        self.scores={}
        self.samples=[]

    def slow(self,throttled):
        self.workers=max(1,self.workers//2)
        if throttled:
            self.rate=max(1,self.rate//2)
        self.cooldown=60
        self.samples.clear()
        self.scores.clear()

    def observe(self,speed):
        if self.cooldown:
            self.cooldown-=1
            if not self.cooldown:
                self.rate=min(20,self.rate+2)
                self.workers=1
            return
        self.samples.append(speed)
        if len(self.samples)<3:
            return
        self.scores[self.workers]=median(self.samples)
        self.samples.clear()
        print(f"Test {self.workers} workers: {self.scores[self.workers]:.1f} tiles/s before pacing",flush=True)
        if self.workers<8:
            self.workers=self.levels[self.levels.index(self.workers)+1]
            return
        target=.95*min(self.rate,max(self.scores.values()))
        self.workers=min(k for k,v in self.scores.items() if v>=target)
        print(f"Selected {self.workers} workers, cap {self.rate}/s",flush=True)
        self.scores.clear()
        self.cooldown=300 if self.rate==20 else 60


def download(jobs):
    for k in SHIFTS:
        zoom.path(k,21,0,0).parent.mkdir(parents=True,exist_ok=True)
    start=time.monotonic()
    size=0
    pool=Pool()
    gaps=[]
    failures=0
    for i in range(0,len(jobs),20):
        batch=jobs[i:i+20]
        for attempt in range(4):
            before=time.monotonic()
            count=len(batch)
            batch,pause,added=transfer(batch,pool.workers)
            elapsed=max(.001,time.monotonic()-before)
            size+=added
            time.sleep(max(0,count/pool.rate-elapsed))
            if not batch:
                if attempt==0 and count==20:
                    pool.observe(count/elapsed)
                break
            pool.slow(bool(pause))
            print("Retry",len(batch),"tiles, delay",max(pause,2**attempt),flush=True)
            time.sleep(max(pause,2**attempt))
        if batch:
            gaps.extend(batch)
            print("Unresolved",batch,flush=True)
            failures+=1
            if failures>=3 or pause:
                raise RuntimeError("Repeated failures. Cache preserved.")
        else:
            failures=0
        done=min(i+20,len(jobs))
        if done==20 or done%500==0 or done==len(jobs):
            elapsed=time.monotonic()-start
            print(f"{done-len(gaps)}/{len(jobs)} {size/1e6:.2f} MB {elapsed:.1f}s {pool.workers} workers ETA {(len(jobs)-done)*elapsed/done/60:.1f} min",flush=True)
    if gaps:
        raise RuntimeError(f"{len(gaps)} gaps. Rerun to retry missing tiles.")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scope",choices=["remaining","candidates","scene"])
    parser.add_argument("--fetch-limit",type=int,default=0)
    parser.add_argument("--bounds",type=float,nargs=4,metavar=("W","S","E","N"),help="custom local box (scope scene)")
    parser.add_argument("--relief",type=float,default=0,help="with --bounds: widen each layer by this height (m)")
    args=parser.parse_args()
    jobs=plan(args.scope,args.bounds,args.relief)
    # One folder listing per layer: per-file exists() on the 150k-file cache took minutes.
    have={k:{f.name for f in (zoom.CACHE/f"onz_z21_{k}").glob("*.jpg")}|
             ({f.name for f in (zoom.CACHE/zoom.LAYERS[k].replace("/","_")).glob("*.jpg")} if (zoom.CACHE/zoom.LAYERS[k].replace("/","_")).exists() else set())
          for k in SHIFTS}
    missing=[(k,x,y) for k,x,y in jobs if f"{x}_{y}.jpg" not in have[k]]
    print(args.scope,len(jobs),"total,",len(missing),"missing,",round(len(missing)*.0075,1),"MB",flush=True)
    if args.fetch_limit and missing:
        if len(missing)>args.fetch_limit:
            raise SystemExit("Over approved tile count")
        for k in SHIFTS:
            zoom.probe(k,912,-54,zoom=21)
        if args.scope=="scene" and not args.bounds:
            priority=set(plan("candidates"))
            missing.sort(key=lambda job: job not in priority)
        download(missing)
        assert all(zoom.local(k,21,x,y) for k,x,y in missing)


if __name__=="__main__":
    main()
