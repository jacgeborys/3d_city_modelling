"""Hand-composed skyline landmarks with layered facades (rooms, slabs, blinds, separate lites, frames), as Q22 had. Blender script.

  blender -b --factory-startup --python-exit-code 1 --python scripts/city_landmarks.py -- TAG [--only varso,zlota] [--look dusk]

Outlines and setbacks: 2025 DSM and wall returns. Facade types: read from the 2022 obliques. Bay phase, room depth, blinds, lights: invented.
Saves output/TAG.blend (one object per landmark, "LM | ..."), which city_build.py appends; previews go to output/renders/TAG_<name>.png.
"""
import json, math, sys
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon

ROOT = Path(__file__).resolve().parents[1]
argv = sys.argv[sys.argv.index("--") + 1:]; TAG = argv[0]
opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
ROOFS = json.loads((ROOT / "data/work/city/landmark_roofs.json").read_text())
MATS = {}
# key: colour, roughness, metal, see-through share
FIN = {"frame": ((.27, .28, .28), .5, .2), "alu": ((.40, .44, .46), .34, .6), "white": ((.74, .75, .73), .5, .05), "graph": ((.045, .052, .058), .42, .4), "steel": ((.17, .20, .22), .36, .6),
       "joint": ((.012, .016, .02), .6, .1), "slab": ((.20, .21, .20), .7, 0), "deck": ((.27, .27, .26), .85, 0), "darkdeck": ((.10, .105, .11), .85, 0), "plant": ((.46, .47, .47), .6, .2),
       "seafoam": ((.36, .47, .43), .5, .1), "sage": ((.30, .34, .30), .55, .05), "bronze": ((.115, .105, .095), .45, .35), "red": ((.55, .05, .03), .5, 0), "verdigris": ((.10, .40, .33), .5, .1),
       "terrace": ((.42, .25, .17), .8, 0), "ice": ((.52, .63, .72), .25, .3), "zpale": ((.27, .36, .42), .28, .3), "sign": ((.9, .92, .94), .4, 0), "green": ((.07, .16, .05), .9, 0),
       "stone": ((.44, .42, .39), .6, .05), "granite": ((.34, .25, .22), .55, .05), "pale": ((.55, .60, .65), .5, .1), "aquatile": ((.36, .52, .54), .35, .2), "navy": ((.03, .09, .30), .4, 0),
       "plaster": ((.47, .20, .115), .85, 0), "cream": ((.55, .47, .36), .75, 0), "tile": ((.33, .115, .06), .8, 0), "copper": ((.27, .45, .38), .55, .1), "gold": ((.85, .55, .12), .25, .9), "pane": ((.035, .04, .05), .12, .5)}
FLOOD = {"plaster": .55, "cream": .5, "copper": .16}                       # historic fronts are floodlit after dark
GLASS = {"teal": (.42, .66, .66), "forest": (.27, .42, .34), "blue": (.34, .54, .74), "steel": (.36, .50, .64), "smoke": (.36, .44, .49), "jade": (.34, .56, .50), "umber": (.33, .35, .32), "aqua": (.42, .66, .68), "ink": (.20, .29, .40), "coal": (.17, .21, .25), "zglass": (.095, .135, .145), "interglass": (.020, .036, .036), "skylightglass": (.028, .046, .046)}


def night(t):
    n = t.nodes.new("ShaderNodeAttribute"); n.attribute_type = "VIEW_LAYER"; n.attribute_name = "night"; return n.outputs["Fac"]


def mat(key):
    if key in MATS: return MATS[key]
    m = bpy.data.materials.new("LM | " + key); m.use_nodes = True; t = m.node_tree; p = t.nodes["Principled BSDF"]; L = t.links.new
    tone = t.nodes.new("ShaderNodeAttribute"); tone.attribute_name = "tone"
    def mul(a, b):
        n = t.nodes.new("ShaderNodeMath"); n.operation = "MULTIPLY"
        for i, v in enumerate((a, b)): L(v, n.inputs[i]) if hasattr(v, "links") else setattr(n.inputs[i], "default_value", v)
        return n.outputs[0]
    def tint(c):
        n = t.nodes.new("ShaderNodeMix"); n.data_type = "RGBA"; n.blend_type = "MULTIPLY"; n.inputs[0].default_value = 1; n.inputs[6].default_value = (*c, 1); L(tone.outputs["Color"], n.inputs[7]); return n.outputs[2]
    if key == "room":                                                         # tone = wall colour of the room, alpha = lit after dark
        L(tone.outputs["Color"], p.inputs["Base Color"]); L(tone.outputs["Color"], p.inputs["Emission Color"]); p.inputs["Roughness"].default_value = .8
        a = t.nodes.new("ShaderNodeMath"); a.operation = "ADD"; a.inputs[1].default_value = .10; L(mul(mul(tone.outputs["Alpha"], night(t)), 5.5), a.inputs[0]); L(a.outputs[0], p.inputs["Emission Strength"])
    elif key in ("led", "lamp", "beacon"):
        c = dict(led=(.75, .88, 1), lamp=(1, .78, .5), beacon=(1, .03, .02))[key]; p.inputs["Base Color"].default_value = (*[.7 * v for v in c], 1); p.inputs["Emission Color"].default_value = (*c, 1)
        L(mul(night(t), dict(led=5., lamp=4., beacon=50.)[key]), p.inputs["Emission Strength"])
    elif key.startswith("g:"):
        c = GLASS[key[2:]]; L(tint(c), p.inputs["Base Color"]); p.inputs["Metallic"].default_value = 1; p.inputs["Roughness"].default_value = .07
        g = t.nodes.new("ShaderNodeBsdfTransparent"); g.inputs[0].default_value = (*[.45 + .5 * v for v in c], 1); f = t.nodes.new("ShaderNodeFresnel"); f.inputs[0].default_value = 1.45
        r = t.nodes.new("ShaderNodeMapRange"); L(f.outputs[0], r.inputs[0]); r.inputs[1].default_value = .03; r.inputs[2].default_value = .6; r.inputs[3].default_value = .62; r.inputs[4].default_value = .97
        x = t.nodes.new("ShaderNodeMixShader"); L(r.outputs[0], x.inputs[0]); L(g.outputs[0], x.inputs[1]); L(p.outputs[0], x.inputs[2]); L(x.outputs[0], t.nodes["Material Output"].inputs[0])
    else:
        c, r, me = FIN[key]; L(tint(c), p.inputs["Base Color"]); p.inputs["Roughness"].default_value = r; p.inputs["Metallic"].default_value = me
        if key in FLOOD: L(tint([a * b for a, b in zip(c, (1., .74, .46))]), p.inputs["Emission Color"]); L(mul(night(t), FLOOD[key]), p.inputs["Emission Strength"])
        if key == "sign": L(tone.outputs["Color"], p.inputs["Emission Color"]); L(mul(night(t), 4.), p.inputs["Emission Strength"])
    MATS[key] = m; return m


class Wall:
    """A wall line (points run counter-clockwise, outward = right) that may shift outward with height: push(z, share along) in metres."""
    def __init__(s, pts, push=None):
        s.P = np.array(pts, float); d = np.diff(s.P, axis=0); l = np.hypot(*d.T); s.S = np.r_[0, np.cumsum(l)]; s.w = float(s.S[-1]); s.push = push
        n = np.c_[d[:, 1], -d[:, 0]] / l[:, None]; v = np.vstack([n[:1], n[:-1] + n[1:], n[-1:]]); s.N = v / np.hypot(*v.T)[:, None]

    def at(s, x, z, d=0.):
        x, z, d = np.broadcast_arrays(*[np.asarray(v, float) for v in (x, z, d)]); f = lambda A: np.stack([np.interp(x, s.S, A[:, i]) for i in (0, 1)], -1)
        o = d + (s.push(z, x / s.w) if s.push else 0.); xy = f(s.P) + f(s.N) * o[..., None]; return np.concatenate([xy, z[..., None]], -1)


class Bent(Wall):
    """A wall between two corner lines, each a function height -> (x, y)."""
    def __init__(w, a, b, width, inset=0): w.a, w.b, w.w, w.k = a, b, width, inset; w.S = np.array([0, width])
    def at(w, x, z, d=0.):
        x, z, d = np.broadcast_arrays(*[np.asarray(v, float) for v in (x, z, d)]); p, q = w.a(z), w.b(z); t = q - p; t = t / np.linalg.norm(t, axis=-1, keepdims=True); n = np.stack([t[..., 1], -t[..., 0]], -1)
        return np.concatenate([p + (q - p) * (x / w.w)[..., None] + n * (d - w.k)[..., None], z[..., None]], -1)


class Tower:
    def __init__(s, name, seed):
        s.name, s.rng, s.V, s.I, s.T, s.keys, s.n = name, np.random.default_rng(seed), [], [], [], [], 0; s.signs = []; s.lite = False      # lite: second-rank buildings, no slabs or lamps behind the glass

    def add(s, key, a, b, c, d, tone=None):
        a, b, c, d = [np.atleast_2d(np.asarray(v, float)) for v in (a, b, c, d)]; n = max(len(v) for v in (a, b, c, d)); Q = np.stack([np.broadcast_to(v, (n, 3)) for v in (a, b, c, d)], 1)
        ok = np.linalg.norm(np.cross(Q[:, 2] - Q[:, 0], Q[:, 3] - Q[:, 1]), axis=1) > 1e-5
        t = np.ones((n, 4)) if tone is None else np.broadcast_to(np.asarray(tone, float), (n, 4))
        if key not in s.keys: s.keys.append(key)
        s.V.append(Q[ok]); s.T.append(t[ok]); s.I.append(np.full(ok.sum(), s.keys.index(key)))

    # members on a wall; x and z may be arrays
    def pane(s, key, w, x0, x1, b0, b1, t0, t1, d0, d1=None, tone=None): d1 = d0 if d1 is None else d1; s.add(key, w.at(x0, b0, d0), w.at(x1, b1, d0), w.at(x1, t1, d1), w.at(x0, t0, d1), tone)
    def post(s, key, w, x, z0, z1, wide, d0, d1, tone=None):
        a, b = np.asarray(x, float) - wide / 2, np.asarray(x, float) + wide / 2; q = lambda x, z, d: w.at(x, z, d)
        s.add(key, q(a, z0, d1), q(b, z0, d1), q(b, z1, d1), q(a, z1, d1), tone); s.add(key, q(a, z0, d0), q(a, z0, d1), q(a, z1, d1), q(a, z1, d0), tone); s.add(key, q(b, z0, d1), q(b, z0, d0), q(b, z1, d0), q(b, z1, d1), tone)
    def rail(s, key, w, x0, x1, z0, z1, d0, d1, tone=None, za=None, zb=None):
        """horizontal member between heights z0..z1 (za, zb: other heights at its far end, for slanted edges)"""
        za = z0 if za is None else za; zb = z1 if zb is None else zb; q = w.at
        s.add(key, q(x0, z0, d1), q(x1, za, d1), q(x1, zb, d1), q(x0, z1, d1), tone); s.add(key, q(x0, z1, d1), q(x1, zb, d1), q(x1, zb, d0), q(x0, z1, d0), tone); s.add(key, q(x0, z0, d0), q(x1, za, d0), q(x1, za, d1), q(x0, z0, d1), tone)
    def beam(s, key, a, b, w, h=None, tone=None):
        a, b = [np.atleast_2d(np.asarray(v, float)) for v in (a, b)]; a, b = np.broadcast_arrays(a, b); u = b - a; u = u / np.maximum(np.linalg.norm(u, axis=1), 1e-9)[:, None]
        up = np.where(np.abs(u[:, 2:]) < .99, [[0., 0, 1]], [[1., 0, 0]]); n = np.cross(u, up); n /= np.linalg.norm(n, axis=1)[:, None]; v = np.cross(n, u) * (h or w) / 2; n = n * w / 2
        c = [-n - v, n - v, n + v, -n + v]
        for i in range(4): j = (i + 1) % 4; s.add(key, a + c[i], b + c[i], b + c[j], a + c[j], tone)
        s.add(key, b + c[0], b + c[1], b + c[2], b + c[3], tone); s.add(key, a + c[3], a + c[2], a + c[1], a + c[0], tone)
    def box(s, key, x, y, z0, z1, lx, ly, yaw=0., tone=None):
        c, q = math.cos(yaw), math.sin(yaw); s.beam(key, (x - c * lx / 2, y - q * lx / 2, (z0 + z1) / 2), (x + c * lx / 2, y + q * lx / 2, (z0 + z1) / 2), ly, z1 - z0, tone)
    def drum(s, key, x, y, r, z0, z1, n=40, top=None, r1=None, tone=None):
        t = np.linspace(0, 2 * np.pi, n + 1); r1 = r if r1 is None else r1; P = lambda r, z: np.c_[x + r * np.cos(t), y + r * np.sin(t), np.full(n + 1, z)]; a, b = P(r, z0), P(r1, z1)
        s.add(key, a[:-1], a[1:], b[1:], b[:-1], tone); c = np.array([[x, y, z1]]); s.add(top or key, b[:-1], b[1:], c, c, tone)
    def cap(s, key, poly, z, tone=None):
        z = np.broadcast_to(np.asarray(z, float), (len(poly),)); P = [Vector((*p[:2], h)) for p, h in zip(poly, z)]
        for t in tessellate_polygon([[Vector((p.x, p.y, 0)) for p in P]]):
            a, b, c = [np.array(P[i]) for i in t]
            if np.cross(b - a, c - a)[2] < 0: b, c = c, b
            s.add(key, a, b, c, c, tone)
    def parapet(s, key, poly, z0, z1, thick=.45):
        P = np.array(poly, float); w = Wall(np.vstack([P, P[:1]])); x0, x1 = w.S[:-1], w.S[1:]
        s.rail(key, w, x0, x1, z0, z1, -thick, .02); s.pane(key, w, x1, x0, z0, z0, z1, z1, -thick)

    def curtain(s, w, z0, z1, storey, bay, glass, top=None, mull=("steel", .07, .28), strong=0, heavy=None, sill=.75, ledge=("steel", .16, .30), big=0, span="joint", lit=.34, blind=.22, vary=.10, back=.75, panel=None):
        """One wall of a tower. top(x): slanted upper edge. strong/big: every n-th mullion/storey gets the `heavy` member. panel(i, j): cells that are opaque panels."""
        r = s.rng; n = max(1, round(w.w / bay)); X = np.linspace(0, w.w, n + 1); m = max(1, round((z1 - z0) / storey)); Z = np.linspace(z0, z1, m + 1); st = Z[1] - Z[0]
        T = np.full(n + 1, z1) if top is None else np.broadcast_to(top(X), (n + 1,)).astype(float); group = r.integers(0, 4)
        i, j = [v.ravel() for v in np.meshgrid(np.arange(n), np.arange(m))]; b = Z[j]; t0, t1 = np.minimum(Z[j + 1], T[i]), np.minimum(Z[j + 1], T[i + 1]); ok = np.minimum(t0, t1) > b + .35; i, j, b, t0, t1 = [v[ok] for v in (i, j, b, t0, t1)]; k = len(i); x0, x1 = X[i], X[i + 1]
        g = (i + group) // max(3, round(6 / bay)); room = r.random((g.max() + 1, m)); hue = r.random((g.max() + 1, m)); on = (room[g, j] < lit * (.35 + 1.3 * r.random(m)[j])); warm = hue[g, j][:, None]
        dayc = np.array([[.075, .085, .085]]) * (.45 + 1.5 * r.random((g.max() + 1, m))[g, j])[:, None] * r.uniform(.8, 1.2, (k, 1)); nightc = np.array([[1., .66, .36]]) * (1 - warm) + np.array([[1., .86, .68]]) * warm
        s.pane("room", w, x0, x1, b, b, t0, t1, -back, tone=np.c_[np.where(on[:, None], dayc * .5 + nightc * .16, dayc), on * r.uniform(.35, 1., k)])
        if not s.lite: s.add("slab", w.at(x0, b + .02, .0), w.at(x1, b + .02, .0), w.at(x1, b + .02, -back), w.at(x0, b + .02, -back)); s.add("slab", w.at(x0, t0 - .3, -back), w.at(x1, t1 - .3, -back), w.at(x1, t1 - .3, .0), w.at(x0, t0 - .3, .0))
        q = r.random(k) < (0 if s.lite else .10); s.pane("lamp", w, x0[q] + .15, x1[q] - .15, *[v[q] - .42 for v in (t0, t1)], *[v[q] - .34 for v in (t0, t1)], -.35)
        if sill: s.pane(span, w, x0, x1, b, b, np.minimum(b + sill, t0), np.minimum(b + sill, t1), .03)
        q = (hue[g, j] < blind * 1.6) & (r.random(k) < .8); drop = r.choice([.25, .4, .6, .95], hue.shape)[g, j] * (st - sill); c = r.uniform(.16, .36, (k, 1)) * np.array([[1, .98, .92]]); s.pane("room", w, x0[q] + .05, x1[q] - .05, *[np.maximum(v[q] - drop[q], b[q] + sill) for v in (t0, t1)], t0[q] - .05, t1[q] - .05, -.12, tone=np.c_[c, r.uniform(0, .05, k)][q])
        f = np.zeros(k, bool) if panel is None else panel(i, j); tn = np.clip(1 + r.normal(0, vary, (k, 1)) + .10 * r.normal(0, 1, m)[j][:, None] * (vary > .05), .6, 1.5) * np.ones((1, 4)); a = r.normal(0, .012, k)
        s.pane("g:" + glass, w, x0[~f], x1[~f], b[~f], b[~f], t0[~f], t1[~f], .12, .12 + a[~f], tone=tn[~f]); s.n += k
        if f.any(): s.pane(getattr(s, "panel_key", "ice"), w, x0[f] + .02, x1[f] - .02, b[f], b[f], t0[f], t1[f], .21, tone=tn[f])
        ii = np.arange(n + 1); h = ii % strong == 0 if strong else np.zeros(n + 1, bool); TT = np.minimum(T, z1)
        if getattr(s, "bulk", False) and top is None:                         # straight generated walls: one post per axis, one ledge per floor
            for sel, spec in ((~h, mull), (h, heavy)):
                if spec and sel.any(): s.post(spec[0], w, X[sel], z0, np.full(int(sel.sum()), z1), spec[1], .0, spec[2])
            if ledge: [s.rail(ledge[0], w, X[:1], X[-1:], z_ - ledge[1] / 2, z_ + ledge[1] / 2, .0, ledge[2]) for z_ in Z]
            return
        for z_ in range(m):                                                   # mullions follow curved walls storey by storey
            hi = np.minimum(Z[z_ + 1], TT); o = hi > Z[z_] + .1
            for sel, spec in ((o & ~h, mull), (o & h, heavy)):
                if spec and sel.any(): s.post(spec[0], w, X[sel], Z[z_], hi[sel], spec[1], .0, spec[2])
        for z_ in range(m + 1):
            spec = heavy if big and z_ % big == 0 else ledge
            if not spec: continue
            o = np.minimum(TT[:-1], TT[1:]) > Z[z_] + .1 if z_ < m else np.minimum(TT[:-1], TT[1:]) > z1 - .05
            if o.any(): s.rail(spec[0], w, X[:-1][o], X[1:][o], Z[z_] - spec[1] / 2, Z[z_] + spec[1] / 2, .0, spec[2])
        if top is not None:
            s.rail("alu", w, X[:-1], X[1:], TT[:-1] - .2, TT[:-1] + .15, -.4, .34, za=TT[1:] - .2, zb=TT[1:] + .15)

    def louvres(s, w, z0, z1, key="graph", step=.6, deep=.35, bands=0, back=.0):
        n = round(w.w / step); s.rail("joint", w, w.S[:-1], w.S[1:], z0, z1, -.4, back); s.post(key, w, np.linspace(0, w.w, n + 1), z0, z1, step * .42, back, back + deep)
        for z in np.linspace(z0, z1, bands + 2): s.rail(key, w, w.S[:-1], w.S[1:], z - .15, z + .15, back, back + deep + .06)
    def blank(s, key, w, z0, z1, joint=3.6, d=.2, bay=0, tone=None):
        s.rail(key, w, w.S[:-1], w.S[1:], z0, z1, -.5, d, tone); z = np.arange(z0 + joint, z1 - .5, joint)
        for a, b in zip(w.S[:-1], w.S[1:]): s.pane("joint", w, np.full(len(z), a), np.full(len(z), b), z, z, z + .05, z + .05, d + .012)
        if bay: x = np.arange(bay, w.w - .3, bay); s.pane("joint", w, x, x + .05, z0, z0, z1, z1, d + .012)
    def edge(s, key, w, x, z0, z1, wide, step=8.):
        z = np.linspace(z0, z1, max(2, int((z1 - z0) / step) + 1)); s.beam(key, w.at(x, z[:-1], .12), w.at(x, z[1:], .12), wide)
    def roof(s, name, poly, z, deck="deck", key="plant"):
        """deck, measured plant boxes with grilles and fans, a few pipes"""
        s.cap(deck, poly, z)
        E_ = np.array(poly, float)[:, :2]; T_ = np.roll(E_, -1, 0) - E_
        for x, y, a, b, lx, ly, yaw in ROOFS[name]:
            c, q = math.cos(yaw), math.sin(yaw); K = np.array([(x + c * i * lx / 2 - q * j * ly / 2, y + q * i * lx / 2 + c * j * ly / 2) for i in (-1, 1) for j in (-1, 1)]); odd = lambda p: (np.sum(((E_[:, 1] > p[1]) != (np.roll(E_, -1, 0)[:, 1] > p[1])) & (p[0] < T_[:, 0] * (p[1] - E_[:, 1]) / np.where(T_[:, 1] == 0, 1e-9, T_[:, 1]) + E_[:, 0])) % 2) == 1
            if not all(odd(p) for p in K): continue                           # nothing may hang over the edge
            b = max(b, a + .5); s.box(key, x, y, a, b, lx, ly, yaw, tone=[*[s.rng.uniform(.75, 1.2)] * 3, 1]); c, q = math.cos(yaw), math.sin(yaw)
            for i in np.arange(-lx / 2 + .7, lx / 2 - .4, 1.4) if lx * ly > 12 else []:
                s.box("graph", x + c * i, y + q * i, b, b + .22, .9, max(ly - .8, .5), yaw)
    def lattice(s, key, x, y, z0, z1, w0, w1, step=3., tube=.16, sides=4, stripes=False):
        n = max(2, round((z1 - z0) / step)); z = np.linspace(z0, z1, n + 1); w = np.linspace(w0, w1, n + 1)
        for i in range(sides):
            f = lambda i: np.c_[x + w * math.cos(2 * math.pi * (i + .5) / sides), y + w * math.sin(2 * math.pi * (i + .5) / sides), z]; A, B = f(i), f(i + 1)
            for k in range(n): kk = ("red" if (k * 6 // n) % 2 == 0 else "white") if stripes else key; s.beam(kk, A[k], A[k + 1], tube); s.beam(kk, A[k + 1], B[k + 1], tube * .6); s.beam(kk, A[k] if k % 2 else B[k], B[k + 1] if k % 2 else A[k + 1], tube * .6)
    def sign(s, text, w, x, z, height, d=.5, colour=(.9, .92, .95), bold=True, serif=False):
        a, b = w.at(x - .5, z, d), w.at(x + .5, z, d); s.signs.append((text, w.at(x, z, d), b - a, height, colour, "timesbd" if serif else "arialbd" if bold else "arial"))

    def finish(s):
        V = np.concatenate(s.V).reshape(-1, 3); n = len(V) // 4; me = bpy.data.meshes.new("LM | " + s.name); me.vertices.add(4 * n); me.vertices.foreach_set("co", V.astype(np.float32).ravel()); me.loops.add(4 * n); me.loops.foreach_set("vertex_index", np.arange(4 * n, dtype=np.int32))
        me.polygons.add(n); me.polygons.foreach_set("loop_start", np.arange(0, 4 * n, 4, dtype=np.int32)); me.polygons.foreach_set("loop_total", np.full(n, 4, np.int32))
        for k in s.keys: me.materials.append(mat(k))
        me.polygons.foreach_set("material_index", np.concatenate(s.I).astype(np.int32)); a = me.attributes.new("tone", "FLOAT_COLOR", "FACE"); a.data.foreach_set("color", np.concatenate(s.T).astype(np.float32).ravel()); me.update(calc_edges=True)
        ob = bpy.data.objects.new("LM | " + s.name, me); bpy.context.scene.collection.objects.link(ob); ob["evidence"] = "2025 LiDAR outline and heights, 2022 obliques for facade type"; ob["inferred"] = "bay phase, room depth, blinds, lights, small plant"
        for i, (text, p, u, h, col, font) in enumerate(s.signs):
            c = bpy.data.curves.new("LM | sign", "FONT"); c.body = text; c.align_x = c.align_y = "CENTER"; c.extrude = .08; c.size = h * 1.4; c.font = bpy.data.fonts.load(f"C:/Windows/Fonts/{font}.ttf", check_existing=True); q = bpy.data.objects.new("tmp", c); bpy.context.scene.collection.objects.link(q)
            bpy.context.view_layer.update(); m2 = bpy.data.meshes.new_from_object(q.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(q); m2.materials.clear(); m2.materials.append(mat("sign")); a = m2.attributes.new("tone", "FLOAT_COLOR", "FACE"); a.data.foreach_set("color", np.tile([*col, 1], len(m2.polygons)))
            o = bpy.data.objects.new(f"LM | {s.name} sign {i}", m2); bpy.context.scene.collection.objects.link(o); u = Vector((u[0], u[1], 0)).normalized(); up = Vector((0, 0, 1)); M = Matrix((u, up, u.cross(up))).transposed().to_4x4(); M.translation = Vector(p); o.matrix_world = M
        print("LM", s.name, "faces", n, "panes", s.n, flush=True); return ob


def v3(f, z): return np.c_[f(z), z]
def edges(P): return [Wall([P[i], P[(i + 1) % len(P)]]) for i in range(len(P))]
def curve(P, n=6):
    """Smooth open line through the points (Catmull-Rom)."""
    P = np.array(P, float); Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); o = []
    for i in range(1, len(Q) - 2):
        t = np.linspace(0, 1, n, endpoint=False)[:, None]; a, b, c, d = Q[i - 1:i + 3]; o.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.vstack(o + [P[-1:]])


def varso():
    s = Tower("Varso Tower", 1); g0 = -.3
    A = [(120, -453), (123.3, -461.5), (127.2, -464), (127, -470.7), (152.8, -491.8), (188.8, -475.6), (186.6, -467), (182, -462.6), (182.6, -458.4), (157.4, -439)]
    B = [(124.3, -460), (127.2, -464), (127, -470.7), (152.8, -491.8), (188.8, -475.6), (186.6, -467), (182, -462.6), (182.8, -459), (156.5, -447.5)]
    C = [(127.2, -466.6), (127, -470.7), (152.8, -491.8), (188.8, -475.6), (186.6, -467), (157.8, -477), (152.3, -476.5)]
    sty = dict(storey=4.05, bay=1.5, mull=("graph", .06, .2), ledge=("graph", .10, .2), sill=.5, strong=4, big=4)
    for P, z0, z1 in ((A, g0, 178), (B, 178, 208), (C, 208, 232)):
        for i, w in enumerate(edges(P)):
            south = P[i] in ((127, -470.7), (152.8, -491.8)); hv = ("alu", .26, .5) if south else ("steel", .22, .42); gl = "teal" if south else "smoke"
            if P is C:
                if south: s.louvres(w, z0, z1, "steel", 1.5, .5, 5)
                else: s.blank("steel", w, z0, z1 - .5, 4, .1, 3)
            elif south and z0 > 170: s.curtain(w, z0, 192, glass=gl, heavy=hv, **sty); s.louvres(w, 192, z1, "steel", 1.5, .5, 3)
            else: s.curtain(w, z0, z1, glass=gl, heavy=hv, **sty)
            s.edge("steel", w, 0, z0, z1, .5)
    s.cap("deck", A, 178); s.parapet("steel", A, 178, 179.4); s.roof("varso", B, 206, "darkdeck"); s.cap("deck", C, 231.4); s.parapet("alu", C, 231.4, 232.6)
    rng = np.random.default_rng(4)
    for x, y in ((142, -458), (150, -456), (160, -457), (168, -461), (156, -463), (147, -463)): s.drum("green", x + rng.uniform(-1, 1), y, 1.6, 206, 208.4 + rng.uniform(0, 1.5), 9, r1=.6)
    # the ladder on the southern edge that turns into the mast
    x, y = 152.6, -492.6; z = np.arange(6, 231, 2.); a, b = np.array([-1.3, .9]), np.array([1.35, .75])
    for d in (a, b): s.beam("alu", (x + d[0], y + d[1], 4), (x + d[0], y + d[1], 236), .3)
    s.beam("alu", np.c_[np.full(len(z), x + a[0]), np.full(len(z), y + a[1]), z], np.c_[np.full(len(z), x + b[0]), np.full(len(z), y + b[1]), z], .18); s.beam("led", (x, y + .1, 6), (x, y + .1, 230), .12)
    s.lattice("alu", 152.7, -487, 231, 276, 1.7, 1.1, 2.6, .24); s.drum("alu", 152.7, -487, .85, 276, 296, 12, r1=.5); s.drum("white", 152.7, -487, .38, 296, 310, 10, r1=.12); s.drum("beacon", 152.7, -487, .5, 309.6, 310.4, 8); s.drum("alu", 152.7, -487, 2.1, 275.4, 276, 16)
    return s


def unit():
    s = Tower("Warsaw Unit", 2); g0 = -2.6
    P = [(-855.5, -369.5), (-795.6, -347.6), (-798.3, -341), (-795.9, -339.7), (-803.7, -319.4), (-838.7, -332.3), (-840, -336.8), (-854.2, -342), (-858.4, -349.4), (-856.2, -357), (-858.8, -361.5)]
    C = [(-856.4, -360.4), (-843, -358.4), (-797.4, -339.6), (-800.6, -327.8), (-856.8, -348.2), (-858.4, -352)]
    sty = dict(storey=3.9, bay=1.5, mull=("graph", .05, .16), sill=1.15, lit=.36)
    for i, w in enumerate(edges(P)):
        main = i in (0, 4); s.curtain(w, g0, 174, glass="forest" if main else "smoke", ledge=("alu", .20, .75) if main else ("graph", .16, .28), span="steel" if main else "joint", **sty); s.edge("graph", w, 0, g0, 175, .45)
    s.roof("unit_s", P, 173.2, "darkdeck"); s.parapet("graph", P, 173.2, 174.6)
    for i, w in enumerate(edges(C)): s.blank("graph", w, 173, 198, 3.9, .15, 3); s.rail("steel", w, 0, w.w, 185.6, 186, .1, .4)
    s.cap("deck", C, 197); s.box("graph", -831, -333.2, 174, 184, 43, 5.5, .366); w = edges(C)
    s.sign("warta", w[3], w[3].w * .24, 193.5, 4.2); s.sign("warta", w[1], w[1].w * .72, 193.5, 4.2)
    E = [(-796.5, -337.8), (-783.7, -334), (-786.2, -327.4), (-799, -331.4)]
    for w in edges(E): s.curtain(w, g0, 172, glass="smoke", ledge=("graph", .2, .3), **sty)
    s.cap("darkdeck", E, 171.6); s.parapet("graph", E, 171.6, 172.6); return s


def zlota():
    """Flat west wall, south wall of two planes creased at 88 m, a tapering facet on the south-east corner, and the sail: a thin curved
    sheet with a straight slanted top that wraps the north corner, with the square block standing behind it. Offsets measured on wall returns."""
    s = Tower("Zlota 44", 3); s.panel_key = "zpale"; g0 = .3; ES, EN, NW, SW = [np.array(p) for p in ((309.3, -219.5), (300.3, -177), (264.8, -189), (278.8, -226.5))]
    unit_ = lambda v: v / np.hypot(*v); out = lambda a, b: unit_(np.array([(b - a)[1], -(b - a)[0]])); ns, ne, nn = out(SW, ES), out(ES, EN), out(EN, NW); wd = unit_(SW - NW)
    def smooth(z, v, k=4): f = np.polyfit(z, v, k); return lambda h: np.polyval(f, h)
    v = lambda a: np.asarray(a)[..., None]
    south = lambda z, u: np.interp(z, [0, 16, 88, 182], [1.2, .7, -4.3, 1.]) - 2.2 * (u - .25)
    corner = smooth([0, 16, 32, 48, 64, 80, 96, 112, 128, 144, 160, 176], [3., .2, -3., -6, -8.7, -10.2, -10.8, -11, -10.4, -9., -7., -4.6])
    left = smooth([0, 16, 32, 40, 56, 72, 88, 104, 120, 136, 152, 168, 180], [8., 5., 1.9, .6, -2.9, -5.7, -7.6, -9., -9.7, -9.2, -7.6, -5.6, -4.])
    right = smooth([0, 16, 32, 48, 64, 80, 96, 112, 128, 144, 156], [14., 11., 7.6, 3.7, .5, -1.7, -3.2, -4.2, -3.8, -2.1, -.6])
    wrap = lambda z: np.interp(z, [0, 40, 64, 146], [-2.4, -2.3, -2.0, .3]); u1 = lambda z: .33 * np.clip((177. - z) / 149, 0, 1.15)
    A = lambda z: SW + wd * v(south(z, 0.)); B = lambda z: ES + ns * v(south(z, .85)) + ne * v(corner(z)); C = lambda z: ES + ns * v(south(z, .85) * (1 - u1(z) * 3)) + (EN - ES) * v(u1(z)) + ne * v(left(z))
    D = lambda z: EN + ne * v(right(z)) + nn * v(wrap(z)); E = lambda z: EN + (NW - EN) * .62 + nn * v(wrap(z) * .8 - .3); F = lambda z: NW - nn * 1.2 + 0 * v(z)
    Db = lambda z: EN - ne * 5.5 - nn * 2.8 + 0 * v(z); Eb = lambda z: EN + (NW - EN) * .62 - nn * 1.9 + 0 * v(z)
    def runs(seed, share):                                                   # pale panels: one bay wide, 2 to 13 storeys tall
        r = np.random.default_rng(seed); M = np.zeros((70, 70), bool)
        for i in range(70):
            j = -r.integers(0, 8); f = r.random() < share
            while j < 70: l = r.integers(2, 14) if f else r.integers(3, 16); M[i, max(j, 0):max(j + l, 0)] = f; f = not f; j += l
        return lambda i, j: M[i, j]
    def bands(w, z1, top, seed):                                             # sail: one unbroken pale band per storey over dark glass, stepped up or down by half a metre for a few panes (obliques, 7 cm)
        s.curtain(w, g0, z1, top=top, **band); r = np.random.default_rng(seed); n = max(1, round(w.w / 1.45)); X = np.linspace(0, w.w, n + 1); m = round((z1 - g0) / 3.45); h = (z1 - g0) / m; T = np.minimum(top(X), z1) - .15
        for j in range(m):
            i = 0; o = 0.
            while i < n:
                k = min(n, i + int(r.integers(2, 7))); o = float(r.choice([v for v in (-.45, 0., .45) if v != o], p=None)) if r.random() < .55 else o; q = np.arange(i, k); lo = g0 + j * h + .75 + o; hi = lo + 1.70 + (.45 if r.random() < .2 else 0.); a, b = np.minimum(hi, T[q]), np.minimum(hi, T[q + 1]); q, a, b = [v[np.minimum(a, b) > lo + .15] for v in (q, a, b)]; i = k
                if len(q): l = np.full(len(q), lo); s.pane("zpale", w, X[q] + .03, X[q + 1] - .03, l, l, a, b, .20, tone=np.c_[np.ones((len(q), 3)) * r.uniform(.88, 1.10, (len(q), 1)), np.ones(len(q))])
    body = dict(storey=3.45, bay=1.42, glass="zglass", mull=("steel", .05, .18), ledge=("steel", .05, .18), sill=.3, lit=.3, blind=.25, vary=.12)
    band = dict(storey=3.45, bay=1.45, glass="zglass", mull=("steel", .05, .24), ledge=("steel", .06, .24), sill=0, lit=.15, blind=.05, vary=.14); H = 181.8
    west, front, facet, sail, turn = Bent(F, A, 40), Bent(A, B, 24), Bent(B, C, 9), Bent(C, D, 37), Bent(D, E, 23)
    s.curtain(west, g0, H, panel=runs(1, .45), **body); s.curtain(front, g0, H, panel=runs(2, .45), **body); s.curtain(facet, g0, 177, panel=runs(3, .5), **body); s.curtain(Bent(Eb, F, 14), g0, H, panel=runs(4, .45), **body)
    t1 = lambda x: 177. - 24. * np.asarray(x) / 37; t2 = lambda x: 153. - 8. * np.asarray(x) / 23
    bands(sail, 177.4, t1, 5); bands(turn, 153.5, t2, 6)
    back, side = Bent(B, Db, 37), Bent(Db, Eb, 23); s.curtain(back, 150, H, panel=runs(7, .45), **body); s.curtain(side, 139, H, panel=runs(8, .45), **body)
    for w, b, t in ((sail, back, t1), (turn, side, t2)):                       # closed top of the sheet
        x = np.linspace(0, w.w, 12); s.add("ice", w.at(x[:-1], t(x[:-1]), .3), w.at(x[1:], t(x[1:]), .3), b.at(x[1:], t(x[1:]) + .6), b.at(x[:-1], t(x[:-1]) + .6))
    z = np.linspace(g0, 145.2, 40); s.add("alu", v3(E, z[:-1]), v3(Eb, z[:-1]), v3(Eb, z[1:]), v3(E, z[1:]))
    for w, x, h in ((front, 0, H), (front, 24, H), (sail, 0, 177), (sail, 37, 153), (west, 0, H), (turn, 23, 145)): s.edge("alu", w, x, g0, h, .28, 3.)
    P = [c(np.array(181.)) for c in (A, B, Db, F)]; s.roof("zlota", P, 180.4); s.parapet("ice", P, 180.4, 183.4); return s


def inter():
    s = Tower("InterContinental", 4); g0 = .4; SW, SE, NE, NW = (292.8, -87.3), (325.2, -74.8), (314.3, -44.2), (281.8, -55.5); K = [(319.7, -72.2), (307.5, -59.4), (302.1, -48.4)]; e = (324.0, -71.3)
    tile = dict(storey=3.35, bay=1.75, glass="interglass", mull=("seafoam", .62, .34), ledge=("seafoam", 1.30, .34), sill=.65, span="seafoam", lit=.08, blind=.08, back=.6)
    band = dict(storey=3.35, bay=1.6, glass="interglass", mull=("seafoam", .08, .2), ledge=("seafoam", .9, .42), sill=.5, span="seafoam", lit=.08, blind=.08)
    full = [SW, SE, NE, NW]; low = [SW, SE, e, *K, NW]
    for P, z0, z1 in ((full, g0, 24), (low, 24, 66), (full, 66, 143)):
        for i, w in enumerate(edges(P)):
            if P is low and i in (2, 3, 4): s.blank("seafoam", w, z0, z1, 3.35, .1, 1.8)
            elif P is low and i in (1,): s.blank("seafoam", w, z0, z1, 3.35, .2)
            else: s.curtain(w, z0, z1, **(band if P[i] == NW else tile))
    s.cap("seafoam", [e, NE, K[2], K[1], K[0]], 24); s.cap("seafoam", [e, NE, K[2], K[1], K[0]], 65.9); s.box("seafoam", 313.0, -46.3, 20, 66, 4.6, 4.6, .34)     # the corner leg under the overhang
    for i, w in enumerate(edges(full)):
        s.curtain(w, 143, 149.5, storey=6.5, bay=1.75, glass="interglass", mull=("seafoam", .16, .5), ledge=("seafoam", .5, .5), sill=0, lit=.8); s.blank("seafoam", w, 149.5, 153.8, 2.2, .35, 1.75); s.edge("seafoam", w, 0, g0 if i != 2 else 66, 153.8, 1.3)
        s.sign("INTERCONTINENTAL", w, w.w * .5, 151.7, 1.7, .55, (.12, .25, .42), serif=True)
    s.roof("inter", full, 152.4); s.parapet("seafoam", full, 152.4, 154.); s.beam("white", (311, -64, 156.5), (321.5, -75, 156.5), .8, 8)
    return s


def marriott():
    s = Tower("Marriott", 5); g0 = .4; P = [(466.2, -608), (500, -595.8), (487.0, -560), (452.6, -572.8)]
    for i, w in enumerate(edges(P)):
        for z0, z1 in ((g0, 65), (70, 133.5)): s.curtain(w, z0, z1, 3.35, 1.45, "forest", mull=("graph", .10, .24), ledge=("graph", .14, .24), sill=.6, lit=.34, blind=.3, vary=.09, back=.7)
        s.curtain(w, 65, 70, 5, 1.45, "forest", mull=("graph", .1, .24), ledge=("graph", .2, .24), sill=0, lit=0, blind=0); s.blank("graph", w, 133.5, 141.2, 2.6, .28, 2.9)
        s.sign("Marriott", w, w.w * .5, 137.4, 4.2, .55, serif=True); s.sign("SAMSUNG", w, w.w * .5, 67.5, 3.2, .6)
        x, y = P[i]; s.drum("alu", x + (476.4 - x) * .012, y + (-584 - y) * .012, 1.25, g0, 142, 14)
    s.roof("marriott", P, 140); s.parapet("graph", P, 140, 141.2); s.lattice("red", 470.3, -592.3, 140, 166, 1.9, .7, 2.2, .2, stripes=True); s.drum("white", 470.3, -592.3, .2, 166, 170, 8); s.drum("beacon", 470.3, -592.3, .4, 170, 170.7, 8)
    for a in range(5): s.drum("white", 470.3 + 1.8 * math.cos(a * 1.3), -592.3 + 1.8 * math.sin(a * 1.3), .9, 146 + a * 2.2, 146.4 + a * 2.2, 12)
    return s


def lim():
    s = Tower("Chalubinskiego 8", 6); g0 = 1.1; c = np.array([428.8, -747.]); u = np.array([.937, .350]); v = np.array([-.350, .937]); a, b = 18.6, 16.
    P = [tuple(c + u * x + v * y) for x, y in ((-b, -a), (b, -a), (b, -b), (a, -b), (a, b), (b, b), (b, a), (-b, a), (-b, b), (-a, b), (-a, -b), (-b, -b))]
    for i, w in enumerate(edges(P)):
        if w.w > 10:
            s.curtain(w, g0 + 8, 131.5, 3.3, 1.35, "umber", mull=("graph", .06, .16), strong=2, heavy=("bronze", .42, .85), ledge=("graph", .3, .22), sill=.9, lit=.36); s.curtain(w, g0, g0 + 8, 8, 2.7, "smoke", sill=0, mull=("bronze", .4, .85), lit=.9)
            s.blank("graph", w, 131.5, 138.6, 7.2, .5); s.sign("LG", w, w.w * .5, 135, 4.4, .75)
        else: s.blank("bronze", w, g0, 138.6, 3.3, .1)
    s.roof("lim", P, 137.4, "darkdeck", "white"); s.parapet("bronze", P, 137.4, 138.9); s.lattice("alu", 427.6, -746.6, 141, 160, 1.6, .4, 2., .18, stripes=True); s.drum("beacon", 427.6, -746.6, .35, 160, 160.6, 8); return s


def atlas():
    s = Tower("Atlas Tower", 7); g0 = -1.3; t = np.radians(np.linspace(26, 208, 22)); arc = np.c_[-445.2 + 15.0 * np.cos(t), -920.3 + 15.0 * np.sin(t)]
    P = [(-457.4, -931.7), (-453.7, -933), (-455.3, -937.5), (-446.3, -962.2), (-431.8, -962.2), (-422.8, -958.8), (-419.6, -953.2), (-415, -951.4), (-416.8, -944), (-410.2, -941.2), (-412.8, -923), (-421.8, -917)]
    glass = dict(storey=3.5, bay=1.3, glass="umber", mull=("graph", .07, .18), ledge=("graph", .16, .2), sill=.8, lit=.34)
    for i, w in enumerate(edges(P)[:-1]):
        if w.w < 7.5: s.blank("white", w, g0, 104, 3.5, .5); continue
        p = 2.3 if w.w > 12 else 1.7; A, B = P[i], P[i + 1]; q = lambda x: tuple(np.array(A) + (np.array(B) - np.array(A)) * x / w.w)
        n = 2 if w.w > 20 else 1; cut = np.linspace(p, w.w - p, n + 1); s.blank("white", Wall([A, q(p)]), g0, 104, 3.5, .7); s.blank("white", Wall([q(w.w - p), B]), g0, 104, 3.5, .7)
        for x0, x1 in zip(cut[:-1], cut[1:]): s.curtain(Wall([q(x0 + (.8 if x0 > p else 0)), q(x1 - (.8 if x1 < w.w - p - .1 else 0))]), g0, 101.5, **glass)
        for x in cut[1:-1]: s.blank("white", Wall([q(x - .8), q(x + .8)]), g0, 104, 3.5, .7)
        s.blank("white", Wall([q(p), q(w.w - p)]), 101.5, 104, 3, .55)
    w = Wall(np.vstack([[(-421.8, -917), (-429, -917.5)], arc[1:], [(-457.4, -931.7)]])); s.curtain(w, g0, 90, **glass)
    for z in (90, 94.4, 98.8): s.rail("white", w, w.S[:-1], w.S[1:], z, z + 2.2, -.5, .6); s.curtain(w, z + 2.2, z + 4.4, 2.2, 1.3, "umber", sill=0, lit=.6)
    s.rail("white", w, w.S[:-1], w.S[1:], 103.2, 104, -.5, .6)
    R = P[:-1] + [(-421.8, -917)] + [tuple(p) for p in arc[1:]]; s.cap("terrace", R, 102.5); keep = ROOFS["atlas"]; ROOFS["atlas"] = [b for b in keep if b[3] > 104.2 and math.hypot(b[0] + 436.5, b[1] + 931) > 9]; B = [(-433, -949.5), (-411.4, -941.4), (-416.2, -919.2), (-430, -921)]
    for w2 in edges(B): s.blank("white", w2, 102.5, 111, 3, .1, 2.4)
    s.roof("atlas", B, 111, "deck", "white"); s.drum("graph", -436.5, -931, 9., 102.5, 111, 40); s.drum("white", -436.5, -931, 10., 105.5, 106.6, 48); s.drum("white", -436.5, -931, 10.2, 110, 111.6, 48, r1=9.8); s.drum("white", -436.5, -931, 9.8, 111.6, 112.8, 48, r1=.5)
    for x, y in ((-444.5, -948), (-440, -950.5)):
        for a, b in zip(np.linspace(0, 1.45, 7)[:-1], np.linspace(0, 1.45, 7)[1:]): s.drum("verdigris", x, y, 2.6 * math.cos(a), 102.5 + 3.8 * math.sin(a), 102.5 + 3.8 * math.sin(b), 20, r1=2.6 * math.cos(b))
    w = edges(P)[8]; s.sign("ATLAS TOWER", edges(P)[2], 13, 99.6 + 3.2, 1.7, .95, (.08, .09, .1)); s.sign("ATLAS TOWER", edges(P)[9], 9, 102.8, 1.7, .95, (.08, .09, .1)); return s


def skyliner():
    s = Tower("Skyliner", 8); g0 = -2.5; W, SW_, SE_, N_ = (-1009.7, -407), (-985, -459.8), (-953.6, -451), (-980.2, -397.8); P = [W, SW_, SE_, N_]; rim = [178, 155, 146, 171]
    for i, w in enumerate(edges(P)):
        a, b = rim[i], rim[(i + 1) % 4]; top = (lambda a, b, l: lambda x: a + (b - a) * np.asarray(x) / l)(a, b, w.w)
        s.curtain(w, g0, 178.5, 4.02, 1.5, "smoke", top=top, mull=("graph", .06, .2), ledge=("steel", .20, .42), sill=1.0, span="steel", big=14, heavy=("graph", 1.6, .1), lit=.36, vary=.08)
        n = 14; x = np.linspace(0, w.w, n + 1); s.pane("graph", w, x[1:], x[:-1], 147, 147, top(x[1:]), top(x[:-1]), -.85); s.edge("graph", w, 0, g0, a, .5)     # inner lining of the crown screen
        s.beam("steel", w.at(x[1:-1], 148.5, -4.5), w.at(x[1:-1], np.maximum(top(x[1:-1]) - 1.5, 148.6), -1.), .25)
    s.roof("skyliner", [(-1006, -409), (-984, -456.5), (-957.5, -449), (-981.5, -401)], 148.2, "darkdeck"); s.sign("SKYLINER", edges(P)[0], 9, 169, 2.2, .7); return s


def skylight():
    s = Tower("Skylight", 9); g0 = -.4; S = curve([(367.6, -330.2), (380, -331.6), (393, -329.6), (408, -322.8), (423.4, -311.6)], 5); E = [(423.4, -311.6), (417.4, -288.8)]; N_ = curve([(417.4, -288.8), (400, -294), (384, -299.8), (367.6, -305.6)], 3); W_ = [(367.6, -305.6), (367.6, -330.2)]
    lean = lambda z, u: 1.2 * np.clip(1 - z / 60, 0, 1)
    tile = dict(storey=3.55, bay=1.65, glass="skylightglass", mull=("sage", .32, .30), ledge=("sage", 1.40, .30), sill=.7, span="sage", lit=.10, blind=.10, back=.6)
    for i, p in enumerate((S, E, N_, W_)):
        w = Wall(p, lean if i == 0 else None); s.curtain(w, g0, 92, **tile); s.blank("sage", w, 92, 96.5, 2.2, .3, 1.65); s.edge("sage", w, 0, g0, 96.5, .7)
    P = np.vstack([S[:-1], E[:1], N_[:-1], W_[:1]]); s.roof("skylight", P, 95.8); s.parapet("sage", P, 95.8, 97.2); c = P.mean(0); Q = c + (P - c) * .82
    s.louvres(Wall(np.vstack([Q, Q[:1]])), 95.8, 100.6, "steel", .7, .2, 2); s.drum("white", 415, -298, 3.2, 96, 103.5, 24); s.drum("white", 415, -298, 3.9, 102.6, 104, 24); return s


def spire():
    s = Tower("Warsaw Spire", 10); g0 = -4.1; zz = [0, 17, 32, 47, 62, 77, 92, 107, 122, 137, 152, 165, 182]; dd = [-2.2, -2.3, -3.1, -3.7, -4.2, -4.6, -4.7, -4.5, -4.1, -3.2, -1.7, 0, 1.8]; f = np.polyfit(zz, dd, 5); waist = lambda z, u: np.polyval(f, z)
    We = curve([(-947, -90.6), (-958, -94), (-969.2, -103), (-976, -115), (-978.8, -128), (-977.6, -141), (-973.8, -151)], 8); Ea = curve([(-959.6, -160.4), (-949.2, -157), (-938, -148.2), (-930, -136.5), (-926.2, -123), (-926.9, -109), (-931, -98)], 8)
    So = [(-972.4, -147.8), (-958.4, -152.2)]; No = [(-933.2, -102.4), (-947.6, -97.0)]; sty = dict(storey=3.75, bay=1.35, glass="teal", mull=("graph", .06, .20), sill=.6, lit=.36, vary=.12)
    ww, we = Wall(We, waist), Wall(Ea, waist); end = lambda w, x: (lambda z: w.at(x, z, -.9)[..., :2])
    for p, shell in ((We, 1), (So, 0), (Ea, 1), (No, 0)):
        w = Wall(p, waist) if shell else Bent(end(ww, ww.w - 2.2), end(we, 2.2), 15.) if p is So else Bent(end(we, we.w - 2.2), end(ww, 2.2), 15.); s.curtain(w, g0, 162, ledge=("graph", .10, .2), big=3 if shell else 0, heavy=("alu", .34, .85), **sty)
        if shell:                                                            # the two glass screens rise past the roof on bent ribs
            up = 178. if p is Ea else 172.; top = lambda x: 164 + (up - 164) * np.sin(np.pi * np.clip(np.asarray(x) / w.w, 0, 1)) ** .35; X = np.linspace(0, w.w, 45); T = top(X)
            for z0 in np.arange(162, up, 2.5):
                a, b = np.minimum(z0 + 2.45, T[:-1]), np.minimum(z0 + 2.45, T[1:]); o = np.minimum(a, b) > z0 + .3; s.pane("g:aqua", w, X[:-1][o], X[1:][o], z0, z0, a[o], b[o], .12); s.pane("g:aqua", w, X[1:][o], X[:-1][o], z0, z0, b[o], a[o], .05); s.rail("alu", w, X[:-1][o], X[1:][o], z0 - .1, z0 + .1, -.35, .3)
            s.beam("alu", w.at(X[::2], 160, -.5), w.at(X[::2], T[::2], -.3), .22); s.rail("alu", w, X[:-1], X[1:], T[:-1] - .2, T[:-1] + .15, -.4, .35, za=T[1:] - .2, zb=T[1:] + .15); s.beam("steel", w.at(X[2:-2:2], 162.3, -5.2), w.at(X[2:-2:2], T[2:-2:2] - 1.5, -.5), .16)
            s.edge("alu", w, 0, g0, 164, .4, 4.); s.edge("alu", w, w.w, g0, 164, .4, 4.); s.rail("led", w, X[:-1], X[1:], 163.2, 163.4, .3, .42)
    P = np.vstack([We, So, Ea, No]); s.cap("deck", P, 161.6); c = np.array([-953., -124.5]); ax = np.array([.22, .975]); bx = np.array([-.975, .22]); t = np.linspace(0, 2 * np.pi, 49); ell = lambda a, b: c + np.outer(np.cos(t), ax) * a + np.outer(np.sin(t), bx) * -b
    d = Wall(ell(24.5, 19.)[::1]); d = d if np.dot(d.N[0], d.P[0] - c) > 0 else Wall(ell(24.5, 19.)[::-1]); s.blank("white", d, 161.6, 174.8, 30, .1); X = np.arange(0, d.w, 1.5); s.pane("plant", d, X, X + .09, 161.6, 161.6, 174.8, 174.8, .13); s.rail("alu", d, d.S[:-1], d.S[1:], 168, 168.3, .1, .5); s.cap("deck", d.P[:-1], 174.8)
    e = Wall((c + (d.P - c) * .72)); s.blank("white", e, 174.8, 181, 30, .1); s.rail("white", e, e.S[:-1], e.S[1:], 180.4, 181.6, -.4, .3); s.roof("spire", e.P[:-1], 178.5, "darkdeck", "alu")
    for x, y in ((-951, -111), (-943.6, -115.6)): s.drum("alu", x, y, .85, 178, 198, 14, r1=.6); s.drum("white", x, y, .55, 198, 216, 12, r1=.12); s.drum("led", x, y, .9, 197.6, 198.2, 14); s.drum("beacon", x, y, .3, 215.8, 216.4, 8)
    w = Wall(Ea, waist); s.sign("SAMSUNG", w, 10, 157.6, 2.8, 1.); return s


exec(compile((ROOT / "scripts/city_landmarks_b.py").read_text(encoding="utf8"), "city_landmarks_b.py", "exec"))      # second batch and the Royal Castle

ALL = dict(varso=varso, unit=unit, zlota=zlota, inter=inter, marriott=marriott, lim=lim, atlas=atlas, skyliner=skyliner, skylight=skylight, spire=spire, novotel=novotel, spire_n=spire_n, spire_e=spire_e, generation=generation, hilton=hilton, towarowa=towarowa, wtt=wtt, bridge=bridge, castle=castle)
VIEW = dict(varso=20, unit=-15, zlota=62, inter=60, marriott=20, lim=20, atlas=-65, skyliner=-60, skylight=-25, spire=30, novotel=60, spire_n=25, spire_e=-50, generation=-35, hilton=-60, towarowa=-50, wtt=40, bridge=40, castle=-55)       # camera bearing, degrees east of south


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; look = opt("--look", "day"); sc["night"] = 0. if look == "day" else .85; names = opt("--only", ",".join(ALL)).split(","); obs = {}
    for n in names: obs[n] = ALL[n]().finish()
    if "--only" not in argv: bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / f"output/{TAG}.blend"), compress=True)
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; t = w.node_tree; g = t.nodes.new("ShaderNodeTexGradient"); c = t.nodes.new("ShaderNodeTexCoord"); r = t.nodes.new("ShaderNodeValToRGB"); m = t.nodes.new("ShaderNodeSeparateXYZ"); a = t.nodes.new("ShaderNodeMapRange")
    t.links.new(c.outputs["Generated"], m.inputs[0]); t.links.new(m.outputs[2], a.inputs[0]); a.inputs[1].default_value = -1; t.links.new(a.outputs[0], r.inputs[0]); t.links.new(r.outputs[0], t.nodes["Background"].inputs[0]); e = r.color_ramp.elements
    day = look == "day"; e[0].position = .40; e[0].color = (.22, .23, .20, 1); e[1].position = 1; e[1].color = (.10, .20, .42, 1); q = e.new(.505); q.color = (.62, .70, .78, 1) if day else (.55, .25, .16, 1); q = e.new(.49); q.color = (.22, .23, .22, 1); t.nodes["Background"].inputs[1].default_value = .75 if day else .10; g.location = (0, 0)
    l = bpy.data.lights.new("sun", "SUN"); l.energy = 4. if day else .1; l.angle = .01; l.color = (1, .92, .8); o = bpy.data.objects.new("sun", l); sc.collection.objects.link(o); o.rotation_euler = (math.radians(50), 0, math.radians(-22))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_end = 5000; sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 32; sc.eevee.use_raytracing = True
    sc.render.resolution_x, sc.render.resolution_y = 560, 960; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.view_settings.exposure = 0
    for n in names:
        for k in obs: obs[k].hide_render = k != n
        for x in sc.objects:
            if " sign " in x.name: x.hide_render = not x.name.startswith(obs[n].name)
        P = np.array([obs[n].matrix_world @ Vector(p) for p in obs[n].bound_box]); lo, hi = P.min(0), P.max(0); H = min(hi[2], 250); mid = (lo + hi) / 2; b = math.radians(float(opt("--turn", "0")) + VIEW[n]); D = 1.45 * H
        D = max(D, 1.1 * float(np.hypot(*(hi - lo)[:2]))); H = max(H, .55 * D)
        cam.location = (mid[0] + D * math.sin(b), mid[1] - D * math.cos(b), H * 1.12); aim = Vector((mid[0], mid[1], min(hi[2], 250) * .5)); cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler(); cam.data.angle = 2 * math.atan(.44)
        sc.render.filepath = str(ROOT / f"output/renders/{TAG}_{n}{'' if day else '_dusk'}.png"); bpy.ops.render.render(write_still=True)


main()
