"""Fit reviewed panel families using the opposite wall's surveyed floor grid."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from onz_slabs import ROOT, D


def validate(template):
    for course in template["courses"]:
        end = 0
        for name, left in course:
            opening = template["openings"][name]
            widths = opening["lights"]
            if min(widths) <= .1 or abs(sum(widths) - opening["width"]) > .001:
                raise ValueError(f"Check pane widths for {name}")
            if left < end or min(opening["sill"], opening["height"]) <= .1:
                raise ValueError(f"Invalid panel opening {name}")
            end = left + opening["width"]
        if end > template["bay"]:
            raise ValueError("Openings exceed the module")


def fit(walls, key, review, opposite, template, points, tree):
    chain = [walls[int(key)], walls[review["next"]]]
    if chain[0][1] != chain[1][0]:
        raise ValueError(f"Disconnected west wall {key}")
    end = np.array(chain[0][0])
    start = end + np.subtract(opposite["end"], opposite["start"])
    span = np.linalg.norm(end - start)
    margin = (span - template["bays"] * template["bay"]) / 2
    if not .12 <= margin <= .65 or np.linalg.norm(start-chain[1][1]) > 1:
        raise ValueError(f"Review span for {key}, fixed openings do not fit")
    pitch = opposite["pitch"]
    first = opposite["first"]
    if any(p["height"] + p["sill"] > pitch - .1 for p in template["openings"].values()):
        raise ValueError(f"Openings exceed storey height on {key}")
    unit = (end-start)/span
    ids = tree.query_ball_point((start+end)/2, span/2+1)
    local = points[ids]
    x, y = ((local[:,:2]-start) @ np.array([unit, [unit[1],-unit[0]]]).T).T
    z = local[:,2]
    wall = (x > margin) & (x < span-margin) & (abs(y) < 1)
    support = [int(np.sum(wall & (abs(z-first-i*pitch) < .68))) for i in range(template["rows"])]
    if min(support) < 5 or len(support) != len(opposite["row_support"]):
        raise ValueError(f"Check row support on {key}: {support}")
    return dict(start=start.tolist(), end=end.tolist(), pitch=pitch, first=first,
                margin=margin, quads=chain, row_support=support, panel=template)


def main(path):
    spec = json.loads(path.read_text())
    template = spec["template"]
    validate(template)
    walls = json.loads((D/spec["walls"]).read_text())["walls"]
    east = json.loads((D/spec["family"]).read_text())["faces"]
    box = json.loads((ROOT/spec["origin"]).read_text())
    points = np.loadtxt(D/spec["cloud"], delimiter=",", skiprows=1, usecols=(0,1,2))
    points -= [box["X"], box["Y"], box["z0"]]
    tree = cKDTree(points[:,:2])
    faces = {}
    for key, review in spec["review"].items():
        face = fit(walls, key, review, east[review["opposite"]], template, points, tree)
        faces[key] = face
        print(key, "margin", round(face["margin"], 3), "minimum returns", min(face["row_support"]))
    if "--check" not in sys.argv:
        with (D/spec["fit"]).open("x") as stream:
            json.dump(dict(source=spec, faces=faces, skipped={}), stream, indent=2)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
