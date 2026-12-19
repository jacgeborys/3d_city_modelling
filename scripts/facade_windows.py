"""Detect window grids on walls from the rectified oblique facade (data-driven: positions/sizes come from the imagery).
usage: python -I facade_windows.py NAME [slices_reg] [minL=12] [debugdir]
-> data/work/NAME/windows.json: [{key,p,n,zb,top,set,wallcol,windows:[[t0,t1,z0,z1],..]}]  t along p0->p1 (m), z above ground (m)
Per wall: deviation from wall colour (Lab) -> window-sized blobs -> cluster into floors (rows) and columns
-> regular grid; cells hidden by balconies/trees are filled only where the row and column are well supported."""
import sys, os, json, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import facade_common as F
RES = 0.05
LAST = []

def clusters(vals, gap):
    o = np.argsort(vals); groups = [[o[0]]]
    for i in o[1:]:
        if vals[i] - vals[groups[-1][-1]] > gap: groups.append([i])
        else: groups[-1].append(i)
    return groups

def detect(im):
    H, Wd = im.shape[:2]; lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.float32)
    valid = im.sum(2) > 0
    band = lab[int(H * .25):int(H * .95)]; vb = valid[int(H * .25):int(H * .95)]
    if vb.sum() < 1000: return None
    wall = np.median(band[vb], 0)
    # local wall colour (median over ~3 m) handles plinth bands / shading changes; windows cover < 40 % of any window
    loc = cv2.medianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2LAB), 61).astype(np.float32)
    dev = np.linalg.norm((lab - loc) * np.array([0.6, 1.0, 1.0]), axis=2); dev[~valid] = 0
    d8 = np.clip(dev * 4, 0, 255).astype(np.uint8); thr, _ = cv2.threshold(d8[valid], 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    thr = max(thr, 40); m = (d8 > thr).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)); m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lb, st, cen = cv2.connectedComponentsWithStats(m)
    px = lambda v: v / RES; boxes = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if px(0.6) <= w <= px(2.6) and px(0.7) <= h <= px(2.6) and a >= 0.35 * w * h and y > 2: boxes.append((x, y, w, h))
    global LAST; LAST = boxes   # window-like blobs, kept even if the grid gate fails (size estimate)
    if len(boxes) < 6: return None
    B = np.array(boxes, float); cx = B[:, 0] + B[:, 2] / 2; cy = B[:, 1] + B[:, 3] / 2
    rows = [g for g in clusters(cy, px(0.9)) if len(g) >= 2]; cols = [g for g in clusters(cx, px(0.6)) if len(g) >= 2]
    if not rows or not cols: return None
    nr = max(len(g) for g in rows); nc = max(len(g) for g in cols)
    rows = [g for g in rows if len(g) >= max(2, 0.3 * nr)]; cols = [g for g in cols if len(g) >= max(2, 0.3 * nc)]
    R_ = sorted([(np.median(B[g, 1]), np.median(B[g, 1] + B[g, 3]), set(g)) for g in rows], key=lambda r: r[0])
    # keep the longest chain of floors with storey-like spacing (drops skylight rows, shop signs, roof clutter)
    best = []; cur = [R_[0]]
    for a, b_ in zip(R_[:-1], R_[1:]):
        if px(2.3) <= b_[0] - a[0] <= px(4.6): cur.append(b_)
        else:
            if len(cur) > len(best): best = cur
            cur = [b_]
    if len(cur) > len(best): best = cur
    R_ = best
    if len(R_) < 3 or len(cols) < 3: return None
    if (R_[-1][1] - R_[0][0]) < 0.55 * H: return None
    C_ = [(np.median(B[g, 0]), np.median(B[g, 0] + B[g, 2]), set(g)) for g in cols]
    win = []; filled = 0
    for (y0, y1, rg) in R_:
        for (x0, x1, cg) in C_:
            hit = rg & cg
            if hit:
                i = list(hit)[0]; x, y, w, h = B[i]
                # keep the detected size if close to the grid, else snap to grid
                bx0, bx1 = (x, x + w) if abs(x - x0) < px(0.3) and abs(x + w - x1) < px(0.3) else (x0, x1)
                by0, by1 = (y, y + h) if abs(y - y0) < px(0.3) and abs(y + h - y1) < px(0.3) else (y0, y1)
                win.append((bx0, bx1, by0, by1, 1))
            elif (len(rg) >= 0.5 * len(C_) and len(cg) >= 0.5 * len(R_)) or len(B) >= 0.8 * len(R_) * len(C_):
                if valid[int(y0):int(y1) + 1, int(x0):int(x1) + 1].mean() < 0.95: continue   # never fill outside the photo
                win.append((x0, x1, y0, y1, 0)); filled += 1
    # quality gate: only regular punched-window facades (balcony/loggia facades fail -> keep photo texture)
    if len(win) < 8 or filled > 0.25 * len(win): return None
    wc = cv2.cvtColor(np.uint8([[wall]]), cv2.COLOR_LAB2RGB)[0, 0] / 255.0
    return dict(win=win, wall=[float(v) for v in wc], rows=len(R_), cols=len(C_), filled=filled, boxes=boxes, mask=m)

if __name__ == "__main__":
    name = sys.argv[1]; sl = sys.argv[2] if len(sys.argv) > 2 else "slices_reg"; minL = float(sys.argv[3]) if len(sys.argv) > 3 else 12
    dbg = sys.argv[4] if len(sys.argv) > 4 else None; ONLY = os.environ.get("ONLYKEY")
    RES = 0.05; b = F.Box(name, sl)
    out = []; stat = []
    for w in b.walls(minL):
        k, score = b.best_set(w["n"])
        if k is None or score < 0.5: continue
        if ONLY and "%s" % (w["key"],) != ONLY: continue
        try: im, zb, top, k = b.rectify(w, k, RES)
        except Exception as e: continue
        if top < 5 or im.shape[0] < 60 or (im.sum(2) == 0).mean() > 0.3: continue
        r = detect(im)
        if r is None: continue
        ws = [[round(x0 * RES, 2), round(x1 * RES, 2), round(top - y1 * RES, 2), round(top - y0 * RES, 2), o] for x0, x1, y0, y1, o in r["win"]]
        ws = [q for q in ws if q[2] > 0.3 and q[3] < top - 0.3 and q[0] > 0.2 and q[1] < w["L"] - 0.2]
        out.append(dict(key=w["key"], p=w["p"], n=w["n"], zb=zb, top=top, set=k, wallcol=r["wall"], windows=ws))
        stat.append((len(ws), r["rows"], r["cols"], r["filled"]))
        if dbg:
            v = im.copy(); v[r["mask"] > 0] = (v[r["mask"] > 0] * 0.5 + np.array([0, 0, 120])).astype(np.uint8)
            for x0, x1, y0, y1, o in r["win"]: cv2.rectangle(v, (int(x0), int(y0)), (int(x1), int(y1)), (0, 255, 0) if o else (255, 128, 0), 1)
            cv2.imwrite(os.path.join(dbg, "win_%d.jpg" % len(out)), np.vstack([im, v]))
    json.dump(out, open(b.W + "windows.json", "w"))
    s = np.array(stat) if stat else np.zeros((0, 4))
    print("walls with windows", len(out), "windows", int(s[:, 0].sum()) if len(s) else 0, "filled", int(s[:, 3].sum()) if len(s) else 0)
    