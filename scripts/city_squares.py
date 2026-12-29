"""Beds, kerbs, planting, fountains, benches, parking bays and young trees of the rebuilt squares (Blender; data from city_squares_data.py, OpenStreetMap).

Positions and outlines are mapped; planting, bench size and the height of the young trees are inferred.
"""
import json
import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
import city_build as C
from city_build import D, simple
Q = json.loads((D / "squares.json").read_text()) if (D / "squares.json").exists() else {}
_a = {}


def asphalt(x, y, rim=False):
    """Traced asphalt with the rebuilt squares taken out, sampled on the core ground sheet; rim: True near its edge."""
    if not _a: k = np.load(D / "core_asphalt.npz"); _a.update(m=k["m"], w=float(k["w"]), n=float(k["n"]), px=float(k["px"]))
    j, i = ((np.asarray(x) - _a["w"]) / _a["px"]).astype(int), ((_a["n"] - np.asarray(y)) / _a["px"]).astype(int); m = _a["m"]; f = lambda a, b: m[np.clip(i + a, 0, m.shape[0] - 1), np.clip(j + b, 0, m.shape[1] - 1)].astype(int)
    if not rim: return f(0, 0) > 112
    k = np.stack([f(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1)]); return (k.max(0) > 128) & (k.min(0) < 128)


def inside(R, P):
    """Points P inside any of the polygons R (outline first, then holes)."""
    ok = np.zeros(len(P), bool)
    for rings in R:
        c = np.zeros(len(P), int); o = np.array(rings[0]); s = np.flatnonzero((P >= o.min(0)).all(1) & (P <= o.max(0)).all(1))
        if not len(s): continue
        for r in rings: a = np.array(r); b = np.roll(a, -1, 0); x, y = P[s, 0][:, None], P[s, 1][:, None]; c[s] += (((a[:, 1] > y) != (b[:, 1] > y)) & (x < (b[:, 0] - a[:, 0]) * (y - a[:, 1]) / (b[:, 1] - a[:, 1] + 1e-12) + a[:, 0])).sum(1)
        ok |= c % 2 > 0
    return ok


def trees(P):
    """(trees of the old data to keep, new trees x, y, height, crown radius): inside the rebuilt zones only today's trees stand, elsewhere mapped trees fill gaps."""
    keep = np.ones(len(P), bool); new = []; rng = np.random.default_rng(3)
    for n, s in Q.items():
        T = np.array(s["trees"], float).reshape(-1, 2); young = n in ("bankowy", "centralny"); z = inside(s["zone"], T)
        if young: old = inside(s["zone"], P[:, :2]); near = np.array([len(T) and np.hypot(*(T - p[:2]).T).min() < 3 for p in P[old]], bool); keep[np.flatnonzero(old)[~near]] = False      # old trees stay only where a tree is still mapped
        K = P[keep, :2]; far = np.array([np.hypot(*(K - p).T).min() > 3. for p in T], bool); h = np.where(z & young, rng.uniform(6.5, 8.5, len(T)), rng.uniform(8., 11., len(T))); new.append(np.c_[T, h, h * .27][far])
    if (D / "trees_extra.npy").exists():                                          # crowns in the LiDAR canopy that the tree data had missed
        E = np.load(D / "trees_extra.npy").astype(float); bad = np.zeros(len(E), bool)
        for n in ("bankowy", "centralny"): bad |= inside(Q[n]["zone"], E[:, :2]) if n in Q else bad
        new.append(E[~bad])
    return keep, np.vstack(new) if new else np.zeros((0, 4))


def build():
    import city_shape as H
    V, F, S, K = [], [], [], []; n = 0; names = ["kerb", "turf", "planting", "flowers", "water", "basin", "bench", "paint"]; at = {k: i for i, k in enumerate(names)}; rng = np.random.default_rng(8)
    def add(v, f, k): nonlocal n; v = np.asarray(v, float).reshape(-1, 3); V.append(v); [(F.extend((np.asarray(q) + n).tolist()), S.append(len(q)), K.append(at[k])) for q in f]; n += len(v)
    def box(x, y, z0, z1, l, w, a, k): c, s = np.cos(a), np.sin(a); p = [(x + u * l / 2 * c - v * w / 2 * s, y + u * l / 2 * s + v * w / 2 * c) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; add([(*q, z0) for q in p] + [(*q, z1) for q in p], [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], k)
    ground = lambda P: H.height(np.asarray(P)[:, 0], np.asarray(P)[:, 1]); done = []
    def bed(R, key, lift, kerb, wide=.14):
        R = [np.array(r) for r in R if len(r) > 2]; zs = [ground(r) for r in R]
        if np.ptp(np.concatenate(zs)) > 1.2: return False                                # on a slope: the ground texture is enough
        t = tessellate_polygon([[Vector((*p, 0)) for p in r.tolist()] for r in R]); v = np.vstack([np.c_[r, z + lift] for r, z in zip(R, zs)]); f = np.array(t).reshape(-1, 3)
        if not len(f): return False
        a, b, c = (v[f[:, e], :2] for e in range(3)); d = np.cross(b - a, c - a) < 0; f[d] = f[d][:, ::-1]; add(v, f, key)
        for r, z in zip(R, zs):
            e = np.roll(r, -1, 0); u = e - r; l = np.hypot(*u.T); o = np.c_[-u[:, 1], u[:, 0]] / np.maximum(l, .01)[:, None] * wide / 2; ze = np.roll(z, -1)
            for p, q, w, za, zb, m in zip(r, e, o, z, ze, l):
                if m < .05: continue
                add([(*(p - w), za - .1), (*(q - w), zb - .1), (*(q + w), zb - .1), (*(p + w), za - .1), (*(p - w), za + kerb), (*(q - w), zb + kerb), (*(q + w), zb + kerb), (*(p + w), za + kerb)], [(4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6)], "kerb")
        return True
    count = {}
    for name, s in Q.items():
        for key, lift, kerb in (("garden", .12, .16), ("grass", .08, .12), ("flowers", .12, .16)):
            for R in s[key]:
                if name not in ("bankowy", "centralny") and key == "grass": continue
                ok = bed(R, dict(garden="planting", grass="turf", flowers="flowers")[key], lift, kerb); count[key] = count.get(key, 0) + ok
                if ok and key != "grass":                                                # low clumps of perennials and shrubs
                    o = np.array(R[0]); area = abs(np.cross(o, np.roll(o, -1, 0)).sum()) / 2; m = int(min(area * 1.1, 900)); p = rng.uniform(o.min(0), o.max(0), (max(8, int(m * np.prod(np.ptp(o, axis=0)) / max(area, 1))), 2))[:4000]; p = p[inside([R], p)]; z = ground(p) if len(p) else []
                    for (x, y), g in zip(p, z): r, h, a = rng.uniform(.22, .5), rng.uniform(.25, .7), rng.uniform(0, 6.3); c = [(x + r * np.cos(a + k * 1.2566), y + r * np.sin(a + k * 1.2566), g + .1 + h * .45) for k in range(5)]; add(c + [(x, y, g + .1 + h)] + [(x + (q[0] - x) * .6, y + (q[1] - y) * .6, g + .1) for q in c], [(k, (k + 1) % 5, 5) for k in range(5)] + [(6 + k, 6 + (k + 1) % 5, (k + 1) % 5, k) for k in range(5)], "flowers" if key == "flowers" and rng.random() < .5 else "planting")
        for R in s["water"]: count["water"] = count.get("water", 0) + bed(R, "water", .10, .22, .4)
        for x, y in s["bench"]: box(x, y, *(ground([(x, y)])[0] + np.array([.12, .46])), 1.9, .55, rng.choice([.36, 1.93]), "bench")
        done += [np.array(R[0]) for R in s["bays"]]
    if done and (D / "paint.npz").exists():                                                # bays: only where the photo gave no lines
        M = np.load(D / "paint.npz"); tr = M["quads"].mean(1); b = 0
        for r in done:
            c = r.mean(0)
            if ((tr - c) ** 2).sum(1).min() < 10. or not asphalt(*c): continue
            b += 1; e = np.roll(r, -1, 0); z = ground(r) + .09; ze = np.roll(z, -1)
            for p, q, za, zb in zip(r, e, z, ze):
                u = q - p; l = np.hypot(*u)
                if l < 1: continue
                w = np.array([-u[1], u[0]]) / l * .06; add([(*(p - w), za), (*(q - w), zb), (*(q + w), zb), (*(p + w), za)], [(0, 1, 2, 3)], "paint")
        count["bays"] = b
    if not V: return
    col = dict(kerb=((.42, .41, .39), .8), turf=((.074, .094, .034), .95), planting=((.058, .080, .034), .95), flowers=((.30, .13, .30), .9), water=((.03, .07, .08), .06), basin=((.4, .4, .38), .8), bench=((.22, .13, .07), .7), paint=((.6, .6, .57), .7))
    C.mesh("City | squares", np.vstack(V), np.array(S), np.array(F, np.int32), [simple("Squares | " + k, *col[k]) for k in names], np.array(K, np.int32)); print("SQUARES", count, "faces", len(S), flush=True)
