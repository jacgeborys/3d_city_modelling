# Oblique (facade) sources found 2026-12-15
- Warsaw official WMS wms.um.warszawa.pl/serwis has RASTER_FOTOPLAN_2018_N/E/S/W ("fotoplan skosny 2018", ground-rectified oblique mosaics, 8 cm). GetMap works (EPSG:2180, SRS in WMS 1.1.1). Test tiles: renders/oblique2018_{N,E,S,W}.jpg, renders/oblique_contact.jpg. Weakness: 2018 = Rondo area still under construction (stale), facades are foreshortened strips, not raw frames; tilt unknown.
- ukosne.um.warszawa.pl viewer (2016, 2019) uses its own tile pyramid (ukosne.pl "kafle" via obfuscated settings.js), not an OGC service; NOT scraped. 2019/newer oblique data to be requested from BGiK (see request_BGiK_oblique_frames_PL.md).
- GUGiK oblique index (skorOrtoUkosne) and 3D mesh index have no coverage at Rondo.
