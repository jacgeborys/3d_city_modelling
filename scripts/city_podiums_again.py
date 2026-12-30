"""Zlota 44 and the podiums once more on an already prepared city (city_aerials.py --try city_podiums_again): drops the glass materials first, so that a changed tint takes effect."""
import bpy


def build():
    import city_podiums as P
    for k in ("zglass", "interglass", "skylightglass"):
        m = bpy.data.materials.get("LM | g:" + k)
        if m: m.name = "old " + k; P.L["MATS"].pop("g:" + k, None)
    P.build("zlota+spektrum+towers")
