# Distant views, 31 December 2026

All of this is in `scripts/city_render_worker.py`, in memory. The master is unchanged.

- **Blue holes.** Surveyed street blocks replace the cut-out `City | ground`. The worker hid every `Street |` object beyond about 1.5 km, including `Street | ground`, so the sky showed through. The ground now stays.
- **Memory.** Full ground went past the 1.5 GiB guard. `simplify` merges ground points closer than about 1.5 pixels, and to 16 m outside the view. Points only merge, tile rims stay. Shrubs are dropped for cameras above 250 m. `bmesh.ops.dissolve_limit` crashed Blender on these tiles.
- **Photos.** Cameras above 150 m use smaller copies of the aerial photos (6000 px, 4096 px above 250 m), cached in `data/work/city/current/textures`. Originals are untouched. The cache can be deleted.
- **Grey walls.** Procedural windows of one or two pixels averaged to grey streaks. `distant_look` fades panes and reflections from 700 to 1800 m. It also removes the cloud shade, thins the haze and strengthens the sun. Tested without effect on the grey: cloud shade, camera clip range.
- **One render per Blender process.** A second render in the same session adds memory and trips the guard.
- **New cameras.** `panorama`, `ochota`, `vistula`.

The image check in `city_render.py` tests only size and contrast. It passed the pictures with holes, so look at wide views after a change.
