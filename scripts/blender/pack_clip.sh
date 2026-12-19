#!/bin/sh
# pack_clip.sh - turn a rendered PNG sequence into the files the web front end can play
# usage: scripts/blender/pack_clip.sh [name]     (default: leviathan_pass)
# in:  generated/blender/<name>/frames/f_0001.png ...   and, if it exists, generated/blender/<name>/<name>.wav
# out: artifacts/blender/<name>.webm (VP9 + Opus), <name>.mp4 (H.264 + AAC, for Safari/iOS), <name>_sheet.jpg (contact sheet)
set -e
name="${1:-leviathan_pass}"
src="generated/blender/$name/frames/f_%04d.png"
wav="generated/blender/$name/$name.wav"
out="artifacts/blender"; mkdir -p "$out"
if [ -f "$wav" ]; then
  ffmpeg -y -loglevel error -framerate 24 -i "$src" -i "$wav" -c:v libvpx-vp9 -b:v 0 -crf 34 -pix_fmt yuv420p -row-mt 1 -c:a libopus -b:a 96k -shortest "$out/$name.webm"
  ffmpeg -y -loglevel error -framerate 24 -i "$src" -i "$wav" -c:v libx264 -crf 23 -preset slow -pix_fmt yuv420p -movflags +faststart -c:a aac -b:a 160k -shortest "$out/$name.mp4"
else
  ffmpeg -y -loglevel error -framerate 24 -i "$src" -c:v libvpx-vp9 -b:v 0 -crf 34 -pix_fmt yuv420p -row-mt 1 -an "$out/$name.webm"
  ffmpeg -y -loglevel error -framerate 24 -i "$src" -c:v libx264 -crf 23 -preset slow -pix_fmt yuv420p -movflags +faststart -an "$out/$name.mp4"
fi
ffmpeg -y -loglevel error -framerate 24 -i "$src" -vf "select='not(mod(n\,12))',scale=426:-1,tile=4x5" -frames:v 1 -q:v 3 "$out/${name}_sheet.jpg"
ls -la "$out/$name.webm" "$out/$name.mp4" "$out/${name}_sheet.jpg"
