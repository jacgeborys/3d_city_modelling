# River bridges by hand, old-town bridgehead, Generation Park (29 December 2026)

User feedback: the bridges still looked horrible (Swietokrzyski, Slasko-Dabrowski where it meets the Old Town, Poniatowski, Lazienkowski "a blob"); the Generation Park tower was too glassy; was it confused with Mennica? Yes, it was.

## Names
- **Generation Park Y** (Rondo Daszynskiego, about -872, -246): the tower that this project called Mennica in notes 23-37. Function `generation()` in city_landmarks_b.py; the keys "mennica" and "mennica2" in the roof file keep the old name.
- **Mennica Legacy Tower** (Prosta / Zelazna, building 107306, about -347, -20, mBank sign): dark glass all over with slim vertical fins. The facade readers of note 37 had taken reflections for pale bands; `mbank()` in city_zones.py overrides them.

## Why the decks were blobs
Edges and levels were read from the height raster every 6 m. Cables, masts, signs and ramps bit into them, so straight bridges got bulges (3.8 m at the pylon of Swietokrzyski, 5 m on Lazienkowski). The real axes are straight to about 0.1 m.
- `tidy()` in city_shape.py closes gaps in the edges and smooths the level of every deck; `ease()` puts one smooth curve through the other river bridges (Grota, Siekierkowski, Gdanski, Srednicowy).
- `city_river.py` models three bridges by hand on straight axes, frame u (along), v (across), z.

| Bridge | Measured on the 2022 obliques and heights | Published | Inferred |
|---|---|---|---|
| Swietokrzyski | cable anchors every 12.8 m, pylon place and top, red paths and their bend round the legs | spans 180 + 140, 40 + 40 + 30 m | leg thickness, cable heads, cross beams |
| Poniatowski | seven piers, four towers with arcades (plan and height), tram belt, red railing, white arches | eight spans, 506 m | arch rise, posts, merlons, windows |
| Lazienkowski | pier places, cycle deck under the cantilevers | spans 76.5 + 3 x 90 + 76.5 m, box girders 2.8 x 3.6 m, 15.7 m apart | west approach piers, brackets |

Photo tiles: 373 tiles, 3.6 MB, zoom 19, views N and W, in data/raw/ukosne_tiles/bridges19. Unrolling a photo along the axis gives straight side and top views; the shift between deck and picture was calibrated on the deck edges (24, 20 and 29 m along the view).

## Old-town end of Slasko-Dabrowski
The smoothed LiDAR ground made slopes where retaining walls stand. `steps()` in city_wz.py puts the drop back in memory (wz.npz unchanged); walls, parapets, tram tracks, lanes and footways added. The block beside it (building 2094) is hand-made in city_towers3.py: salmon plaster, blue metal hips.

## Open
- Gdanski is really a two-level truss with trams below: still a plain deck beside the railway truss. Grota, Siekierkowski and Srednicowy use the general recipe.
- Lazienkowski: the two spiral ramps of the cycle decks on the west bank are not modelled.

## Verdict on the facade readers (batch 1): not worth it
Six buildings compared with the oblique photo of the same side (output/renders/Warsaw_facade_batch1_check.jpg). All six are the same type of prefab slab: fine loggia grid, one recessed strip, raised middle roof. The model shows them as six different facades with bands and patches that do not exist. 52 % of the facade area in the batch was marked inferred. No batch 2 with this method. Proposal: sort the buildings into recurring types, model each type by hand once and reuse it on all its copies; landmarks stay by hand.
