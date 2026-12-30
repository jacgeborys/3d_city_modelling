"""Opt-in ordinary block trial. Call build() once on a freshly prepared city.
The local orthophoto guides roof colours. Facade rhythms, trims and the
appearance of the detected roof projections are inferred, not surveyed.
"""
import json
from pathlib import Path
import bpy
import numpy as np
import city_towers8 as T

# roof, facade, storey and window spacing
FINISH = {
    "67553": ((.145,.068,.035),(.63,.535,.405),3.62,2.88),
    "160328": ((.172,.079,.043),(.58,.47,.33),2.89,2.68),
    "161918": ((.036,.041,.046),(.52,.47,.385),3.13,2.76),
    "93044": ((.046,.051,.056),(.49,.445,.37),3.32,2.76),
}


def build():
    data = json.loads((Path(__file__).resolve().parents[1]/"output/audit47/block.json").read_text())
    T.L["MATS"].update({m.name[5:]: m for m in bpy.data.materials if m.name.startswith("LM | ") and "." not in m.name[-4:]})
    sites = T.T5.SITES
    saved = sites[:]
    sites.clear()
    try:
        for fid, q in data.items():
            roof, wall, floor, pitch = FINISH[fid]
            name = "block47_"+fid
            T.STYLE[name] = T.S(wall, floor=floor, pitch=pitch, win=1.42,
                                lo=.78, hi=floor-.52, cornice=.33, sill=(.63,.595,.52),
                                courses=(floor,), deep=.2)
            T.ROOF[name] = roof
            T.DECK[name] = (.064,.066,.071)
            s, kit, mats = T.site(name, q)
            mats["roof"] = T.worn("Block47 | roof "+fid,roof)
            for x,y,z0,z1 in q["stacks"]:
                if z1-z0 < .55:
                    continue
                kit.box((x,y,z0-.65),(.88,.64,z1-z0+.65),"plant",.38)
                kit.box((x,y,z1),(.98,.74,.13),"plant2",.38)
            T.done(name,s,kit,mats,q,more=.3)
        T.T5.clear_all()
        for o in bpy.data.objects:
            if o.name.startswith("LM | Zones"):
                T.T5.drop_faces(o, lambda c: np.any([T.T5.inside(p,c) for p,_ in sites],axis=0))
    finally:
        sites[:] = saved
    print("BLOCK47", len(data), "buildings", sum(len(q["stacks"]) for q in data.values()), "roof projections",flush=True)
