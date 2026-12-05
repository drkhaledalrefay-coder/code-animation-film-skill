#!/usr/bin/env bash
# post.sh FRAMES_DIR AUDIO_WAV OUT_MP4 : vignette + fine film grain + H.264/AAC mux (yuv420p, faststart)
set -e
FR="$1"; AU="$2"; OUT="$3"
ffmpeg -y -loglevel error -framerate 24 -i "$FR/f%04d.png" -i "$AU" \
  -filter_complex "[0:v]format=rgb48le,eq=${GRADE:-contrast=1.06:saturation=1.15:gamma=0.98},vignette=angle=PI/5:mode=forward,noise=alls=3:allf=t,format=yuv420p[v]" \
  -map "[v]" -map 1:a -c:v libx264 -preset slow -crf 14 -tune film -profile:v high -pix_fmt yuv420p \
  -c:a aac -b:a 320k -ar 48000 -shortest -movflags +faststart "$OUT"
echo "POST OK $OUT"
