# Bridges on their streets, facades batch 1, Mennica (29 December 2026)

## Bridges
Why they looked wrong: (1) BDOT10k gives every line of a dual carriageway the width of the whole bridge: 26 pairs of decks overlapped; (2) one line of a pair can run beside its deck, then the level came from the ground; (3) the ground map leaves out streets marked "ponad powierzchnia gruntu" and the decks drew their own lanes, so nothing tied both together; (4) the 4 m terrain grid dips at the abutments, so deck ends hung over the street.
Now (`city_bridges_data.py`, 17 s, reads the tree project's 0.5 m heights):
- left and right edge measured every 6 m; twin decks share the space between their lines, no parapet there;
- free ends run 7 m into the bank, the last 18 m straight to ground level;
- BDOT streets, trams and rail lines above ground are laid over the decks (`bridge_roads.json`), continuing the street lines on the ground; footways only where the deck is at least 2 m wider than its street;
- 54 bridges of 9-25 m added. Built: 302 decks. Free ends more than 1.8 m over the ground: 129 before, about 58 after (mostly outside the centre, not checked one by one).
Inferred: lane count from the width, piers, footway width. Plac Na Rozdrozu stays hand made.

## Facades, batch 1
60 largest tall buildings under the 4.6 cm photos: 287 walls, 20 Haiku readers, 1-3 min each, about 1.6 M tokens. Sides marked "low" are not used.
- 54 of 60 used. Kept the old facade: 77413, 88545, 88505, 88175, 106684 (no side read with confidence), 52955 (one side only, a brick wall that is not there).
- 72211 (98 m, dark ribs) measured and read by hand; it was missing from the pick list.
- Reader 2 reported 15 pictures but left out 117513_5 and half of 122721_2; the main session filled them in. Check answers for completeness before merging, do not trust the report line.
- Not compared with the photos one by one. 5 buildings rest on a single side. Stage house of Teatr Wielki (135683) shows windows where the photo has plain panels.
- With the pilot 67 buildings. Walls of opened courtyards (`Fix | walls`) now follow the measured facade. Posts and ledges are one piece per axis and floor (lighter).
- "green" glass maps to petrol: readers call dark glass green-grey.

## Mennica Legacy Tower
Correction (note 38): this section is about Generation Park Y, which was called Mennica by mistake.
Floor-high dark glass, thin line per floor, slim pier every six panes (2022 obliques). The old version with a thick pale frame was stored in the .blend; `city_towers3.py` removes it and builds the new one.
