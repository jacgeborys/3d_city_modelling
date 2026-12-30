# Teatr Wielki and ten ordinary buildings, 30 December 2026

The annotated tag `claude-last` points to 32e8b51. The visual audit and initial pilots are in bf419b7 and [note 47](47_audit.md).

## Map changes

Five registered still cameras use the prepared city, in metres relative to the project origin. The production aerial script applies the local changes to ordinary real2 stills when their targets are within 520 m of a trial site and both roof data files are present. This is a target-based approximation. A distant view can still show the previous models. Use `--base47` for the previous geometry. Explicit `--try` modules retain control. The original city file, old stills, saved preparation, baked shots and film path are unchanged.

- **teatr, teatr_rear, teatr_side** cover the square, rear street and eastern courtyard. The 41,750-face theatre uses local obliques, the footprint and the height raster. The second pass added attic openings, stepped cornices, courtyard glazing and 21 raised clusters on selected roof areas. The interpretation of the vents, curved rear facade, pilasters, bronze group and details is approximate. Roof surfaces remain rather uniform.
- **roofs_south** reuses the finished note 47 comparison at original resolution. Four selected buildings, five sloping roof sections, 41 projections.
- **roofs_north** looks across the neighbourhood west of Holy Trinity Church. The reference is output/audit48/trinity.jpg. FIDs 91060, 11584, 127759, 11585, 81816 and 59271 have one roof deck each. The 0.5 m surface model supplied interior median elevations and 97 raised clusters. The check reserved one fifth of the interior cells before fitting. Median absolute residuals by building were 0.25, 0.31, 0.36, 0.30, 0.18 and 0.13 m. They describe the sampled roofs, without predicting performance on other buildings. Long narrow returns could be ridges or ducts. Street elevation, facade rhythms, storey counts, equipment types and finishes are inferred.
- Skip automatic replacement of complex buildings for now. One nearby candidate had a low median surface and a high wing, a poor fit to a single roof. Test a classifier on untouched blocks and retain existing walls where the replacement loses architectural detail.

## Reproduction

Run at repository root with the existing data and output/t_city.blend. Keep the 1.5 GiB RAM guard and run one Blender at a time. Use Python 3.14 outside Blender. No new downloads.

1. For a fresh workspace with local input layers, generate missing data with `py -3.14 -B scripts/city_block47_data.py` and `py -3.14 -B scripts/city_roofs48_data.py`. These write output/audit47/block.json and output/audit48/{roofs,teatr}.json. Preserve existing reference data when comparing iterations.
2. Run `py -3.14 -B scripts/city_preview47.py teatr teatr_rear teatr_side roofs_south roofs_north`. Each final is output/renders/Warsaw_NAME.png. Existing images are skipped. The preview limits large meshes to about 1,050 m with a 65 m margin around the view, which can affect distant shadows and reflections.
3. Blender saves a per-camera copy under output/audit48 and exits before rendering. Keep the texture limit at 8192 in the new process. The unbounded texture setting produced pink patches on distant ground. Logs are output/logs/audit48_*.log. The original one-process north run hit the memory guard twice. The split runs completed with no change to the threshold.

Preparation and rendering exited 0 for each final theatre view. Front, rear and side took 53, 55 and 56 seconds respectively. North used a 48 s split run and a 22 s texture recheck. South is the prior 48 s still. The lowest observed free memory in the final runs was 1.8 GiB. Final theatre logs use the r2 suffix and north uses verify. New runs use the final suffix to avoid stale trial caches. For changed scenes or materials, use fresh cache and image names before running again.
