# FIRST RAIN — a 20-second animated short, built entirely in code

A tiny snail, sealed in its shell through a drought, is woken by the first raindrop.
480 frames, 24 fps, 1920x1080, stereo. Everything in the film was made from scratch by script: modelling, textures, rig, animation, lighting, rain, compositing, sound effects and the music.

## Pipeline

| Step | Command | Output |
|---|---|---|
| Build scene | `blender -b --factory-startup --python src/film.py` | `build/film.blend` |
| Geometry audit | `blender -b build/film.blend --python src/audit.py -- 3` | contact / intersection per frame |
| Final render (time-budgeted) | `uv run --no-project --python 3.12 src/render_budget.py build/final 9900 build/calib.json` | 16-bit PNG frames |
| Temporal finish | `uv run --no-project --python 3.12 --with numpy --with opencv-python-headless src/finish.py build/final build/final_st` | denoised-in-time frames |
| Score + SFX + mix | `uv run --no-project --python 3.12 --with numpy --with scipy audio/score.py` | `audio/first_rain_mix.wav` |
| Grade + encode | `bash src/post.sh build/final_st audio/first_rain_mix.wav out/FIRST_RAIN.mp4` | H.264 + AAC MP4 |

Tools: Blender 5.2 (Cycles, OptiX), Python 3.12 with numpy / scipy / OpenCV, ffmpeg.

## What is procedural

- **Character (PIP):** quad-cage body swept along a Catmull-Rom spine (superellipse rings, Coons-patch caps), extruded eye stalks, subdivision surfaces. The shell is a log-spiral tube with its own UV map. Analytic skin weights on a 15-bone rig. Random-walk SSS skin, shader-drawn mouth, eyelids, wet patches.
- **World:** a two-level Voronoi cracked-soil heightfield computed in numpy, with pebbles, a clover that revives (shape key), a dry leaf, grass and flowers. A physical sky, plus key, fill and rim lights animated per shot, so the mood moves from harsh white noon to a low golden sun.
- **Animation:** per-frame curves computed in numpy (eases, springs, damped impulses) cover anticipation, squash, follow-through, overlap and blinks. Each hero raindrop is aimed at the character's evaluated pose on its impact frame. Particle rain stops on contact with the ground, body, shell and clover.
- **Finishing:** a mist-pass haze and bloom compositor. The render planner sets samples per shot to fit the time budget. A stabiliser blends each frame with its neighbours along optical flow to remove sampling shimmer. Then a vignette and fine grain.
- **Sound:** every effect is synthesized (plink, splatter, cicadas, wind, rain bed, squelch). The orchestral score is sequenced note by note in Python, with convolution reverb and a final mix at -16 LUFS.

## Credits

- Instrument samples: **VSCO 2 Community Edition** (Versilian Studios), CC0 / public domain. Only single-note samples were used; all music was composed and arranged in `audio/score.py`.
- No pre-made models, textures, animations, sound effects or music were used.
- The `storyboard/` images were planning references only and do not appear in the film.
