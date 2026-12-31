# Warsaw aerial model

A local 14 ? 14 km Blender scene for Warsaw stills, with detailed central streets and selected landmarks.

**HANDOFF 31 December 2026 | [Project sign-off](docs/PROJECT_HANDOFF.md) | [Script map](scripts/INDEX.md)**
- Open `output/Warsaw_city.blend`. Keep this name and replace the master only after validation. The photo assets in `data/` and `output/diagnostics/` are live dependencies.
- Use `py -3.14 -B scripts/city_status.py` for current progress. Resume with `py -3.14 -B scripts/city_render.py --all`. One Blender at a time, 1.5 GiB free, stills only.
- Each camera owns one `output/renders/Warsaw_NAME.png`. Use `--refresh NAME` for a changed view. Temporary Blender scenes are discarded automatically.
- The old audits, scene archives and exports were removed. Code and notes are in Git. The master and local data are outside Git. Keep the 17 active diagnostic textures.
- Run `py -3.14 -B scripts/city_review.py` to rank ordinary roofs and streets. Review `data/work/city/current/review.csv` against the actual scene before editing.
- Wide views: the ground holes are fixed and cameras above 150 m have a new distant look ([note 53](docs/notes/53_distant_views.md)). Avoid `--all` until the user approves the look. Next idea offered: rebuild lumpy LiDAR roofs as clean decks, trial on the `district_se` block.
- Next automate one 500 m area per batch, preserving hand models, survey geometry and bridge levels. See the sign-off for limits and acceptance tests. Defer small architecture and video.

## Working commands

Run from the project root on this laptop. The Python renderer prepares one camera, renders a full HD still and checks it before replacing the published image. `--all` resumes the existing camera set. Use `--all --refresh` for a deliberate full refresh.

```powershell
py -3.14 -B scripts/city_render.py --all --list
py -3.14 -B scripts/city_render.py --refresh obozowa gdanski_east
py -3.14 -B scripts/city_status.py --verify
py -3.14 -B tests/test_city_workflow.py
```

[Project sign-off](docs/PROJECT_HANDOFF.md) covers the active modules, review procedure, validation and known limitations. Dated notes and older scripts describe historical builds. Their retired file paths may no longer exist. For a separate ONZ facade batch, run `py -3.14 -B scripts/onz_run.py --help` and supply the manifest and views for `preview`, `final`, `verify` or `resume`. Use `sheet` with one to four render stems.

## Local setup

- Use Blender 5.2 and Python 3.14 for the launcher. Set `WARSAW_BLENDER` to override the local executable.
- Use QGIS Python for GIS. The review adapter defaults to `C:/Program Files/QGIS 3.28.3/apps/Python39/python.exe`. Override with `WARSAW_QGIS_PYTHON`. Never prepend the QGIS bin folder to PATH.
- Use `py -3.8` for `scripts/detect_cars_ortho.py` with the local CUDA environment and weights.
- Source data, local scene assets, temporary files and finished renders stay outside Git.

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
