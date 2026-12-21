"""Run facade_auto.py over many buildings in spatial chunks with a dynamic worker pool, then merge.

  python -I scripts/facade_auto_batch.py TAG SELECT.json [--chunk 40] [--max-workers 8]
  -> output/diagnostics/auto_city/facade_auto_TAG_cNNN.json (+ sheets, logs), merged
     output/diagnostics/facade_auto_TAG.json
Workers start one at a time while free RAM stays above 4 GiB plus the largest observed worker peak; chunks
already measured are skipped, so an interrupted run resumes.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path
import psutil

ROOT = Path(__file__).resolve().parents[1]
D = ROOT/"output/diagnostics"
OUT = D/"auto_city"
RESERVE = int(1.5*2**30)   # user-approved floor (19 Dec 2026)


def chunks(fids, size):
    m = json.loads((D/os.environ.get("FACADE_MANIFEST", "Warsaw_visible_manifest.json")).read_text())
    cen = {}
    for fid, _, rings, *_ in m["buildings"]:
        r = rings[0][0]
        cen[fid] = (sum(p[0] for p in r)/len(r), sum(p[1] for p in r)/len(r))
    # 150 m cells in serpentine order keep each chunk compact, so its tile cache and calibration stay local.
    key = lambda f: (int(cen[f][1]//150), int(cen[f][0]//150)*(1 if int(cen[f][1]//150) % 2 == 0 else -1), cen[f][0])
    s = sorted(fids, key=key)
    return [s[i:i+size] for i in range(0, len(s), size)]


def main():
    args = sys.argv[1:]
    tag, sel = args[0], Path(args[1])
    size = int(args[args.index("--chunk")+1]) if "--chunk" in args else 40
    cap = int(args[args.index("--max-workers")+1]) if "--max-workers" in args else 8
    OUT.mkdir(exist_ok=True)
    work = chunks(json.loads(sel.read_text())["fids"], size)
    queue = [(i, c) for i, c in enumerate(work) if not (OUT/f"facade_auto_{tag}_c{i:03d}.json").exists()]
    print(len(work), "chunks,", len(queue), "to run", flush=True)
    running, peak, t0, failed, beat = {}, 1.5*2**30, time.time(), [], time.time()
    while queue or running:
        for i, (p, log, start) in list(running.items()):
            try:
                peak = max(peak, psutil.Process(p.pid).memory_info().rss)
            except psutil.NoSuchProcess:
                pass
            if p.poll() is not None:
                log.close()
                ok = p.returncode == 0 and (D/f"facade_auto_{tag}_c{i:03d}.json").exists()
                if ok:
                    for suf in (".json", "_sheet.jpg"):
                        src = D/f"facade_auto_{tag}_c{i:03d}{suf}"
                        if src.exists():
                            src.replace(OUT/src.name)
                else:
                    failed.append(i)
                del running[i]
                done = len(work)-len(queue)-len(running)
                print(f"chunk {i:03d} {'ok' if ok else 'FAILED'} {time.time()-start:.0f}s | done {done}/{len(work)} "
                      f"workers {len(running)} peak {peak/2**30:.2f} GiB free {psutil.virtual_memory().available/2**30:.1f} GiB", flush=True)
        free = psutil.virtual_memory().available
        if queue and len(running) < cap and (free > RESERVE+1.3*peak or (not running and free > RESERVE+2*2**30)):
            i, c = queue.pop(0)
            log = open(OUT/f"facade_auto_{tag}_c{i:03d}.log", "w")
            p = subprocess.Popen([sys.executable, "-I", "-W", "ignore", str(ROOT/"scripts/facade_auto.py"), f"{tag}_c{i:03d}"]+[str(f) for f in c],
                                 stdout=log, stderr=subprocess.STDOUT, cwd=ROOT)
            running[i] = (p, log, time.time())
            time.sleep(8)                     # let the new worker load the DSM before measuring again
            continue
        if len(running) > 1 and free < RESERVE:       # back off: stop the newest worker and requeue its chunk
            i = max(running, key=lambda k: running[k][2])
            p, log, _ = running.pop(i)
            p.kill(); p.wait(); log.close()
            queue.insert(0, (i, work[i]))
            print("low memory, requeued chunk", i, flush=True)
        if time.time()-beat > 60:
            beat = time.time()
            print(f"  heartbeat: queue {len(queue)} running {sorted(running)} free {free/2**30:.1f} GiB peak {peak/2**30:.2f}", flush=True)
        time.sleep(2)
    merged = dict(buildings=[], chunks=len(work), failed=failed)
    for i in range(len(work)):
        f = OUT/f"facade_auto_{tag}_c{i:03d}.json"
        if f.exists():
            merged["buildings"] += json.loads(f.read_text())["buildings"]
    (D/f"facade_auto_{tag}.json").write_text(json.dumps(merged))
    good = sum(1 for b in merged["buildings"] if b["reference_wall"] is not None)
    print(f"merged {len(merged['buildings'])} buildings, {good} with a measured reference wall, failed chunks {failed}, "
          f"{(time.time()-t0)/60:.1f} min", flush=True)


main()
