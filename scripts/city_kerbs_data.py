"""Real edges of the asphalt in the centre (py -3.8): lanes that widen at junctions, traffic islands, bays, instead of road axes with a constant width.

  py -3.8 -W ignore scripts/city_kerbs_data.py [test x0 y0 size out.jpg]     -> data/work/city/ground_core2.png (ground_core.png with the asphalt and paving channels corrected) and kerbs.npz (kerb lines, metres)
A small classifier learns asphalt against paving and grass from the BDOT10k surfaces (colour of the 5 cm photo, laser reflectivity) and is then read back at 0.25 m.
Trees, vehicles and roofs hide the ground: there the road map decides. Outside the photo nothing changes. Plac Bankowy was a building site in 2025, its square is laid out in city_bankowy.py.
"""
import json, os, sys, time; os.environ.setdefault("LOKY_MAX_CPU_COUNT", "8"); os.environ.setdefault("OMP_NUM_THREADS", "1")      # workers must not start 16 threads each
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import cv2
import numpy as np
cv2.setNumThreads(1)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import city_paint_data as P
from city_ground import SHEETS, STEPS
D = P.D; R = .25; W, S0, SIZE, N = SHEETS["core"]; T = 120.; PAD = 9.; _m = {}
SITE = np.array(P.SITE, float)      # Plac Bankowy, building site on the 2025 photo, a square since


def maps():
    if not _m:
        g = cv2.imdecode(np.fromfile(str(D / "ground_core.png"), np.uint8), -1); _m.update(g=g[..., [2, 1, 0, 3]], i=np.load(D / "intensity.npy", mmap_mode="r"), cars=np.load(D / "cars_2025.npy"))
    return _m


def sample(a, u, v):
    return cv2.remap(np.asarray(a[max(0, int(v.min()) - 2):int(v.max()) + 3, max(0, int(u.min()) - 2):int(u.max()) + 3]), (u - max(0, int(u.min()) - 2)).astype(np.float32), (v - max(0, int(v.min()) - 2)).astype(np.float32), cv2.INTER_LINEAR)


def read(x0, y0, size):
    """-> features (n, n, k), distance maps (n, n, 4), hidden mask"""
    M = maps(); n = round((size + 2 * PAD) / R); X, Y = x0 - PAD, y0 + size + PAD; im = P.ortho(X, y0 - PAD, x0 + size + PAD, Y, .125); have = cv2.resize(im.max(2), (n, n), interpolation=cv2.INTER_AREA) > 0; im = cv2.morphologyEx(im, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))); im = cv2.resize(im, (n, n), interpolation=cv2.INTER_AREA).astype(np.float32)      # white stripes are taken out first, or hatching and crossings look like paving
    xs, ys = np.meshgrid(X + (np.arange(n) + .5) * R, Y - (np.arange(n) + .5) * R); d = (sample(M["g"], (xs - W) / SIZE * N - .5, (S0 + SIZE - ys) / SIZE * N - .5).astype(np.float32) - 128) / STEPS
    I = np.asarray(M["i"][int((1940 - Y) / .5):int((1940 - Y) / .5) + n // 2 + 1, int((X + 2050) / .5):int((X + 2050) / .5) + n // 2 + 1], np.float32) if X > -2050 and Y < 1940 else np.zeros((n // 2 + 1,) * 2, np.float32)
    q = np.zeros((n // 2 + 1,) * 2, np.float32); q[:I.shape[0], :I.shape[1]] = I; k = (q > 0).astype(np.float32); a, b = cv2.GaussianBlur(q, (0, 0), 1.3), cv2.GaussianBlur(k, (0, 0), 1.3); inten = np.where(b > .15, a / np.maximum(b, 1e-3), -1).astype(np.float32); inten = cv2.resize(inten, (n, n), interpolation=cv2.INTER_NEAREST)
    s = im.sum(2) + 6; l = np.log(s); m = cv2.medianBlur(im.astype(np.uint8), 5).astype(np.float32); ms = m.sum(2) + 6; big = cv2.GaussianBlur(l, (0, 0), 6); sd = np.sqrt(np.maximum(cv2.GaussianBlur(l * l, (0, 0), 3) - cv2.GaussianBlur(l, (0, 0), 3) ** 2, 0))
    F = np.dstack([np.log(ms), m[..., 0] / ms, m[..., 2] / ms, m[..., 1] / ms, big, sd, inten]); green = (m[..., 1] > m[..., 0] * 1.06) & (m[..., 1] > m[..., 2] * 1.1)
    c = M["cars"]; c = c[(abs(c[:, 0] - x0 - size / 2) < size / 2 + PAD + 9) & (abs(c[:, 1] - y0 - size / 2) < size / 2 + PAD + 9)]; hid = np.zeros((n, n), np.uint8)
    for v in c: cv2.fillPoly(hid, [np.round((cv2.boxPoints(((float(v[0]), float(v[1])), (float(v[2]) + 1.2, float(v[3]) + 1.4), float(np.degrees(v[4])))) - (X, Y)) * (16 / R, -16 / R)).astype(np.int32)], 1, shift=4)
    if "tr" not in M: q = np.load(D / "trees_v2.npz"); M["tr"] = np.c_[q["xyz"][:, :2], q["r"]]
    q = M["tr"]; q = q[(abs(q[:, 0] - x0 - size / 2) < size / 2 + PAD + 9) & (abs(q[:, 1] - y0 - size / 2) < size / 2 + PAD + 9)]; [cv2.circle(hid, (int((x - X) / R), int((Y - y) / R)), max(1, int(r * .9 / R)), 1, -1) for x, y, r in q]; hid[cv2.GaussianBlur(ms, (0, 0), 3) < 105] = 1      # crowns and deep shade: there the road map decides
    return F, d, (hid > 0) | ~have | (green & (inten < 0)), have, X, Y


def rows(a):
    x, y = a; F, d, hid, have, _, _ = read(x, y, T); rng = np.random.default_rng(int(abs(x) * 7 + abs(y))); pos = (d[..., 0] > 1.) & ~hid; neg = (d[..., 0] < -2.2) & ((d[..., 1] > .5) | (d[..., 3] > .5)) & ~hid; out = []
    for m, l in ((pos, 1), (neg, 0)):
        i = np.flatnonzero(m); i = rng.choice(i, min(len(i), 700), replace=False) if len(i) else i; out.append(np.c_[F.reshape(-1, F.shape[2])[i], np.full(len(i), l)])
    return np.vstack(out)


def tile(a):
    """Asphalt score of one tile (positive = asphalt) at 0.25 m."""
    x, y, size, model = a; F, d, hid, have, X, Y = read(x, y, size)
    if not have.any(): return None
    go = d[..., 0] > -7; p = np.full(hid.shape, .02); p[go] = np.clip(model.predict_proba(F[go])[:, 1], .02, .98) if go.any() else 0; l = np.log(p / (1 - p)).astype(np.float32); near = np.clip(.5 + d[..., 0] / 1.6, -5, 2.2) + crossing(X, Y, hid.shape[0], d); w = np.where(hid, .06, 1.).astype(np.float32)      # how far the road map trusts a place
    l = cv2.GaussianBlur(l * w, (0, 0), 1.8) / cv2.GaussianBlur(w, (0, 0), 1.8); v = cv2.GaussianBlur(w, (0, 0), 1.8); z = np.where(d[..., 0] < -7, -4, l * (.25 + .75 * v) + near); z = cv2.GaussianBlur(z.astype(np.float32), (0, 0), 2.3); m = (z > 0).astype(np.uint8)
    for val, least in ((0, 2.2), (1, 14.)):                                     # islands from 2.2 m2, stray asphalt from 14 m2
        N_, lab, st, _ = cv2.connectedComponentsWithStats((m == val).astype(np.uint8), connectivity=4); bad = np.flatnonzero(st[:, 4] * R * R < least); m[np.isin(lab, bad[bad > 0])] = 1 - val
    z = np.where(m > 0, np.maximum(z, .15), np.minimum(z, -.15)); k = int(PAD / R); return x, y, np.clip(z, -3, 3)[k:-k, k:-k], have[k:-k, k:-k], d[k:-k, k:-k, 0]


def crossing(X, Y, n, d):
    """Crossings known to OSM count for asphalt within the mapped carriageway."""
    if "x" not in _m: _m["x"] = P.crossings()
    c = _m["x"]; c = c[(c[:, 0] > X - 8) & (c[:, 0] < X + n * R + 8) & (c[:, 1] < Y + 8) & (c[:, 1] > Y - n * R - 8)]; m = np.zeros((n, n), np.float32); [cv2.circle(m, (int((x - X) / R), int((Y - y) / R)), int(5 / R), 1., -1) for x, y in c]; return cv2.GaussianBlur(m, (0, 0), 3) * 2.5 * (d[..., 0] > .2)


def fit():
    from sklearn.ensemble import HistGradientBoostingClassifier
    rng = np.random.default_rng(1); J = [(x, y) for x in np.arange(-1790, 2150, T) for y in np.arange(-2480, 1820, T)]; J = [J[i] for i in rng.choice(len(J), 260, replace=False)]
    with ProcessPoolExecutor(6) as ex: A = np.vstack(list(ex.map(rows, J, chunksize=5)))
    i = rng.permutation(len(A)); A = A[i]; n = int(len(A) * .85); m = HistGradientBoostingClassifier(max_iter=150, max_leaf_nodes=24, learning_rate=.12, min_samples_leaf=60).fit(A[:n, :-1], A[:n, -1]); print("training points", n, "agreement with the map on the rest", round(m.score(A[n:, :-1], A[n:, -1]), 3), flush=True); return m


def shape():
    """Second step (15 s): the photo corrects the map only where they differ by more than about two metres, so kerbs stay straight -> ground_core2.png, kerbs.npz"""
    t = time.time(); A = np.load(D / "asphalt.npz"); sh = tuple(A["shape"]); f = lambda k: np.unpackbits(A[k])[:sh[0] * sh[1]].reshape(sh); y1 = float(A["y1"]); x1 = -1790 + sh[1] * R; Z = np.where(f("m") > 0, 1., -3.).astype(np.float32); H = f("have") > 0
    u, v = np.meshgrid((-1790 + (np.arange(sh[1]) + .5) * R - W) / SIZE * N - .5, (S0 + SIZE - y1 + (np.arange(sh[0]) + .5) * R) / SIZE * N - .5); G = np.empty(sh, np.uint8)
    for i in range(0, sh[0], 2000): G[i:i + 2000] = sample(maps()["g"], u[i:i + 2000], v[i:i + 2000])[..., 0] > 128
    X = cv2.morphologyEx(((Z > 0) != (G > 0)).astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))); q = np.load(D / "trees_v2.npz"); c = np.zeros(sh, np.uint8); [cv2.circle(c, (int((x + 1790) / R), int((y1 - y) / R)), int((r + .6) / R), 1, -1) for x, y, r in zip(*q["xyz"][:, :2].T, q["r"])]
    f_ = D / "green_1m.npy"                                                      # crowns missing from the tree list, and deep shade, from the photo itself
    if not f_.exists(): k = 200; q = np.zeros((sh[0] // 4, sh[1] // 4), np.uint8); [q.__setitem__((slice(i, i + k), slice(j, j + k)), (lambda o: ((o[..., 1] > o[..., 0] * 1.05) & (o[..., 1] > o[..., 2] * 1.12) & (o.sum(2) < 330)) | (o.sum(2) < 110))(cv2.resize(P.ortho(-1790 + j, y1 - i - k, -1790 + j + k, y1 - i, .25)[..., :3], (k, k), interpolation=cv2.INTER_AREA).astype(int))[:q.shape[0] - i, :q.shape[1] - j]) for i in range(0, q.shape[0], k) for j in range(0, q.shape[1], k)]; np.save(f_, q)
    q = np.load(f_); c |= cv2.resize(q, (q.shape[1] * 4, q.shape[0] * 4), interpolation=cv2.INTER_NEAREST)[:sh[0], :sh[1]] if q.shape[0] * 4 == sh[0] and q.shape[1] * 4 == sh[1] else cv2.resize(q, sh[::-1], interpolation=cv2.INTER_NEAREST)
    for x0, y0, x1_, y1_ in ((-130, -95, 2, -44),): X[int((y1 - y1_) / R):int((y1 - y0) / R), int((x0 + 1790) / R):int((x1_ + 1790) / R)] = 0      # drive behind the grove by Ilmet, all in shade on the photo
    n, lab, st, _ = cv2.connectedComponentsWithStats(X, connectivity=4); hid = np.bincount(lab.ravel(), c.ravel(), n) / st[:, 4]; X[(hid > .3)[lab]] = 0; print("patches corrected", int((hid <= .3).sum()), "left to the map under trees", int((hid > .3).sum())); del c      # nothing is read through crowns: such a patch keeps the map's edge
    m = (G ^ X).astype(np.uint8)
    for val, least in ((0, 6.), (1, 14.)): n, lab, st, _ = cv2.connectedComponentsWithStats((m == val).astype(np.uint8), connectivity=4); bad = st[:, 4] * R * R < least; bad[0] = False; m[bad[lab]] = 1 - val
    Z = np.where(m > 0, 1., -3.).astype(np.float32); del u, v, G, X, m
    cv2.fillPoly(Z, [np.round((SITE - (-1790, y1)) * (1 / R, -1 / R)).astype(np.int32)], -3.); M = (Z > 0).astype(np.uint8); H = cv2.erode(H.astype(np.uint8), np.ones((25, 25), np.uint8))
    # signed distance at the resolution of the sheet
    sd = np.where(M > 0, cv2.distanceTransform(M, cv2.DIST_L2, 5) * R - R / 2, R / 2 - cv2.distanceTransform(1 - M, cv2.DIST_L2, 5) * R).astype(np.float32); sd = cv2.GaussianBlur(sd, (0, 0), 1.5); g = maps()["g"].copy(); px = SIZE / N; js = np.arange(N); X = W + (js + .5) * px; Y = S0 + SIZE - (js + .5) * px; J_ = np.flatnonzero((X > -1785) & (X < x1 - 5)); I_ = np.flatnonzero((Y > -2475) & (Y < y1 - 5)); u, v = np.meshgrid((X[J_] + 1790) / R - .5, (y1 - Y[I_]) / R - .5)
    a = cv2.remap(sd, u.astype(np.float32), v.astype(np.float32), cv2.INTER_LINEAR); ok = cv2.remap(H, u.astype(np.float32), v.astype(np.float32), cv2.INTER_NEAREST) > 0; s = g[I_[0]:I_[-1] + 1, J_[0]:J_[-1] + 1].astype(np.float32); old = (s[..., 0] - 128) / STEPS; pave = (s[..., 1] - 128) / STEPS; lawn = (s[..., 3] - 128) / STEPS; soft = (s[..., 2] - 128) / STEPS
    lost = np.minimum(old + .3, -a); pave2 = np.maximum(pave, np.where(old > -.3, lost, -9)); new = np.where(ok, a, old)      # asphalt that is not there becomes paving
    for i, c in ((0, new), (1, np.where(ok, np.minimum(pave2, 9), pave)), (2, soft), (3, lawn)): s[..., i] = np.clip(128 + c * STEPS, 0, 255)
    g[I_[0]:I_[-1] + 1, J_[0]:J_[-1] + 1] = s.astype(np.uint8); cv2.imencode(".png", g[..., [2, 1, 0, 3]], [cv2.IMWRITE_PNG_COMPRESSION, 4])[1].tofile(str(D / "ground_core2.png"))
    C, _ = cv2.findContours(cv2.resize(((sd > 0) & (H > 0)).astype(np.uint8), None, fx=2, fy=2, interpolation=cv2.INTER_LINEAR), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE); L = []; edge = cv2.erode(H, np.ones((9, 9), np.uint8))
    for c in C:
        if len(c) < 40: continue
        p = c.reshape(-1, 2).astype(np.float32); k = 15; p = np.stack([np.convolve(np.r_[p[-k:, i], p[:, i], p[:k, i]], np.ones(2 * k + 1) / (2 * k + 1), "valid") for i in (0, 1)], 1); q = cv2.approxPolyDP(p.astype(np.float32).reshape(-1, 1, 2), .5, True).reshape(-1, 2); q = np.vstack([q, q[:1]]) * R / 2; q = np.c_[-1790 + q[:, 0], y1 - q[:, 1]]; L.append(q)
    n = [len(q) for q in L]; np.savez(D / "kerbs.npz", p=np.vstack(L).astype(np.float32), n=n); print("kerb lines", len(L), "km", round(sum(np.hypot(*np.diff(q, axis=0).T).sum() for q in L) / 1000), "changed cells", round(float(((new > 0) != (old > 0)).mean() * 100), 1), "% s", round(time.time() - t))


if __name__ == "__main__" and sys.argv[1:] == ["shape"]: shape(); sys.exit()

if __name__ == "__main__":
    import joblib
    t = time.time(); f = D / "asphalt_model.joblib"; new = not f.exists(); model = fit() if new else joblib.load(f); new and joblib.dump(model, f); print("model s", round(time.time() - t), flush=True)
    if sys.argv[1:2] == ["test"]:
        x, y, s = map(float, sys.argv[2:5]); _, _, z, _, d = tile((x, y, s, model)); im = cv2.resize(P.ortho(x, y, x + s, y + s)[..., ::-1], None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA).copy(); u = lambda a: cv2.resize(a.astype(np.float32), im.shape[1::-1], interpolation=cv2.INTER_LINEAR)
        for a, c in ((d, (0, 200, 255)), (z, (0, 0, 255))): C, _ = cv2.findContours((u(a) > 0).astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE); cv2.drawContours(im, C, -1, c, 2)
        cv2.imwrite(sys.argv[5], im); sys.exit()
    J = [(x, y, T, model) for x in np.arange(-1790, 2230, T) for y in np.arange(-2480, 1810, T)]; x1, y1 = J[-1][0] + T, J[-1][1] + T; nx, ny = round((x1 + 1790) / R), round((y1 + 2480) / R); Z = np.full((ny, nx), -3, np.float32); H = np.zeros((ny, nx), bool)
    with ProcessPoolExecutor(6) as ex:
        for r in ex.map(tile, J, chunksize=6):
            if r is None: continue
            i, j = round((y1 - r[1] - T) / R), round((r[0] + 1790) / R); k = r[2].shape[0]; Z[i:i + k, j:j + k] = r[2]; H[i:i + k, j:j + k] = r[3]
    print("tiles", len(J), "s", round(time.time() - t), flush=True); np.savez_compressed(D / "asphalt.npz", m=np.packbits(Z > 0), have=np.packbits(H), shape=Z.shape, x0=-1790., y1=y1, r=R); shape()
