"""Fit the WFC west window grid from the local oblique and ONZ LiDAR crop."""
import json
import os
from pathlib import Path
import sys

if os.name == "nt":
    dll_dir = os.add_dll_directory(str(Path(sys.executable).parents[2] / "bin"))

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter1d, map_coordinates
from scipy.optimize import least_squares
from scipy.signal import find_peaks, peak_widths

D = Path(__file__).resolve().parents[1] / "output" / "diagnostics"


def rectified_wall():
    doc = json.loads((D / "ONZ_pair_v3_geometry.json").read_text())
    plane = doc["stats"]["planes"]["WFC"]
    edge = np.array(plane["edge"])
    (bottom, top), = [(lo, hi) for a,b,lo,hi in doc["walls"] if hi-lo > 100
                      and np.allclose(sorted([a,b]), sorted(plane["edge"]), atol=.0001)]
    width = np.linalg.norm(edge[1] - edge[0])

    # Rectify only for detection. No image or UV coordinates go into the window mesh.
    q = np.array(plane["quad"]) - plane["window"][:2]
    v, u = np.mgrid[0:1:1550j, 0:1:376j]
    u, v = u[..., None], v[..., None]
    x,y = ((1-v)*((1-u)*q[0]+u*q[1])+v*((1-u)*q[3]+u*q[2])).transpose(2,0,1)
    rgb = np.asarray(Image.open(D / "WFC_ONZ_E.png").convert("RGB"))
    rect = np.stack([map_coordinates(c,[y,x],order=1) for c in rgb.transpose(2,0,1)], axis=2)
    return rect, edge, bottom, top, width, doc["stats"]["centre"]


def grid(tag):
    report, plate = [D / (tag + suffix) for suffix in ("_grid.json", "_fit.png")]
    if report.exists() or plate.exists():
        raise FileExistsError(tag)
    rect, edge, bottom, top, width, centre = rectified_wall()
    gray = rect.mean(axis=2)
    across = gray[160:1450].mean(axis=0)
    down = gaussian_filter1d(gray[:,22:367].mean(axis=1), 2)
    cols = find_peaks(-across, distance=30, prominence=3)[0]
    rows = find_peaks(-down, distance=30, prominence=.8)[0]
    if (len(cols),len(rows)) != (8,27):
        raise ValueError("Check the reviewed WFC crop and grid peaks")
    # Check each band against its own local minima, including the close crown pair.
    support = []
    for col in cols:
        profile = gaussian_filter1d(gray[:,col-9:col+10].mean(axis=1), 3)
        peaks = find_peaks(-profile, distance=27, prominence=1.5)[0]
        support.append((abs(rows[:,None]-peaks).min(axis=1) <= 12).tolist())
    if np.min(np.sum(support, axis=0)) < 5:
        raise ValueError("Insufficient independent columns for a row")

    raw = np.loadtxt(D / "ONZ_pair.csv",delimiter=",",skiprows=1)
    points = raw[raw[:,3]==6,:3] - [*centre,113.96136474609375]
    axis = (edge[1]-edge[0])/width
    inward = np.array([-axis[1],axis[0]])
    t, depth = ((points[:,:2]-edge[0]) @ np.column_stack((axis,inward))).T
    z = points[:,2]
    wall = (abs(depth)<.4)&(t>0)&(t<width)&(z>bottom)&(z<top)
    # The two solid margins are wider than an interior pier. Fit medians of
    # recessed returns in each bay instead of measuring edge to edge.
    pitch0 = width / (len(cols)+1)
    groups = [t[wall & (depth>.04) & (abs(t-i*pitch0)<.49*pitch0)]
              for i in range(1,len(cols)+1)]
    if min(map(len,groups)) < 100:
        raise ValueError("Insufficient wall returns")
    centres = np.array([np.median(group) for group in groups])
    index = np.arange(len(cols))
    pitch, start = np.polyfit(index,centres,1)
    cx = start + pitch*index
    dx = np.min(abs(t[:,None]-cx),axis=1)
    shaft = wall & (z>36) & (z<122)
    deep = z[shaft & (dx<.65) & (depth>.12)]
    periods = np.arange(3.6,4.4,.001)
    coherence = np.abs(np.exp(2j*np.pi*deep[:,None]/periods).mean(axis=0))
    measured = periods[coherence.argmax()]
    storey = round(measured,1)
    if len(deep)<200 or coherence.max()<.3 or abs(storey-4)>.05:
        raise ValueError("Check the repeated floor spacing")

    # One projective correction fixed at the two manually registered end levels.
    f = rows/(len(down)-1)
    def levels(c):
        return top-(top-bottom)*f*(1+c)/(1+c*f)
    regular = np.arange(len(rows)-5)*storey
    c, reference = least_squares(lambda p: levels(p[0])[5:]-p[1]+regular, [-.1,120]).x
    cz = levels(c)
    residual = cz[5:] - reference + regular
    cz[5:] = reference-regular
    # Half-prominence gives an approximate dark opening, blurred in the oblique.
    opening_w = np.median(peak_widths(-across,cols)[0])/np.median(np.diff(cols))*pitch
    spans = peak_widths(-down,rows)[0]
    opening_h = np.median(spans[5:]/np.gradient(rows.astype(float))[5:])*storey
    heights = np.full(len(rows), opening_h)
    heights[:2] = min(opening_h, .79*(cz[0]-cz[1]))
    heights[3] = min(3., spans[3]*np.mean(-np.diff(cz[2:5])/np.diff(rows[2:5])))
    setback = np.median(depth[shaft & (dx<.65)]) - np.median(depth[shaft & (dx>1.17)])
    if not (.04 < setback < .30 and 1.1 < opening_w < 2.3 and 1.5 < opening_h < 2.6):
        raise ValueError("Check the opening and relief estimates")
    result = dict(edge=edge.tolist(), bottom=bottom, top=top, width=width,
                  x=cx.tolist(), z=cz.tolist(), pitch=pitch, storey=storey,
                  opening_width=opening_w, opening_heights=heights.tolist(), setback=setback,
                  source="ONZ_pair_v3 WFC, ONZ_pair.csv and WFC_ONZ_E.png",
                  estimates="Manual image limits, regularised rows, crown, aperture sizes, frame section and finishes.",
                  returns=int(wall.sum()), per_bay=list(map(len,groups)), deep=len(deep),
                  period=measured, coherence=float(coherence.max()), bay_medians=centres.tolist(),
                  row_rms=float(np.mean(residual**2)**.5), photo_support=support,
                  photo_peaks=[cols.tolist(),rows.tolist()], projective=c)

    # The overlay uses the inferred metric grid mapped back to the photo.
    # Register lateral drift using the first and last column in five horizontal bands.
    anchors = []
    for band in np.array_split(gray,5):
        k = find_peaks(-band.mean(axis=0), distance=34, prominence=4)[0]
        if len(k)!=len(cols):
            raise ValueError("Check column alignment")
        anchors.append(np.polyfit(cx,k,1))
    chart = Image.fromarray(rect)
    draw = ImageDraw.Draw(chart)
    for level,h in zip(cz,heights):
        frac = (top-level)/(top-bottom)
        yp = frac/(1+c-c*frac)*(len(down)-1)
        a,b = [np.interp(yp,np.arange(155,1550,310),series) for series in np.array(anchors).T]
        for pos in cx:
            xp = a*pos+b
            draw.line((xp-3,yp,xp+3,yp),fill="#68ffee")
            draw.line((xp,yp-3,xp,yp+3),fill="#68ffee")
    with report.open("x") as file:
        json.dump(result,file,indent=2)
    with plate.open("xb") as file:
        chart.save(file,"PNG")
    print("Bays, rows, supported cells:",len(cx),len(cz),np.sum(support))
    print("Pitch/storey, typical opening, relief (m):",pitch,measured,opening_w,opening_h,setback)
    print("Row residual RMS (m):",result["row_rms"],"wall returns:",result["returns"])


if __name__=="__main__":
    grid(sys.argv[1])
