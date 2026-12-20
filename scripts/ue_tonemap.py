"""Tone-map linear HDR captures from scripts/ue_render_stills.py into display PNGs (system Python, OpenCV).
Exposure puts the median luminance at KEY (default 0.16); ACES filmic fit; sRGB encoding. Optional
--balance scales the channels so the brightest 5 % (mostly white walls and roofs) come out neutral.
  python -I scripts/ue_tonemap.py output/renders/UE_x_view.hdr [...] [--key 0.16] [--balance | --gains R G B]
CesiumSunSky in WarsawModel renders magenta; --gains 0.787 1.684 0.881 (from the towers_wola walls) neutralises it.
  -> output/renders/UE_x_view.png next to each input (the .hdr is kept)
"""
import sys
from pathlib import Path

import cv2
import numpy as np


def aces(x):
    a, b, c, d, e = 2.51, .03, 2.43, .59, .14
    return np.clip(x*(a*x+b)/(x*(c*x+d)+e), 0, 1)


def srgb(x):
    return np.where(x <= .0031308, 12.92*x, 1.055*np.power(x, 1/2.4)-.055)


def main():
    args = sys.argv[1:]
    key = float(args[args.index("--key")+1]) if "--key" in args else .16
    files = [a for a in args if a.endswith(".hdr")]
    for f in files:
        hdr = cv2.imread(f, cv2.IMREAD_ANYDEPTH | cv2.IMREAD_COLOR)[..., ::-1].astype(np.float32)   # BGR -> RGB
        lum = hdr @ np.array([.2126, .7152, .0722], np.float32)
        if "--gains" in args:                     # fixed white balance shared by all views
            i = args.index("--gains")
            hdr = hdr*np.array([float(v) for v in args[i+1:i+4]], np.float32)
            lum = hdr @ np.array([.2126, .7152, .0722], np.float32)
        elif "--balance" in args:
            top = lum > np.percentile(lum, 95)
            g = hdr[top].mean(0)
            hdr = hdr*(g.mean()/g)
            lum = hdr @ np.array([.2126, .7152, .0722], np.float32)
        hdr = hdr*(key/max(float(np.median(lum)), 1e-6))
        out = (srgb(aces(hdr))*255+.5).astype(np.uint8)
        dst = Path(f).with_suffix(".png")
        cv2.imwrite(str(dst), out[..., ::-1])
        print(dst.name, "median lum %.4g" % float(np.median(lum)), "channel means", np.round(hdr.reshape(-1, 3).mean(0), 3))


if __name__ == "__main__":
    main()
