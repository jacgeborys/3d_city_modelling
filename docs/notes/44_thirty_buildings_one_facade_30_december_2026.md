# Thirty-two buildings from one general facade (30 December 2026)

Done from the list in note 43: all 21 judged buildings, the six suggested landmarks (Hala Mirowska, Filharmonia, Hotel Polonia, Hotel Warszawa, Sejm, University Library) and four found on the way (Hala Gwardii, Walicow 11, Generation Park X, Zelazna 54) and Moniuszki 1A (user: the tower stands turned about 45 degrees; LiDAR gives 41 against its base; OSM only has the union outline).

- `city_towers8_data.py` (27 s): OSM outline -> nested roof levels from the 0.5 m LiDAR, roof equipment as measured boxes, pitched roofs, curved skins (Zlote Tarasy glass, Library garden). `TOPS` picks the levels by hand where the automatic choice splits too finely. Output `data/work/city/towers8.json`.
- `city_towers8.py`: one `face()` for every wall: glass set back behind piers and bands. `STYLE` holds colours, storey, bay, window size, fins, balconies, cornices read from the obliques by eye; `PICK` gives another style to single sides or levels.
- `city_towers8_try.py`: the buildings alone in an empty scene, two sides each, about 1 s a building. Use it before any city render.
- To add a building: a point in `SITES`, a line in `STYLE` (and `DECK`), run the data step, look with the try script.
- Saving a changed city: `--try city_towers8 --prepare FILE` on output/t_city.blend takes a minute; adding and rendering in one session runs out of memory.
- `city_towers5.clear_all()` now also removes the scattered roof boxes (points of "Real | roof plant") on rebuilt sites.

Inferred: window counts, ornament, ground floors; Sejm and Library facades (no obliques there), Zelazna 54 (built after 2022, an empty plot in the obliques), the Library roof colours come from the 2025 orthophoto; plain red panel in place of the advertisement on Jana Pawla II 18.
Known: crumpled LiDAR roofs on the ordinary tenements (worst round Hotel Polonia); ground at the Sejm still the blurred photo; buildings without obliques in note 43 not done.

Mennica Legacy Tower: own module `city_mennica.py` (pale storey lines and fins, slot, lobby on columns, stepped terraces, signs); the leftovers of the first automatic model at its foot are cleared.
