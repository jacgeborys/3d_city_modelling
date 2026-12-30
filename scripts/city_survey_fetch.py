"""Survey map, 5 cm photo and pole map for the centre, 36 blocks of 500 m (py -3.8). Restartable: finished blocks are skipped; blocks without streets are left out.

py -3.8 scripts/city_survey_fetch.py [number of blocks]     -> data/work/city/survey/b_X_Y_{bdot.png,ortho5.jpg,kiut.png}, about 1 GB for all
"""
import sys, time
import city_survey as V
import city_street_data as S

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 99; t0 = time.time(); done = 0
    for name in S.BLOCKS:
        if done >= n: break
        V.PLACES[name] = S.BLOCKS[name]; todo = [k for k in V.SRC if not list(V.D.glob(f"{name}_{k}.*"))]
        if not todo: continue
        t = time.time(); [V.sheet(name, k) for k in todo]; done += 1; print(name, "s", round(time.time() - t), "MB", round(sum(f.stat().st_size for f in V.D.glob(name + "_*")) / 1e6, 1), flush=True)
    print("blocks", done, "minutes", round((time.time() - t0) / 60, 1))
