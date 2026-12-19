"""Prepare local Warsaw imagery, terrain and building footprints for an ONZ still."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

QGIS_BIN = Path(sys.executable).parents[2] / "bin"
DLL_DIR = os.add_dll_directory(str(QGIS_BIN))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
from osgeo import gdal, ogr
from PIL import Image
from scipy.ndimage import distance_transform_edt, find_objects, gaussian_filter

from onz_run import available_gib
from road_tiles import DB, ROOT, terrain

WORK = ROOT / "data/work/onz"
BOUNDS = (-1050, -450, 1550, 1450)
STEP = 10
CORE = 350


def extent(origin, bounds):
    x, y = origin
    west, south, east, north = bounds
    return x + west, y + south, x + east, y + north


def rectangle(bounds):
    w, s, e, n = bounds
    return ogr.CreateGeometryFromWkt(f"POLYGON (({w} {s},{e} {s},{e} {n},{w} {n},{w} {s}))")


def footprint_parts(shape, origin):
    kind = shape.GetGeometryName()
    if kind == "POLYGON":
        if shape.GetArea() >= 4:
            yield [
                [[round(p[0] - origin[0], 3), round(p[1] - origin[1], 3)]
                 for p in ring.GetPoints()[:-1]]
                for ring in shape
            ]
    elif kind in {"MULTIPOLYGON", "GEOMETRYCOLLECTION"}:
        for part in shape:
            yield from footprint_parts(part, origin)


def read_buildings(origin):
    region = rectangle(extent(origin, BOUNDS))
    core = rectangle(extent(origin, (-CORE, -CORE, CORE, CORE)))
    source = ogr.Open(str(next(DB.glob("*__OT_BUBD_A.gpkg"))))
    layer = source.GetLayer()
    if layer.GetSpatialRef().GetAuthorityCode(None) != "2180":
        raise ValueError("Expected EPSG:2180 building footprints")
    layer.SetSpatialFilter(region)
    buildings = []
    for feature in layer:
        if feature["KATEGORIAISTNIENIA"] == "zniszczony":
            continue
        shape = feature.GetGeometryRef()
        if shape is None or core.Contains(shape):
            continue
        if not shape.IsValid():
            shape = shape.MakeValid()
        if region.Contains(shape) and not core.Intersects(shape):
            outside = shape
        else:
            outside = shape.Intersection(region).Difference(core)
        parts = list(footprint_parts(outside, origin))
        if parts:
            buildings.append([feature.GetFID(), max(1, feature["LICZBAKONDYGNACJI"] or 1), parts])
    return buildings


def photograph(origin, output):
    w, s, e, n = extent(origin, BOUNDS)
    gdal.SetCacheMax(96 * 2**20)
    raster = gdal.Translate(
        "", str(WORK / "ortho.vrt"), format="MEM", projWin=(w, n, e, s),
        width=2 * (e - w), height=2 * (n - s), resampleAlg="average",
    )
    rgb = np.moveaxis(raster.ReadAsArray(), 0, -1)
    missing = np.all(rgb == 0, axis=-1)
    coverage = 1 - missing.mean()
    if coverage < 0.99:
        raise ValueError(f"Orthophoto coverage {coverage:.2%} is incomplete")
    if missing.any():
        rows, cols = np.nonzero(missing)
        indices = distance_transform_edt(missing, return_distances=False, return_indices=True)
        rgb[rows, cols] = rgb[indices[0, rows, cols], indices[1, rows, cols]]
    Image.fromarray(rgb).save(output, quality=95, subsampling=0)
    return round(coverage * 100, 2)


def classified_raster(origin, classification, step, statistic, padding):
    w, s, e, n = extent(origin, BOUNDS)
    datum = json.loads((WORK / "box.json").read_text())["z0"]
    with tempfile.TemporaryDirectory() as temp:
        raster_path = Path(temp) / "classified.tif"
        pipeline = [
            {"type": "readers.las", "filename": str(ROOT / "data/raw/lidar_2025_onz/*.laz")},
            {"type": "filters.range", "limits": f"Classification[{classification}:{classification}]"},
            {"type": "writers.gdal", "filename": str(raster_path), "resolution": step,
             "radius": step * (1.7 if padding else .8), "output_type": statistic,
             "dimension": "Z", "override_srs": "EPSG:2180"},
        ]
        result = subprocess.run(
            [QGIS_BIN / "pdal.exe", "pipeline", "--stdin", "--stream"],
            input=json.dumps({"pipeline": pipeline}), text=True, capture_output=True,
        )
        if result.returncode:
            raise RuntimeError(result.stderr.strip())
        if result.stderr.strip():
            print(result.stderr.strip(), flush=True)
        raster = gdal.Warp(
            "", str(raster_path), format="MEM",
            outputBounds=(w - padding, s - padding, e + padding, n + padding),
            xRes=step, yRes=step, resampleAlg="bilinear" if padding else "near",
        )
        return raster.ReadAsArray() - datum


def coarse_ground(origin, height):
    w, s, e, n = extent(origin, BOUNDS)
    z = classified_raster(origin, 2, STEP, "idw", STEP / 2)[::-1]
    observed = z > -100
    if not observed.any():
        raise ValueError("No classified ground in context extent")
    indices = distance_transform_edt(~observed, return_distances=False, return_indices=True)
    z = gaussian_filter(z[tuple(indices)], 1)
    x, y = np.meshgrid(np.arange(w, e + 1, STEP) - origin[0],
                       np.arange(s, n + 1, STEP) - origin[1])
    distance = np.maximum(np.abs(x), np.abs(y)) - CORE
    edge = height(np.clip(np.column_stack((x.ravel(), y.ravel())), -CORE, CORE)).reshape(z.shape)
    weight = np.clip(distance / 60, 0, 1)
    z = weight * z + (1 - weight) * edge
    return z.round(3).tolist(), round(observed.mean() * 100, 1)


def refine(manifest, tag):
    """Use classified points to estimate a main roof level for covered footprints."""
    data = json.loads(manifest.read_text(encoding="utf-8"))
    target = manifest.parent / f"{tag}_data.json"
    if target.exists():
        raise FileExistsError(target)
    roofs = classified_raster(data["origin"], 6, 2, "max", 0)
    layers = ogr.GetDriverByName("Memory").CreateDataSource("footprints")
    layer = layers.CreateLayer("ids", geom_type=ogr.wkbMultiPolygon)
    layer.CreateField(ogr.FieldDefn("building", ogr.OFTInteger))
    for label, (_, _, parts) in enumerate(data["buildings"], 1):
        footprint = ogr.Geometry(ogr.wkbMultiPolygon)
        for rings in parts:
            face = ogr.Geometry(ogr.wkbPolygon)
            for ring in rings:
                outline = ogr.Geometry(ogr.wkbLinearRing)
                for x, y in ring:
                    outline.AddPoint_2D(x, y)
                outline.CloseRings()
                face.AddGeometry(outline)
            footprint.AddGeometry(face)
        record = ogr.Feature(layer.GetLayerDefn())
        record["building"] = label
        record.SetGeometry(footprint)
        layer.CreateFeature(record)
    w, s, e, n = data["bounds"]
    labels = gdal.GetDriverByName("MEM").Create("", roofs.shape[1], roofs.shape[0], 1, gdal.GDT_UInt16)
    labels.SetGeoTransform((w, 2, 0, n, 0, -2))
    gdal.RasterizeLayer(labels, [1], layer, options=["ATTRIBUTE=building"])
    mask = labels.ReadAsArray().astype(np.int32)
    ground = np.asarray(data["terrain"])
    changed = 0
    for label, chip in enumerate(find_objects(mask, max_label=len(data["buildings"])), 1):
        if chip is None:
            continue
        values = roofs[chip][mask[chip] == label]
        returns = values[values > -100]
        if len(returns) < max(4, .45 * len(values)):
            continue
        row, col = ((axis.start + axis.stop - 1) / 2 for axis in chip)
        below = ground[round((n - 2 * row - s) / STEP), round(2 * col / STEP)]
        level = float(np.percentile(returns, 65))
        if 2.5 <= level - below <= 300:
            data["buildings"][label - 1].append(round(level, 2))
            changed += 1
    data["lidar_roof_levels"] = changed
    target.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print(f"{changed} of {len(data['buildings'])} context footprints have LiDAR roof levels. "
          f"{target.relative_to(ROOT)}", flush=True)


def main(tag, source=None):
    if available_gib() < 5.75:
        raise RuntimeError("Need at least 5.75 GiB free before preparing context")
    out = ROOT / "output/diagnostics"
    gdal.UseExceptions()
    ogr.UseExceptions()
    if source:
        refine(out / f"{source}_data.json", tag)
        return
    photo = out / f"{tag}_ortho.jpg"
    manifest = out / f"{tag}_data.json"
    if photo.exists() or manifest.exists():
        raise FileExistsError("Choose a fresh context data name")
    origin, height = terrain("onz")
    ground, measured = coarse_ground(origin, height)
    buildings = read_buildings(origin)
    coverage = photograph(origin, photo)
    manifest.write_text(json.dumps({
        "origin": origin, "bounds": BOUNDS, "step": STEP, "core": CORE,
        "terrain": ground, "buildings": buildings, "photo": photo.name,
        "photo_coverage_percent": coverage, "ground_observed_percent": measured,
    }, separators=(",", ":")), encoding="utf-8")
    print(f"{len(buildings)} surrounding footprints, {coverage}% imagery coverage, "
          f"{measured}% grid with local ground returns. {manifest.relative_to(ROOT)}", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
