"""Parked cars from 2025 LiDAR (classes 0/12, 0.4-2.6 m above ground) + 2025 ortho colour.
usage: python -I make_cars.py NAME  (needs data/work/NAME/car_pts.npy, dtm_1m.npy, ortho_10cm.jpg, BDOT10k)
-> data/work/NAME/cars.json [{x,y,z,hd,L,W,H,rgb}]  local coords, hd = heading (rad), z = ground
Blobs on a 0.25 m height grid outside building footprints; single cars by size, parking rows split into cars;
green blobs (hedges) rejected via the ortho. Cars are those parked at scan time (snapshot, not permanent)."""
import sys, json, numpy as np, cv2, geopandas as gpd
from rasterio import features
from rasterio.transform import from_origin
from scipy import ndimage as ndi
name = sys.argv[1]; W = f"D:/QGIS/flight_animation/data/work/{name}/"
B = json.load(open(W + "box.json")); X0, Y0 = B["X"], B["Y"]
P = np.load(W + "car_pts.npy"); g = np.load(W + "dtm_1m.npy"); n = g.shape[0]
def ground(x, y):
    return g[np.clip(((y + 350) / 700 * (n - 1)).round().astype(int), 0, n - 1), np.clip(((x + 350) / 700 * (n - 1)).round().astype(int), 0, n - 1)]
h = P[:, 2] - ground(P[:, 0], P[:, 1]); R = 0.25; N = int(700 / R)
ci = np.clip(((350 - P[:, 1]) / R).astype(int), 0, N - 1); cj = np.clip(((P[:, 0] + 350) / R).astype(int), 0, N - 1)
H = np.zeros((N, N), np.float32); np.maximum.at(H, (ci, cj), h)
fp = gpd.read_file("D:/QGIS/BODT10k/budynki.shp", bbox=(X0 - 360, Y0 - 360, X0 + 360, Y0 + 360))
bm = features.rasterize([gg.buffer(0.6) for gg in fp.geometry.translate(-X0, -Y0)], out_shape=(N, N), transform=from_origin(-350, 350, R, R)).astype(bool)
occ = (H > 0.9) & ~bm
occ = ndi.binary_closing(occ, iterations=1); occ = ndi.binary_opening(occ, iterations=1)
lab, nl = ndi.label(occ); objs = ndi.find_objects(lab)
ORT = cv2.imread(W + "ortho_10cm.jpg")[:, :, ::-1]
def ortho_rgb(x, y, hd, L, Wd):
    c, s = np.cos(hd), np.sin(hd); pts = []
    for u in np.linspace(-L * 0.3, L * 0.3, 7):
        for v in np.linspace(-Wd * 0.25, Wd * 0.25, 4): pts.append((x + c * u - s * v, y + s * u + c * v))
    pts = np.array(pts); px = ORT[np.clip(((350 - pts[:, 1]) * 10).astype(int), 0, 6999), np.clip(((pts[:, 0] + 350) * 10).astype(int), 0, 6999)].astype(float)
    lum = px.mean(1); keep = lum >= np.percentile(lum, 30)       # skip windscreen / shadow pixels
    return (np.median(px[keep], 0) / 255.0).tolist()
cars = []; st = dict(single=0, row=0, green=0, reject=0)
for k, sl in enumerate(objs, 1):
    m = lab[sl] == k; cnt = m.sum()
    if cnt < 40: continue
    rr, cc = np.nonzero(m); xs = -350 + (cc + sl[1].start + 0.5) * R; ys = 350 - (rr + sl[0].start + 0.5) * R
    hh = H[sl][m]; Hc = float(np.percentile(hh, 90))
    if not (1.1 <= Hc <= 2.6): st["reject"] += 1; continue
    mx, my = xs.mean(), ys.mean(); C = np.cov(np.vstack([xs - mx, ys - my])); ev, evec = np.linalg.eigh(C)
    ax = evec[:, 1]; hd = float(np.arctan2(ax[1], ax[0])); u = (xs - mx) * ax[0] + (ys - my) * ax[1]; v = -(xs - mx) * ax[1] + (ys - my) * ax[0]
    L = float(u.max() - u.min() + R); Wd = float(v.max() - v.min() + R); fill = cnt * R * R / (L * Wd)
    if fill < 0.5: st["reject"] += 1; continue
    rgb = ortho_rgb(mx, my, hd, min(L, 4.5), min(Wd, 1.8))
    if rgb[1] > rgb[0] + 0.04 and rgb[1] > rgb[2] + 0.04: st["green"] += 1; continue
    place = []
    if 3.3 <= L <= 6.5 and 1.4 <= Wd <= 2.5: place = [(mx, my, hd, L, Wd)]; st["single"] += 1
    elif 3.6 <= Wd <= 6.0 and L >= 4.0:          # side-by-side row: cars across the blob
        k_ = max(1, int(round(L / 2.45))); step = L / k_
        place = [(mx + ax[0] * (-L / 2 + step * (i + .5)), my + ax[1] * (-L / 2 + step * (i + .5)), hd + np.pi / 2, min(Wd, 4.8), min(step - 0.5, 1.9)) for i in range(k_)]; st["row"] += 1
    elif 1.4 <= Wd <= 2.5 and 6.5 < L <= 40:     # nose-to-tail row
        k_ = max(2, int(round(L / 5.0))); step = L / k_
        place = [(mx + ax[0] * (-L / 2 + step * (i + .5)), my + ax[1] * (-L / 2 + step * (i + .5)), hd, min(step - 0.6, 4.8), Wd) for i in range(k_)]; st["row"] += 1
    else: st["reject"] += 1; continue
    for (x, y, d, l, w) in place:
        cars.append(dict(x=round(float(x), 2), y=round(float(y), 2), z=round(float(ground(np.array([x]), np.array([y]))[0]), 2), hd=round(float(d), 3),
                         L=round(float(l), 2), W=round(float(min(max(w, 1.65), 2.0)), 2), H=round(min(Hc, 2.3), 2),
                         rgb=[round(c, 3) for c in (ortho_rgb(x, y, d, l, w) if len(place) > 1 else rgb)]))
json.dump(cars, open(W + "cars.json", "w")); print("cars", len(cars), st)
