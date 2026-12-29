# Warsaw flight project

## Context and resume
- "Compact" means summarizing earlier chat to free active context. A checkpoint saves progress on disk and frees no context. Never guess remaining tokens or recommend timing without a visible usage signal.
- If the user will compact, record the scene, limits, decisions and next action in README.md lines 5–11, then stop. Never trigger compaction or routinely prompt for it.
- After compaction use the handoff. Read README.md lines 5–11 only for missing context. Skip histories and transcripts.
- Answer advice first. Clarify ambiguous continuations before large builds.

## Work loop
- Before each batch or retry, identify the decision and reuse existing evidence. Check context usage if available. When space is tight, finish the checkpoint before switching tasks.
- Find scripts in scripts/INDEX.md (purpose + local imports), dated notes in docs/notes/. Search symbols, then read one short excerpt once. Filter locally to decisions, counts and outliers. Aim for 200 tokens per routine result. Expand for diagnosis. Never print raw arrays, base64 or entire reports.
- Reuse scripts/onz_run.py for facade batches (usage in README). Log Blender to output/logs/, wait, report exit, elapsed time, counts and paths once. Show only relevant errors.
- Reuse controls. Preview changed views only. Start with one small sheet or paired crops. Inspect larger crops only for unresolved details. Keep source and final resolution intact.
- Refresh the short README handoff at milestones. Keep details in reports. If recommending `/compact`, put it last and stop.

## Python on this laptop
- Under Asus, `python` defaults to 3.14. Use `py -3.8` for scripts/detect_cars_ortho.py. Both versions imported Ultralytics, OpenCV and PyTorch on 18 Dec 2026. Only 3.8 reported CUDA available. Keep using QGIS Python for GIS scripts.
- If Python appears missing, check `whoami`, `py -0p`, PATH and direct executable access first. CodexSandboxOffline previously saw the PATH entries but could not read the executables. Recheck after permission changes before suggesting installation or switching methods.

## Project constraints
- Announce files before writing. Use new output names, preserve original data and scenes, and confirm destructive actions. Git repo: github.com/jacgeborys/3d_city_modelling (main). Commit code and docs only; data/, output/, *.blend and *.pt are gitignored.
- Reference data: D:/QGIS/lidar/trees (parallel project, read only) has 0.5 m heights above ground and tree crowns for all Warsaw. Check it before downloading (docs/notes/34).
- Prefer local official data. Label inferred details. Ask before bulk downloads with volume and timing estimates. RAM guard: keep about 1.5 GiB free (user lowered it from 4 GB on 19 Dec 2026; ONZ_MIN_FREE_GIB overrides).
- For ONZ imagery use the highest verified zoom per layer. Probe with scripts/onz_zoom.py first. The legacy fetch_ukosne.py assumes z21. A network error leaves the maximum unknown.
- Preserve measured silhouettes. Plausible rectilinear rooftop equipment and reused realistic car models are welcome.
- Work on stills until the user explicitly approves the camera path and video. Use absolute Blender output paths. Never prepend QGIS bin to PATH.
