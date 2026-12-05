#!/usr/bin/env bash
# one-shot chain: eye fix solve -> grey re-render of S3/S4 -> grey mp4 -> v2 budget render -> stabilise -> mux
cd "$(dirname "$0")"
B="${BLENDER:-blender}"
say(){ echo "[$(date +%H:%M:%S)] $*"; }
until grep -q GREYEXIT build/grey.log || ! tasklist | grep -qi blender.exe; do sleep 20; done
say "grey pass1 done: $(ls build/grey | wc -l) frames"
OK=0
for S in 0.7 1.0 1.4; do
  say "build v3 EYEFIX_S=$S"
  EYEFIX_S=$S EYEFIX_K=0.45 FILM_OUT=build/film_v3.blend "$B" -b --factory-startup --python film.py > build/build_v3.log 2>&1
  "$B" -b build/film_v3.blend --python audit_eyeshell.py -- 2 229-385 2>&1 | grep -E "^ES" > build/audit_eyeshell_v3.log
  BAD=$(grep -vcE "L_in=0.000 .*R_in=0.000" build/audit_eyeshell_v3.log)
  say "S=$S frames with eye in shell: $BAD / $(wc -l < build/audit_eyeshell_v3.log)"
  if [ "$BAD" = "0" ]; then OK=1; break; fi
done
if [ $OK != 1 ]; then say "EYEFIX FAILED - stopping before renders"; echo PIPEDONE; exit 1; fi
"$B" -b build/film_v3.blend --python audit.py -- 8 2>&1 | grep "AUDIT SUMMARY"
say "grey re-render 229-385"
"$B" -b build/film_v3.blend --python render_grey.py -- build/grey 854 229-385 > build/grey2.log 2>&1
ffmpeg -y -loglevel error -framerate 24 -i build/grey/f%04d.png -c:v libx264 -crf 18 -pix_fmt yuv420p -movflags +faststart out/FIRST_RAIN_grey_previz_480p.mp4
say "v2 render start"
BLEND=build/film_v3.blend uv run --no-project --python 3.12 render_budget.py build/final_v2 9300 build/calib.json
say "v2 render end: $(ls build/final_v2 | wc -l) frames"
uv run --with numpy --with opencv-python-headless finish.py build/final_v2 build/final_v2_st
bash post.sh build/final_v2_st AUDIO.wav out/FIRST_RAIN_v2.mp4
echo PIPEDONE
