cd "$(dirname "$0")"
B="${BLENDER:-blender}"
until grep -q PIPEDONE build/pipeline.log; do sleep 60; done
"$B" -b build/film_v3.blend --python render_grey.py -- build/grey 854 229-385 > build/grey2.log 2>&1
N=$(ls build/grey | wc -l); echo "[$(date +%H:%M:%S)] grey frames $N"
[ "$N" = 480 ] && ffmpeg -y -loglevel error -framerate 24 -i build/grey/f%04d.png -c:v libx264 -crf 18 -pix_fmt yuv420p -movflags +faststart out/FIRST_RAIN_grey_previz_480p.mp4
echo GREY2DONE
