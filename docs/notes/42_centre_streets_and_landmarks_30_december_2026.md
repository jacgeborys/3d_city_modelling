# Streets of the whole centre and nine landmarks (30 December 2026)

## Streets, 3 x 3 km
- `city_survey_fetch.py`: survey map (BDOT500 WMS) and 5 cm orthophoto for 36 blocks of 500 m, x -1200..1800, y -1300..1700. About 1.1 GB in `data/work/city/survey`, 26 minutes.
- `city_street_data.py blocks K N [names]`: every N-th block from K, one JSON a block in `data/work/city/streets`; finished blocks are skipped. 60-120 s a block; three at a time took 25 minutes.
- `HAND` lists areas that keep their own model (both roundabouts, Plac Bankowy, Plac Centralny, W-Z route and old town). Block `b_1300_1200` is almost all hand-made and is not built.
- `city_street.py build_all()`: heights of all places are read before any old ground is removed, then the old ground, kerbs and marks go in one pass. Blocks have surfaces, paint, lamps, signals, stops, shelters; no people, benches or bollards. `dress_all()` drops trees standing on roads and seats vehicles, per camera.
- `city_aerials.py --prepare` takes about 10 minutes now. `city_aerials_all.sh` renders all views again and can be restarted.

## Landmarks
| Module | What | Measured from |
|---|---|---|
| `city_towers5.py` | Mennica slanted crown, 16 equal Za Zelazna Brama slabs, Patelnia pavilion | LiDAR, OSM, obliques |
| `city_karowa.py` | Wiadukt Markiewicza on Karowa street, Karowa 31 and 31A | OSM edges, LiDAR, obliques |
| `city_towers6.py` | Hotel Bristol, Presidential Palace, Warsaw Towers, Centrum Krolewska, Domy Centrum | OSM, LiDAR, obliques |
| `city_towers7.py` | Warszawa Centralna (folded roof over a recessed hall), Varso I and II (replaces the old "Twin slabs") | OSM, LiDAR, obliques |
| `city_shape.py` | east end of the Swietokrzyski bridge comes down to the street at Zamoscie | LiDAR surface |

Wiadukt Markiewicza is the Karowa spiral, not the Pancera viaduct (earlier notes mixed them up).
Inferred: ornament and window counts of the Bristol, figures on the viaduct piers, plain colour panels in place of advertisements, some roof plant.

## Known remaining
- Cobbled streets (Karowa) are drawn as paving, because the survey map classes setts as paved.
- The car park beside Varso is drawn as paving.
- Crumpled LiDAR roofs on ordinary buildings, best seen from below 100 m.
- Not modelled by hand yet: Hala Mirowska, Zacheta, Filharmonia, Hotel Polonia, Hotel Warszawa (ours is 29 m, the real one 66 m), Sejm, University Library.

## Glass
`city_scans.skyglass()`: tints were read from aerial photos, where glass mirrors dark streets, so towers looked black from the pavement. The tint now turns paler as the mirrored ray rises above the horizon. Strength comes from street photos: median brightness of the glass divided by that of the sky beside it (rough, the mirrored part of the sky is another one). Mennica and Rondo 1 get a pale tint, all other glass a darker one. The photos were only measured, they are not in the project:

| Photo (Wikimedia Commons) | Author, licence | Glass / sky |
|---|---|---|
| [Warszawa - Wieża mBank - 22.09.2026 15-25-03.jpg](https://commons.wikimedia.org/wiki/File:Warszawa_-_Wie%C5%BCa_mBank_-_22.09.2026_15-25-03.jpg) | Zwiadowca21, CC BY 4.0 | 1.07 |
| [Biurowiec Rondo 1 w Warszawie 2022a.jpg](https://commons.wikimedia.org/wiki/File:Biurowiec_Rondo_1_w_Warszawie_2022a.jpg) | Adrian Grycuk, CC BY-SA 3.0 pl | .79 |
| [Skysawa, Warsaw, March 2025.jpg](https://commons.wikimedia.org/wiki/File:Skysawa,_Warsaw,_March_2025.jpg) | Wistula, CC BY-SA 4.0 | .44 |
| [Ulica twarda skysawa.jpg](https://commons.wikimedia.org/wiki/File:Ulica_twarda_skysawa.jpg) | Panek, CC BY-SA 4.0 | .20, overcast |
| [PZU Park Rondo Daszynskiego 4.jpg](https://commons.wikimedia.org/wiki/File:PZU_Park_Rondo_Daszynskiego_4.jpg) | Biniek981, CC BY-SA 4.0 | .21 |
| [PZU Park Rondo Daszynskiego 4 (cropped).jpg](https://commons.wikimedia.org/wiki/File:PZU_Park_Rondo_Daszynskiego_4_(cropped).jpg) | Biniek981, CC BY-SA 4.0 | .26 |
| [2025 Warszawa Varso Tower, 1.jpg](https://commons.wikimedia.org/wiki/File:2025_Warszawa_Varso_Tower,_1.jpg) | Cybularny, CC0 | .33 |
