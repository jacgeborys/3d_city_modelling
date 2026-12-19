# Warsaw fly-through (Rondo Daszyńskiego, ~0.5 km²)

Goal: photorealistic 20 s, 1080p fly-through with accurate, current buildings. Real data only; no invented facades.

**19 December 2026 | Corrected tower IDs** [Verified scene](output/Warsaw_Central_v2.blend) | [Location key](output/renders/Warsaw_Central_v2_locations.png) | [Corrected comparison](output/renders/Warsaw_Central_v2_before_after.png) | [Wide](output/renders/Warsaw_Central_v2_comparison.png). Keep [Q22](output/Q22_September.blend) as the prior control. Stills only pending explicit camera path and video approval.
SKYSAWA at Świętokrzyska 36 is the dark tower with a low wing between Spektrum and WFC, local centre near (146,100). [SKYSAWA fit](output/diagnostics/SKYSAWA_fit.json) uses the surveyed south plane and roof hull, other walls regularized. [Spektrum and WFC fits](output/diagnostics/Spektrum_WFC_fit.json). All three have inferred window, office and roof details. The superseded Warsaw_Central scene, sheets and legacy Cosmopolitan_ONZ, Cosmopolitan_fit and Cosmopolitan_*_office_z21 files mislabeled SKYSAWA.
Cosmopolitan at Twarda 4 is the bluish tower behind Spektrum near (228,272). Its 335 earlier framing pieces are visible again. Next consider that tower individually using a fresh ID and local survey. Also review lower blocks between Spektrum and SKYSAWA, then InterContinental, Zlota 44, Palace, Zlote Tarasy and residential blocks. Streets, traffic, baked shadows and repeated distant blocks remain weak.
Rebuild with python -B scripts/onz_run.py preview FRESH_TAG output/diagnostics/Warsaw_Central_v2_manifest.json cluster duo or final to save and verify. Other views include comparison, twarda and financial. scripts/onz_landmarks.py checks visible geometry against both tower locations. Same September light and shallow focus in twarda. Fresh names, preserve originals, keep 4 GiB free. Python 3.14 default, py -3.8 CUDA available. 1587 inferred crowns, 232 estimated cars.
18 Dec NESW z21 approved run ended with two gaps. Verified 154358/154360 nonempty planned tiles across caches. E 1171020/690533 and S 1170838/690503 unreachable from session. When connected retry QGIS Python -B -I -u scripts/onz_area_tiles.py scene --fetch-limit 2. Probe and ask before new bulk downloads. Keep 4 GiB free.

## Historical status (2026-12-15, end of look pass 3)
- Area: Praga Północ box `zol`. Look pass 3 done: modelled facades instead of photo stickers (occlusion-checked dominant colours, windows, LiDAR balconies), pitched roofs from LiDAR, cars from the 2025 ortho (YOLOv8-OBB). 1920x1080 still at 64 samples: ~80 s.
- Outputs live in `output/` (renders/, diagnostics/, logs/). The old `renders/` folder was deleted with user OK on 2026-12-15; `output/renders/2026-12-15_before_J_steep.png` is the "before" reference.
- Current command: `POLISH=1 REG=1 PROC=1 [FAST=1] [RES=1920,1080] blender -b -P scripts/blender_slices_scene.py -- <ABS out.png> zol`
- Data chain (rerun in this order after changing footprints): `regularise_slices.py zol` -> `make_roofs.py zol` -> `facade_shear.py zol slices_reg` -> `facade_model.py zol slices_reg` (~5 min) -> render. Cars: `detect_cars_ortho.py zol` (run from data/work/zol, needs ultralytics + yolov8s-obb.pt).
- Next (not started): recessed loggias, grass/ground detail, remaining ukosne tiles (needs user OK), Eevee vs Cycles timing, then the camera path (only with user OK).

## Hardware / tools (checked 2026-12-15)
- GPU GTX 1660 Ti 6 GB (no RTX/RT cores; Cycles via CUDA/OptiX-less), RAM 15.4 GB, Ryzen 7 4800H 8c/16t.
- Disk: D: 404 GB free, C: 47 GB free. Work on D:.
- Blender 5.2.2 LTS, QGIS 3.28.3 (gdalinfo, pdal included), ffmpeg 9.0.2, Python 3.8 (geopandas, rasterio, pyproj, shapely, owslib, torch 2.4 cu121).
- Not installed: RealityScan / COLMAP.

## Source findings (Phase 1)
- GUGiK ortho WMS (StandardResolution / HighResolution): open, "no access restrictions", Geoportal terms. HighRes = 10 cm or better, newest-best per sheet (per-sheet year not in capabilities; sheet index needs correct WFS URL, guessed ones returned 401).
- GUGiK LoD2 buildings: CityGML 2.0, state 2017 (CAPAP, 10 voivodeships, flat roofs per attribute notes); LoD1 layers 2019/2021/2022/2024 (prisms, roof height = LiDAR median). Download via Geoportal "Pobierz dane" > Topografia > Modele 3D budynków.
- GUGiK LiDAR: whole country, 4-20 pts/m2 (cities highest); WFS index by year 2018-2025 (EVRF2007) and 2010-2019 (KRON86). Warsaw year/density still to confirm from the sheet index.
- GUGiK 3D mesh ("Modele siatkowe") exists as a download category; Warsaw appears in a GUGiK 2026-27 production plan (year unconfirmed). Check availability for Warsaw in Geoportal.
- GUGiK oblique photos: sold on application, not free.
- Warsaw WMS (wms.um.warszawa.pl/serwis): Fees "None", AccessConstraints "None whatsoever" in capabilities; rasters FOTOPLAN 2011-2021 (+2018 N/E/S/W oblique-direction layers), ORTOFOTO 2005-2013. Reuse page (mapa.um.warszawa.pl/en/warunki.html) is JS-rendered; contact BGiK to confirm terms (reported duty to notify the Office about processing). No 3D building layer found in WFS (only 2D GEODEZJA_BUDYNKI).
- ukosne.um.warszawa.pl viewer: shows years 2016 (left), 2019 (centre/right). Viewer only; no download.
- Warsaw map portal is replaced by a new version on 2026-09-02 (already past); URLs may have changed.

## Confirmed for Rondo Daszyńskiego (GUGiK WFS indexes, queried 2026-12-15, 700 m box, EPSG:2180 ~635477, 486738)
Open-data base: https://opendata.geoportal.gov.pl (index services listed on geoportal.gov.pl/pl/usluga/uslugi-pobierania-wfs/; pattern https://mapy.geoportal.gov.pl/wss/service/PZGIK/<svc>, WFS 2.0.0 returns GML only).
- LiDAR (point cloud LAZ): 2025 (12 pts/m2, dz 5 cm, ref GK-FOTO.6201.5.2025), 2023 (12 pts/m2), 2022 (15 pts/m2). NMPT 0.5 m grid same years.
- Orthophoto sheets N-34-138-B-d-2-4: 2025 RGB 5 cm (1 GB sheet), 2024 CIR 25 cm, 2023 RGB 5 cm.
- Vertical aerial frames with projection centres (nadir, 5 cm GSD, RGB): 2021-04-28, 2022-05-10 (+CIR), 2023-09-05, 2025-04-27 (only 3 centres in box, likely edge of block). Frame thumbnails/downloads on opendata.geoportal.gov.pl.
- Aerotriangulation zips (EO parameters) available for Warsaw blocks (2019, 2022, 2023 refs; 2025 not seen).
- 3D mesh index (NMT/WFS/ModeleSiatkowe3D) and oblique orthophoto index (ORTO/WFS/skorOrtoUkosne): NO coverage at Rondo.
- LoD2 CityGML: still to confirm Warsaw coverage via BDOT/Geoportal download.

## Downloaded (2026-12-15) into data/raw (untrusted raw data; script scripts/download_2025.py, URL index data/index_2025.json)
- lidar_2025/: 4 LAZ tiles (288 MB), ~10 M points per tile (~30 pts/m2 incl. all returns), classes 0-12. Flight date in GpsTime: see below.
- ortho_2025/: 2 GeoTIFF sheets N-34-138-B-d-2-2 and -2-4, 5 cm RGB, EPSG:2180 (PL-1992), ~44k x 47k px each, ~2.1 GB total.
- aerotriangulation_2025/: 2 zips (block 1310, PL-1992 and PL-2000s7): camera, control, model, photo, CSF project (not yet extracted). The AT block is the 2025-04-27 flight; only 3 frame centres fall in the box.
- Not downloaded: NMPT (derivable from LiDAR), full-res frames (only thumbnails indexed), LoD2 files (2017 coverage layer WMS covers the box, but no file link found yet; use Geoportal "Pobierz dane" > Modele 3D budynków, or LoD1 2024 as fallback).

## Phase 2 results (same camera, 1280x720 Cycles stills; renders/contact_sheet.png)
Pipeline (all scripts in scripts/): pdal_*.json (DSM 0.25 m, DTM 0.5 m, building-class mask, colourised cloud) -> prep_blender_inputs.py, make_footprints.py -> blender_*_scene.py (shared shot in blender_common.py; run `blender -b -P script -- out.png`, env SAMPLES=n).
Work data in data/work: ortho_5cm.tif (700 m box), ortho_10cm.jpg, dsm_05.npy, dtm_1m.npy, buildings.json (82 footprints from LiDAR class 6), points_rgb.laz / points_rgb_dec3.ply.
- A DSM mesh + ortho: roofs real, facades smeared vertical streaks (nadir photo has no facade pixels). Effort low.
- B (DSM + ortho + neutral walls on steep faces): walls still noisy LiDAR streaks; dropped.
- C LiDAR footprints extruded to measured roof height (flat roofs), real ortho on roofs/ground, neutral grey walls: cleanest, honest (no invented facades). Roof shape lost (flat). Effort low-medium.
- D coloured point cloud (4.4 M pts): sparse on facades, looks like a scan; render was underexposed (my sky/exposure settings, not the data). Effort low, little polish value.
- Weaknesses common to all: ortho has baked morning shadows (2025-04-27 ~10:40 local) and leaning towers (not true ortho); no facade photos exist for this area in open data; no LoD2 file obtained.
- Licence of opendata.geoportal.gov.pl data NOT yet verified (check before publishing).
- Recommendation so far: C as base geometry; upgrade to C+ (DSM roof shapes + vertical LiDAR-footprint walls) and, if facade realism is wanted, obtain oblique frames from BGiK (request draft ready).

## Oblique (facade) sources found 2026-12-15
- Warsaw official WMS wms.um.warszawa.pl/serwis has RASTER_FOTOPLAN_2018_N/E/S/W ("fotoplan skosny 2018", ground-rectified oblique mosaics, 8 cm). GetMap works (EPSG:2180, SRS in WMS 1.1.1). Test tiles: renders/oblique2018_{N,E,S,W}.jpg, renders/oblique_contact.jpg. Weakness: 2018 = Rondo area still under construction (stale), facades are foreshortened strips, not raw frames; tilt unknown.
- ukosne.um.warszawa.pl viewer (2016, 2019) uses its own tile pyramid (ukosne.pl "kafle" via obfuscated settings.js), not an OGC service; NOT scraped. 2019/newer oblique data to be requested from BGiK (see request_BGiK_oblique_frames_PL.md).
- GUGiK oblique index (skorOrtoUkosne) and 3D mesh index have no coverage at Rondo.

## Oblique facade test (C2) - 2026-12-15
- CORRECTION: the ukosne.um.warszawa.pl viewer shows 2022 oblique photomaps (user confirmed). Official page (architektura.um.warszawa.pl/udostepniane-dane): "Fotoplany ukosne 2022", flown 13 Apr + 9-11 May 2022, 5 cm, 1491 sheets 1:1000 per direction N/S/W/E, GeoTIFF. 2018 set: 8 cm, 388 sheets, flown 8-15 Apr 2018. Only 2018 is in the public WMS (wms.um.warszawa.pl/serwis; 2022 layer names rejected). 2022 needs BGiK request (draft updated) or a WMS URL from the viewer's WMS panel. Viewer tiles are NOT scraped.
- Pipeline (works with any rectified oblique mosaics): scripts/fetch_oblique2018.py (WMS tiles -> data/work/obl2018_{N,E,S,W}.jpg + vert2018.jpg, 1 km box, 15 cm), scripts/calibrate_oblique.py (roof template matching), scripts/blender_lod1_obl_scene.py (each wall samples the mosaic whose camera sees it: uv = base + k*height*u, u = direction away from camera).
- Layer semantics (empirical): layer S = camera north of building looking south, sees north walls, roofs shift south. N sees south walls (shift +y), E sees west walls (shift +x), W sees east walls (shift -x).
- Calibrated k (roof shift per m height, noisy): N 1.2, E 1.0, S 0.84, W 0.84. Displacement is NOT constant across a mosaic (depends on distance from each frame's nadir), and tall towers (>60 m) matched shifts of only ~35-45 m, so global k fails for towers.
- Result (renders/C2_lod1_oblique2018.png): low/mid-rise facades look real (windows, glass); towers and buildings newer than 2018 get garbage (streaks, construction site pixels). Needs per-building k or, better, true projection from raw frames with camera parameters / the 2022 sheets.

## User-exported 2022 oblique views (Obliview) - 2026-12-15
- data/raw/export_obique_2022/: 5 PDFs from the Warszawa Ukosna viewer (jsPDF, no georeference). Each = one JPEG 14043x9933 px (+ 257x44 "MGGP AERO" credit logo). Extracted losslessly to data/work/obl2022/v{0..4}_0.jpeg; contact.jpg = overview.
- They are true perspective oblique photos (2022), NOT rectified mosaics: facades visible with windows. Native detail is soft (viewer upsampling; ~15 px per floor on a tower crop). PDF placement is 2:1 while the image is 1.41:1: check for stretching when fitting a camera.
- No camera parameters: need pose recovery (PnP) from control points (LiDAR roof corners <-> pixels) per view, then project onto walls.
- Rondo ONZ (Nominatim): 52.23307 N, 20.99810 E. Needs new 2025 LiDAR tiles + ortho for that box (not downloaded yet).
- Plan: stacked-slice LiDAR shapes (footprint per ~2.5 m height slice) so towers like Warsaw Spire keep their full 3D profile, instead of one extruded prism per building.

## Rondo ONZ (centre 52.23307N 20.99810E = EPSG:2180 636409, 487105) - stacked-slice geometry (candidate E)
- Exports renamed by user: data/raw/export_obique_2022/export_Obliview {N,E,S,W,O}.pdf (O = near-vertical view, presumably). Extracted copies: data/work/obl2022/{N,E,S,W,O}.jpeg (14043x9933).
- New 2025 data: data/raw/lidar_2025_onz/ (4 LAZ, 318 MB), ortho sheet N-34-139-A-c-1-1 (+ existing 138-B-d-2-2) in data/raw/ortho_2025/. Download script scripts/download_onz.py, index data/index_onz_2025.json.
- scripts/prep_box.py NAME X Y lidarglobs orthos -> data/work/NAME/ (dtm_050, bld_max_050, dsm_025, ortho_5cm.tif, ortho_10cm.jpg, dtm_1m.npy, box.json). scripts/make_slices.py NAME 1.5 -> slices.json (132 absolute-level slices, 3519 polygons, tallest roof 195 m ~ Skyliner). scripts/blender_slices_scene.py -- out.png NAME renders it.
- renders/E_onz_slices.png: full tower profiles (setbacks, spires, rooftop plant) from LiDAR; neutral grey walls, real ortho on tops/ground. Next: fit a pinhole camera per oblique view (control points) and project facades onto the slice walls.

## Files
- request_BGiK_oblique_frames_PL.md: draft request (Polish) for raw oblique frames + camera parameters + 3D mesh.

## Smoothed slices (Rondo ONZ)
`make_slices.py` now blurs each slice mask (SIG=2.5 px), simplifies at 0.9 m and reuses the previous slice's outline unless the wall moved >~0.6 m (TOL), so flat walls stay flat while setbacks/roof levels/diagonal walls remain as steps. Render: `renders/E_onz_slices_smooth.png`. Previous version kept as `data/work/onz/slices_raw.json`.
Oblique-photo camera fitting (E view) not solved yet: hand GCPs ambiguous, photo-vs-LiDAR NCC search failed (score ~0); options pending with user (manual GCPs / BGiK request / skip facades).

## Oblique 2022 camera fitting (Rondo ONZ) - status: NOT solved
Tried: hand GCPs (roundabout island, Q22 roof tip) -> inconsistent; SIFT photo<->warped ortho -> too few inliers; DE search on LiDAR-splat vs photo band-pass NCC (obl_fit.py) -> score ~-0.02..-0.06 (no real match), overlay wrong scale. Photo E heading deduced from shadows ~ESE (camera WNW of scene), but photo scale/vertical stretch look inconsistent with a plain pinhole (export may be resampled/stretched). `pose_E.json` currently holds a bad fit - do not use.
Idea not yet done: per-facade homography (4 photo corners of a tower face -> flat texture on the LiDAR wall), no camera needed; or obtain raw frames + camera params from BGiK (request_BGiK_oblique_frames_PL.md).
Tools: obl_crop.py, ortho_crop.py, obl_pose.py, obl_overlay.py, obl_wire.py, obl_sift.py, obl_fit.py (+ obl_fit_cfg.json, obl_gcps.json).

## Per-face facade textures (Rondo ONZ)
Approach: no global camera. `scripts/facades.json` lists faces (view, wall A->B in local m, z0..z1, 4 photo corners TL,TR,BR,BL). `make_facades.py` crops photo regions to `data/work/onz/tex/<id>.jpg` + `facades_resolved.json`; `blender_slices_scene.py` assigns matching slice walls (within 3 m of A-B, facing the same way) a UV from the (t,z)->photo homography (env NOFAC=1 disables).
Done: Q22 west face (v2->v0 of its roof polygon, z68-157) from photo E. Render: renders/F_q22_compare.jpg (grey vs textured).
Local scale in photo E near Q22: ~24.5 px/m northward, ~14.6 px/m eastward-depth, ~19.3 px/m vertical; photo E looks ~east (left=north). Q22 DSM polygon misses the dark-glass fin (LiDAR drop-out on glass).
Open: WFC / Zlota 44 / id14 faces - tower identification in the photo not yet certain (affine overlay in data/work/obl2022/aff_E.jpg).

### WFC (Warszawskie Centrum Finansowe) - confirmed via OSM way 30621656 (Emilii Plater 53)
OSM footprint matches LiDAR block id13 at local (238,49): long slab ~70x30 m, high SW block, curved lower NE roof. Overpass result saved: data/work/onz/osm_wfc.json.
Facade WFC_W (west end, LiDAR roof-level wall (204.2,50.3)->(212.2,24.8), z52-148) textured from photo E; Q22_W corrected to the full chain v3->v0 (25.5 m). Lateral photo scale ~14 px/m (consistent between Q22 and WFC), vertical ~19 px/m. renders/F_wfc_compare.jpg.
Bottom of WFC_W is the foreground-building occlusion line (z~52 is an estimate from the vertical scale).

## ukosne.um.warszawa.pl tiles (user-approved small scrape, Rondo ONZ / WFC area only)
Viewer = OpenLayers + XYZ jpg tiles: https://ukosne.um.warszawa.pl/Data/<set>/21/<x>/<y>.jpg (z21 = 4.57 cm/px). Sets seen: 2022, 2018, u2022_pop/{N,E,S,W}_wymaskowane (directional oblique mosaics, 2022). Georeferenced (Web Mercator tile grid).
Test block: tiles x 1170916-1170922, y 690502-690508 for N,E,S,W,2022 (245 tiles, 31 MB) in data/raw/ukosne_tiles/<set>/<x>_<y>.jpg; mosaics + sheet in data/work/onz/ukosne/. Much sharper than the PDF exports (~21 px/m vs ~14 px/m). Tile centres: WFC 1170919/690506, Q22 1170910/690501, ONZ roundabout 1170898/690509.
Terms: Warsaw reuse page asks to notify the Office; MGGP AERO credit. Keep scrape small; ask user before any bulk fetch (full 700 m box = ~3600 tiles per direction).

## Praga Polnoc box "zol" (52.261683, 21.034462; EPSG:2180 638802,490355)
Downloaded (2025 GUGiK): LiDAR 6 tiles (474 MB, data/raw/lidar_zol), ortho 5 cm 2 sheets (2.2 GB, data/raw/ortho_zol) via scripts/index_box.py + download_box.py. Prepared with prep_box.py -> data/work/zol (ground z0 84.2 m); make_slices.py zol -> 26 levels, 1564 polygons, tallest roof 41 m. Render: renders/G_zol_slices.png (CAMLOC=-230,-300,85 CAMTGT=0,0,10 LENS=26).
Available from parallel project D:/QGIS/lidar/trees: data/lidar/warszawa/<X>_<Y>.tif (500 m tiles, 0.5 m height above ground, 2025), warszawa_canopy (1 m canopy), D:/QGIS/BODT10k buildings -> planned: 3D trees from canopy tiles, footprint cross-check.

### Facade textures from ukosne tiles (box zol, central 250 m) - WORKING
Pipeline: fetch_ukosne.py zol 125 (2,645 tiles, 335 MB; sets N,E,S,W,O) -> ukosne_mosaic.py zol (mosaics + affine local m -> px, 21.85 px/m) -> calibrate_ukosne.py zol (edge-NCC roof patches vs nadir set O; roof shift per m height: N(-0.02,0.97) E(1.01,0.01) S(0.00,-1.07) W(-1.12,-0.04); 33-37 inliers of ~37) -> blender_slices_scene.py applies mosaic to walls automatically (set chosen where wall normal opposes the roof shift; UV = affine(x+kx*zrel, y+ky*zrel); zrel = height above DTM; NOUK=1 disables). Render: renders/H_zol_tex.png (2189 wall faces textured).
Known limits: trees/cars/ground at wall bottoms smear up the walls; walls hidden from all four cameras or outside the fetched tiles stay grey; tiles = ~1 m of facade per metre of height at 21.85 px/m. Full 700 m box would need ~12k more tiles (~1.5 GB, ~15 min).

### Polish pass (Praga box zol)
- facade_shear.py zol -> ukosne/shear.json: per-wall along-wall shift correction (m/m height) maximising vertical-edge sharpness (228 of 378 walls corrected, |dl| ~0.1-0.2); scene applies it unless NOSHEAR=1. Aim: window columns parallel to wall edges.
- soften_mosaics.py zol -> ukosne/soft_{N,E,S,W}.jpg (bilateral + blur + lower contrast); used when POLISH=1. Lowest 2 m of walls clamped (less ground/car smear).
- make_trees.py zol "<laz glob>" X Y -> trees.json (1511 trees from LiDAR class 4-5 CHM peaks); scene builds 3-blob crowns + trunks (POLISH=1, NOTREES=1 disables).
- POLISH=1 also: softer/larger sun, brighter exposure, green far-ground plane. World volume haze (HAZE) renders BLACK in Cycles - do not use.
- Render I_zol_polish2.png: 32 samples took ~8 min at 1280x720 with trees (slow: 1511 trees x 3 icospheres).

### Look pass 2 (Praga box zol, 2026-12-15)
- **Footprints**: `regularise_slices.py zol` -> `slices_reg.json` (slices.json kept). BDOT10k `budynki.shp` (229 bldgs in box, has LICZ_KONDY floors). LiDAR slice outlines are ~1-1.5 m WIDER than BDOT on each side (balconies/eaves; no offset, FFT check 0.25 m) -> BDOT = wall line. Per slice: matches BDOT union within a 2 m band -> exact BDOT outline (796); else clip to BDOT + snap edges to dominant direction (640); no BDOT (64, likely newer buildings) -> simplified LiDAR. Scene flag `REG=1`.
- `facade_shear.py zol slices_reg` -> `ukosne/shear_reg.json` (shear keys depend on wall coordinates, so must be recomputed per slices file; scene picks it automatically with REG=1).
- **Speed**: trees are now Cycles instances (objects sharing 6 prototype meshes, colour via object colour) -> 14-26 s per still instead of 8 min. `FAST=1` = 75 % res, 12 samples.
- **Trees** (`blender_trees.py`, generic procedural, not species-accurate): branch skeleton + ~5000 small opaque leaf clumps in a lumpy crown shell with gaps, translucency; placed/scaled from trees.json (LiDAR position, height, radius). Poly Haven checked: no suitable broadleaf trees (tropical/pines, 2-17 M polys).
- **Light/roofs**: AgX Medium High Contrast, exposure -2.5 (`EXPO`), sun size 3 deg (`SUNSIZE`); roof material = ortho with lifted shadows, desat 0.8, value 0.8 (`ROOFVAL`); ground slightly lifted. Aerial haze in the compositor from the Mist pass (Blender 5.2 API: `scene.compositing_node_group`, NodeGroupOutput, ShaderNodeMix) - world volume no longer used.
- **Windows**: `facade_common.py` (walls, set choice, rectified facade at 5 cm/px), `facade_windows.py zol slices_reg 12 [debugdir]` -> `windows.json`. Local-colour deviation (Lab, 3 m median) -> window blobs -> floors/columns -> grid. Quality gate: >= 3 floors with storey spacing 2.3-4.6 m spanning >= 55 % of wall height, >= 3 columns, fills <= 25 %, never fill outside the photo. Result: 8 walls / 260 windows pass (of ~230 walls); balcony/loggia facades and pitched-roof walls fail -> keep photo sticker. Scene `WINDOWS=1` (`blender_windows.py`): deletes those wall faces, rebuilds wall with openings, 0.22 m reveals, glass showing the photo's own window pixels (darkened, glossy), white frame + mullion for windows > 1.1 m and sill (frame/mullion/sill are GENERIC detail, positions/sizes are from the photo).
- Known issues: top ~3 m of walls under pitched roofs show the roof in the photo (walls go up to ridge height); trunks are straight poles; walls outside the central 250 m stay grey.

### Look pass 3 (2026-12-15): modelled facades, roofs, cars
- **No photo stickers any more** (user wish): `facade_model.py` -> `facades.json`, built in Blender by `blender_facades.py` (PROC=1; one mesh, face attributes `fcol`/`wvar`).
  - Occlusion: `facade_common.Box.visible()` marches each wall sample toward the oblique camera through `dsm_025.tif` (ray start 2.2 m out, beyond the building's own LiDAR overhang). Without it, walls hidden in the photo got the occluding building's facade.
  - Colour: median of visible, non-window, non-green pixels in 0.5 m row bands (top 3 m skipped = roof pixels) -> merged bands (plinth etc.). Sunlit, well-visible walls keep their own colour; shaded/hidden walls take the BDOT building's sunlit colour; default warm grey. Photo colour -> albedo: x0.8, saturation x1.15 (`FACGAIN`, `FACSAT`).
  - Windows: detected grid (`facade_windows.detect` on the visibility-masked photo, 15 walls) else GENERIC grid: floors from BDOT `LICZ_KONDY`, column period from the photo's rhythm (autocorrelation) else 3 m, window size measured from clean blobs per wall/building else 1.45 x 1.5 m. Generic: frames, transom, mullion, sills, darker plinth, roof-edge flashing.
  - Balconies from RAW LiDAR points (`bld_pts.npy`, classes 1+6): per wall, clusters 0.5-2 m in front of the wall's own facade-point plane, below the eaves; levels = height groups with >= 8 returns (stray pipe/dish points ignored). The 0.5 m raster could not separate balconies from eaves (LiDAR outlines are 1-1.5 m wider than BDOT everywhere). Verified on the central slab: 3 of its 4 cages found at the right places.
- **Pitched roofs** (`make_roofs.py`, 89 of 229 BDOT buildings, mostly pre-war tenements SE/NE): slope test on LiDAR heights; slices above the eave removed (`slices_reg_noroof.json` = backup), roof = Delaunay mesh of unfiltered 0.5 m LiDAR heights inside the footprint, wall strips up to the roof edge. Roof colour: ortho; faces steeper than ~50 deg use the roof's dominant ortho colour (ortho has no pixels for them). `ROOFSAT` 1.5 (ortho is hazy), `ROOFVAL` 0.8. Diagnostic: `output/diagnostics/roof_classification.jpg`.
- **Cars**: `detect_cars_ortho.py` (ultralytics 8.3 YOLOv8s-OBB, DOTA 'small/large vehicle', 1024 px tiles) -> `cars.json` (1325 vehicles, median conf 0.82, median L 4.5 m), so 3D cars sit on the cars in the ortho. `blender_cars.py`: generic low-poly car/SUV/van, instanced, paint = ortho colour. LiDAR attempt (`make_cars.py` -> `cars_lidar.json`) has poor recall and a different capture date - not used. NOTE: installing ultralytics upgraded system opencv-python to 5.1 (facade scripts still run).
- Ground ortho: lift 0.02, value 0.82, saturation 1.1 (`GROUNDVAL`, `GROUNDSAT`). `RES=w,h` env sets resolution.
- Ground/roofs now use the 5 cm ortho (`ortho_5cm.jpg`, converted from `ortho_5cm.tif`, same +-350 m extent; `ORTHO10=1` = old 10 cm) + fine noise bump. Street-level still ~65 s at 1280x720/48 spp.
- Fixed: the far-ground plane (z -0.6) covered terrain lower than that inside the box (flat pale-green patches at street level) -> plane now has a hole over the data box.
- Python: system Python 3.8 is end-of-life (Oct 2024); ultralytics 8.3 / numpy 1.24 are among the last versions for it. Suggested later: a project venv on Python 3.12 (needs geopandas, rasterio, scipy, opencv, torch+CUDA, ultralytics).
- Known issues: lower mansard slopes come out grey (grey in the ortho too); recessed loggias not modelled; walls outside central 250 m use default colour + generic windows; car models are boxy.

## Handoff
See HANDOFF.md for a self-contained summary for a fresh chat (pipeline, spatial mapping math, open issues, options).


## Praga morning study (16 December 2026)

Open [the comparison](output/Praga_compare.html) locally with the adjacent renders folder in place.
[Overview](output/renders/Praga_1080p.png) and [balcony view](output/renders/Praga_detail.png)
are stills. The [Blender project](output/Praga.blend) contains two cameras, a packed 10 cm
ortho and a separately editable mesh called `Praga | southeast loggias`. The control is the
previous PROC setup at the same camera, 1152 × 648 with 18 samples. The main render uses
1920 × 1080 with 40 samples. Render resolution and sampling also contribute to sharpness.

### What comes from the survey

- Source data on disk only. GUGiK 2025 LiDAR and ortho, BDOT10k footprints, Warsaw 2022
  oblique imagery by MGGP AERO. Dates differ. This is a local visual study. See the existing
  reuse notes before publication.
- The long southeast face of building 23 in tile `zol` has narrow projecting balcony stacks
  at about 9.5, 24.6, 39.8, 55.0 and 70.0 m along the wall. The N mosaic shows paired
  recessed bays between stacks. See [the projection check](output/diagnostics/praga_projection.png).
  The top panel compares the roof image to the approximate footprint in red. The bottom
  shows the N mosaic in wall coordinates. The pattern was fitted by hand to one wall.
  The 1.48 m recess depth, floor offsets, railings, shades, planting and finishes are estimates
  or generic details. Other walls retain mostly generic openings from pass 3.
- The pilot skips internal caps where the next slice has identical outlines. It shifts
  flat-roof UVs near the centre based on observed roof displacement. The approximate fit
  fades out toward the edges. It does not apply to the separate pitched-roof mesh or
  correct ortho shadows. Flat-roof clusters use elevated point returns in a 42 cm grid.
  Each retained cluster becomes a simple capped box. Some objects can be missed, merged
  or misclassified. These are visual approximations of roof features.
- Eight branching trees share meshes at LiDAR peaks. Heights follow the data, with radii
  capped for low vegetation. Tree forms and colours, car shapes and low morning sun
  are artistic choices. The ground curve reduces some baked shadow contrast. Cars and
  shadows in the ortho can still show through. Streets remain largely a textured surface.

### Recreate from the project root in a fresh PowerShell session

Use a new basename on each run. The PNG is written by Blender and the optional
`PRAGA_BLEND` save refuses an existing file. Omit `PRAGA` and `PRAGA_BLEND` for the
previous rendering path. For a quick preview set `RES` to `1152,648` and `SAMPLES` to `18`.

```powershell
$env:POLISH="1"
$env:REG="1"
$env:PROC="1"
$env:PRAGA="1"
$env:ORTHO10="1"
$env:CAMLOC="30,-126,62"
$env:CAMTGT="11,-24,11"
$env:LENS="41"
$env:RES="1920,1080"
$env:SAMPLES="40"
$tag = Get-Date -Format "yyyyMMdd_HHmmss"
$env:PRAGA_BLEND = Join-Path $PWD "output/Praga_$tag.blend"
$out = Join-Path $PWD "output/renders/Praga_$tag.png"
& "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b --factory-startup --python-exit-code 1 -P scripts/blender_slices_scene.py -- $out zol
```

The second camera uses location (-9, -91, 37), target (18, -26, 11) and 48 mm lens.
The alternate still uses 32 samples. The light controls are SUNPOWER and EXPO.
Implementation lives in `scripts/praga_look.py`, `scripts/praga_trees.py` and opt-in
branches of `scripts/blender_slices_scene.py` and `scripts/blender_cars.py`.

### Scaling test for Warsaw

1. Keep a shared EPSG:2180 grid with a local origin per tile. Process a border around each
   tile for context, then assign each building and tree to one owner to avoid duplicates.
   Test two adjacent tiles for height and texture seams before expanding.
2. Cache a footprint shell with roof and façade attributes for every building. Only build
   deep openings, vents and vehicles near the camera. Use simplified shared trees and
   baked façade shading at middle distance, then simple roof silhouettes farther out.
3. Fit window and loggia patterns from multiple visible bays with height support from
   LiDAR. Save confidence and provenance per wall. Validate on a second street before
   reusing a pattern. Replace the local roof shift with a fit per imagery frame.
4. Prioritise ground cleanup and curb geometry for low cameras. A held-out oblique view
   makes a useful check on balcony spacing, roof edges and tree heights.


## Brechta street and Warsaw context • 16 December 2026

[Open the gallery](output/Brechta.html) with the renders folder beside it. The Street and
Kerbside tabs have matched camera sliders. Control views use the original Praga file with
the same new sun direction, exposure and lens as the updated views. The control is 1440 × 810
at 18 samples. Final neighbourhood views are 1920 × 1080 at 32 samples.

### [Praga street model](output/Praga_street.blend)

- `praga_vehicles.py` generates original shared compact, saloon, estate, crossover and
  panel van meshes. Close variants add arches, mirrors, wipers, wheel and lamp details.
  The ten meshes serve all 1,325 ortho detections. Close detail is fixed at build time
  within 92 m of any study viewpoint. Types, direction, number plate marks and fittings
  are illustrative. Glass is shaded opaque. Large vehicles still use a scaled van.
- `praga_street.py` models an approximately 86 m stretch of ul. Bertolta Brechta and fits
  19 vehicles to the grade. BDOT10k SKJZ_L record 45114 gives the axis. Parking bands,
  hedge extents and kerbs were fitted by inspection of the [ortho grid](output/diagnostics/street_grid.png).
  The grid uses the original wall axes. The road builder uses the slightly rotated official
  street direction. Width including parking was estimated from the photo. The model
  regrades a narrow terrain strip and adjusts trees near the carriageway. Lamps, drains,
  paving joints, hedge shapes and finish materials are generic. At the ends of the street
  the new geometry meets the old imagery abruptly. Other roads retain the textured ground.
- `praga_bays.py` fits three additional reviewed frontages. [Oblique samples](output/diagnostics/bay_samples.png)
  show buildings 89, 218 and 163 from top to bottom. Two motif templates use measured
  horizontal spacing and median storey intervals. A proposed filler window cannot displace
  a measured stack. The three façades have 60, 12 and 8 balconies including recessed bays.
  Lower openings, entrance canopies, colours and dimensions are approximate. These rules
  only apply to the approved wall locations with enough visible data and consistent spacing.
- Keep the original `Praga.blend` for the first study. The street file embeds the same 10 cm
  ortho. The antennae, cars and balconies in the reference photography and the LiDAR may
  reflect different dates. Source and reuse notes above still apply.

Rebuild in a fresh PowerShell session at the project root. The full mode creates the
scene from the local data, including all four fitted façades. Each tag should be unique.

```powershell
$tag = Get-Date -Format "yyyyMMdd_HHmmss"
$env:POLISH="1"
$env:REG="1"
$env:PROC="1"
$env:ORTHO10="1"
$env:PRAGA="1"
$env:BRECHTA="1"
$env:CAMLOC="30,-126,62"
$env:CAMTGT="11,-24,11"
$env:LENS="41"
$env:STREET_TAG="Brechta_$tag"
$env:STREET_SAVE="Praga_street_$tag"
$env:STREET_SHOTS="corner,street,kerb,cars,bays,court"
$env:STREET_RES="1920"
$env:STREET_SPP="32"
$out = Join-Path $PWD "output/renders/Brechta_$tag.png"
& "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b --factory-startup --python-exit-code 1 -P scripts/blender_slices_scene.py -- $out zol
```

For fast vehicle iterations, use a fresh session with just STREET_TAG, STREET_SHOTS
(e.g. `cars,corner`), STREET_RES and STREET_SPP. Run Blender with
`-b output/Praga.blend -P scripts/praga_street.py`. That shortcut uses the original
façades. Setting STREET_CONTROL to 1 retains the original cars and terrain too.

### [Warsaw massing](output/Warsaw_massing.blend)

The separate city context uses local Warsaw BDOT10k GeoPackages in
`D:/QGIS/bdot_basemap/Warszawa`. Both projects use metres relative to EPSG:2180
(638802, 490355). The city has a level base at zero and the neighbourhood uses its
local DTM. Do not overlay both models without removing duplicate context geometry
and reconciling elevations near the boundary.

- 166,700 open-bottom building shells in 1,897 populated building tiles. 399 records
  marked destroyed were excluded. Other recorded statuses, including construction,
  are included. Flat roofs are estimated at 3.10 m per storey plus 0.65 m. 283 records
  with no usable floor count use one storey. These heights are unsuitable for surveying.
- The [500 m tile index](output/Warsaw_massing_index.json) assigns every included
  BUBD_A feature and all 69,505 SKJZ_L records to one cell by bounding-box midpoint.
  Each layer uses IDs from its local GeoPackage. Keys are southwest corners in metres.
  A building can cross a tile edge. Load neighbouring cells when extracting a region.
  Brechta 45114 belongs to 638500_490000. In Blender, B and R identify building and
  road meshes by cell. Street strips skip below-ground roads and use 5 m where no width
  is supplied. Intersections and bridge elevations are schematic. PTLZ_A and PTWP_A
  supply flat wooded areas and water. This is a context model without street detail.
- Cameras cover central Warsaw, the city extent and Praga. The saved project includes
  all cells. For the [central preview](output/renders/Warsaw_massing.png), the build
  script skips distant building and street meshes in memory after saving.

```powershell
$env:CITY_NAME = "Warsaw_" + (Get-Date -Format "yyyyMMdd_HHmmss")
& "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b --factory-startup --python-exit-code 1 -P scripts/warsaw_tiles.py
```

Set WARSAW_BDOT to change the source directory. The script reads the local 2D
EPSG:2180 GeoPackage format directly and rejects other geometry encodings.

## Praga atlas and roof test · 16 December 2026

Open [the atlas](output/Praga_atlas.html) locally with the renders folder beside it.
The first three views link to successively closer views at the projected midpoint of the
Brechta street reference line. Block compares separate city and street scenes over 276 m.
The cameras agree at both endpoints, the midpoint and the project origin. This checks
camera registration only. The city still has estimated heights and level ground.
Overlapping road strips no longer cast shadows on each other in these atlas renders.

Roof test compares [the saved model](output/renders/Atlas_final_detail.png) with
[the test build](output/renders/Atlas_roof_test.png) at the same camera. Two adjacent
blocks had irregular 1.5 m top layers with 23 and 27 corners. Both roofs appear flat in
the 2025 orthophoto. The optional build uses the lower outlines and extends the walls to
the median building return in an 8 m square near each roof centre. At local (-26, 29)
that gives 15.79 m from 1,149 returns. At (57, 27) it gives 15.74 m from 1,400 returns.
The existing vent detector runs again at these heights. Small rooftop details are
approximate. The test only targets this revision of these two blocks. It leaves the
Brechta 17 roof and the pitched-roof pipeline alone. The red roof by the track still
needs a separate fit to its slopes. Neither source Blender file nor the input JSON changed.

To reproduce the first five atlas stills, choose an unused tag in a fresh shell.

```powershell
$env:ATLAS_TAG = "Atlas_" + (Get-Date -Format "yyyyMMdd_HHmmss")
& "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/praga_atlas.py
```

For the optional test use the full Praga street rebuild above with a new STREET_TAG.
Set REVIEWED_DECKS to 1 and STREET_SHOTS to roof_test. Omit STREET_SAVE for a still
only. This creates a 1920 × 1080 comparison view at 32 samples with the listed settings.
The atlas references the original Atlas_final and Atlas filenames. A new tag keeps
these comparisons intact. See [the projection log](output/logs/Atlas_final.txt) and
[roof test log](output/logs/Atlas_roof_test.txt).

## Brechta extension and road tiles · 16 December 2026

[Overview](output/renders/Brechta_252m_blocks.png) · [Street](output/renders/Brechta_252m_street.png) · [Corner](output/renders/Brechta_252m_corner.png) · [Scene](output/Brechta_252m.blend) · [Render log](output/logs/Brechta_252m.txt) · [Reopen check](output/logs/Brechta_252m_verify.txt)

`scripts/brechta_extension.py` opens with the original Praga street scene loaded.
It adds 32 m towards Namysłowska and 134 m past Harnasie. One mesh adds 6,078
vertices and 2,464 faces. The derived scene adjusts 2,246 terrain vertices, 20 cars
and 13 trees. The original street scene and optional [roof study](output/Praga_atlas.html)
are unchanged. The added overview camera is named `Brechta | adjoining blocks.001`.

The local SKJZ_L axis and widths come from records 3114, 45114, 22709, 23029 and
16763. A smoothed 1 m DTM profile joins the pilot grade. Parking offsets, paths,
markings and kerb cuts are estimates from the local 2025 orthophoto. Side roads
have short approaches only. The far ends blend back into the imagery. The two
crossings and parking limits are specific to Brechta. Courtyards retain baked shadows.

`scripts/road_tiles.py` uses the GeoPackage spatial index and clips widened surface
links at tile boundaries. The [checks](output/diagnostics/road_tiles_verified.json)
generated 500 m context meshes in memory for Praga (95 links, 842 faces) and ONZ
(84 links, 865 faces). Adjacent 250 m tile pairs matched at 21 and 37 border
vertices respectively, within the same local DTM. These tests exclude elevated and
underground links. The strips can overlap at junctions. No ONZ render or city scene
replacement was made. Next, test junction unions and separate levels at ONZ before
scaling up. The full HD run left about 3.3 GB of RAM free at one check. Prefer
one tile at a time and 960 px previews.

Rebuild with fresh names from the project root. Omit EXT_SAVE for previews and use
EXT_RES=1920 and EXT_SPP=24 to reproduce the three final stills.

```powershell
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2'
$env:EXT_TAG = 'Brechta_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
$env:EXT_SHOTS = 'blocks,street,corner'
$env:EXT_RES = '960'
$env:EXT_SPP = '8'
$env:EXT_SAVE = '1'
& "$blender\5.2\python\bin\python.exe" -B scripts/road_tiles.py "output/diagnostics/$($env:EXT_TAG)_tiles.json"
& "$blender\blender.exe" -b --factory-startup --disable-autoexec (Resolve-Path output/Praga_street.blend).Path --python-exit-code 1 -P scripts/brechta_extension.py *> "output/logs/$($env:EXT_TAG).txt"
```

## Rondo ONZ survey model · 16 December 2026

[District](output/renders/ONZ_survey_district.png) · [Towers](output/renders/ONZ_survey_towers.png) · [Junction](output/renders/ONZ_survey_junction.png) · [Blender](output/ONZ_survey.blend) · [Geometry report](output/diagnostics/ONZ_v2_checks.json) · [Log](output/logs/ONZ_survey.txt)

The ONZ model uses EPSG:2180 (636409, 487105), Z origin 113.961 m. Do not place
it at the Praga origin. It contains the local 2025 orthophoto on terrain and roof
surfaces. Relief, vehicles and shadows remain visible in the imagery. The tower
walls are deliberately neutral. The old Q22 photo fit used another outline.

- `onz_prepare.py` merges adjacent identical wall edges and keeps exposed roof
  and overhang surfaces from the 1.5 m slices. It extends 24 bottom edges under
  the terrain. Three reviewed 0.5 m building maximum clusters have median local
  elevations of 191.92, 195.20 and 165.78 m. Their upper outlines use convex hulls
  clipped to supporting roofs. Vertical continuity and profiles are estimates.
  These elevations are relative to the tile datum. Glass dropouts and stepped
  outlines still need photo checks before detailed modelling.
- The indexed `road_tiles.py` query supplies 164 surface links. Five without
  widths and two below ground are omitted. Buffer union removes 10,566.81 m²
  of duplicate road coverage. Six SKTR_L tram links use recorded track counts
  with illustrative offsets and widths. The mesh does not model turnouts.
  `onz_study.py` triangulates disjoint road, tram and terrain regions in 50 m
  cells on the local DTM sampled every 2 m and along edges. The projected total
  is 490,000 m². This tests one tile. Citywide streaming remains untested.

Run from the project root using fresh tags. The preparation uses the QGIS Python
and its bundled libraries in isolation. No PATH change is needed. The 1080p
stills used 32 samples. For a preview use 960 and 8 and omit ONZ_SAVE.

```powershell
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2'
$env:ONZ_TAG = 'ONZ_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
$env:ONZ_DATA = $env:ONZ_TAG
& 'C:\Program Files\QGIS 3.28.3\apps\Python39\python.exe' -B -I scripts/onz_prepare.py $env:ONZ_DATA
if ($LASTEXITCODE) {throw 'ONZ preparation failed'}
$env:ONZ_SHOTS = 'district,towers,junction'
$env:ONZ_RES = '1920'
$env:ONZ_SPP = '32'
$env:ONZ_SAVE = '1'
& "$blender\blender.exe" -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/onz_study.py *> "output/logs/$($env:ONZ_TAG).txt"
```

### Tower identity correction for the next ONZ study

The [Q22 site](https://q22.com.pl/en/o-obiekcie/) puts it at Jana Pawła II and
Grzybowska. [Published coordinates](https://en.wikipedia.org/wiki/Q22_%28building%29)
convert to (-10,277) in the ONZ local frame. The 195 m survey cluster is near
(-11,295). The archived Q22_W segment midpoint (136,101) is about 229 m from
the published point. The 17.7% figure only describes that old segment.
WFC is near (238,49) per local osm_wfc.json way 30621656 and the
[address record](https://archiwumlat90.pl/obiekty/obiekt/?id=342).
Check the E photo roof shapes and street context independently before using either
old crop. Keep the archived files intact. Use the original Rondo1_glass still as control.

## Rondo 1 terrace and glass study · 16 December 2026

[Southwest](output/renders/Rondo1_glass_detail.png) · [Survey](output/renders/ONZ_survey_towers.png) · [Matched still](output/renders/Rondo1_glass_towers.png) · [Scene](output/Rondo1_glass.blend) · [Fit report](output/diagnostics/Rondo1_v3_fit.json) · [Log](output/logs/Rondo1_glass.txt) · [Verification](output/logs/Rondo1_glass_verify.txt)

The [PDAL crop](output/diagnostics/Rondo1_points.json) gave 71,120 returns including
69,051 building points. The existing CSV is reusable. The script fits medians in
reviewed planar patches. Three lift roofs are at local Z 72.43, 116.78 and 157.48 m.
The stepped model starts at Z 20.75 m. The rounded end, glass finish, corner strips
and equipment are estimates. Narrow roof features use the previous survey method.

Fourteen hand-registered patches from 2022 Warsaw E and N exports (MGGP AERO)
cover 11,978 m² of 30,111 m² of fitted wall. The other 18,133 m² have plain tinted
material. The upper deck also uses a local E projection. Images are packed.
Photo detail is soft at close range and includes reflections, signs and shadows
from the capture date. Registration is approximate. No window pattern is generated.

The mislabelled Q22_W and archived Warsaw Financial Center rectangles were sampled at 50 positions
across each eligible 1.5 m layer. Only 17.7% and 40.3% respectively fall within 1 m
of a current outline. These are geometry checks, not image registration scores.
The Q22_W percentage does not measure Q22. See the tower identity correction above.

Rebuild from the cached CSV, local images and ONZ_v2 geometry in a fresh shell.
Use a unique tag. For quick previews choose 960 and 8 and omit ONZ_SAVE.

```powershell
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2'
$env:ONZ_TAG = 'Rondo1_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
$env:ONZ_DATA = $env:ONZ_TAG
& 'C:\Program Files\QGIS 3.28.3\apps\Python39\python.exe' -B -I scripts/rondo1_fit.py $env:ONZ_DATA
if ($LASTEXITCODE) {throw 'Rondo 1 fit failed'}
$env:ONZ_RONDO1 = '1'
$env:ONZ_SHOTS = 'detail,towers'
$env:ONZ_RES = '1920'
$env:ONZ_SPP = '32'
$env:ONZ_SAVE = '1'
& "$blender\blender.exe" -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/onz_study.py *> "output/logs/$($env:ONZ_TAG).txt"
```

### WFC and Q22, 17 December 2026

[WFC west](output/renders/ONZ_West_wfc.png) · [Q22 west](output/renders/ONZ_West_q22.png) · [Two adjoining east panels](output/renders/ONZ_East_east.png)

WFC uses 78 revised sections. On 2,174 held-out wall returns the median distance
to the fitted plane was 5.3 cm and 95.1% were within 50 cm. Those statistics
measure geometry only. Q22 had no qualifying west wall returns in the same band.
Its envelope stays unchanged. Two 2022 obliques show the same roof from opposite
sides. Manual corners and estimated heights limit accuracy on all three Q22 panels.
The two eastern panels share one crop and agree along the seam to within 0.001 px.
The remaining walls use neutral material. The district ends just north of Q22.

The renderer indexes photo edges once, checks height to distinguish stacked walls
and rejects missing or ambiguous matches. See [measurements](output/diagnostics/ONZ_pair_v3_planes.json)
and [scene checks](output/logs/ONZ_East_verify.txt). Rebuild in a fresh PowerShell
from the project root using cached ONZ_pair.csv, Rondo1_v3 geometry and local photos.

```powershell
$env:ONZ_TAG = 'ONZ_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
$env:ONZ_DATA = $env:ONZ_TAG
& 'C:\Program Files\QGIS 3.28.3\apps\Python39\python.exe' -B -I scripts/onz_planes.py $env:ONZ_DATA
if ($LASTEXITCODE) {throw 'Plane fit failed'}
$env:ONZ_RONDO1 = '1'
$env:ONZ_SHOTS = 'east,pair,wfc,q22'
$env:ONZ_RES = '1920'
$env:ONZ_SPP = '24'
$env:ONZ_SAVE = '1'
& 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe' -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/onz_study.py *> "output/logs/$($env:ONZ_TAG).txt"
if ($LASTEXITCODE) {throw 'Check the Blender log'}
```

### Q22 and WFC corner test · 17 December 2026

[Before and after](output/diagnostics/ONZ_corners_v1_views.png) · [Photo edges](output/diagnostics/ONZ_corners_v1_edges.png)

[East preview](output/renders/ONZ_corners_v1_east.png) · [West preview](output/renders/ONZ_corners_v1_q22.png) · [Measurements](output/diagnostics/ONZ_corners_v1_report.json) · [Blender log](output/logs/ONZ_corners_v1.txt)

`scripts/onz_corners.py` starts with the existing ONZ_pair_v3 photo quads.
It searches up to 64 source pixels either side of each edge in 2 px steps.
Alternating bands of the same photo test the fitted line against the original.
The score measures image contrast. It cannot verify building identity or height.
The thresholds are experimental. Horizontal lines were scored for review only.

| Q22 edge in the source image | Top x change (px) | Bottom x change (px) |
|---|---:|---:|
| West panel, left | -4 | +30 |
| Southeast panel, left | -16 | -16 |
| Shared east seam | +2 | +22 |

Both east panels reuse one seam. The west panel's right edge had too little
gain and the northeast outer edge was unstable. Both WFC edges had competing
lines. All four kept their previous positions. Only photo x coordinates changed.
The 960 px previews show less background at Q22's west edge. The seam change
is subtle. The comparison scales down the original 1920 px renders, so sharpness
also differs. No scene was saved. Check independent marks on this small set first,
especially the seam through the reflected tower and the northeast silhouette.

To repeat with a fresh prefix, use the same local Python and Blender as above.

```powershell
$env:ONZ_TAG = 'ONZ_corners_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
$env:ONZ_DATA = $env:ONZ_TAG
& 'C:\Program Files\QGIS 3.28.3\apps\Python39\python.exe' -B -I scripts/onz_corners.py $env:ONZ_DATA
if ($LASTEXITCODE) {throw 'Corner test failed'}
$env:ONZ_RONDO1 = '1'
$env:ONZ_SHOTS = 'east,q22'
$env:ONZ_RES = '960'
$env:ONZ_SPP = '8'
$env:ONZ_SAVE = '0'
& 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe' -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/onz_study.py *> "output/logs/$($env:ONZ_TAG).txt"
if ($LASTEXITCODE) {throw 'Check the Blender log'}
```

### ONZ area stills · 17 December 2026

[Centre](output/renders/ONZ_area_4K_centre.png) · [Junction](output/renders/ONZ_area_4K_crossing.png) · [District](output/renders/ONZ_area_4K_district.png) · [Render log](output/logs/ONZ_area_4K.txt)

The three orthographic views in [onz_area.py](scripts/onz_area.py) reuse the packed ONZ East scene.
The script creates temporary cameras and leaves the saved file unchanged. The centre, crossing
and district spans are 738, 464 and 1300 m. The 960 px p4 previews match the final framing.
Cycles rendered 3840 × 2160 with up to 64 samples on the GTX 1660 Ti in 62.2, 72.9 and 63.9 s.
All three PNGs decoded at full size. The observed vehicles and some shadows come from the orthophoto.
The [corner experiment](output/diagnostics/ONZ_corners_v1_report.json) was excluded.

Run from the project root. For framing checks use `preview` in place of `final` and list only changed views.

```powershell
$tag = 'ONZ_area_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
& 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe' -b --factory-startup --disable-autoexec 'D:\QGIS\flight_animation\output\ONZ_East.blend' --python-exit-code 1 -P scripts/onz_area.py -- $tag final centre crossing district *> "output/logs/$tag.txt"
if ($LASTEXITCODE) {throw 'Check the Blender log'}
```

### WFC west window study · 17 December 2026

[Grid overlay](output/diagnostics/WFC_v1_fit.png) · [Measurements](output/diagnostics/WFC_v1_grid.json) · [Render log](output/logs/WFC_windows.txt) · [Reopened scene checks](output/logs/WFC_verify.txt)

The local 2022 east export gives eight columns and 27 dark rows. All 216 locations
have a nearby intensity minimum. The fitted 26.86 m west wall spans local Z 31.25–142.25 m.
Of the 2025 LiDAR returns, 8,131 fall within 40 cm of this wall in that band.
Recessed returns support a 3.00 m horizontal pitch and a 4.00 m repeat on regular floors.
The lower 22 rows use that repeat. Their RMS displacement from the corrected photo
is 0.17 m, an internal fit measure. The upper five retain estimated individual levels.
Typical visible openings are approximately 1.48 × 2.03 m. The 11 cm recess uses the
median depth contrast between bay centres and piers. The exact glazing plane,
aluminium sections, seals, 8 mm pane thickness, cladding and dark backing are inferred.

The derived scene replaces only the WFC west photo panel. No window image is
applied there. The 216 glass solids share a mesh object with the frames and returns.
After reopening, all 216 rays from outside reached the expected front glass surface.
The close [photo control](output/renders/WFC_windows_control.png) and [geometry](output/renders/WFC_windows_detail.png)
share a camera and southwest study light. The [tower](output/renders/WFC_windows_west.png)
uses the same light. The [area still](output/renders/WFC_windows_area.png) and saved
scene retain the morning sun for comparison with the [existing view](output/renders/ONZ_West_wfc.png).
Other WFC walls are plain. Rondo 1 and Q22 retain their previous photo panels.

Rebuild from the project root using a fresh tag. For quick stills use `preview` and only the changed views.

```powershell
$tag = 'WFC_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
& 'C:\Program Files\QGIS 3.28.3\apps\Python39\python.exe' -B -I scripts/wfc_grid.py $tag
if ($LASTEXITCODE) {throw 'WFC grid failed'}
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
& $blender -b --factory-startup --disable-autoexec 'D:\QGIS\flight_animation\output\ONZ_East.blend' --python-exit-code 1 -P scripts/wfc_study.py -- $tag $tag final control detail west area *> "output/logs/$tag.txt"
if ($LASTEXITCODE) {throw 'Check WFC render log'}
& $blender -b --factory-startup --disable-autoexec "D:\QGIS\flight_animation\output/$tag.blend" --python-exit-code 1 -P scripts/wfc_study.py -- $tag $tag verify *> "output/logs/${tag}_verify.txt"
if ($LASTEXITCODE) {throw 'Check WFC verification log'}
```

### Rondo 1 curtain wall · 17 December 2026

[Measurements](output/diagnostics/Rondo1_curtain.json) · [Build script](scripts/rondo1_curtain.py) · [Render log](output/logs/Rondo1_curtain.txt) · [Reload check](output/logs/Rondo1_curtain_verify.txt)

The local Rondo1_points.csv crop gave 1,083 south and 953 west returns in the
fit bands. Height repeats at 3.700 and 3.702 m and return intensity at 1.530
and 1.505 m respectively. The model uses a 3.70 m floor pitch from local Z
27.47 m and nominal 1.50 m bays. The exact mullion positions, end bays,
slab bands, coatings, pane tilt and corner sections are inferred.

The new meshes have 396 south and 372 west glass solids with seals, metal
caps and opaque spandrels. The south centre strip with sparse LiDAR and the
parapet stay plain. Other faces, including the lifts, retain the previous
mix of photos and plain materials. The matched close-ups and tower use
southwest study light. The area and saved scene retain the morning sun.
Blender exited 0 after 74.1 s. All 768 pane centre rays passed after reopening
(3.2 s, exit 0). The new curtain meshes have no image nodes or UV layers.

For a fresh build from the project root, substitute `preview detail` for
`final control detail tower area` to test only the close-up and skip saving the scene.

```powershell
$tag = 'Rondo1_curtain_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
& $blender -b --factory-startup --disable-autoexec 'D:\QGIS\flight_animation\output\WFC_windows.blend' --python-exit-code 1 -P scripts/rondo1_curtain.py -- $tag final control detail tower area *> "output/logs/$tag.txt"
if ($LASTEXITCODE) {throw 'Check curtain wall render log'}
& $blender -b --factory-startup --disable-autoexec "D:\QGIS\flight_animation\output/$tag.blend" --python-exit-code 1 -P scripts/rondo1_curtain.py -- $tag verify *> "output/logs/${tag}_verify.txt"
if ($LASTEXITCODE) {throw 'Check curtain wall verification log'}
```

### Rondo 1 lifts and reusable facade geometry · 17 December 2026

[West](output/renders/Rondo1_lifts_west.png) · [Inputs and counts](output/diagnostics/Rondo1_lifts.json) · [Build](scripts/rondo1_lifts.py) · [Log](output/logs/Rondo1_lifts.txt) · [Reload](output/logs/Rondo1_lifts_verify.txt)

Starting from [the previous scene](output/Rondo1_curtain.blend), six lift faces
and four connecting walls now use 453 west glass panels and 64 continuous glass
strips. The local point crop supports two interior ribs per west face and a
roughly 1.85 m repeat on each outer rib. Extending those joints across the west
glass is inferred. South rails require at least seven returns over 4.2 m.
Connector bands require at least two local hits near the 3.70 m grid, often
confined to an edge. Their reach, caps and finishes are estimates. Wide gaps
stay plain. The old sign was not recreated. The northern photo strip and roof
remain. The area and saved scene use morning light, other views use southwest light.

For another building, supply measured endpoints in metres with the outside on
the right, local Z limits, and either column and level lists for `Wall.panels`
or observed bands for `Wall.ribbons`. Create one `palette_group` per finish set,
then use `Wall.link` for each face. One mesh point encodes each part by centre,
span and finish index. Keep the point crop and backing selection building-specific.
No need to copy the node graph or force a common grid onto unrelated walls.

Ten wall objects share four Geometry Nodes prototypes for 1,205 parts.
The compressed scene grew by 12,156 bytes. The matched tower still took 19.1 s
versus 19.0 s previously, one run each. Five stills and save took 92.6 s, exit 0.
After reload the check temporarily realized the instances, validated materials
and dimensions, and hit all 517 glass centres from outside (3.0 s, exit 0).

```powershell
$tag = 'Rondo1_lifts_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
& $blender -b --factory-startup --disable-autoexec 'D:\QGIS\flight_animation\output\Rondo1_curtain.blend' --python-exit-code 1 -P scripts/rondo1_lifts.py -- $tag final control detail tower west area *> "output/logs/$tag.txt"
if ($LASTEXITCODE) {throw 'Check lift render log'}
& $blender -b --factory-startup --disable-autoexec "D:\QGIS\flight_animation\output/$tag.blend" --python-exit-code 1 -P scripts/rondo1_lifts.py -- $tag verify *> "output/logs/${tag}_verify.txt"
if ($LASTEXITCODE) {throw 'Check lift verification log'}
```

### Q22 flush glass and batch workflow · 17 December 2026

[West](output/renders/Q22_glass_west.png) · [Report](output/diagnostics/Q22_glass.json) · [Log](output/logs/Q22_glass.txt) · [Reload](output/logs/Q22_glass_verify.txt)

The [owner's specification](https://q22.com.pl/wynajem-powierzchni/wynajem-powierzchni---opis-budynku/)
gives a 1.35 m facade module. The [design team](https://architektura.muratorplus.pl/warsztat/wiezowiec-q22-w-warszawie-aa-ftRW-Zw8M-GgdY.html)
describes 3.6 m full-height glazing with narrow joints. No useful wall returns
at mid-height were found in ONZ_pair.csv. Reflections make image repeats ambiguous.
The three existing survey faces retain their estimated outline. One pane per
module, local Z 67.4 m start, symmetric end cuts, seal depth, slab edges and
coatings are estimates. Complete rows only. Neutral backing remains at the edges.

The west, southeast and northeast walls have 25, 21 and 24 bays over 22 rows.
3,292 parts use five shared prototypes. All 1,540 centre rays passed after reload
(2.9 s, exit 0). Five stills and save took 78.3 s, exit 0. Close views and tower
portraits use study light. The area and saved scene use morning light.
The packed scene shrank by 761,476 bytes versus [Rondo 1 lifts](output/Rondo1_lifts.blend).
Removed photo assignments affect this comparison. It is not a per-pane storage estimate.

The JSON list supports multiple buildings with the flush glass profile. Supply
dedicated rectangular backing objects and ordered baselines with the exterior
on the right. Mark a face reviewed only after checking its source and geometry.
In a mixed batch unsupported faces keep their previous surfaces and appear under
`skipped`. The driver stops if nothing qualifies. The other panel and ribbon
methods in [facade_instances.py](scripts/facade_instances.py) still use their
own drivers. Automatic face extraction, other building types and district-scale
memory and distance tests are pending.

```powershell
$tag = 'Q22_glass_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
& $blender -b --factory-startup --disable-autoexec 'D:\QGIS\flight_animation\output\Rondo1_lifts.blend' --python-exit-code 1 -P scripts/facade_batch.py -- scripts/q22_facades.json $tag final control detail tower west area *> "output/logs/$tag.txt"
if ($LASTEXITCODE) {throw 'Check batch render log'}
& $blender -b --factory-startup --disable-autoexec "D:\QGIS\flight_animation\output/$tag.blend" --python-exit-code 1 -P scripts/facade_batch.py -- scripts/q22_facades.json $tag verify *> "output/logs/${tag}_verify.txt"
if ($LASTEXITCODE) {throw 'Check batch verification log'}
```

### ONZ residential slab batch · 17 December 2026

[Before](output/renders/ONZ_slabs_control.png) · [After](output/renders/ONZ_slabs_detail.png) · [LiDAR fits](output/diagnostics/ONZ_slabs_fit_v2.json) · [Scene report](output/diagnostics/ONZ_slabs.json) · [Render log](output/logs/ONZ_slabs.txt) · [Reload check](output/logs/ONZ_slabs_verify.txt)

The [PDAL crop](output/diagnostics/ONZ_slabs_pipe.json) reads the local GUGiK 2025
tiles. Reuse the cached ONZ_slabs.csv (487,126 returns). The detector indexes XY
per tile, screens survey quads 70–100 m long and at least 30 m high, and fits a
vertical repeat, one recessed strip and separate wing counts. Check the
candidate list against Warsaw / MGGP Aero 2022 E.jpeg before accepting a new
wall. The review entries give pixel bounds, expected bays, first band and rows.
The photo supplies evidence only. No image is applied to the new windows.

| West wall | Survey ID | Fitted repeat | Bays | Near panes | Far panes |
|---|---:|---:|---:|---:|---:|
| South | 1644 | 2.772 m | 10 + 4 | 840 | 210 |
| North | 1383 | 2.756 m | 3 + 7 | 750 | 150 |

Both have 15 reviewed rows with at least 222 returns per band. East walls
1381 and 1646 lack support. The lowest level, ends and roofs retain the survey
study appearance. The [generator](scripts/slab_facades.py) estimates window
divisions, parapets, reveals and finishes. In the derived scene it tucked 12
south and 6 north upper ledge vertices behind the glazing, by up to 1.01 m
and 0.12 m respectively. The base file remains unchanged.

One Geometry Nodes group selects parts using distance from the active camera
to each wall centre. Both point sets stay in the file. At 118 m the detailed
panes and joinery switch to one pane per bay, preserving the projecting
parapets. With both walls distant, 5,494 active instances drop to 1,594.
This is a discrete switch. Motion, transition visibility, speedup and large
tile memory use remain untested. The threshold is a study setting.

Blender exited 0 after 100.2 s for five 1920 × 1080 stills and 4.3 s for
reload verification. Both runs checked 1,950 glass hits at 116 and 120 m
and retained prior pane counts. Removing one review and changing the other
bay count in memory caused both to be rejected.

To repeat the study, use the existing fit or choose a fresh fit filename in a
new manifest and run the detector without `--check`. The detector and render
driver refuse to overwrite existing results.

```powershell
$tag = 'ONZ_slabs_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
& 'C:\Program Files\QGIS 3.28.3\apps\Python39\python.exe' -B -I scripts/onz_slabs.py scripts/onz_slabs.json --check
if ($LASTEXITCODE) {throw 'Check slab measurements'}
& $blender -b --factory-startup --disable-autoexec 'D:\QGIS\flight_animation\output\Q22_glass.blend' --python-exit-code 1 -P scripts/facade_batch.py -- scripts/onz_slabs.json $tag final control detail south north district *> "output/logs/$tag.txt"
if ($LASTEXITCODE) {throw 'Check slab render log'}
& $blender -b --factory-startup --disable-autoexec "D:\QGIS\flight_animation\output/$tag.blend" --python-exit-code 1 -P scripts/facade_batch.py -- scripts/onz_slabs.json $tag verify *> "output/logs/${tag}_verify.txt"
if ($LASTEXITCODE) {throw 'Check slab verification log'}
```

### Western repeat test and ONZ tower crowns · 17 December 2026

[West close-up](output/renders/ONZ_west_slabs_detail.png) · [West pair](output/renders/ONZ_west_slabs_west.png) · [Fits](output/diagnostics/ONZ_west_fit.json) · [West scene](output/ONZ_west_slabs.blend) · [West log](output/logs/ONZ_west_slabs.txt)

The [local crop](output/diagnostics/ONZ_west_pipe.json) has 480,284 returns.
The first blind run failed on negative local elevations and missing returns at
the break. The corrected detector retains phase when shifting negative bins.
An optional template mode compares the inferred gap and repeats on both wings
against wall 1383. This was developed on the western crop, so a blind test
elsewhere remains useful. Walls 134 and 216 matched 3 + 7 bays over 15 rows
with repeats of 2.754 and 2.765 m. Walls 131 and 213 failed this template.
The Warsaw / MGGP Aero 2022 N.jpeg is shadowed. The gap, 2 m end margins,
parapets, pane splits and finishes are estimates. Wall 134 needed 18 upper
vertices tucked behind the glass by up to 1.00 m in the derived scene.
The original two walls still pass. The western render and reload exited 0
in 37.4 and 3.8 s. Keep the older ONZ_West.blend separate.

[Before](output/renders/ONZ_crowns_control.png) · [After](output/renders/ONZ_crowns_detail.png) · [Skyline](output/renders/ONZ_crowns_skyline.png) · [Mast report](output/diagnostics/ONZ_crowns.json) · [Render log](output/logs/ONZ_crowns.txt) · [Mast checks](output/logs/ONZ_crowns_verify.txt) · [Shared window checks](output/logs/ONZ_crowns_all_slabs.txt)

[Crown builder](scripts/onz_crowns.py) replaces the three rough survey prisms
and closes their footprints. It retains the existing stepped roof geometry,
with 746 upper faces finished in grey. Mast axes and approximate diameters use
the mid-shaft returns from Rondo1_points.csv and ONZ_pair.csv. The upper
elevations from the original survey are 191.92 m for Rondo 1, 195.20 m for
Q22 and 165.78 m for WFC in local Z, not architectural heights. Sections,
collars, crosspieces and cap finish boundaries are estimates. No equipment
function is established. The five 1080p stills took 68.0 s. Reopening checked
36 mast rays in 2.9 s and 3,750 near/far pane rays in 5.2 s, all exit 0.

To reproduce, use the batch commands above with the following inputs.
Use fresh tags and absolute scene paths. The cached fit is ready to use.

| Input in output/ | Manifest | Final still arguments |
|---|---|---|
| ONZ_slabs.blend | scripts/onz_west.json | detail west |
| ONZ_west_slabs.blend | scripts/onz_crowns.json | control detail q22 wfc skyline |

### Short ONZ commands

Run from the project root. Announce new paths or tag prefixes first. Use a
fresh tag for each preview, final and sheet. Replace the example manifest
and view names with the study at hand. For more buildings, use
`ONZ_crowns.blend` as the base in a new manifest. The existing crowns
manifest rebuilds the previous tower study from its original input.

```powershell
$python = 'C:\Program Files\QGIS 3.28.3\apps\Python39\python.exe'
& $python -B -I scripts/onz_run.py preview check01 scripts/onz_crowns.json detail
& $python -B -I scripts/onz_run.py sheet pair01 ONZ_crowns_control check01_detail
& $python -B -I scripts/onz_run.py final study01 scripts/onz_crowns.json detail
& $python -B -I scripts/onz_run.py verify ONZ_crowns scripts/onz_crowns.json
```

Final automatically reopens and verifies the saved scene. Use standalone
verify only for an existing scene that needs a fresh check. Logs in
`output/logs/` get unique names. Sheet accepts 1–4 PNG stems from
`output/renders/` in reading order and prints the new JPEG path in
`output/diagnostics/`. Inspect that sheet first. Full PNG files stay intact.

`scripts/hooks.json` is a template. It reads two short checkpoint lines on
compact only. It is outside the Codex project hook discovery path. The
AGENTS.md workflow also works without hooks.
