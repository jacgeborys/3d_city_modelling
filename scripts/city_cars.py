"""Cars, vans, buses and trams standing still for one aerial picture (Blender; used by city_aerials.py --real2). Data: traffic_v2.npz from city_traffic.py.

Near the camera the lofted models of praga_vehicles.py, further away the simple shapes of city_flyover.py. Positions are simulated, driving sides follow OSM one-way streets.
"""
import bpy
import numpy as np
import city_flyover as F
import praga_vehicles as V
from city_build import D, attr, material, simple
KINDS = {"car": (["Compact", "Saloon", "Estate"], [.42, .30, .28]), "suv": (["Crossover"], [1.]), "van": (["Panel van"], [1.])}


def still(cam, near=420., far=5200., film=False):
    """film: positions through time from traffic_film.npz; returns the fleets for city_flyover.pose()."""
    T = np.load(D / ("traffic_film.npz" if film else "traffic_v2.npz")); fleets = {}; cam = np.atleast_2d(np.array(cam, float)); series = {}; rng = np.random.default_rng(4); m, put = material("Fly | paint"); paint = put(Base_Color=attr("leaf", "Color", "INSTANCER"), Roughness=.35, Metallic=.15, Coat_Weight=.6, Coat_Roughness=.08)
    glass = simple("Fly | car glass", (.015, .018, .022), .06); tyre = simple("Fly | tyre", (.02, .02, .02), .9); red = simple("Fly | livery red", (.42, .02, .02), .4); head = simple("Fly | lamp", (.6, .6, .58), .2); tail = simple("Fly | tail", (.25, .02, .02), .3)
    for k in ("car", "suv", "van", "bus", "tram"): F.MATS[k] = [paint, glass, tyre, head, tail, red if k in ("bus", "tram") else paint]
    colours = np.array([(.80, .80, .79), (.60, .61, .62), (.10, .10, .11), (.34, .35, .37), (.12, .20, .36), (.50, .09, .08), (.45, .40, .32), (.16, .26, .20)]); p = np.array([.22, .20, .23, .18, .07, .05, .03, .02]); Q = {k: T[k][12] for k in F.MATS}; s = T["parked"]; g = rng.choice(3, len(s), p=[.62, .30, .08])
    for i, k in enumerate(("car", "suv", "van")): Q[k] = np.vstack([Q[k], s[g == i]])
    real = None if film or not (D / "cars_real.npy").exists() else np.load(D / "cars_real.npy"); tone = {}
    if real is not None:                                                         # vehicles seen on the 2025 photo replace the simulated ones where the photo was read
        for i, k in enumerate(("car", "suv", "van")): m = real[:, 3] == i; q = Q[k][~((Q[k][:, 0] > -1790) & (Q[k][:, 0] < 2200) & (Q[k][:, 1] > -2480) & (Q[k][:, 1] < 1860) & ~((Q[k][:, 0] > 206) & (Q[k][:, 1] < -430)))]; r = real[m]; Q[k] = np.vstack([q, np.c_[r[:, :2], np.zeros(len(r)), r[:, 2]].astype(q.dtype)]); tone.update({(round(float(x), 2), round(float(y), 2)): e for x, y, e in zip(r[:, 0], r[:, 1], r[:, 4:7])})
    if real is not None: Q["bus"] = Q["bus"][[np.hypot(real[:, 0] - x, real[:, 1] - y).min() > 7.5 for x, y in Q["bus"][:, :2]]]
    def within(P, q): a = np.array(P, float); b = np.roll(a, -1, 0); x, y = q[:, :1], q[:, 1:2]; return ((((a[:, 1] > y) != (b[:, 1] > y)) & (x < (b[:, 0] - a[:, 0]) * (y - a[:, 1]) / (b[:, 1] - a[:, 1] + 1e-12) + a[:, 0])).sum(1) % 2).astype(bool)
    squares = ([(955, 1560), (1052, 1560), (1052, 1640), (1040, 1712), (1012, 1735), (995, 1700), (955, 1665)], [(905, 1828), (957, 1880), (905, 1937), (850, 1885)])      # Castle Square and the Old Town market: no cars
    town = [(1040, 1690), (1075, 1800), (1000, 1960), (900, 2010), (790, 1890), (930, 1660)]                                                                                        # the walled town: residents only, about a quarter
    for k, q in Q.items(): Q[k] = q[~np.any([within(s, q[:, :2]) for s in squares], 0) & ~(within(town, q[:, :2]) & (rng.random(len(q)) > .25))]
    if film:                                                                    # the same vehicles through time; the parked ones do not move
        for k in Q: K = len(T[k]); ref = T[k][12]; m = np.concatenate([np.repeat(ref[None], K, 0) * 0 + T[k], np.repeat(s[g == ("car", "suv", "van").index(k)][None], K, 0)], 1) if k in KINDS else T[k]; w = {tuple(q): i for i, q in enumerate(m[12].tolist())}; series[k] = m[:, [w[tuple(q)] for q in Q[k].tolist()]] + np.array([0, 0, .01, 0], np.float32)
    import city_wz, city_shape as H; up = lambda q: H.vehicles(city_wz.height(np.concatenate([q[..., :2], H.height(q[..., 0], q[..., 1])[..., None] + .2, q[..., 3:]], -1))); Q = {k: up(q) for k, q in Q.items()}; series = {k: up(q) for k, q in series.items()}      # everything on the measured ground, then the decks
    if not film and bpy.context.scene.get('roads50'):
        import city_roads50
        city_roads50.traffic(Q)
        if bpy.context.scene.get('paryska51'):
            import city_paryska51
            city_paryska51.traffic(Q)
        if bpy.context.scene.get('crossings52'):
            import city_crossings52
            city_crossings52.traffic(Q)
    n = {}
    for k, q in Q.items():
        c = colours[rng.choice(8, len(q), p=p)] * rng.uniform(.9, 1.1, (len(q), 1)); d = np.min([np.linalg.norm(q[:, :3] - e, axis=1) for e in cam], 0)
        if k == "van": c = np.where(rng.random((len(q), 1)) < .6, .8, c)
        if tone and k != "tram": c = np.array([tone.get((round(float(e[0]), 2), round(float(e[1]), 2)), d) for e, d in zip(q, c)])      # its own colour
        if k in ("bus", "tram"): c = np.tile((1., .80, .10), (len(q), 1))
        q = q + np.array([0, 0, .05, 0]); sets = [(f"{k} far", F.prototype(k, True), (d >= near * 2.5) & (d < far)), (f"{k} mid", F.prototype(k), (d >= (near if k in KINDS else 0)) & (d < near * 2.5))]
        if k in KINDS:
            names, w = KINDS[k]; pick = rng.choice(len(names), len(q), p=w)
            for i, name in enumerate(names):
                if ((d < near) & (pick == i)).any(): me = V.prototype(name, False); me.materials[0] = paint; sets.append((f"{k} {name}", bpy.data.objects.new(f"Fly | {name} prototype", me), (d < near) & (pick == i)))
        for name, proto, mask in sets:
            if mask.any(): ob = F.fleet(f"Fly | {name}", proto, q[mask, :3], q[mask, 3], c[mask]); n[name] = int(mask.sum()); fleets[name] = (ob, series[k][:, mask] if film else None)
    print("CARS", n, flush=True); return fleets
