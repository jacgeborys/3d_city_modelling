# Realism pass 2: trees, traffic, scans, sky (25 December 2026)

Prompted by the Bike NYC credits (docs/bikenyc_credits.txt): scanned surfaces and photographed skies. Result: output/renders/aerials_v5_real2 (8 views, _sheet.jpg); aerials_v5b_checked has trinity and rondo after the checker fixes. Compare with aerials_v4_fog.

Render: `bash scripts/city_aerials.sh TAG "saski palace" --size 1920 --fog 1.0 --ao .6 --real2` (one view per run, about 1 min each, 3-5 GB stayed free). Without --real2 the old look remains.

- Trees: city_trees_data.py lets the tallest trees claim room for a full crown (408k -> 354k); the old 6 m grid made narrow columns. city_trees.py builds crowns from 30-70 leaf puffs on a trunk and limbs, three levels of detail around the camera. Heights and positions measured; crown widths and species invented.
- Black leaves: Blender turns the normals of back faces, so leaf triangles must face outwards.
- Traffic: city_traffic.py takes driving directions from the local OSM cut (5,060 of 5,147 roads matched, 1,753 changed). Output traffic_v2.npz (the first run used 4 s only; the flyover needs `city_traffic.py 30 sim` again). city_cars.py uses the lofted praga models within 420 m.
- Scans (ambientCG, CC0) only modulate brightness by about their own contrast; colours stay measured. Paving had to go down to gain .35.
- Sky: Poly Haven kloofendal 48d (CC0), turned to our sun azimuth, sun disc clipped, blended into the haze at the horizon.
- city_check.py: automatic checker, 9 s, no Blender; --fix drops misplaced trees and parked cars. Rerun it after rebuilding trees or traffic.
- Left: 5 % of moving cars are off the asphalt map, 1.6 % overlap another car; bus and tram shapes are simple; facades still look generated up close; tower glass flat (Rondo 1).
