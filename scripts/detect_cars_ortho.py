"""Vehicles from the 2025 ortho with a pretrained aerial detector (YOLOv8-OBB, DOTA classes 'small vehicle'/'large vehicle').
usage: python -I detect_cars_ortho.py NAME [conf=0.35] [debug.jpg]
-> data/work/NAME/cars.json [{x,y,z,hd,L,W,H,rgb,cls,conf}] local coords; 3D cars then sit exactly on the cars baked into the ortho.
Ortho: ortho_10cm.jpg (7000x7000, 10 px/m, centre = local 0,0). Tiles 1024 px, overlap 160 px, GPU if available."""
import sys, json, numpy as np, cv2
from ultralytics import YOLO
name = sys.argv[1]; conf = float(sys.argv[2]) if len(sys.argv) > 2 else 0.35; dbg = sys.argv[3] if len(sys.argv) > 3 else None
W = f"D:/QGIS/flight_animation/data/work/{name}/"
O = cv2.imread(W + "ortho_10cm.jpg"); Hh, Ww = O.shape[:2]; PX = 0.1
g = np.load(W + "dtm_1m.npy"); n = g.shape[0]
def ground(x, y): return float(g[int(np.clip(round((y + 350) / 700 * (n - 1)), 0, n - 1)), int(np.clip(round((x + 350) / 700 * (n - 1)), 0, n - 1))])
model = YOLO("yolov8s-obb.pt"); names = model.names
keep = {i for i, s in names.items() if s in ("small vehicle", "large vehicle")}
T, OV = 1024, 160; det = []
for y0 in range(0, Hh, T - OV):
    for x0 in range(0, Ww, T - OV):
        tile = O[y0:y0 + T, x0:x0 + T]
        if tile.shape[0] < 64 or tile.shape[1] < 64: continue
        r = model.predict(tile, conf=conf, imgsz=1024, verbose=False)[0]
        if r.obb is None or len(r.obb) == 0: continue
        for (cx, cy, w, h, a), c, p in zip(r.obb.xywhr.cpu().numpy(), r.obb.cls.cpu().numpy().astype(int), r.obb.conf.cpu().numpy()):
            if c not in keep: continue
            if w < h: w, h, a = h, w, a + np.pi / 2
            det.append((x0 + cx, y0 + cy, w, h, a, names[c], float(p)))
# de-duplicate tile overlaps (keep highest confidence within 1.5 m)
det.sort(key=lambda d: -d[6]); out = []; taken = []
for d in det:
    if any((d[0] - t[0]) ** 2 + (d[1] - t[1]) ** 2 < (1.5 / PX) ** 2 for t in taken): continue
    taken.append(d)
    px, py, w, h, a, cls, p = d; x = px * PX - 350; y = 350 - py * PX
    L, Wd = w * PX, h * PX
    if not (2.8 <= L <= 18 and 1.2 <= Wd <= 3.2): continue
    hd = -a   # image y points down -> flip angle
    big = cls == "large vehicle" or L > 6.5
    # colour: brighter 60 % of the inner box (skip windscreen/shadow)
    c_, s_ = np.cos(a), np.sin(a); pts = [(px + c_ * u - s_ * v, py + s_ * u + c_ * v) for u in np.linspace(-w * .3, w * .3, 7) for v in np.linspace(-h * .25, h * .25, 4)]
    pp = np.array(pts).astype(int); pix = O[np.clip(pp[:, 1], 0, Hh - 1), np.clip(pp[:, 0], 0, Ww - 1)][:, ::-1].astype(float)
    lum = pix.mean(1); rgb = (np.median(pix[lum >= np.percentile(lum, 40)], 0) / 255).tolist()
    out.append(dict(x=round(x, 2), y=round(y, 2), z=round(ground(x, y), 2), hd=round(float(hd), 3), L=round(L, 2), W=round(min(Wd, 2.6 if big else 2.0), 2),
                    H=2.9 if big else 1.5, rgb=[round(v, 3) for v in rgb], cls=cls, conf=round(p, 2)))
json.dump(out, open(W + "cars.json", "w"))
print("vehicles", len(out), "small", sum(o["cls"] == "small vehicle" for o in out), "large", sum(o["cls"] == "large vehicle" for o in out))
if dbg:
    v = O.copy()
    for d in taken:
        box = cv2.boxPoints(((d[0], d[1]), (d[2], d[3]), np.degrees(d[4]))).astype(np.int32); cv2.polylines(v, [box], True, (0, 0, 255), 3)
    cx, cy = int((180 + 350) * 10), int((350 + 60) * 10); cv2.imwrite(dbg, cv2.resize(v[cy - 600:cy + 600, cx - 600:cx + 600], (800, 800)))
