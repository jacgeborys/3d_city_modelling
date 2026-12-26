# Castle, Castle Square and city overview (26 December 2026)

Result: output/renders/Warsaw_{overview,tower,castle,anna}.png. Overview: `bash scripts/city_aerials.sh TAG overview --size 2560 --fog .8 --ao .6 --real2 --light morning` (sun 27 degrees high from the south-east; the sky photo keeps its own sun height).

- Castle (city_oldtown.castle): weathered plaster, tile rows and seamed copper instead of flat colours; the cream "blank windows" were lit-room panels for night views and now use the glass material; courtyard paving stripes from the obliques.
- Main tower rebuilt after user feedback (city_oldtown.clock_tower): gate stage, shaft, gallery with railing, clock stage, copper skirt, eight-sided bell with four dormers, turned spire. Heights from LiDAR (gallery 13.7, skirt 23, tip about 47.9 local) and silhouettes in four obliques. Coat of arms and mouldings simplified, clock time invented.
- Removing old tower faces: test every corner, not only the centre. The long west wall is centred on the tower and vanished at first.
- Castle Square and Krakowskie Przedmiescie: 13 more house fronts in city_market.py (recipes by name, `SQUARE` in city_market_data.py). Large footprints are split into the houses seen in the photos. Window rows on side streets are assumed.
- Left: cream house at the Swietojanska corner, houses along Podwale and Piwna, the castle's river terrace and garden; roofs south of number 84057 on Krakowskie Przedmiescie are blurry.
