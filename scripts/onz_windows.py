"""Screen rectified ONZ photos for repeated dark openings. No scene edits."""
import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wfc_grid import D, rectified_wall, Image, ImageDraw, np, find_peaks
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree


def recurring_columns(group):
    clusters = []
    while len(group) >= 4:
        x = group[:,1] + group[:,3]/2
        tree = cKDTree(x[:,None])
        support = tree.query_ball_point(x[:,None], .42, return_length=True)
        mask = abs(x-x[support.argmax()]) <= .42
        if mask.sum() < 4:
            break
        rows = np.unique(group[mask,0])
        if len(rows) >= 4:
            clusters.append(dict(x_m=round(float(np.median(x[mask])),3), rows=len(rows)))
        group = group[~mask]
    return sorted(clusters, key=lambda c: c["x_m"])


def bands(profile, scale, separation):
    # Measure local half-prominence at both edges, including fractional pixels.
    smooth = gaussian_filter(profile, .105 * scale)
    dark = gaussian_filter(smooth, 2 * scale) - smooth
    peaks, props = find_peaks(dark, distance=separation * scale, prominence=4,
                              width=.44 * scale, wlen=round(6 * scale))
    return list(zip(peaks, props["left_ips"], props["right_ips"]))


def measure(image, width, height):
    sx, sy = image.width / width, image.height / height
    gray = np.asarray(image.convert("L"), dtype=float)
    rows = bands(gray.mean(axis=1), sy, 2.15)
    if len(rows) < 4:
        return {"review": "few rows"}
    gaps = np.diff([r[0] for r in rows]) / sy
    pitch = float(np.median(gaps))
    regular = abs(gaps - pitch) < .16 * pitch
    if not 2.4 < pitch < 4.6 or regular.mean() < .65:
        return {"review": "irregular floors"}
    cells = []
    for row, (y, top, bottom) in enumerate(rows):
        if not regular[max(0,row-1):row+1].any():
            continue
        strip = gray[round(top):round(bottom)]
        for x, left, right in bands(strip.mean(axis=0), sx, .85):
            if not .63 < (right-left)/sx < 4.2:
                continue
            # Confirm vertical contrast independently within each opening.
            half = max(1, round((right-left)*.29))
            pad = round(sy*pitch*.85)
            lo = max(0, y-pad)
            column = gray[lo:y+pad, max(0,x-half):x+half+1].mean(axis=1)
            for cy, a, b in bands(column, sy, 1.65):
                if abs(cy+lo-y) > .42*sy or not .72 < (b-a)/sy < min(2.85, .86*pitch):
                    continue
                cells.append((row, left/sx, height-(lo+b)/sy, (right-left)/sx, (b-a)/sy))
                break
    result = {"floor_m": round(pitch,3), "regularity": round(float(regular.mean()),2)}
    if len(cells) < 12:
        return dict(result, review="few confirmed openings")
    # A size must recur on several distinct floors. Keep narrow and wide
    # types separate instead of forcing all observations to the same width.
    data = np.array(cells)
    available = np.ones(len(data), dtype=bool)
    types = []
    for _ in range(4):
        if available.sum() < 8:
            break
        sizes = data[available,3:]
        tree = cKDTree(sizes)
        support = tree.query_ball_point(sizes, .24, return_length=True)
        seed = sizes[support.argmax()]
        match = available & (np.linalg.norm(data[:,3:]-seed, axis=1) <= .24)
        if match.sum() < 8:
            break
        available[match] = False
        group = data[match]
        floors = np.unique(group[:,0])
        if len(floors) < 4:
            continue
        w, h = np.median(group[:,3:], axis=0)
        types.append(dict(width_m=round(w,3), height_m=round(h,3), floors=len(floors),
                          columns=recurring_columns(group),
                          samples=group.round(3).tolist()))
    retained = sum(len(t["samples"]) for t in types)
    result.update(types=types, detected=len(cells), retained=retained)
    if retained < max(12, .5*len(cells)):
        result["review"] = "inconsistent dimensions"
        return result
    repeated = [t for t in types if len(t["columns"]) >= 2]
    if not repeated:
        return dict(result, review="no recurring type in two columns")
    if len(repeated) > 1:
        widths = [t["width_m"] for t in repeated]
        heights = [t["height_m"] for t in repeated]
        if max(widths)-min(widths) > .3 or max(heights)-min(heights) > .3:
            return dict(result, review="multiple opening types")
    columns = bands(gray.mean(axis=0), sx, 1.15)
    if len(columns) < 3:
        return dict(result, review="weak vertical alignment")
    centres = np.array([x/sx for x,_,_ in columns])
    detected = data[:,1] + data[:,3]/2
    matches = abs(centres[:,None]-detected) < .38
    stable = np.array([len(np.unique(data[m,0])) >= 4 for m in matches])
    if stable.sum() < 3 or matches[stable].any(axis=0).mean() < .6:
        return dict(result, review="staggered or poorly aligned")
    # Pool across the whole wall to suppress isolated reflections. Only
    # report one common opening when both axes have consistent dimensions.
    widths = np.array([(b-a)/sx for _,a,b in columns])[stable]
    heights = np.array([(b-a)/sy for _,a,b in rows])
    for values in (widths, heights):
        if np.percentile(abs(values-np.median(values)),75) > .3:
            return dict(result, review="mixed opening sizes")
    result["typical_opening_m"] = [round(float(np.median(v)),3) for v in (widths,heights)]
    result["column_centres_m"] = centres[stable].round(3).tolist()
    return result


def scan():
    rect, _, bottom, top, width, _ = rectified_wall()
    yield "WFC", Image.fromarray(rect), width, top-bottom
    records = json.loads((D/"ONZ_wall_quality.json").read_text())["records"]
    Image.MAX_IMAGE_PIXELS = 150_000_000
    with Image.open(D/"ONZ_wall_quality.jpg") as atlas:
        for key, (a,b,c,_) in json.loads((D/"ONZ_district_input.json").read_text()):
            width, height = math.dist(a,b), c[2]-a[2]
            if width < 10 or height < 12 or height > 60:
                continue
            x,y,w,h,view,visible,cosine,risk = records[str(key)]
            if view == "-" or visible != 1 or cosine < .68:
                continue
            yield str(key), atlas.crop((x,y,x+w,y+h)), width, height


def main(tag):
    dest = D/(tag+".json")
    sheet = D/(tag+".jpg")
    if dest.exists() or sheet.exists():
        raise FileExistsError(tag)
    results = {}
    previews = []
    pitches = {}
    for filename in ["ONZ_slabs_fit_v2.json", "ONZ_panel_west_fit.json"]:
        path = D/filename
        if path.exists():
            for key, fit in json.loads(path.read_text())["faces"].items():
                pitches[key] = fit["pitch"]
    for key, image, width, height in scan():
        item = measure(image, width, height)
        if key in pitches:
            item["lidar_floor_m"] = round(pitches[key],3)
            if "floor_m" in item and abs(item["floor_m"]-pitches[key]) > .12:
                item["review"] = "floor spacing disagrees with LiDAR"
                item.pop("typical_opening_m", None)
        item["wall_size_m"] = [round(width,3), round(height,3)]
        results[key] = item
        if not any(len(t["columns"]) >= 2 for t in item.get("types",[])):
            continue
        draw = ImageDraw.Draw(image)
        for kind, color in zip(item["types"], ["cyan","yellow","lime","orange"]):
            if len(kind["columns"]) < 2:
                continue
            for _, x, y, w, h in kind["samples"]:
                draw.rectangle((x/width*image.width, (1-(y+h)/height)*image.height,
                                (x+w)/width*image.width, (1-y/height)*image.height), outline=color)
        x = round(next(t["columns"][0]["x_m"] for t in item["types"]
                       if len(t["columns"]) >= 2)/width*image.width)
        x = max(0,min(image.width-242,x-50))
        y = max(0, (image.height-162)//2)
        tile = image.crop((x,y,min(image.width,x+242),min(image.height,y+162)))
        label = ImageDraw.Draw(tile)
        label.rectangle((0,0,36,14),fill="black")
        label.text((3,2),key,fill="white")
        previews.append(tile)
    report = dict(units="metres from lower left of rectified wall, row index from top",
                  source="ONZ_wall_quality.jpg fully visible walls. WFC is a separate control.",
                  usage="Photo estimates only. Review all candidates against the source before modelling.",
                  sample_fields=["row","x","z","width","height"], walls=results)
    with dest.open("x") as stream:
        json.dump(report,stream,indent=2)
    if previews:
        grid = Image.new("RGB",(726,162*math.ceil(len(previews)/3)))
        for i, tile in enumerate(previews):
            grid.paste(tile,(242*(i%3),162*(i//3)))
        with sheet.open("xb") as stream:
            grid.save(stream,"JPEG",quality=92)
    print(len(results)-1, "survey walls,", len(previews), "review crops including control,",
          sum("review" not in v for k,v in results.items() if k!="WFC"), "uniform grids")
    for key in ["WFC","1644","2015","2023"]:
        item = results.get(key,{})
        print(key, item.get("floor_m"), item.get("review"), item.get("typical_opening_m"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    main(parser.parse_args().tag)
