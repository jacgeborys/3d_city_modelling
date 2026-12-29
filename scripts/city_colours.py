"""Wall colours closer to the photos (Blender, in memory; used by city_aerials.py --real2). apply() runs before city_special.apply().

Old Town: the tone measured on the 2022 obliques (city_wall_colours.py), lifted to daylight. Elsewhere the tones of city_data.py, made lighter and creamier,
because the same measurement in three blocks of the centre gave a median brightness of .75 where the model had .62. Blue glass walls stay as they are.
"""
import bpy
import numpy as np
from city_build import D

PLAIN = (31978, 99116, 128116, 136255, 143244, 99381, 51568)      # plastered tenements and palaces in the obliques


def tone(c, lift, cap):
    """sRGB rows: brightness raised by lift (white walls stay under .90), saturation limited softly to cap, greens and mints turned to cream, salmon to ochre."""
    v = c.max(1, keepdims=True); h = c / v; green = np.clip((h[:, 1:2] - h[:, :1]) * 12 + .15, 0, 1) * (c[:, 1:2] >= c[:, :1]); h = h * (1 - .8 * green) + np.array([1., .955, .845]) * .8 * green
    warm = (h[:, :1] >= h[:, 1:2]) & (h[:, 1:2] >= h[:, 2:]); d = h[:, :1] - h[:, 2:]; ochre = h[:, 2:] + d * .64; g = h[:, 1:2]; h = np.hstack([h[:, :1], np.where(warm & (g < ochre) & (d < .58), g + (ochre - g) * .85, g), h[:, 2:]])      # salmon to ochre: less colour alone would make it pink
    s = 1 - h.min(1, keepdims=True); k = np.where(s > cap * .6, (cap * .6 + cap * .4 * np.tanh((s - cap * .6) / (cap * .4))) / np.maximum(s, 1e-6), 1.); return (1 - (1 - h) * k) * np.minimum(v * lift, .90 - .06 * np.clip(.7 - v, 0, .5))


def old_offices(z):
    """The generator gave every office a glass wall. Low ones under copper (green) or tile (red) are old palaces and tenements: plaster with windows. Rule by roof colour in the orthophoto, not checked one by one."""
    n = len(z["fid"]); st = np.r_[0, np.cumsum(z["rn"])[:-1]]; v = z["rv"]; e = np.maximum.reduceat(v, st) - np.minimum.reduceat(v, st); a = e[:, 0] * e[:, 1] + 1e-6; w = np.maximum(np.bincount(z["rb"], a, n), 1e-6); r, g, b = (np.bincount(z["rb"], a * z["rc"][:, k], n) / w for k in range(3)); glass = np.bincount(z["wb"], abs(z["p5"][:, 0] - .82) < .02, n) / np.maximum(np.bincount(z["wb"], minlength=n), 1)
    return z["fid"][(glass > .5) & (z["height"] < 36) & ((g > 1.07 * r) | (r > 1.4 * np.maximum(b, .01)))]


def apply():
    z = dict(np.load(D / "buildings.npz")); plain_ids = np.r_[np.array(PLAIN), old_offices(z)]; print("COLOURS glass offices turned to plaster", len(plain_ids), flush=True); M = np.load(D / "wall_colours.npz"); wb, wc = z["wb"], z["wc"].astype(float); u, i = np.unique(wb, return_index=True); fid = z["fid"][u]; base = wc[i]; cen = z["centre"][u]; new = tone(base, 1.12, .34)
    glass = base[:, 2] > base[:, 0]; new[glass] = base[glass]; pl = np.isin(fid, plain_ids); hue = np.random.default_rng(4).uniform(-.04, .05, int(pl.sum()))[:, None]; new[pl] = np.array([[.72, .67, .57]]) + hue * [[1., 1.1, 1.5]]; at = {f: j for j, f in enumerate(fid)}; town = 0
    for f, c in zip(M["fid"], M["rgb"]):
        j = at.get(f)
        if j is None or cen[j, 1] < 1330: continue
        c = np.asarray(c, float); new[j] = tone((c / c.max() * np.clip(.42 + .55 * c.max(), .66, .90))[None], 1., .46)[0]; town += 1
    full = np.zeros((int(wb.max()) + 1, 3)); full[u] = new; o = bpy.data.objects["City | walls"]; me = o.data; n = len(me.polygons); ls = np.empty(n, np.int32); me.polygons.foreach_get("loop_start", ls); vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", vi); co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    key = lambda p: np.round(p[..., :2] * 10).astype(np.int64).reshape(len(p), -1) @ np.array([1, 1000003, 7919, 15485863]); a = key(co[vi[ls[:, None] + np.arange(2)]]); q = key(z["wv"].reshape(-1, 4, 3)[:, :2]); s = np.argsort(q); p = np.clip(np.searchsorted(q[s], a), 0, len(q) - 1); hit = q[s][p] == a
    at_ = me.attributes["wall"]; col = np.empty(n * 4, np.float32); at_.data.foreach_get("color", col); col = col.reshape(-1, 4); col[hit, :3] = full[wb[s[p[hit]]]] ** 2.2; at_.data.foreach_set("color", col.ravel())
    face = np.zeros(n, np.int64); face[hit] = s[p[hit]]; plain = hit & np.isin(z["fid"][wb[face]], plain_ids); src = wb == int(np.flatnonzero(z["fid"] == 122476)[0])      # the generator made these offices with glass walls
    for name, k in (("p1", "p1"), ("p5", "p5"), ("glass", "gc"), ("post", "cc")):
        a = me.attributes[name]; f, w = ("color", 4) if "COLOR" in a.data_type else ("vector", 3); d = np.empty(n * w, np.float32); a.data.foreach_get(f, d); d = d.reshape(-1, w); v = np.median(z[k][src], 0); d[plain, :3] = (.40, .52, 1.) if k == "p1" else v ** 2.2 if w == 4 else v; a.data.foreach_set(f, d.ravel())
    for k in ("City | trim", "City | detail boxes"):                                  # ledges, sills, chimneys: a little lighter and less coloured than the walls
        t = bpy.data.objects[k].data.attributes.get("tone")
        if t: c = np.empty(len(t.data) * 4, np.float32); t.data.foreach_get("color", c); c = c.reshape(-1, 4); q = np.maximum(c[:, :3], 1e-4) ** (1 / 2.2); q[q[:, 0] >= q[:, 2]] = tone(q[q[:, 0] >= q[:, 2]], 1.12, .22); c[:, :3] = q ** 2.2; t.data.foreach_set("color", c.ravel())
    uv = me.uv_layers["bays"]; q = np.empty(n * 8, np.float32); uv.data.foreach_get("uv", q); q = q.reshape(n, 4, 2); u0 = q[plain][:, :, 0]; q[plain, :, 0] = u0 * np.maximum(np.round(np.ptp(u0, 1) * .5), 1)[:, None] / np.maximum(np.ptp(u0, 1), 1e-3)[:, None]; uv.data.foreach_set("uv", q.ravel())      # glass bays of 1.5 m become window bays of 3 m
    import city_special as Q; from city_towers2 import same; ids = np.flatnonzero(np.isin(z["fid"], plain_ids)); bars = 0      # metal bars of those glass walls
    for k, c, o_, tone_ in (("City | trim", z["tv"].mean(1), z["tb"], z["tc"]), ("City | detail boxes", z["ex"][:, :3] + z["ex"][:, 5:6] * [0, 0, .5], z["eb"], z["ex"][:, 7:10])): m = np.isin(o_, ids) & (tone_[:, 2] >= tone_[:, 0]); bars += Q.sink(same(c[m]), (k,), -60.) if m.any() else 0
    print("COLOURS bars removed", bars, flush=True)
    print("COLOURS walls", int(hit.sum()), "of", n, "Old Town buildings measured", town, flush=True)
