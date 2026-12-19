"""Local photo registration experiment for ONZ_pair_v3. Run with QGIS Python -B -I."""
import json
import os
from pathlib import Path
import re
import sys

if os.name == "nt":
    dll_dir = os.add_dll_directory(str(Path(sys.executable).parents[2] / "bin"))

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter1d

OUT = Path(__file__).resolve().parents[1] / "output" / "diagnostics"
SOURCE = "ONZ_pair_v3"
PAIRS = [
    ("WFC_ONZ_E.png", ["WFC"]),
    ("Q22_ONZ_E.png", ["Q22"]),
    ("Q22_ONZ_W.png", ["Q22 | southeast", "Q22 | northeast"]),
]
RADIUS = 64
STEP = 2
SAMPLES = 220


def search(gradient, endpoints):
    """Scan independent endpoint shifts along x. Transpose inputs for y."""
    t = np.linspace(.05, .95, SAMPLES)
    a, b = endpoints
    x, y = np.rint(a[:, None]*(1-t) + b[:, None]*t).astype(int)
    if (x.min() < RADIUS or x.max()+RADIUS >= gradient.shape[1]
            or y.min() < 0 or y.max() >= gradient.shape[0]):
        raise ValueError("Search would extend beyond the source tile")
    profiles = gradient[y[:, None], x[:, None] + np.arange(-RADIUS, RADIUS+1)]
    grid = np.arange(-RADIUS, RADIUS+1, STEP)
    shifts = np.stack(np.meshgrid(grid, grid), axis=-1).reshape(-1, 2)
    offsets = np.rint(shifts[:, :1]*(1-t) + shifts[:, 1:]*t).astype(int)
    values = profiles[np.arange(SAMPLES), RADIUS + offsets]
    means = values.mean(axis=1)
    best = means.argmax()
    delta = shifts - shifts[best]
    # Look for a distinct, nearly as strong edge on either side, e.g. windows.
    separate = (delta >= 16).all(axis=1) | (delta <= -16).all(axis=1)
    rival = np.where(separate, means, -1).argmax()
    baseline = np.flatnonzero((shifts == 0).all(axis=1))[0]
    # Alternate ten contiguous bands. Test each winner only on the other bands.
    mask = (np.arange(SAMPLES)*10 // SAMPLES) % 2 == 0
    folds = []
    for train in (mask, ~mask):
        winner = values[:, train].mean(axis=1).argmax()
        folds.append(dict(offset=shifts[winner].tolist(),
                          control=float(values[baseline, ~train].mean()),
                          proposed=float(values[winner, ~train].mean())))
    failures = []
    if np.max(abs(shifts[best])) > 40:
        failures.append("large shift")
    if means[rival] >= .85*means[best]:
        failures.append("competing edge")
    winners = np.array([f["offset"] for f in folds] + [shifts[best].tolist()])
    if np.ptp(winners, axis=0).max() > 8:
        failures.append("unstable across bands")
    if any(f["proposed"] < max(.4, 1.10*f["control"]) for f in folds):
        failures.append("weak held-out evidence")
    return dict(offset=shifts[best].tolist(), score=float(means[best]),
                competitor=shifts[rival].tolist(), competitor_score=float(means[rival]),
                folds=folds, failures=failures)


def analyse(planes):
    results = {}
    for tile, names in PAIRS:
        with Image.open(OUT / tile) as im:
            gray = np.asarray(im.convert("RGB"), dtype=float).mean(axis=2)
        p = planes[names[0]]
        origin = p["window"][:2]
        assert gray.shape[::-1] == tuple(p["window"][2:])
        # Compress contrast so one bright obstruction cannot dominate a line.
        gx, gy = [np.log1p(abs(gaussian_filter1d(img, 3., axis=1, order=1)))
                  for img in (gray, gray.T)]
        cache = {}
        for name in names:
            assert planes[name]["window"] == p["window"]
            quad = np.array(planes[name]["quad"], float)
            refined = quad.copy()
            sides = {}
            for label, i, j in [("left", 0, 3), ("right", 1, 2)]:
                endpoints = quad[[i, j]] - origin
                key = tuple(endpoints.ravel())
                if key not in cache:
                    cache[key] = search(gx, endpoints)
                result = sides[label] = cache[key]
                if not result["failures"]:
                    refined[[i, j], 0] += result["offset"]
            # Photo heights are calibration levels. An image edge by itself
            # cannot establish whether a roof or ledge is at the same height.
            for label, i, j in [("top", 0, 1), ("bottom", 3, 2)]:
                sides[label] = search(gy, (quad[[i, j]] - origin)[:, ::-1])
                sides[label]["failures"].append("height locked")
            assert np.all(refined[[1, 2], 0] > refined[[0, 3], 0])
            results[name] = dict(control=quad.tolist(), quad=refined.tolist(), sides=sides)
            planes[name]["quad"] = refined.tolist()
    se, ne = (np.array(results[n]["quad"]) for n in PAIRS[-1][1])
    assert np.array_equal(se[[1, 2]], ne[[0, 3]])
    return results


def comparison(planes, results):
    """Straighten the area around each control edge for a same-scale comparison."""
    chart = Image.new("RGB", (1176, 696), "#101922")
    draw = ImageDraw.Draw(chart)
    fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    try:
        title = ImageFont.truetype(str(fonts / "segoeuib.ttf"), 21)
        font = ImageFont.truetype(str(fonts / "segoeui.ttf"), 16)
    except (ImportError, OSError):
        title = font = ImageFont.load_default()
    draw.text((20, 10), "ONZ   /   Vertical photo edges", "white", title)
    draw.text((478, 14), "Original", "#ffcb59", font)
    draw.text((584, 14), "Accepted shift", "#4ff6ee", font)
    draw.text((793, 14), "Offsets in source pixels, top / bottom", "#bacdda", font)
    col = 0
    for tile, names in PAIRS:
        with Image.open(OUT / tile) as im:
            rgb = np.asarray(im.convert("RGB"))
        for n, name in enumerate(names):
            entry = results[name]
            quad = np.array(entry["control"]) - planes[name]["window"][:2]
            for label, i, j in [("left", 0, 3), ("right", 1, 2)]:
                if n and label == "left":
                    continue
                x0 = 20 + 164*col
                col += 1
                heading = ("WFC west" if name == "WFC" else
                           "Q22 west" if name == "Q22" else "Q22 east")
                side = "seam" if len(names) == 2 and n == 0 and i == 1 else label
                draw.text((x0, 57), heading+" / "+side, "white", font)
                a, b = quad[[i, j]]
                x, y = np.rint(np.linspace(a, b, 548)).astype(int).T
                strip = rgb[y[:, None], x[:, None] + np.arange(-76, 76)]
                chart.paste(Image.fromarray(strip), (x0, 88))
                edge = entry["sides"][label]
                keep = bool(edge["failures"])
                da, db = edge["offset"]
                for row in range(0, 540, 36):
                    draw.line((x0+76, 88+row, x0+76, 105+row), "#ffcb59", 2)
                    if not keep:
                        dx = round(da+(db-da)*(row+9)/547)
                        draw.line((x0+76+dx, 88+row, x0+76+dx, 105+row), "#4ff6ee", 2)
                draw.text((x0, 647), "Unchanged" if keep else f"{da:+d} / {db:+d}",
                          "#ffcb59" if keep else "#4ff6ee", font)
    return chart


def main(tag):
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", tag):
        raise ValueError("Use a new filename prefix")
    report, picture, geometry = [OUT / (tag + suffix) for suffix in
                                 ("_report.json", "_edges.png", "_geometry.json")]
    for path in (report, picture, geometry):
        if path.exists():
            raise FileExistsError(path)
    doc = json.loads((OUT / (SOURCE + "_geometry.json")).read_text())
    planes = doc["stats"]["planes"]
    results = analyse(planes)
    chart = comparison(planes, results)
    for name, result in results.items():
        for label in ("left", "right"):
            side = result["sides"][label]
            print(name, label, side["offset"], ", ".join(side["failures"]) or "accepted")
    with report.open("x") as f:
        json.dump(dict(source=SOURCE, score="mean log(1 + absolute Gaussian derivative), sigma 3 px",
                       planes=results), f, indent=2)
    with picture.open("xb") as f:
        chart.save(f, "PNG")
    with geometry.open("x") as f:
        json.dump(doc, f, separators=(",", ":"))


if __name__ == "__main__":
    main(sys.argv[1])
