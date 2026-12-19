# Historical status (2026-12-15, end of look pass 3)
- Area: Praga Północ box `zol`. Look pass 3 done: modelled facades instead of photo stickers (occlusion-checked dominant colours, windows, LiDAR balconies), pitched roofs from LiDAR, cars from the 2025 ortho (YOLOv8-OBB). 1920x1080 still at 64 samples: ~80 s.
- Outputs live in `output/` (renders/, diagnostics/, logs/). The old `renders/` folder was deleted with user OK on 2026-12-15; `output/renders/2026-12-15_before_J_steep.png` is the "before" reference.
- Current command: `POLISH=1 REG=1 PROC=1 [FAST=1] [RES=1920,1080] blender -b -P scripts/blender_slices_scene.py -- <ABS out.png> zol`
- Data chain (rerun in this order after changing footprints): `regularise_slices.py zol` -> `make_roofs.py zol` -> `facade_shear.py zol slices_reg` -> `facade_model.py zol slices_reg` (~5 min) -> render. Cars: `detect_cars_ortho.py zol` (run from data/work/zol, needs ultralytics + yolov8s-obb.pt).
- Next (not started): recessed loggias, grass/ground detail, remaining ukosne tiles (needs user OK), Eevee vs Cycles timing, then the camera path (only with user OK).
