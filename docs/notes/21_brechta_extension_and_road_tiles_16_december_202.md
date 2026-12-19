# Brechta extension and road tiles · 16 December 2026

[Overview](../../output/renders/Brechta_252m_blocks.png) · [Street](../../output/renders/Brechta_252m_street.png) · [Corner](../../output/renders/Brechta_252m_corner.png) · [Scene](../../output/Brechta_252m.blend) · [Render log](../../output/logs/Brechta_252m.txt) · [Reopen check](../../output/logs/Brechta_252m_verify.txt)

`scripts/brechta_extension.py` opens with the original Praga street scene loaded.
It adds 32 m towards Namysłowska and 134 m past Harnasie. One mesh adds 6,078
vertices and 2,464 faces. The derived scene adjusts 2,246 terrain vertices, 20 cars
and 13 trees. The original street scene and optional [roof study](../../output/Praga_atlas.html)
are unchanged. The added overview camera is named `Brechta | adjoining blocks.001`.

The local SKJZ_L axis and widths come from records 3114, 45114, 22709, 23029 and
16763. A smoothed 1 m DTM profile joins the pilot grade. Parking offsets, paths,
markings and kerb cuts are estimates from the local 2025 orthophoto. Side roads
have short approaches only. The far ends blend back into the imagery. The two
crossings and parking limits are specific to Brechta. Courtyards retain baked shadows.

`scripts/road_tiles.py` uses the GeoPackage spatial index and clips widened surface
links at tile boundaries. The [checks](../../output/diagnostics/road_tiles_verified.json)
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
