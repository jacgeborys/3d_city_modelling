#!/bin/bash
# Render stills of a saved city scene, one Blender process per shot (video memory spills into RAM and grows with every extra shot).
#   bash scripts/city_shots.sh Warsaw_city_v4 zlota:day low:dusk ...      stops a process when free RAM falls under 1.5 GB
T=$1; shift; B="C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"
for s in "$@"; do py -3.8 scripts/ram_guard.py output/logs/$T.log "$B" -b "$(pwd -W)/output/$T.blend" --python-exit-code 1 --python scripts/city_build.py -- $T --reuse --size ${SIZE:-1920} --samples ${SAMPLES:-48} --shots $s; echo "$s"; grep -E 'Error' output/logs/$T.log | head -3; done
