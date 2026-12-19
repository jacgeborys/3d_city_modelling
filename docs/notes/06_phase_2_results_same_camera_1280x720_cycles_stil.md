# Phase 2 results (same camera, 1280x720 Cycles stills; renders/contact_sheet.png)
Pipeline (all scripts in scripts/): pdal_*.json (DSM 0.25 m, DTM 0.5 m, building-class mask, colourised cloud) -> prep_blender_inputs.py, make_footprints.py -> blender_*_scene.py (shared shot in blender_common.py; run `blender -b -P script -- out.png`, env SAMPLES=n).
Work data in data/work: ortho_5cm.tif (700 m box), ortho_10cm.jpg, dsm_05.npy, dtm_1m.npy, buildings.json (82 footprints from LiDAR class 6), points_rgb.laz / points_rgb_dec3.ply.
- A DSM mesh + ortho: roofs real, facades smeared vertical streaks (nadir photo has no facade pixels). Effort low.
- B (DSM + ortho + neutral walls on steep faces): walls still noisy LiDAR streaks; dropped.
- C LiDAR footprints extruded to measured roof height (flat roofs), real ortho on roofs/ground, neutral grey walls: cleanest, honest (no invented facades). Roof shape lost (flat). Effort low-medium.
- D coloured point cloud (4.4 M pts): sparse on facades, looks like a scan; render was underexposed (my sky/exposure settings, not the data). Effort low, little polish value.
- Weaknesses common to all: ortho has baked morning shadows (2025-04-27 ~10:40 local) and leaning towers (not true ortho); no facade photos exist for this area in open data; no LoD2 file obtained.
- Licence of opendata.geoportal.gov.pl data NOT yet verified (check before publishing).
- Recommendation so far: C as base geometry; upgrade to C+ (DSM roof shapes + vertical LiDAR-footprint walls) and, if facade realism is wanted, obtain oblique frames from BGiK (request draft ready).
