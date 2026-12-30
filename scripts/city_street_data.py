"""Street level data for one place (py -3.8): clean kerbs, beds, tracks and furniture from the local OpenStreetMap file, lane lines from the 5 cm photo redrawn as smooth lines.

  py -3.8 -W ignore scripts/city_street_data.py [NAME] [check.jpg]      -> data/work/city/street.json (used by city_street.py)
Mapped (OSM, ODbL): carriageways (area:highway), islands, beds, platforms, tracks, crossings, lamps, signals, catenary masts, shelters, stairs, fences, bollards, bins, benches.
Measured on the photo of 27 April 2025: lane lines, dash rhythm, arrows. Inferred: sizes and shapes of all furniture, side of the road of signal poles, people.
"""
import json, math, re, sqlite3, struct, sys, time
from pathlib import Path
import cv2
import numpy as np
import shapely
from pyproj import Transformer
sys.path.insert(0, str(Path(__file__).resolve().parent))
import city_paint_data as P
D = P.D; T = Transformer.from_crs(4326, 2180, always_xy=True).transform; B = Transformer.from_crs(2180, 4326, always_xy=True).transform
ZONES = {"dmowski": (775, -500, 1130, -40)}
GREEN = {"garden": "shrub", "grass": "grass", "flowerbed": "shrub", "scrub": "shrub", "shrubbery": "shrub"}


def osm(box):
    """[(tags, geometry in local metres)] touching the box."""
    c = sqlite3.connect(str(D / "osm/warsaw_osm.gpkg")); x, y = B(np.array([box[0], box[2], box[0], box[2]]) + P.OX, np.array([box[1], box[1], box[3], box[3]]) + P.OY); w, e, s, n = min(x), max(x), min(y), max(y); out = []
    for t in ("points", "lines", "multipolygons"):
        cols = [r[1] for r in c.execute(f"pragma table_info({t})") if r[1] not in ("fid", "geom", "other_tags", "z_order")]
        for r in c.execute(f"select {','.join(cols)},other_tags,geom from {t}"):
            b = r[-1]; k = (b[3] >> 1) & 7
            if k:
                q = struct.unpack("<4d", b[8:40])
                if q[0] > e or q[1] < w or q[2] > n or q[3] < s: continue
            else:
                a, d = struct.unpack("<dd", b[-16:])
                if not (w < a < e and s < d < n): continue
            tags = {i: v for i, v in zip(cols, r) if v}; tags.update(re.findall(r'"([^"]+)"=>"([^"]*)"', r[-2] or "")); g = shapely.from_wkb(bytes(b[8 + [0, 32, 48, 48, 64][k]:])); a = shapely.get_coordinates(g)
            out.append((tags, shapely.set_coordinates(g, np.stack(T(a[:, 0], a[:, 1]), 1) - (P.OX, P.OY))))
    return out


def polys(g): return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > .3]
def lines(g): return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "LineString" and p.length > .3]
def area(g):
    """Closed ways that the extract keeps as lines count as areas."""
    if g.geom_type in ("Polygon", "MultiPolygon"): return g if g.is_valid else g.buffer(0)
    if g.geom_type == "LineString" and len(g.coords) > 3 and g.is_ring: return shapely.Polygon(g.coords).buffer(0)
def rings(g): return [[np.round(np.array(r.coords)[:-1, :2], 2).tolist() for r in (p.exterior, *p.interiors)] for p in polys(g)]
def smooth(g, r=.6): return g.buffer(r, quad_segs=6).buffer(-2 * r, quad_segs=6).buffer(r, quad_segs=6).simplify(.03)


def chains(S):
    """Strokes (centre, direction, length) of one painted line -> smooth curve, solid or with its own dash rhythm."""
    n = len(S); c, u, l = S[:, :2], S[:, 2:4], S[:, 4]; up = list(range(n))
    def find(i):
        while up[i] != i: up[i] = up[up[i]]; i = up[i]
        return i
    for i in range(n):                                                          # each stroke is joined to the nearest one ahead that lies on its own axis
        s = np.where(u @ u[i] < 0, -1., 1.); d = c - c[i]
        for way in (1, -1):
            f = d @ u[i] * way; gap = f - l / 2 - l[i] / 2; q = d / np.maximum(np.hypot(*d.T), .01)[:, None]; bend = np.maximum(abs(np.cross(q, u[i])), abs((q[:, 0] * u[:, 1] - q[:, 1] * u[:, 0]))); off = abs(np.cross(d, u[i]))
            ok = (f > .3) & (gap < np.where(bend < .03, 14., 9.)) & (gap > -.4) & (bend < np.where(f < 4, .13, .10)) & (abs(np.cross(u, u[i])) < .22) & (off < .25 + .07 * f)
            if ok.any(): j = np.flatnonzero(ok)[np.argmin(gap[ok])]; up[find(i)] = find(j)
    out = []; g = np.array([find(i) for i in range(n)])
    for k in np.unique(g):
        i = np.flatnonzero(g == k); tot = l[i].sum()
        if tot < 1.6 or (len(i) == 1 and l[i][0] < 2.5): continue
        ends = np.vstack([c[i] - u[i] * l[i, None] / 2, c[i] + u[i] * l[i, None] / 2]); m = ends.mean(0); ax = np.linalg.svd(ends - m, full_matrices=False)[2][0]; nr = np.array([-ax[1], ax[0]]); a, b = (ends - m) @ ax, (ends - m) @ nr; span = np.ptp(a)
        deg = 1 if len(i) < 3 or span < 7 else 2 if span < 25 else 3; w = np.tile(l[i], 2); pf = np.polyfit(a, b, deg, w=np.sqrt(w)); r = b - np.polyval(pf, a)
        if abs(r).max() > .45: ok = abs(r) < .35; pf = np.polyfit(a[ok], b[ok], deg) if ok.sum() > deg + 2 else pf
        t = np.linspace(a.min(), a.max(), max(2, int(span / .5) + 1)); L = np.c_[t, np.polyval(pf, t)]; L = m + L[:, :1] * ax + L[:, 1:] * nr; s0, s1 = (np.sort(np.stack([a[:len(i)], a[len(i):]]), 0)); o = np.argsort(s0); s0, s1 = s0[o], s1[o]; join = np.r_[True, s0[1:] - np.maximum.accumulate(s1)[:-1] > .35]
        s0, s1 = s0[join], np.array([s1[q].max() for q in np.split(np.arange(len(s1)), np.flatnonzero(join)[1:])]); d = s1 - s0; cover = d.sum() / span
        if cover > .8 or len(s0) < 2: out.append((L, None)); continue
        dash = float(np.median(d)); st = np.diff((s0 + s1) / 2); base = float(np.median(st[st < 1.6 * st.min() + .3])); turn = np.exp(2j * np.pi * (s0 + s1) / 2 / base)
        if d.max() > 3 * dash and d.max() > 8 or abs(turn.mean()) < .55: out.append((L, [(float(p - a.min()), float(q - a.min())) for p, q in zip(s0, s1)])); continue      # no clear rhythm: the pieces as measured
        ph = (np.angle(turn.mean()) / 2 / np.pi) % 1 * base; k0 = np.arange(math.floor((a.min() - ph) / base), math.ceil((a.max() - ph) / base) + 1) * base + ph; seg = [(max(q - dash / 2, a.min()), min(q + dash / 2, a.max())) for q in k0]; out.append((L, [(p - a.min(), q - a.min()) for p, q in seg if q - p > .4 * dash]))
    return out


def ribbon(L, a, b, w):
    """Quads of a stripe along the polyline L between chainages a and b (measured on its chord)."""
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]; k = np.unique(np.r_[a, s[(s > a + .3) & (s < b - .3)], b]) if b - a > 3 else np.array([a, b]); p = np.stack([np.interp(k, s, L[:, i]) for i in (0, 1)], 1); d = np.gradient(p, axis=0); d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]; n = np.c_[-d[:, 1], d[:, 0]] * w / 2
    return [[(p[i] - n[i]).tolist(), (p[i + 1] - n[i + 1]).tolist(), (p[i + 1] + n[i + 1]).tolist(), (p[i] + n[i]).tolist()] for i in range(len(p) - 1)]


def arrow(kind, c, u):
    """Polish P-8 style lane arrow, 4 m long, pointing along u; kind: s straight, l left, r right, sl, sr."""
    n = np.array([-u[1], u[0]]); R = [[(-2, -.07), (.6, -.07), (.6, .07), (-2, .07)]]
    if "s" in kind: R += [[(.6, -.07), (.9, -.07), (.9, .07), (.6, .07)], [(.8, -.28), (2, 0), (.8, .28)]]
    for k, s in (("l", 1), ("r", -1)):
        if k in kind: b = -.5 if "s" in kind else .5; R += [[(b, 0), (b + .16, 0), (b + .75, s * .42), (b + .62, s * .50)], [(b + .42, s * .62), (b + .92, s * .30), (b + 1.1, s * .95)]]
    return [[(c + u * x + n * y).tolist() for x, y in r] for r in R]


def build(name):
    t0 = time.time(); box = ZONES[name]; bx = shapely.box(*box); O = [(g, a) for g, a in osm(box) if a.intersects(bx)]; road, isl, green, foot, cyc, plat, bays = [], [], [], [], [], [], []; S = dict(box=box); pts = {}
    low = lambda g: g.get("layer", "0").startswith("-") or g.get("tunnel", "no") != "no" or g.get("location") == "underground" or g.get("level", "0").startswith("-")
    for g, a in O:
        if low(g) and "steps" not in g.get("highway", ""): continue
        ah = g.get("area:highway"); p = area(a)
        if ah and p is not None: (isl if ah == "traffic_island" else foot if ah in ("footway", "pedestrian", "steps") else cyc if ah == "cycleway" else road).append(p)
        k = GREEN.get(g.get("leisure")) or GREEN.get(g.get("landuse")) or GREEN.get(g.get("natural"))
        if k and p is not None: green.append((k, p))
        if (g.get("railway") == "platform" or g.get("public_transport") == "platform") and p is not None and p.area < 900: plat.append(p)
        if g.get("amenity") == "parking" and p is not None and g.get("parking") in ("street_side", "surface"): bays.append(p)
    U = shapely.unary_union; build_ = U([area(a) for g, a in O if "building" in g and not low(g) and area(a) is not None and g.get("building") not in ("roof",)]); island = smooth(U(isl)).intersection(bx); beds = {k: U([p for q, p in green if q == k]).buffer(0).intersection(bx).difference(build_) for k in ("shrub", "grass")}; beds["grass"] = beds["grass"].difference(beds["shrub"])
    known = U(road).buffer(-.5) if road else shapely.Point(0, 0); road += [q for g, a in O if g.get("highway") in ("residential", "service", "tertiary", "secondary", "unclassified") and not low(g) and a.geom_type == "LineString" and not area(a) and g.get("service") != "parking_aisle" for l in lines(a.difference(known)) if l.length > 3 and "paving" not in g.get("surface", "") for q in polys(l.buffer(float(re.sub(r"[^0-9.]", "", g.get("width", "")) or (4. if g.get("highway") == "service" else 6.5)) / 2 + .1, cap_style="flat").difference(build_))]      # streets without a mapped outline: axis with a width
    tar = U([p.buffer(.05) for p in road]).buffer(-.05).intersection(bx); tar = smooth(tar.difference(island).difference(U([p.buffer(-.1) for _, p in green])).difference(U([p.buffer(-.1) for p in plat])))
    tram = [l for g, a in O if g.get("railway") == "tram" and not low(g) for l in lines(a.intersection(bx))]; bed = U([l.buffer(1.75, cap_style="flat") for l in tram]).buffer(.5).buffer(-.5)
    ways = [(g, a) for g, a in O if g.get("highway") == "cycleway" and not low(g) and a.geom_type == "LineString" and not area(a)]; path = U([a.buffer(1.25, cap_style="flat", join_style="round") for g, a in ways] or [shapely.Point(0, 0)]).union(U(cyc) if cyc else shapely.Point(0, 0)).buffer(.3).buffer(-.3).intersection(bx)
    S.update(tar=rings(tar), island=rings(island), shrub=rings(smooth(beds["shrub"], .2)), grass=rings(smooth(beds["grass"], .2)), platform=rings(U(plat).difference(U([l.buffer(1.3) for l in tram])).intersection(bx)), track=rings(bed), tram=[np.round(np.array(l.segmentize(6).coords if hasattr(l, "segmentize") else shapely.segmentize(l, 6).coords), 2).tolist() for l in tram], cycle_path=rings(path.difference(tar).difference(bed)), cycle_cross=rings(path.intersection(tar.union(bed))), bays=rings(U(bays).intersection(bx)) if bays else [])
    # crossings: zebra bars parallel to the traffic, across the mapped footway
    zebra, strokes = [], []; cross = [a for g, a in O if g.get("footway") == "crossing" and g.get("crossing") != "unmarked" and g.get("crossing:markings") != "no" and not low(g)]
    for a in cross:
        k = np.array(a.coords); u = k[-1] - k[0]; L = np.hypot(*u); u /= L; far = shapely.LineString([k[0] - u * 6, k[-1] + u * 6]); n = np.array([-u[1], u[0]])
        for l in lines(far.intersection(tar)):
            if l.distance(a) > .5: continue
            q = np.array(l.coords); w = l.length; m = max(2, int(w)); s0 = (w - (m - .5)) / 2
            for i in range(m): c = q[0] + u * (s0 + i + .25); zebra.append([(c + u * x + n * y).tolist() for x, y in ((-.25, -2), (.25, -2), (.25, 2), (-.25, 2))])
    Z = U([shapely.Polygon(z) for z in zebra]).buffer(.6) if zebra else shapely.Point(0, 0)
    # lane lines
    near = [p.buffer(-.35) for p in polys(tar)]; tr = []; s = 90
    for x in np.arange(box[0], box[2], s):
        for y in np.arange(box[1], box[3], s): q = shapely.box(x - 5, y - 5, x + s + 5, y + s + 5); m = [p for g in near for p in polys(g.intersection(q))]; tr += P.trace(float(x), float(y), s, m, P.near_cars(x, y, s)) if m else []
    red = [shapely.Polygon(p).buffer(0) for k, p, _ in tr if k == 1 and len(p) > 2]; Q = []; heads = []
    for k, p, h in tr:
        if k: continue
        p = np.array(p, float); c = p.mean(0)
        if Z.contains(shapely.Point(c)) or not tar.contains(shapely.Point(c)): continue
        (cx, cy), (w, h_), ang = cv2.minAreaRect((p - c).astype(np.float32)); r = cv2.boxPoints(((cx, cy), (w, h_), ang)); e = [r[1] - r[0], r[2] - r[1]]; L_ = [np.hypot(*i) for i in e]; i = int(L_[1] > L_[0]); ln, wd = L_[i], L_[1 - i]; u = e[i] / max(ln, .01)
        if wd < .42 and ln > .8: Q.append([cx + c[0], cy + c[1], *u, ln])
        elif 2.2 < ln < 7.5 and .35 < wd < 1.9: heads.append((p, c + (cx, cy), u, ln, wd))
    S["raw"] = len(Q); quads = [q for q in zebra]; n = [0, 0]
    for L, seg in chains(np.array(Q, float)):
        for a, b in ([(0, 1e9)] if seg is None else seg): t = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))][-1]; quads += ribbon(L, a, min(b, t), .13) if min(b, t) - a > .3 else []
        n[seg is not None] += 1
    tris = []; na = 0
    for p, c, u, ln, wd in heads:
        q = shapely.Polygon(p).buffer(0); nr = np.array([-u[1], u[0]]); s = (p - c) @ u; v = (p - c) @ nr; m = [q.intersection(shapely.LineString([c + u * x - nr * 3, c + u * x + nr * 3])).length for x in np.linspace(-ln / 2 * .9, ln / 2 * .9, 13)]
        if np.sum(m[7:]) < np.sum(m[:6]): u, nr, s, v = -u, -nr, -s, -v
        tail = np.median(v[s < 0]) if (s < 0).any() else 0; hd = v[s > 0]
        if not len(hd): continue
        lf, rt = hd.max() - tail, tail - hd.min(); kind = "l" if lf > 1.9 * rt and lf > .45 else "r" if rt > 1.9 * lf and rt > .45 else "s"; kind = "s" + kind if kind != "s" and wd > .8 and ln > 4.6 else kind; tris += arrow(kind, c, u); na += 1
    S.update(paint=quads, arrows=tris)
    # furniture
    side = lambda p, g=.7: (lambda e: (lambda q: q + (q - p) / max(np.hypot(*(q - p)), .01) * g if tar.contains(shapely.Point(p)) else p)(np.array(shapely.shortest_line(shapely.Point(p), e).coords[-1])))(tar.boundary)
    hw = [(g, a) for g, a in O if g.get("highway") in ("primary", "secondary", "tertiary", "residential", "service", "unclassified") and a.geom_type == "LineString"]; tree_ = shapely.STRtree([a for _, a in hw])
    def heading(p):
        g, a = hw[tree_.nearest(shapely.Point(p))]; s = a.project(shapely.Point(p)); q0, q1 = a.interpolate(max(0, s - 2)), a.interpolate(min(a.length, s + 2)); return math.atan2(q1.y - q0.y, q1.x - q0.x), g
    one = lambda f: [np.array(a.coords[0]) for g, a in O if a.geom_type == "Point" and f(g) and not low(g)]
    toward = lambda p: (lambda q: math.atan2(q.y - p[1], q.x - p[0]))(shapely.Point(shapely.shortest_line(shapely.Point(p), tar).coords[-1]))
    S["lamp"] = [[*q, toward(q)] for q in map(side, one(lambda g: g.get("highway") == "street_lamp"))]; S["mast"] = [p.tolist() for p in one(lambda g: g.get("power") == "catenary_mast")]
    sig = []
    for p in one(lambda g: g.get("highway") == "traffic_signals"):              # poles on both kerbs of the carriageway, lights facing the traffic
        h, g = heading(p); n_ = np.array([-math.sin(h), math.cos(h)]); l = [i for i in lines(shapely.LineString([p - n_ * 14, p + n_ * 14]).intersection(tar)) if i.distance(shapely.Point(p)) < 1]
        if l: q = np.array(l[0].coords); q = q[np.argsort((q - p) @ n_)]; w = l[0].length; sig += [[*(q[0] - n_ * .6), h, min(w * .45, 5.) if w > 8 else 0], [*(q[-1] + n_ * .6), h, 0]]
    S["signal"] = [list(map(float, s)) for s in sig]
    for k, f in dict(bin=lambda g: g.get("amenity") == "waste_basket", bench=lambda g: g.get("amenity") == "bench", bollard=lambda g: g.get("barrier") == "bollard", rack=lambda g: g.get("amenity") == "bicycle_parking", advert=lambda g: "advertising" in g, stop=lambda g: g.get("highway") == "bus_stop", hydrant=lambda g: g.get("emergency") == "fire_hydrant" and g.get("fire_hydrant:type") == "pillar").items(): S[k] = [[*p, toward(p)] for p in one(f) if not tar.buffer(-.3).contains(shapely.Point(p))]
    S["shelter"] = rings(U([area(a) for g, a in O if (g.get("amenity") == "shelter" or g.get("shelter_type") == "public_transport") and area(a) is not None and area(a).area < 90] or [shapely.Polygon()]))
    S["kiosk"] = rings(U([area(a) for g, a in O if "building" in g and not low(g) and area(a) is not None and area(a).area < 45 and g.get("building") in ("kiosk", "retail", "service")] or [shapely.Polygon()]))
    S["fence"] = [np.round(np.array(l.coords), 2).tolist() for g, a in O if g.get("barrier") in ("fence", "guard_rail", "handrail", "railing") and not low(g) for l in lines(a.boundary if a.geom_type != "LineString" else a)]; S["wall"] = [np.round(np.array(l.coords), 2).tolist() for g, a in O if g.get("barrier") in ("retaining_wall", "wall") for l in lines(a.boundary if a.geom_type != "LineString" else a) if bx.contains(l)]
    S["steps"] = [[*(k := np.array(a.coords))[0 if g["incline"] == "up" else -1].tolist(), *k[-1 if g["incline"] == "up" else 0].tolist()] for g, a in O if g.get("highway") == "steps" and a.geom_type == "LineString" and g.get("incline") in ("up", "down") and "conveying" not in g and g.get("level", "0;-1") == "0;-1" and "layer" not in g and 6 < a.length < 13 and bx.contains(a)]      # foot, head: underpass stairs
    # trees of the city model that the 2025 laser survey no longer shows
    import city_bridges_data as H
    q = np.load(D / "trees_v2.npz"); e = np.load(D / "trees_extra.npy"); A = np.vstack([q["xyz"][:, :2], e[:, :2]]); A = A[(A[:, 0] > box[0]) & (A[:, 0] < box[2]) & (A[:, 1] > box[1]) & (A[:, 1] < box[3])]; m = np.mgrid[-2:2.1:.5, -2:2.1:.5].reshape(2, -1); top = [np.nanpercentile(np.array(H.surface(x + m[0], y + m[1]), float), 80) for x, y in A]; S["gone"] = A[np.array(top) < 1.6].tolist()
    # people: on paving, denser near stops and stairs (inferred)
    rng = np.random.default_rng(12); free = bx.difference(U([tar, beds["shrub"], beds["grass"], build_, bed, path])); hot = np.array([p for p in S["stop"]] + [[*s[2:], 0] for s in S["steps"]] + [[*np.mean(r[0], 0), 0] for r in S["platform"]])[:, :2]; Pp = []
    c = rng.uniform(box[:2], box[2:], (9000, 2)); d = np.sqrt(((c[:, None] - hot[None]) ** 2).sum(2)).min(1); c = c[rng.random(len(c)) < .05 + .55 * np.exp(-d / 14)]; free = free.buffer(-.4); shapely.prepare(free); c = c[shapely.contains_xy(free, *c.T)][:520] if hasattr(shapely, "contains_xy") else c
    for a in cross:
        k = np.array(a.coords); L = a.length; u = (k[-1] - k[0]) / np.hypot(*(k[-1] - k[0]))
        if g.get("crossing") != "x": Pp += [[*(k[0] + u * rng.uniform(0, L) + np.array([-u[1], u[0]]) * rng.uniform(-1.5, 1.5)), math.atan2(u[1], u[0]) + rng.choice([0, np.pi])] for _ in range(rng.integers(2, 7))]
    S["people"] = [[*p, rng.uniform(0, 2 * np.pi)] for p in c] + Pp; S["people"] = [list(map(float, p)) for p in S["people"]]
    print(name, "s", round(time.time() - t0, 1), "| asphalt m2", round(tar.area), "beds m2", round(beds["shrub"].area + beds["grass"].area), "| strokes", S["raw"], "-> lines", n, "arrows", na, "zebra bars", len(zebra), "|", {k: len(v) for k, v in S.items() if isinstance(v, list) and k not in ("paint", "arrows", "box")})
    return S


def check(S, out, box=None, f=8):
    x0, y0, x1, y1 = box or S["box"]; im = P.ortho(x0, y0, x1, y1, 1 / f)[..., ::-1].copy(); o = np.full_like(im, 150); px = lambda q: np.round((np.asarray(q, float)[:, :2] - (x0, y1)) * (f * 16, -f * 16)).astype(np.int32)
    for k, c in (("tar", (70, 68, 66)), ("track", (110, 118, 122)), ("platform", (190, 190, 190)), ("grass", (50, 120, 70)), ("shrub", (40, 90, 50)), ("island", None), ("cycle_path", (90, 100, 160)), ("cycle_cross", (50, 50, 170))):
        for r in S[k]: cv2.fillPoly(o, [px(i) for i in r], c, shift=4) if c else None; cv2.polylines(o, [px(i) for i in r], True, (215, 215, 215), 1, shift=4)
    for q in S["paint"] + S["arrows"]: cv2.fillPoly(o, [px(q)], (240, 240, 240), shift=4)
    for l in S["tram"]: cv2.polylines(o, [px(l)], False, (30, 30, 30), 1, shift=4)
    for k, c in (("lamp", (0, 255, 255)), ("signal", (0, 0, 255)), ("mast", (255, 0, 255)), ("bin", (255, 120, 0)), ("bollard", (0, 200, 0)), ("people", (255, 255, 0))):
        for p in S[k]: cv2.circle(o, tuple(int(v) for v in px([p])[0] // 16), 3 if k == "people" else 5, c, -1)
    cv2.imwrite(out, np.hstack([im, o]), [1, 88])


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a in ZONES] or list(ZONES); f = D / "street.json"; A = json.loads(f.read_text()) if f.exists() else {}
    for n in names: A[n] = build(n)
    f.write_text(json.dumps(A)); jpg = [a for a in sys.argv[1:] if a.endswith(".jpg")]
    if jpg: check(A[names[0]], jpg[0], (820, -420, 1050, -190), 5)
