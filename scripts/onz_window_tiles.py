"""Compare southwest panel elevations with the Warsaw z21 east-view tiles."""
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import onz_zoom as zoom
from onz_atlas import D, PATCH, rates, np, Image
from onz_windows import measure, ImageDraw


def spans():
    return json.loads((D/"ONZ_panel_z21_fit.json").read_text())["faces"]


def layouts(keys=None):
    fit = json.loads((D/"ONZ_registration.json").read_text())[1]
    matrix = np.array(fit["matrix"])
    if keys is None:
        walls = dict(json.loads((D/"ONZ_district_input.json").read_text()))
        keys = ("2015","2023")
        vertices = np.array([walls[int(key)] for key in keys])
    else:
        faces = spans()
        vertices = []
        for key in keys:
            face = faces[key]
            a,b = face["end"],face["start"]
            low = face["first"]-.89
            high = low+12*face["pitch"]
            vertices.append([[*a,low],[*b,low],[*b,high],[*a,high]])
        vertices = np.array(vertices)
    shift, _ = rates(vertices.mean(axis=1)[:,:2], fit)
    uv = matrix[0] + vertices[:,:,:2] @ matrix[1:] + vertices[:,:,2:] * shift[:,None]
    # PATCH[1] was registered to the 7 by 7 E mosaic at this XYZ origin.
    coords = (uv-PATCH[1,:2])*7/PATCH[1,2:] + [1170916,690502]
    for key, wall, corners in zip(keys, vertices, coords):
        x,y = np.floor(corners.min(axis=0)).astype(int)
        end_x,end_y = np.ceil(corners.max(axis=0)).astype(int)
        tiles = [(i,j) for i in range(x,end_x) for j in range(y,end_y)]
        quad = (corners[[3,0,1,2]] - [x,y])*256
        yield key, tiles, quad, math.dist(*wall[:2]), wall[2,2]-wall[0,2]


def fetch(missing,samples=None):
    for index, (x,y) in enumerate(missing,1):
        dest = zoom.path("E",21,x,y)
        dest.parent.mkdir(parents=True,exist_ok=True)
        for attempt in range(3):
            try:
                data = (samples or {}).get((x,y)) or zoom.read("E",21,x,y)
                if not data or zoom.validate(data) < 1:
                    raise ValueError(f"Missing or blank tile {x}/{y}")
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(1+attempt)
        # A stopped download must never leave a partial JPEG in the cache.
        temp = dest.with_suffix(".part")
        with temp.open("xb") as stream:
            stream.write(data)
        temp.rename(dest)
        print(f"{index}/{len(missing)}  {dest.name}", flush=True)
        time.sleep(.3)


def rectify(tiles, quad, width, height):
    x,y = tiles[0]
    right,bottom = tiles[-1]
    mosaic = Image.new("RGB", ((right-x+1)*256,(bottom-y+1)*256))
    for i,j in tiles:
        with Image.open(zoom.local("E",21,i,j)) as tile:
            if tile.size != (256,256):
                raise ValueError(f"Unexpected tile dimensions at {i}/{j}")
            mosaic.paste(tile, ((i-x)*256,(j-y)*256))
    size = (round(width*21.85),round(height*21.85))
    return mosaic.transform(size, Image.Transform.QUAD, tuple(quad.ravel()), Image.Resampling.BICUBIC)


def compare(plans, folder):
    records = json.loads((D/"ONZ_wall_quality.json").read_text())["records"]
    fits = json.loads((D/"ONZ_panel_west_fit.json").read_text())["faces"]
    Image.MAX_IMAGE_PIXELS = 150_000_000
    results = {}
    sheet = Image.new("RGB",(720,780))
    draw = ImageDraw.Draw(sheet)
    with Image.open(D/"ONZ_wall_quality.jpg") as atlas:
        for row, (key,tiles,quad,width,height) in enumerate(plans):
            x,y,w,h = records[key][:4]
            old = atlas.crop((x,y,x+w,y+h))
            new = rectify(tiles,quad,width,height)
            new.save(folder/f"{key}_E_z21.png")
            pitch = fits[key]["pitch"]
            results[key] = {"lidar_floor_m": pitch, "wall_size_m":[width,height]}
            for col,(label,image) in enumerate([("export",old),("z21",new)]):
                item = measure(image,width,height)
                if "floor_m" in item and abs(item["floor_m"]-pitch) > .12:
                    item["review"] = "floor spacing disagrees with LiDAR"
                    item.pop("typical_opening_m",None)
                results[key][label] = item
                print(key,label,item.get("floor_m"),item.get("review","check alignment"))
                draw.text((360*col+5,390*row+4),f"{key}  {label}",fill="white")
                sheet.paste(image.resize((360,round(360*height/width)),Image.Resampling.LANCZOS),
                            (360*col,390*row+22))
    sheet.save(folder/"comparison.jpg",quality=95)
    (folder/"measurements.json").write_text(json.dumps(results,indent=2))


def review(plans, folder):
    from onz_panel_grid import measurements
    faces = spans()
    targets = dict(width=2.409,glass_height=.997,stagger=.496)
    sheet = Image.new("RGB",(800,428))
    results = {}
    for index,(key,tiles,quad,w,h) in enumerate(plans):
        pitch = faces[key]["pitch"]
        image = rectify(tiles,quad,w,h)
        image.save(folder/f"{key}_E_z21.png")
        item = results[key] = dict(lidar_pitch=pitch,tiles=tiles,size_m=[w,h],
            quad_px=quad.tolist(),inferred=["absolute phase","balconies","end bays","colour"])
        shown = image
        for mode in ("original","registered"):
            start = time.perf_counter()
            marked = image.copy()
            try:
                fit = measurements(marked,5.75,pitch,registered=mode=="registered")
                failed = [k for k,v in targets.items() if abs(fit[k]-v)>.15]
                fit["review"] = ("outside tolerance: "+", ".join(failed) if failed
                                 else "inspect pane count, alignment and false positives")
                if key in ("2002","2008") and fit["rows"] != 12:
                    fit["review"] += " | check row extent against 12 modelled floors"
                marked.save(folder/f"{key}_{mode}.png")
                shown = marked
            except ValueError as exc:
                fit = dict(review=str(exc))
            fit["seconds"] = round(time.perf_counter()-start,3)
            item[mode] = fit
            print(key,mode,*(round(fit[k],3) for k in ("matches","rows","columns",
                  "width","glass_height","stagger") if k in fit),fit["review"])
        shown.thumbnail((400,400),Image.Resampling.LANCZOS)
        sheet.paste(shown,(400*index,25))
        ImageDraw.Draw(sheet).text((400*index+4,5),key+" E z21",fill="white")
    sheet.save(folder/"review.jpg",quality=94)
    (folder/"measurements.json").write_text(json.dumps(results,indent=2))


def sw12():
    plans = list(layouts(("2002","2008")))
    missing = sorted({(x,y) for _,tiles,*_ in plans for x,y in tiles
                      if not zoom.local("E",21,x,y)})
    if len(missing)>40:
        raise ValueError("Check registration before expanding the 40-tile area")
    if missing:
        print(f"Warsaw E z21: {len(missing)} new tiles, about 0.3 MB, typically 15-45 seconds.")
        if input("Probe and download? [y/N] ").strip().lower() not in ("y","yes","t","tak"):
            return
        samples = {}
        for (_,tiles,quad,*_),xy in zip(plans,[(-302.2,-214.31),(-243.93,-201.01)]):
            center = tuple(np.array(tiles[0])+np.floor(quad.mean(axis=0)/256).astype(int))
            if zoom.tile(*xy,21)!=center:
                raise ValueError("Probe outside expected wall centre")
            _,x,y,data = zoom.probe("E",*xy,zoom=21)
            samples[x,y] = data
            time.sleep(.3)
        fetch(missing,samples)
    folder = D/time.strftime("ONZ_SW12_z21_%Y%m%d_%H%M%S")
    folder.mkdir()
    review(plans,folder)
    print("Saved",folder)


def main():
    if sys.argv[1:]==["--sw12"]:
        return sw12()
    plans = list(layouts())
    missing = sorted({(x,y) for _,tiles,*_ in plans for x,y in tiles
                      if not zoom.local("E",21,x,y)})
    if len(missing) > 28:
        raise ValueError("Check registration before expanding the 28-tile area")
    if missing:
        print(f"Warsaw E z21: {len(missing)} new tiles, about 0.2 MB, typically 10-30 seconds.")
        if input("Download and compare? [y/N] ").strip().lower() not in ("y","yes","t","tak"):
            return
        fetch(missing)
    folder = D/time.strftime("ONZ_windows_z21_%Y%m%d_%H%M%S")
    folder.mkdir()
    compare(plans,folder)
    print("Saved", folder)


if __name__ == "__main__":
    main()
