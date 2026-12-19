# Brechta street and Warsaw context • 16 December 2026

[Open the gallery](../../output/Brechta.html) with the renders folder beside it. The Street and
Kerbside tabs have matched camera sliders. Control views use the original Praga file with
the same new sun direction, exposure and lens as the updated views. The control is 1440 × 810
at 18 samples. Final neighbourhood views are 1920 × 1080 at 32 samples.

### [Praga street model](../../output/Praga_street.blend)

- `praga_vehicles.py` generates original shared compact, saloon, estate, crossover and
  panel van meshes. Close variants add arches, mirrors, wipers, wheel and lamp details.
  The ten meshes serve all 1,325 ortho detections. Close detail is fixed at build time
  within 92 m of any study viewpoint. Types, direction, number plate marks and fittings
  are illustrative. Glass is shaded opaque. Large vehicles still use a scaled van.
- `praga_street.py` models an approximately 86 m stretch of ul. Bertolta Brechta and fits
  19 vehicles to the grade. BDOT10k SKJZ_L record 45114 gives the axis. Parking bands,
  hedge extents and kerbs were fitted by inspection of the [ortho grid](../../output/diagnostics/street_grid.png).
  The grid uses the original wall axes. The road builder uses the slightly rotated official
  street direction. Width including parking was estimated from the photo. The model
  regrades a narrow terrain strip and adjusts trees near the carriageway. Lamps, drains,
  paving joints, hedge shapes and finish materials are generic. At the ends of the street
  the new geometry meets the old imagery abruptly. Other roads retain the textured ground.
- `praga_bays.py` fits three additional reviewed frontages. [Oblique samples](../../output/diagnostics/bay_samples.png)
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

### [Warsaw massing](../../output/Warsaw_massing.blend)

The separate city context uses local Warsaw BDOT10k GeoPackages in
`D:/QGIS/bdot_basemap/Warszawa`. Both projects use metres relative to EPSG:2180
(638802, 490355). The city has a level base at zero and the neighbourhood uses its
local DTM. Do not overlay both models without removing duplicate context geometry
and reconciling elevations near the boundary.

- 166,700 open-bottom building shells in 1,897 populated building tiles. 399 records
  marked destroyed were excluded. Other recorded statuses, including construction,
  are included. Flat roofs are estimated at 3.10 m per storey plus 0.65 m. 283 records
  with no usable floor count use one storey. These heights are unsuitable for surveying.
- The [500 m tile index](../../output/Warsaw_massing_index.json) assigns every included
  BUBD_A feature and all 69,505 SKJZ_L records to one cell by bounding-box midpoint.
  Each layer uses IDs from its local GeoPackage. Keys are southwest corners in metres.
  A building can cross a tile edge. Load neighbouring cells when extracting a region.
  Brechta 45114 belongs to 638500_490000. In Blender, B and R identify building and
  road meshes by cell. Street strips skip below-ground roads and use 5 m where no width
  is supplied. Intersections and bridge elevations are schematic. PTLZ_A and PTWP_A
  supply flat wooded areas and water. This is a context model without street detail.
- Cameras cover central Warsaw, the city extent and Praga. The saved project includes
  all cells. For the [central preview](../../output/renders/Warsaw_massing.png), the build
  script skips distant building and street meshes in memory after saving.

```powershell
$env:CITY_NAME = "Warsaw_" + (Get-Date -Format "yyyyMMdd_HHmmss")
& "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b --factory-startup --python-exit-code 1 -P scripts/warsaw_tiles.py
```

Set WARSAW_BDOT to change the source directory. The script reads the local 2D
EPSG:2180 GeoPackage format directly and rejects other geometry encodings.
