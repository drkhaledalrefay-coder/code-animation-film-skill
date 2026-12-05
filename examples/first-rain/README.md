# FIRST RAIN source

FIRST RAIN follows a small snail sheltering from drought until the first rain arrives, then emerges and glides away.

## Files

- `anim.py` - Animation easing, spline, spring and keyframe helpers.
- `audit.py` - Checks geometry contacts, ground penetration and intersections by frame.
- `audit_eyeshell.py` - Measures eye intersections with the snail shell.
- `audio_score.py` - Builds the score and synthesized sound effects from audio samples.
- `character.py` - Builds the snail character, rig, shell, eyes and materials.
- `diag.py` - Renders diagnostic light and look passes for selected frames.
- `film.py` - Builds the complete FIRST RAIN Blender scene and saves the blend file.
- `finish.py` - Stabilizes rendered frames with motion compensated neighbouring frame blends.
- `flicker.py` - Measures frame to frame changes in image sequences.
- `lookdev.py` - Builds and renders a character look development still.
- `lookvar.py` - Renders look variants for a selected frame.
- `nodes.py` - Helpers for building shader node trees.
- `pipeline.sh` - Chains eye audit, preview, render, stabilization and mux steps.
- `pipeline_grey2.sh` - Completes a grey preview render and video encode.
- `pipeline_v3.sh` - Chains still, budget render, stabilization and mux steps.
- `post.sh` - Grades frames and muxes audio into an H.264 video.
- `probe.py` - Reports available Cycles GPU devices and Blender version.
- `render.py` - Renders selected frames from a scene with GPU Cycles.
- `render_budget.py` - Plans shot renders against a time budget and calibration model.
- `render_cpu.py` - Renders selected frames with CPU Cycles.
- `render_grey.py` - Renders the animated scene as a grey clay preview.
- `snail.py` - Builds the snail body cage, shell, eyes and rig geometry.
- `test_shape.py` - Builds a shape test scene for the snail body and shell.
- `world.py` - Builds the garden floor, vegetation, sky and lighting.

## Rebuild

Paths are relative to the repository root. Blender 5.2 was the reference version.

```sh
FILM_OUT=build/film.blend blender -b --factory-startup --python examples/first-rain/film.py
blender -b build/film.blend --python examples/first-rain/probe.py
python examples/first-rain/render_budget.py build/frames 14400 build/calib.json
python examples/first-rain/finish.py build/frames build/frames_fin
GRADE="contrast=1.15:saturation=1.6:gamma=0.95" bash examples/first-rain/post.sh build/frames_fin AUDIO.wav OUT.mp4
```

The audio WAV is not included. Create it with `audio_score.py` and `AUDIO_SAMPLES_DIR` set to your sample folder.

