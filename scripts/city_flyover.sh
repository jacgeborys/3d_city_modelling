#!/bin/bash
# Render the flyover in blocks (one Blender process each, memory grows with every frame) and encode it. Finished frames are skipped, so it can be restarted.
#   bash scripts/city_flyover.sh flyover_v1 [scene]        -> output/flyover/NAME/*.png and output/flyover/NAME.mp4
T=$1; S=${2:-Warsaw_city_v5}; B="C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"; R="$(pwd -W)"; LAST=${LAST:-480}; STEP=${STEP:-80}
for ((a=1; a<=LAST; a+=STEP)); do b=$((a+STEP-1)); ((b>LAST)) && b=$LAST
  py -3.8 scripts/ram_guard.py output/logs/$T.$a.log "$B" -b "$R/output/$S.blend" --python-exit-code 1 --python scripts/city_flyover.py -- $T --frames $a:$b; grep -hE "Error" output/logs/$T.$a.log | head -3; done
n=$(ls output/flyover/$T/*.png | wc -l); echo "frames $n"; ((n<LAST)) && exit 1
# light sensor grain and a trace of lens falloff
ffmpeg -y -loglevel error -framerate 24 -i output/flyover/$T/%04d.png -vf "vignette=PI/7,noise=c0s=5:c0f=t+u,format=yuv420p" -c:v libx264 -preset slow -crf 17 -movflags +faststart output/flyover/$T.mp4 && ls -la output/flyover/$T.mp4
