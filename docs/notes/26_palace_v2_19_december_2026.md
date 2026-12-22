# Palace of Culture and Science v2 · 19 December 2026

Replaces the v1 stacked-box Palace (`onz_palace.py`) and its wing roofs (`onz_day_palace.py`) in a copy of Warsaw_auto_city_v2.

## Pipeline
1. `scripts/onz_palace_fit.py` (system Python) crops LAZ N-34-139-A-c-1-1-3-3 and -3-4 to `output/diagnostics/Palace_2025_all.csv`
   (4.0 M points, once; cache `Palace_2025_uvzc.npy` in the Palace frame: local (555.7, -129.4), 21.25 deg).
   Class-6 max surface at 0.25 m, holes filled from the v-mirror (and u-mirror around the tower), closing 2 m, opening 3 m.
   Plateaus: 0.8 m height quantisation, strips under 1.75 m merged into neighbours, loops simplified (2.2 px) and squared
   (axis snap within 8 deg, short diagonal chamfers removed). Each edge is split into runs by the roof height outside it.
   Writes `Palace_fit.json` (142 plateaus, 154 loops) and `Palace_fit_plan.png`.
2. `scripts/onz_palace2.py` builds one mesh (121k faces): exposed wall bands get recessed windows on a bay/floor grid,
   lesenes, sills, cornices, attics and pinnacles; ground floors are taller with arched openings where wide.
   The shaft is the measured square (half 19.4 m, top 133, terrace 135.5) with a grand pinnacle crown and corner turrets.
3. Manifest `output/diagnostics/Warsaw_palace_v2_manifest.json` (base Warsaw_auto_city_v2.blend, key `palace`).
   Context removed inside the complex outline: 494 BDOT faces, 34,452 relief faces.

## Measured
Plan of every plateau and its height (wings 15-33 m, pavilions 59.6 and 69 m, shaft 133 m).
Upper tower half-widths from wall points: stage 8.3 (to 151.5), balcony 10.7, arcade 8.45 (to 163.8), cornice 9.2,
stage 8.5 (to 170.3), clock box 5.4 (to 182.2), cornice 6.4, copper roof to 188, ring 3.9 at 190, spire 2.3 to 216,
1.5 to 228, 0.85 to 234, tip 238.6.

## Inferred (z21 obliques, regularised)
Shaft bays 4.85 m and floors 3.85 m (autocorrelation on rectified elevations, weak), paired windows, 3 arches per side,
6.3 m dials at 177.3 m, copper and gilt finishes, stone colour, antenna masts. Wing porticos, sloped copper roofs and
sculpture are not modelled.

## Renders
`output/renders/Warsaw_palace_v2_{palace_hero,palace_tower,palace_wings,palace_oblique}.png` (final 1080p).
palace_oblique matches the south z21 oblique direction for comparison; massing agrees. palace_hero is partly hidden by
the towers west of the Palace: pick another hero direction next time.

## Windows v3 (same day, scene output/Warsaw_palace_v3.blend)
Photo crops of the shaft and pavilions (rectified z21) show single portrait windows in recessed vertical channels between
broad piers, a raised panel in each spandrel, plain corner piers and off-white casements with a mullion and a transom.
The grid now draws: plain corner margins (8-14 % of the wall), channels 0.25-0.45 m deep with dark spandrel panels,
windows set 0.14 m further back with frame, mullion, transom and stone sill, a double-height arched top storey on the shaft,
a string course over the taller ground floor, and glossy greenish glass mixed with curtains and blinds.
Cladding gets procedural soot streaks (noise stretched vertically). 3546 windows (v2 had 6096 paired ones), 117k faces.
palace_hero moved south-east (clear view); palace_close and palace_wingclose added.
Renders: output/renders/Warsaw_palace_v3_*.png.

## Top v3 (23 December 2026, scripts/city_palace_top.py)
Everything above 112.3 m is cut off the v2 mesh and rebuilt in memory (26.6k faces); nothing is saved in the .blend.
- Measured (LiDAR ledges and half-widths): cornice 133, roof 135.5, antenna deck 137.5, balcony 153, cornices 161.6 and 164.6, clock ledge 177, eaves 183.5, roof profile, antenna rings, ring at 226, tip 238.6.
- Read from rectified obliques: five gallery openings 4.32 m apart between solid corner bays, balls and obelisks alternating on the attic, scrolled gables on the corners, arches at 0, 3.45 and 5.9 m, dial with Roman numerals and plaster ring, triangular niches in the frieze, ribs and slit windows of the roof.
- Correction: v2 had the dial centre at 177.3 m. That is the ledge above the clock; the dial centre is about 172.3 m.
- Inferred: relief depths, positions of dishes and masts, rust pattern, block pattern of the masonry.
- The z21 mosaics are not a clean parallel projection for tall towers: near the top the picture is shifted by about 5-10 m sideways and up and enlarged about 10 %. Take proportions from the photo and heights from LiDAR.
