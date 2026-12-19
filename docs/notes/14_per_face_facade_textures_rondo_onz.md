# Per-face facade textures (Rondo ONZ)
Approach: no global camera. `scripts/facades.json` lists faces (view, wall A->B in local m, z0..z1, 4 photo corners TL,TR,BR,BL). `make_facades.py` crops photo regions to `data/work/onz/tex/<id>.jpg` + `facades_resolved.json`; `blender_slices_scene.py` assigns matching slice walls (within 3 m of A-B, facing the same way) a UV from the (t,z)->photo homography (env NOFAC=1 disables).
Done: Q22 west face (v2->v0 of its roof polygon, z68-157) from photo E. Render: renders/F_q22_compare.jpg (grey vs textured).
Local scale in photo E near Q22: ~24.5 px/m northward, ~14.6 px/m eastward-depth, ~19.3 px/m vertical; photo E looks ~east (left=north). Q22 DSM polygon misses the dark-glass fin (LiDAR drop-out on glass).
Open: WFC / Zlota 44 / id14 faces - tower identification in the photo not yet certain (affine overlay in data/work/obl2022/aff_E.jpg).

### WFC (Warszawskie Centrum Finansowe) - confirmed via OSM way 30621656 (Emilii Plater 53)
OSM footprint matches LiDAR block id13 at local (238,49): long slab ~70x30 m, high SW block, curved lower NE roof. Overpass result saved: data/work/onz/osm_wfc.json.
Facade WFC_W (west end, LiDAR roof-level wall (204.2,50.3)->(212.2,24.8), z52-148) textured from photo E; Q22_W corrected to the full chain v3->v0 (25.5 m). Lateral photo scale ~14 px/m (consistent between Q22 and WFC), vertical ~19 px/m. renders/F_wfc_compare.jpg.
Bottom of WFC_W is the foreground-building occlusion line (z~52 is an estimate from the vertical scale).
