# Praga atlas and roof test · 16 December 2026

Open [the atlas](../../output/Praga_atlas.html) locally with the renders folder beside it.
The first three views link to successively closer views at the projected midpoint of the
Brechta street reference line. Block compares separate city and street scenes over 276 m.
The cameras agree at both endpoints, the midpoint and the project origin. This checks
camera registration only. The city still has estimated heights and level ground.
Overlapping road strips no longer cast shadows on each other in these atlas renders.

Roof test compares [the saved model](../../output/renders/Atlas_final_detail.png) with
[the test build](../../output/renders/Atlas_roof_test.png) at the same camera. Two adjacent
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
these comparisons intact. See [the projection log](../../output/logs/Atlas_final.txt) and
[roof test log](../../output/logs/Atlas_roof_test.txt).
