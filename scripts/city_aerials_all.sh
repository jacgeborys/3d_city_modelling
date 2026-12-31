#!/bin/bash
# Renders again every view that has a picture output/renders/Warsaw_VIEW.png, one Blender session a view on the prepared city (about 50 s each), and overwrites it once the new picture opens.
# bash scripts/city_aerials_all.sh [views...]; log output/logs/all.log; a view already newer than output/Warsaw_city_v6.blend is skipped, so it can be started again
export SCENE=D:/QGIS/flight_animation/output/Warsaw_city_v6.blend
V=${@:-$(ls output/renders/Warsaw_*.png | sed 's/.*Warsaw_//; s/\.png//')}
for v in $V; do
  [ output/renders/Warsaw_$v.png -nt $SCENE ] && continue
  o="--fog 1.0 --size 1920"; case $v in north|south|east|west) o="--fog .45 --size 1920";; overview) o="--fog .8 --size 2560 --light morning";; esac
  bash scripts/city_aerials.sh t $v $o --ao .6 --real2 > output/logs/all_one.log 2>&1
  if py -3.14 -c "import sys; from PIL import Image; Image.open(sys.argv[1]).load()" output/renders/t_$v.png 2>/dev/null; then mv -f output/renders/t_$v.png output/renders/Warsaw_$v.png; echo "$v ok"; else echo "$v FAILED $(tail -1 output/logs/all_one.log | cut -c1-150)"; fi
done
