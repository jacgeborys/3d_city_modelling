"""Houses around the Old Town Market Square: front line, footprint split at the ridge, eave and ridge from LiDAR (py -3.8 -W ignore scripts/city_market_data.py, seconds).

Input: buildings.npz, local BDOT footprints, dsm_050.npy (ends at local y 1912; north of it the ridge is assumed 8 m above the eave). Output: data/work/city/market.json for city_market.py.
sheet(side): rectified photo of one side from two obliques, 14 px per metre, for reading windows and colours.
"""
import glob, json, sqlite3
import cv2
import numpy as np
import shapely
import city_lidar_roofs as L
import oblique_area as O
BDOT = glob.glob("D:/QGIS/bdot_basemap/Warszawa/*BUBD_A.gpkg")[0].replace("\\", "/"); C = np.array([904, 1882.]); R = 2 ** -.5; G = -10.2
VIEWS = {"NW": "NW", "NE": "NE", "SE": "SE", "SW": "SW"}; SKIP = {159342, 159344, 20887}


def fronts():
    b = np.load(L.D / "buildings.npz"); w = b["wv"]; c = w.mean(1); d = w[:, 1, :2] - w[:, 0, :2]; n_ = np.hypot(*d.T); n = np.c_[d[:, 1], -d[:, 0]] / np.maximum(n_, 1e-6)[:, None]; u, v = ((c[:, :2] - C) @ [R, R]), ((c[:, :2] - C) @ [-R, R]); nu, nv = n @ [R, R], n @ [-R, R]
    ok = (n_ > 3) & (w[:, 2, 2] - w[:, 0, 2] > 6) & (abs(u) < 60) & (abs(v) < 60); side = {"NW": ok & (nv < -.9) & (abs(v - 46) < 3) & (u < 37), "NE": ok & (nu < -.9) & (abs(u - 42.5) < 3) & (v < 32), "SE": ok & (nv > .9) & (abs(v + 48.5) < 2.5), "SW": ok & (nu > .9) & (u < -22) & (u > -45)}; out = {}
    for s, m in side.items(): i = np.flatnonzero(m); i = i[np.argsort(c[i, :2] @ (d[i[0]] / n_[i[0]]))]; out[s] = [(int(b["fid"][b["wb"][k]]), w[k, 0, :2].astype(float), w[k, 1, :2].astype(float)) for k in i]
    return out



SQUARE = {  # Castle Square and Krakowskie Przedmiescie: footprint, line of the fronts (south or west end first), houses along it (name, width)
 84057: ("KP", (1000.2, 1487.4), (994., 1520.), (("84057", 33.1),)), 69788: ("KP", (994., 1520.), (992.8, 1530.), (("69788", 10.1),)), 77067: ("KP", (992.4, 1529.9), (991.9, 1538.1), (("77067", 8.2),)), 82269: ("KP", (991.9, 1538.1), (991.1, 1546.9), (("82269", 8.8),)),
 163658: ("KP", (991.1, 1546.9), (989.6, 1566.9), (("163658a", 4.8), ("163658b", 15.2))), 35483: ("KP", (989.3, 1566.9), (988.8, 1577.), (("35483", 10.1),)),
 69616: ("SQ", (980.4, 1653.7), (995.3, 1672.4), (("69616a", 6.7), ("69616b", 4.9), ("69616c", 12.3))), 160188: ("SQ", (999.8, 1679.6), (1019.6, 1702.4), (("160188a", 9.1), ("160188b", 7.9), ("160188c", 13.2)))}


def square():
    """-> side, name, footprint number, front a-b, range along the front that belongs to the house (outer houses keep the rest of the footprint)."""
    for fid, (s, a, b, parts) in SQUARE.items():
        a, b = np.array(a), np.array(b); t = (b - a) / np.hypot(*(b - a)); x = 0.
        for i, (name, w) in enumerate(parts): yield s, name, fid, a + t * x, a + t * (x + w), (-90. if i == 0 else 0., 90. if i == len(parts) - 1 else w); x += w


def sheet(side, H=26., res=1 / 14):
    f = fronts()[side]; a, e = f[0][1], f[-1][2]; l = np.hypot(*(e - a)); z, t = np.meshgrid(np.arange(H, -2, -res), np.arange(0, l, res), indexing="ij"); out = []
    for k in VIEWS[side]:
        q = a + t[..., None] * (e - a) / l + np.array(O.D[k], float) * (O.S * z)[..., None]; X, Y = O.px(q[..., 0], q[..., 1]); x0, y0, x1, y1 = (int(p // 256) for p in (X.min(), Y.min(), X.max(), Y.max())); m = np.zeros(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256, 3), np.uint8)
        for i in range(x0, x1 + 1):
            for j in range(y0, y1 + 1):
                p = O.RAW / "oldtown" / k / f"{i}_{j}.jpg"
                if p.exists(): m[(j - y0) * 256:(j - y0 + 1) * 256, (i - x0) * 256:(i - x0 + 1) * 256] = cv2.resize(cv2.imread(str(p)), (256, 256))
        out.append(cv2.remap(m, (X - x0 * 256).astype(np.float32), (Y - y0 * 256).astype(np.float32), cv2.INTER_CUBIC))
    return np.vstack(out)


def main():
    db = sqlite3.connect("file:" + BDOT + "?mode=ro", uri=True); D = np.load(L.A / "dsm_050.npy", mmap_mode="r"); T = np.load(L.D / "terrain.npz"); st, h, cc = float(T["step"]), float(T["half"]), T["centre"]; out = []
    def dsm(p): i, j = int((L.Y1 - p[1]) / .5), int((p[0] - L.X0) / .5); return D[i, j] if 0 <= i < D.shape[0] and 0 <= j < D.shape[1] else np.nan
    jobs = [(s, str(f), f, a, b, (-90., 90.)) for s, F in fronts().items() for f, a, b in F if f not in SKIP] + list(square())
    for s, name, fid, a, b, own in jobs:
        if True:
            g = shapely.from_wkb(bytes(db.execute("select geometria from OT_BUBD_A where id=?", (fid,)).fetchone()[0][40:])); g = getattr(g, "geoms", [g])[0]; g = shapely.Polygon(np.array(g.exterior.coords) - [636409, 487105]).simplify(.4)
            t = (b - a) / np.hypot(*(b - a)); n = np.array([-t[1], t[0]])                                                             # n: into the house
            g = max(getattr(r := g.intersection(shapely.Polygon([a + t * x + n * v for x, v in ((own[0], -9), (own[1], -9), (own[1], 90), (own[0], 90))])), "geoms", [r]), key=lambda r: r.area)
            if fid == 92156: b = a + t * 8.4                                          # front drawn in two pieces
            out_ = min(0., float(((np.array(g.exterior.coords) - a) @ n).min())); a, b = (a + n * (out_ - .02), b + n * (out_ - .02)) if out_ < -.3 else (a, b)      # part of the front stands forward
            l = float(np.hypot(*(b - a))); prof = np.array([np.nanmedian([dsm(a + t * x + n * v) for x in np.linspace(1.2, l - 1.2, 7)]) for v in np.arange(6, 14, .5)]); p = (np.array(g.exterior.coords) - a); deep = float((p @ n).max())
            if np.isfinite(prof).sum() > 10: k = int(np.nanargmax(prof)); ridge, rd = float(min(prof[k], 17.)), float(6 + .5 * k)
            else: ridge, rd = None, 10.5
            rd = min(rd, deep - 6); big = 90.; q = lambda v0, v1: shapely.Polygon([a + t * x + n * v for x, v in ((-big, v0), (big, v0), (big, v1), (-big, v1))])
            parts = [max(getattr(r, "geoms", [r]), key=lambda r: r.area) for r in (g.intersection(q(-5, rd)), g.intersection(q(rd, big)))]; ring = lambda r: np.array(shapely.geometry.polygon.orient(r).exterior.coords)[:-1].round(3).tolist()
            m = (a + b) / 2 - n; out.append(dict(side=s, name=name, fid=fid, a=a.tolist(), b=b.tolist(), n=n.tolist(), ground=float(T["dem"][int((m[1] - cc[1] + h) / st), int((m[0] - cc[0] + h) / st)]), ridge=ridge, rd=rd, deep=deep, front=ring(parts[0]), back=ring(parts[1])))
    (L.D / "market.json").write_text(json.dumps(out)); print(len(out), "houses; ridge measured on", sum(h["ridge"] is not None for h in out), "| ground", min(h["ground"] for h in out).__round__(1), max(h["ground"] for h in out).__round__(1)); print([(h["name"], h["ridge"] and round(h["ridge"] - h["ground"], 1), h["rd"]) for h in out])


if __name__ == "__main__": main()
