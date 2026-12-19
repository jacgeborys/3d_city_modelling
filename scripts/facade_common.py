"""Shared facade helpers (system Python): walls from slices, oblique-set choice, rectified facade extraction.
Mapping (see HANDOFF s.4): wall point (x,y,zr) -> mosaic k at plan (x+sx*zr, y+sy*zr) -> affine A -> px; per-wall shear dl along wall."""
import json, numpy as np, cv2
R = "D:/QGIS/flight_animation/data/"

class Box:
    def __init__(s, name, slices="slices_reg"):
        s.W = W = R + f"work/{name}/"; s.slices = slices
        s.SH = json.load(open(W + "ukosne/shifts.json")); AF = json.load(open(W + "ukosne/affine.json"))
        s.A = np.array(AF["A"]); s.MW, s.MH = AF["W"], AF["H"]; s.names = [k for k in "NESW" if k in s.SH]
        shf = W + ("ukosne/shear.json" if slices == "slices" else "ukosne/shear_" + slices.split("_")[-1] + ".json")
        try: s.SHEAR = json.load(open(shf))
        except Exception: s.SHEAR = {}
        s.g = np.load(W + "dtm_1m.npy"); s.n = s.g.shape[0]; s.h = 350.0; s.img = {}

    def ground(s, x, y):
        g, n, h = s.g, s.n, s.h
        fx = np.clip((x + h) / (2 * h) * (n - 1), 0, n - 1.001); fy = np.clip((y + h) / (2 * h) * (n - 1), 0, n - 1.001)
        i0 = int(fy); j0 = int(fx); ty = fy - i0; tx = fx - j0
        return float(g[i0, j0] * (1 - ty) * (1 - tx) + g[i0 + 1, j0] * ty * (1 - tx) + g[i0, j0 + 1] * (1 - ty) * tx + g[i0 + 1, j0 + 1] * ty * tx)

    def walls(s, minL=4.0):
        def sa(r): r = np.array(r); return 0.5 * np.sum(r[:, 0] * np.roll(r[:, 1], -1) - np.roll(r[:, 0], -1) * r[:, 1])
        walls = {}
        for S in json.load(open(s.W + s.slices + ".json"))["slices"]:
            for P in S["polys"]:
                for ring, hole in [(P["ext"], False)] + [(hh, True) for hh in P["holes"]]:
                    ccw = sa(ring) > 0; out = ccw if not hole else (not ccw)
                    for i in range(len(ring)):
                        (x1, y1), (x2, y2) = ring[i], ring[(i + 1) % len(ring)]
                        L = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** .5
                        if L < minL: continue
                        nx, ny = ((y2 - y1) / L, -(x2 - x1) / L) if out else (-(y2 - y1) / L, (x2 - x1) / L)
                        key = tuple(sorted([(round(x1, 1), round(y1, 1)), (round(x2, 1), round(y2, 1))]))
                        w = walls.setdefault(key, dict(key=key, p=((x1, y1), (x2, y2)), n=(nx, ny), L=L, z0=S["z0"], z1=S["z1"]))
                        w["z0"] = min(w["z0"], S["z0"]); w["z1"] = max(w["z1"], S["z1"])
        return list(walls.values())

    def best_set(s, n):
        best = None; bd = 0.3
        for k in s.names:
            sx, sy = s.SH[k]; d = -(n[0] * sx + n[1] * sy) / (sx * sx + sy * sy) ** .5
            if d > bd: bd = d; best = k
        return best, bd

    def shift(s, w, k):
        sx, sy = s.SH[k]; key = w["key"]
        e = s.SHEAR.get("%.1f,%.1f,%.1f,%.1f" % (key[0][0], key[0][1], key[1][0], key[1][1]))
        if e and e["set"] == k: sx += e["dl"] * e["d"][0]; sy += e["dl"] * e["d"][1]
        return sx, sy

    def dsm(s):
        if not hasattr(s, "_dsm"):
            import rasterio
            B = json.load(open(s.W + "box.json")); r = rasterio.open(s.W + "dsm_025.tif"); a = r.read(1).astype(np.float32)
            a[a == -9999] = np.nan; a = np.nan_to_num(a - B["z0"], nan=0.0); t = r.transform
            s._dsm = (a, t.c - B["X"], t.f - B["Y"], t.a)       # array, local x0, local y0 (top), pixel size
        return s._dsm

    def visible(s, X, Y, Zabs, sx, sy, start=0.8, stop=80.0, step=0.5, margin=0.4):
        """True where the straight line from the wall point toward the oblique camera is free.
        Points along the ray (x - sx*s, y - sy*s, z + s) all map to the same mosaic pixel; DSM above the ray = occluded."""
        from scipy.ndimage import map_coordinates
        a, x0, y0, p = s.dsm(); vis = np.ones(X.shape, bool)
        for d in np.arange(start, stop, step):
            xs = X - sx * d; ys = Y - sy * d
            hz = map_coordinates(a, [(y0 - ys) / p, (xs - x0) / p], order=0, mode='nearest')
            vis &= ~(hz > Zabs + d + margin)
            if not vis.any(): break
        return vis

    def rectify(s, w, k=None, res=0.05, zmin=0.0, with_vis=False):
        """RGB facade image, rows = height above ground (top row = roof), cols = along wall p0->p1. Returns img, zb (ground), top."""
        if k is None: k, _ = s.best_set(w["n"])
        if k not in s.img: s.img[k] = cv2.imread(s.W + f"ukosne/{k}.jpg")
        (x1, y1), (x2, y2) = w["p"]; L = w["L"]; dx, dy = (x2 - x1) / L, (y2 - y1) / L
        zb = s.ground((x1 + x2) / 2, (y1 + y2) / 2); top = w["z1"] - zb
        sx, sy = s.shift(w, k)
        ts = np.arange(0, L, res); zs = np.arange(top, zmin, -res)
        T, Z = np.meshgrid(ts, zs); X = x1 + dx * T + sx * Z; Y = y1 + dy * T + sy * Z; A = s.A
        U = A[0, 0] * X + A[1, 0] * Y + A[2, 0]; V = A[0, 1] * X + A[1, 1] * Y + A[2, 1]
        im = cv2.remap(s.img[k], U.astype(np.float32), V.astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT)
        if not with_vis: return im, zb, top, k
        # visibility on a 4x coarser grid (0.2 m), using the TRUE (unsheared) camera direction
        q = 4; ssx, ssy = s.SH[k]
        Xc = (x1 + dx * T)[::q, ::q]; Yc = (y1 + dy * T)[::q, ::q]; Zc = (zb + Z)[::q, ::q]
        vc = s.visible(Xc, Yc, Zc, ssx, ssy, start=2.2 / max(np.hypot(ssx, ssy), 0.3)).astype(np.uint8)   # skip the building's own LiDAR overhang.astype(np.uint8)
        vis = cv2.resize(vc, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_NEAREST).astype(bool)
        vis &= im.sum(2) > 0
        return im, zb, top, k, vis
