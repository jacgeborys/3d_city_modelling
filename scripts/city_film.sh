#!/bin/bash
# Film of the detailed city in blocks (memory grows with every frame), then encoding. Finished frames are skipped, so it can be restarted.
#   LAST=288 bash scripts/city_film.sh TAG FILM --size 1280 [city_aerials.py options]        -> output/renders/Warsaw_film_FILM.mp4; the frames in output/film/TAG are deleted once the film is encoded
T=$1; F=$2; shift 2; LAST=${LAST:-288}; B=${BLOCK:-72}
tasklist | grep -qi blender.exe && { echo "Blender is already running: one at a time"; exit 1; }
for ((a=1; a<=LAST; a+=B)); do b=$((a+B-1)); ((b>LAST)) && b=$LAST; for n in 1 2 3; do
  c=$(for ((i=a;i<=b;i++)); do [ -f output/film/$T/$(printf %04d $i).png ] || echo x; done | wc -l); ((c==0)) && break
  py -3.14 scripts/ram_guard.py output/logs/film_$T.$a.log "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b D:/QGIS/flight_animation/output/Warsaw_city_v8.blend --python-exit-code 1 --python scripts/city_aerials.py -- $T --real2 --film $F --frames $a:$b "$@" | tr "\n" " "
  grep -E "^[A-Za-z]*Error" output/logs/film_$T.$a.log && exit 1; echo "block $a done"; done; done
n=$(ls output/film/$T/*.png | wc -l); echo "frames $n"; ((n<LAST)) && exit 1
ffmpeg -y -loglevel error -framerate 24 -i output/film/$T/%04d.png -vf "noise=c0s=3:c0f=t+u,format=yuv420p" -c:v libx264 -preset slow -crf 17 -movflags +faststart output/renders/Warsaw_film_$F.mp4 && ls -la output/renders/Warsaw_film_$F.mp4 && [ "$(ffprobe -v error -count_packets -select_streams v -show_entries stream=nb_read_packets -of csv=p=0 output/renders/Warsaw_film_$F.mp4)" = "$n" ] && rm -rf "output/film/$T" && rmdir output/film
