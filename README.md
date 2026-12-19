# Warsaw fly-through (Rondo Daszyńskiego, ~0.5 km²)

Goal: photorealistic 20 s, 1080p fly-through with accurate, current buildings. Real data only; no invented facades.

**19 December 2026 | Palace of Culture v2** [Latest scene](output/Warsaw_palace_v3.blend) = [Warsaw_auto_city_v2](output/Warsaw_auto_city_v2.blend) (Warsaw_PZU + 903 automatic facades, 865 far LOD) with the v1 Palace replaced by a LiDAR-plateau Palace v2 (v3 windows: 142 plateaus, 3546 channel windows with casements, 2384 pinnacles, 117k faces; v2 scene kept). Notes [PZU](docs/notes/24_pzu_tower_19_december_2026.md), [auto facades](docs/notes/25_auto_facades_pilot_19_december_2026.md), [Palace v2](docs/notes/26_palace_v2_19_december_2026.md). Keep Warsaw_auto_city_v2, Warsaw_PZU and Central v2 as controls. Stills only pending explicit camera-path approval.
SKYSAWA at Świętokrzyska 36 is the dark tower with a low wing between Spektrum and WFC, local centre near (146,100). [SKYSAWA fit](output/diagnostics/SKYSAWA_fit.json) uses the surveyed south plane and roof hull, other walls regularized. [Spektrum and WFC fits](output/diagnostics/Spektrum_WFC_fit.json). All three have inferred window, office and roof details. The superseded Warsaw_Central scene, sheets and legacy Cosmopolitan_ONZ, Cosmopolitan_fit and Cosmopolitan_*_office_z21 files mislabeled SKYSAWA.
Next: optional Palace top-storey entablature, porticos and copper roofs on the wings; then InterContinental, Zlota 44, Zlote Tarasy; auto-facade LOD radius, weak walls, ~300 unmeasured buildings, 16 towers over 90 m. RAM floor is now 1.5 GiB by default (ONZ_MIN_FREE_GIB).
Palace: python -I scripts/onz_palace_fit.py (crop once via QGIS pdal.exe) -> QGIS Python scripts/onz_run.py preview FRESH_TAG output/diagnostics/Warsaw_palace_v2_manifest.json palace_hero palace_oblique. Auto facades: Blender facade_auto_select.py -> python -I scripts/facade_auto_batch.py city SELECT.json, then onz_run.py with Warsaw_auto_city2b_manifest.json. Fresh names, preserve originals.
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
