#!/bin/bash
# bash scripts/city_street_try.sh TAG PLACE [options of city_street_try.py]: quick stills from output/t_PLACE.blend (written by city_aerials.py --bake)
tasklist | grep -qi blender.exe && { echo "Blender is already running: one at a time"; exit 1; }
py -3.8 scripts/ram_guard.py output/logs/$1_street.log "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b D:/QGIS/flight_animation/output/t_$2.blend --python-exit-code 1 --python scripts/city_street_try.py -- "$@" | tr "\n" " "
grep -E "^TRY|^STREET|Error|line [0-9]" output/logs/$1_street.log | cut -c1-260
