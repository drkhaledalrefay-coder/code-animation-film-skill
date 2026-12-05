#!/usr/bin/env bash
cd "$(dirname "$0")"
B="${BLENDER:-blender}"
echo "[$(date +%H:%M:%S)] V3 START" >> build/pipeline_v3.log
"$B" -b build/look3b/film_look3.blend --python build/look3b/still.py -- "$(cygpath -w $PWD/build/look3b/puddle)" 64 50 450 > build/look3b/puddle.log 2>&1
echo "[$(date +%H:%M:%S)] PUDDLE STILL done" >> build/pipeline_v3.log
BLEND=build/look3b/film_look3.blend uv run --no-project --python 3.12 render_budget.py build/final_v3 9300 build/calib.json >> build/pipeline_v3.log 2>&1
echo "[$(date +%H:%M:%S)] RENDER $(ls build/final_v3 | wc -l)" >> build/pipeline_v3.log
uv run --with numpy --with opencv-python-headless finish.py build/final_v3 build/final_v3_st >> build/pipeline_v3.log 2>&1
GRADE="contrast=1.15:saturation=1.6:gamma=0.95" bash post.sh build/final_v3_st AUDIO.wav out/FIRST_RAIN_v3.mp4 >> build/pipeline_v3.log 2>&1
echo V3DONE >> build/pipeline_v3.log
