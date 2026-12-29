"""Walls with several facade patterns (Blender, in memory; part of city_aerials.py --real2). Zones: data/work/city/zones.json from city_zones_data.py.

dump()    walls as they stand in the finished scene -> walls_final.npz (co, uv, b = row in buildings.npz, attributes)
apply()   cuts every listed wall into its zones (own openings, wall and glass colour) in a new object with the same facade material; the plain wall sinks out of sight
"""
import json
import bpy
import numpy as np
import city_build as C
D = C.D; VEC, COL = ("p1", "p2", "p3", "p4", "p5"), ("wall", "glass", "post")


def read():
    me = bpy.data.objects["City | walls"].data; n = len(me.polygons); co = np.empty(n * 12, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(n, 4, 3); uv = np.empty(n * 8, np.float32); me.uv_layers["bays"].data.foreach_get("uv", uv); out = dict(co=co, uv=uv.reshape(n, 4, 2))
    for k in VEC + COL:
        a = me.attributes[k]; f, w = ("color", 4) if "COLOR" in a.data_type else ("vector", 3); d = np.empty(n * w, np.float32); a.data.foreach_get(f, d); out[k] = d.reshape(-1, w)[:, :3]
    z = np.load(D / "buildings.npz"); key = lambda p: np.round(p[..., :2] * 10).astype(np.int64).reshape(len(p), -1) @ np.array([1, 1000003, 7919, 15485863]); a, q = key(co[:, :2]), key(z["wv"].reshape(-1, 4, 3)[:, :2]); s = np.argsort(q, kind="stable"); p = np.clip(np.searchsorted(q, a, sorter=s), 0, len(q) - 1); hit = q[s[p]] == a
    out["b"] = np.where(hit, z["wb"][s[p]], -1).astype(np.int32); return out


def dump():
    w = read(); ok = (w["b"] >= 0) & (w["co"][:, 2:, 2].max(1) > -44); np.savez(D / "walls_final.npz", **{k: v[ok] for k, v in w.items()}); print("ZONES dumped walls", int(ok.sum()), "of", len(ok), flush=True)
