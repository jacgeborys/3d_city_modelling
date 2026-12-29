# How to describe a facade picture

Each picture `ID.jpg` is one straightened wall of a building in Warsaw, seen from the air. The numbers on the left are metres above the ground. Red boxes with yellow numbers are zones found by a program.
Purple = hidden behind another building or tree. Light grey = outside the wall. The program is often fooled by reflections in glass, by shadows, and by things that are not the wall. Your job is to say what each zone really is.

Look at the picture first, then fill in one entry per picture:

```json
{"ID": {
  "wall_visible": true,
  "groups": {
    "A": {"pattern": "bands", "wall": "white metal", "wall_rgb": [215, 215, 210], "glass": "dark blue", "balconies": false, "note": ""}
  },
  "zones": {"1": "A", "2": "A", "3": "roof", "4": "hidden"},
  "missed": [{"zone": 1, "cut": "height", "at_m": 45, "above": "A", "below": "B"}],
  "sure": "high"
}}
```

- `wall_visible`: false if the picture mostly shows ground, streets, roofs or a different building instead of one facade.
- `groups`: one letter per REAL facade pattern. Reflections, shadows and brightness differences do NOT make a new pattern: give those zones the same letter. Use as few letters as are true.
- `pattern`: exactly one of
  - `curtain`  smooth glass skin, thin lines only
  - `bands`    long horizontal strips of glass between solid strips
  - `ribs`     strong vertical fins or piers, glass between them
  - `grid`     solid frame, window in every cell, frame clearly wider than thin lines
  - `punched`  mostly solid wall with separate windows
  - `balconies` rows of balconies or loggias
  - `louvre`   grilles or slats, no windows (plant floors)
  - `blank`    plain wall, no windows
- `wall`: colour and material of the solid parts (e.g. "brown granite", "white plaster", "grey metal"). `wall_rgb`: your estimate of it in daylight, 0-255, even if the wall is in shade.
- `glass`: colour of the glass, or "none".
- `zones`: every yellow number gets a letter, or `roof`, `ground`, `other building`, `hidden`.
- `missed`: only if two clearly different patterns share one zone. `cut` is "height" (at_m on the left scale) or "side" (at_m = fraction 0-1 from the left of the whole picture; use "left"/"right" instead of "above"/"below"). Usually an empty list.
- `sure`: "high", "medium" or "low". Say "low" rather than guess.

Answer only from the picture. Do not use the internet and do not guess the building's name.
