# Warsaw stills review and two pilots, 30 December 2026

Keep Blender and EEVEE. The theatre pilot changed recognition more than the ordinary block. The roof treatment can benefit many more views. Test it on a second block with different roof types and hold out one building for comparison before scaling. Use a researcher, modeller and visual reviewer for a distinctive building. The researcher also reviewed the render in this trial. The first review caught an offset roof and excessive mint on the dome. A large parallel batch would propagate similar mistakes.

## Evidence

All paths below are under output/audit47. views0.jpg through views2.jpg cover the 60 existing stills at thumbnail scale. south, west, rozdroze and laz2 still show older lighting. details.jpg has six native crops. controls.jpg compares three places with local 2022 obliques. The cameras, season and date differ. Treat these as qualitative checks. Priority below reflects visual judgement, without a measured frequency score.

| Priority | What stands out | Examples | Test |
|---|---|---|---|
| 1 | Blurred roof ridges and baked shadows | block_before, krasinski | Fit slopes to the height grid |
| 2 | Repeated windows across unrelated buildings | theatre_before, trinity | Preserve measured storeys and facade breaks |
| 3 | Squares lack people and outdoor activity | mermaid, tower, anna | Dress one square and inspect at native size |
| 4 | Roof projections read as plain dark boxes | slaskow | Vary cap and vent shapes from photo evidence |
| 5 | Uniform pale masonry loses relief | gates, muzeum3 | Compare shaded recesses and stone tone |
| 6 | Large paved areas show repetitive tiling | mermaid, centralny | Vary joints and wear near entrances |
| 7 | Broad river patches have little surface detail | bridge, grota | Check directional reflections at low angles |
| 8 | Plantings repeat in conspicuous rows | onz40 | Compare density against a current photo |
| 9 | Sparse street activity and blank shop fronts | onz, dmowski | Test one populated frontage |
| 10 | Haze flattens distant silhouettes | river, centre | Hold camera and exposure fixed while varying fog |

## What changed in the trials

- theatre_pair.jpg compares the old FID 135683 with a 38,593-face reconstruction. See theatre_refs.jpg and theatre_portico.jpg. Local footprint and height grid informed the massing. Ten columns and 21 upper bays per wing follow photos. The bronze group, trim, glazing and small roof details are simplified. Check rear and sides, roof equipment and the forecourt before integration. The second version fixed a rotated cross roof, roof colours and canopy.
- block_pair.jpg covers four selected buildings, FIDs 67553, 160328, 161918 and 93044. Compare block_ref.jpg. Five fitted sections have median absolute in-sample height residuals of 0.13 to 0.42 m before matching wing eaves. 41 raised clusters suggest stacks. Their identities, facade patterns and materials are inferred. Darker tile and felt improved the second version. Fine equipment on the connecting flat roof is still missing. The pilot has hand-picked IDs, ground values and styles.
- Render data block.json used 3,449 roof triangles. Python 3.14 check314/block.json kept all stack coordinates, with eave differences below 0.001 m and 3,528 triangles. The meshes differ. The JSON writer explicitly converts a NumPy percentile to float.
- First full-city trial stopped at 1.35 GiB free. For the pilots the preview script limits large meshes to about 1,050 m plus face size and uses 65 m of culling margin. This can change distant geometry, shadows and reflections. Use only for local comparisons. All six successful passes used the same local setup, 1920 x 1080, 24 samples, photographic finish. Before, first and revised runs took 44, 51, 48 s for the theatre and 46, 47, 48 s for the block. Logs in output/logs/audit47_local_*.log. Scene and published stills unchanged.

## Reproduce from the prepared scene

Run from the repo root. Python 3.14.11 worked for psutil, OpenCV, NumPy, Pillow, SciPy and Shapely. Blender and QGIS retain their own interpreters. No CUDA test in this trial.

1. If block.json is missing, run `py -3.14 -B scripts/city_block47_data.py`. This writes the primary data file.
2. Run `py -3.14 -B scripts/city_preview47.py theatre block`. The driver skips completed images and reuses raw images. Choose fresh names for revised work. Each module builds on a fresh prepared city in memory.
3. Run `py -3.14 -B scripts/city_audit47.py` for the sheets and separate check314 data. The final images use the _after_v2 suffix. The original comparison baselines use _before.
