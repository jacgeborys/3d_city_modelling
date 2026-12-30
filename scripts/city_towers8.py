"""Ninth batch (Blender, in memory; city_aerials.py --real2 after city_towers7): 32 buildings from one general facade and a table of styles.

build()  every site of data/work/city/towers8.json (city_towers8_data.py)
A facade is a sheet of glass set back behind a grid of piers and bands, so every window has real depth: curtain walls, window strips, stone grids and punched walls differ only in numbers.
Measured: outlines (OSM), height levels, roof equipment, curved and conical roofs (LiDAR 2025). Read from the obliques by eye: type, colours, storey and bay of each side.
Inferred: exact window counts, ornament, ground floors; the whole facade of Zelazna 54 (built after the photos); Sejm and University Library facades (no obliques there: general knowledge, roof colours of the Library from the 2025 orthophoto).
"""
import json, math
import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
from city_build import D
from city_street import Kit, simple
import city_towers5 as T5
import city_towers7      # noqa: F401  adds the shared glass colours
from city_towers4 import grow
from city_towers6 import tower
L, Wall = T5.L, T5.Wall
L["FIN"].update(wall8=((1., 1., 1.), .85, 0), metal8=((1., 1., 1.), .45, .35), vglass8=((1., 1., 1.), .10, .45))      # colour comes with every face
RNG = np.random.default_rng(8)


def S(wall, glass=(.045, .060, .066), floor=3.4, pitch=3., win=1.5, lo=.9, hi=2.6, deep=.22, fin=None, band=None, base=None, key="wall8", shift=0., accent=None, balcony=None, cornice=0., sill=None, top=0., vary=.35, courses=()):
    """wall, glass: colours; floor/pitch/win/lo/hi: storey, bay, window width, sill and head above the floor; fin: (colour, width, depth) in front of every pier; band: colour of the bands;
    base: (height, style) of the lowest part; shift: windows of odd storeys moved by this; accent: (colour, share) panels between windows; balcony: (colour, share); cornice: depth; sill: colour of a thin sill; top: blind strip under the roof; courses: heights of string courses"""
    return dict(locals())


DARK, SHOP = (.035, .047, .052), S((.10, .10, .10), floor=4.4, pitch=3.2, win=2.8, lo=.1, hi=3.7, deep=.3)
plain = lambda c, key="wall8": S(c, win=0, key=key)
CREAM = dict(floor=3.5, pitch=2.7, win=1.15, lo=.85, hi=2.75, cornice=.6, sill=(.62, .57, .48))
STYLE = dict(
    plater=S((.17, .165, .155), DARK, 3.6, 1.45, 1.2, .75, 2.95, .25, fin=((.075, .072, .07), .10, .22), band=(.27, .265, .25), key="metal8", base=(4.2, SHOP)), plater_low=S((.36, .135, .055), DARK, 3.6, 1.45, 1.2, 1.3, 2.9, .25, fin=((.12, .07, .05), .10, .2), key="metal8", base=(4.2, SHOP)),
    wisepoint=S((.170, .225, .235), (.045, .075, .085), 3.6, 2.8, 2.35, 1.0, 2.5, .14, key="metal8", base=(4.6, SHOP)), wisepoint_pale=S((.42, .43, .42), (.045, .07, .08), 3.6, 3.0, 1.9, .95, 2.75, .25, base=(4.6, SHOP)), wisepoint_top=S((.30, .31, .31), (.20, .22, .22), 6.5, 1.5, 1.32, .3, 6.0, .06, key="metal8"),
    cmarsz=S((.055, .065, .065), (.050, .085, .082), 3.65, 1.35, 1.26, .5, 3.62, .12, fin=((.14, .19, .18), .07, .16), key="metal8", vary=.6, base=(4.6, SHOP)),
    mennicaw=S((.16, .17, .165), (.060, .080, .080), 3.75, 1.4, 1.31, .35, 3.7, .10, fin=((.40, .41, .39), .075, .30), key="metal8", vary=.5), mennicaw_top=S((.30, .32, .31), (.12, .15, .15), 3.75, 1.4, 1.31, .1, 3.7, .10, key="metal8"),
    wronia=S((.05, .055, .06), DARK, 3.8, 1.5, 1.36, .45, 3.7, .15, fin=((.13, .14, .145), .08, .2), key="metal8", vary=.5, base=(4.6, SHOP)), wronia_low=S((.10, .105, .11), DARK, 3.8, 2.4, 2.1, .5, 3.3, .3, key="metal8", base=(4.6, SHOP)), wronia_net=S((.06, .065, .07), (.040, .058, .064), 3.8, 1.5, 1.4, .3, 3.75, .1, key="metal8"),
    prime=S((.43, .45, .45), DARK, 3.75, 1.55, 1.08, .35, 3.4, .25, shift=.5, key="metal8", base=(4.6, SHOP)), prime_top=S((.22, .24, .25), (.13, .16, .17), 3.75, 1.55, 1.45, .1, 3.7, .06, key="metal8"),
    oxygen=S((.40, .42, .42), DARK, 2.95, 2.9, 2.55, 1.0, 2.35, .16, base=(3.4, SHOP), accent=((.27, .29, .30), .25)), oxygen_court=S((.42, .38, .31), DARK, 2.95, 3.4, 2.4, .3, 2.45, .30, balcony=((.48, .45, .39), .8)),
    grzyb43=S((.080, .083, .085), DARK, 3.1, 2.6, 1.75, .25, 2.65, .28, fin=((.46, .465, .45), .22, .16), balcony=((.30, .30, .29), .35), base=(3.6, SHOP)),
    walicow11=S((.085, .088, .09), DARK, 3.1, 2.9, 2.05, .25, 2.65, .28, fin=((.46, .465, .45), .34, .2), balcony=((.30, .30, .29), .25), base=(3.6, SHOP)), genx=S((.215, .215, .21), DARK, 3.65, 3.0, 2.45, .55, 3.2, .32, key="metal8", base=(4.6, SHOP)),
    zelazna54=S((.43, .425, .405), DARK, 3.05, 2.9, 1.9, .3, 2.55, .24, accent=((.17, .165, .16), .35), balcony=((.24, .245, .25), .4), base=(3.8, SHOP)),      # built after the obliques of 2022: facade inferred
    moniuszki=S((.020, .060, .125), (.018, .046, .078), 3.65, 1.5, 1.42, .75, 3.6, .08, fin=((.03, .09, .17), .06, .08), key="metal8", vary=.5), moniuszki_base=S((.27, .25, .22), DARK, 3.5, 2.3, 1.25, .9, 2.6, .25, base=(4.4, SHOP)),
    tulip=S((.44, .45, .44), (.030, .050, .052), 3.15, 2.2, 2.08, .75, 3.05, .28, base=(4.4, SHOP)),
    sliska=S((.56, .56, .53), DARK, 2.8, 2.95, 2.1, .95, 2.3, .15), sliska_w=S((.44, .47, .50), DARK, 2.8, 1.9, 1.55, .95, 2.3, .15),
    westin=S((.33, .30, .265), (.050, .072, .068), 3.35, 2.15, 1.5, .85, 2.35, .22, accent=((.16, .22, .20), .0), base=(5., SHOP), top=1.5), westin_low=S((.31, .285, .25), DARK, 5.2, 5., 2.4, 1., 3.2, .25),
    marsz124=S((.50, .385, .325), DARK, 3.35, 2.75, 1.25, .95, 2.55, .22, base=(4.4, SHOP)), marsz124_dark=S((.075, .070, .064), (.040, .050, .054), 3.35, 1.7, 1.45, .8, 3.0, .25, fin=((.17, .13, .095), .10, .25), base=(4.8, SHOP), key="metal8"), marsz124_brick=plain((.21, .075, .055)), marsz124_top=S((.30, .30, .29), DARK, 3.6, 2.2, 1.9, .9, 2.9, .15),
    osnos=S((.40, .405, .40), (.10, .105, .105), 3.7, 2.35, 1.1, .8, 2.75, .20, cornice=.55, sill=(.5, .5, .48), balcony=((.10, .10, .10), .2), courses=(4.3,)), osnos_back=S((.175, .120, .090), DARK, 3.7, 2.5, 1.1, .85, 2.7, .22),
    ciepla=S((.215, .165, .135), DARK, 3.7, 2.5, 1.1, .85, 2.7, .22, cornice=.35), jp18=S((.56, .56, .54), DARK, 2.8, 2.6, 1.75, .95, 2.3, .16, shift=.65, accent=((.31, .32, .32), .45), base=(3.4, SHOP)), jp18_w=S((.50, .51, .50), DARK, 2.8, 2.6, 1.6, .75, 2.35, .3, shift=1.3, balcony=((.40, .41, .41), .6), base=(3.4, SHOP)), jp18_ad=plain((.24, .060, .055)), jp18_blank=plain((.56, .56, .54)),
    marsz136=S((.55, .53, .47), DARK, 3.4, 2.95, 1.05, .95, 2.6, .22, cornice=.7, sill=(.62, .60, .54), courses=(4.6, 21.7), base=(4.4, S((.55, .53, .47), DARK, 4.4, 2.95, 2.0, .3, 3.5, .3))),
    pereca=S((.60, .59, .56), DARK, 2.9, 3.0, 2.1, .85, 2.3, .18, accent=((.33, .135, .055), .30), balcony=((.20, .21, .22), .25), base=(3.4, SHOP)), pereca_blank=plain((.60, .60, .58)),
    kred2=S((.235, .235, .225), DARK, 2.9, 2.5, 1.9, .8, 2.45, .45, balcony=((.29, .29, .28), .5), base=(3.6, SHOP)), kred2_back=S((.50, .43, .29), DARK, 2.9, 2.9, 1.2, .9, 2.4, .2), kred4=S((.46, .385, .32), DARK, **CREAM, balcony=((.12, .12, .12), .2), courses=(4.4, 19.4), base=(4.3, S((.42, .36, .30), DARK, 4.3, 2.7, 1.7, .4, 3.4, .3))),
    zacheta=S((.58, .56, .50), DARK, 7.4, 3.9, 1.25, 1.6, 5.2, .30, cornice=.8, courses=(6.2, 14.2), fin=((.61, .59, .53), .55, .22), base=(6.2, S((.52, .50, .45), DARK, 6.2, 3.9, 1.25, 2., 4.6, .3)), top=1.6), zacheta_blind=S((.58, .56, .50), DARK, 6.2, 5., 0, cornice=.8, courses=(6.2, 14.2), fin=((.61, .59, .53), .5, .16)),
    filharmonia=S((.52, .485, .40), DARK, 11.8, 4.3, 1.75, 1.6, 9.0, .75, fin=((.55, .515, .43), .95, .42), base=(5.6, S((.49, .455, .375), DARK, 5.6, 4.3, 1.5, 1.2, 3.9, .4)), cornice=.9, courses=(5.6, 17.4), top=4.1), filharmonia_top=plain((.42, .405, .36)),
    polonia=S((.385, .375, .345), DARK, 3.95, 2.85, 1.2, .85, 2.95, .28, cornice=.9, sill=(.46, .45, .42), balcony=((.09, .09, .09), .3), courses=(9.4, 24.6), base=(5., S((.33, .32, .29), DARK, 5., 2.85, 2., .3, 4.1, .35))), polonia_low=S((.46, .45, .42), DARK, 3.6, 2.6, 1.3, .9, 2.6, .2),
    warszawa=S((.385, .37, .33), DARK, 3.55, 2.6, 1.15, .9, 2.85, .28, fin=((.41, .395, .355), .5, .16), base=(5., S((.40, .38, .33), DARK, 5., 2.6, 1.9, .3, 4.1, .35)), top=.9), warszawa_blind=S((.385, .37, .33), DARK, 60., 1.5, 0, fin=((.41, .395, .355), .55, .22)), warszawa_top=S((.385, .37, .33), DARK, 11.8, 1.5, 0, fin=((.41, .395, .355), .6, .3)),
    sejm=S((.60, .585, .54), DARK, 4.7, 3.6, 1.35, 1., 3.4, .28, cornice=.6, courses=(4.7,)), sejm_hall=S((.60, .585, .54), DARK, 16., 3.2, 0, fin=((.63, .615, .57), .7, .25), cornice=1., courses=(4.7, 13.4)),
    buw=S((.150, .225, .180), (.050, .080, .078), 4.3, 3.2, 2.0, .7, 3.4, .35, fin=((.125, .185, .15), .35, .35), key="metal8", cornice=.8),
    tarasy=S((.37, .355, .315), DARK, 6., 7., 3., .8, 4.2, .3, vary=.5), tarasy_arc=S((.37, .385, .37), DARK, 3.75, 2.7, 2.6, .95, 3.05, .22, fin=((.20, .21, .21), .07, .12), key="metal8"), tarasy_cin=S((.35, .34, .305), (.05, .07, .07), 5.5, 6., 4.4, 1.2, 3.6, .25, vary=.5), copper8=plain((.30, .47, .39), "metal8"))
DECK = dict(plater=(.25, .235, .21), wisepoint=(.62, .62, .60), cmarsz=(.23, .23, .22), mennicaw=(.080, .088, .045), walicow11=(.10, .11, .06), genx=(.105, .105, .055), wronia=(.29, .28, .26), oxygen=(.33, .29, .25), grzyb43=(.12, .125, .075), pereca=(.145, .115, .065), jp18=(.10, .105, .115), filharmonia=(.052, .050, .050), marsz136=(.085, .09, .095), marsz124=(.085, .083, .08), kred2=(.095, .098, .10), sejm=(.24, .245, .24), warszawa=(.27, .265, .25), tarasy=(.085, .100, .050), westin=(.21, .20, .18))
ROOF = dict(osnos=(.155, .17, .18), ciepla=(.12, .115, .11), kred4=(.17, .165, .16), zacheta=(.105, .150, .105), polonia=(.155, .175, .19), mirowska=(.080, .085, .092))


def walls(R):
    """Outline as walls; corners of less than 20 degrees stay inside one (curved) wall."""
    R = np.array(R, float); R = R[np.hypot(*(R - np.roll(R, 1, 0)).T) > .03]; d = np.roll(R, -1, 0) - R; a = np.arctan2(d[:, 1], d[:, 0]); t = abs((a - np.roll(a, 1) + np.pi) % (2 * np.pi) - np.pi); k = np.flatnonzero(t > .35); k = k if len(k) else np.array([int(t.argmax())]); n = len(R)
    return [Wall(R[np.arange(i, j + 1) % n]) for i, j in zip(k, np.r_[k[1:], k[0] + n])]


def rings(p): return [np.array(p[0])[:: 1 if area(p[0]) > 0 else -1]] + [np.array(h)[:: -1 if area(h) > 0 else 1] for h in p[1:]]
def area(r): r = np.array(r); a, b = r.T; return (a * np.roll(b, -1) - np.roll(a, -1) * b).sum() / 2
def within(q, polys): return np.any([np.sum([T5.inside(np.array(r), q) for r in p], 0) % 2 == 1 for p in polys], 0) if len(polys) else np.zeros(len(q), bool)


def bar(s, key, w, a, b, z0, z1, d0, d1, c):
    """Horizontal member from a to b that follows a curved wall."""
    x = np.unique(np.r_[a, w.S[(w.S > a + .01) & (w.S < b - .01)], b]); len(x) > 1 and s.rail(key, w, x[:-1], x[1:], z0, z1, d0, d1, tone=(*c, 1))


def face(s, w, z0, z1, g, y, bottom=True):
    """One wall between two heights; g = level of the ground floor, so storeys run on across the levels of a roof."""
    c = y["wall"]; K = y["key"]
    if y["base"] and bottom and z0 < g + 1:
        h, low = y["base"]; h += g
        if z1 > h + 2: face(s, w, z0, h, g, dict(low, wall=low["wall"]), False); z0 = h
        g = h
    if y["win"] <= 0 or w.w < 1.5 or z1 - z0 < 1.5: bar(s, K, w, 0, w.w, z0, z1, -.3, 0., c); X = np.zeros(0); n = 0
    e = .45 if w.w > 4 else .2; n = max(1, int(round((w.w - 2 * e) / y["pitch"]))); p = (w.w - 2 * e) / n; X = e + (np.arange(n) + .5) * p
    if y["win"] > 0 and w.w >= 1.5 and z1 - z0 >= 1.5:
        hw = min(y["win"], p * .94) / 2; q = y["deep"]; J = np.arange(int(np.floor((z0 - g) / y["floor"])), int(np.ceil((z1 - g) / y["floor"]))); lo = np.maximum(g + J * y["floor"] + y["lo"], z0); hi = np.minimum(g + J * y["floor"] + y["hi"], z1 - max(y["top"], .25)); ok = hi - lo > .5; J, lo, hi = J[ok], lo[ok], hi[ok]
        if not len(J): bar(s, K, w, 0, w.w, z0, z1, -.3, 0., c); return
        i, j = [v.ravel() for v in np.meshgrid(np.arange(n), np.arange(len(J)))]; sh = np.where(J % 2, y["shift"], 0.) * (1 if p - 2 * hw > .1 else 0); room = (p - 2 * hw) / 2; sh = np.clip(sh - y["shift"] / 2, -room, room); x = X[i] + sh[j]; t = np.array(y["glass"]) * np.clip(1 + RNG.normal(0, y["vary"], (len(x), 1)) * RNG.random((len(x), 1)) * 1.6, .45, 2.4)
        blind = RNG.random(len(x)) < (.10 if y["win"] / p < .8 else .05); t[blind] = np.array([.20, .195, .18]) * RNG.uniform(.6, 1.1, (blind.sum(), 1)); s.pane("vglass8", w, x - hw, x + hw, lo[j], lo[j], hi[j], hi[j], -q, tone=np.c_[t, np.ones(len(t))]); s.n += len(x)
        for m, (a, b) in enumerate(zip(np.r_[z0, hi], np.r_[lo, z1])): b - a > .02 and bar(s, K, w, 0, w.w, a, b, -q, -.012, y["band"] or c)
        for m in range(len(J)):                                                 # piers of each storey
            l = np.r_[0., X + sh[m] + hw]; r = np.r_[X + sh[m] - hw, w.w]; o = r - l > .02; s.post(K, w, ((l + r) / 2)[o], lo[m], np.full(o.sum(), hi[m]), (r - l)[o], -q, 0., tone=(*c, 1))
        if 2 * hw > 1.6: s.post("metal8", w, x, lo[j], hi[j], .07, -q, -q + .07, tone=(.16, .165, .165, 1))
        if y["sill"]: s.rail("wall8", w, x - hw - .15, x + hw + .15, lo[j] - .14, lo[j], 0., .12, tone=(*y["sill"], 1)); s.rail("wall8", w, x - hw - .15, x + hw + .15, hi[j] + .05, hi[j] + .28, 0., .10, tone=(*y["sill"], 1))
        if y["accent"]: k, share = y["accent"]; o = (RNG.random(len(x)) < share) & (p - 2 * hw > .2); s.pane(K, w, (x + hw)[o], np.minimum(x + p - hw, w.w - .05)[o], lo[j][o], lo[j][o], hi[j][o], hi[j][o], .015, tone=(*k, 1))
        if y["balcony"] and w.w > 6:
            k, share = y["balcony"]; col = RNG.random(n) < share; o = col[i] & (lo[j] > z0 + 2.5); a, b, z = (x - hw - .25)[o], (x + hw + .25)[o], (g + J * y["floor"])[j][o]
            if o.any(): s.rail("wall8", w, a, b, z - .02, z + .14, 0., 1.15, tone=(*k, 1)); s.rail("wall8", w, a, b, z + .14, z + 1.05, 1.09, 1.15, tone=(*k, 1)); [s.add("wall8", w.at(v, z, 0.), w.at(v, z, 1.15), w.at(v, z + 1.05, 1.15), w.at(v, z + 1.05, 0.), (*k, 1)) for v in (a, b)]
    if y["fin"] and w.w > 1.2: k, a, b = y["fin"]; x = np.r_[X - p / 2, X[-1] + p / 2] if y["win"] > 0 else X; s.post(K, w, x, z0, np.full(len(x), z1 - y["top"] * .5), a, 0., b, tone=(*k, 1))
    for h in y["courses"]: z0 < h + T0[0] < z1 and bar(s, "wall8", w, -.2, w.w + .2, h + T0[0], h + T0[0] + .38, 0., .28, np.array(c) * 1.05)
T0 = [0.]


def worn(name, c):
    """Flat roof: felt or planting with patches and stains instead of one even colour."""
    m = bpy.data.materials.get(name)
    if m: return m
    m = simple(name, c, .92); t = m.node_tree; L_ = t.links.new; b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED"); g = t.nodes.new("ShaderNodeNewGeometry"); green = c[1] > c[0]
    big, fine = [t.nodes.new("ShaderNodeTexNoise") for _ in range(2)]; mul = t.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
    for n, s in ((big, .22), (fine, 1.6)): L_(g.outputs["Position"], n.inputs["Vector"]); n.inputs["Scale"].default_value = s; n.inputs["Detail"].default_value = 4.
    r = t.nodes.new("ShaderNodeValToRGB"); r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = .12, .42; lo, hi = ((.62, .78, .55), (1.75, 1.35, 1.2)) if green else ((.72, .72, .72), (1.25, 1.25, 1.24)); r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = [(*[min(1., a * k) for a, k in zip(c, q)], 1) for q in (lo, hi)]
    L_(big.outputs[0], mul.inputs[0]); L_(fine.outputs[0], mul.inputs[1]); L_(mul.outputs[0], r.inputs[0]); L_(r.outputs[0], b.inputs["Base Color"]); return m


SKYGLASS = lambda: simple("B8 | roof glass", (.17, .26, .32), .12, .55)      # roof glass seen from above mirrors the sky


def deck(K, p, z, m, bottom=0):
    P = [[Vector((*v, 0.)) for v in r] for r in rings(p)]; v = np.array([(q.x, q.y, z) for r in P for q in r]); t = np.array(tessellate_polygon(P)); a, b, c = v[t].transpose(1, 0, 2); w = np.cross(b - a, c - a)[:, 2] < 0; t[w] = t[w][:, ::-1]; K.add(v, t, m)


def site(k, q, pick=None, only=None):
    """Levels, parapets, equipment. pick(level, middle of the wall, outward direction) -> style name; only: levels to build."""
    s = tower("B8 " + k, 80); K = Kit(); g = q["ground"]; T0[0] = g; lv = q["levels"]; mats = dict(deck=worn("B8 | deck " + k, DECK.get(k, (.22, .22, .21))), roof=simple("B8 | roof " + k, ROOF.get(k, (.15, .15, .15)), .62, .15), plant=simple("B8 | plant", (.40, .41, .41), .6, .2), plant2=simple("B8 | plant dark", (.17, .175, .18), .6, .2)); pitched = bool(q["roofs"])
    for i, l in enumerate(lv):
        if only and i not in only: continue
        up = [p for m in lv[i + 1:i + 2] for p in m["polys"]]; z = g + l["z"]; z0 = g - 3. if i == 0 else g + l["below"] - .05
        for p in l["polys"]:
            deck(K, p, z, "deck")
            for h, R in enumerate(rings(p)):
                for w in walls(R):
                    x = np.arange(.5, w.w, 1.) if w.w > 1 else np.array([w.w / 2]); m = w.at(w.w / 2, 0.)[..., :2].ravel(); out = w.at(w.w / 2, 0., 1.)[..., :2].ravel() - m; name = (pick(i, m, out, h) if pick else None) or k; y = STYLE[name]
                    shared = within(w.at(x, 0., 1.0)[:, :2], q["near"]).mean() > .6
                    if shared and i == 0 and k not in ("tarasy", "buw"): y = dict(y, win=0, fin=None, base=None, courses=())      # wall shared with the neighbour
                    face(s, w, z0, z, g, y); c = y["wall"]; free = ~within(w.at(x, 0., -.6)[:, :2], up)
                    if not free.any(): continue
                    r = np.flatnonzero(np.diff(np.r_[0, free.astype(int), 0]))      # edge of the roof wherever no higher part follows
                    for a, b in zip(r[::2], r[1::2]):
                        a, b = (0. if a == 0 else x[a] - .5), (w.w if b == len(x) else x[b - 1] + .5); d = y["cornice"]
                        bar(s, y["key"], w, a, b, z - .05, z + (.12 if pitched else .75), -.35, .03, c)
                        if d: bar(s, "wall8", w, a - (d if a == 0 else 0) * .5, b + (d if b == w.w else 0) * .5, z - .5, z - .1, 0., d, np.array(c) * 1.04); bar(s, "wall8", w, a, b, z - .85, z - .5, 0., d * .5, c)
    for n, (x, y, a, b, yaw, lo, hi) in enumerate(q["plant"]):
        if pitched or only: break
        K.box((x, y, g + lo - .1), (a, b, hi - lo + .1), "plant" if n % 3 else "plant2", yaw)
    for v, t in q["roofs"]: K.add(np.array(v) + (0, 0, g), t, "roof")
    return s, K, mats


def done(k, s, K, mats, q, more=.9): s.finish(); K.mesh("LM | B8 " + k + " roof", mats); [T5.SITES.append((grow(rings(p)[0], more), 135)) for i in q.get("clear", (0,)) for p in q["levels"][i]["polys"]]


def side(o): return "ENWS"[int(round(math.degrees(math.atan2(o[1], o[0])) / 90)) % 4]


PICK = dict(
    plater=lambda i, m, o, h: None, moniuszki=lambda i, m, o, h: "moniuszki_base" if i == 0 else None, wisepoint=lambda i, m, o, h: "wisepoint_top" if i == 2 else "wisepoint_pale" if i == 0 and side(o) in "W" else None, mennicaw=lambda i, m, o, h: None, wronia=lambda i, m, o, h: "wronia_low" if i == 0 else "wronia_net" if side(o) in "S" else None,
    prime=lambda i, m, o, h: "prime_top" if i == 2 else None, oxygen=lambda i, m, o, h: "oxygen_court" if h else None, sliska=lambda i, m, o, h: "sliska_w" if side(o) == "W" else None, westin=lambda i, m, o, h: "westin_low" if i == 0 and side(o) in "SW" else None,
    marsz124=lambda i, m, o, h: "marsz124_top" if i in (2, 3) and h == 0 and side(o) in "WN" else "marsz124_dark" if h == 0 and side(o) in "W" and i < 2 else "marsz124_brick" if h == 0 and side(o) == "S" and m[0] < 795 and i < 3 else None, osnos=lambda i, m, o, h: None if o[0] > .2 and m[0] > -75 else "osnos_back",
    jp18=lambda i, m, o, h: "jp18_ad" if side(o) == "N" and m[1] > 95 else "jp18_w" if side(o) == "W" else None, pereca=lambda i, m, o, h: "pereca_blank" if i == 0 and side(o) == "E" else None, kred2=lambda i, m, o, h: None if side(o) in "ES" else "kred2_back", zacheta=lambda i, m, o, h: "zacheta_blind" if side(o) in "W" else None,
    filharmonia=lambda i, m, o, h: "filharmonia_top" if i else None, polonia=lambda i, m, o, h: "polonia_low" if h or m[0] > 868 or side(o) == "S" else None, warszawa=lambda i, m, o, h: "warszawa_top" if i == 3 else "warszawa_blind" if i == 2 and side(o) == "S" else None)


# ---------------------------------------------------------------- parts of single buildings
def net(s, w, z0, z1, c, step=3.8, r=.22):
    """White diagonal lattice in front of the glass (Wronia 31)."""
    n = int(round(w.w / step)); X = np.linspace(0, w.w, n + 1); Z = np.linspace(z0, z1, int(round((z1 - z0) / step)) + 1)
    for u in (0, 1):
        i, j = [v.ravel() for v in np.meshgrid(np.arange(n), np.arange(len(Z) - 1))]; s.beam("wall8", w.at(X[i + u], Z[j], .35), w.at(X[i + 1 - u], Z[j + 1], .35), r, tone=(*c, 1))


def moniuszki():
    """Moniuszki 1A: square glass tower turned 41 degrees against the street, on a stone base parallel to it (LiDAR; the OSM outline is the union of both)."""
    o, u, v = np.array([962.5, 241.]), np.array([.9325, -.3612]), np.array([-.3612, -.9325]); at = lambda P: [(o + u * a + v * b).round(2).tolist() for a, b in P]; base = [(950.4, 231.8), (959.5, 211.2), (986.8, 222.4), (977.6, 243.5)]
    whole = at([(0, 0), (0, 26.4), (18., 26.4), (18., 22.3), (22.4, 22.3), (22.4, 18.2), (25.4, 18.2), (25.4, 0)]); top = at([(0, 3.8), (0, 26.4), (18., 26.4), (18., 22.3), (22.4, 22.3), (22.4, 18.2), (25.4, 18.2), (25.4, 0), (9.5, 0), (9.5, 3.8)]); yaw = math.atan2(u[1], u[0]); box = lambda a, b, l, w, h: [*(o + u * a + v * b), l, w, yaw, 74.4, h]
    return dict(ground=-.74, angle=0, near=[], roofs=[], clear=(0, 1), levels=[dict(z=28., below=0., polys=[[base]]), dict(z=66.5, below=-2., polys=[[whole]]), dict(z=74.4, below=66.5, polys=[[top]])], plant=[box(5., 14., 2.6, 12., 76.4), box(16., 8., 9., 5., 77.2), box(14., 18., 4., 3., 76.), box(21., 13., 2.4, 7., 76.2)])


def buttress(K, q):
    """White steel scaffold holding the free gable of the Osnos tenement."""
    R = rings(q["levels"][0]["polys"][0])[0]; w = min(walls(R), key=lambda w: w.at(w.w / 2, 0.)[..., 1].ravel()[0] if w.w > 8 else 1e9); X = np.linspace(.4, w.w - .4, 5); g = q["ground"]; Z = np.linspace(g - .3, g + 16.5, 6); P = lambda x, z, d: w.at(x, z, d).ravel()
    for x in X: K.tube([P(x, Z[0], 2.4), P(x, Z[-1], .9)], .12, "steel", 5); [K.tube([P(x, a, 2.4 - 1.5 * i / 5), P(x, b, .1)], .07, "steel", 4) for i, (a, b) in enumerate(zip(Z[:-1], Z[1:]))]
    for z, i in zip(Z, range(6)): K.tube([P(X[0], z, 2.4 - 1.5 * i / 5), P(X[-1], z, 2.4 - 1.5 * i / 5)], .08, "steel", 4)
    for a, b in zip(X[:-1], X[1:]): [K.tube([P(a, Z[i], 2.4 - 1.5 * i / 5), P(b, Z[i + 1], 2.4 - 1.5 * (i + 1) / 5)], .06, "steel", 4) for i in range(5)]


def westin_drum(K, g):
    """Glass lift cylinder cut by a slanted plane that falls to the north-east."""
    n = 48; c = np.array([-109.3, 267.6]); t = np.linspace(0, 2 * np.pi, n, endpoint=False); xy = c + 6.9 * np.c_[np.cos(t), np.sin(t)]; top = lambda p: g + 85. - .48 * (p[:, 0] - c[0]) - .22 * (p[:, 1] - c[1]); v = np.vstack([np.c_[xy, np.full(n, g - 2.)], np.c_[xy, top(xy)]]); K.add(v, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], "drum", True); K.add(v[n:], [tuple(range(n))], "drum")
    for i in range(0, n, 2): K.tube(v[[i, n + i]] + np.r_[np.cos(t[i]), np.sin(t[i]), 0] * .05, .06, "steel", 4, False)
    for z in np.arange(g + 4., g + 90., 3.35): h = top(xy) > z + .05; [K.tube(np.c_[xy[[i, (i + 1) % n]], [z, z]], .06, "steel", 4, False) for i in range(n) if h[i] and h[(i + 1) % n]]
    K.tube(np.vstack([v[n:], v[n:n + 1]]), .16, "steel", 5, False)
    for a in (0, 6, 12, 18): K.tube([v[n + a] + (0, 0, .05), v[n + (a + 24) % n] + (0, 0, .05)], .07, "steel", 4); [K.tube([v[n + (a + j) % n] + (0, 0, .05), v[n + (a - j) % n] + (0, 0, .05)], .06, "steel", 4) for j in (6, 12, 18)]


def mirowska(q, name="mirowska"):
    """Market hall of 1901: brick aisles with round-arched windows, raised nave with a lantern, corner turrets, big arched gable windows."""
    s = tower("B8 " + name, 81); K = Kit(); g = q["ground"]; T0[0] = g; brick, light = (.30, .165, .10), (.50, .36, .22)
    def arch(w, x, hw, lo, spring, d=.06, c=DARK):
        t = np.linspace(0, np.pi, 11); a, b = x - hw * np.cos(t), spring + hw * np.sin(t)
        for m, e, tone in ((1.28, d, light), (1., d + .05, c)): A, B = x - hw * m * np.cos(t), spring + hw * m * np.sin(t); lo_ = lo - .25 * (m > 1); s.pane("wall8" if m > 1 else "vglass8", w, A[:-1], A[1:], np.full(10, lo_), np.full(10, lo_), B[:-1], B[1:], e, tone=(*tone, 1))
        for v in np.linspace(-hw, hw, 5 if hw > 2 else 3)[1:-1]: s.post("metal8", w, np.array([x + v]), lo, np.array([spring + math.sqrt(max(hw * hw - v * v, 0))]), .10, d, d + .12, tone=(.12, .13, .13, 1))
    for i, top in ((0, 8.1), (1, 14.1)):
        for p in q["levels"][i]["polys"]:
            for w in walls(rings(p)[0]):
                z0 = g - 2. if i == 0 else g + 7.; bar(s, "wall8", w, 0, w.w, z0, g + top, -.3, 0., brick); bar(s, "wall8", w, -.3, w.w + .3, g + top - .5, g + top + .15, 0., .4, light); n = max(1, int(round(w.w / 5.2))); X = (np.arange(n) + .5) * w.w / n
                if w.w < 4: continue
                if i == 0: bar(s, "wall8", w, 0, w.w, g + 1., g + 1.25, 0., .15, light); [arch(w, x, 1.35, g + 1.4, g + 4.4) for x in X]; s.post("wall8", w, np.r_[X - w.w / n / 2, w.w], z0, np.full(n + 1, g + top + .5), .7, 0., .32, tone=(*brick, 1))
                elif w.w > 40: s.pane("vglass8", w, X - 1.7, X + 1.7, *[np.full(n, g + 10.9)] * 2, *[np.full(n, g + 12.9)] * 2, .05, tone=(*DARK, 1))
                elif w.w > 14: m = w.w / 2; h = g + 18.3; s.pane("wall8", w, np.array([0.]), np.array([m]), *[np.array([g + top])] * 2, np.array([g + top]), np.array([h]), .0, tone=(*brick, 1)); s.pane("wall8", w, np.array([m]), np.array([w.w]), *[np.array([g + top])] * 2, np.array([h]), np.array([g + top]), .0, tone=(*brick, 1)); arch(w, m, 5.2, g + 9.6, g + 10.6)
    P = rings(max(q["levels"][1]["polys"], key=lambda p: area(rings(p)[0]))[0:1])[0]; w = max(walls(P), key=lambda w: w.w); u = np.diff(w.P[[0, -1]], axis=0)[0]; u /= np.hypot(*u); v = np.array([-u[1], u[0]]); c = (P @ np.c_[u, v]); lo, hi = c.min(0), c.max(0); at = lambda a, b: u * a + v * b; mid = (lo + hi) / 2; yaw = math.atan2(u[1], u[0])
    x, y = at(*mid); ln = hi[0] - lo[0] - 16.; K.box((x, y, g + 16.4), (ln, 7.6, 1.7), "clere", yaw); e = [at(mid[0] + a * ln / 2, mid[1] + b) for a in (-1, 1) for b in (-4.3, 4.3, 0)]; Z = (18.05, 18.05, 19.6) * 2; V = np.array([(*p, g + z) for p, z in zip(e, Z)]); K.add(V, [(0, 3, 5, 2), (4, 1, 2, 5), (0, 2, 1), (3, 4, 5)], "roof")
    for a in (lo[0] + 1.2, hi[0] - 1.2):
        for b in (lo[1] + 1.2, hi[1] - 1.2): x, y = at(a, b); K.box((x, y, g + 6.), (2.6, 2.6, 12.2), "brick", yaw); K.box((x, y, g + 18.2), (3.1, 3.1, .5), "light", yaw); K.loft([(0, 0, 0, 1.9, 1.9), (0, 0, 2., .15, .15)], "roof", 4, (x, y, g + 18.7), yaw + math.pi / 4)
    for r, t in q["roofs"]: K.add(np.array(r) + (0, 0, g), t, "roof")
    done(name, s, K, dict(roof=simple("B8 | roof mirowska", ROOF["mirowska"], .62, .15), brick=simple("B8 | brick", brick, .85), light=simple("B8 | brick light", light, .85), clere=simple("B8 | lantern", (.10, .115, .12), .3, .3)), q)


def tarasy(q):
    """Zlote Tarasy: podium, curved office block, cinema block with the copper roof, drum, and the glass roof on its measured shape."""
    s = tower("B8 tarasy", 82); K = Kit(); g = q["ground"]; T0[0] = g; base = q["levels"][0]["polys"]
    for p in base:
        for R in rings(p):
            for w in walls(R): face(s, w, g - 3., g + 18.2, g, STYLE["tarasy"]); bar(s, "wall8", w, 0, w.w, g + 18.15, g + 19.1, -.35, .03, STYLE["tarasy"]["wall"])
    hole = q["domering"][0][0]; outer = max(base, key=lambda p: area(rings(p)[0]))[0]; deck(K, [outer, hole], g + 18.2, "deck")
    for name, z1, style, parts in (("arc", 59., "tarasy_arc", q["arc"]), ("cinema", 37., "tarasy_cin", q["cinema"])):
        for p in parts:
            deck(K, p, g + z1, "deck" if name == "cinema" else "grey")
            for R in rings(p):
                for w in walls(R): face(s, w, g + (18. if name == "arc" else 14.), g + z1, g, STYLE[style], False); bar(s, "wall8", w, 0, w.w, g + z1 - .1, g + z1 + 1., -.35, .05, STYLE[style]["wall"])
            if name == "arc": r = rings(p)[0]; c = r.mean(0)
    x, y, a, b, yaw = q["copper"]; cs, sn = math.cos(yaw), math.sin(yaw); C = np.array([(x + cs * i * a / 2 - sn * j * b / 2, y + sn * i * a / 2 + cs * j * b / 2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]); top = g + 45.3 - .10 * (abs(C[:, 0] - 225.) < 25) * 40.; v = np.vstack([np.c_[C, np.full(4, g + 36.)], np.c_[C, top]]); K.add(v, [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)] + [(4, 5, 6, 7)], "copper")
    for i in range(1, 24): t = i / 24; K.tube([v[4] * (1 - t) + v[5] * t + (0, 0, .03), v[7] * (1 - t) + v[6] * t + (0, 0, .03)], .06, "copper2", 4)
    c = np.array([317., -361.]); t = np.linspace(0, 2 * np.pi, 40, endpoint=False); ring = lambda r, z: np.c_[c + r * np.c_[np.cos(t), np.sin(t)], np.full(40, z)]; W = walls(ring(13.2, 0)[:, :2])
    for w in W: face(s, w, g + 10., g + 29.6, g, STYLE["tarasy_cin"], False)
    lathe = [(13.4, 29.6), (13.4, 30.6), (11., 31.4), (6.6, 31.6), (6.2, 30.7)]; V = np.vstack([ring(*p) for p in lathe]); K.add(V, [(i * 40 + j, i * 40 + (j + 1) % 40, (i + 1) * 40 + (j + 1) % 40, (i + 1) * 40 + j) for i in range(4) for j in range(40)], "white", True); K.add(V[-40:], [tuple(range(40))], "grey")
    v, t = [np.array(a) for a in q["dome"]]; v = v + (0, 0, g); K.add(v, t, "dome", True); e = np.unique(np.sort(np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1), axis=0); s.beam("metal8", v[e[:, 0]] + (0, 0, .05), v[e[:, 1]] + (0, 0, .05), .13, .16, tone=(.30, .32, .33, 1))
    r = v[:len(q["domering"][0][0])]; mats = dict(deck=worn("B8 | deck tarasy", DECK["tarasy"]), grey=simple("B8 | plant", (.40, .41, .41), .6, .2), white=simple("B8 | white", (.66, .66, .64), .5), copper=simple("B8 | copper", (.135, .195, .175), .6, .1), copper2=simple("B8 | copper seam", (.10, .15, .135), .6, .1), dome=SKYGLASS()); done("tarasy", s, K, mats, q)


def sejm(q):
    """Semicircular hall with its conical roof, taller front block, courtyard wings."""
    s, K, m = site("sejm", q, lambda i, a, o, h: "sejm_hall" if i == 1 and a[1] < -797 and not h else None, only=(0, 1)); g = q["ground"]; c = np.array([2069.5, -809.5]); n = 48; t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    R = [(21.4, 16.7), (15., 18.9), (8.2, 21.2), (8.0, 23.4), (3., 26.), (.4, 28.2)]; V = np.vstack([np.c_[c + r * np.c_[np.cos(t), np.sin(t)], np.full(n, g + z)] for r, z in R]); V[:n, 1] = np.minimum(V[:n, 1], -797.); V[n:2 * n, 1] = np.minimum(V[n:2 * n, 1], -797.); K.add(V, [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(R) - 1) for j in range(n)], "roof", True)
    K.box((2066., -795.5, g + 16.5), (51., 8.6, 5.6), "front", math.radians(q["angle"] if q["angle"] < 45 else q["angle"] - 90)); m.update(roof=simple("B8 | roof sejm", (.17, .21, .19), .6, .1), front=simple("B8 | sejm front", (.58, .565, .52), .85)); done("sejm", s, K, m, q, 2.6)


def buw(q):
    """University Library: copper fronts, garden and glass on the roof."""
    s = tower("B8 buw", 83); K = Kit(); g = q["ground"]; T0[0] = g; v, t, k = [np.array(a) for a in q["skin"]]; v = v + (0, 0, g)
    for p in q["levels"][0]["polys"]:
        for R in rings(p):
            for w in walls(R): face(s, w, g - 3., g + 12.6, g, STYLE["buw"]); bar(s, "metal8", w, -.3, w.w + .3, g + 12.2, g + 13., -.3, .7, (.165, .25, .205))
    for i, m in enumerate(("garden", "glass", "path", "copper")): f_ = t[k == i]; u, j = np.unique(f_, return_inverse=True); K.add(v[u], j.reshape(-1, 3), m, i != 0)
    r = np.random.default_rng(5); c = v[t[k == 0]].mean(1)
    for x, y, z in c[r.random(len(c)) < .22]: h = r.uniform(.4, 1.7); a = h * r.uniform(.6, 1.1); K.loft([(0, 0, 0, a * .6, a * .6), (0, 0, h * .5, a, a), (0, 0, h, a * .3, a * .3)], "bush" if r.random() < .6 else "bush2", 6, (x, y, z), r.random() * 3)
    done("buw", s, K, dict(garden=simple("B8 | garden", (.085, .120, .038), .95), glass=SKYGLASS(), path=simple("B8 | path", (.17, .165, .115), .95), copper=simple("B8 | copper buw", (.17, .26, .215), .6, .1), bush=simple("Varso | bush", (.045, .085, .022), .95), bush2=simple("Varso | bush light", (.085, .125, .030), .95)), q)


def extra(k, q, s, K, m):
    g = q["ground"]; lv = q["levels"]
    if k == "wronia": [net(s, w, g + 26.4, g + 55., (.60, .61, .60)) for w in walls(rings(lv[1]["polys"][0])[0]) if side(w.at(w.w / 2, 0., 1.).ravel()[:2] - w.at(w.w / 2, 0.).ravel()[:2]) == "S" and w.w > 12]; [bar(s, "wall8", w, 0, w.w, g + 25.2, g + 27., 0., .5, (.60, .60, .58)) for w in walls(rings(lv[0]["polys"][0])[0])]
    if k == "plater":                                                           # rust-coloured lower storeys on the two street fronts
        for w in walls(rings(lv[0]["polys"][0])[0]): o = side(w.at(w.w / 2, 0., 1.).ravel()[:2] - w.at(w.w / 2, 0.).ravel()[:2]); o in "SE" and w.w > 10 and [bar(s, "metal8", w, 0, w.w, g + 4.2 + 3.6 * n - .4, g + 4.2 + 3.6 * n + .75, 0., .26, (.36, .135, .055)) for n in range(3)]
    if k == "moniuszki":
        blue = (.012, .115, .33)
        for i, z in ((0, 28.), (1, 66.5), (2, 74.4)): [bar(s, "metal8", w, 0, w.w, g + z + .2, g + z + (2.3 if i == 2 else 1.1), -.5, .12, blue) for w in walls(rings(lv[i]["polys"][0])[0]) if i != 1 or w.at(w.w / 2, 0.).ravel()[1] > 236.5]
    if k == "osnos": buttress(K, q); m["steel"] = simple("B8 | steel white", (.60, .62, .62), .5, .2)
    if k == "westin": westin_drum(K, g); m.update(drum=L["mat"]("vglass"), steel=simple("B8 | steel teal", (.12, .22, .21), .5, .3))
    if k == "zacheta":
        c, a, b, yaw = np.array([882.5, 716.]), 17., 11.5, 0.; X = np.array(lv[0]["polys"][0][0]); yaw = math.radians(q["angle"]); u, v = np.array([math.cos(yaw), math.sin(yaw)]), np.array([-math.sin(yaw), math.cos(yaw)]); P = [c + u * i * b / 2 + v * j * a / 2 for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; V = np.array([(*p, g + 20.2) for p in P] + [(*(c - v * 3), g + 25.), (*(c + v * 3), g + 25.)]); K.add(V, [(0, 1, 4), (1, 2, 5, 4), (2, 3, 5), (3, 0, 4, 5)], "sky"); m["sky"] = simple("B8 | skylight", (.20, .25, .27), .25, .4)
        for i, j in ((0, 1), (1, 2), (2, 3), (3, 0)): [K.tube([V[i] * (1 - t) + V[j] * t, V[4 if n in (0, 1) and (i, j) != (1, 2) else 5]], .05, "plant", 4) for n, t in enumerate(np.linspace(0, 1, 7))]


def build(only=""):
    J = json.loads((D / "towers8.json").read_text()); J["moniuszki"] = moniuszki(); L["MATS"].update({m.name[5:]: m for m in bpy.data.materials if m.name.startswith("LM | ") and "." not in m.name[-4:]}); T5.SITES.clear(); keep = [k for k in only.split("+") if k] or list(J)
    for o in [o for o in bpy.data.objects if o.name.startswith("LM | B8 ") and any(o.name[8:].split(" roof")[0] == k for k in keep)]: bpy.data.objects.remove(o)
    for k in keep:
        if k == "gwardii": mirowska(J[k], k); continue
        if k in ("mirowska", "tarasy", "sejm", "buw"): globals()[k](J[k]); continue
        s, K, m = site(k, J[k], PICK.get(k)); extra(k, J[k], s, K, m); done(k, s, K, m, J[k])
    T5.clear_all(); boxes = [(P, P.min(0), P.max(0)) for P, _ in T5.SITES]
    for o in [o for o in bpy.data.objects if o.name.startswith("LM | Zones")]:
        T5.drop_faces(o, lambda c: np.any([(c[:, 0] > a[0]) & (c[:, 0] < b[0]) & (c[:, 1] > a[1]) & (c[:, 1] < b[1]) & T5.inside(P, c) for P, a, b in boxes], 0))
    print("TOWERS8 done", len(keep), flush=True)
