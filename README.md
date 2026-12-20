# Warsaw fly-through (Rondo Daszyńskiego, ~0.5 km²)

Goal: photorealistic 20 s, 1080p fly-through with accurate, current buildings. Real data only; no invented facades.

**20 December 2026 | Auto city v3** [Latest scene](output/Warsaw_auto_city_v3.blend) is the one current scene: Warsaw_PZU + 1193 automatic facades (1085 measured, 108 borrowing a neighbour's reference, 1145 far LOD) + 15 towers over 90 m rebuilt from LiDAR wall tops and stepped roofs + Palace v3 (142 plateaus, 3546 windows). Notes [auto facades](docs/notes/25_auto_facades_pilot_19_december_2026.md) (City v3 section), [Palace v2/v3](docs/notes/26_palace_v2_19_december_2026.md), [PZU](docs/notes/24_pzu_tower_19_december_2026.md). Older scenes (Warsaw_palace_v3, Warsaw_auto_city_v2, Warsaw_PZU) are controls only. Renders: output/renders keeps only current images. Stills only pending explicit camera-path approval.
SKYSAWA at Świętokrzyska 36 is the dark tower with a low wing between Spektrum and WFC, local centre near (146,100). [SKYSAWA fit](output/diagnostics/SKYSAWA_fit.json) uses the surveyed south plane and roof hull, other walls regularized. [Spektrum and WFC fits](output/diagnostics/Spektrum_WFC_fit.json). All three have inferred window, office and roof details. The superseded Warsaw_Central scene, sheets and legacy Cosmopolitan_ONZ, Cosmopolitan_fit and Cosmopolitan_*_office_z21 files mislabeled SKYSAWA.
Next: Unreal + Google 3D tiles (D:/Unreal/warsaw_model, level /Game/WarsawModel; user's OneDrive warsaw_flyover untouched). Working: georef origin 52.2330679 N 20.9980956 E h 145.009, 94 chunks (yaw 1.5798, scale 1.00047), clip polygon, stills via UnrealEditor.exe -ExecCmds="py scripts/ue_render_stills.py" -> HDR -> scripts/ue_tonemap.py --gains 0.787 1.684 0.881 (renders UE_city_v3_*). Open issues: Google returns 404 for one tile block just south of our edge (y -440..-1660, x -1030..300) and Varso straddles the edge (y -463..-427); proposed fix = extend the scene south to about y -1000 (DSM already reaches -1054; check ortho, BDOT, oblique cache; ask before downloads). Thin dark seam where our ground meets Google's. Google tiles are ~10 years old (no new Daszynskiego towers): backdrop only. Then step 2 landmarks. Facade batches --max-workers 3.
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
