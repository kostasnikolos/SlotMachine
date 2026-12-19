#!/bin/sh
# sheet.sh - tile PNG stills into one contact sheet so a change can be judged at a glance
# usage: scripts/blender/sheet.sh out.jpg cols still_010.png still_050.png ...
out="$1"; cols="$2"; shift 2
n=$#; rows=$(( (n + cols - 1) / cols ))
args=""; for f in "$@"; do args="$args -i $f"; done
# shellcheck disable=SC2086
ffmpeg -y -loglevel error $args -filter_complex "concat=n=$n:v=1:a=0,scale=640:-1,tile=${cols}x${rows}" -frames:v 1 -q:v 3 "$out"
