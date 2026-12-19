# Finishing the Rondo ONZ buildings

The deliverable is a verified Blender scene and two full-resolution stills of central Warsaw. Prioritize buildings visible from the existing skyline and aerial cameras. Use a closer view to check window scale and balcony depth. Keep vegetation, lighting experiments and animation for later.

## Starting point

Use [ONZ_panel_z21.blend](../output/ONZ_panel_z21.blend) for incremental edits. [Detail](../output/renders/ONZ_panel_z21_detail.png) · [Row](../output/renders/ONZ_panel_z21_row.png) · [Detections](../output/diagnostics/ONZ_panel_z21_matches.jpg) · [Manifest](../output/diagnostics/ONZ_panel_z21_manifest.json)

The southwest family has six 5.75 m bays and twelve floors. LiDAR sets floor spacing. The SW 3 and SW 4 photos yielded 49 and 40 triple-window matches. The fitted group width is about 2.41 m, visible glass height 1.00 m and alternating shift 0.50 m. Frame allowance, balcony geometry, end bays, absolute placement and colours remain estimates. SW 1 and SW 2 use the transferred layout. The previous 249-wall scan found ten leads and zero fully accepted uniform grids.

## 1. Test the pattern on two unseen elevations

1. Start with west walls 2002 + 1996 and 2008 + 2009. Read the fitted spans from [the fit](../output/diagnostics/ONZ_panel_z21_fit.json). Use the full spans and floor limits so the lower survey slices and stepped upper parts are both covered.
2. Extend [the tile planner](../scripts/onz_window_tiles.py) to accept these wall chains. Project the four corners into the E layer, check registration and tile coverage, then count unique missing tiles. The old E export clips this area. Check a sample for actual coverage. The existing launcher targets SW 3 and SW 4 only.
3. Use [the zoom probe](../scripts/onz_zoom.py) with the user-confirmed viewer zoom 21. Check the cache first. Before bulk transfer, report tile count, expected MB and duration, and request approval. Use the local launcher if session networking fails. Keep downloads resumable and validate JPEGs. Use an alternate view or retain the inferred label for occluded walls.
4. Run the existing three-light detector on comparable crops before tuning it. Save overlays and a small table of matches, supported rows and columns, opening width, glass height, stagger and LiDAR pitch. Treat the current support checks of 24 matches, six rows and four columns as a first screen for full façades. Inspect missed edges and balcony false positives.
5. Accept a family transfer only when the alignment and pane count agree visually and the dimensions agree with the reference pair. Start with the existing 0.15 m tolerance for each shared measurement. Record any failure and its cause. Route different layouts to a separate template. Preserve measured dimensions and absorb span differences at the ends.

## 2. Make the detector reusable

- Replace crop-specific pixel offsets in [onz_panel_grid.py](../scripts/onz_panel_grid.py) with scale and phase estimates derived from the registered image, LiDAR floor spacing and repeating features. Fit even and odd rows separately. Check both row phases and use perspective correction for oblique views.
- Keep SW 3 and SW 4 as regression examples. Recheck SW 1 and SW 2 after changes. Track accepted matches, false positives and processing time per wall. Store source tile IDs, measurements, inferred fields and rejection reasons alongside each fit.
- Inspect the four north ends as a group. Establish their actual opening pattern before choosing a template. Then use [the review list](../output/diagnostics/ONZ_review.html) and [window leads](../output/diagnostics/ONZ_windows_review.jpg) to rank visible, repeated façades. Wall 2397 is a candidate for mixed window widths. Prioritize a second family only when it appears on several visible walls.

## 3. Build and verify in batches

- Use the reviewed manifest and [slab geometry](../scripts/slab_facades.py). Generate individual panes nearby and simplified glazing at distance with matching opening boundaries. Preserve measured silhouettes and existing detailed faces. Assign each wall once.
- For replacement of the original four west walls, rebuild from ONZ_profiles.blend to avoid double geometry. For new walls, branch from the latest verified core. The original source folder is output/diagnostics/ONZ_windows_z21_20261218_010126. Reproduce the original fit with the commands below, replacing FRESH_TAG with a new stem. Run from the project root in PowerShell.

```powershell
$python = 'C:/Program Files/QGIS 3.28.3/apps/Python39/python.exe'
& $python -B -I scripts/onz_panel_grid.py ONZ_windows_z21_20261218_010126 FRESH_TAG
& $python -B -I scripts/onz_panel_west.py output/diagnostics/FRESH_TAG_manifest.json
& $python -B -I scripts/onz_run.py final FRESH_TAG output/diagnostics/FRESH_TAG_manifest.json detail row
```

- Check each command succeeded before continuing. Use fresh output names, absolute Blender paths, logs under output/logs/ and roughly 4 GiB free RAM. Verify the reopened scene, near and far glass visibility and prior façade counts. Compare one small paired sheet first. Rerender only affected views.

## 4. Finish the skyline

Rebuild the 2.6 × 1.9 km context from the latest verified core with [onz_context_render.py](../scripts/onz_context_render.py) and output/diagnostics/Warsaw_ONZ_context_refined_data.json. The [earlier wide scene](../output/Warsaw_Centre.blend) predates the new west walls. Use the existing skyline and aerial cameras to rank remaining visible errors. Keep generic context geometry restricted to explicitly reviewed IDs.

Give Złota 44 and Cosmopolitan their own photo references and individually fitted façades. Check each tower's identity against its footprint first. Exclude ONZ_tower_finish and Warsaw_Buildings_preview from the build chain. Preserve the Palace's stepped silhouette. Check obvious roof projections, repeated textures, blank faces and seams in the final framing.

Finish when both 1920 × 1080 stills have been visually checked, the packed scene reopens, geometry checks pass and remaining inferred or unresolved surfaces are listed. Save the verified output paths and next decision in README lines 5–9.
