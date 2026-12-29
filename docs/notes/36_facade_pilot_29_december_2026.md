# Facade pilot and Plac Na Rozdrozu (29 December 2026)

## Facades from straightened photos
User approved a pilot with small reader agents. Chain (about 2 min for 20 buildings, no downloads):
1. `city_aerials.sh ... --dumpwalls`: walls as they stand in the finished scene -> walls_final.npz.
2. `city_zones_data.py pick`, then `measure OUT fid...`: the 2022 obliques are aligned on the LiDAR surface (all height steps around the building; scale 1.03, shift mostly under 2 m), each wall is straightened, hidden parts are masked, zones are cut where colour, contrast or edge direction change (upwards, sideways, corner patches).
3. Readers (Haiku agents, 14-18 pictures each, about 90 s and 70k tokens each) fill in docs/facade_form.md: which zones are the same pattern, material, glass, what is not a wall. Answers: data/work/city/zone_names.
4. `city_zones_data.py merge`: spacing of storeys and bays from the photo, one glass per building -> zones.json.
5. `city_zones.py apply()` (part of --real2, off with --nozones) builds every zone with the tower kit.

## Result
- Two readers of the same 18 walls: 98 % of the area the same on wall or not, 86 % on the pattern, colours 15/255 apart.
- Against hand models: North Gate frame 28-31 m (28.6), Trade Tower granite found on both sides but its levels are up to 13 m off (9 cm photos, weak alignment). LiDAR shows no 92 m ledge on its west front, so the hand model may be wrong there: open question.
- Used for 12 buildings. 31520 (white frame, came out too blue) and 3319 (local 761,-604) went back to the old facade; 3319 was read as smooth glass, the photo shows a grid. 162449 was a building site in 2022. 64451 is mostly covered by a hand model.
- Weak points: glass in reflections, deep shade, one side taking another side's levels when it cannot be seen (marked inferred).

## Plac Na Rozdrozu
The tree project's height raster counts this deck as ground, so the square lay at the bottom of the cutting and traffic crossed the expressway. `city_bridges_data.level()` puts it between the banks (5.4 m over the road), `city_rozdroze.py` builds the square from the 2025 photo. Two more decks look suspicious, not checked: (-3013,-1824) and (4144,-511).

## Views
All cameras live in SHOTS of `city_aerials.py`. Panoramas to keep (user, 29 Dec): north, east, south, west (`--fog .45`), overview (`--size 2560 --fog .8 --light morning`), centre, river, palace, defilad, saski, scarp, powisle, blue. All with `--ao .6 --real2`.
