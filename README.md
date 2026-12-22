# Warsaw fly-through (Rondo Daszyńskiego, ~0.5 km²)

Goal: roughly realistic whole-city Warsaw for flyover animations with day/dusk/night light. Since 22 Dec 2026 ordinary buildings get generated facades (user approved); footprints, heights and streets stay real.

**22 December 2026 | Whole-city model v5 (current direction)** [Scene](output/Warsaw_city_v5.blend): 14 x 14 km, ~66k buildings. v5 adds nine buildings in city_landmarks_b.py (output/Warsaw_landmarks_v2.blend): Novotel, both Warsaw Spire side buildings, Mennica, Hilton, Towarowa, Warsaw Trade Tower, The Bridge, Royal Castle. The castle facade is a placeholder until the user has obliques for the Old Town (user, 22 Dec 2026). Memory fixed (4.6 GB free while rendering). **Flyover test (approved 22 Dec 2026):** `bash scripts/city_flyover.sh flyover_v2` -> output/flyover/flyover_v2.mp4 (20 s, about 1 h, restartable); traffic from city_traffic.py; Palace relit after user feedback (was one flat tone). flyover_v2 stopped at frame 149 of 480 (low memory: scene peaks at 16.4 GB reserved), first 6 s in output/flyover/flyover_v2_first6s.mp4; do not restart before the new look. **Next (user, 22 Dec 2026): make it look like real Warsaw.** Compare with scenic online photos from the same camera (first: Commons "Panorama Warszawy o zachodzie słońca z drona (ArtDron).jpg", camera 52.2439 N 21.0447 E, download needs the user's OK) and with local obliques (city_photo.py + city_match_render.py, sheet output/match/photo_vs_model_v5.jpg). Findings: walls too grey, roofs too pale and empty, windows too regular, Palace spire too thick and smooth (real: thin gold lattice on a dark bulb). User rule (22 Dec 2026): landmarks get Q22/Rondo 1 treatment, recipe-level facades are for fillers only. v4: ten towers hand-composed in city_landmarks.py (output/Warsaw_landmarks_v1.blend; user likes them), 3D relief on central blocks. Render one shot per process with scripts/city_shots.sh (memory). v3 fits 17 skyline towers to raw LiDAR (city_tower_points.py -> city_lofts.py -> lofts.json): lean, curves, slanted crowns; Marriott is green (user). v2 added window recipes for 44 towers read from the oblique photos (scripts/city_towers.json), 3D mullions and spandrels, window rhythm measured on ~1,150 buildings and borrowed by neighbours, sloping roofs on ~20,700 buildings, parapets, rooftop plant, balconies, cornices; Rondo 1 and the other v4 landmarks reused. Rebuild: `py -3.8 scripts/city_data.py 7` (~5 min), then `blender -b --factory-startup --python-exit-code 1 --python scripts/city_build.py -- TAG --save --shots onz:day,low:dusk` (~30 s build). `scene["night"]` 0..1 drives all lights. Details, limits, next steps: [note 27](docs/notes/27_whole_city_pilot_22_december_2026.md). User likes the accuracy of Q22, Rondo 1, Cosmopolitan, SKYSAWA and the Palace: scale it through recipes. Next: user reviews v5 stills, then camera path (only after approval).

**21 December 2026 | Auto city v4 (previous approach)** [Latest scene](output/Warsaw_auto_city_v4.blend) = v3 + south extension to local y -1000 (manifest key south, scripts/onz_south_data.py + onz_south.py): whole context terrain now from the 30-sheet 2025 LiDAR ground (old one was 75% extrapolated, p95 6.5 m off), 2025 orthophoto (SE corner from GUGiK WMS StandardResolution, data/raw/ortho_wms), 716 strip/edge BDOT footprints, 44 edge buildings made whole (Varso, Spire were clipped), facade_auto_city4.json = city3 + south4 (1627 buildings, 1486 measured), 27 towers (facade_towers_city4.json, incl. Varso, Zlota 44 area, Marriott). Renders Warsaw_auto_city_v4_{city_overview,south_varso,south_low,towers_south}. v3 kept. Notes [auto facades](docs/notes/25_auto_facades_pilot_19_december_2026.md).
SKYSAWA at Świętokrzyska 36 is the dark tower with a low wing between Spektrum and WFC, local centre near (146,100). [SKYSAWA fit](output/diagnostics/SKYSAWA_fit.json) uses the surveyed south plane and roof hull, other walls regularized. [Spektrum and WFC fits](output/diagnostics/Spektrum_WFC_fit.json). All three have inferred window, office and roof details. The superseded Warsaw_Central scene, sheets and legacy Cosmopolitan_ONZ, Cosmopolitan_fit and Cosmopolitan_*_office_z21 files mislabeled SKYSAWA.
Unreal + Google 3D tiles (D:/Unreal/warsaw_model, level /Game/WarsawModel; user's OneDrive warsaw_flyover untouched): georef origin 52.2330679 N 20.9980956 E h 145.009, yaw 1.5798, scale 1.00047. Export: blender -b SCENE.blend --python scripts/ue_export_gltf.py -- output/ue/SCENE --parts 5; import each part via UnrealEditor-Cmd -run=pythonscript scripts/ue_import_city.py (output/ue/ue_job.json glb+dest, v4 -> /Game/Warsaw/CityV4); level via UnrealEditor.exe -ExecCmds="py scripts/ue_setup_level.py" (job dest+georef); stills via -ExecCmds="py scripts/ue_render_stills.py" -> HDR -> scripts/ue_tonemap.py --gains 0.787 1.684 0.881. Google returns 404 for a tile block (x -1030..300, y -440..-1660): v4 covers it to y -1000. Google tiles ~10 years old: backdrop only (and its terms forbid deriving our models from it). Next: tower colours/landmarks (step 2). Facade batches --max-workers 3.
City: python -I scripts/facade_auto_batch.py TAG output/diagnostics/facade_auto_city_select.json --max-workers 3 -> python -I scripts/facade_towers.py TAG <tower fids> -> QGIS Python -B scripts/onz_run.py {preview|final} FRESH_TAG output/diagnostics/Warsaw_auto_city3_manifest.json city_overview auto_overview towers_wola towers_south. Palace fit: python -I scripts/onz_palace_fit.py. Fresh names, preserve originals.
18 Dec NESW z21 approved run ended with two gaps. Verified 154358/154360 nonempty planned tiles across caches. E 1171020/690533 and S 1170838/690503 unreachable from session. When connected retry QGIS Python -B -I -u scripts/onz_area_tiles.py scene --fetch-limit 2. Probe and ask before new bulk downloads. Keep 4 GiB free.

## Repository layout
- `scripts/`: all pipeline code, flat on purpose (scripts import each other by name). **Start at [scripts/INDEX.md](scripts/INDEX.md)**: one line per script, grouped by area, with local imports.
- `scripts/onz_run.py`: entry point for the current ONZ / Warsaw Central scene builds (usage in the handoff above).
- `docs/notes/`: dated working notes, split from the old README by section (table below). `docs/HANDOFF.md`, `docs/ONZ_BUILDING_PLAN.md`: older summaries.
- `data/`, `output/` (scenes, renders, diagnostics), `*.blend`, `*.pt`: local only, gitignored.

## Setup (this laptop)
- GIS scripts: QGIS Python `C:\Program Files\QGIS 3.28.3\apps\Python39\python.exe -B -I`. Blender 5.2 (`scripts/onz_run.py` holds the path).
- `scripts/detect_cars_ortho.py`: `py -3.8` (Ultralytics + CUDA, weights `yolov8s-obb.pt` in the root).
- Some early scripts still hard-code `D:/QGIS/flight_animation/`.

## Notes index
| # | Section | Lines |
|---|---|---|
| 01 | [Historical status (2026-12-15, end of look pass 3)](docs/notes/01_historical_status_2026_12_15_end_of_look_pass_3.md) | 6 |
| 02 | [Hardware / tools (checked 2026-12-15)](docs/notes/02_hardware_tools_checked_2026_12_15.md) | 5 |
| 03 | [Source findings (Phase 1)](docs/notes/03_source_findings_phase_1.md) | 9 |
| 04 | [Confirmed for Rondo Daszyńskiego (GUGiK WFS indexes, queried 2026-12-15, 700 m box, EPSG:2180 ~635477, 486738)](docs/notes/04_confirmed_for_rondo_daszynskiego_gugik_wfs_index.md) | 8 |
| 05 | [Downloaded (2026-12-15) into data/raw (untrusted raw data; script scripts/download_2025.py, URL index data/index_2025.json)](docs/notes/05_downloaded_2026_12_15_into_data_raw_untrusted_ra.md) | 5 |
| 06 | [Phase 2 results (same camera, 1280x720 Cycles stills; renders/contact_sheet.png)](docs/notes/06_phase_2_results_same_camera_1280x720_cycles_stil.md) | 10 |
| 07 | [Oblique (facade) sources found 2026-12-15](docs/notes/07_oblique_facade_sources_found_2026_12_15.md) | 4 |
| 08 | [Oblique facade test (C2) - 2026-12-15](docs/notes/08_oblique_facade_test_c2_2026_12_15.md) | 6 |
| 09 | [User-exported 2022 oblique views (Obliview) - 2026-12-15](docs/notes/09_user_exported_2022_oblique_views_obliview_2026_1.md) | 6 |
| 10 | [Rondo ONZ (centre 52.23307N 20.99810E = EPSG:2180 636409, 487105) - stacked-slice geometry (candidate E)](docs/notes/10_rondo_onz_centre_52_23307n_20_99810e_epsg_2180_6.md) | 5 |
| 11 | [Files](docs/notes/11_files.md) | 2 |
| 12 | [Smoothed slices (Rondo ONZ)](docs/notes/12_smoothed_slices_rondo_onz.md) | 3 |
| 13 | [Oblique 2022 camera fitting (Rondo ONZ) - status: NOT solved](docs/notes/13_oblique_2022_camera_fitting_rondo_onz_status_not.md) | 4 |
| 14 | [Per-face facade textures (Rondo ONZ)](docs/notes/14_per_face_facade_textures_rondo_onz.md) | 10 |
| 15 | [ukosne.um.warszawa.pl tiles (user-approved small scrape, Rondo ONZ / WFC area only)](docs/notes/15_ukosne_um_warszawa_pl_tiles_user_approved_small.md) | 4 |
| 16 | [Praga Polnoc box "zol" (52.261683, 21.034462; EPSG:2180 638802,490355)](docs/notes/16_praga_polnoc_box_zol_52_261683_21_034462_epsg_21.md) | 37 |
| 17 | [Handoff](docs/notes/17_handoff.md) | 2 |
| 18 | [Praga morning study (16 December 2026)](docs/notes/18_praga_morning_study_16_december_2026.md) | 73 |
| 19 | [Brechta street and Warsaw context • 16 December 2026](docs/notes/19_brechta_street_and_warsaw_context_16_december_20.md) | 91 |
| 20 | [Praga atlas and roof test · 16 December 2026](docs/notes/20_praga_atlas_and_roof_test_16_december_2026.md) | 33 |
| 21 | [Brechta extension and road tiles · 16 December 2026](docs/notes/21_brechta_extension_and_road_tiles_16_december_202.md) | 39 |
| 22 | [Rondo ONZ survey model · 16 December 2026](docs/notes/22_rondo_onz_survey_model_16_december_2026.md) | 52 |
| 23 | [Rondo 1 terrace and glass study · 16 December 2026](docs/notes/23_rondo_1_terrace_and_glass_study_16_december_2026.md) | 382 |
| 27 | [Whole-city pilot · 22 December 2026](docs/notes/27_whole_city_pilot_22_december_2026.md) | 40 |
