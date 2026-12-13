#!/bin/sh
# contact.sh <frames_dir> <out.png> [cols] [thumb_width]
# Tiles every PNG in a directory (sorted) into one labelled sheet.
dir=$1; out=$2; cols=${3:-4}; w=${4:-480}
n=$(ls "$dir"/*.png | wc -l | tr -d ' ')
rows=$(( (n + cols - 1) / cols ))
ffmpeg -loglevel error -y -pattern_type glob -i "$dir/*.png" \
  -vf "scale=$w:-1,tile=${cols}x${rows}:padding=4:color=black" \
  -frames:v 1 "$out"
