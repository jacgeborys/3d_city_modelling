# PZU Tower (al. Jana Pawła II 24 / Grzybowska) · 19 December 2026

Identity: BDOT10k building 99279 (28 floors, offices), local centre about (-34.8, 381.2), 90 m north of Q22 across Grzybowska.
Completed 2000; PZU has announced demolition and a taller replacement, so this is the 2025 state.

## Pipeline
1. `scripts/onz_pzu_fit.py` (QGIS Python) crops LAZ sheet N-34-138-B-d-2-2-4-2 to `output/diagnostics/PZU_2025_all.csv` (PDAL, once),
   reads the BDOT 99279 footprint and writes `output/diagnostics/PZU_fit.json`.
2. `scripts/onz_pzu.py` builds the tower in Blender. `onz_context_render.py` calls it when a manifest has a `pzu` key
   (it can sit next to `twarda4`). The existing `twarda4` and `landmark_study` branches are unchanged.
3. Manifest `output/diagnostics/Warsaw_PZU_v5_manifest.json`: base Warsaw_Central_v2.blend + Twarda 4 + PZU.
   `pzu.override.glass = 1.5` is a photo-review refinement (the LiDAR low-return band is 1.26 m).

## Measured (LiDAR class 6, local metres; frame = PCA of the shaft walls)
- Drum: circle r = 19.40 m, median residual 3 cm, constant from 15 to 85 m.
- Slab: west and south planes, residuals 3 cm. The west face is 4.9° off square to the south face (real, the same at all heights).
- Floor pitch 3.299 m, spandrel phase 1.62 m. Podium 11.56 m (parapet 12.24), slab roof 87.34, drum roof 89.97,
  penthouse box top 96.4, skylight slope 0.60, fin and boom crown about 103.5 (survey peak 104.1).

## Inferred (from 2022 z21 obliques, E/W/S views)
- East faces are barely sampled. The east wing (u 9.4–20.5, v −13…−2.5) and the slab east face come from the roof outline.
- Bay width 1.61 m and glass height 1.5 m are measured on the photos. Interiors, blinds, mullion profiles, the V-braced top loggia,
  louvred spine, dry coolers, generator, skylight framing, fins and the lattice boom are modelled from the photos, not measured.
- Context faces replaced inside the footprint: 39 BDOT block faces and 892 relief faces.

## Review renders
`output/renders/PZU_v1…v5_*` previews (contact sheets compared with the z21 photos), `output/renders/Warsaw_PZU_*` finals.
Views: pzu_e / pzu_w / pzu_s are near-parallel 45° obliques that match the E/W/S photo directions; pzu_hero, pzu_crown, pzu_detail.

## Open ideas
- Drum notch near the west junction at about one-quarter height, and the column bay under the drum at the podium, are not modelled yet.
- Per-window colours could be sampled from the photos once a camera model for the z21 views exists.
