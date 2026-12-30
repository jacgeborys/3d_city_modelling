"""Camera look for an aerial still (py -3.8): takes the hard computer edge off without blurring the picture.

  py -3.8 scripts/city_finish.py IN.png OUT.png [strength 0..1.5]
Lens softness of about two thirds of a pixel, a faint glow round bright walls, slightly weaker colours in the far haze and the shade, a gentle tone curve, corner fall-off, fine grain.
"""
import sys
import cv2
import numpy as np


def finish(a, k=1.):
    h, w = a.shape[:2]; u = w / 1920; x = (a.astype(np.float32) / 255) ** 2.2; b = lambda i, s: cv2.GaussianBlur(i, (0, 0), s * u)
    x = b(x, .30 + .36 * k); hot = np.clip(x - .62, 0, 1); x = x + (b(hot, 14) * .30 + b(hot, 4) * .15 - hot * .25) * k                       # glow
    y = np.clip(x, 0, 1) ** (1 / 2.2); lum = (y @ np.array([.11, .59, .30], np.float32))[..., None]; y = lum + (y - lum) * (1 - .05 * k)       # colours of the render are purer than in a photo
    y = y + k * .10 * (y - .5) * (1 - abs(2 * y - 1)) + k * .010 * (1 - y); X, Y = np.meshgrid(np.linspace(-1, 1, w), np.linspace(-1, 1, h)); y *= (1 - .035 * k * (X * X + Y * Y) ** 1.5 / 1.5)[..., None]
    g = np.random.default_rng(1).normal(0, 1, (h, w, 1)).astype(np.float32); g = cv2.GaussianBlur(g, (0, 0), .6 * u)[..., None]; y = y + g / g.std() * .010 * k * (1.15 - lum); return (np.clip(y, 0, 1) * 255 + .5).astype(np.uint8)


if __name__ == "__main__":
    a = cv2.imread(sys.argv[1]); cv2.imwrite(sys.argv[2], finish(a, float(sys.argv[3]) if len(sys.argv) > 3 else 1.))
