# City shape: terrain, bridges, towers, courtyards (29 December 2026)

User goal: get the shape of the whole city right, so renders can be combined with other city maps. Stills only (user, 29 Dec).

**Sources**
- Ground: official GUGiK NMT, 4 m, whole city (`city_dtm.py`, 50 MB); 1 m LiDAR ground on the escarpment, Wislostrada and the bridge approach (`city_wz_data.py`).
- Heights above ground: the parallel project `D:/QGIS/lidar/trees`: `data/lidar/warszawa_sheets/*.tif` (0.5 m, int16 cm, 2025, some edge sheets 2018, includes buildings and bridges) and tree crowns in `warszawa_sheets_canopy` (1 m tiles named left_bottom.tif). Read only. Used here for roofs, bridge decks and masking crowns; the model's own trees do not come from it yet.

**Before:** the ground was interpolated from building bases: 45 % of the Old Town and escarpment area was more than 2 m off, river flat, bridges 5-9 m too low.

**Steps** (py -3.8, then applied in memory by `city_aerials.py --real2`)
1. `city_terrain_data.py` -> terrain_v2.npz; `city_bridges_data.py` -> bridges.json (266 bridges and viaducts); `city_shape.py` seats river, ponds, walls and builds the decks. Quay walls: `city_wz.quay()`.
2. `city_tiers_data.py` -> tiers.json; `city_towers2.py`: Blekitny Wiezowiec by hand, 14 other towers from measured outlines with the facade type read from 2022 obliques.
3. `city_aerials.py ... --shapecheck --nofix` -> shape_base.npz; `city_fix_data.py` -> fixes.json; `city_fix.py`: 707 courtyards and gaps opened (17 ha the generator had roofed over), 148 parts raised, 32 missing buildings added (e.g. Warszawa Zachodnia platform roof, 114 m tower at Burakowska side).
4. `city_colours.old_offices()`: 60-odd low "glass offices" under copper or tile roofs became plaster (rule by roof colour, not checked one by one).

**Check** (`--shapecheck`, then `city_shape_check.py`; 6 x 6 km centre, scene seen straight down against the 2025 surface)

| | before step 3 | after |
|---|---|---|
| ground within 0.5 m | 98 % | 98 % |
| roofs within 2 m | 70 % | 74 % |
| roofs within 5 m | 87.5 % | 92 % |
| over 45 m, within 5 m | 63 % | 69 % |

"Over 45 m" is low because spires, sloping tops, masts and plant rooms count, and the measured surface is noisy on glass roofs.

**Known gaps:** two blocks have a BDOT footprint but nothing in the 2025 flight, near (-1262,-486) and (-149,392): left as they are. A 60 m block near (-127,63) and a few 30-50 m ones are still missing. Windows on new courtyard walls copy the building's own pattern (inferred). Vegetation and small stairs on the quay are simplified.
