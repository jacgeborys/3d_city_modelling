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
