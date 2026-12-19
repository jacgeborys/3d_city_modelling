"""PZU Tower (al. Jana Pawla II 24): offline LiDAR fit for onz_pzu.py.
Run with QGIS Python: python -B -I scripts/onz_pzu_fit.py  -> output/diagnostics/PZU_fit.json
Inputs: 2025 LiDAR sheet N-34-138-B-d-2-2-4-2 (cropped once to PZU_2025_all.csv), BDOT10k building 99279.
"""
import json
import os
import subprocess
from pathlib import Path
os.add_dll_directory(r"C:\Program Files\QGIS 3.28.3\bin")
from osgeo import ogr
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
D = ROOT/"output/diagnostics"
ORIGIN = np.array([636409, 487105, 113.96136474609375])
QGIS = Path(r"C:\Program Files\QGIS 3.28.3")
LAZ = ROOT/"data/raw/lidar_2025_onz/83230_1742622_N-34-138-B-d-2-2-4-2.laz"
CROP = D/"PZU_2025_all.csv"
BDOT = Path(os.getenv("WARSAW_BDOT", "D:/QGIS/bdot_basemap/Warszawa"))/"PL.PZGiK.330.BDOT10k.1465__OT_BUBD_A.gpkg"
BDOT_ID = 99279


def crop():
    if CROP.is_file():
        return
    pipe = [str(LAZ), {"type": "filters.crop", "bounds": "([636315,636440],[487420,487550])"},
            {"type": "writers.text", "filename": str(CROP), "precision": 3, "keep_unspecified": False,
             "order": "X,Y,Z,Classification,Intensity,ReturnNumber,NumberOfReturns,Red,Green,Blue"}]
    subprocess.run([str(QGIS/"bin/pdal.exe"), "pipeline", "--stdin"], input=json.dumps(pipe).encode(), check=True)


def footprint():
    ds = ogr.Open(str(BDOT))
    layer = ds.GetLayer(0)
    f = layer.GetFeature(BDOT_ID)
    g = f.GetGeometryRef()
    ring = g.GetGeometryRef(0)
    if ring.GetGeometryName() != "LINEARRING":
        ring = ring.GetGeometryRef(0)
    pts = [(ring.GetX(i)-ORIGIN[0], ring.GetY(i)-ORIGIN[1]) for i in range(ring.GetPointCount()-1)]
    assert f.GetField("LICZBAKONDYGNACJI") == 28 and 1700 < g.GetArea() < 1740
    return pts


def line(a, o, m):
    """Robust a = slope*o + icpt fit on mask m."""
    slope, icpt = 0.0, float(np.median(a[m]))
    for lim in (1, .5, .3, .2, .15):
        k = m & (abs(a-(slope*o+icpt)) < lim)
        slope, icpt = np.polyfit(o[k], a[k], 1)
    return float(slope), float(icpt), int(k.sum()), float(np.median(abs(a[k]-(slope*o[k]+icpt))))


def circle(u, v, m):
    x, y = u[m], v[m]
    s = np.linalg.lstsq(np.column_stack((x, y, np.ones_like(x))), x*x+y*y, rcond=None)[0]
    cx, cy = s[0]/2, s[1]/2
    return float(cx), float(cy), float(np.sqrt(s[2]+cx*cx+cy*cy))


def period(z, lo=3.0, hi=4.2):
    trial = np.arange(lo, hi, .001)
    power = np.abs(np.exp(2j*np.pi*z[:, None]/trial).mean(axis=0))
    p = float(trial[power.argmax()])
    phase = float((np.angle(np.exp(2j*np.pi*z/p).mean())*p/(2*np.pi)) % p)
    return p, phase, float(power.max())


def survey():
    a = np.loadtxt(CROP, delimiter=",", skiprows=1)
    P = a[:, :3]-ORIGIN
    cls = a[:, 3]
    wall = (cls == 6) & (P[:, 2] > 25) & (P[:, 2] < 80) & (P[:, 0] > -70) & (P[:, 0] < -5) & (P[:, 1] > 335) & (P[:, 1] < 415)
    ctr = P[wall, :2].mean(axis=0)
    w, vec = np.linalg.eigh(np.cov((P[wall, :2]-ctr).T))
    va = vec[:, 1] if vec[1, 1] > 0 else -vec[:, 1]
    ua = np.array([va[1], -va[0]])
    u, v = ((P[:, :2]-ctr)@ua), ((P[:, :2]-ctr)@va)
    z = P[:, 2]
    b = cls == 6
    shaft = b & (z > 14) & (z < 85)
    cx, cy, r = circle(u, v, shaft & (v > 4) & (np.hypot(u-1, v-5) > 15) & (np.hypot(u-1, v-5) < 23))
    ring = shaft & (abs(np.hypot(u-cx, v-cy)-r) < .25) & (v > 6)
    ring_res = float(np.median(abs(np.hypot(u[ring]-cx, v[ring]-cy)-r)))
    west = line(u, v, shaft & (u < -16) & (u > -21) & (v < -3) & (v > -29))
    south = line(v, u, shaft & (v < -25) & (v > -30) & (u > -19) & (u < 13))
    assert 19.2 < r < 19.6 and ring_res < .05 and west[3] < .05 and south[3] < .05, (r, ring_res, west, south)
    pitch, phase, coh = period(z[ring & (z > 14) & (z < 80)])
    assert abs(pitch-3.298) < .01 and coh > .3, (pitch, coh)

    def rows(mask, lo, hi):
        return [float(np.median(z[mask & (v >= q) & (v < q+2)])) for q in range(lo, hi, 2)]
    roof = b & (z > 83) & (z < 92)
    slab_roof = float(np.median(rows(roof, -29, -19)))
    drum_roof = float(np.median(rows(roof, 3, 11)))
    box = b & (z > 95.5) & (z < 98.5) & (u > -16) & (u < 12) & (v > -26) & (v < 3)
    podium = b & (z > 5) & (z < 14) & (np.hypot(u-cx, v-cy) > r+1) & (np.hypot(u-cx, v-cy) < r+10)
    sky = [(q+1, float(np.median(z[(b | (cls == 0)) & (z > 89.8) & (u > -9) & (u < 8) & (v >= q) & (v < q+2)])))
           for q in range(2, 16, 2)]
    slope = np.polyfit([s[0] for s in sky], [s[1] for s in sky], 1)
    tops = z[(b | (cls == 0)) & (z > 99) & (z < 106) & (u > -9) & (u < 8) & (v > -2) & (v < 15)]
    # Frame geometry. East faces are barely sampled: slab east face and drum tail come
    # from the roof outline (rows of 2 m) and the 2022 W-view oblique.
    vw = lambda vv: west[1]+west[0]*vv          # slab west face u(v)
    vs = lambda uu: south[1]+south[0]*uu        # slab south face v(u)
    north_edge = -2.5
    east_u = 9.4
    arc_w = np.arctan2(north_edge-cy, -np.sqrt(r*r-(north_edge-cy)**2))   # west junction on the circle
    arc_e = -np.arccos((21.0-cx)/r)                                         # leaves the circle at u = 21.0
    frame = dict(centre=ctr.tolist(), u=ua.tolist(), v=va.tolist())
    world = lambda uu, vv: [float(x) for x in ctr+uu*ua+vv*va]
    sw_u = (west[1]+west[0]*south[1])/(1-west[0]*south[0])
    slab = [(sw_u, vs(sw_u)), (east_u, vs(east_u)), (east_u, north_edge), (vw(north_edge), north_edge)]
    tail = [(cx+r*np.cos(arc_e), cy+r*np.sin(arc_e)), (19.6, -12.0), (east_u, north_edge)]
    return dict(
        frame=frame, circle=dict(centre=world(cx, cy), r=r, median_residual=ring_res,
                                 start=float(arc_w), end=float(arc_e), centre_uv=[cx, cy]),
        slab=[world(*p) for p in slab], slab_uv=[list(map(float, p)) for p in slab],
        tail=[world(*p) for p in tail], tail_uv=[list(map(float, p)) for p in tail],
        west_fit=west, south_fit=south,
        floor_pitch=pitch, spandrel_phase=phase, coherence=coh,
        glass=1.40, bay=1.61,
        podium_top=float(np.percentile(z[podium], 50)), podium_parapet=float(np.percentile(z[podium], 90)),
        slab_roof=slab_roof, loggia=81.3, drum_roof=drum_roof,
        box=dict(uv=[float(np.percentile(u[box], .5)), float(np.percentile(u[box], 99.5)),
                     float(np.percentile(v[box], .5)), float(np.percentile(v[box], 99.5))],
                 top=float(np.percentile(z[box], 15))),
        skylight=dict(u=[-8.5, 7.6], v=[2.1, 15.0], slope=float(slope[0]), z_at_v0=float(slope[1])),
        crown_top=float(np.percentile(tops, 90)), survey_peak=float(np.percentile(tops, 99.5)),
        se_block=dict(uv=[east_u, 16.0, -27.5, -12.0], top=34.6),
        footprint=footprint(),
        source="2025 GUGiK LiDAR class 6 (sheet N-34-138-B-d-2-2-4-2), BDOT10k 99279 podium, 2022 Warsaw z21 obliques (visual review).",
        limitations="East faces and the drum tail follow the roof outline only. Window rhythm 1.61 m and glass height from z21 photos. "
                    "Interiors, blinds, rooftop plant, crown fins and boom are inferred from photographs.")


if __name__ == "__main__":
    crop()
    data = survey()
    out = D/"PZU_fit.json"
    with out.open("x") as f:
        json.dump(data, f, indent=1)
    print("PZU r=%.2f (res %.3f), pitch %.3f phase %.2f, podium %.2f, slab %.2f, drum %.2f, box top %.2f, crown %.2f, sky slope %.3f" % (
        data["circle"]["r"], data["circle"]["median_residual"], data["floor_pitch"], data["spandrel_phase"],
        data["podium_top"], data["slab_roof"], data["drum_roof"], data["box"]["top"], data["crown_top"], data["skylight"]["slope"]))
