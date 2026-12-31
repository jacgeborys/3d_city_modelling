#!/bin/bash
# Keep the familiar command and use the shared, guarded still pipeline.
set -eu
if [ "$#" -eq 0 ]; then
  set -- --refresh defilad palace centre overview castle powisle
elif [ "$1" = all ]; then
  shift
  set -- --all "$@"
else
  set -- --refresh "$@"
fi
exec py -3.14 -B scripts/city_render.py "$@"
