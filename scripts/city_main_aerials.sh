#!/bin/bash
# Main aerials in the photographic look: warm sun over the shoulder of each camera, deeper occlusion, camera finish (city_finish.py). Overwrites output/renders/Warsaw_VIEW.png.
# bash scripts/city_main_aerials.sh [views...]
export SCENE=${SCENE:-D:/QGIS/flight_animation/output/t_city.blend}
for v in ${@:-defilad palace centre overview castle powisle}; do
  f=1.0; [ $v = overview ] && f=.8
  bash scripts/city_aerials.sh t $v --size 1920 --real2 --fog $f --ao .9 --aodist 30 --sun auto > output/logs/main_$v.log 2>&1
  if py -3.8 scripts/city_finish.py output/renders/t_$v.png output/renders/t_f.png 2>/dev/null; then mv -f output/renders/t_f.png output/renders/Warsaw_$v.png; rm -f output/renders/t_$v.png; echo "$v ok"; else echo "$v FAILED $(tail -1 output/logs/main_$v.log | cut -c1-120)"; fi
done
