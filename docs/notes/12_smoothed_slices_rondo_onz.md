# Smoothed slices (Rondo ONZ)
`make_slices.py` now blurs each slice mask (SIG=2.5 px), simplifies at 0.9 m and reuses the previous slice's outline unless the wall moved >~0.6 m (TOL), so flat walls stay flat while setbacks/roof levels/diagonal walls remain as steps. Render: `renders/E_onz_slices_smooth.png`. Previous version kept as `data/work/onz/slices_raw.json`.
Oblique-photo camera fitting (E view) not solved yet: hand GCPs ambiguous, photo-vs-LiDAR NCC search failed (score ~0); options pending with user (manual GCPs / BGiK request / skip facades).
