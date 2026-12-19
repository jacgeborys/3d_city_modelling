# Rondo ONZ survey model · 16 December 2026

[District](../../output/renders/ONZ_survey_district.png) · [Towers](../../output/renders/ONZ_survey_towers.png) · [Junction](../../output/renders/ONZ_survey_junction.png) · [Blender](../../output/ONZ_survey.blend) · [Geometry report](../../output/diagnostics/ONZ_v2_checks.json) · [Log](../../output/logs/ONZ_survey.txt)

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
