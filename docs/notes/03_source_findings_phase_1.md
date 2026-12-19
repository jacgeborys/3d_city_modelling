# Source findings (Phase 1)
- GUGiK ortho WMS (StandardResolution / HighResolution): open, "no access restrictions", Geoportal terms. HighRes = 10 cm or better, newest-best per sheet (per-sheet year not in capabilities; sheet index needs correct WFS URL, guessed ones returned 401).
- GUGiK LoD2 buildings: CityGML 2.0, state 2017 (CAPAP, 10 voivodeships, flat roofs per attribute notes); LoD1 layers 2019/2021/2022/2024 (prisms, roof height = LiDAR median). Download via Geoportal "Pobierz dane" > Topografia > Modele 3D budynków.
- GUGiK LiDAR: whole country, 4-20 pts/m2 (cities highest); WFS index by year 2018-2025 (EVRF2007) and 2010-2019 (KRON86). Warsaw year/density still to confirm from the sheet index.
- GUGiK 3D mesh ("Modele siatkowe") exists as a download category; Warsaw appears in a GUGiK 2026-27 production plan (year unconfirmed). Check availability for Warsaw in Geoportal.
- GUGiK oblique photos: sold on application, not free.
- Warsaw WMS (wms.um.warszawa.pl/serwis): Fees "None", AccessConstraints "None whatsoever" in capabilities; rasters FOTOPLAN 2011-2021 (+2018 N/E/S/W oblique-direction layers), ORTOFOTO 2005-2013. Reuse page (mapa.um.warszawa.pl/en/warunki.html) is JS-rendered; contact BGiK to confirm terms (reported duty to notify the Office about processing). No 3D building layer found in WFS (only 2D GEODEZJA_BUDYNKI).
- ukosne.um.warszawa.pl viewer: shows years 2016 (left), 2019 (centre/right). Viewer only; no download.
- Warsaw map portal is replaced by a new version on 2026-09-02 (already past); URLs may have changed.
