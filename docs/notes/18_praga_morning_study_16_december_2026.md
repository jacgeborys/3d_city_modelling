# Praga morning study (16 December 2026)

Open [the comparison](../../output/Praga_compare.html) locally with the adjacent renders folder in place.
[Overview](../../output/renders/Praga_1080p.png) and [balcony view](../../output/renders/Praga_detail.png)
are stills. The [Blender project](../../output/Praga.blend) contains two cameras, a packed 10 cm
ortho and a separately editable mesh called `Praga | southeast loggias`. The control is the
previous PROC setup at the same camera, 1152 × 648 with 18 samples. The main render uses
1920 × 1080 with 40 samples. Render resolution and sampling also contribute to sharpness.

### What comes from the survey

- Source data on disk only. GUGiK 2025 LiDAR and ortho, BDOT10k footprints, Warsaw 2022
  oblique imagery by MGGP AERO. Dates differ. This is a local visual study. See the existing
  reuse notes before publication.
- The long southeast face of building 23 in tile `zol` has narrow projecting balcony stacks
  at about 9.5, 24.6, 39.8, 55.0 and 70.0 m along the wall. The N mosaic shows paired
  recessed bays between stacks. See [the projection check](../../output/diagnostics/praga_projection.png).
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
