"""Opens courtyards the generator roofed over and raises parts it left too low (Blender, in memory; city_aerials.py --real2, after city_special.apply()).

Input: fixes.json (city_fix_data.py, measured 2025). New walls copy the look of a typical wall of the same building, so windows there are inferred.
"""
import json
import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
import city_build as C
import city_special as S


def tris(rings):
    P = [[Vector((*p[:2], 0)) for p in r] for r in rings]; f = np.array([p[:2] for r in rings for p in r], float); out = []
    for q in tessellate_polygon(P):
        a, b, c = f[list(q)]; s = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(s) > 1e-4: out.append((a, b, c) if s > 0 else (a, c, b))
    return out


def minus(P, tri):
    """Convex polygon (n x 3) minus a triangle -> convex pieces outside it."""
    out = []
    for i in range(3):
        a, b = tri[i], tri[(i + 1) % 3]; d = (b[0] - a[0]) * (P[:, 1] - a[1]) - (b[1] - a[1]) * (P[:, 0] - a[0]); keep, cut = [], []
        for k in range(len(P)):
            j = (k + 1) % len(P); (keep if d[k] >= 0 else cut).append(P[k])
            if (d[k] >= 0) != (d[j] >= 0): m = P[k] + (P[j] - P[k]) * d[k] / (d[k] - d[j]); keep.append(m); cut.append(m)
        if len(cut) > 2: out.append(np.array(cut))
        if len(keep) < 3: return out
        P = np.array(keep)
    return out


def inside(p, rings):
    a = np.vstack(rings); b = np.vstack([np.roll(r, -1, 0) for r in rings]); y = p[:, 1:2]; c = (a[:, 1] > y) != (b[:, 1] > y); d = np.where(b[:, 1] == a[:, 1], 1e-9, b[:, 1] - a[:, 1]); return ((c & (p[:, :1] < (b[:, 0] - a[:, 0]) * (y - a[:, 1]) / d + a[:, 0])).sum(1) % 2) > 0


def cut(name, courts):
    """Cut the courts out of one roof mesh; pieces go to a new mesh with the same material and attributes."""
    o = bpy.data.objects[name]; me = o.data; n = len(me.polygons); v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3); st, ln = np.empty(n, np.int32), np.empty(n, np.int32); me.polygons.foreach_get("loop_start", st); me.polygons.foreach_get("loop_total", ln); vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", vi); q = v[vi]; lo, hi = np.minimum.reduceat(q, st), np.maximum.reduceat(q, st); pieces, src, gone = {}, [], set(); order = np.argsort(lo[:, 0]); lx = lo[order, 0]; wide = float((hi[:, 0] - lo[:, 0]).max())
    for c in courts:
        r = np.array(c["rings"][0]); a, b = r.min(0), r.max(0); f = order[np.searchsorted(lx, a[0] - wide):np.searchsorted(lx, b[0])]; f = f[(hi[f, 0] > a[0]) & (lo[f, 1] < b[1]) & (hi[f, 1] > a[1]) & (hi[f, 2] > c["floor"] + 3) & (lo[f, 2] > -250)]; T = tris(c["rings"])
        for i in f:
            if i not in pieces: p = q[st[i]:st[i] + ln[i]].astype(float); z = p[:, 2].mean(); pieces[i] = [p] if ln[i] == 3 else [np.array([[*w, z] for w in t]) for t in tris([p])]
            for t in T: pieces[i] = [k for p in pieces[i] for k in (minus(p, t) if (p[:, :2].max(0) > np.min(t, 0)).all() and (p[:, :2].min(0) < np.max(t, 0)).all() else [p])]
    if not pieces: return 0
    ids = np.array(list(pieces)); own = [k for k in ids for _ in pieces[k]]; P = [p for k in ids for p in pieces[k]]; low = np.concatenate([vi[st[i]:st[i] + ln[i]] for i in ids]); share = np.bincount(vi, minlength=len(v)); bad = np.zeros(n, bool); bad[ids] = True; used = np.bincount(vi[np.repeat(bad, ln)], minlength=len(v))
    if (share == used)[low].all(): v[low, 2] = -300; me.vertices.foreach_set("co", v.ravel()); me.update()
    else:                                                                        # shared vertices: hide by collapsing the faces
        extra = len(v); vi2 = vi.copy(); me.vertices.add(1); me.vertices[extra].co = (0, 0, -300)
        for i in ids: vi2[st[i]:st[i] + ln[i]] = extra
        me.loops.foreach_set("vertex_index", vi2); me.update()
    if P: copy(name + " cut", o, np.vstack(P), [len(p) for p in P], np.array(own))
    return len(ids)


def copy(name, o, verts, sizes, src, uv=None):
    """New mesh whose faces take material and attributes from the faces src of mesh o."""
    w = C.mesh(name, verts, sizes, mats=list(o.data.materials))
    for a in o.data.attributes:
        if a.domain == "FACE" and a.data_type in ("FLOAT_COLOR", "FLOAT_VECTOR") and not a.name.startswith("."):
            k, m = ("color", 4) if a.data_type == "FLOAT_COLOR" else ("vector", 3); d = np.empty(len(a.data) * m, np.float32); a.data.foreach_get(k, d); w.data.attributes.new(a.name, a.data_type, "FACE").data.foreach_set(k, d.reshape(-1, m)[src].ravel())
    if uv is not None: w.data.uv_layers.new(name="bays").data.foreach_set("uv", np.asarray(uv, np.float32).ravel())
    return w


def apply():
    J = json.loads((C.D / "fixes.json").read_text()); K = J["courts"]; B = J["blocks"]; n = {k: cut(k, K) for k in ("City | roofs", "Real | lidar roofs") if k in bpy.data.objects}
    R = [([np.array(r) for r in c["rings"]], c["floor"]) for c in K] + [([np.array(r) for r in b["rings"]], b["z0"] - 2) for b in B]; mids = np.array([r[0].mean(0) for r, _ in R]); size = np.array([np.hypot(*(r[0] - r[0].mean(0)).T).max() for r, _ in R])
    def test(c):                                                                 # walls, ledges and roof boxes that stood on the cut roofs
        hit = np.zeros(len(c), bool); o = np.argsort(c[:, 0]); x = c[o, 0]
        for (r, z), m, s in zip(R, mids, size):
            i = o[np.searchsorted(x, m[0] - s):np.searchsorted(x, m[0] + s)]; i = i[(abs(c[i, 1] - m[1]) < s) & (c[i, 2] > z + 1.5)]
            if len(i): q = c[i, :2]; hit[i[inside(q, r) & inside(q + (.3, .3), r) & inside(q - (.3, .3), r) & inside(q + (.3, -.3), r) & inside(q + (-.3, .3), r)]] = True
        return hit
    n["parts"] = S.sink(test, ("City | walls", "City | trim", "City | detail boxes"), -60.)
    o = bpy.data.objects["City | walls"]; me = o.data; v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", v); a = v.reshape(-1, 4, 3)[:, :2, :2].reshape(-1, 4); key = lambda p: np.round(p * 10).astype(np.int64) @ np.array([1, 1000003, 7919, 15485863]); at = {k: i for i, k in enumerate(key(a).tolist())}; Q, U, src, V, sz, col, lost = [], [], [], [], [], [], 0
    def wall(b, p, q, z0, z1):
        r = J["ref"].get(str(b)); f = at.get(int(key(np.array([r["xy"]]))[0])) if r else None; l = float(np.hypot(*(np.subtract(q, p)))); 
        if f is None: f = 0; r = r or dict(bay=3., storey=3.)
        if l < .05 or z1 - z0 < .3: return
        k, h = max(1, round(l / r["bay"])), max(1, round((z1 - z0) / r["storey"])); Q.append([(*p, z0), (*q, z0), (*q, z1), (*p, z1)]); U.append([(0, 0), (k, 0), (k, h), (0, h)]); src.append(f)
    def cap(b, rings, z):
        for t in tris(rings): V.extend([(*p, z) for p in t]); sz.append(3); col.append(J["colour"][str(b)])
    for c in K:
        for r, top in zip(c["rings"], c["tops"]):
            for i, t in enumerate(top):
                if t > -900: wall(c["b"], r[(i + 1) % len(r)], r[i], c["floor"] - .6, t + .5)      # faces the courtyard
        if c["floor"] - c["ground"] > 2.5: cap(c["b"], c["rings"], c["floor"])
    for b in B:
        for r in b["rings"]: [wall(b["b"], r[i], r[(i + 1) % len(r)], b["z0"] - .5, b["z1"] + .9) for i in range(len(r))]
        cap(b["b"], b["rings"], b["z1"])
    copy("Fix | walls", o, np.array(Q).reshape(-1, 3), np.full(len(Q), 4), np.array(src), U); w = C.mesh("Fix | roofs", np.array(V), sz, mats=list(bpy.data.objects["City | roofs"].data.materials)); C.face_attr(w, "roof", col, True); C.face_attr(w, "rk", np.tile((0, .5, 20.), (len(sz), 1)))
    print("FIX courts", len(K), "blocks", len(B), n, "walls", len(Q), "without a pattern", src.count(0), "caps", len(sz), flush=True)
