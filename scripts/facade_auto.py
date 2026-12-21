"""Automatic facade measurement from the 2022 z21 oblique tiles (system Python: numpy, OpenCV, PIL).

For each building: LiDAR ground/roof from the merged DSM, oblique projection calibrated on roof edges,
each wall rectified from the best of the N/E/S/W views with a DSM occlusion mask, then floor pitch and
phase, one averaged floor strip, and the openings measured on it. Every wall gets a score: the NCC
between the measured strip and the synthesized opening mask. Low scores fall back to the building's best wall.

  python -I scripts/facade_auto.py TAG fid [fid ...]
  -> output/diagnostics/facade_auto_TAG.json and output/diagnostics/facade_auto_TAG_sheet.jpg
Run scripts/facade_auto_prep.py (QGIS Python) once first.
"""
import json
import os
from collections import OrderedDict
import math
import sys
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
W = ROOT/"data/work/auto"
D = ROOT/"output/diagnostics"
CACHE = ROOT/"data/raw/ukosne_tiles"
C, N = 40075016.68557849, 2**21*256
DIRS = {"N": (0, 1), "E": (1, 0), "S": (0, -1), "W": (-1, 0)}
RES = .07          # rectified wall raster, metres per pixel
DEBUG = None
REASONS = {} if __import__('os').environ.get('FACADE_REASONS') else None   # per-view failure tally
S_PRIOR = 1.05     # oblique displacement per metre of height (PZU drum fits gave 1.03-1.12 at 90 m)
PREP = json.loads((W/"prep.json").read_text())
DSM = np.load(W/"dsm_050.npy")
# Occlusion uses an opened DSM: lamp posts, wires and LiDAR spikes thinner than ~1.5 m do not hide walls.
OCC = cv2.morphologyEx(np.nan_to_num(DSM, nan=-50).astype(np.float32), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
_tiles = OrderedDict()


def merc_px(x, y):
    A = np.stack([np.ones_like(x), x, y, x*x, x*y, y*y])
    u = np.tensordot(PREP["merc"]["u"], A, 1)
    v = np.tensordot(PREP["merc"]["v"], A, 1)
    return (.5+u/C)*N, (.5-v/C)*N


def project(k, x, y, z, cal):
    s, ox, oy = cal
    dx, dy = DIRS[k]
    return merc_px(x+s*z*dx+ox, y+s*z*dy+oy)


def tile(k, X, Y):
    key = (k, X, Y)
    if key in _tiles:
        _tiles.move_to_end(key)
    else:
        if len(_tiles) > 2500:                 # ~0.5 GB of decoded tiles; older ones are reloaded if needed
            _tiles.popitem(last=False)
        im = None
        for d in (f"onz_z21_{k}", f"u2022_pop_{k}_wymaskowane"):
            f = CACHE/d/f"{X}_{Y}.jpg"
            if f.is_file():
                im = np.asarray(Image.open(f).convert("RGB"))
                break
        _tiles[key] = im
    return _tiles[key]


def mosaic(k, px, py, pad=40):
    x0, y0 = int(np.floor(px.min()))-pad, int(np.floor(py.min()))-pad
    x1, y1 = int(np.ceil(px.max()))+pad, int(np.ceil(py.max()))+pad
    X0, Y0, X1, Y1 = x0//256, y0//256, x1//256, y1//256
    can = np.zeros(((Y1-Y0+1)*256, (X1-X0+1)*256, 3), np.uint8)
    missing = 0
    for X in range(X0, X1+1):
        for Y in range(Y0, Y1+1):
            t = tile(k, X, Y)
            if t is None:
                missing += 1
            else:
                can[(Y-Y0)*256:(Y-Y0+1)*256, (X-X0)*256:(X-X0+1)*256] = t
    return can, X0*256, Y0*256, missing


def dsm(x, y, grid=None):
    g = PREP["dsm"]
    grid = DSM if grid is None else grid
    c = np.clip(((x-g["x0"])/g["res"]).astype(int), 0, grid.shape[1]-1)
    r = np.clip(((g["y1"]-y)/g["res"]).astype(int), 0, grid.shape[0]-1)
    return grid[r, c]


def inside(ring, x, y):
    hit = np.zeros(x.shape, bool)
    for (ax, ay), (bx, by) in zip(ring, ring[1:]+ring[:1]):
        cross = (ay > y) != (by > y)
        xi = ax+(y-ay)*(bx-ax)/np.where(by == ay, 1e-9, by-ay)
        hit ^= cross & (x < xi)
    return hit


def ccw(ring):
    a = sum(p[0]*q[1]-q[0]*p[1] for p, q in zip(ring, ring[1:]+ring[:1]))
    return ring if a > 0 else ring[::-1]


def simplify(ring, dev=.5):
    """Merge collinear BDOT segments and small jogs: drop the vertex closest to its neighbours' chord while
    that distance stays under dev metres. One wall per facade plane, so no seams between stretched grids."""
    r = list(ring)
    while len(r) > 3:
        best = None
        for i in range(len(r)):
            p, q, s = r[i-1], r[i], r[(i+1) % len(r)]
            L = math.dist(p, s)
            d = math.dist(p, q) if L < 1e-6 else abs((s[0]-p[0])*(q[1]-p[1])-(s[1]-p[1])*(q[0]-p[0]))/L
            if best is None or d < best[0]:
                best = (d, i)
        if best[0] > dev:
            break
        del r[best[1]]
    return r


def roof_parts(ring, roof, step=.5):
    """Rooftop structures from the DSM: blobs 1.2-7 m above the median roof, 1 m in from the edge,
    as boxes aligned with the longest wall (lift rooms, stair heads, plant)."""
    i = max(range(len(ring)), key=lambda j: math.dist(ring[j], ring[(j+1) % len(ring)]))
    (ax, ay), (bx, by) = ring[i], ring[(i+1) % len(ring)]
    L = math.dist(ring[i], ring[(i+1) % len(ring)])
    ux, uy = (bx-ax)/L, (by-ay)/L
    vx, vy = -uy, ux
    xs, ys = np.array(ring).T
    pu, pv = xs*ux+ys*uy, xs*vx+ys*vy
    U, V = np.meshgrid(np.arange(pu.min(), pu.max(), step), np.arange(pv.min(), pv.max(), step))
    X, Y = U*ux+V*vx, U*uy+V*vy
    inn = inside(ring, X.ravel(), Y.ravel()).reshape(X.shape).astype(np.uint8)
    inn = cv2.erode(inn, np.ones((5, 5), np.uint8)) > 0
    z = dsm(X.ravel(), Y.ravel()).reshape(X.shape)-roof
    m = (inn & (z > 1.2) & (z < 7)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    out = []
    for k in range(1, n):
        x, y, wd, ht, area = st[k]
        if area*step*step < 2 or area > .2*inn.sum() or area < .45*wd*ht:
            continue
        h = float(np.nanpercentile(z[lab == k], 70))
        if not np.isfinite(h):
            continue
        u0, u1 = U[0, x]-step/2, U[0, x+wd-1]+step/2
        v0, v1 = V[y, 0]-step/2, V[y+ht-1, 0]+step/2
        out.append(dict(corners=[[round(u*ux+v*vx, 2), round(u*uy+v*vy, 2)] for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))],
                        h=round(h, 2)))
    return out


def levels(ring):
    xs, ys = np.array(ring).T
    gx, gy = np.meshgrid(np.arange(xs.min()-10, xs.max()+10, .5), np.arange(ys.min()-10, ys.max()+10, .5))
    gx, gy = gx.ravel(), gy.ravel()
    z = dsm(gx, gy)
    inn = inside(ring, gx, gy)
    # Distance to the outline approximated by testing the ring shifted outwards.
    near = np.zeros_like(inn)
    for dx, dy in [(a*6*math.cos(t), a*6*math.sin(t)) for t in np.linspace(0, 2*math.pi, 12, endpoint=False) for a in (1,)]:
        near |= inside(ring, gx+dx, gy+dy)
    ground = float(np.nanpercentile(z[near & ~inn], 10))
    roof = float(np.nanmedian(z[inn]))
    return ground, roof


def edge_points(ring, z, step=.3):
    pts = []
    for (ax, ay), (bx, by) in zip(ring, ring[1:]+ring[:1]):
        L = math.hypot(bx-ax, by-ay)
        for t in np.arange(.5, max(L-.5, .6), step):
            pts.append((ax+(bx-ax)*t/L, ay+(by-ay)*t/L, z))
    return np.array(pts)


def gradient(img):
    g = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1.2)
    m = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    return m/(np.percentile(m, 99)+1e-6)


def calibrate(k, blds, s_range=np.arange(.8, 1.26, .02), o_range=np.arange(-8, 8.1, 1.0)):
    """Shared (s, ox, oy) per view from roof outlines at different heights, then per-building offset refinement."""
    data = []
    for b in blds:
        p = edge_points(b["ring"], b["roof"]-b["ground"])
        px, py = project(k, p[:, 0], p[:, 1], p[:, 2], (1, 0, 0))
        img, X0, Y0, miss = mosaic(k, px, py, pad=int(16/.0457)+120)
        data.append((b, p, gradient(img), X0, Y0))

    def score(cal, items):
        tot = 0
        for b, p, g, X0, Y0 in items:
            px, py = project(k, p[:, 0], p[:, 1], p[:, 2], cal)
            c, r = np.clip((px-X0).astype(int), 0, g.shape[1]-1), np.clip((py-Y0).astype(int), 0, g.shape[0]-1)
            tot += g[r, c].mean()
        return tot/len(items)
    # Absolute georeferencing of the oblique mosaics drifts by metres between frames, and facing walls
    # repeat roof-parallel edges every floor, so only a tight per-building offset search is trusted.
    s, ox, oy = S_PRIOR, 0.0, 0.0
    per = {}
    best = (0,)
    for item in data:
        b = item[0]
        r = max(((score((s, dx, dy), [item]), dx, dy) for dx in np.arange(-3, 3.1, .25) for dy in np.arange(-3, 3.1, .25)))
        per[b["fid"]] = (float(s), float(r[1]), float(r[2]), float(r[0]))
        best = (max(best[0], r[0]),)
    return dict(s=float(s), ox=float(ox), oy=float(oy), score=float(best[0])), per


def rectify(k, cal, a, b, ground, height):
    (ax, ay), (bx, by) = a, b
    L = math.hypot(bx-ax, by-ay)
    nx, nz = max(2, int(L/RES)), max(2, int(height/RES))
    t, h = np.meshgrid((np.arange(nx)+.5)*RES, height-(np.arange(nz)+.5)*RES)
    x, y = ax+(bx-ax)*t/L, ay+(by-ay)*t/L
    px, py = project(k, x, y, h, cal)
    img, X0, Y0, miss = mosaic(k, px, py)
    rect = cv2.remap(img, (px-X0).astype(np.float32), (py-Y0).astype(np.float32), cv2.INTER_LINEAR)
    # Occlusion: march from the wall towards the camera, rising 1/s per metre.
    nxv, nyv = (by-ay)/L, -(bx-ax)/L             # outward normal for a CCW ring
    sub = (slice(None, None, 7), slice(None, None, 7))
    xs, ys, hs = x[sub]+nxv*.4, y[sub]+nyv*.4, h[sub]
    dx, dy = DIRS[k]
    vis = np.ones(xs.shape, bool)
    for d in np.arange(2.5, 140, .5):      # balconies and loggias within 2.5 m belong to the facade
        vis &= dsm(xs-dx*d, ys-dy*d, OCC) < ground+hs+d/cal[0]-.4
    vis = cv2.resize(vis.astype(np.uint8), (nx, nz), interpolation=cv2.INTER_NEAREST).astype(bool)
    vis &= rect.sum(axis=2) > 0
    return rect, vis


def period(profile, lo, hi, step):
    n = np.arange(len(profile))*RES
    trial = np.arange(lo, hi, step)
    z = np.exp(2j*np.pi*n[None, :]/trial[:, None])@profile
    power = np.abs(z)/(np.abs(profile).sum()+1e-9)
    i = int(power.argmax())
    return float(trial[i]), float((np.angle(z[i])*trial[i]/(2*np.pi)) % trial[i]), float(power[i])


def shear(img, a):
    h, w = img.shape[:2]
    xs, ys = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    img = img.astype(np.float32) if img.dtype == np.float64 else img
    return cv2.remap(img, xs, (ys+np.float32(a)*xs).astype(np.float32), cv2.INTER_NEAREST if img.dtype == np.uint8 and img.ndim == 2 else cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def lean_shear(img, c):
    h, w = img.shape[:2]
    xs, ys = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    img = img.astype(np.float32) if img.dtype == np.float64 else img
    return cv2.remap(img, (xs+np.float32(c)*(h-ys)).astype(np.float32), ys, cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def measure(rect, vis, floors, height):
    """Roof line, tilt, floor pitch, then a two-floor fold measured downwards from the roof line.
    Two floors are kept when they differ (staggered panel families), otherwise collapsed to one."""
    g = cv2.cvtColor(rect, cv2.COLOR_RGB2GRAY).astype(np.float32)
    hp = g-cv2.GaussianBlur(g, (0, 0), 25)
    nz = g.shape[0]
    # Roof line: strongest row edge in the top 25 % (roof or sky above, facade below).
    lim = max(3, int(nz*.25))
    gy = np.abs(np.diff(cv2.GaussianBlur(g, (0, 0), 1.5), axis=0))
    rowe = (gy[:lim]*vis[:lim]).sum(1)/np.maximum(vis[:lim].sum(1), 1)
    top = int(np.argmax(rowe))+1
    w = vis.copy()
    w[:top+3] = False
    zrow = height-(np.arange(nz)+.5)*RES
    w &= (zrow[:, None] > 3.5)
    prior = (height-top*RES)/max(floors, 1)
    best = None
    for a in np.arange(-.06, .0601, .003):
        hs, ws = shear(hp*w, a), shear(w.astype(np.uint8), a) > 0
        rows = hs.sum(1)/np.maximum(ws.sum(1), 1)
        res = period(rows-rows.mean(), min(3.9, max(2.5, prior*.8)), max(2.8, min(4.4, prior*1.2)), .01)
        if best is None or res[2] > best[0][2]:
            best = (res, a)
    a = best[1]
    hp, rect = shear(hp, a), shear(rect, a)
    w = shear(w.astype(np.uint8), a) > 0
    # Column lean (verticals not vertical): pick the horizontal shear that sharpens the column profile.
    lean, bestv = 0.0, -1
    for c in np.arange(-.08, .0801, .004):
        hs, ws = lean_shear(hp*w, c), lean_shear(w.astype(np.uint8), c) > 0
        col = hs.sum(0)/np.maximum(ws.sum(0), 1)
        v = float(np.var(col[ws.sum(0) > .3*ws.shape[0]])) if (ws.sum(0) > .3*ws.shape[0]).sum() > 20 else -1
        if v > bestv:
            lean, bestv = float(c), v
    hp, rect = lean_shear(hp, lean), lean_shear(rect, lean)
    w = lean_shear(w.astype(np.uint8), lean) > 0
    rows = (hp*w).sum(1)/np.maximum(w.sum(1), 1)
    pitch, phase, coh = period(rows-rows.mean(), best[0][0]-.02, best[0][0]+.02, .002)
    # Track each floor's bright line (sill or slab edge) from the roof down: the oblique scale changes
    # a few percent with height, so a single global fold smears the pattern.
    prof = cv2.GaussianBlur(rows.astype(np.float32).reshape(-1, 1), (1, 0), 1.2).ravel()
    valid = w.sum(1) > .2*w.shape[1]
    pp = pitch/RES
    start = top+3
    seg = prof[start:start+int(pp)+1]
    b = start+int(np.argmax(seg)) if len(seg) else start
    bounds = [b]
    while True:
        lo, hi = int(bounds[-1]+.8*pp), int(bounds[-1]+1.2*pp)
        if hi >= nz or not valid[min(nz-1, hi)]:
            break
        nb_ = lo+int(np.argmax(prof[lo:hi+1]))
        pp = .7*pp+.3*(nb_-bounds[-1])
        bounds.append(nb_)
    nb = int(round(pitch/RES))
    if len(bounds) < 3:      # two tracked floors at least (low 3-4 storey buildings rarely give three)
        if REASONS is not None: REASONS["few_lines"] = REASONS.get("few_lines", 0)+1
        return None
    floors_img = []
    for f0, f1 in zip(bounds, bounds[1:]):
        blk, msk, col = hp[f0:f1], w[f0:f1].astype(np.float32), rect[f0:f1].astype(np.float32)
        floors_img.append((cv2.resize(blk*msk, (blk.shape[1], nb)), cv2.resize(msk, (blk.shape[1], nb)),
                           cv2.resize(col*msk[..., None], (blk.shape[1], nb))))
    S = np.zeros((2*nb, g.shape[1])); Wt = np.zeros_like(S); Srgb = np.zeros((2*nb, g.shape[1], 3))
    for k, (a_, m_, c_) in enumerate(floors_img):
        o = (k % 2)*nb
        S[o:o+nb] += a_; Wt[o:o+nb] += m_; Srgb[o:o+nb] += c_
    ok = Wt.min(0) >= .5
    S = np.where(ok, S/np.maximum(Wt, 1e-3), np.nan)
    Srgb = Srgb/np.maximum(Wt, 1e-3)[..., None]
    pitch = float(np.median(np.diff(bounds))*RES)
    first = bounds[0]*RES-top*RES      # first tracked line below the roof line
    A, B = S[:nb, ok], S[nb:2*nb, ok]
    A, B = (A-A.mean(1, keepdims=True)).ravel(), (B-B.mean(1, keepdims=True)).ravel()   # horizontal pattern only
    same = float(np.corrcoef(A, B)[0, 1]) if ok.sum() > 10 else 1.0
    pf = 1 if same > .7 else 2
    if pf == 1:
        S = (S[:nb]+S[nb:2*nb])/2
        Srgb = (Srgb[:nb]+Srgb[nb:2*nb])/2
    return dict(pitch=pitch, phase=phase, coherence=coh, strip=S, rgb=Srgb, cols=ok, tilt=float(a), lean=lean,
                top=round(top*RES, 3), first_line=round(first, 3), lines=len(bounds), period_floors=pf, floor_similarity=round(same, 3),
                visible=float(w.mean()), floors_seen=float(w.sum()/max(1, w.shape[1])/pitch*RES))


def otsu(v):
    h, e = np.histogram(v, 64)
    c = (e[:-1]+e[1:])/2
    w0 = np.cumsum(h); w1 = w0[-1]-w0
    m0 = np.cumsum(h*c)/np.maximum(w0, 1); m1 = (np.sum(h*c)-np.cumsum(h*c))/np.maximum(w1, 1)
    return float(c[np.argmax(w0*w1*(m0-m1)**2)])


def rectangles(mask):
    """Greedy decomposition of a boolean grid into row-run rectangles extended downwards."""
    m = mask.copy()
    out = []
    H, W = m.shape
    for r in range(H):
        c = 0
        while c < W:
            if not m[r, c]:
                c += 1
                continue
            c1 = c
            while c1 < W and m[r, c1]:
                c1 += 1
            r1 = r+1
            while r1 < H and m[r1, c:c1].all() and (c == 0 or not m[r1, c-1]) and (c1 == W or not m[r1, c1]):
                r1 += 1
            m[r:r1, c:c1] = False
            out.append((r, r1, c, c1))
            c = c1
    return out


SYN = [0, .65, 1, -.4]


def synth_of(cls, shape):
    return cv2.resize(np.choose(cls, SYN).astype(np.float32), (shape[1], shape[0]), interpolation=cv2.INTER_NEAREST)


def ncc(a, b):
    return float(np.corrcoef(a, b)[0, 1]) if b.std() > 0 else 0.0


def tidy(cls):
    """Square every class blob to the rows and columns it mostly fills, drop specks (under 4 cells, ledges
    under 3 cells wide). Per-column bay voting leaves staircase edges; real openings are rectangles."""
    out = np.zeros_like(cls)
    for k in (1, 2, 3):
        n, lab, st, _ = cv2.connectedComponentsWithStats((cls == k).astype(np.uint8), connectivity=4)
        for i in range(1, n):
            x, y, wd, ht, area = st[i]
            if area < 4 or (k == 3 and wd < 3):
                continue
            b = lab[y:y+ht, x:x+wd] == i
            if k == 3:
                runs = [(0, wd)]
            else:
                # Split ribbons at weak columns (piers joined by noise), then square each run.
                cf = b.mean(0)
                on = cf >= .6*cf.max()
                runs, c = [], 0
                while c < wd:
                    if on[c]:
                        c1 = c
                        while c1 < wd and on[c1]:
                            c1 += 1
                        runs.append((c, c1))
                        c = c1
                    else:
                        c += 1
            for c0, c1 in runs:
                rows = np.where(b[:, c0:c1].mean(1) >= .5)[0]
                if not len(rows) or (c1-c0)*len(rows) < 4:
                    continue
                sub = out[y+rows[0]:y+rows[-1]+1, x+c0:x+c1]
                sub[sub == 0] = k
    return out


def ground_band(rect, vis, m, H):
    """Ground floor openings measured on the band below the lowest repeated floor: column darkness
    against a 7 m running baseline, dark runs of 0.7 m or more become bays. None when hidden or flat."""
    line = H-m["top"]-m["first_line"]
    while line-m["pitch"] >= 2.6:
        line -= m["pitch"]
    z0, z1 = .5, line-.4
    if z1-z0 < 1.5:
        return None
    r0, r1 = int((H-z1)/RES), int((H-z0)/RES)
    g, v = rect[r0:r1].mean(2), vis[r0:r1]
    ok = v.mean(0) > .6
    if ok.mean() < .4 or ok.sum() < 30:
        return None
    prof = np.where(ok, np.nanmean(np.where(v, g, np.nan), 0), np.nan)
    idx = np.arange(len(prof))
    prof = np.interp(idx, idx[ok], prof[ok]).astype(np.float32)
    base = cv2.blur(prof[None, :], (int(7/RES) | 1, 1), borderType=cv2.BORDER_REFLECT)[0]
    dark = cv2.blur((base-prof)[None, :], (5, 1))[0]
    thr = otsu(dark[ok])
    on = (dark > thr) & ok
    if not on.any() or dark[on].mean()-dark[ok & ~on].mean() < 14:
        return None
    on = cv2.morphologyEx(on.astype(np.uint8)[None, :], cv2.MORPH_CLOSE, np.ones((1, int(.25/RES))))[0] > 0
    bays, c = [], 0
    while c < len(on):
        if on[c]:
            c1 = c
            while c1 < len(on) and on[c1]:
                c1 += 1
            if (c1-c)*RES >= .7:
                bays.append([round(c*RES, 2), round(c1*RES, 2)])
            c = c1
        else:
            c += 1
    if not bays:
        return None
    wide = np.mean([b-a for a, b in bays])
    cover = sum(b-a for a, b in bays)/(len(on)*RES)
    return dict(z1=round(line, 2), bays=bays, kind="shop" if wide >= 1.8 or cover > .5 else "residential",
                visible=round(float(ok.mean()), 2))


def openings(m, cell=3):
    """Classify the folded strip on a 0.21 m grid: wall, window (dark blobs, squared to their box when
    nearly rectangular), recess (large and darkest blobs: loggias, balcony doors) and ledge (bright bands
    running across most of the wall: slab edges, balcony fronts). A bay unit is chosen among the
    autocorrelation peaks by the score of the regularized grid against the photo."""
    S, ok = m["strip"], m["cols"]
    if ok.sum() < 20:
        return None
    fill = np.where(np.isnan(S), np.nanmedian(S, axis=1, keepdims=True), S).astype(np.float32)
    small = cv2.resize(-fill, (max(1, fill.shape[1]//cell), max(1, fill.shape[0]//cell)), interpolation=cv2.INTER_AREA)
    oks = cv2.resize(ok.astype(np.float32)[None, :], (small.shape[1], 1), interpolation=cv2.INTER_AREA)[0] > .5
    sm = cv2.GaussianBlur(small, (0, 0), .7)
    g = RES*cell
    thr = max(otsu(sm[:, oks].ravel()), np.percentile(sm[:, oks], 58))   # openings are rarely over ~42 % of a wall
    op = ((sm > thr) & oks[None, :]).astype(np.uint8)
    op = cv2.morphologyEx(op, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    op = cv2.morphologyEx(op, cv2.MORPH_CLOSE, np.ones((3, 1), np.uint8))   # rejoin sashes split by a transom
    cls = np.zeros(op.shape, np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(op)
    vals = sm[op > 0]
    hi = np.percentile(vals, 60) if len(vals) else 0
    for i in range(1, n):
        x, y, wd, ht, area = st[i]
        if area < 4:
            continue
        blob = lab == i
        k = 2 if (wd*g >= 1.0 and ht*g >= .5*m["pitch"] and sm[blob].mean() > hi) else 1
        if area >= .6*wd*ht and wd*g < 4:
            cls[y:y+ht, x:x+wd][cls[y:y+ht, x:x+wd] == 0] = k
        else:
            cls[blob] = k
    bright = (sm < np.percentile(sm[:, oks], 18)) & (cls == 0) & oks[None, :]
    for r in np.where(bright[:, oks].mean(1) > .5)[0]:          # continuous slab edges and cornices
        cls[r, bright[r]] = 3
    # Balcony slabs and sills: short bright thin runs just below an opening.
    n, lab, st, _ = cv2.connectedComponentsWithStats((bright & (cls == 0)).astype(np.uint8))
    for i in range(1, n):
        x, y, wd, ht, area = st[i]
        if ht <= 2 and wd >= 3 and np.isin(cls[max(0, y-3):y, x:x+wd], (1, 2)).mean() > .3:
            cls[lab == i] = 3
    a = -fill[:, ok].ravel()
    synth = synth_of(cls, fill.shape)
    raw_score = score = ncc(a, synth[:, ok].ravel())
    unit = None
    prof = (cls[:, oks] > 0).astype(np.float32).mean(0)
    prof -= prof.mean()
    if len(prof) > 30:
        ac = np.correlate(prof, prof, "full")[len(prof)-1:]
        ac /= ac[0]+1e-9
        lo_, hi_ = int(1.2/g), min(len(ac)-2, int(9/g))
        peaks = [j for j in range(max(lo_, 1), hi_) if ac[j] > .15 and ac[j] >= ac[j-1] and ac[j] >= ac[j+1]]
        cols = np.where(oks)[0]
        best = None
        for u in sorted(peaks, key=lambda j: -ac[j])[:5]:
            reg = np.zeros_like(cls)
            for ph in range(u):
                sel = cols[(cols % u) == ph]
                if len(sel):
                    votes = np.stack([(cls[:, sel] == k).sum(1) for k in range(4)], 1)
                    reg[:, ph::u] = votes.argmax(1)[:, None]
            sc = ncc(a, synth_of(reg, fill.shape)[:, ok].ravel())
            if best is None or sc > best[0]:
                best = (sc, u, reg)
        if best and best[0] >= .85*raw_score:
            score, unit, cls = best
            synth = synth_of(cls, fill.shape)
    tid = tidy(cls)
    tsc = ncc(a, synth_of(tid, fill.shape)[:, ok].ravel())
    if tsc >= .9*score:
        score, cls = tsc, tid
        synth = synth_of(cls, fill.shape)
    ops = [dict(x0=round(c0*g, 3), x1=round(c1*g, 3), d0=round(r0*g, 3), d1=round(r1*g, 3), kind=nm)
           for k, nm in ((1, "window"), (2, "recess"), (3, "ledge")) for r0, r1, c0, c1 in rectangles(cls == k)]
    return dict(openings=ops, score=score, raw_score=raw_score, synth=(synth+.4)/1.4, classes=cls.tolist(), cell=g,
                unit=None if unit is None else int(unit))


def colour(m, ops):
    rgb, ok = m["rgb"], m["cols"]
    mask = np.zeros(rgb.shape[:2], bool)
    mask[:, ok] = True
    for o in ops or []:
        r0, r1 = max(0, int(o["d0"]/RES)-2), int(np.ceil(o["d1"]/RES))+2
        mask[r0:r1, max(0, int(o["x0"]/RES)-2):int(o["x1"]/RES)+2] = False
    px = rgb[mask]
    if len(px) < 50:
        return [.45, .43, .4]
    c = np.median(px, 0)/255.0
    lin = np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4)
    lin = lin/max(lin.max(), 1e-3)*min(.62, max(.25, lin.max()*1.25))   # photo exposure to albedo-ish range
    return [round(float(v), 3) for v in lin]


def buildings(fids):
    m = json.loads((D/os.environ.get("FACADE_MANIFEST", "Warsaw_visible_manifest.json")).read_text())
    rows = {b[0]: b for b in m["buildings"]}
    out = []
    for fid in fids:
        b = rows[fid]
        bdot = ccw([tuple(p) for p in b[2][0][0]])
        if math.dist(bdot[0], bdot[-1]) < .01:
            bdot = bdot[:-1]
        ground, roof = levels(bdot)
        if not (np.isfinite(ground) and np.isfinite(roof) and roof-ground > 3):
            print(fid, "skipped: outside the DSM or no height", flush=True)
            continue
        if roof-ground > 90:
            print(fid, "skipped: tower over 90 m, left for a hand-built model", flush=True)
            continue
        out.append(dict(fid=fid, floors=int(b[1]), ring=simplify(bdot), bdot_ring=bdot, ground=ground, roof=roof,
                        manifest_roof=b[3] if len(b) > 3 else None))
    return out


def run(tag, fids):
    blds = buildings(fids)
    cals = {}
    for k in DIRS:
        glob, per = calibrate(k, blds)
        cals[k] = dict(view=glob, per=per)
        print(k, "s %.2f o (%.2f, %.2f) edge score %.3f" % (glob["s"], glob["ox"], glob["oy"], glob["score"]), flush=True)
    sheet, result = [], []
    for b in blds:
        H = b["roof"]-b["ground"]
        walls = []
        ring = b["ring"]
        for i, (a, c) in enumerate(zip(ring, ring[1:]+ring[:1])):
            L = math.dist(a, c)
            nx, ny = (c[1]-a[1])/L, -(c[0]-a[0])/L
            best = None
            if L >= 4:
                for k, (dx, dy) in DIRS.items():
                    if nx*dx+ny*dy > -.3:
                        continue
                    cal = cals[k]["per"][b["fid"]][:3]
                    rect, vis = rectify(k, cal, a, c, b["ground"], H)
                    meas = measure(rect, vis, b["floors"], H)
                    if meas is None or meas["visible"] < .25:
                        if REASONS is not None and meas is not None: REASONS["hidden"] = REASONS.get("hidden", 0)+1
                        continue
                    ops = openings(meas)
                    if ops is None:
                        if REASONS is not None: REASONS["no_openings"] = REASONS.get("no_openings", 0)+1
                        continue
                    q = ops["score"]*min(1, meas["visible"]/.6)*min(1, L/15)
                    if best is None or q > best["quality"]:
                        best = dict(view=k, quality=q, meas=meas, ops=ops, rect=rect, vis=vis)
            w = dict(index=i, a=list(a), b=list(c), length=round(L, 2))
            if best:
                m_, o_ = best["meas"], best["ops"]
                w.update(view=best["view"], score=round(o_["score"], 3), visible=round(m_["visible"], 2),
                         pitch=round(m_["pitch"], 3), coherence=round(m_["coherence"], 3), top=m_["top"],
                         first_line=m_["first_line"], lines=m_["lines"], period_floors=m_["period_floors"], floor_similarity=m_["floor_similarity"], tilt=round(m_["tilt"], 3),
                         rects=len(o_["openings"]), classes=o_["classes"], cell=o_["cell"], unit=o_["unit"],
                         colour=colour(m_, o_["openings"]), ground_floor=ground_band(best["rect"], best["vis"], m_, H))
                sheet.append((b["fid"], i, best))
            walls.append(w)
        good = [w for w in walls if w.get("score", 0) > .35]
        ref = max(good, key=lambda w: w["score"]*w["length"]) if good else None
        result.append(dict(fid=b["fid"], floors=b["floors"], ground=round(b["ground"], 2), roof=round(b["roof"], 2),
                           ring=[list(p) for p in ring], bdot_ring=[list(p) for p in b["bdot_ring"]], walls=walls,
                           reference_wall=ref["index"] if ref else None, roof_parts=roof_parts(ring, b["roof"])))
        print(b["fid"], "floors", b["floors"], "H %.1f" % H, "walls measured %d/%d good %d" % (
            sum("score" in w for w in walls), len(walls), len(good)),
            "ref", None if not ref else (ref["index"], ref["view"], ref["score"], ref["pitch"], ref["rects"], ref["unit"]),
            "ring %d->%d" % (len(b["bdot_ring"]), len(ring)), "roof parts", len(result[-1]["roof_parts"]),
            "ground floors", [w["ground_floor"]["kind"][0]+str(len(w["ground_floor"]["bays"])) for w in walls if w.get("ground_floor")], flush=True)
    if DEBUG:
        for fid, i, bst in sheet:
            if fid == DEBUG[0] and i == DEBUG[1]:
                S = bst["meas"]["strip"]
                S = np.nan_to_num((S-np.nanpercentile(S, 2))/(np.nanpercentile(S, 98)-np.nanpercentile(S, 2)+1e-6), nan=.5)
                Image.fromarray(bst["rect"]).save(D/f"facade_auto_{tag}_debug_rect.jpg")
                Image.fromarray(np.uint8(np.clip(S, 0, 1)*255)).resize((S.shape[1]*2, S.shape[0]*6)).save(D/f"facade_auto_{tag}_debug_strip.png")
    if REASONS is not None:
        print("failure reasons per wall view", REASONS, flush=True)
    (D/f"facade_auto_{tag}.json").write_text(json.dumps(dict(calibration=cals, buildings=result), indent=1))
    make_sheet(tag, sheet)


def make_sheet(tag, items, per_row=4):
    # Best wall per building, by quality: photo strip above, synthesized openings below.
    best = {}
    for fid, i, bst in items:
        if fid not in best or bst["quality"] > best[fid][1]["quality"]:
            best[fid] = (i, bst)
    tiles = []
    for fid, (i, bst) in best.items():
        rect = bst["rect"].copy()
        rect[~bst["vis"]] = (rect[~bst["vis"]]*.35).astype(np.uint8)
        im = Image.fromarray(rect)
        im.thumbnail((420, 420))
        S = bst["meas"]["strip"]
        S = np.nan_to_num((S-np.nanpercentile(S, 2))/(np.nanpercentile(S, 98)-np.nanpercentile(S, 2)+1e-6), nan=.5)
        both = np.vstack([np.tile(np.uint8(np.clip(S, 0, 1)*255), (3, 1)), np.full((4, S.shape[1]), 128, np.uint8),
                          np.tile(255-np.uint8(bst["ops"]["synth"]*200), (3, 1))])
        st = Image.fromarray(both).resize((420, 70))
        t = Image.new("RGB", (430, 500), "#202020")
        t.paste(im, (5, 5)); t.paste(st.convert("RGB"), (5, 425))
        tiles.append(t)
    if not tiles:
        return
    rows = (len(tiles)+per_row-1)//per_row
    cs = Image.new("RGB", (430*min(per_row, len(tiles)), 500*rows), "#000")
    for j, t in enumerate(tiles):
        cs.paste(t, (430*(j % per_row), 500*(j//per_row)))
    cs.save(D/f"facade_auto_{tag}_sheet.jpg", quality=82)


if __name__ == "__main__":
    if sys.argv[1] == "--debug":
        DEBUG = (int(sys.argv[2]), int(sys.argv[3]))
        sys.argv = sys.argv[3:]
    run(sys.argv[1], [int(a) for a in sys.argv[2:]])
