"""Walls with several facade patterns (Blender, in memory; part of city_aerials.py --real2). Zones: data/work/city/zones.json from city_zones_data.py.

dump()    walls as they stand in the finished scene -> walls_final.npz (co, uv, b = row in buildings.npz, attributes)
apply()   takes the generated walls, bars and ledges of the listed buildings away and builds every zone with the tower kit of city_landmarks.py (real piers, sills, slabs)
Levels, sides, spacing: measured. Materials: named from the photo by readers. Inferred: depth of the relief, rooms, everything on sides marked inferred
"""
import json
import bpy
import numpy as np
import city_build as C
D = C.D; VEC, COL = ("p1", "p2", "p3", "p4", "p5"), ("wall", "glass", "post")


def mbank(Z):
    """Mennica Legacy Tower (107306): one skin all over, dark green glass with a slim vertical fin every 1.4 m on every storey. The reader took reflections for pale bands."""
    if "107306" in Z: Z["107306"] = [{**r, "pattern": "curtain", "wall": "dark grey-green metal", "wall_rgb": [112, 118, 116], "glass": "coal", "storey": 3.99, "bay": 1.4, "open_w": None, "open_h": None, "balconies": False} for r in Z["107306"]]


def read():
    me = bpy.data.objects["City | walls"].data; n = len(me.polygons); co = np.empty(n * 12, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(n, 4, 3); uv = np.empty(n * 8, np.float32); me.uv_layers["bays"].data.foreach_get("uv", uv); out = dict(co=co, uv=uv.reshape(n, 4, 2))
    for k in VEC + COL:
        a = me.attributes[k]; f, w = ("color", 4) if "COLOR" in a.data_type else ("vector", 3); d = np.empty(n * w, np.float32); a.data.foreach_get(f, d); out[k] = d.reshape(-1, w)[:, :3]
    z = np.load(D / "buildings.npz"); key = lambda p: np.round(p[..., :2] * 10).astype(np.int64).reshape(len(p), -1) @ np.array([1, 1000003, 7919, 15485863]); a, q = key(co[:, :2]), key(z["wv"].reshape(-1, 4, 3)[:, :2]); s = np.argsort(q, kind="stable"); p = np.clip(np.searchsorted(q, a, sorter=s), 0, len(q) - 1); hit = q[s[p]] == a
    out["b"] = np.where(hit, z["wb"][s[p]], -1).astype(np.int32); return out


def dump():
    w = read(); ok = (w["b"] >= 0) & (w["co"][:, 2:, 2].max(1) > -44); np.savez(D / "walls_final.npz", **{k: v[ok] for k, v in w.items()}); print("ZONES dumped walls", int(ok.sum()), "of", len(ok), flush=True)




def colour(L, rgb, metal):
    """Finish for a wall colour given in sRGB, in steps of 12 so buildings share materials."""
    c = tuple(int(round(max(20, min(235, v)) / 12) * 12) for v in rgb); k = "z%d_%d_%d%s" % (*c, "m" if metal else ""); L["FIN"].setdefault(k, (tuple(round((v / 255) ** 2.2 * .92, 4) for v in c), .45 if metal else .8, .35 if metal else 0)); return k


def courts(Z, b):
    """Walls city_fix.py put up around opened courtyards and blocks of the listed buildings: (centres, extra pieces per fid) in the pattern of the largest measured zone facing the same way."""
    J = json.loads((D / "fixes.json").read_text()); mid, more = [], {}; nrm = lambda a, b: np.array([b[1] - a[1], a[0] - b[0]]) / max(np.hypot(b[0] - a[0], b[1] - a[1]), 1e-6)
    def one(i, p, q, z0, z1):
        f = str(int(b["fid"][i])); L_ = np.hypot(q[0] - p[0], q[1] - p[1])
        if f not in Z or L_ < .05 or z1 - z0 < .3: return
        n = nrm(p, q); s = max(Z[f], key=lambda r: (r["z1"] - r["z0"]) * np.hypot(r["b"][0] - r["a"][0], r["b"][1] - r["a"][1]) * (1.2 + float(n @ nrm(r["a"], r["b"])))); mid.append(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, (z0 + z1) / 2)); more.setdefault(f, []).append({**s, "a": list(p), "b": list(q), "z0": z0, "z1": z1, "inferred": True})
    for c in J["courts"]:
        for r, top in zip(c["rings"], c["tops"]):
            for i, t in enumerate(top):
                if t > -900: one(c["b"], r[(i + 1) % len(r)], r[i], c["floor"] - .6, t + .5)
    for q in J["blocks"]:
        for r in q["rings"]: [one(q["b"], r[i], r[(i + 1) % len(r)], q["z0"] - .5, q["z1"] + .9) for i in range(len(r))]
    return np.array(mid), more


def apply():
    import city_special as T, city_towers2 as B, city_towers3
    L = B.L; Z = json.loads((D / "zones.json").read_text()); mbank(Z); b = np.load(D / "buildings.npz"); ids = np.flatnonzero(np.isin(b["fid"], [int(k) for k in Z])); e = b["ex"]; fac = np.isclose(e[:, 4:5], np.outer((.16, .24, .30, .38), (1, .84)).ravel()[None], atol=2e-3).any(1); n = []
    L["MATS"].update({k[5:]: bpy.data.materials[k] for k in [m.name for m in bpy.data.materials] if k.startswith("LM | ") and "." not in k[-4:]})
    w = read(); me = bpy.data.objects["City | walls"].data; v = w["co"].copy(); hit = np.isin(w["b"], ids); v[hit, :, 2] = -300; me.vertices.foreach_set("co", v.ravel()); me.update()
    for name, c, o in (("City | trim", b["tv"].mean(1), np.isin(b["tb"], ids)), ("City | detail boxes", e[:, :3] + e[:, 5:6] * [0, 0, .5], np.isin(b["eb"], ids) & fac)): n.append(T.sink(B.same(c[o]), (name,), -40.) if o.any() else 0)
    mid, more = courts(Z, b)
    if len(mid) and "Fix | walls" in bpy.data.objects: n.append(T.sink(B.same(mid), ("Fix | walls",), -400.)); [Z[k].extend(v) for k, v in more.items()]
    for fid, R in Z.items():
        s = L["Tower"](f"Zones {fid}", int(fid) % 9973); s.lite = s.bulk = True; top = max(r["z1"] for r in R)
        for r in R:
            q = L["Wall"]([r["a"], r["b"]]); z0, z1, h = r["z0"], r["z1"], r["z1"] - r["z0"]
            if q.w < .25 or h < .4: continue
            t = r["pattern"]; k = colour(L, r["wall_rgb"] or (150, 150, 145), "metal" in (r["wall"] or "") or t in ("curtain", "louvre")); g = r["glass"]; st = min(max(r["storey"], 2.7), 5.); bay = r["bay"] or {"curtain": 1.5, "bands": 1.5, "ribs": 1.8, "grid": 3., "punched": 3.2, "balconies": 3.6}.get(t, 3.); bay = bay / 2 if t in ("curtain", "bands") and bay > 3.2 else bay
            pier = bay * (1 - min(max(r["open_w"] or .6, .35), .85)); band = st * (1 - min(max(r["open_h"] or .55, .4), .8))
            if t == "blank" or h < 2.2 or q.w < .8 and t != "curtain": s.blank(k, q, z0, z1, 3.6, .2)
            elif t == "louvre": s.louvres(q, z0, z1, k)
            else:
                o = dict(curtain=dict(mull=(k, .09, .14), ledge=(k, .42, .16), sill=0), bands=dict(mull=(k, .06, .14), ledge=(k, max(band, .9), .28), sill=0), ribs=dict(mull=(k, min(max(pier, .3), 1.3), .45), ledge=(k, .4, .2), sill=0), grid=dict(mull=(k, min(max(pier, .4), 1.6), .32), ledge=(k, min(max(band, .6), 1.8), .30), sill=0),
                         punched=dict(mull=(k, bay * .5, .22), ledge=(k, st * .48, .24), sill=0), balconies=dict(mull=(k, min(max(pier, .35), 1.2), .3), ledge=(k, .34, 1.25), sill=0))[t]
                s.curtain(q, z0, z1, st, bay, g, blind=.25, lit=.3, vary=.05 if t == "curtain" else .1, **o)
                if t == "balconies" or r.get("balconies") and t != "curtain":
                    m = max(1, round(h / st)); f = np.linspace(z0, z1, m + 1)[:-1]; [s.rail(k, q, np.array([.0]), np.array([q.w]), a + .15, a + 1.1, 1.18, 1.28) for a in f]
            if abs(z1 - top) < 1.2 or t != "curtain" and h > 8: s.rail(k, q, np.array([0.]), np.array([q.w]), z1 - .15, z1 + (.9 if abs(z1 - top) < 1.2 else .15), -.35, .34)
        s.finish()
    print("ZONES buildings", len(Z), "walls taken away", int(hit.sum()), "bars", n, flush=True)
