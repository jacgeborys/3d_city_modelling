# Central roof selection and Zach?ta, 31 December 2026

## What the city can use

The scan covered 5,081 roof groups in the existing central lidar_roofs_v2 file. 100 groups passed the data screen. The prepared city retained 96 complete matches. Each matched group belonged to a different FID. Four were skipped because the live geometry or topology differed. The counts below overlap.

- Eight roofs passed a test for adjusting interior heights without moving their perimeter. The majority of accepted roofs keep their existing surfaces. The visible gains are mostly material and equipment detail.
- 68 roofs have a colour derived from the local roof photograph. Median RGB from inside the footprint drives the existing weathered roof shader where the colours are consistent. The rest keep their photographic texture.
- 651 raised clusters received geometry on 95 buildings. The locations and top elevations come from the surface model. The interpretation as chimneys or service housings, the caps, roof-aligned bearings and grilles are inferred. Some clusters may be other objects.

These are counts from a guarded Blender check on the whole prepared city (output/logs/mesh_check49d.log). Each camera adds only intact matches near its target. A guard radius of 540 m keeps memory bounded. Named comparisons also cull distant geometry before building. Distant shots can show earlier versions. Scene changes are in memory. The original city files and previous 65 renders stay untouched.

## Selection and validation

The data step associates source faces by their three-dimensional centres. Multi-face hips must have one flat support polygon. The joined faces may slightly overhang that polygon. Complex or split outlines, courtyards, protected sites, existing tinted meshes, insufficient coverage and poor fits are excluded. The code and output/audit49/finished/report.json give thresholds and rejection counts.

A robust slope and eave fit uses the distance to the perimeter. Every fifth interior grid cell is reserved from fitting. Evaluate the original triangles and the proposed surface on these cells. Keep the original boundary vertices. Accept a fraction of the proposed height change only if neither median nor 90th percentile absolute error increases. These selection checks use the same surface model as the original mesh. An independent survey would be needed to assess external accuracy.

Blender compares the exact float32 vertices including duplicates stored separately for each triangle. It checks numbers of complete faces and skips partial matches. A downward ray at each proposed vent tests that the cap meets the roof. Do not loosen these checks to increase counts.

## Reproduce

From the repository root with the existing data and output/t_city.blend, use Python 3.14. Run one Blender at a time with the 1.5 GiB guard.

1. `py -3.14 -B scripts/city_roofs49_data.py` writes fit.npz and report.json in output/audit49/finished. This refreshes both working files.
2. `py -3.14 -B scripts/city_preview47.py zacheta district_nw district_se district_centre` skips completed PNGs in output/renders. Use `--baseline` for pre-pilot geometry and `--version NAME` with a fresh alphanumeric name for a separate trial. Trial stills, cached scenes and raw PNGs go in output/audit49. Logs are output/logs/audit49_*.log.
3. The normal real2 still path in city_aerials.py calls city_roofs48.build, which loads city_roofs49 and city_zacheta. Each data-dependent patch checks for its own files. Explicit --try and --base47 continue to take precedence. No automatic changes to film or prepared scene files.

## Still checks

- [Zach?ta comparison](../../output/audit49/zacheta_pair.jpg). The eastern entrance uses the measured orientation and local 2022 W and S obliques. The arches, cornices, sculptural relief, lanterns and glass divisions are simplified. The original B8 rear skylight remains. Clipping of the original automatic hip is limited to its roof material. The old LiDAR fragment protruding through the pediment was identified by ray casting. Its overlapping faces are removed in memory. Only the entrance view was checked.
- [Northwest](../../output/audit49/district_nw_pair.jpg), [southeast](../../output/audit49/district_se_pair.jpg) and [centre](../../output/audit49/district_centre_pair.jpg) are native-resolution pairs at the largest local difference. These views applied 37, 17 and 28 details respectively. The centre also changed the interior height on FID 99530. The roof additions can overlap earlier generated service boxes. The screen does not identify their functions.
- Final renders use the clean cache for the gallery and aligned caches for the districts. The earlier trials and unmodified controls remain under output/audit49. The logs show no final texture errors. The four final PNGs in output/renders were checked against their corresponding working files. Reuse the guarded two-process preview path in note 48.
