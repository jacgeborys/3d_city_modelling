# Aerial roads and one working scene · 31 December 2026

Open `output/Warsaw_city_v6.blend` in Blender 5.2. The scene has an initial Defilad camera, sun, sky, trees and vehicles. Keep the local project assets in place. The file uses external textures. A fresh Blender process found 589 objects, no missing file images and no linked libraries. The still scripts replace the marked camera population in memory and leave the master intact.

## Reading the comparisons

- `roads_east` shows the east approach to Most Łazienkowski. Four ramp joins, a tapering median, edge strips, three through lanes in each direction and traffic replace the blank deck and discontinuous barriers.
- `roads_south` shows al. Niepodległości over the Trasa Łazienkowska trench near Wawelska. The earlier deck sampled the road below. Its new elevation interpolates between the approaches. The tram reservation, crossings, traffic islands and service lanes follow the upper level.
- Local BDOT10k carriageways, OpenStreetMap geometry and the 0.5 m centre orthophoto informed the layouts. Intermediate heights, paint, lane transitions and vehicle positions are inferred. Some joins into the old surfaces are still visible. These are aerial approximations.
- The wider pass adds 133.06 km of inferred edge lines along 613 existing links. It avoids previously detailed junctions and screens for pavement, slope and bridge conflicts. Only the two sites above received detailed geometry changes.

The full 1920 × 1080 stills are in `output/renders/Warsaw_roads_{east,south}.png`. Compare each with the same camera in `output/audit50/roads_{east,south}_pair.jpg`. Baseline PNGs remain there. No video or camera route was produced.

## Running another check

Run `py -3.14 -B scripts/city_preview47.py roads_east roads_south` from the project root. Completed views are skipped. Add `--version Trial2` with a new alphanumeric label after edits to avoid reusing cached geometry or pixels. Temporary view scenes go to `output/archive/view_cache/`. Logs are in `output/logs/audit50_*`. Run only one Blender process at a time with the 1.5 GiB guard.

## Recovery

The manifest at `output/archive/2026-12-31/manifest.json` maps 76 prior scenes and 11 backups to their original paths under output. Keep this archive until a later deletion decision. Preview caches are separate.

- `py -3.14 -B scripts/city_archive50.py verify` checks the archived SHA-256 values.
- `py -3.14 -B scripts/city_archive50.py restore` puts older scenes back at their original paths so relative textures resolve. It refuses conflicting files. The archive command moves them back after validating the working master against `output/audit50/verified.json`.
- For historical reconstruction only, the input was the restored `output/t_city.blend` with the local city datasets. Run `py -3.14 -B scripts/city_roads50.py` to prepare shoulders.npz. Under ram_guard.py run Blender in background with that input and `--python-exit-code 1 --python scripts/city_master50.py -- build`. The builder refuses an existing v6. Reopen v6 with the same options ending in `-- check` to record its checksum. Continue normal work from v6.

Next inspect the busiest remaining aerial junctions for disconnected ramps, overlapping traffic levels and missing medians before adding smaller street features.
