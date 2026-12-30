# Missing podiums and four facades (30 December 2026)

`city_podium_check.py` compares the 2025 laser surface with the model round 223 tall buildings (refresh `shape.npz` first: `city_aerials.py --shapecheck --real2 --shots defilad` on `output/t_city.blend`).

Real gaps, now built by `city_podiums_data.py` (py -3.8) -> `city_podiums.py`:
- WFC: the tower floated over an empty square; stone and turquoise podium of 29.5 m added, 182 stray faces removed.
- LIM: podium with levels 17 and 22.5 m and a courtyard (was too small and too low). Spektrum: south wing with a green roof, 21.4 m. Cosmopolitan: 16.3 m. Zlota 44: terrace podium, 26.8 and 31 m. Grzybowska 3: garden wing.
- Studio A and B, Krochmalna 44, International Business Center: whole buildings by measured levels, facades inferred (built after the photos, or no obliques there).

Facades: Swietej Barbary 10 (bronze window walls, blind metal ends), InterContinental and Skylight (darker, larger windows), Zlota 44 (front: one pale band per storey, stepped by half a metre, as in the 7 cm obliques).
Most other lines of the check are strips of 1-2 cells along walls. Not checked one by one: buildings outside the centre (Babka Tower, Pokorna 2, Slominskiego 19, Zebra Tower, Inflancka).
`city_podiums_again.py`: rebuilds part of it on a prepared city when a glass tint changed.
