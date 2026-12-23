# Whole-city pilot (22 December 2026)

Idea (from bikenyc.netlify.app): do not measure facades, generate believable ones from public records, and spend the effort on light and atmosphere.

## Sources
- BDOT10k (local): footprints, use, storeys, roads, water, bridges.
- GUGiK LoD1 2024, 58 MB: https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD1/2024/14/1465.zip -> data/raw/lod1_2024 (extracted in x/). The older link on integracja.gugik.gov.pl is the 2019 edition (kept in data/raw/lod1_2019, unused).
- Heights: 2025 DSM 3,414 buildings (1,060 stepped into plateaus), LoD1 about 54,400, storeys x 3.1 m about 8,500.
- Orthophoto: GUGiK WMS, 2 m for 16 x 16 km and 0.5 m for the central 6 x 6 km.
- GUGiK tree models for Warsaw are 8.57 GB, so not downloaded. Trees come from green ortho pixels, checked against the DSM where available.

## Real / inferred
- Real: footprints, heights, setbacks in the DSM area, roof colours, streets, water, wall tone for buildings measured in facade_auto_city4.
- Inferred: facade type and window grid, gable roofs, lit windows, lamps every 32 m, cars, river level, bridge decks and pylons, stadium, Varso and Spire masts (approximate).
- Reused landmarks from v4: Palace, PZU, Q22, Cosmopolitan, WFC, Spektrum, SKYSAWA. Rondo 1 is the generic version so far.

## Known weak points
- Lit office towers look like a chequerboard; tower tints are random. Close trees are egg-shaped.
- Some reused landmarks have no lit windows. Bridges get no lamp glow. A thin line shows at the far horizon.
- Old Town roofs are too orange. Ortho shadows are baked into the ground.
- Terrain is interpolated from building bases (20 m grid): the escarpment is soft.

## Next
1. User picks the look and views. 2. Fix the points above, add Zlota 44, Rondo 1 and Spire. 3. Short low-resolution camera test after approval.

## v2: shapes and window formulas (same day)
User feedback on v1: tall buildings unconvincing, city boxy from above. Asked for rough window formulas and roof shapes.
- **Tower recipe** = pattern + frame and glass colour + bay + storey + window share + corner + crown. 44 towers read by eye from S/E obliques (scripts/city_towers.json); other offices get one of four families.
- **3D members** (`cs.relief`): solid share of the recipe becomes real piers, mullions and spandrels in front of a glass wall. Used for recipe towers and tall offices within about 4 km.
- **Window rhythm** (`cs.rhythm`): bay, storey, window size from the measured class grids; unmeasured buildings borrow from the six nearest of the same type.
- **Roofs**: sloping if the 2025 DSM says so; elsewhere by use and tile colour. Footprint split into rectangles, one gable or hip roof each. Chimneys inferred.
- **Flat roofs**: parapet ring, lift houses, plant. Recessed top storey on some newer flats. Balconies as boxes within 3 km.
- Limits: towers keep prism shapes (Zlota 44's sail curve, Spire's waist and slanted tops are missing). Recipes read by eye, often from shaded photos.
- Detailed trees must stay instances (`scatter`): as plain mesh they were ~76 M triangles, used all RAM and quadrupled render time. v2 stills take 9-18 s at 1080p, 48 samples.

## v3: real tower shapes (same day)
- 17 fitted towers (21 footprints): Zlota 44, Warsaw Spire, Varso, Warsaw Unit, Skyliner, The Bridge, Warsaw Trade Tower, 136468, 53423, Mennica pair, 107306/7, 120813, 28258, 122547, 40206, Towarowa pair. IDs in `GROUPS`.
- Method: outline radius per 2 degrees and 4 m level from wall returns, DSM where glass gave none; corners from line fits; uprights straightened, `CURVED` towers follow a polynomial. Rim plane and roof grid from the DSM. The recipe facade is then wrapped on it.
- Colour caution (user): mirror glass in the obliques shows reflected ground. Marriott corrected to green; Towarowa and other brown or dark glass towers unverified.
- Weak: roof grids look lumpy close up, Spire's waist is very mild, Zlota 44's sail only partly there, dusk offices still blocky.

## v4: hand-composed landmarks, relief on ordinary blocks (same day)
- `city_landmarks.py`: Varso, Warsaw Unit, Zlota 44, InterContinental, Marriott, Chalubinskiego 8, Atlas Tower, Skyliner, Skylight, Warsaw Spire. Kit: wall line or two corner curves -> rooms, slabs, blinds, separate lites, mullions, ledges; 32k-88k faces each. IDs in `LANDMARKS` (city_data.py and city_build.py); Marriott has two footprints (155928, 64451).
- Measured: outlines, setbacks, crowns, Spire waist, InterContinental cut-out (24-66 m, north-east corner), Zlota 44 (south wall two planes creased at 88 m, tapering south-east facet, sail as a separate curved sheet with a slanted top). Inferred: bays, rooms, blinds, lights, sign sizes.
- Fillers: blocks over 9 m within 2.3 km get piers and floor bands as geometry (`RELIEF`), blind party walls excluded. Blue-shifted measured plaster is pulled back to warm grey.
- Memory: the build needs ~2 GB, video memory spills to RAM and grows per shot, so one process per shot (2.1-4.4 GB stayed free). Matters for the later animation.
- Weak: blocks now rather uniform grey, thin horizon line, Marriott podium and some generic offices still too bright at dusk.

## v5: second batch, Royal Castle, memory (same day)
- `city_landmarks_b.py`, lighter kit (`lite`: no slabs or lamps behind glass), 10k-69k faces each. Measured outlines and heights for all nine. Facades from the 2022 obliques, except The Bridge and Towarowa Towers (building sites then: invented) and Warsaw Trade Tower (obliques cover it only partly).
- Royal Castle: plan, ridges, dormers, chimneys traced from the 5 cm orthophoto, heights and helmet profile from the DSM. Window rows, mouldings, clock faces, gate and river front composed freely. Waiting for obliques.
- Memory: far trees were ~40 % of all geometry, now instanced. Free RAM while rendering 2.1 -> 4.6 GB.
- Fixed: horizon line (sky pixels touching the far ground edge missed the haze), blue-grey blocks now take their hue from the palette of their type.

## Flyover v1 (user approved a flyover test, traffic and quiet weather effects, 22 Dec 2026)
- 20 s, 24 fps, 1280x720, about 2.3 km from the Vistula past the Royal Castle to the Palace of Culture, late afternoon to dusk.
- Traffic: 15k moving vehicles in 6.6 x 6.6 km, following distance, red lights, turns. One-way carriageways inferred from parallel twins. Volumes, signal timing and routes are invented; roads are measured.
- Weather: height-dependent haze that warms towards the sun, slow cloud shade, two cloud layers, gusts on the river, worn asphalt that catches light, windows switching on one by one, slight camera sway, motion blur, light grain.
- Speed: samples dominate (0.5 s each). 16 samples match 32 (mean difference 0.3 of 255). Plain far vehicles and no far parked cars: 20 -> 7 s a frame.
- Horizon line: a band around the far ground edge takes the sky just above it.
- Palace relit (user: too uniform, stands out). The old glow repeated every 45 m of height and covered the windows too. Now rays find the ledge under each face, lamps stand there, recesses stay dark, flat roofs are unlit, offices are lit at random, stone has soot and streaks. flyover_v1 was stopped at frame 40, flyover_v2 replaces it.

## Realism pass v1, tuned against real photos
- Ten Commons photos in data/raw/ref_photos (credits.json, not committed). Cameras solved for two: Plac Defilad (median error about 12 px of 3840, reliable) and Plac Narutowicza (towers fit, but position weakly held: the foreground is shifted).
- Tone curve AgX -> Khronos PBR Neutral, less daytime haze, contact shade, off-white plaster with streaks, 61k rooftop units on 10k flat roofs (invented), leaf-tuft trees in several greens, darker glass, ochre Palace, lattice spire on a dark bulb.

## Vector ground (23 December 2026)
- city_ground.py draws BDOT10k roads, paths, squares and greenery plus OSM paths and lawns at 4x, then stores signed distance to the edge (16 steps a metre) in RGBA: asphalt, paving, soft paths, lawns. The shader cuts the edge, so it stays sharp up close with a 0.75 m map (6 km core; 1.75 m for 14 km).
- Real: axes, widths, materials, lawns, 3,503 crossings, tram and rail tracks. Inferred: paving between pavement and wall, kerbs, lane count and dashes, 6 m panels on large squares, surface colours.
- Yards and anything unmapped still show the aerial photo, softened.
- 35.5k of 444k trees removed: on roads, inside buildings, on park paths.
- Fixed: roof units floated beside concave roofs (inside test used "any crossing" instead of odd count): 61k -> 35k units.
- Left: bridges and viaducts keep the old deck material; old static cars are still in the .blend and are removed only by city_aerials.py; dense parks look like uniform carpets of small trees.

## LiDAR roofs and three corrected buildings (23 December 2026)
- city_lidar_roofs.py: 4,885 roofs of 3,986 buildings in the area of dsm_050.npy. 3,442 are split into planes with vertical steps, the other 1,443 (planes explain under 60 %) are triangulated surfaces. The old roof, gables and chimneys are sunk below the ground at load time. 32 roofs skipped: their building was already replaced by a landmark.
- Colour: 2025 orthophoto, 0.2 m in the central 2.1 x 2 km, 0.4 m in the rest. The photo carries its own shadows. At 0.4 m close views looked smeared: that was the photo resolution, not a texture fault.
- Holy Trinity church: radii and heights from LiDAR; windows, porches and lantern from 2022 obliques.
- MSN: outline and height from LiDAR; walls and the few windows from three 2024-2026 photos, positions within about 2 m. The north-west block is a plain box.
- SKYSAWA: its panes shared a blue metallic mirror material with Spektrum and WFC. Now its own near-black glass.
- Horizon line in aerials: came from the far edge of "City | beyond"; city_aerials.py removes that object.
- Fog and occlusion (aerials_v4_fog): haze x1.5 with a paler grey, EEVEE occlusion pass (12 m, strength .75) multiplied in before the haze. Occlusion costs no extra memory.
- Memory: private peak was 11.6 GB; what spills from the 6 GB graphics card lands in RAM. city_cull.py keeps the camera's view plus 300 m; on defilad 0.05 % of pixels changed noticeably. Never start two batches at once (city_aerials.sh refuses).
