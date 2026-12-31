# Historical project notes

For the active scene, use [the current sign-off](PROJECT_HANDOFF.md). The following notes refer to older files.

## Earlier Warsaw fly-through handoff

Written for a fresh chat (Opus). Everything below is on disk in `D:\QGIS\flight_animation`. Also read `README.md` (chronological log) when you need history.

## 1. Goal and rules
- Final product: **20 s, 1080p, smooth camera path, natural light fly-through of part of Warsaw, as photoreal as possible, with accurate current buildings.** Fly-through itself is the LAST stage; user said to forget it until the look is right. Do not render the video without the user's explicit OK.
- Current focus area: **Praga Północ**, centre 52.261683 N, 21.034462 E = EPSG:2180 X=638802, Y=490355. (Earlier area: Rondo ONZ / Rondo Daszyńskiego, box `onz`, tall towers, textures hard. Parked.)
- Data rules: use official sources. Don't present invented facades as real data (generic library textures must be labelled as generic). Don't reconstruct from stitched oblique mosaics *as geometry* (we use them only as colour/texture). The user explicitly approved a small, polite scrape of Warsaw "ukośna" tiles for the project area only; ask before any bulk fetch (announce volume/time first). Warsaw reuse terms: notify the Office about processing; credit MGGP AERO. Licence of opendata.geoportal.gov.pl not formally verified yet (check before publishing).
- User: Polish-language data projects, speaks English; email is private. Prefers: say which files will be created/overwritten before running things; confirm destructive actions; keep README current; token economy (contact sheets, grep before read, summaries not dumps, Edit tool for multi-line edits, background jobs for long runs). Project is NOT a git repo.

## 2. Hardware / software
Windows 11, GTX 1660 Ti 6 GB, 15.4 GB RAM (keep >= 4 GB free), Ryzen 7 4800H, D: ~390 GB free. Blender 5.2.2 at `C:\Program Files\Blender Foundation\Blender 5.2\blender.exe` (Cycles CUDA works; HIP warning harmless). QGIS 3.28.3 bin has PDAL/GDAL: call by full path, **never prepend QGIS bin to PATH**. System Python 3.8 has geopandas, rasterio, pyproj, shapely 2.0.7, scipy 1.10.1, opencv 4.5.5, lxml. **Blender's Python lacks scipy/rasterio/shapely** (preprocess outside, numpy only inside). Run Python with `-I`. Render: `blender -b -P scripts/blender_slices_scene.py -- <ABSOLUTE out.png> zol` (relative output path silently fails).

## 3. Pipeline (box name `zol`; local coords: x = X-638802, y = Y-490355 in metres, z = height above ground z0=84.19 m ASL)
1. `scripts/index_box.py NAME LAT LON` -> `data/index_NAME.json` (GUGiK WFS: 2025 LiDAR + 5 cm ortho tile list). `scripts/download_box.py NAME` -> `data/raw/lidar_zol/*.laz` (6 tiles, 474 MB), `data/raw/ortho_zol/*.tif` (2 sheets, 2.2 GB).
2. `scripts/prep_box.py zol 638802 490355 "<laz glob>" "<ortho1;ortho2>"` -> `data/work/zol/`: `dtm_050.tif`, `bld_max_050.tif` (building max height 0.5 m), `dsm_025.tif`, `ortho_10cm.jpg` (7000x7000, 10 px/m, centre = local 0,0), `dtm_1m.npy`, `box.json`. Box is +-350 m.
3. `scripts/make_slices.py zol 1.5` -> `data/work/zol/slices.json`: building shapes as stacked 1.5 m horizontal slices (26 levels, 1564 polygons, tallest roof 41 m). Per-slice mask smoothing (gaussian 2.5 + closing/opening), mitred closing 1.2 m, adaptive simplify 0.9-2.6 m, `reuse()` keeps previous slice outline unless a wall moved > 0.6 m. Result: walls are vertical and a bit "jagged"/wobbly; **they could be regularised against BDOT10k (`D:\QGIS\BODT10k\budynki.shp`) or OSM footprints** (not done yet).
4. Facade imagery: `scripts/fetch_ukosne.py zol 125` (tiles for central +-125 m only, 5 sets x 529 tiles, 335 MB in `data/raw/ukosne_tiles/zol_{N,E,S,W,O}`), `scripts/ukosne_mosaic.py zol` (stitches to `data/work/zol/ukosne/{N,E,S,W,O}.jpg` + `affine.json`: `[u v] = [x y 1] @ A`, 21.85 px/m, max err 0.06 px), `scripts/calibrate_ukosne.py zol` -> `shifts.json`, `scripts/facade_shear.py zol` -> `shear.json`, `scripts/soften_mosaics.py zol` -> `soft_{k}.jpg`.
5. Trees: `scripts/make_trees.py zol "<laz glob>" 638802 490355` -> `data/work/zol/trees.json` (1511 trees: x, y, zg=ground z local, h=height, r=radius, rgb from ortho) from LiDAR class 4-5 canopy-height-model peaks (sigma 1 m smoothing, 9x9 max filter, h >= 3 m).
6. Scene: `scripts/blender_slices_scene.py` (+ `blender_common.py`: camera, sky, exposure, device). Env flags: `POLISH=1` (soft textures, trees, bigger softer sun, far ground plane), `NOUK=1` (no ukosne textures), `NOSHEAR=1`, `NOTREES=1`, `NOFAC=1` (Rondo hand facades), `CAMLOC=x,y,z`, `CAMTGT=x,y,z`, `LENS`, `SAMPLES`. **Do not use HAZE (world volume scatter) - renders pure black in Cycles.**

## 4. Key spatial facts for the facade work (the part needing deep thinking)
The Warsaw "ukośna" 2022 imagery is served as XYZ JPEG tiles `https://ukosne.um.warszawa.pl/Data/<set>/21/<x>/<y>.jpg`; sets used: `u2022_pop/{N,E,S,W}_wymaskowane` (directional oblique mosaics, rectified onto a Web-Mercator grid like an orthophoto but showing the facade side) and `2022` (near-nadir). Tile index: x = lon-based, y = Mercator (standard slippy at z21, tile centre of box approx x 1171099-1171121, y 690226-690248). 256 px tile ~ 11.7 m, ~21.85 px/m.

**Mapping a wall point to the right mosaic (this works, ~35/37 patches agree):**
- A wall point at local (x, y) with height-above-ground zr is found in directional mosaic k at plan position `(x + kx*zr, y + ky*zr)`, then through affine A to pixels.
- Measured roof shift per metre of height (local x east, y north): N (-0.02, 0.97), E (1.01, 0.01), S (0.00, -1.07), W (-1.12, -0.04). I.e. ~45 deg view, shift away from camera direction; layer N shows the SOUTH-facing walls... precisely: the set is chosen where the wall normal opposes the roof-shift vector (`-(n . shift) > 0.3`, best score wins).
- Per-wall correction `dl` (m/m height) along the wall direction, found by maximising variance/mean of the column gradient profile (vertical window edges) over dl in [-0.5, 0.5]; applied if gain > 12 %. 228 of 378 walls corrected, |dl| ~ 0.1-0.2.
- Clamp: lowest 2 m of walls use zr >= 2 m to avoid cars/trees/pavement smear.
- Known unresolved: shift is not truly constant (tilted camera, lens, frame-to-frame variation), so verticals can still lean; wall bottoms smear; some walls face no camera well -> stay grey; areas outside the fetched +-125 m are grey. Towers (> ~60 m) failed in Rondo ONZ with this k model.
- Alternative idea not yet tried: fit k per building (not per direction) from the building's own roof edge vs LiDAR roof outline.

## 5. What the user dislikes now (latest feedback, in order)
1. "Textures directly stuck look like flat stickers; I still don't like the facades" -> wants **real window geometry** (inset windows, frames, balconies) instead of a bitmap.
2. Trees look like lollipops (`renders/J_zol_steep.png`, `I_zol_polish2.png`) -> wants proper tree assets (asked about Unreal Engine trees).
3. Roofs flat/washed (ortho with baked shadows); building shapes a bit jagged; distant buildings grey; overall "ugly", wants "almost realistic", softness similar to Google 3D.
4. Render time ~8 min per 1280x720 still (20-32 samples, 4,500 icosphere tree parts) - too slow to iterate.

## 6. Ideas / options to evaluate (my analysis, not decided)
**Facades**
- A. *Procedural window geometry from detected grid* (best quality): per wall, rectify the facade patch (use mapping in section 4), detect floor lines (horizontal edge projection, period ~2.7-3.2 m) and window columns (vertical edge projection / FFT, panel blocks have very regular rhythm), classify window vs wall by brightness/colour, then generate inset window quads + frames + sill + glass material (Blender geometry nodes or Python bmesh); wall colour = median of non-window pixels; balconies from protruding LiDAR is not possible (too fine) -> use dark/light mask cues, or skip. Resolution limit: window ~20-30 px wide at 21.85 px/m, so detect rhythm, not detail.
- B. *Textured + parallax/normal map* from the window mask: cheap, real depth at oblique angles.
- C. *Hybrid*: keep tile as albedo, add thin geometry frames/sills/balconies on top.
- D. *Generic tileable Polish panel-block library textures* (label as generic, not real data).
- E. Keep stickers but soften/clean (low effort, low payoff).
**Trees**: (1) Blender add-ons/CC0 packs (Poly Haven, Botaniq, Geo-Scatter) instanced at the 1,511 LiDAR positions with LiDAR height/radius scaling; (2) Unreal/Quixel Megascans/Fab (check licence for use outside UE); (3) better procedural crowns (noise-displaced clusters, darker, no visible trunk under crown); (4) billboards/cards for distance.
**Engine**: Blender Cycles (photoreal, slow) vs Eevee Next (fast, good for animation) vs Unreal 5 (Nanite/Lumen, real-time, best foliage; requires exporting meshes+textures and rebuilding) vs Three.js/Cesium (interactive only). Google Photorealistic 3D Tiles cannot be used to generate/record video.
**Other quality**: darken/desaturate roofs and remove baked ortho shadows (or use dsm shading), roof materials + rooftop detail from LiDAR; ambient occlusion; distance fade done in compositor (not world volume); replace the flat green far-ground plane with real terrain/ortho; regularise footprints (BDOT10k/OSM); fetch the remaining ~12,000 tiles for the full 700 m box (~1.5 GB, ~15 min at 3 parallel); speed up: instance trees as one shared mesh, test at 960x540 / 12 samples, Eevee for the final animation.

## 7. Recommended order
DONE 2026-12-15 (README "Look pass 2"): 1) speed (instancing, FAST=1; 26 s/still), 2) procedural trees (Poly Haven had nothing suitable), 3) window geometry (8 walls pass the quality gate), 4) roofs/exposure/compositor haze, plus BDOT10k footprints (REG=1).
DONE pass 3 (see README 'Look pass 3'): modelled facades (no stickers), occlusion test, LiDAR balconies, pitched roofs, cars from ortho; outputs now in output/.
NEXT (old list, partly done): a) loggia/balcony facades (wide openings + rails; most Praga blocks), b) wall tops on pitched roofs (cut wall at eave, roof from LiDAR), c) trunk taper/lean, more tree variants, d) fetch remaining ~12k ukosne tiles (ASK user), e) Eevee vs Cycles timing at 1080p, f) only then the 20 s camera path with the user's OK.

## 8. Files to know
Scripts: `D:\QGIS\flight_animation\scripts\` (listed in section 3; older Rondo-ONZ fitting tools `obl_*.py`, `make_facades.py` are superseded). Renders: `renders\` (`G_zol_slices.png` grey geometry, `H_zol_tex.png`/`H_zol_tex2.png` first textures, `H_shear_compare.jpg` before/after shear, `I_zol_polish2.png`, `J_zol_steep.png` latest). Rondo ONZ data/results in `data\work\onz\` and `data\work\obl2022\` (`pose_E.json` there is a BAD fit - ignore). Parallel tree-mapping project: `D:\QGIS\lidar\trees` (0.5 m height-above-ground tiles `data/lidar/warszawa/<X>_<Y>.tif`, canopy 1 m tiles, README) - can cross-check heights; BDOT10k at `D:\QGIS\BODT10k`. Full chat transcript: `C:\Users\Asus\.claude\projects\D--QGIS-flight-animation\ce8591c8-68bf-4101-b533-7f4fcbcaa58d.jsonl`.
