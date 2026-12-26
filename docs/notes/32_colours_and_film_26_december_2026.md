# Natural building colours and a first film of the detailed city (26 December 2026)

Colours (`city_colours.py`, in memory, part of `--real2`):
- Old Town: wall tone of 300 buildings measured on the 2022 obliques (`city_wall_colours.py`, 6 s, painter's algorithm so only visible walls count). One flat tone per building, no photo on the walls.
- Elsewhere: 12 % lighter, greens turned to cream, salmon to ochre, saturation limited. Reason: in three blocks of the centre photo walls had a median brightness of .75, the model .62. This is a calibration, not a measurement of each building.
- Bug fixed: Old Town roof tints were converted to linear twice, which made the tiles dark maroon (`city_special.roofs`).
- Do not measure the whole centre from the zoom 21 tiles: about 150,000 small files on the hard disk, over 14 minutes without finishing. City_data.py already has measured tones there.

Film (`city_film.py`, `city_film.sh`):
- `py -3.8 -W ignore scripts/city_traffic.py 16 sim traffic_film.npz` once (28 s), then
  `BLOCK=96 bash scripts/city_film.sh castle_v1 castle --size 1280 --fog .8 --ao .6 --light morning` -> output/film/castle_v1.mp4 (12 s, 24 fps, about 5 s a frame, restartable).
- Path: from the river bank to the Royal Castle, skyline behind. Level of detail and culling use seven points of the path together, so nothing changes shape during the shot.
- `--at 1,120,288` renders chosen frames only. Test of two neighbouring frames after motion compensation: 0.9 % of pixels differ by more than 25 of 255.
- Traffic, lights and routes are simulated. Trees do not move. Water edge is coarse near the bank, so the path starts past it.
