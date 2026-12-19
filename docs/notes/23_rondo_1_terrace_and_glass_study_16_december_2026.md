# Rondo 1 terrace and glass study · 16 December 2026

[Southwest](../../output/renders/Rondo1_glass_detail.png) · [Survey](../../output/renders/ONZ_survey_towers.png) · [Matched still](../../output/renders/Rondo1_glass_towers.png) · [Scene](../../output/Rondo1_glass.blend) · [Fit report](../../output/diagnostics/Rondo1_v3_fit.json) · [Log](../../output/logs/Rondo1_glass.txt) · [Verification](../../output/logs/Rondo1_glass_verify.txt)

The [PDAL crop](../../output/diagnostics/Rondo1_points.json) gave 71,120 returns including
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

[WFC west](../../output/renders/ONZ_West_wfc.png) · [Q22 west](../../output/renders/ONZ_West_q22.png) · [Two adjoining east panels](../../output/renders/ONZ_East_east.png)

WFC uses 78 revised sections. On 2,174 held-out wall returns the median distance
to the fitted plane was 5.3 cm and 95.1% were within 50 cm. Those statistics
measure geometry only. Q22 had no qualifying west wall returns in the same band.
Its envelope stays unchanged. Two 2022 obliques show the same roof from opposite
sides. Manual corners and estimated heights limit accuracy on all three Q22 panels.
The two eastern panels share one crop and agree along the seam to within 0.001 px.
The remaining walls use neutral material. The district ends just north of Q22.

The renderer indexes photo edges once, checks height to distinguish stacked walls
and rejects missing or ambiguous matches. See [measurements](../../output/diagnostics/ONZ_pair_v3_planes.json)
and [scene checks](../../output/logs/ONZ_East_verify.txt). Rebuild in a fresh PowerShell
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

[Before and after](../../output/diagnostics/ONZ_corners_v1_views.png) · [Photo edges](../../output/diagnostics/ONZ_corners_v1_edges.png)

[East preview](../../output/renders/ONZ_corners_v1_east.png) · [West preview](../../output/renders/ONZ_corners_v1_q22.png) · [Measurements](../../output/diagnostics/ONZ_corners_v1_report.json) · [Blender log](../../output/logs/ONZ_corners_v1.txt)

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

[Centre](../../output/renders/ONZ_area_4K_centre.png) · [Junction](../../output/renders/ONZ_area_4K_crossing.png) · [District](../../output/renders/ONZ_area_4K_district.png) · [Render log](../../output/logs/ONZ_area_4K.txt)

The three orthographic views in [onz_area.py](../../scripts/onz_area.py) reuse the packed ONZ East scene.
The script creates temporary cameras and leaves the saved file unchanged. The centre, crossing
and district spans are 738, 464 and 1300 m. The 960 px p4 previews match the final framing.
Cycles rendered 3840 × 2160 with up to 64 samples on the GTX 1660 Ti in 62.2, 72.9 and 63.9 s.
All three PNGs decoded at full size. The observed vehicles and some shadows come from the orthophoto.
The [corner experiment](../../output/diagnostics/ONZ_corners_v1_report.json) was excluded.

Run from the project root. For framing checks use `preview` in place of `final` and list only changed views.

```powershell
$tag = 'ONZ_area_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
& 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe' -b --factory-startup --disable-autoexec 'D:\QGIS\flight_animation\output\ONZ_East.blend' --python-exit-code 1 -P scripts/onz_area.py -- $tag final centre crossing district *> "output/logs/$tag.txt"
if ($LASTEXITCODE) {throw 'Check the Blender log'}
```

### WFC west window study · 17 December 2026

[Grid overlay](../../output/diagnostics/WFC_v1_fit.png) · [Measurements](../../output/diagnostics/WFC_v1_grid.json) · [Render log](../../output/logs/WFC_windows.txt) · [Reopened scene checks](../../output/logs/WFC_verify.txt)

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
The close [photo control](../../output/renders/WFC_windows_control.png) and [geometry](../../output/renders/WFC_windows_detail.png)
share a camera and southwest study light. The [tower](../../output/renders/WFC_windows_west.png)
uses the same light. The [area still](../../output/renders/WFC_windows_area.png) and saved
scene retain the morning sun for comparison with the [existing view](../../output/renders/ONZ_West_wfc.png).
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

[Measurements](../../output/diagnostics/Rondo1_curtain.json) · [Build script](../../scripts/rondo1_curtain.py) · [Render log](../../output/logs/Rondo1_curtain.txt) · [Reload check](../../output/logs/Rondo1_curtain_verify.txt)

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

[West](../../output/renders/Rondo1_lifts_west.png) · [Inputs and counts](../../output/diagnostics/Rondo1_lifts.json) · [Build](../../scripts/rondo1_lifts.py) · [Log](../../output/logs/Rondo1_lifts.txt) · [Reload](../../output/logs/Rondo1_lifts_verify.txt)

Starting from [the previous scene](../../output/Rondo1_curtain.blend), six lift faces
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

[West](../../output/renders/Q22_glass_west.png) · [Report](../../output/diagnostics/Q22_glass.json) · [Log](../../output/logs/Q22_glass.txt) · [Reload](../../output/logs/Q22_glass_verify.txt)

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
The packed scene shrank by 761,476 bytes versus [Rondo 1 lifts](../../output/Rondo1_lifts.blend).
Removed photo assignments affect this comparison. It is not a per-pane storage estimate.

The JSON list supports multiple buildings with the flush glass profile. Supply
dedicated rectangular backing objects and ordered baselines with the exterior
on the right. Mark a face reviewed only after checking its source and geometry.
In a mixed batch unsupported faces keep their previous surfaces and appear under
`skipped`. The driver stops if nothing qualifies. The other panel and ribbon
methods in [facade_instances.py](../../scripts/facade_instances.py) still use their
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

[Before](../../output/renders/ONZ_slabs_control.png) · [After](../../output/renders/ONZ_slabs_detail.png) · [LiDAR fits](../../output/diagnostics/ONZ_slabs_fit_v2.json) · [Scene report](../../output/diagnostics/ONZ_slabs.json) · [Render log](../../output/logs/ONZ_slabs.txt) · [Reload check](../../output/logs/ONZ_slabs_verify.txt)

The [PDAL crop](../../output/diagnostics/ONZ_slabs_pipe.json) reads the local GUGiK 2025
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
study appearance. The [generator](../../scripts/slab_facades.py) estimates window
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

[West close-up](../../output/renders/ONZ_west_slabs_detail.png) · [West pair](../../output/renders/ONZ_west_slabs_west.png) · [Fits](../../output/diagnostics/ONZ_west_fit.json) · [West scene](../../output/ONZ_west_slabs.blend) · [West log](../../output/logs/ONZ_west_slabs.txt)

The [local crop](../../output/diagnostics/ONZ_west_pipe.json) has 480,284 returns.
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

[Before](../../output/renders/ONZ_crowns_control.png) · [After](../../output/renders/ONZ_crowns_detail.png) · [Skyline](../../output/renders/ONZ_crowns_skyline.png) · [Mast report](../../output/diagnostics/ONZ_crowns.json) · [Render log](../../output/logs/ONZ_crowns.txt) · [Mast checks](../../output/logs/ONZ_crowns_verify.txt) · [Shared window checks](../../output/logs/ONZ_crowns_all_slabs.txt)

[Crown builder](../../scripts/onz_crowns.py) replaces the three rough survey prisms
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
