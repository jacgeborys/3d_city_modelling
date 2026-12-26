# W-Z route: Slasko-Dabrowski bridge, tunnel under Castle Square, river bank (26 December 2026)

Scripts: `city_wz_data.py` (py -3.8, QGIS pdal, 9 s, wz.npz) and `city_wz.py` (Blender, in memory, part of `--real2`). Views `bridge`, `tunnel`, `tunnelwest` in city_aerials.py; film path `bridge` in city_film.py (16 s):
`LAST=384 BLOCK=96 bash scripts/city_film.sh bridge_v1 bridge --size 1280 --fog .8 --ao .6 --light morning`

Measured:
- LiDAR 2025: deck at -21.0 local (the generated bridge was 3.8 m too low), pier spacing 79.5 m, pier noses, lamp places, road at the portals -14.6 (Miodowa) and -20.0 (Castle Square), wall lines.
- BDOT10k: axis, tunnel length 195 m, bridge length 515 m. Orthophoto 2025: deck width 21.5 m, pale asphalt, brown river. Obliques 2022: portal arches about 17 m wide, balustrades, opening of the escalator hall.
Inferred: girder depth (4 m) and stiffeners, steel colour, railing pattern, tunnel lining and lights, piers at 292 and 372 m along the bridge and the east approach (no local LiDAR east of x 1693).

Ground: 341 terrain cells of 20 m replaced by 1 m LiDAR ground along the road and the left bank; the old grid was up to 7-9 m off beside the cuttings. Quay steps are averaged along the bank, otherwise the 1 m grid shows as a stair pattern.
Traffic: `city_wz.height()` sets vehicles on the bridge, in the tunnel or on the new ground from their place and heading.
Tunnel lining gets darker inwards on purpose: EEVEE does not block sky light underground.
Also fixed: five plastered buildings by the west portal had glass office walls (`city_colours.PLAIN`); night lamp markers hidden by day; false tree at St Anne's bell tower; river colour.
Renderer: EEVEE (user, 26 Dec: proceed with it).
Left: quay walls are sloped ground, not built walls; bridge side never checked against a side photo; dark blue roof behind Miodowa; east bank still on the 20 m terrain.
