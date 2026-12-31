#!/bin/bash
# Aerial stills: all views of the list in one Blender session (about 100 s to prepare the city, then 25 s a view); views missing after a stop by the RAM guard are tried again, at most three times.
# bash scripts/city_aerials.sh TAG "palace defilad" [city_aerials.py options, e.g. --size 1920 --fog 1.5 --ao .75]
T=$1; V=$2; shift 2; SCENE=${SCENE:-D:/QGIS/flight_animation/output/Warsaw_city_v8.blend}
if [[ "$SCENE" == *Warsaw_city_v8.blend && " $* " != *" --real2 "* ]]; then set -- --real2 "$@"; fi
tasklist | grep -qi blender.exe && { echo "Blender is already running: one at a time"; exit 1; }
for n in 1 2 3; do
  L=""; for g in $V; do [ -f output/renders/${T}_$g.png ] || L="$L,$g"; done; L=${L#,}; [ -z "$L" ] && break
  py -3.14 scripts/ram_guard.py output/logs/${T}_views.log "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b "$SCENE" --python-exit-code 1 --python scripts/city_aerials.py -- $T --shots $L "$@" | tr "\n" " "
  grep -E "^[A-Za-z]*Error" output/logs/${T}_views.log && exit 1
  grep "^AIR" output/logs/${T}_views.log
done
