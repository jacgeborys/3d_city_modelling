# Two abutments: Pancera viaduct and Poniatowski viaduct (29 December 2026)

User (screenshot): the abutment (przyczolek) meant earlier was the end of the Pancera viaduct by the Copper-Roof Palace, not the river end repaired in note 38. Second one: Poniatowski viaduct next to the National Museum.

## Pancera viaduct and the curve from the tunnel (city_wz.py)
- Was a straight slab across a curved road. Now `CURVE` (station, centre, half width, level, foot of the wall) and `curved(m)`: one sweep from the tunnel cutting to the embankment, open span at stations 182-237, retaining wall on the palace side, grass slope on the south.
- `steps()` puts the drop at the wall back into the ground patch; `height()` seats vehicles on the curve.
- Measured (0.5 m height raster): centre line, width, level, foot of the wall. Inferred: girders, piers, railing, lamp spacing. The cone slopes at the abutments are missing.
- Teeth on the retaining wall by block 2094: ground now drops one metre further back, footway strip covers the joint.
- Copper-Roof Palace keeps the hipped roofs of the city model instead of the crumpled LiDAR surface (`KEEP` in city_special.py). Its walls are still generated.

## Poniatowski viaduct (city_river.py `viaduct`)
- Same axis as the bridge, u = -805 to 0. `lay()` replaces the measured deck and flags it (`d["viaduct"]`), because the test by end points fails once the deck has been straightened.
- The deck starts 30 m before the abutment (u -775): the 4 m terrain slopes down there although the street is level.
- Hand made: arches with closed spandrels, balustrade, tram belt, two stair towers with arcade and stair gallery, station hall roof, eight gate pavilions (`GATES`). Thirteen generated boxes hidden (IDS in city_towers3.py).
- Measured: axis, deck level and width, tower and pavilion plans and heights. Read from the obliques: arch rhythm in the west half. Inferred: arch rhythm east of u -300 (no photo tiles), vault shape, openings.
- Left: the brown tram belt stops at u -805, in the photos it goes on along Aleje Jerozolimskie.

## How to scale up (proposed to the user, not approved yet)
1. Script: compare the model with the LiDAR heights, list the worst places.
2. Repeated buildings: each type by hand once, small models only pick the type from a closed list ("none" allowed).
3. Important single buildings: one Sonnet each, trial on three first. No swarm: one Blender at a time.
4. Places where road, ground and buildings meet: by hand in the main session.

Views: pancer, pancer2, muzeum, muzeum2, muzeum3, gates.
