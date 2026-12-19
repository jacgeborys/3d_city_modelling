"""Offline LiDAR fit for the Palace of Culture complex (system Python: numpy, scipy, cv2; PDAL from QGIS for the crop).

Inputs: 2025 LiDAR sheets N-34-139-A-c-1-1-3-3 and -3-4 (cropped once to Palace_2025_all.csv).
Output: output/diagnostics/Palace_fit.json in the Palace frame (local origin (555.7, -129.4), axes rotated 21.25 deg):
  blocks  roof plateaus of the class-6 surface as rectilinear loops (outer CCW, holes CW), each edge split into runs
          with the neighbouring roof height, so the builder knows which wall bands are exposed;
  tower   shaft footprint and stage levels measured from wall points; outline is the complex in local coordinates.
Measured: plan shapes, roof heights, tower stage widths and levels. Hole filling uses the complex's mirror symmetry.
"""
import json
import math
import os
import subprocess
from pathlib import Path

import cv2
import numpy as np
from scipy import ndimage as nd

ROOT = Path(__file__).resolve().parents[1]
D = ROOT/"output/diagnostics"
QGIS = Path(os.getenv("QGIS_ROOT", "C:/Program Files/QGIS 3.28.3"))
LAZ = [ROOT/"data/raw/lidar_2025_onz/83230_1743190_N-34-139-A-c-1-1-3-3.laz",
       ROOT/"data/raw/lidar_2025_city/83230_1743191_N-34-139-A-c-1-1-3-4.laz"]
CROP = D/"Palace_2025_all.csv"
OUT = D/"Palace_fit.json"
ORIGIN = (636409, 487105, 113.96136474609375)
CX, CY, TH = 555.7, -129.4, math.radians(21.25)
R, HALF = .25, 135.0
N = int(2*HALF/R)
SHAFT = dict(cu=.15, cv=.2, half=19.4, top=133.0, roof=135.5)


def crop():
    if CROP.is_file():
        return
    pipe = [str(f) for f in LAZ] + [
        {"type": "filters.merge"},
        {"type": "filters.crop", "bounds": "([636780,637150],[486790,487160])"},
        {"type": "writers.text", "filename": str(CROP), "precision": 3, "keep_unspecified": False,
         "order": "X,Y,Z,Classification"}]
    subprocess.run([str(QGIS/"bin/pdal.exe"), "pipeline", "--stdin"], input=json.dumps(pipe).encode(), check=True)


def load():
    cache = D/"Palace_2025_uvzc.npy"
    if not cache.is_file():
        a = np.loadtxt(CROP, delimiter=",", skiprows=1)
        x, y, z = a[:, 0]-ORIGIN[0]-CX, a[:, 1]-ORIGIN[1]-CY, a[:, 2]-ORIGIN[2]
        c, s = math.cos(TH), math.sin(TH)
        np.save(cache, np.c_[x*c+y*s, -x*s+y*c, z, a[:, 3]].astype(np.float32))
    return np.load(cache)


def uv(r, c):
    return -HALF+(c+.5)*R, HALF-(r+.5)*R


def to_local(u, v):
    return CX+u*math.cos(TH)-v*math.sin(TH), CY+u*math.sin(TH)+v*math.cos(TH)


def surface(p):
    p = p[(p[:, 3] == 6) & (abs(p[:, 0]) < HALF) & (abs(p[:, 1]) < HALF)]
    c, r = ((p[:, 0]+HALF)/R).astype(int), ((HALF-p[:, 1])/R).astype(int)
    H = np.full((N, N), np.nan, np.float32)
    o = np.argsort(p[:, 2])
    H[r[o], c[o]] = p[o, 2]                       # sorted writes: the highest return wins
    H[H < 2.5] = np.nan
    H = np.where(np.isfinite(H), H, H[::-1])      # occluded cells from the v-mirror
    t = int(48/R)
    m = N//2
    blk = H[m-t:m+t, m-t:m+t]
    H[m-t:m+t, m-t:m+t] = np.where(np.isfinite(blk), blk, blk[:, ::-1])
    G = np.nan_to_num(H, nan=0)
    G = nd.grey_closing(G, size=9)                # holes up to ~2 m
    G = nd.grey_opening(G, size=13)               # pinnacles, plant and masts narrower than ~3 m
    G = nd.median_filter(G, 5)
    U, V = uv(*np.mgrid[0:N, 0:N])
    shaft = (abs(U-SHAFT["cu"]) < SHAFT["half"]) & (abs(V-SHAFT["cv"]) < SHAFT["half"])
    G[shaft] = SHAFT["top"]
    return G, shaft


def plateaus(G, shaft):
    mask = G > 2.5
    comp, _ = nd.label(mask)
    mask &= comp == comp[N//2, N//2]              # the complex only, not kiosks or neighbours
    q = np.round(G/.8)
    lab = np.zeros(G.shape, int)
    k = 0
    for val in np.unique(q[mask]):
        l, n = nd.label((q == val) & mask)
        lab[l > 0] = l[l > 0]+k
        k += n
    lab[shaft] = k+1
    # Cores survive a 1.75 m erosion; strips (eaves, sloped edges) and specks join the nearest core.
    core = np.zeros_like(lab)
    for l in range(1, k+2):
        m = lab == l
        if m.sum()*R*R < 20:
            continue
        e = nd.binary_erosion(m, np.ones((7, 7)))
        if e.sum()*R*R >= 8:
            core[e] = l
    idx = nd.distance_transform_edt(core == 0, return_distances=False, return_indices=True)
    lab2 = core[idx[0], idx[1]]
    lab2[~mask] = 0
    return lab2, mask


def axis_kind(a, b, tol):
    ang = math.atan2(b[1]-a[1], b[0]-a[0]) % math.pi
    return "h" if min(ang, math.pi-ang) < tol else "v" if abs(ang-math.pi/2) < tol else None


def chamfers(loop, tol=math.radians(8), short=3.5):
    """Square off short diagonal corner cuts left by the raster smoothing."""
    changed = True
    while changed and len(loop) > 4:
        changed = False
        n = len(loop)
        for i in range(n):
            a, b, c, d = loop[i-1], loop[i], loop[(i+1) % n], loop[(i+2) % n]
            if math.dist(b, c) > short or axis_kind(b, c, tol):
                continue
            k0, k1 = axis_kind(a, b, tol), axis_kind(c, d, tol)
            if not k0 or not k1 or k0 == k1:
                continue
            x = (a[0]+b[0])/2 if k0 == "v" else (c[0]+d[0])/2
            y = (a[1]+b[1])/2 if k0 == "h" else (c[1]+d[1])/2
            loop = [p for j, p in enumerate(loop) if j not in (i, (i+1) % n)]
            loop.insert(i if (i+1) % n else len(loop), (x, y))
            changed = True
            break
    return loop


def snap(loop, tol=math.radians(8)):
    loop = chamfers([tuple(map(float, p)) for p in loop], tol)
    n = len(loop)
    kind = []
    for i in range(n):
        (ax, ay), (bx, by) = loop[i], loop[(i+1) % n]
        a = math.atan2(by-ay, bx-ax) % math.pi
        kind.append("h" if min(a, math.pi-a) < tol else "v" if abs(a-math.pi/2) < tol else None)
    coord = {}
    for i, k in enumerate(kind):
        (ax, ay), (bx, by) = loop[i], loop[(i+1) % n]
        if k == "h":
            coord[i] = (ay+by)/2
        elif k == "v":
            coord[i] = (ax+bx)/2
    out = []
    for i in range(n):
        p, e = (i-1) % n, i                       # vertex i joins edge i-1 and edge i
        x, y = loop[i]
        for j in (p, e):
            if kind[j] == "h":
                y = coord[j]
            elif kind[j] == "v":
                x = coord[j]
        if kind[p] is not None and kind[p] == kind[e]:
            continue                              # collinear: drop the vertex
        out.append((round(x, 2), round(y, 2)))
    return out


def area(loop):
    return .5*sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(loop, loop[1:]+loop[:1]))


def runs(loop, lab, heights, me):
    """Split every edge into runs by the roof height just outside it (0 = open ground)."""
    res = []
    for (ax, ay), (bx, by) in zip(loop, loop[1:]+loop[:1]):
        L = math.hypot(bx-ax, by-ay)
        nx, ny = (by-ay)/L, -(bx-ax)/L             # right-hand normal: outward for CCW outer, CW holes
        steps = max(2, int(L/.5))
        hs = []
        for t in (np.arange(steps)+.5)/steps:
            vals = []
            for d in (.6, 1.0, 1.5, 2.5, 4.0):
                u, v = ax+(bx-ax)*t+nx*d, ay+(by-ay)*t+ny*d
                c, r = int((u+HALF)/R), int((HALF-v)/R)
                l = lab[r, c] if 0 <= r < N and 0 <= c < N else 0
                vals.append(heights.get(int(l), 0.) if l != me else None)
            v = [x for x in vals if x is not None]
            hs.append(round(float(min(v)), 1) if v else heights[me])
        seg = []
        for i, h in enumerate(hs):
            if seg and abs(seg[-1][2]-h) < 1.0:
                seg[-1][1] = (i+1)/steps
            else:
                seg.append([i/steps, (i+1)/steps, h])
        # merge runs shorter than 1.5 m into the neighbour
        merged = []
        for s in seg:
            if merged and (s[1]-s[0])*L < 1.5:
                merged[-1][1] = s[1]
            else:
                merged.append(s)
        res.append([[round(a, 4), round(b, 4), h] for a, b, h in merged])
    return res


def tower_profile(p):
    m = (p[:, 3] == 6) & (abs(p[:, 0]) < 30) & (abs(p[:, 1]) < 30)
    prof = []
    for lo in range(134, 238, 2):
        s = m & (p[:, 2] >= lo) & (p[:, 2] < lo+2)
        if s.sum() < 15:
            continue
        hu = np.percentile(abs(p[s, 0]-SHAFT["cu"]), 98)
        hv = np.percentile(abs(p[s, 1]-SHAFT["cv"]), 98)
        prof.append((lo, round(float(max(hu, hv)), 2)))
    return prof


def main():
    crop()
    p = load()
    G, shaft = surface(p)
    lab, mask = plateaus(G, shaft)
    ids = [int(l) for l in np.unique(lab) if l]
    heights = {l: float(np.median(G[lab == l])) for l in ids}
    tower_id = int(lab[N//2, N//2])
    heights[tower_id] = SHAFT["top"]
    blocks = []
    for l in ids:
        m = cv2.dilate((lab == l).astype(np.uint8), np.ones((3, 3), np.uint8))
        cs, hier = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
        if hier is None:
            continue
        loops = []
        for i, c in enumerate(cs):
            a = cv2.approxPolyDP(c, 2.2, True)[:, 0]
            if len(a) < 3:
                continue
            loop = snap([uv(r, cc) for cc, r in a])
            if len(loop) < 3 or abs(area(loop)) < 12:
                continue
            outer = bool(hier[0][i][3] < 0)
            if (area(loop) > 0) != outer:
                loop = loop[::-1]
            loops.append(dict(outer=outer, ring=loop))
        if l == tower_id:                         # the shaft walls are measured planes, not a raster outline
            cu, cv, h = SHAFT["cu"], SHAFT["cv"], SHAFT["half"]
            loops = [dict(outer=True, ring=[(cu-h, cv-h), (cu+h, cv-h), (cu+h, cv+h), (cu-h, cv+h)])]
        outers = [x for x in loops if x["outer"]]
        if not outers:
            continue
        for x in loops:
            x["runs"] = runs(x["ring"], lab, heights, l)
        blocks.append(dict(id=l, h=round(heights[l], 2), tower=bool(l == tower_id), loops=loops))
    big = cv2.dilate(mask.astype(np.uint8), np.ones((9, 9), np.uint8))
    cs, _ = cv2.findContours(big, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    c = max(cs, key=cv2.contourArea)
    outline = [list(map(lambda q: round(q, 2), to_local(*uv(r, cc)))) for cc, r in cv2.approxPolyDP(c, 2, True)[:, 0]]
    fit = dict(frame=dict(cx=CX, cy=CY, theta_deg=21.25), res=R, shaft=SHAFT,
               tower_profile=tower_profile(p), blocks=blocks, outline=outline,
               source="2025 LiDAR class 6, sheets N-34-139-A-c-1-1-3-3/-3-4")
    OUT.write_text(json.dumps(fit))
    hs = sorted(b["h"] for b in blocks)
    print(f"blocks {len(blocks)}  loops {sum(len(b['loops']) for b in blocks)}  "
          f"vertices {sum(len(x['ring']) for b in blocks for x in b['loops'])}  heights {hs[0]:.1f}..{hs[-1]:.1f}  "
          f"outline {len(outline)} pts -> {OUT.name}")
    img = np.zeros((N, N, 3), np.uint8)
    rng = np.random.default_rng(3)
    for b in blocks:
        col = tuple(int(x) for x in rng.integers(70, 255, 3))
        for x in b["loops"]:
            pts = np.array([[(u+HALF)/R, (HALF-v)/R] for u, v in x["ring"]], np.int32)
            cv2.polylines(img, [pts], True, col if x["outer"] else (255, 255, 255), 2)
    cv2.imwrite(str(D/"Palace_fit_plan.png"), cv2.resize(img, (900, 900), interpolation=cv2.INTER_AREA))


if __name__ == "__main__":
    main()
