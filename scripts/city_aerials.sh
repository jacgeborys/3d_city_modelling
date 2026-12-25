#!/bin/bash
# Aerial stills, one Blender run per view (memory); a view stopped by the RAM guard is tried again, at most three times.
# bash scripts/city_aerials.sh TAG "palace defilad" [city_aerials.py options, e.g. --size 1920 --fog 1.5 --ao .75]
T=$1; V=$2; shift 2
tasklist | grep -qi blender.exe && { echo "Blender is already running: one at a time"; exit 1; }
for g in $V; do for n in 1 2 3; do
  [ -f output/renders/${T}_$g.png ] && break
  py -3.8 scripts/ram_guard.py output/logs/${T}_$g.log "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b D:/QGIS/flight_animation/output/Warsaw_city_v5.blend --python-exit-code 1 --python scripts/city_aerials.py -- $T --shots $g "$@" | tr "\n" " "
  grep -E "^[A-Za-z]*Error" output/logs/${T}_$g.log && exit 1
  grep "AIR $g" output/logs/${T}_$g.log || echo "$g not finished, try $n"
done; done
