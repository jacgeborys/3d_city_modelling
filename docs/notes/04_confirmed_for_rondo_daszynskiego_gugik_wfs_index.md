# Confirmed for Rondo Daszyńskiego (GUGiK WFS indexes, queried 2026-12-15, 700 m box, EPSG:2180 ~635477, 486738)
Open-data base: https://opendata.geoportal.gov.pl (index services listed on geoportal.gov.pl/pl/usluga/uslugi-pobierania-wfs/; pattern https://mapy.geoportal.gov.pl/wss/service/PZGIK/<svc>, WFS 2.0.0 returns GML only).
- LiDAR (point cloud LAZ): 2025 (12 pts/m2, dz 5 cm, ref GK-FOTO.6201.5.2025), 2023 (12 pts/m2), 2022 (15 pts/m2). NMPT 0.5 m grid same years.
- Orthophoto sheets N-34-138-B-d-2-4: 2025 RGB 5 cm (1 GB sheet), 2024 CIR 25 cm, 2023 RGB 5 cm.
- Vertical aerial frames with projection centres (nadir, 5 cm GSD, RGB): 2021-04-28, 2022-05-10 (+CIR), 2023-09-05, 2025-04-27 (only 3 centres in box, likely edge of block). Frame thumbnails/downloads on opendata.geoportal.gov.pl.
- Aerotriangulation zips (EO parameters) available for Warsaw blocks (2019, 2022, 2023 refs; 2025 not seen).
- 3D mesh index (NMT/WFS/ModeleSiatkowe3D) and oblique orthophoto index (ORTO/WFS/skorOrtoUkosne): NO coverage at Rondo.
- LoD2 CityGML: still to confirm Warsaw coverage via BDOT/Geoportal download.
