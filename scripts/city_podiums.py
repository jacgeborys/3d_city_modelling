"""Podiums and low wings that were missing, and four facades again (Blender, in memory; city_aerials.py --real2 after city_mennica).

build()  every site of data/work/city/podiums.json (city_podiums_data.py), then InterContinental, Skylight and Zlota 44 from city_landmarks.py with darker glass
Measured: outlines (OSM), roof levels, courtyards (LiDAR 2025). From the obliques: facades of WFC, LIM, Spektrum, Cosmopolitan, Grzybowska 3, Swietej Barbary 10, Zlota 44.
Inferred: facades of Studio A and B and Krochmalna 44 (built after the photos), International Business Center (no obliques there), window counts, ground floors.
"""
import json
import bpy
import numpy as np
import city_towers8 as T
from city_build import D
from city_street import drop_faces, simple
from city_towers4 import grow
L, T5, Wall, S, DARK, SHOP = T.L, T.T5, T.Wall, T.S, T.DARK, T.SHOP
STONE, BRONZE, STEEL = (.355, .330, .295), (.215, .110, .050), (.285, .295, .295)
T.STYLE.update(
    wfc=S(STONE, (.075, .125, .150), 29., 2.6, 1.05, 9.5, 26., .35, fin=((.31, .285, .255), .35, .25), base=(8., S(STONE, DARK, 8., 5.2, 3.0, .3, 6.0, .5))), wfc_long=S(STONE, win=0, base=(8., S(STONE, DARK, 8., 6.4, 3.6, .3, 5.6, .5))),
    lim=S((.330, .300, .245), (.055, .125, .105), 4.2, 1.5, 1.42, 1.45, 3.75, .18, key="metal8", base=(4.6, SHOP)), lim_top=S((.135, .130, .120), DARK, 5.4, 3., 2.4, 1.2, 3.8, .3),
    spektrum=S((.300, .370, .350), (.050, .125, .105), 3.6, 1.5, 1.42, .25, 3.5, .10, key="metal8", vary=.5, base=(4.6, SHOP)), cosmo=S((.105, .130, .125), (.045, .085, .078), 4.0, 1.5, 1.42, .3, 3.9, .10, key="metal8", vary=.5),
    studioa=S((.200, .205, .205), DARK, 3.8, 1.5, 1.3, .45, 3.55, .22, fin=((.33, .33, .32), .10, .28), key="metal8", base=(5., SHOP)), studiob=S((.300, .295, .280), DARK, 3.8, 2.7, 2.2, .5, 3.4, .3, key="metal8", base=(5., SHOP)),
    kroch=S((.50, .49, .46), DARK, 3.05, 2.9, 1.8, .4, 2.55, .24, balcony=((.25, .25, .25), .35), base=(3.8, SHOP)), ibc=S((.42, .41, .385), (.05, .08, .09), 3.7, 1.5, 1.3, 1., 3.2, .2, base=(5., SHOP)),
    grz3=S((.55, .50, .455), DARK, 9.3, 3.4, .5, 1.6, 7.6, .25), zlota=S((.27, .36, .42), (.045, .070, .074), 3.45, 1.45, 1.40, 1.75, 3.35, .10, key="metal8", vary=.5, base=(6., S((.27, .36, .42), DARK, 6., 2.9, 2.7, .1, 4.6, .3, key="metal8"))),
    barbary=S(BRONZE, (.060, .042, .028), 3.35, 1.5, 1.18, 1.05, 3.05, .16, fin=((.27, .15, .075), .13, .20), key="metal8", vary=.6, accent=None, base=(4.4, SHOP), top=1.2), barbary_end=S(STEEL, win=0, key="metal8", fin=None), barbary_top=S((.40, .405, .40), win=0, key="metal8"))
T.DECK.update(wfc=(.21, .195, .175), lim=(.40, .33, .235), spektrum=(.125, .150, .070), studioa=(.26, .26, .25), studiob=(.24, .24, .23), cosmo=(.075, .085, .070), kroch=(.15, .15, .15), ibc=(.25, .25, .24), grz3=(.105, .135, .060), zlota=(.060, .058, .058), barbary=(.17, .175, .18))
PICK = dict(wfc=lambda i, m, o, h: "wfc_long" if T.side(o) in "NS" else None, lim=lambda i, m, o, h: "lim_top" if i or h else None, barbary=lambda i, m, o, h: "barbary_top" if i else "barbary_end" if T.side(o) in "NS" else None)


def part(w, a, b): return Wall([w.at(v, 0.).ravel()[:2] for v in (a, b)])


def field(s, w, a, b, z0, z1, glass, frame, pitch=1.5, floor=1.95):
    """Large glass field on a stone wall: panes, fine posts, a stronger pale line every second row."""
    q = part(w, a, b); n = max(1, int(round(q.w / pitch))); m = max(1, int(round((z1 - z0) / floor))); X, Z = np.linspace(0, q.w, n + 1), np.linspace(z0, z1, m + 1); i, j = [v.ravel() for v in np.meshgrid(np.arange(n), np.arange(m))]; t = np.array(glass) * np.clip(T.RNG.normal(1, .13, (len(i), 1)), .6, 1.4)
    s.pane("vglass8", q, X[i], X[i + 1], Z[j], Z[j], Z[j + 1], Z[j + 1], .10, tone=np.c_[t, np.ones(len(t))]); s.post("metal8", q, X, z0, np.full(n + 1, z1), .07, 0., .17, tone=(*frame, 1))
    for k, z in enumerate(Z): s.rail("metal8", q, X[:1], X[-1:], z - (.16 if k % 2 == 0 else .04), z + (.16 if k % 2 == 0 else .04), 0., .30 if k % 2 == 0 else .17, tone=(*frame, 1))


def extra(k, q, s, K, m):
    g = q["ground"]; lv = q["levels"]; long = lambda i, l: [w for p in lv[i]["polys"] for w in T.walls(T.rings(p)[0]) if w.w > l]; o = lambda w: T.side(w.at(w.w / 2, 0., 1.).ravel()[:2] - w.at(w.w / 2, 0.).ravel()[:2])
    if k == "wfc":
        for w in long(0, 40):                                                   # stone end with a group of tall windows, then the turquoise field
            field(s, w, 13.5, w.w - 1.2, g + 8.8, g + 27.4, (.130, .275, .255), (.40, .42, .40)); [field(s, w, x, x + 2.2, g + 10., g + 25., (.060, .115, .150), STONE, 1.1, 5.) for x in (3.2, 7.8)]
        for z in (26.6, 28.2): [T.bar(s, "wall8", w, 0, w.w, g + z, g + z + .35, 0., .30, np.array(STONE) * 1.08) for w in long(0, 6)]
    if k == "barbary":
        for w in long(0, 14):
            if o(w) in "NS":                                                    # blind metal ends with one strip of windows in the middle
                c = w.w / 2; field(s, w, c - 1.7, c + 1.7, g + 4., g + 72., (.045, .040, .035), (.17, .165, .16), 1.13, 1.675)
                for x in np.arange(.8, w.w, 1.6): abs(x - c) > 2.2 and s.post("metal8", w, np.array([x]), g, np.array([g + 74.]), .10, 0., .12, tone=(.34, .35, .35, 1))
        for w in long(0, 6): T.bar(s, "metal8", w, 0, w.w, g + 72.6, g + 75.6, 0., .35, (.36, .37, .37))
        P = np.array(lv[0]["polys"][0][0]); c = P.mean(0)
        for x, y in c + (P - c) * .93: K.tube([(x, y, g + 74.7), (x, y, g + 81.5)], .10, "plant", 5)
    if k in ("lim", "zlota"):                                                   # the higher level has another surface: felt, lawn
        m["high"] = T.worn("B8 | deck high " + k, (.175, .165, .150) if k == "lim" else (.075, .130, .030)); [T.deck(K, p, g + lv[1]["z"] + .05, "high") for p in lv[1]["polys"]]


def build(only=""):
    J = json.loads((D / "podiums.json").read_text()); L["MATS"].update({m.name[5:]: m for m in bpy.data.materials if m.name.startswith("LM | ") and "." not in m.name[-4:]}); T5.SITES.clear(); keep = [k for k in only.split("+") if k] or [*J, "towers"]
    for o in [o for o in bpy.data.objects if any(o.name.startswith("LM | B8 " + k + " ") or o.name == "LM | B8 " + k for k in keep)]: bpy.data.objects.remove(o)
    for k in keep:
        if k == "towers": continue
        s, K, m = T.site(k, J[k], PICK.get(k)); extra(k, J[k], s, K, m); T.done(k, s, K, m, J[k])
    if "wfc" in keep and "WFC | Survey facade" in bpy.data.objects:             # stray walls of the survey model under the tower
        P = grow(T.rings(J["wfc"]["levels"][0]["polys"][0])[0], 3.); print("PODIUMS stray", drop_faces(bpy.data.objects["WFC | Survey facade"], lambda c: T5.inside(P, c) & (c[:, 2] < 28.)))
    boxes = [(P, P.min(0), P.max(0)) for P in [P for P, _ in T5.SITES]]; T5.SITES and T5.clear_all(); hit = lambda c: np.any([(c[:, 0] > a[0]) & (c[:, 0] < b[0]) & (c[:, 1] > a[1]) & (c[:, 1] < b[1]) & T5.inside(P, c) for P, a, b in boxes], 0)
    for o in [o for o in bpy.data.objects if boxes and o.name.startswith(("LM | Zones", "City | roofs cut"))]: n = drop_faces(o, hit); n and print("PODIUMS old", o.name, n)
    if "towers" in keep:
        for f, name in (("inter", "InterContinental"), ("skylight", "Skylight"), ("zlota", "Zlota 44")):
            for o in [o for o in bpy.data.objects if o.name.startswith("LM | " + name)]: bpy.data.objects.remove(o)
            L[f]().finish()
    print("PODIUMS done", len(keep), flush=True)
