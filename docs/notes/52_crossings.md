# Obozowa and Most Gdański · 31 December 2026

The previous screen identified three steep changes in the source bridge lines. Same-camera controls from v7 are in `output/audit52/*_after_v7_Control52.png`. Compare each repaired site in `*_pair.jpg` with v7 on the left and v8 on the right.

## Evidence and decisions

The [Warsaw municipal WMS](https://wms.um.warszawa.pl/serwis?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetCapabilities) supplied three small 2021 photoplan crops. Each is a 1250 × 1000 JPEG from RASTER_FOTOPLAN_2021, WMS 1.1.1, EPSG:2180. Each covers 500 × 400 m around the local centres below, offset by (636409, 487105) metres. See `output/audit52/*2021.jpg`. The rotated reference sheet shows the sites in table order. The photoplan and local OpenStreetMap lines inform the horizontal alignment. Heights use deck samples and the modeled terrain.

| Span | Local centre | Decision |
|---|---|---|
| 150 | −2810, 1460 | At Obozowa the model dropped the arterial onto the street and tracks below. Connect the two embankments with a 340 m curved approach, three lanes each way. |
| 151 | 1010, 3263 | At the east end of Most Gdański the upper roads diverge around a lower tram corridor. Rebuild 190 m including the eastbound widening. Keep the parallel railway bridge. |
| 224 | 1990, 60 | The Poniatowski approach already follows the custom profile in city_river. The control confirms a continuous viaduct. Preserve it. |

Intermediate grades, supports, paint, lane transitions, visible tram bed, portal and vehicle placement are inferred for aerial stills. The tram tunnel interior is omitted. Traffic and trees refresh when preparing a still. The preview keeps the complete water mesh so long river triangles survive camera culling.

## Reproduce

Use the RAM guard, one Blender 5.2 process at a time, and logs in `output/logs`. Run `scripts/city_crossings52.py` from Blender with `-- build` on v7 in output. The script refuses to overwrite v8. Load v8 in a fresh process with `-- check`. The scene still uses local textures. See `output/audit52/profile.json` for lane tests and `verified.json` for the reopening check.

Run `py -3.14 -B scripts/city_preview47.py obozowa gdanski_east` for the two changed views. Use a fresh alphanumeric `--version` label for experiments. The independent `poniatowski_west` camera is available for future changes. Keep the controls and view caches separate from full-resolution stills.

The two new road meshes passed 5,872 lane-centre ray tests and terrain checks. The narrowest modeled margin above terrain along those lines was 0.27 m. The tests cover the new meshes only. Reopening v8 found 592 objects, no missing image files and no linked libraries. The still generator places 53 vehicles along the two approaches with independent spacing per lane. The original traffic trial is under `output/archive/trial52`.

To recover v7, copy `output/archive/v7/Warsaw_city_v7.blend` back to its original location in output for relative textures. The checksum is in `output/audit51/verified.json`.
