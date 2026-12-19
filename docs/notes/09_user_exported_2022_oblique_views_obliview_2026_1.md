# User-exported 2022 oblique views (Obliview) - 2026-12-15
- data/raw/export_obique_2022/: 5 PDFs from the Warszawa Ukosna viewer (jsPDF, no georeference). Each = one JPEG 14043x9933 px (+ 257x44 "MGGP AERO" credit logo). Extracted losslessly to data/work/obl2022/v{0..4}_0.jpeg; contact.jpg = overview.
- They are true perspective oblique photos (2022), NOT rectified mosaics: facades visible with windows. Native detail is soft (viewer upsampling; ~15 px per floor on a tower crop). PDF placement is 2:1 while the image is 1.41:1: check for stretching when fitting a camera.
- No camera parameters: need pose recovery (PnP) from control points (LiDAR roof corners <-> pixels) per view, then project onto walls.
- Rondo ONZ (Nominatim): 52.23307 N, 20.99810 E. Needs new 2025 LiDAR tiles + ortho for that box (not downloaded yet).
- Plan: stacked-slice LiDAR shapes (footprint per ~2.5 m height slice) so towers like Warsaw Spire keep their full 3D profile, instead of one extruded prism per building.
