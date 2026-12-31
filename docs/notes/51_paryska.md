# Aleja Stanów Zjednoczonych over Paryska · 31 December 2026

The western end of span 228 in the local bridge survey drops towards the ground. Its ramp ends also fall away. In the previous aerial this looked like an abrupt end to the road. The completed alignment follows the [Warsaw municipal photoplan](https://wms.um.warszawa.pl/serwis?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetCapabilities) and the carriageways in the local OpenStreetMap extract.

The reference was one 1800 × 1200 JPEG from the city WMS, layer `RASTER_FOTOPLAN_2021`, WMS 1.1.1, EPSG:2180, bounds 640259,486305,641159,486905. The crop is in `output/audit51/warsaw2021.jpg`. It covers the approach, Paryska and the next crossing. It informed geometry only. Treat the six through lanes as the 2021 arrangement. Construction-era lane counts differ on some links.

## What changed

The modeled road runs 704 m from the previous eastern bridge approach through the next overpass. The two carriageways follow a common elevation profile fitted to the upper deck samples and the approach terrain. The eastern median widens under the next bridge. Ramp tapers, transitions, elevations between samples, paint, structural dimensions and vehicle placements are inferred. Traffic refreshes for stills. The camera path and motion simulation are unchanged.

Check `output/audit51/profile.json` for terrain separation and vertical rays onto the new mesh at half-metre intervals along all six lanes. The first trial exposed a base-versus-centre error in the support geometry. The mesh checks guard against repeats. They cover the through lanes of this mesh only. The ramp joins and neighboring geometry also need visual inspection. These elevations are suitable for aerial visualization only.

## Reproduction

Use the 1.5 GiB guard and one Blender 5.2 process at a time. Open v6 from its original location under output and run `scripts/city_paryska51.py -- build` as a Blender Python script. It refuses to overwrite v7. Reopen v7 with the same script and `-- check`. The output scene needs the local textures.

Run `py -3.14 -B scripts/city_preview47.py paryska paryska_wide`. Finished stills are skipped. Add `--version Trial2` for an unused comparison label. The full-size results live under `output/renders/Warsaw_paryska*.png`. In `output/audit51/paryska*_pair.jpg` v6 is on the left and v7 on the right. Logs are under `output/logs/audit51_*`.

The previous working file is preserved in `output/archive/v6/Warsaw_city_v6.blend`. Its checksum is recorded in `output/audit50/verified.json`. To recover the old scene, copy it back to output under its own name so relative image paths resolve. The earlier dated archive has a separate manifest. The discarded support trial is isolated in `output/archive/trial51`.

## Next aerial checks

In the original bridges.json, screen spans at least 11 m wide with at least ten samples starting within 5 km of the local origin. Four have consecutive elevation changes over 1.5 m. Besides 228, inspect 150 near Obozowa and al. Prymasa Tysiąclecia, 224 on the Poniatowski approach and 151 near Most Gdański. Check the transport mode of 151 first. Some spans may already have custom corrections in Blender. Confirm the visible problem and compare an older photoplan before replacing geometry.
