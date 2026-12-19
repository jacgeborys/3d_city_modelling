"""Pitched roofs from LiDAR for BDOT buildings: replaces the stacked-slice 'steps' above the eave by a roof surface.
usage: python -I make_roofs.py NAME
 reads  data/work/NAME/slices_reg_noroof.json (created from slices_reg.json on first run), bld_max_050.tif, BDOT10k
 writes data/work/NAME/slices_reg.json (slices above each pitched building's eave removed) and roofs.json:
        [{bid, zcut, verts:[[x,y,z]..], tris:[[i,j,k]..], ring:[[x,y,zroof]..]}]  (local coords, z = ASL - z0)
Pitched = >= 35 % of roof cells slope 15-60 deg (median-filtered 0.5 m LiDAR building heights)."""
import sys, os, json, shutil, numpy as np, rasterio, geopandas as gpd
from rasterio import features
from scipy import ndimage as ndi
from scipy.spatial import Delaunay
import shapely
from shapely.geometry import Polygon, Point
name = sys.argv[1]; W = f"D:/QGIS/flight_animation/data/work/{name}/"
if not os.path.exists(W + "slices_reg_noroof.json"): shutil.copy(W + "slices_reg.json", W + "slices_reg_noroof.json")
B = json.load(open(W + "box.json")); X0, Y0, Z0 = B["X"], B["Y"], B["z0"]
r = rasterio.open(W + "bld_max_050.tif"); A = r.read(1).astype(np.float32); A[A == -9999] = np.nan; T = r.transform
Af = np.where(np.isfinite(A), A, -999); Af = ndi.median_filter(Af, 3); A = np.where(Af > -900, Af - Z0, np.nan)
fp = gpd.read_file("D:/QGIS/BODT10k/budynki.shp", bbox=(X0 - 360, Y0 - 360, X0 + 360, Y0 + 360))
Araw = np.where(np.isfinite(r.read(1)) & (r.read(1) != -9999), r.read(1) - Z0, np.nan).astype(np.float32)
Araw = np.where(np.isfinite(Araw), Araw, A)   # roof surface: unfiltered heights (sharp dormers/ridges)
def sample(x, y):  # local coords -> roof height (local z), nan outside data
    c = ((x + X0) - T.c) / T.a; rr = ((y + Y0) - T.f) / T.e
    return ndi.map_coordinates(np.nan_to_num(Araw, nan=-99), [rr, c], order=0, mode='nearest')
import cv2
ORT = cv2.imread(W + "ortho_10cm.jpg")[:, :, ::-1]   # RGB, 10 px/m, centre = local 0,0
S = json.load(open(W + "slices_reg_noroof.json")); levels = [s["z1"] for s in S["slices"]]
roofs = []; cut = []
for bid, g in enumerate(fp.geometry):
    if g is None or g.area < 30: continue
    gl = shapely.affinity.translate(g.buffer(0), -X0, -Y0)
    if gl.geom_type != "Polygon": continue
    m = features.rasterize([g], out_shape=A.shape, transform=T).astype(bool) & np.isfinite(A)
    if m.sum() < 60: continue
    gy, gx = np.gradient(np.where(m, A, np.nan), 0.5); slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    sl = slope[m & np.isfinite(slope)]
    if len(sl) < 40 or ((sl > 15) & (sl < 60)).mean() < 0.35: continue
    # eave: low quantile of heights 0.3-1.2 m inside the outline
    inner = features.rasterize([g.buffer(-1.2)], out_shape=A.shape, transform=T).astype(bool) if g.buffer(-1.2).area > 0 else np.zeros_like(m)
    band = m & ~inner; hb = A[band]; hb = hb[hb > 2.5]
    if len(hb) < 20: continue
    eave = float(np.percentile(hb, 10)); top = float(np.nanmax(A[m]))
    if top - eave < 2.0: continue
    zcut = max([lv for lv in levels if lv <= eave + 0.2] or [None]) if any(lv <= eave + 0.2 for lv in levels) else None
    if zcut is None: continue
    # roof surface: boundary ring (0.5 m spacing, height sampled 0.4 m inside) + interior 0.5 m grid points
    ext = gl.exterior; n = max(int(ext.length / 0.5), 8); ring = []
    for i in range(n):
        p = ext.interpolate(i / n, normalized=True); q = ext.interpolate((i + 1) / n, normalized=True)
        dx, dy = q.x - p.x, q.y - p.y; L = max(np.hypot(dx, dy), 1e-6); nx, ny = -dy / L, dx / L
        if not gl.contains(Point(p.x + nx * 0.4, p.y + ny * 0.4)): nx, ny = -nx, -ny
        ring.append([p.x, p.y, p.x + nx * 0.4, p.y + ny * 0.4])
    ring = np.array(ring); hr = sample(ring[:, 2], ring[:, 3]); hr = np.where(hr < zcut, zcut, hr)
    xs = np.arange(gl.bounds[0], gl.bounds[2], 0.5); ys = np.arange(gl.bounds[1], gl.bounds[3], 0.5); GX, GY = np.meshgrid(xs, ys)
    inside = shapely.contains_xy(gl.buffer(-0.35), GX.ravel(), GY.ravel()); gp = np.c_[GX.ravel()[inside], GY.ravel()[inside]]
    hg = sample(gp[:, 0], gp[:, 1]); hg = np.where(hg < zcut, zcut, hg)
    P2 = np.r_[ring[:, :2], gp]; Z = np.r_[hr, hg]
    tri = Delaunay(P2); c = P2[tri.simplices].mean(1); keep = shapely.contains_xy(gl, c[:, 0], c[:, 1])
    sh = gl.buffer(-0.8); sh = sh if not sh.is_empty else gl
    mk = np.zeros(ORT.shape[:2], np.uint8); cv2.fillPoly(mk, [np.round((np.array(sh.exterior.coords) * [10, -10]) + 3500).astype(np.int32)], 1)
    px = ORT[mk > 0].astype(np.float32); lum = px.mean(1)
    rc = np.median(px[(lum > np.percentile(lum, 35)) & (lum < np.percentile(lum, 95))], 0) / 255.0 if len(px) > 50 else np.array([0.5, 0.45, 0.4])   # sunlit roof colour
    roofs.append(dict(bid=bid, col=[round(float(v), 3) for v in rc], zcut=round(zcut, 2), eave=round(eave, 2), top=round(top, 2),
                      verts=np.round(np.c_[P2, Z], 2).tolist(), tris=tri.simplices[keep].tolist(), ring=np.round(np.c_[ring[:, :2], hr], 2).tolist()))
    cut.append((gl.buffer(0.4, join_style=2), zcut))
# remove slice parts of pitched buildings above their cut level
nrm = 0
for s in S["slices"]:
    newp = []
    for Pp in s["polys"]:
        poly = Polygon(Pp["ext"], Pp["holes"]).buffer(0)
        for cg, zc in cut:
            if s["z0"] >= zc - 0.01 and poly.intersects(cg): poly = poly.difference(cg); nrm += 1
        for q in ([poly] if poly.geom_type == "Polygon" else [q for q in getattr(poly, "geoms", []) if q.geom_type == "Polygon"]):
            if q.area < 6: continue
            f = lambda cs: [[round(x, 2), round(y, 2)] for x, y in cs][:-1]
            newp.append(dict(ext=f(q.exterior.coords), holes=[f(rr.coords) for rr in q.interiors if Polygon(rr).area > 8]))
    s["polys"] = newp
json.dump(S, open(W + "slices_reg.json", "w")); json.dump(roofs, open(W + "roofs.json", "w"))
print("pitched roofs", len(roofs), "tris", sum(len(r_["tris"]) for r_ in roofs), "slice parts cut", nrm)
