# Street level test at Rondo Dmowskiego (30 December 2026)

User: follow bikenyc.netlify.app (realistic at street level), not the Lisbon project terra-a-vista (generalised buildings). Approved: one place with clean streets, furniture and ground floors, one picture at eye level and one from 40 m.
Result: `output/renders/Warsaw_dmowski.png`, `Warsaw_dmowski40.png`.

## How
- `city_street_data.py` (py -3.8, 25 s) -> `data/work/city/street.json`. Zone list ZONES. Everything comes from the local OSM file and the 5 cm photo, no download.
  - OSM `area:highway` outlines match the photo here: asphalt, islands, beds, platforms, tracks. Streets without an outline: axis with a width.
  - Lane lines: strokes traced from the photo are chained, fitted with a smooth curve and redrawn with their own dash rhythm. Arrows are classified and replaced by clean ones. Zebra bars are drawn across the mapped crossings.
  - Trees of the model that the 2025 laser no longer shows (under 1.6 m) are listed and dropped (67 with those on asphalt or rails).
- `city_street.py` (Blender, 14 s): one triangulated ground for the zone (replaces ground, old paint and kerbs), kerbs, rails, wires, lamps, signals, shelters, stairs, bollards, shrubs, people, trams, shop fronts, the Rotunda.
- `city_street_try.py` / `.sh`: quick renders from a cut-down scene, about 30 s a try, 6.6 GB RAM free:
  1. `blender -b output/Warsaw_city_v5.blend ... city_aerials.py -- t --shots dmowski40,dmowski --bake D:/QGIS/flight_animation/output/t_dmowski.blend --size 1200 --fog 1.0 --ao .6 --real2` (3 min)
  2. `bash scripts/city_street_try.sh t dmowski --trim 1500` (once: drops what is over 1.5 km away, textures to 4096)
  3. `bash scripts/city_street_try.sh TAG dmowski [--size 1920 --samples 48]`. Delete `output/t_dmowski.blend` afterwards.
- Two views in one normal session stopped three times at the RAM guard; the cut-down scene solves that.

## Measured, mapped, inferred
- Measured: lane lines, arrows, Rotunda (48 folds, radius 17.5 m, rim 11.6 to 14.5 m, ring 11.3 m), standing cars, terrain, tram positions (photo).
- Mapped (OSM, ODbL): outlines and positions of beds, stairs, lamps, signals, masts, shelters, bollards, bins.
- Inferred: shape and size of all furniture, side and arms of signals, wires, planting, stairs below ground, people, tram type, all shop fronts (trades instead of names), Rotunda interior.

## Left
- Not yet part of the normal aerial pipeline: city_aerials.py does not call city_street.build. The main aerial views still show the old junction and the old Rotunda.
- Novotel podium and Widok Towers are still generated facades; the sunken square by Metro Centrum has no detail.
- People are simple up close (none nearer than 15 m); buses are missing; some worn lane lines are missing.
