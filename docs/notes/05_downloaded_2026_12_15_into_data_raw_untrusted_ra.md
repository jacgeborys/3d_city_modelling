# Downloaded (2026-12-15) into data/raw (untrusted raw data; script scripts/download_2025.py, URL index data/index_2025.json)
- lidar_2025/: 4 LAZ tiles (288 MB), ~10 M points per tile (~30 pts/m2 incl. all returns), classes 0-12. Flight date in GpsTime: see below.
- ortho_2025/: 2 GeoTIFF sheets N-34-138-B-d-2-2 and -2-4, 5 cm RGB, EPSG:2180 (PL-1992), ~44k x 47k px each, ~2.1 GB total.
- aerotriangulation_2025/: 2 zips (block 1310, PL-1992 and PL-2000s7): camera, control, model, photo, CSF project (not yet extracted). The AT block is the 2025-04-27 flight; only 3 frame centres fall in the box.
- Not downloaded: NMPT (derivable from LiDAR), full-res frames (only thumbnails indexed), LoD2 files (2017 coverage layer WMS covers the box, but no file link found yet; use Geoportal "Pobierz dane" > Modele 3D budynków, or LoD1 2024 as fallback).
