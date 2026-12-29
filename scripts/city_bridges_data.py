"""Measured outlines and levels of every bridge and viaduct (py -3.8, ~1 min): BDOT10k centre lines, heights and edges from the tree project's 2025 surface raster.

  py -3.8 -W ignore scripts/city_bridges_data.py        -> data/work/city/bridges.json and bridge_roads.json (streets, tram and rail lines that BDOT marks "ponad", as x, y, z, deck number; z null = on the ground)
The widths in BDOT are those of the whole structure, also when it has one line per carriageway, so they are only an upper limit. l, r: measured distance from the line to the left and right edge, jl, jr: the edge is shared with a twin deck.
bridges.json: per deck c (points every 6 m: x, y, z of the deck, ground under it), w, name, river, rail, tops (things more than 6 m above the deck: x, y, z)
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


V = np.arange(-34, 34.1, .5)


def section(c):
    """Surface above the ground and ground across the line: arrays (points, len(V))."""
    t = np.gradient(c[:, :2], axis=0); t /= np.hypot(*t.T)[:, None]; X = c[:, :1] - t[:, 1:] * V; Y = c[:, 1:2] + t[:, :1] * V; g = nmt(X, Y); return t, np.nan_to_num(surface(X, Y)), g


def longer(c, ends):
    """The line carried on along its own direction until the surface is ground again (at most 48 m) and 7 m into the bank, not where another deck goes on."""
    into = []
    for k in (0, -1):
        e, q = c[k], c[1 if k == 0 else -2]; t = (e - q) / np.hypot(*(e - q))
        into.append(False)
        if any(np.hypot(*(o - e)) < 9 for o in ends): continue
        s = np.arange(1., 49., 1.); w = np.arange(-1.5, 1.6, .5); h = np.nan_to_num(surface(e[0] + t[0] * s[:, None] - t[1] * w, e[1] + t[1] * s[:, None] + t[0] * w)); h = np.median(h, 1); z = h + nmt(e[0] + t[0] * s, e[1] + t[1] * s); n = 0
        while n < len(s) and h[n] > 1. and abs(z[n] - z[max(n - 3, 0)]) < .6: n += 1
        if n >= len(s): n = 0
        a = e + t * (n + 7.); near = z[min(n + 1, len(s) - 1)] if n else float(np.median(z[4:8]))
        if abs(near - float(nmt(a[:1], a[1:])[0])) < 1.5: into[-1] = True; n += 8
        if n >= 2: c = np.vstack([e + t * float(n), c]) if k == 0 else np.vstack([c, e + t * float(n)])
    return c, into


def one(a):
    d, ends = a; c = np.array(d["c"], float); c, into = (c, [False, False]) if np.hypot(*(c.mean(0) - (1885, -1484))) < 25 else longer(c, ends); a = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]; n = max(4, int(round(a[-1] / 6)) + 1); s = np.linspace(0, a[-1], n); c = np.stack([np.interp(s, a, c[:, i]) for i in (0, 1)], 1); w = max(d["w"], 5.)
    t, h, g = section(c); z = h + g; mid = abs(V) <= 1.6; p = np.median(z[:, mid], 1); hp = np.median(h[:, mid], 1); gc = g[:, len(V) // 2]
    if (hp > 1.2).mean() < .4:                                                    # the line runs beside its deck (a gap between two carriageways): nearest platform
        for k in range(n):
            q = np.flatnonzero((h[k] > 2.5) & (h[k] < 16) & (abs(V) < w / 2 + 2)); q = q[np.argsort(abs(V[q]))][:7]
            if len(q) == 7 and np.ptp(z[k, q]) < 1.: p[k], hp[k] = np.median(z[k, q]), np.median(h[k, q])
    p = median_filter(p, min(7, n | 1), mode="nearest"); p = gaussian_filter1d(p, 1.2, mode="nearest")
    for k, o, y in ((0, 1, into[0]), (n - 1, -1, into[1])):                       # last 18 m run straight into the bank
        m = min(3, n // 2 - 1); g1 = float(nmt(c[k, :1], c[k, 1:])[0]); y = y and abs(p[k + o * m] - g1) < 2.4
        if y: p[k + o * np.arange(m + 1)] = np.linspace(g1, p[k + o * m], m + 1)
    on = z > p[:, None] - .9; edge = np.full((n, 2), np.nan)
    for k in np.flatnonzero(hp > 1.2):
        for i, sg in enumerate((1, -1)):
            m = on[k][V * sg >= 0]; m = m if sg > 0 else m[::-1]; first = int(np.argmax(m)); off = np.flatnonzero(~m[first:-1] & ~m[first + 1:]); edge[k, i] = (first + (off[0] if len(off) else len(m)) - .5) * .5
    top = np.where(abs(V) < w / 2 + 6, z, -99).max(1); k = top > p + 6
    return dict(c=np.round(np.c_[c, p, gc], 2).tolist(), w=d["w"], name=d["name"], river=d["river"], tops=np.round(np.c_[c, top][k], 1).tolist(), ok=float((hp > 1.2).mean()), e=edge)


def edges(R):
    """Measured edges cleaned along the deck; twins of about the same level share the space between their lines."""
    C = [np.array(r["c"]) for r in R]; T = [np.gradient(c[:, :2], axis=0) for c in C]; T = [t / np.hypot(*t.T)[:, None] for t in T]
    for i, r in enumerate(R):
        c, t, e, n = C[i], T[i], r.pop("e"), len(C[i]); lim = np.full((n, 2), 99.); w = max(r["w"], 5.); lo, hi = c[:, :2].min(0) - 40, c[:, :2].max(0) + 40
        for j, o in enumerate(C):
            if j == i or (o[:, :2] < lo).all(0).any() or (o[:, :2] > hi).all(0).any(): continue
            D_ = o[None, :, :2] - c[:, None, :2]; u = (D_ * t[:, None]).sum(2); v = D_[..., 1] * t[:, None, 0] - D_[..., 0] * t[:, None, 1]; k = abs(u).argmin(1); q = np.arange(n); par = abs((t * T[j][k]).sum(1)) > .93; ok = par & (abs(u[q, k]) < 4) & (abs(o[k, 2] - c[:, 2]) < 1.6) & (abs(v[q, k]) > 1.)
            for s, sg in enumerate((1, -1)): m = ok & (v[q, k] * sg > 0); lim[m, s] = np.minimum(lim[m, s], np.maximum(abs(v[q, k][m]) / 2, 1.5))
        twin = np.median(lim, 0) < 40; out = []
        for s in (0, 1):
            x = e[:, s].copy(); m = np.isfinite(x); top = w - 1. if twin.any() else w * .62 + 1.5; x = np.interp(np.arange(n), np.flatnonzero(m), x[m]) if m.any() else np.full(n, w / 2); x = np.minimum(x, top); x = median_filter(x, min(9, n | 1), mode="nearest"); x = gaussian_filter1d(x, 1.5, mode="nearest"); share = x > lim[:, s] - .6; x = np.minimum(x, lim[:, s]); out.append((np.maximum(x, 1.2), float(share.mean()) > .5))
        r.update(l=np.round(out[0][0], 2).tolist(), r=np.round(out[1][0], 2).tolist(), jl=out[0][1], jr=out[1][1])
    return R


def lines():
    """BDOT10k roads, tram and rail tracks, wide paths above the ground: (kind, width, points)."""
    import sqlite3, struct, shapely
    out = []
    for code, cols in (("SKJZ_L", "SZEROKOSCNAWIERZCHNI, KLASADROGI"), ("SKTR_L", "LICZBATOROW, RODZAJPOJAZDUSZYNOWEGO"), ("BUIN_L", "SZEROKOSC, RODZAJ, NAZWA")):
        db = sqlite3.connect(f"file:{glob.glob(f'D:/QGIS/bdot_basemap/Warszawa/*__OT_{code}.gpkg')[0]}?mode=ro", uri=True); rule = "RODZAJ IN ('most','wiadukt','estakada')" if code == "BUIN_L" else "POLOZENIE LIKE 'ponad%'"
        for b, *a in db.execute(f"SELECT geometria, {cols} FROM OT_{code} WHERE {rule}"):
            l, r, lo, hi = struct.unpack_from("<4d", b, 8)
            if r < OX - 5800 or l > OX + 8200 or hi < OY - 6400 or lo > OY + 7600: continue
            g = shapely.from_wkb(bytes(b[40:]))
            for q in getattr(g, "geoms", [g]): out.append((code, a, np.array(q.coords)[:, :2] - (OX, OY)))
    return out


def roads(R, L):
    """Street and track lines over the decks: every 3 m, height from the deck they run on, null where they are on the ground."""
    C = [np.array(r["c"]) for r in R]; out = []
    for code, a, p in L:
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        if code == "BUIN_L" or s[-1] < 2: continue
        q = np.linspace(0, s[-1], max(2, int(round(s[-1] / 3)) + 1)); p = np.stack([np.interp(q, s, p[:, i]) for i in (0, 1)], 1); t = np.gradient(p, axis=0); t /= np.hypot(*t.T)[:, None]; best = np.full(len(p), 1e9); z = np.full(len(p), np.nan); at = np.full(len(p), -1)
        for i, c in enumerate(C):
            if (c[:, :2] < p.min(0) - 40).all(0).any() or (c[:, :2] > p.max(0) + 40).all(0).any(): continue
            u = np.gradient(c[:, :2], axis=0); u /= np.hypot(*u.T)[:, None]; D_ = p[:, None] - c[None, :, :2]; k = np.hypot(D_[..., 0], D_[..., 1]).argmin(1); d = D_[np.arange(len(p)), k]; f = (d * u[k]).sum(1); v = d[:, 1] * u[k, 0] - d[:, 0] * u[k, 1]; l, r = np.array(R[i]["l"])[k], np.array(R[i]["r"])[k]
            ok = (abs((t * u[k]).sum(1)) > .8) & (abs(f) < 4) & (v < l + 1.5) & (v > -r - 1.5) & (abs(v) < best); best[ok] = abs(v[ok]); at[ok] = i; z[ok] = np.interp(np.clip(k + f / 6, 0, len(c) - 1)[ok], np.arange(len(c)), c[:, 2])
        kind = "road" if code == "SKJZ_L" else "tram" if "tram" in str(a[1]).lower() else "rail"; w = float(a[0] or (6 if kind == "road" else 1)); w = w if kind == "road" else 3.1 * w
        out.append(dict(kind=kind, w=w, p=[[round(float(x), 2), round(float(y), 2), None if np.isnan(h) else round(float(h), 2), int(i)] for (x, y), h, i in zip(p, z, at)]))
    return out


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
    t0 = time.time(); decks = json.loads((D / "water.json").read_text())["decks"]; L = lines(); have = [np.array(d["c"]) for d in decks]
    for code, a, p in L:                                                         # short ones were left out before
        if code == "BUIN_L" and 9 < np.hypot(*np.diff(p, axis=0).T).sum() <= 25: decks.append(dict(c=p.tolist(), w=float(a[0] or 8), name=a[2] or "", river=False))
    E = [np.array(d["c"])[[0, -1]] for d in decks]
    with ThreadPoolExecutor(8) as e: R = level(list(e.map(one, [(d, [q for j, o in enumerate(E) if j != i for q in o]) for i, d in enumerate(decks)])))
    R = edges(R); Q = roads(R, L); (D / "bridge_roads.json").write_text(json.dumps(Q)); print("ROADS on decks", {k: sum(q["kind"] == k for q in Q) for k in ("road", "tram", "rail")}, "points on a deck", round(np.mean([p[3] >= 0 for q in Q for p in q["p"]]), 2), "| short bridges added", len(decks) - len(have), "| twins", sum(r["jl"] or r["jr"] for r in R))
    h = np.array([np.median(np.array(r["c"])[:, 2] - np.array(r["c"])[:, 3]) for r in R]); print("BRIDGES", len(R), "measured share", round(float(np.mean([r["ok"] for r in R])), 3), "height over ground pct 5/50/95", np.percentile(h, [5, 50, 95]).round(1), "| lower than 1.5 m:", int((h < 1.5).sum()), "| s", round(time.time() - t0))
    for r in sorted(R, key=lambda r: -len(r["c"]))[:14]: q = np.array(r["c"]); print(" ", r["name"][:30], q[0, :2].round().tolist(), "length", (len(q) - 1) * 6, "w", r["w"], "z", q[::max(1, len(q) // 6), 2].round(1).tolist(), "over ground", round(float(np.median(q[:, 2] - q[:, 3])), 1), "tops", len(r["tops"]), max([t[2] for t in r["tops"]], default=""))
    (D / "bridges.json").write_text(json.dumps(R))
