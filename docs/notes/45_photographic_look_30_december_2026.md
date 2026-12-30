# Photographic look for the main aerials (30 December 2026)

Compared on the `defilad` view: old look, deeper occlusion, lower sun, camera finish.

- Occlusion: strength .6 to .9, radius 30 m (`--ao .9 --aodist 30`). Helps courtyards and wall feet, small effect alone.
- Sun: `--sun auto` = 33 degrees high, warmer and stronger, about 60 degrees off the camera axis. Biggest gain. A low sun from the wrong side (29, 235) made the picture flat and grey.
- Finish: `city_finish.py` = about 2/3 pixel lens softness, faint glow, slightly weaker colours, corner fall-off, fine grain.
- The sun differs per picture, so the pictures do not show one moment of one day.
- Building edges are not rounded in the geometry: at this distance a real bevel is below one pixel.

Run: `bash scripts/city_main_aerials.sh [views]` (default defilad palace centre overview castle powisle; about 5 min for six). Other views still have the old look.
