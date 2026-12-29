"""Measured levels of every bridge and viaduct (py -3.8, ~20 s): BDOT10k centre lines, heights from the tree project's 2025 surface raster.

  py -3.8 -W ignore scripts/city_bridges_data.py        -> data/work/city/bridges.json: per deck c (points every 6 m: x, y, z of the deck, ground under it), w, name, river, rail, tops (things more than 6 m above the deck: x, y, z)
D:/QGIS/lidar/trees/data/lidar/warszawa_sheets: height above ground, 0.5 m, int16 cm, GUGiK NMPT minus NMT (made for the tree maps). Deck level = that raster + NMT (dtm4.npz) + 0.21 m to EVRF2007.
"""
import glob, json, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import rasterio
from rasterio.windows import from_bounds
from scipy.ndimage import gaussian_filter1d, map_coordinates, median_filter
ROOT = Path(__file__).resolve().parents[1]; D = ROOT / "data/work/city"; SHEETS = "D:/QGIS/lidar/trees/data/lidar/warszawa_sheets/*.tif"; OX, OY = 636409, 487105; OFF = .21
_S = []                                                                          # filled here, not on first use: several threads read it
for _f in sorted(glob.glob(SHEETS), reverse=True):
    with rasterio.open(_f) as _r: _S.append((_r.bounds, _f))


def surface(x, y):
    """Surface above ground (m) at local points, newest sheets first; nan where there is none."""
    x, y = np.asarray(x) + OX, np.asarray(y) + OY; out = np.full(x.shape, np.nan)
    for b, f in _S:
        m = np.isnan(out) & (x > b.left) & (x < b.right) & (y > b.bottom) & (y < b.top)
        if not m.any(): continue
        with rasterio.open(f) as r:
            q = (max(b.left, x[m].min() - 1), max(b.bottom, y[m].min() - 1), min(b.right, x[m].max() + 1), min(b.top, y[m].max() + 1)); w = from_bounds(*q, r.transform).round_offsets().round_lengths(); a = r.read(1, window=w); t = r.window_transform(w)
        i, j = ((t.f - y[m]) / .5).astype(int).clip(0, a.shape[0] - 1), ((x[m] - t.c) / .5).astype(int).clip(0, a.shape[1] - 1); v = a[i, j].astype(float); v[v < -3000] = np.nan; out[m] = v / 100
    return out


_T = np.load(D / "dtm4.npz"); _Z = np.nan_to_num(_T["z"], nan=-20.) + OFF
def nmt(x, y): return map_coordinates(_Z, [(np.asarray(y) - float(_T["y0"])) / 4, (np.asarray(x) - float(_T["x0"])) / 4], order=1, mode="nearest")


def one(d):
    c = np.array(d["c"], float); a = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]; n = max(4, int(a[-1] / 6) + 1); s = np.linspace(0, a[-1], n); x, y = np.interp(s, a, c[:, 0]), np.interp(s, a, c[:, 1]); t = np.stack([np.gradient(x), np.gradient(y)], 1); t /= np.hypot(*t.T)[:, None]; w = max(d["w"], 6.)
    v = np.linspace(-.4, .4, 9) * w; u = np.array([-2., 0, 2.]); X = x[:, None, None] + t[:, 0][:, None, None] * u[None, :, None] - t[:, 1][:, None, None] * v; Y = y[:, None, None] + t[:, 1][:, None, None] * u[None, :, None] + t[:, 0][:, None, None] * v
    g = nmt(x, y); z = (surface(X, Y) + nmt(X, Y)).reshape(n, -1); ok = np.isfinite(z).mean(1) > .3; z = np.where(ok[:, None], z, g[:, None])
    p = np.nanpercentile(z, 35, axis=1); top = np.nanmax(z, 1); p = median_filter(p, min(11, n | 1), mode="nearest"); p = gaussian_filter1d(p, 1.5, mode="nearest"); k = top > p + 6
    return dict(c=np.round(np.c_[x, y, p, g], 2).tolist(), w=d["w"], name=d["name"], river=d["river"], tops=np.round(np.c_[x, y, top][k], 1).tolist(), ok=float(ok.mean()))


def level(R):
    """Plac Na Rozdrozu: the raster counts this deck as ground, so its level runs straight between the banks (80th percentile of the ground 2-30 m beyond each end)."""
    for r in R:
        c = np.array(r["c"]); m = c[len(c) // 2]
        if np.hypot(m[0] - 1885, m[1] + 1484) > 25: continue
        z = []
        for a, b in ((c[0], c[1]), (c[-1], c[-2])): t = (a[:2] - b[:2]) / np.hypot(*(a[:2] - b[:2])); s = np.arange(2, 30, 3.); z.append(np.percentile(nmt(a[0] + t[0] * s, a[1] + t[1] * s), 80))
        c[:, 2] = np.linspace(*z, len(c)); r["c"] = np.round(c, 2).tolist(); r["name"] = "Plac Na Rozdrozu"; print("ROZDROZE deck", np.round(z, 1), "over ground", round(float(np.median(c[:, 2] - c[:, 3])), 1), flush=True)
    return R


if __name__ == "__main__":
    t0 = time.time(); decks = json.loads((D / "water.json").read_text())["decks"]
    with ThreadPoolExecutor(8) as e: R = level(list(e.map(one, decks)))
    h = np.array([np.median(np.array(r["c"])[:, 2] - np.array(r["c"])[:, 3]) for r in R]); print("BRIDGES", len(R), "measured share", round(float(np.mean([r["ok"] for r in R])), 3), "height over ground pct 5/50/95", np.percentile(h, [5, 50, 95]).round(1), "| lower than 1.5 m:", int((h < 1.5).sum()), "| s", round(time.time() - t0))
    for r in sorted(R, key=lambda r: -len(r["c"]))[:14]: q = np.array(r["c"]); print(" ", r["name"][:30], q[0, :2].round().tolist(), "length", (len(q) - 1) * 6, "w", r["w"], "z", q[::max(1, len(q) // 6), 2].round(1).tolist(), "over ground", round(float(np.median(q[:, 2] - q[:, 3])), 1), "tops", len(r["tops"]), max([t[2] for t in r["tops"]], default=""))
    (D / "bridges.json").write_text(json.dumps(R))
