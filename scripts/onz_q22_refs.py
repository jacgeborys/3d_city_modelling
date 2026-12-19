"""Reproduce the Q22 office references and fit the south podium, entirely offline."""
import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "output/diagnostics"
CACHE = ROOT / "data/raw/ukosne_tiles"
# Tile rectangles (origin x/y, width/height). Control measurements below
# are in the upright reviewed sheets at 1:6. No resampling until warp.
REGIONS = {"E": (1170893,690480,22,12), "N": (1170892,690470,10,19),
           "W": (1170879,690481,19,10)}
# TL, TR, BR, BL at crown soffit and the shoulder. Artistic interior colour
# references only. No registration of a fixed reflection into the glossy lobe.
FACES = {
    "west": ("E", ((110,174),(238,143),(261,439),(138,468)), 25),
    "north": ("E", ((44,91),(106,174),(133,465),(72,376)), 22),
    "south": ("N", ((170,167),(225,198),(284,522),(232,481)), 12),
    "east": ("W", ((174,345),(278,385),(219,661),(150,659)), 21),
    "return": ("W", ((285,384),(369,365),(363,647),(226,687)), 24),
}


def mosaic(k):
    x,y,w,h = REGIONS[k]
    canvas = Image.new("RGB",(w*256,h*256))
    for a in range(w):
        for b in range(h):
            tile = f"{x+a}_{y+b}.jpg"
            for sub in (f"onz_z21_{k}",f"u2022_pop_{k}_wymaskowane"):
                p = CACHE/sub/tile
                if p.is_file():
                    with Image.open(p) as im:
                        assert im.size == (256,256)
                        canvas.paste(im, (a*256,b*256))
                    break
            else:
                raise FileNotFoundError((k,tile))
    return np.rot90(np.asarray(canvas),"NESW".index(k)).copy()


def measure():
    d = np.loadtxt(D/"ONZ_pair.csv",delimiter=",",skiprows=1)
    d = d[d[:,3]==6,:3]-[636409,487105,113.96136474609375]
    p = d[(d[:,0]>-18)&(d[:,0]<19)&(d[:,1]<263)&(d[:,2]>47)&(d[:,2]<67)]
    a = np.c_[p[:,:2],np.ones(len(p))]
    z = p[:,2]
    idx = z>0
    for _ in range(7):
        c = np.linalg.lstsq(a[idx],z[idx],rcond=None)[0]
        idx = np.abs(a@c-z)<.45
    error = float(np.median(abs(a[idx]@c-z[idx])))
    assert idx.sum()>4500 and error<.06
    return dict(plane=c.tolist(),points=int(idx.sum()),median_m=error,
                source="ONZ_pair.csv, class 6, local origin. z = ax + by + c")


def prepare():
    fit = measure()
    report = D/"Q22_z21_registration.json"
    outputs = {key:D/f"Q22_z21_{key}.png" for key in FACES}
    if any(p.exists() for p in [report,*outputs.values()]):
        raise FileExistsError("Keep the existing Q22 references")
    for k in REGIONS:
        source = mosaic(k)
        for key,(look,quad,bays) in FACES.items():
            if look!=k:
                continue
            w,h = bays*24,1408
            H = cv2.getPerspectiveTransform(np.float32(quad)*6,
                 np.float32(((0,0),(w-1,0),(w-1,h-1),(0,h-1))))
            img = cv2.warpPerspective(source,H,(w,h),flags=cv2.INTER_CUBIC)
            # Compress the large differences in exposure between views. Keep
            # coherent vertical blinds, lights and desk silhouettes, suppress
            # low-frequency baked reflections of the neighbouring buildings.
            raw = img.astype(np.float32)
            value = raw.mean(axis=2)
            local = cv2.GaussianBlur(value,(0,0),16)
            mid = np.median(value)
            detail = (value-local)/(local+20)
            base = 62 + 20*np.log((local+12)/(mid+12)) + 95*detail
            rgb = base[:,:,None]*[.78,1.,1.11] + (raw-value[:,:,None])*.42
            Image.fromarray(np.uint8(np.clip(rgb,8,212))).save(outputs[key])
    with report.open("x") as f:
        json.dump(dict(roof=fit,regions=REGIONS,faces=FACES,
                 note="z21 Warsaw 2022. Manual photo quads in upright 1:6 mosaic coordinates. No glass LiDAR fit claimed."),f,indent=2)
    print(len(outputs),"references",fit["points"],"inliers",round(fit["median_m"],3),"m",report.name)


if __name__=="__main__":
    prepare()
