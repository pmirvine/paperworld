#!/bin/sh
# encode.sh <frames_dir> <out.mp4> [crf]
# Frames -> HEVC 10-bit 60fps with a soft optical vignette and fine film grain.
dir=$1; out=$2; crf=${3:-14}
ffmpeg -loglevel error -stats -y -framerate 60 -i "$dir/f%04d.png" \
  -vf "format=gbrp16le,vignette=angle=0.42:mode=backward:eval=init,format=yuv420p10le,noise=c0s=5:c0f=t+u:c1s=2:c1f=t+u:c2s=2:c2f=t+u" \
  -c:v libx265 -preset slow -crf "$crf" -pix_fmt yuv420p10le -tag:v hvc1 \
  -x265-params "aq-mode=3:psy-rd=2.0:psy-rdoq=2.0:log-level=error" -movflags +faststart "$out"
