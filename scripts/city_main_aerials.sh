#!/bin/bash
# Pictures in the photographic look: warm sun over the shoulder of each camera, deeper occlusion, camera finish (city_finish.py). Overwrites output/renders/Warsaw_VIEW.png.
# bash scripts/city_main_aerials.sh [views... | all]      all: every view that has a picture; one already newer than output/Warsaw_city_v6.blend is skipped, so it can be started again. About 50 s a view.
export SCENE=${SCENE:-D:/QGIS/flight_animation/output/Warsaw_city_v6.blend}
V=${@:-defilad palace centre overview castle powisle}; ALL=; [ "$V" = all ] && { ALL=1; V=$(ls output/renders/Warsaw_*.png | sed 's/.*Warsaw_//; s/\.png//'); }
for v in $V; do
  [ -n "$ALL" ] && [ output/renders/Warsaw_$v.png -nt "$SCENE" ] && continue
  f=1.0; case $v in overview) f=.8;; north|south|east|west) f=.45;; esac
  bash scripts/city_aerials.sh t $v --size 1920 --real2 --fog $f --ao .9 --aodist 30 --sun auto > output/logs/main_$v.log 2>&1
  if py -3.14 scripts/city_finish.py output/renders/t_$v.png output/renders/t_f.png 2>/dev/null; then mv -f output/renders/t_f.png output/renders/Warsaw_$v.png; rm -f output/renders/t_$v.png; echo "$v ok"; else echo "$v FAILED $(tail -1 output/logs/main_$v.log | cut -c1-120)"; fi
done
