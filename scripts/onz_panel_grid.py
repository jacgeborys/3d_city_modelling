"""Fit a staggered three-light panel family to the rectified Warsaw E z21 crops."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from onz_windows import D, Image, ImageDraw, np
from scipy.signal import fftconvolve
from scipy.ndimage import gaussian_filter, uniform_filter, maximum_filter


def detect(gray):
    # A local correlation filter for three dark lights separated by bright mullions.
    y, x = np.mgrid[-13:14, -29:30]
    lights = (abs(y)<11) & (abs(x)<26) & (abs((x+9)%18-9)<8)
    kernel = gaussian_filter(lights.astype(float), .8)
    kernel = kernel.mean()-kernel
    size = kernel.shape
    var = uniform_filter(gray**2,size)-uniform_filter(gray,size)**2
    score = fftconvolve(gray,kernel,mode="same")/np.sqrt(np.maximum(var,64)*kernel.size*(kernel**2).sum())
    score[:13] = score[-13:] = 0
    score[:,:29] = score[:,-29:] = 0
    y,x = np.where((score==maximum_filter(score,(33,69))) & (score>.43))
    return np.column_stack((x,y))


def lattice(points):
    # Use two-storey repeats for the initial scale so the zigzag cancels.
    x,y = points.T
    dx = x[:,None]-x
    dy = y[:,None]-y
    repeats = dy[(abs(dx)<9) & (dy>105) & (dy<132)]
    if len(repeats) < 10:
        raise ValueError("Insufficient two-storey support")
    pitch = np.median(repeats)/2
    col = np.rint(x/126)
    row = np.rint((y-26+col*3)/pitch)
    design = np.column_stack((np.ones(len(x)),col,row,row%2,row*col,row**2))
    keep = (abs(x-126*col)<32) & (abs(y-26+3*col-row*pitch)<14)
    for tolerance in (16,8,4,3):
        model = np.linalg.lstsq(design[keep],points[keep],rcond=None)[0]
        keep = np.linalg.norm(design@model-points,axis=1)<tolerance
    if keep.sum()<24 or len(set(col[keep]))<4 or len(set(row[keep]))<6:
        raise ValueError("Insufficient rows or columns for a panel fit")
    return model, points[keep], row[keep], col[keep]


def registered_lattice(points, bay, floor, ppm):
    """Estimate both axes from repeats, then vote for origin and row parity."""
    dx,dy = (points[:,None]-points).T
    along = (abs(dx-bay*ppm)<.08*bay*ppm) & (abs(dy)<.16*floor*ppm)
    # Oblique projection compresses vertical scale by up to 13% on SW 1.
    # Allow 15% for the two-floor seed only. Keep final residual checks tight.
    vertical = (abs(dx)<.09*bay*ppm) & (abs(dy-2*floor*ppm)<.30*floor*ppm)
    if min(along.sum(),vertical.sum())<10:
        raise ValueError("Insufficient horizontal or two-storey repeats")
    axes = np.array([[np.median(dx[m]),np.median(dy[m])] for m in (along,vertical)])
    axes[1] /= 2
    coords = points @ np.linalg.inv(axes)
    best = 0
    for origin in coords:
        offsets = coords-origin
        indices = np.rint(offsets)
        residual = (offsets-indices)@axes
        for sign in (-1,1):
            errors = residual.copy()
            errors[:,0] -= sign*.5*ppm*(indices[:,1]%2)
            mask = np.linalg.norm(errors,axis=1)<.45*ppm
            if mask.sum()>best:
                best = mask.sum()
                keep = mask
                col,row = indices.T
    if best<15:
        raise ValueError("No consistent staggered grid")
    design = np.column_stack((np.ones(len(row)),col,row,row%2,row*col,row**2))
    for tolerance in (8,4,3):
        model,_,rank,_ = np.linalg.lstsq(design[keep],points[keep],rcond=None)
        if rank<6:
            raise ValueError("Underdetermined grid")
        keep = np.linalg.norm(design@model-points,axis=1)<tolerance*ppm/21.85
    if keep.sum()<24 or len(set(col[keep]))<4 or len(set(row[keep]))<6:
        raise ValueError("Insufficient rows or columns for a panel fit")
    return model,points[keep],row[keep],col[keep]


def measurements(image, bay, floor, registered=False):
    gray = np.asarray(image.convert("L"),dtype=float)
    points = detect(gray)
    model, good, rows, cols = registered_lattice(points,bay,floor,21.85) if registered else lattice(points)
    samples = [gray[y-20:y+21,x-34:x+35] for x,y in good
               if min(y,image.height-y)>20 and min(x,image.width-x)>34]
    patch = np.median(samples,axis=0)
    # Median edge positions suppress reflections, curtains and occluded balconies.
    across = np.gradient(patch[14:27].mean(0))
    down = np.gradient(patch[:,10:59].mean(1))
    edges = [i+np.argmin(across[i:i+10]) for i in (5,22,41)]
    ends = [i+np.argmax(across[i:i+10]) for i in (18,36,54)]
    if any(across[i]>-10 for i in edges) or any(across[i]<10 for i in ends):
        raise ValueError("Unclear mullions")
    spacing = np.mean(np.diff((np.array(edges)+ends)/2))
    glass_h = 26+np.argmax(down[26:36]) - (5+np.argmin(down[5:15]))
    sx = (model[1,0]+model[4,0]*np.median(rows))/bay
    sy = (model[2,1]+model[4,1]*np.median(cols)+2*model[5,1]*np.median(rows))/floor
    if not (19<sx<25 and 18<sy<25 and 15<spacing<21 and 16<glass_h<27):
        raise ValueError("Review crop scale and opening edges")
    draw = ImageDraw.Draw(image)
    for x,y in good:
        draw.rectangle((x-1.5*spacing,y-glass_h/2,x+1.5*spacing,y+glass_h/2),outline="cyan",width=2)
    return dict(matches=len(good), rows=len(set(rows)), columns=len(set(cols)),
                width=3*spacing/sx, glass_height=glass_h/sy,
                stagger=abs(model[3,0])/sx, pixels_per_m=[sx,sy])


def main(folder, tag):
    spec = json.loads(Path(__file__).with_name("onz_panel_west.json").read_text())
    old = json.loads((D/spec["fit"]).read_text())["faces"]
    panel = spec["template"]
    results = {}
    sheet = Image.new("RGB",(680,260))
    for index,key in enumerate(("2015","2023")):
        path = folder/(key+"_E_z21.png")
        image = Image.open(path).convert("RGB")
        spec["review"][key]["photo"] = str(path.relative_to(D))
        results[key] = measurements(image,panel["bay"],old[key]["pitch"])
        sheet.paste(image.crop((80,45,420,305)),(340*index,0))
        print(key, results[key]["matches"], *(round(results[key][k],3) for k in ("width","glass_height","stagger")))
    def shared(name):
        values = [fit[name] for fit in results.values()]
        if abs(values[0]-values[1])>.15:
            raise ValueError("Incompatible panel measurements: "+name)
        return round(float(np.mean(values)),3)

    width = shared("width")
    height = shared("glass_height")+.12
    panel["openings"] = {"wide":dict(width=width, height=height, sill=1.47, lights=[width/3]*3)}
    panel["courses"] = [[["wide",round(1.63+sign*shared("stagger")/2,3)]] for sign in (-1,1)]
    panel["z21"] = results
    spec.pop("reuse")
    spec["fit"] = tag+"_fit.json"
    spec["evidence"] = "E z21 three-light groups, SW 3 and SW 4. LiDAR storeys and 5.75 m family bay."
    spec["estimates"] = "SW 1 and SW 2 transferred. Outer frames, absolute phase, balcony shapes, colours and depth inferred."
    manifest = D/(tag+"_manifest.json")
    sheet_path = D/(tag+"_matches.jpg")
    if manifest.exists() or sheet_path.exists() or (D/spec["fit"]).exists():
        raise FileExistsError(tag)
    with sheet_path.open("xb") as stream:
        sheet.save(stream,"JPEG",quality=95)
    with manifest.open("x") as stream:
        json.dump(spec,stream,indent=2)


if __name__=="__main__":
    main(D/sys.argv[1],sys.argv[2])
