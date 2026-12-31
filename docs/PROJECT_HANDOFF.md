# Warsaw aerial model · project sign-off

The current deliverable is a Blender city for daylight stills. Work from [Warsaw_city.blend](../output/Warsaw_city.blend) and publish to [output/renders](../output/renders/). The 75 published camera names stay fixed. New work replaces the same files after validation. The two older movies remain historical outputs. No camera path or new video is approved.

## What is safe to use

The master reopened in Blender 5.2 with 592 objects, no missing external images and no linked Blender libraries. It has a Defilad camera, sky, sun and an initial population. The renderer regenerates camera-dependent cars and trees. After your first manual save, check Blender's **Preferences → Save & Load → Save Versions** if a `.blend1` file appears. The automated scene save used zero backups for that process only.

Keep the whole project directory together. The master depends on images outside the blend file. In particular, 17 PNGs under `output/diagnostics` are live façade textures. The retained `facade_auto_city4.json` feeds the city build. Keep the existing source and working data filenames, including older names embedded in the scene. The scene, local imagery, derived data and finished images are excluded from Git. The previous scenes and their rollback copies were deleted. A Git checkout alone cannot reconstruct this master.

### Daily commands

Run in PowerShell from `D:\QGIS\flight_animation`. Use one Blender process at a time. The launcher observes the 1.5 GiB RAM floor, renders to a temporary directory, validates dimensions and contrast, then replaces the target PNG. The two Blender stages write separate logs in `output/logs`. A render failure leaves the existing PNG alone.

| Intent | Command |
|---|---|
| Current count and ETA | `py -3.14 -B scripts/city_status.py` |
| Refresh changed cameras | `py -3.14 -B scripts/city_render.py --refresh roads_east paryska_wide` |
| Resume the published set | `py -3.14 -B scripts/city_render.py --all` |
| Deliberate full refresh | `py -3.14 -B scripts/city_render.py --all --refresh` |
| Verify the scene checksum and published images | `py -3.14 -B scripts/city_status.py --verify` |
| Recompute the area review queue | `py -3.14 -B scripts/city_review.py` |
| Test publishing without running Blender | `py -3.14 -B tests/test_city_workflow.py` |

Use explicit refresh after any input texture, procedural material or traffic change. Resume checks the scene and main rendering scripts. It does not hash every input. An ETA is extrapolated from completed views and may fluctuate. The index lives in `data/work/city/current/renders.json`. To inspect a failed camera, read the end of `prepare_NAME.log` and `render_NAME.log`. If the guard stopped Blender, free memory before retrying. Keep the guard enabled.

### Scene changes

Before any edit, record the affected views. Stage the changed scene in a temporary location alongside the master so relative textures resolve. Open it in a fresh Blender process and check its images, libraries, object counts, sky, camera and the changed views. Replace the single working file only after those checks pass. Never edit a culled preview as the master.

After an intentional change to the master, run the Blender structural check to refresh `data/work/city/current/verified.json`. Adjust the feature checks deliberately if a rebuilt mesh has an expected new face count. The profile in the same directory describes the two corrected approaches. Inspect the log for `MASTER verified` and exit 0.

```powershell
py -3.14 -B scripts/ram_guard.py output/logs/master_check.log "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup "$PWD/output/Warsaw_city.blend" --python-exit-code 1 --python scripts/city_crossings52.py -- check
```

## What to automate next

Use the [area queue](../data/work/city/current/review.csv) as a starting point. The first run considered 66,390 building records. It found 25,011 large roof faces with an in-grid sample, of which 13,919 passed the flat-patch and exclusion filters. It flagged 111 roof discrepancies. The street pass sampled about 767 km along 7,724 ground-level BDOT road parts and flagged 80 gaps. Together they form 99 groups by feature type and 500 m area. Counts may change as inputs improve.

**These are discrepancies between datasets.** The building cache predates some custom meshes. Road paint, surveyed streets, bridge overlays and construction diversions can explain disagreements. Camera selection tests projection, so a nearby foreground object can still hide a candidate. The queue makes no edits. It covers the available grid and selected road classes, with incomplete coverage towards the edges of the 14 km scene.

Each row gives the lower-left corner of the area, the candidate count, the largest discrepancy as an example and a suggested camera. The roof value is modeled height minus measured height. The street value is approximate continuous gap length. All lengths are metres. Add (636409, 487105) to local x and y to get EPSG:2180 eastings and northings. Use the current source snapshot with the listed FIDs.

### First two batches

1. **Ordinary buildings.** Start with a visible roof group from the CSV. Compare the actual scene to LiDAR before fitting. Exclude hand models, protected silhouettes, courtyards, trees and newer construction. If an error is real, collect all similar roofs in the tile. Fit coherent roof planes and setbacks using the existing `city_fix_data` and `city_shapes` logic. Keep the measured outline and vary repeated materials by stable building ID. Review one sheet for the whole tile. Leave uncertain roofs untouched.
2. **Streets.** Start with a visible gap. Confirm whether another mesh covers it. For genuine gaps, group contiguous carriageways by direction, level and junction. Compare BDOT and OSM against the best completed-state orthophoto. Fit a shared grade and tangent through connected links. Generate lane bands, tapering medians, merges and traffic paths from that profile. Use the 2021 municipal photoplan when current imagery shows roadworks. Check the date at every site.
3. **Acceptance.** Compare identical cameras at 1920 × 1080. Test lane continuity through tile boundaries, support heights, both levels of every crossing, floating traffic and vegetation. Reject missing textures, silhouette changes outside scope or regressions in adjacent tiles. Promote only reviewed areas. Record the source date, affected IDs, rules and camera names alongside each accepted change.

For ordinary buildings the first pass excludes heights of 40 m or more and known protected IDs. It tests a stable 5 × 5 m patch on a roof face of at least 100 m², with at least 3.5 m clearance from its boundary and a discrepancy of at least 8 m. The road pass checks selected at-grade classes at 2 m intervals and flags runs of at least 16 m more than 1 m outside modeled asphalt. These are screening thresholds, not design standards. QGIS reads local BDOT only. Set `WARSAW_BDOT` to the directory containing the Warszawa SKJZ_L GeoPackage if it moves.

## Code ownership and migration

The active commands now separate paths, cameras, Blender work, publication, status and source screening. See [the script map](../scripts/INDEX.md). Keep the flat imports until all Blender entry points have smoke tests. Avoid a mass rename of the historical scripts.

| Next extraction | Existing code | Desired interface |
|---|---|---|
| Shared road geometry | `city_roads50`, `city_paryska51`, `city_crossings52` | One station profile with elevation, offsets, lane count, barriers and traffic placement. Keep site-specific control points as data. |
| Building recipes | `city_data`, `city_shapes`, `city_fix_data`, `city_roofs49` | Footprint, measured roof, exclusions and material parameters in. Proposed mesh and uncertainty out. |
| Area processing | `city_review`, `city_rank`, `city_street_data`, `city_survey` | Stable feature IDs, survey dates and a buffered tile. Recompute affected areas and their cameras only. |
| Validation | `city_master50`, `city_crossings52`, `city_status` | Separate general checks from individual landmark assertions. Keep one current validation record. |

Some old generators depended on archives or construction-time audits that no longer exist. Rebuilding the city from scratch is unverified. Read the corresponding dated note before reviving any of those generators. The active renderer starts from the saved master.
