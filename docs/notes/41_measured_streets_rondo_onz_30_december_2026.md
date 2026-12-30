# Streets measured automatically, Rondo ONZ, Atrium 2, SKYSAWA (30 December 2026)

## Streets (city_survey.py, used by city_street_data.py)
- User on the first Rondo ONZ version: road edges blobby, signal pole on a crossing, painted lines missing. Cause: asphalt outline traced from an older coarse mask, lines read from a coarser photo.
- Kerbs and surfaces now come from the national survey map BDOT500 (GUGiK KIBDOT, WMS, 5 cm a pixel). Areas between its lines are separated (gaps under 1.1 m closed) and each is asked for its class: jezdnia j.mb = asphalt, j.kb / j.bt = paved, chodnik, trawnik, zakrzewienie. Areas without a class count as asphalt if over 70 % of them was asphalt before.
- Paint: 2025 orthophoto, 5 cm (GUGiK HighResolution). Narrow strokes brighter than both sides, so it works in tower shade. Zebra bars, give-way triangles, arrows, solid and dashed lines are told apart by size. Mapped crossings are drawn whole and moved to the measured bars.
- Poles: filled dots of the utility map (KIUT). Signals, lamps and masts snap to them and are kept off roads and crossings.
- Inferred: lane line parts under cars, people, trams at Rondo ONZ, which mapped signal belongs to which pole.
- City vector services (wms.um.warszawa.pl, layer NMZ_JEZDNIE_CHODNIKI) return empty answers.
- Known faults: some worn arrows still misread, signal gantry arms sometimes read as a line, red cars filtered by distance to a cycle path.

## Rendering
- `city_aerials.py --prepare output/t_city.blend` saves the prepared city once (4 min, 1.6 GB). `SCENE=.../t_city.blend bash scripts/city_aerials.sh TAG "view" ...` then needs about 40 s a view, 8 s of it loading. Pictures are written as .part.png first, so a stopped session leaves no broken file. Prepare again after any change to buildings or streets.

## Buildings (city_towers4.py)
- Atrium 2: zone model had split the walls at 44 and 57 m (shade taken for another facade) and gave the lower part a default curtain wall. Now one pattern from the first office floor to the cornice, different on long and short sides.
- SKYSAWA: tower down to the ground, wings of 66, 40.5, 20.5, 16 and 13 m from LiDAR. Ground floor and plant inferred.
- Same fault likely elsewhere: 12 of the 67 zone buildings change pattern by height on over half of their walls, 58 have over half of their walls inferred.

## User's next list, checked against the data
- Mennica Legacy Tower roof: LiDAR rises from about 115 m at the north end to about 139 m at the south, in steps or a slope.
- Osiedle Za Zelazna Brama: 16 slabs of 86 to 89 x 15 to 16 m, 50 m high in OSM: one hand-made type for all.
- Swietokrzyski bridge, east end: deck about 7.5 m above ground at (2614, 1180), ground level at (2653, 1201): the ramp over the last 45 m is too steep in the model or cut short.
- Hotel Bristol, Presidential Palace, Domy Centrum (Junior and neighbours), Centrum Krolewska, Warsaw Towers: generic or mostly inferred. Wiadukt Markiewicza (Pancera) and its neighbour: to look at.

## Scaling the streets (estimate, not started)
- Centre 3 x 3 km: 830 tiles of 100 m, about 1 GB, about 1 hour. Core 6 x 6 km: 2,850 tiles, about 3.3 GB, about 3 to 4 hours. Needs tiled files and lighter furniture far from the camera. Ask before the download.
