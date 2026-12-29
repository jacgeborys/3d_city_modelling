# Roads, squares and facades with levels per side (29 December 2026)

User: more realistic roads and lane numbers (Plac Bankowy, Ratusz), brown slab by Ogrod Krasinskich, Ilmet, GUS, Focus, North Gate, Warsaw Trade Tower, Arkady Kubickiego, Central Point; newer pictures for the changed squares.

## Roads (centre covered by the 5 cm photo of 27 April 2025)
Order: `city_intensity.py` -> `city_cars_data.py` (26.7k vehicles, then `fleet`) -> `city_kerbs_data.py` (asphalt classifier, 4 min; `shape` alone 40-75 s) -> `city_paint_data.py` (5 min) -> `city_squares_data.py` (must follow every `shape`) -> `city_trees_extra.py`.
- Lane lines, arrows, BUS, hatching, crossings and red cycle surfaces are traced from the photo, so lane counts are real there. Not covered: outside the photo and x > 206, y < -430 (GUS, Focus): old markings from the map.
- Kerbs keep the map's straight edge unless the photo differs by more than about 2 m. Patches read through tree crowns or deep shade are left to the map.
- Vehicles stand where they stood on the photo. Direction from OSM one-way tags, else keep right. Buses stay simulated.
- `city_trees_extra.py`: 19.7k crowns present in the LiDAR canopy but missing from trees_v2, e.g. the grove between Ilmet and Aleje Jerozolimskie (the map has a car park there).

## Squares
No newer orthophoto: the 2026 national index has no sheet over these squares and the time service still returns the 2025 photo (checked 29 Dec 2026). Plac Bankowy and Plac Centralny come from OpenStreetMap of 29 Dec 2026 (ODbL): beds, trees, water, bays, benches. Inferred: planting, height of young trees. The theatre plot (TR Warszawa) is bare ground. Also corrected: Trzech Krzyzy, Powstancow, Teatralny, Zgoda.

## Buildings (`city_towers3.py`)
Rule from the user: facade patterns do not change at one level all round. Before modelling, put the four oblique sides next to each other and read the level of every change per side from the LiDAR.
| Building | What differs per side |
|---|---|
| North Gate | frame 28.6 m high in the west and south, full height in the north-east; north end of the west curve is glass to the ground; glass volume to 39 m behind the frame |
| Trade Tower | granite to 92 m (south, half of the west front), 112 m (south-east), 142 m (east, north); terrace at 150 m, crown from 160 m |
| Ilmet | dark glass and two white boxes to the avenue, ribbon windows in the court, blank white south wall, glazed corner on stilts |
| Central Point | was the generic "Metropol" of batch 3; white cross fins crowd towards the ground, louvred base 16 m, blind podium 27 m in the north |
| City Hall, Bank Polski, exchange | wings, ridges and dome from LiDAR, roofs as clean planes |
| Others | Krasinski slab, GUS, Focus, Arkady Kubickiego |

Ilmet is shown as it stood in the 2025 data; OSM marks it for demolition. Hidden parts, rooms and mouldings are inferred.

## Rendering
`city_aerials.sh` now renders all views of a list in one Blender session: about 105 s to prepare, then 20-25 s a view.

## Next
Proposed, waiting for the user: pilot on 20 buildings with straightened walls, automatic pattern levels per side, small agents only for naming materials. Also: missing 30-60 m blocks, SE photo sheet (about 1.1 GB, ask first), longer quay walls.
