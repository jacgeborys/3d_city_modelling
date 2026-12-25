# National Stadium and Old Town (25 December 2026)

Result: output/renders/Warsaw_{stadium,castle,market,river}.png. Render as in note 28 (`--real2`). city_aerials.sh skips a view whose PNG already exists: delete the old PNG first.

- Obliques: `oblique_area.py fetch stadium|oldtown` (zoom 20, 9 cm; 29 + 41 MB, 124 + 154 s, nothing missing). Source: Warsaw 2022 oblique photos (MGGP Aero); the city asks to be notified about reuse. Used as reference only, never pasted on walls.
- Stadium: city_stadium.py. Bowl, red and silver mesh, 60 bays, masts, needle, roof and promenade; heights from the GUGiK surface model.
- Old Town: city_oldtown.py. St John's Cathedral, Jesuit church, St Martin's, Sigismund's Column, parasols on the market, white castle fronts. Plans from BDOT, heights and colours read from the obliques (about 1 m). Ornament simplified; hidden sides inferred.
- `clear()` must run before city_special.apply(): buildings hidden there get no LiDAR roof. Otherwise old roof pieces cut through the new churches.
- Roofs: city_oldtown_roofs.py (6 s) -> lidar_roofs_v2.npz. 196 roofs refitted, 185 on clean planes (looser plane limits); dormers and chimneys are boxes at the measured place and height. One tile or metal colour per roof from the 2025 orthophoto. city_special.roofs uses v2 when it exists; rerun after city_lidar_roofs.py.
- Cars: none on Castle Square and the market, about a quarter kept in the walled town (assumption).
- Left: ordinary Old Town facades keep generated windows and colours; some dormers read as plain boxes; the mermaid fountain is missing; St Anne's is still a generic block.
- Memory: views from above 350 m drop sills and trims thinner than a pixel (city_cull.HIGH); the river view needed this to stay above the 1.5 GB guard (lowest 1.5 GB free).
