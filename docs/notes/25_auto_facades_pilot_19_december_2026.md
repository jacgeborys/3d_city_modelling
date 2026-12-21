# Automatic facades, 10-building pilot · 19 December 2026

Pilot: BDOT 32691, 94163, 106684, 45069, 96898, 36667, 45070, 91322, 59621, 34431 (unreviewed blocks within 330 m of PZU).
Scene: `output/Warsaw_auto_pilot.blend` = Warsaw_PZU.blend + auto facades. Renders `output/renders/Warsaw_auto_pilot_*`.

## Pipeline
1. `scripts/facade_auto_prep.py` (QGIS Python, once): merges 0.5 m DSM tiles `data/work/auto/dsm_*.tif`
   (PDAL max of the 8 local LAZ sheets) to `dsm_050.npy`, fits local -> WebMercator (quadratic, 0.1 mm).
2. `scripts/facade_auto.py TAG fid...` (system Python, OpenCV): per wall, best N/E/S/W z21 view, rectified at 7 cm with a
   DSM occlusion mask (opened DSM, protrusions within 2.5 m ignored). Roof line, row tilt and column lean are removed,
   each floor line is tracked (the oblique scale drifts a few % with height), then a two-floor fold (kept when the floors differ:
   staggered panel families). The fold is classified on a 0.21 m grid: wall / window / recess / ledge. A bay unit from
   autocorrelation regularizes the grid only when it still explains the photo (>= 85 % of the raw NCC score).
   Output `output/diagnostics/facade_auto_TAG.json` and `_sheet.jpg` (rectified wall + strip + classes). `--debug fid wall` dumps one wall.
3. `scripts/onz_facade_auto.py` (Blender): manifest key `auto_facades: {file}`. It replaces context faces inside each footprint, extrudes the
   class grid per floor (window -0.12 m glass, recess -0.55 m, ledge +0.18 m), and uses the building's reference wall, tiled, on walls it cannot see.
   Ground floor gets a plinth and shopfront bays. Flat roof.

## Findings
- Absolute registration of the oblique mosaics drifts by metres (PZU drum fits gave s = 1.03–1.12 m per m of height), so only a ±3 m
  per-building offset is searched with s = 1.05. Floor tracking and the tilt/lean search absorb the rest.
- Rectified walls are sharp and recognizable (see the p8–p11 sheets). The weak step is classification: shadows and reflections
  give dark speckle, so the model reads busier and darker than the photos. Only 106684 currently keeps a regularized unit.
- 590k faces for 10 buildings. Run time about 20 s measurement, 70 s preview.

## Next
- Better classes: per-wall colour/brightness normalization, window frames (light), balcony slabs as boxes, and the PZU-style glass and interiors.
- Choose the bay unit by maximizing the regularized score over candidate periods, not the first autocorrelation peak.
- Ground floors from the measured lowest visible floor. Roof equipment. Compare against Brechta and the ONZ panel families.

## Round 2 (p12–p14) · scene `output/Warsaw_auto_pilot2.blend`
- Classifier rewritten: openings are dark blobs above max(Otsu, 58th percentile) (at most ~42 % of a wall), joined across transoms,
  squared to their bounding box when >= 60 % filled. Recess = blobs >= 1 m wide, >= half a storey tall and darkest. Ledges = bright rows
  across > 50 % of the wall, plus short bright thin runs right below an opening (balcony slabs, sills).
- Bay unit chosen among the top 5 autocorrelation peaks by regularized score (kept if >= 85 % of the raw score).
- Builder: light window frames with a mullion on openings > 1.3 m, lighter reflective glass, loggias with a glazed back wall and
  balustrade, balcony slabs 0.5 m deep for ledge runs < 4.5 m. Fewer blinds (5 %).
- Result: 252k faces (was 590k), calmer and lighter; 106684 shows its staggered balcony rhythm. NCC scores are not comparable
  with round 1 (binary classes score lower than graded levels), so judge visually on the renders.
- Still missing: seams between collinear BDOT walls, ground floors from the photo, roof equipment, per-wall colour variation.

## Round 3 (p15, Warsaw_auto_pilot3)
- facade_auto.py: `simplify()` merges collinear BDOT segments and jogs under 0.5 m (rings 10-43 -> 4-33 walls), so one grid spans each facade plane: no more seams. `bdot_ring` kept for context replacement.
- `tidy()` squares class blobs to the rows/columns they mostly fill, splits ribbons at weak columns, drops specks; kept when it scores >= 0.9 of the untidy grid. Ref scores now 0.39-0.65.
- `ground_band()` measures ground-floor bays on the band below the lowest repeated floor (column darkness vs 7 m baseline); kind shop/residential. Measured on 15 walls; others use the building's majority kind at 3.2 m.
- `roof_parts()` DSM blobs 1.2-7 m above the median roof, 1 m in from the edge, boxes on the longest-wall axis (51 boxes).
- Builder: 0.45 m parapet with coping (inferred), roof boxes, per-wall tone when luminance-equalised hue differs > 0.25 from the building mean (16 walls), floor-high windows keep a 0.35 m spandrel.
- Result: 207k faces, verify exit 0. Remaining: 106684 left wing staggered balconies still busy; hidden walls reuse the reference; colour may still carry illumination hue.

## City run, first district (facade_auto_city.json, AUTO_city1d)
- facade_auto_select.py: 1227 of 1964 visible buildings qualify (706 under 3 storeys, 23 reviewed, 5 onz_blocks, PZU, Palace). Inferred relief (onz_relief) is replaceable.
- Only 219 of them lie inside the current 0.5 m DSM (7 LiDAR sheets); the rest are skipped. Index query: 22 more 2025 sheets, 1909 MB, cover the remaining ~1000 (data/index_city_lidar_2025.json, not downloaded).
- Towers over 90 m are skipped (147421, 177 m, used 6+ GiB); left for hand-built models.
- Measurement: 233 buildings, 203 with a reference wall. Workers peak 2-3 GiB, so 2-3 run at once.
- Build: 195 buildings, 2.71 M faces, 8 skipped for invalid meshes (context kept). Context replacement uses a 50 m grid index; context is replaced only for built buildings.
- Scaling estimate: ~1100 buildings -> ~15 M faces, likely needs a far LOD (no frames or mullions) to fit ~10 GiB free.

## Whole visible city (facade_auto_city2.json)
- 22 more 2025 LiDAR sheets (1.9 GB, data/raw/lidar_2025_city) -> facade_auto_dsm.py -> 30-sheet DSM (old one kept as dsm_050_7sheets.npy). 1218 of 1227 selected buildings inside.
- facade_auto_batch.py city2: 45 min, 1202 buildings measured, 903 with a reference wall, 16 towers over 90 m skipped.
- Builder: materials shared and quantised (1777 instead of ~15k), FlatWall far LOD (one backing panel, flat openings) beyond 380 m of (0,420). Empty-scene build: 903 buildings, 1.31 M faces, 43 s, ~1 GB.
- Full-scene render blocked by RAM: the base scene plus render needs ~3 GB on top, and with ~6 GB free (Chrome 3.2 GB, Slack 1.1 GB open) onz_run's 4 GiB guard stops Blender. Manifest ready: Warsaw_auto_city2b_manifest.json (views city_overview, auto_overview, auto_north).
- Final: Warsaw_auto_city_v2.blend (159 MB) and renders Warsaw_auto_city_v2_{city_overview,auto_overview,auto_north,auto_west}.png, 1080p, 4096 textures, 170 s, verify exit 0, minimum free 5.4 GiB with other apps closed. onz_run.py now reads ONZ_MIN_FREE_GIB (default 4.1) for unattended runs.

## City v3 (20 Dec 2026, Warsaw_auto_city_v3)
- Why 299 buildings had no reference: 290 had no measured wall because measure() needed 4 tracked floor lines; 3-4 storey buildings give 2-3 above 3.5 m. Minimum is now 3 lines (FACADE_REASONS=1 prints a failure tally). Probe: 10 of 16 gained a reference.
- facade_auto_batch.py city3 (3 workers, 26.7 min, a 7-worker attempt was killed by Claude Code's low-memory reaper at ~3 GiB free): 1085/1202 with a reference (was 903), 5235 walls measured (was 3991).
- Builder `borrow` (inferred): remaining buildings taller than 6 m borrow the nearest measured building's reference wall and colour, ranked by distance + 40 m per storey difference: 108 borrowed, 1193 built, 1145 far LOD.
- Towers over 90 m (facade_towers.py, builder `towers`): the context towers were much lower than the LiDAR, so a mullion overlay stuck out like scaffolding. Now rebuilt: glass walls topped by the LiDAR top along each wall (1.5 m samples, 0.8 m inside), mullions every 1.5 m, spandrel band per storey, stepped roof heightfield (1 m cells, 0.25 m steps), context replaced. 15 towers, 33k faces; Warsaw Spire and Varso spires kept. Tints and spacing inferred.
- Scene combines auto facades, towers and Palace v3 (manifest Warsaw_auto_city3_manifest.json, base Warsaw_PZU.blend). Final 1080p 202 s, verify exit 0, min free 8.2 GiB.
- Next: tower glass reads very dark; per-tower facade patterns for landmarks (Zlota 44, InterContinental, Spire) in step 2; LOD radius (near 380 m of (0,420)) depends on the camera path.

## City v4: south extension (21 Dec 2026)
- Strip y -1000..-450 added. 44,253 of 44,254 z21 oblique tiles fetched (~300 MB, ~50 min; onz_area_tiles.py scene --bounds -1050 -1000 1550 -450 --relief 80).
- onz_south_data.py: context terrain rebuilt from the 30-sheet LiDAR ground (69.6% cells observed; old terrain differed by median 1.15 m, p95 6.46 m: the cause of the dark seam against Google's ground). 2025 ortho sheets lack the SE corner (x 200..1560): filled from GUGiK WMS StandardResolution (WMS 1.3.0, northing-first bbox; the server returns blank images intermittently, so retry until stddev > 5).
- 672 new footprints + 44 edge buildings made whole (Varso 155435 and Warsaw Spire 141019 were towers on clipped footprints).
- facade_auto south4: 460 buildings, 428 measured, 14.7 min with 3 workers. Merged city4: 1627 buildings, 1486 measured. Towers: 27 (12 new, 60-207 m).
- Final render 177 s, verify exit 0. Inferred: all tower glass uses the generic tower tints; Varso, Zlota 44 and Zlote Tarasy need landmark treatment (step 2).
