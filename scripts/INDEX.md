# scripts index
Generated from module docstrings and local imports. Scripts import each other by bare name, so keep them in this folder.
Columns: lines, purpose (first docstring sentence), imports -> local modules it uses, used by <- local modules that import it.
Regenerate after adding scripts (docs generator lives outside the repo; ask Claude).

## Active workflow

Start with the [project sign-off](../docs/PROJECT_HANDOFF.md). The scripts share one import directory for Blender and local Python.

| Module | Responsibility | Local imports |
|---|---|---|
| `city_project.py` | Master, state, renderer, log and image paths | None |
| `city_views.py` | Camera coordinates and lenses | city_roofs48 |
| `city_render.py` | Guarded, resumable stills and checked replacement | city_project, city_views, ram_guard, city_render_worker, city_finish |
| `city_render_worker.py` | Blender preparation, visibility filtering and rendering | city_master50, city_views, city_cull, city_aerials |
| `city_status.py` | ETA, checksum and published image checks | city_project, city_views, city_render |
| `city_review.py` | Group height and asphalt discrepancies by 500 m area and rank example views | city_project, city_views, city_road_source |
| `city_road_source.py` | Read-only QGIS Python adapter for BDOT lines | None |
| `city_preview47.py` | Compatibility entry point | city_render |
| `city_crossings52.py` | Obozowa and Most Gda?ski geometry, traffic, tree exclusions and master checks | city_street, city_shape, city_master50 |
| `city_paryska51.py` | Paryska geometry and still traffic | city_street, city_shape, city_master50 |

## Earlier build steps and supporting modules

Some older commands below require retired scenes, crops or manifests. The `check` command for the current model is documented in the sign-off.

- `city_roads50.py` prepares major road markings in Python, builds the two junctions in Blender and places traffic for stills. Uses city_traffic, city_shape, city_build and city_street.
- `city_master50.py` builds and checks v6 in Blender. Uses city_roofs48, city_roads50, city_aerials and city_archive50.
- `city_archive50.py` inventories, moves, verifies and restores older scenes with SHA-256 checks.

## Whole-city model (current direction, 22 Dec 2026)

- `city_ortho.py` GUGiK WMS orthophoto sheets for the city: 2 m wide, 0.5 m centre (~75 MB). -> data/raw/ortho_city
- `city_data.py` py -3.8: BDOT + LoD1 2024 + 2025 DSM -> prisms, facade types, roofs, terrain, water, trees, lamps, cars in data/work/city.
- `city_shapes.py` helpers for city_data: roof wings, parapets, cornices, rooftop plant, balconies, 3D facade members, measured window rhythm.
- `city_tower_points.py` crops raw 2025 LiDAR around the skyline towers (~25 s). `city_lofts.py` fits their real shapes (~10 s, check output/diagnostics/city_lofts.png); run both before city_data.
- `city_landmark_roofs.py` measured rooftop equipment as boxes (~3 s). `city_landmarks.py` (Blender, ~25 s) builds the ten hand-composed towers and their previews; `--only name --turn deg --look dusk` for one.
- `city_landmarks_b.py` second batch and the Royal Castle, executed by city_landmarks.py (never run alone).
- `city_traffic.py` py -3.8: simulated cars, vans, buses, trams on BDOT10k carriageways (traffic_v2.npz, OSM one-way directions) and the aerial photo with painted cars removed and lanes drawn (core_clean.jpg, oldtown_clean.jpg).
- `city_flyover.py` Blender, on a saved city scene: camera path, moving traffic, light from afternoon to dusk, haze, cloud shade, river wind. imports -> city_build. `city_flyover.sh NAME` renders in blocks and encodes the mp4.
- `city_palace_light.py` Palace of Culture: floodlights on its real ledges, dark recesses, lit offices, weathered stone. used by <- city_flyover (not yet in the saved v5 scene).
- `city_palace_top.py` Palace of Culture above 112 m, rebuilt from obliques and LiDAR (gallery, attic, antenna deck, arcade, clock, roof, spire), applied in memory before city_palace_light. used by <- city_flyover, city_ref_render. `palace_top_preview.py` renders the Palace alone.
- `city_ground.py` py -3.8: distance maps of asphalt, paving, soft paths and lawns, painted lines, crossings, rails, trees to drop (BDOT10k + local OSM cut) -> ground_core.png, ground_wide.png, marks.npz, trees_keep.npy. `city_ground_mat.py` Blender: the material and quads made from them. used by <- city_aerials, city_flyover, city_ref_render.
- `city_lidar_roofs.py` py -3.8 [roofs] [photo] [near]: roof surfaces from the 2025 LiDAR for the central 3.3 x 3 km (planes, or a triangulated surface) and roof photos at 0.4 m and 0.2 m -> lidar_roofs.npz, roof_photo.jpg, roof_near.jpg.
- `city_special.py` Blender: puts those roofs in, plus Holy Trinity church, MSN and dark SKYSAWA glass, in memory before city_real. used by <- city_aerials, city_ref_render, city_flyover.
- `city_aerials.py` Blender (writes output/renders/TAG_VIEW.png): daylight aerial stills, no vehicles unless --cars; --fog mist, --ao ambient occlusion. `city_aerials.sh` renders a list of views in one session. `city_cull.py` drops what that one camera cannot see (memory).
- `city_photo.py` py -3.8 module: cuts 2022 oblique photos in a geometry the model can copy. `city_match_render.py` Blender: renders the saved scene in that same geometry (views from a json list).
- Realism pass 2, used by `city_aerials.py --real2`: `city_trees_data.py` (py -3.8, trees_v2.npz), `city_trees.py` (crowns in three levels of detail), `city_cars.py` (standing traffic), `city_scans.py` (scanned surfaces, photographed sky). `city_check.py` py -3.8: finds misplaced trees and cars, --fix drops them.
- Stadium and Old Town (note 29): `oblique_area.py` (py -3.8, fetch and rectified views of 2022 obliques), `city_stadium.py`, `city_oldtown.py` (Blender, used by `city_aerials.py --real2`), `city_oldtown_roofs.py` (py -3.8, lidar_roofs_v2.npz).
- Old Town market and Castle Square (notes 30, 31): `city_market_data.py` (py -3.8, market.json, facade photo sheets), `city_market.py` (Blender: 49 houses incl. Castle Square, St Anne's, mermaid; used by `city_aerials.py --real2`).
- Colours and film (note 32): `city_wall_colours.py` (py -3.8, wall_colours.npz from obliques), `city_colours.py` (Blender, wall tones, part of --real2), `city_film.py` + `city_film.sh` (camera path, frames, encoding -> output/film/TAG.mp4).
- Roads and squares (note 35): `city_intensity.py`, `city_cars_data.py`, `city_kerbs_data.py`, `city_paint_data.py`, `city_squares_data.py`, `city_trees_extra.py` (py -3.8, in this order), `city_squares.py` and `city_towers3.py` (Blender, part of --real2; hand models with pattern levels per side).
- Facade zones (note 36): `city_zones_data.py` (py -3.8: pick, measure, compare, merge -> zones.json), `city_zones.py` (Blender: dump walls, build zones), form for readers docs/facade_form.md. `city_rozdroze.py` (Blender): Plac Na Rozdrozu over the expressway.
- City shape (note 34): `city_dtm.py`, `city_terrain_data.py`, `city_bridges_data.py` (deck edges, levels, streets over decks: note 37), `city_tiers_data.py`, `city_fix_data.py`, `city_shape_check.py` (py -3.8, data and check), `city_shape.py`, `city_river.py` (three river bridges and the Poniatowski viaduct by hand: notes 38, 39), `city_towers2.py`, `city_fix.py` (Blender, part of --real2).
- Street level (note 40): `city_street_data.py` (py -3.8, OSM outlines + photo lane lines -> street.json), `city_street.py` (Blender: ground, kerbs, paint, furniture, trams, people, shops, Rotunda), `city_street_try.py` + `.sh` (quick stills from a cut-down scene saved by `city_aerials.py --bake`).
- Measured streets (note 41): `city_survey.py` (py -3.8, survey map + 5 cm photo -> surfaces, paint, poles; imported by `city_street_data.py`), `city_towers4.py` (Blender: Atrium 2, SKYSAWA lower parts)
- Centre streets and landmarks (note 42): `city_survey_fetch.py` (py -3.8, maps for 36 blocks), `city_towers5.py` (Mennica, slabs, Patelnia), `city_karowa_data.py` (py -3.8, tile roofs) -> `city_karowa.py`, `city_towers6_data.py` (py -3.8, palace roofs) -> `city_towers6.py` (Bristol, palace, Warsaw Towers, Krolewska, Domy Centrum), `city_towers7.py` (Centralna, Varso I and II), `city_aerials_all.sh` (all views again), `city_rank.py` (py -3.8, buildings ranked by share of the saved views and height error), `city_rank_hand.py` (Blender, cells with hand-made models), `city_rank_sheet.py` (py -3.8, render beside photo; note 43), `city_towers8_data.py` (py -3.8) / `city_towers8.py` (30 buildings from one general facade) / `city_towers8_try.py` (quick look without the city; note 44), `city_mennica.py` (Mennica Legacy Tower, replaces the version in city_towers5), `city_main_aerials.sh` + `city_finish.py` (main aerials in the photographic look; note 45), `city_podium_check.py` (py -3.8, missing podiums from LiDAR), `city_podiums_data.py` (py -3.8) -> `city_podiums.py`, `city_podiums_again.py` (podiums, Barbary 10, InterContinental, Skylight, Zlota 44; note 46)
- W-Z route (note 33): `city_wz_data.py` (py -3.8, LiDAR ground patch wz.npz), `city_wz.py` (Blender: tunnel, portals, curved Pancera viaduct (note 39), bridge, vehicle heights; part of --real2).
- `city_real.py` realism pass on the open city scene (leafy trees, contact shade, plaster, roof plant, dark tower glass, Palace spire). used by <- city_flyover, city_ref_render.
- `ref_photos.py` finds and downloads Commons reference photos with credits. `ref_cameras.py` solves their cameras from tower tops. `city_ref_render.py` Blender: same camera and similar light. `ref_sheet.py` photo next to render, with tone numbers.
- `city_shots.sh` renders stills of a saved city, one process per shot; `ram_guard.py` kills a command under 1.5 GB free RAM.
- `city_towers.json` window recipe per tower (BDOT fid): pattern, colours, bay, storey, window share, corners, crown.
- `city_build.py` Blender: city scene, procedural facade shader, day/dusk/night looks, EEVEE stills.

## Current ONZ / Warsaw Central scene (onz_run -> onz_context_render / facade_batch)

- `onz_amber.py` (182) Optional afternoon still. imports -> onz_blocks, onz_context_data · used by <- onz_context_render
- `onz_area.py` (68) Render stills from the packed ONZ East study, without resaving the scene.
- `onz_area_tiles.py` (197) Plan or resume Warsaw z21 oblique imagery. imports -> onz_zoom
- `onz_atlas.py` (149) Rectify walls from full-resolution Warsaw / MGGP AERO exports. imports -> onz_register · used by <- onz_window_tiles
- `onz_blocks.py` (163) Batch inferred windows and roof details for the Warsaw context footprints. · used by <- onz_amber, onz_context_render, onz_day_palace, onz_relief
- `onz_context_data.py` (224) Prepare local Warsaw imagery, terrain and building footprints for an ONZ still. imports -> onz_run, road_tiles · used by <- onz_amber, onz_repeat
- `onz_context_render.py` (486) Extend the saved ONZ survey scene with local aerial and BDOT10k context. imports -> onz_amber, onz_blocks, onz_day_cars, onz_day_palace, onz_landmarks, onz_palace, onz_q22, onz_relief, onz_twarda4, praga_trees, slab_facades, warsaw_tiles
- `onz_corners.py` (182) Local photo registration experiment for ONZ_pair_v3.
- `onz_crowns.py` (148) Rebuild three rough ONZ survey tips using the local LiDAR shaft returns. · used by <- facade_batch, roof_plant
- `onz_day_cars.py` (46) Positions from Warsaw_day_streets.jpg. imports -> blender_cars · used by <- onz_context_render
- `onz_day_palace.py` (54) Local coordinates in the Palace frame. imports -> onz_blocks · used by <- onz_context_render
- `onz_day_trees.py` (64) Estimate crowns from local class 5 returns.
- `onz_district.py` (80) Apply a calibrated district atlas to the unmodelled survey walls only. · used by <- facade_batch
- `onz_east_rows.py` (88) Recover split sides from paired ends and fit alternating pier positions. imports -> onz_slabs
- `onz_families.py` (144) Find repeats of one reviewed paired-balcony end and group its neighbouring walls. imports -> onz_slabs
- `onz_south_data.py` QGIS Python: south extension data (LiDAR ground for the whole context, 2025 ortho + WMS corner, strip BDOT footprints, extended visible manifest).
- `onz_south.py` Blender builder for manifest key south: new terrain, re-seated walls/trees/cars, whole edge buildings, strip masses. imports -> onz_context_render, onz_facade_auto
- `facade_auto_merge.py` Merge facade_auto JSONs (later tags win, --drop edge ids).
- `onz_facade_auto.py` Blender builder for facade_auto JSON (manifest key auto_facades). imports -> onz_landmarks, onz_pzu, onz_q22 · used by <- onz_context_render
- `onz_glass.py` (104) Match survey edges once, then texture only the selected wall panels. imports -> rondo1_study · used by <- onz_study
- `onz_landmarks.py` (569) Spektrum, WFC and SKYSAWA, rebuilt on a copy of the Q22 September still. imports -> onz_q22 · used by <- onz_context_render, onz_twarda4
- `onz_palace.py` (95) Aerial Palace silhouette fitted to the 2025 Warsaw_Centre_palace point crop. · used by <- onz_context_render
- `onz_palace2.py` Palace of Culture v2 builder (manifest key palace): LiDAR plateaus with exposed-band facades, lesenes, attics, pinnacles; parametric upper tower, dials and spire. imports -> onz_pzu, onz_q22 · used by <- onz_context_render
- `onz_palace_fit.py` Offline Palace fit (system Python; PDAL crop of 2 LAZ sheets): plateau loops, exposed runs, shaft and tower profile -> Palace_fit.json.
- `onz_panel_grid.py` (154) Fit a staggered three-light panel family to the rectified Warsaw E z21 crops. imports -> onz_windows · used by <- onz_window_tiles
- `onz_panel_west.py` (77) Fit reviewed panel families using the opposite wall's surveyed floor grid. imports -> onz_slabs
- `onz_parking.py` (133) Shared Praga vehicle meshes on surveyed ONZ terrain, with camera-driven detail. imports -> praga_vehicles, roof_plant · used by <- facade_batch
- `onz_planes.py` (186) Fit the WFC west wall and register three observed Q22 facets on the survey shell. imports -> onz_prepare, rondo1_fit
- `onz_prepare.py` (211) Prepare measured ONZ solids and mutually exclusive surface regions. imports -> road_tiles · used by <- onz_planes, rondo1_fit
- `onz_profiles.py` (211) Apply repeatable window geometry to reviewed walls in the district survey. imports -> facade_instances · used by <- facade_batch
- `onz_pzu.py` PZU Tower (al. Jana Pawla II 24) builder: drum, slab, loggia, podium, crown, from PZU_fit.json. imports -> onz_landmarks, onz_q22 · used by <- onz_context_render
- `onz_pzu_fit.py` Offline LiDAR fit for the PZU Tower (QGIS Python; crops LAZ via PDAL, BDOT 99279 footprint).
- `onz_q22.py` (443) Architectural still study. imports -> blender_common · used by <- onz_context_render, onz_landmarks, onz_twarda4
- `onz_q22_refs.py` (94) Reproduce the Q22 office references and fit the south podium, entirely offline. · used by <- onz_tower_fit
- `onz_register.py` (106) Calibrate Warsaw Obliview exports against the local 2025 orthophoto and heights. · used by <- onz_atlas, onz_review
- `onz_relief.py` (131) Inferred facade details in BDOT edge coordinates, optional daylight variant. imports -> onz_blocks · used by <- onz_context_render
- `onz_repeat.py` (151) Shortlist nearby, similarly sized apartment buildings for visual review. imports -> onz_context_data
- `onz_review.py` (83) Generate a portable visual shortlist and survey-wall ledger for ONZ_district. imports -> onz_register
- `onz_run.py` (119) Short local commands for the Warsaw facade batch and review stills. · used by <- onz_context_data
- `onz_slabs.py` (240) Screen a local LiDAR crop for long slabs. · used by <- onz_east_rows, onz_families, onz_panel_west
- `onz_study.py` (244) Blender 5.2. imports -> onz_glass, road_tiles, rondo1_study
- `onz_tower_fit.py` (146) Offline roof/shaft fits and manually registered z21 office colour references. imports -> onz_q22_refs · used by <- onz_twarda4_fit
- `onz_twarda4.py` (458) Cosmopolitan at Twarda 4, using the local LiDAR fit and oblique photographs. imports -> onz_landmarks, onz_q22 · used by <- onz_context_render
- `onz_twarda4_fit.py` (113) Offline Twarda 4 registration. imports -> onz_tower_fit
- `onz_window_tiles.py` (196) Compare southwest panel elevations with the Warsaw z21 east-view tiles. imports -> onz_atlas, onz_panel_grid, onz_windows, onz_zoom
- `onz_windows.py` (208) Screen rectified ONZ photos for repeated dark openings. imports -> wfc_grid · used by <- onz_panel_grid, onz_window_tiles
- `onz_zoom.py` (107) Probe successive Warsaw XYZ levels at a target, with an optional capped fetch. · used by <- onz_area_tiles, onz_window_tiles
- `roof_plant.py` (429) Fit inferred rooftop plant to horizontal survey faces in a tower's local axes. imports -> onz_crowns, rondo1_round · used by <- facade_batch, onz_parking
- `slab_facades.py` (388) Repeated recessed glazing on reviewed parts of a combined survey mesh. imports -> facade_instances · used by <- facade_batch, onz_context_render
- `warsaw_tiles.py` (299) Blender 5.2: build a lightweight Warsaw context model from the local BDOT10k GPKGs. · used by <- onz_context_render
- `wfc_grid.py` (144) Fit the WFC west window grid from the local oblique and ONZ LiDAR crop. · used by <- onz_windows
- `wfc_study.py` (244) Blender 5.2 still study.

## Rondo 1 tower

- `rondo1_curtain.py` (282) Blender still study, starting with WFC_windows.blend.
- `rondo1_fit.py` (175) Fit the surveyed Rondo 1 terraces. imports -> onz_prepare · used by <- onz_planes
- `rondo1_lifts.py` (295) Use the packed Rondo1_curtain scene. imports -> facade_instances
- `rondo1_round.py` (353) Wrap Rondo 1's existing curtain grid around two LiDAR-fitted shoulders. · used by <- facade_batch, roof_plant
- `rondo1_study.py` (228) Per-plane UV registration for ONZ. · used by <- onz_glass, onz_study

## Praga / Brechta street study

- `brechta_extension.py` (228) Extend the saved Brechta study. imports -> praga_street, praga_vehicles, road_tiles
- `praga_atlas.py` (114) Render linked city and neighbourhood stills in Blender, without saving either scene. · used by <- praga_street
- `praga_bays.py` (137) Photo-reviewed balcony families in zol. imports -> blender_facades · used by <- praga_look
- `praga_look.py` (357) Opt-in Praga pilot. imports -> blender_facades, praga_bays · used by <- blender_slices_scene
- `praga_street.py` (280) Build the Brechta street study from the saved Praga pilot, in Blender 5.2. imports -> blender_cars, praga_atlas, praga_vehicles · used by <- blender_slices_scene, brechta_extension
- `praga_trees.py` (78) Shared broadleaf prototypes for the Praga pilot. imports -> blender_trees · used by <- blender_slices_scene, onz_context_render
- `praga_vehicles.py` (292) Original vehicle library. imports -> blender_cars · used by <- brechta_extension, onz_parking, praga_street
- `road_tiles.py` (176) Local Warsaw SKJZ_L queries and strip geometry. · used by <- brechta_extension, onz_context_data, onz_prepare, onz_study

## Facade modelling (shared)

- `facade_auto.py` Automatic facade measurement from z21 obliques: rectify walls, DSM occlusion, floor tracking, class grid per wall.
- `facade_auto_prep.py` QGIS Python, once: merged 0.5 m DSM and local->WebMercator fit for facade_auto.
- `facade_auto_dsm.py` QGIS Python: per-sheet 0.5 m DSM rasters with QGIS pdal.exe for facade_auto_prep.
- `facade_auto_select.py` Blender on Warsaw_PZU.blend: buildings the auto facades may replace (3+ storeys, not reviewed or hand-built).
- `ue_export_gltf.py` Blender: verified scene -> 250 m world-space chunks in N .glb parts (textures capped) + georef JSON for Unreal/Cesium.
- `ue_import_city.py` UE commandlet Python: import a .glb part into /Game/Warsaw/City, log mesh bounds.
- `ue_setup_level.py` UE editor Python: /Game/WarsawModel with georeference, city actors, Google tiles clip polygon.
- `ue_render_stills.py` UE editor Python: SceneCapture2D stills from manifest still cameras after Cesium tiles load.
- `ue_probe.py` UE editor Python: list a level's actors, georeference and tilesets.
- `facade_towers.py` Towers over 90 m: LiDAR top along each BDOT wall for the curtain-wall overlay (onz_facade_auto towers key). imports -> facade_auto
- `facade_auto_batch.py` Spatial chunks of facade_auto.py with a RAM-sized worker pool, resumable, merged JSON.
- `facade_batch.py` (263) Batch reviewed facades in a packed scene, using a local JSON manifest. imports -> facade_instances, onz_crowns, onz_district, onz_parking, onz_profiles, rondo1_round, roof_plant, slab_facades
- `facade_common.py` (91) Shared facade helpers (system Python): walls from slices, oblique-set choice, rectified facade extraction. · used by <- facade_model, facade_windows
- `facade_instances.py` (118) Reusable vertical walls in metres. · used by <- facade_batch, onz_profiles, rondo1_lifts, slab_facades
- `facade_model.py` (183) Simplified facade model per wall (no photo stickers): colour bands, windows, balconies. imports -> facade_common, facade_windows
- `facade_shear.py` (51) usage: facade_shear.py NAME -> data/work/NAME/ukosne/shear.json : per wall segment, along-wall shift correction (m per m height) that makes 
- `facade_windows.py` (98) Detect window grids on walls from the rectified oblique facade (data-driven: positions/sizes come from the imagery). imports -> facade_common · used by <- facade_model

## Blender scene builders and helpers

- `blender_cars.py` (103) Generic low-poly vehicles (car / estate-SUV / van) instanced at vehicles detected in the 2025 ortho (cars.json). · used by <- blender_slices_scene, onz_day_cars, praga_street, praga_vehicles
- `blender_common.py` (64) Shared shot: same camera, sun and render settings for every candidate. · used by <- blender_dsm_scene, blender_lod1_obl_scene, blender_lod1_scene, blender_points_scene, blender_slices_scene, onz_q22
- `blender_dsm_scene.py` (29) Candidate A: LiDAR DSM (0.5 m) mesh textured with 5 cm orthophoto (10 cm JPEG). imports -> blender_common
- `blender_facades.py` (148) Procedural facades (PROC=1): walls coloured from the photo's dominant colours (facades.json), real window openings, simple balconies from Li · used by <- blender_slices_scene, praga_bays, praga_look
- `blender_lod1_obl_scene.py` (58) Candidate C2 (C + facades sampled from oblique mosaics via relief displacement). imports -> blender_common
- `blender_lod1_scene.py` (41) Candidate C: LiDAR-derived LoD1 buildings (footprint extruded to measured roof height) + DTM ground, real ortho on roofs/ground, neutral wal imports -> blender_common
- `blender_points_scene.py` (21) Candidate D: LiDAR point cloud coloured from the 5 cm orthophoto, rendered as small discs (Geometry Nodes Mesh to Points). imports -> blender_common
- `blender_slices_scene.py` (209) Candidate E: stacked-slice LiDAR shapes (full 3D profile of towers) + DTM ground. imports -> blender_cars, blender_common, blender_facades, blender_trees, blender_windows, praga_look, praga_street, praga_trees
- `blender_trees.py` (94) Procedural deciduous tree prototypes for instancing (shared mesh data -> Cycles instances; · used by <- blender_slices_scene, praga_trees
- `blender_windows.py` (105) Replace sticker walls by walls with real window openings (from windows.json, detected in the oblique photo). · used by <- blender_slices_scene

## Oblique photo fitting (2022 frames, unsolved)

- `calibrate_oblique.py` (35) Estimate roof shift per metre of height (k) and direction for each oblique mosaic by template-matching roofs (vertical 2018 -> oblique 2018)
- `fetch_oblique2018.py` (20) Fetch 2018 oblique (N/E/S/W) + vertical fotoplan from the official Warsaw WMS for a 1 km box, 15 cm/px, in 250 m tiles;
- `obl_crop.py` (12) usage: obl_crop.py VIEW x0 y0 x1 y1 scale out.jpg -> crop of full-res photo with labelled grid (full-res coords)
- `obl_fit.py` (77) Photo-to-LiDAR pose fit.
- `obl_ground_h.py` (48) usage: obl_ground_h.py VIEW px0 py0 px1 py1 wx0 wy0 wx1 wy1 [out_prefix]
- `obl_overlay.py` (26) usage: obl_overlay.py VIEW x0 y0 x1 y1 scale out.jpg : photo crop blended 50/50 with ortho warped via ground plane (z=0) of the fitted pose imports -> obl_pose
- `obl_pose.py` (45) Camera pose fitting for oblique photos. · used by <- obl_overlay, obl_sift, obl_wire
- `obl_sift.py` (40) usage: obl_sift.py VIEW [iterations] Refine pose by SIFT matching photo <-> ortho warped with current pose, then PnP-RANSAC (ground pts, DTM imports -> obl_pose
- `obl_tower.py` (25) usage: obl_tower.py KEY fit local affine camera for one tower face set (from facade_pts.json), save to data/work/onz/facade_KEY.json, write 
- `obl_wire.py` (18) usage: obl_wire.py VIEW x0 y0 x1 y1 scale out.jpg [minheight] : draw slice outlines (colour by height) projected with pose_VIEW.json onto ph imports -> obl_pose

## Data download and preparation

- `calibrate_ukosne.py` (55) usage: calibrate_ukosne.py NAME -> data/work/NAME/ukosne/shifts.json : per set shift in LOCAL METRES per metre of height (kx,ky) (roof displ
- `detect_cars_ortho.py` (48) Vehicles from the 2025 ortho with a pretrained aerial detector (YOLOv8-OBB, DOTA classes 'small vehicle'/'large vehicle').
- `download_2025.py` (18) Download 2025 GUGiK LiDAR tiles, ortho sheets and aerotriangulation for the Rondo box.
- `download_box.py` (13) usage: download_box.py NAME (reads data/index_NAME.json) -> data/raw/lidar_NAME, data/raw/ortho_NAME.
- `download_onz.py` (12) Download 2025 LiDAR tiles + missing ortho sheet for the Rondo ONZ box (index: data/index_onz_2025.json).
- `fetch_ukosne.py` (28) usage: fetch_ukosne.py NAME HALF_M -> tiles z21 for box NAME (centre from data/work/NAME/box.json) +-HALF_M, sets N,E,S,W (u2022_pop/*_wymas
- `index_box.py` (34) usage: index_box.py NAME LAT LON [half=350] -> data/index_NAME.json (LiDAR + ortho index entries covering the box) + HEAD sizes.
- `make_cars.py` (58) Parked cars from 2025 LiDAR (classes 0/12, 0.4-2.6 m above ground) + 2025 ortho colour.
- `make_facades.py` (17) facades.json -> data/work/onz/tex/<id>.jpg (photo crop) + facades_resolved.json (A,B,z0,z1, homography (t metres,z)->crop UV)
- `make_footprints.py` (37) LiDAR building class -> cleaned footprints with roof/base heights (local coords) -> data/work/buildings.json
- `make_roofs.py` (80) Pitched roofs from LiDAR for BDOT buildings: replaces the stacked-slice 'steps' above the eave by a roof surface.
- `make_slices.py` (51) Stacked-slice LiDAR shapes: for each height slice above ground, polygonise cells whose building roof height >= slice top;
- `make_trees.py` (36) usage: make_trees.py NAME "lidar_glob" X Y -> data/work/NAME/trees.json [{x,y,z,h,r,rgb}] (local coords;
- `ortho_crop.py` (12) usage: ortho_crop.py NAME xmin ymin xmax ymax out.jpg (local metres;
- `prep_blender_inputs.py` (16) DSM 0.25 m -> 0.5 m max-pooled grid (nodata filled from DTM) and ortho 5 cm -> 10 cm JPEG for Blender.
- `prep_box.py` (25) Prepare a 700 m box: ortho crop (5 cm + 10 cm JPEG), DTM 0.5 m, building-class max-height raster 0.5 m.
- `regularise_slices.py` (97) Regularise stacked LiDAR slices against BDOT10k footprints (official outlines).
- `soften_mosaics.py` (9) usage: soften_mosaics.py NAME -> data/work/NAME/ukosne/soft_<k>.jpg : edge-preserving smoothing + slight tone lift of N,E,S,W mosaics (Googl
- `ukosne_mosaic.py` (22) usage: ukosne_mosaic.py NAME -> data/work/NAME/ukosne/<set>.jpg (stitched) + affine.json (local metres -> mosaic px, shared by sets)

## JSON configs in scripts/

`facade_pts.json`, `facades.json`, `hooks.json`, `obl_fit_cfg.json`, `obl_gcps.json`, `onz_crowns.json`, `onz_district.json`, `onz_east_rows.json`, `onz_mid.json`, `onz_panel_west.json`, `onz_parking.json`, `onz_plant.json`, `onz_profiles.json`, `onz_round.json`, `onz_slabs.json`, `onz_sw.json`, `onz_tower_finish.json`, `onz_west.json`, `pdal_bldmask.json`, `pdal_colorize.json`, `pdal_dsm.json`, `pdal_dtm.json`, `pdal_ply.json`, `q22_facades.json`

## Audit and optional trials (note 47)
- city_preview47.py runs guarded paired Blender stills with local culling via city_cull, city_aerials, ram_guard and city_finish.
- city_teatr.py models Teatr Wielki using city_street and city_towers5.
- city_block47_data.py fits five roofs to local heights. city_block47.py builds the block using city_towers8.
- city_audit47.py uses city_photo and city_block47_data for contact sheets, local controls and a separate measurement check.

## City update (note 48)
- city_roofs48_data.py fits six simple roof decks and locates projections using city_block47_data and city_roofs48.
- city_roofs48.py registers five still cameras and builds local additions via city_towers8, city_teatr and city_block47. Used by city_aerials and city_preview47.
- city_preview47.py uses ram_guard, city_cull, city_aerials and city_finish. Named note 48 views use separate preparation and render processes.

## Central roofs and gallery (note 49)
- city_roofs49_data.py validates roof shapes against the surface model and samples local roof colours. Uses city_block47_data.
- city_roofs49.py matches complete live meshes and adds measured roof detail via city_street. Called by city_roofs48.
- city_zacheta.py builds the eastern entrance and skylights using city_teatr, city_street and city_roofs48.
