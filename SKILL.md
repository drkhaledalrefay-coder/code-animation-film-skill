---
name: code-animation-film
description: Turn one idea into a stylised 3D animated short with Blender Python, without AI video. Use when someone asks for an "animated short in code", "Blender animation without AI video", or "one idea into a 3D film".
---

# Code animation film

## Step 0: connect Claude to Blender

### Install

1. Install `uv` using the [uv installation guide](https://docs.astral.sh/uv/).
2. Register the MCP server: `claude mcp add blender -s user -- uvx --python 3.12 mcp-for-blender`
   The command is the same on Windows and Mac; only the Blender application path differs.

### Blender side

Install the `mcp-for-blender` add-on for Blender 5.2 as described in its [README](https://pypi.org/project/mcp-for-blender/), enable it, open its panel, and start the connection. Confirm the add-on file and installation steps from that README; its exact file name has not been verified here. This is a manual check the user does once.

### Test

1. In Claude, call `get_addon_status`; expect Blender 5.2 and the add-on loaded.
2. Call `get_scene_info`; expect a scene response.
3. If either call fails, stop and report the failure. Do not build.

### Fallback when MCP is not available

- Option A, headless check: `blender -b --factory-startup --python scripts/check_blender_connection.py`
- Option B, file bridge: start Blender with `blender --factory-startup --python scripts/bridge.py`, drop numbered `.py` files into `bridge/inbox/`, then read `bridge/log.txt` for `OK` / `FAIL` lines. The file bridge runs Blender's GUI on the main thread.

### Paths

| Platform | Blender 5.2 executable | Add-on folder |
| --- | --- | --- |
| Windows | `C:\Program Files\Blender Foundation\Blender 5.2\blender.exe` | `%APPDATA%\Blender Foundation\Blender\5.2\scripts\addons` |
| Mac | `/Applications/Blender.app/Contents/MacOS/Blender` | `~/Library/Application Support/Blender/5.2/scripts/addons` |

A new film's first build happens only after Step 0's Test passes.

## One-shot starter

The user supplies the idea, desired length, and render budget. A reference image is optional:

```text
Use the code-animation-film skill. Idea: <one idea in one or two sentences>. Image (optional): <path to a reference image>. Length: <seconds>. Render budget: <hours>.
Read this machine first, plan to its limits, show me the storyboard, then build everything in Blender with code.
```

If a reference image is given, use it as the look and character reference for the storyboard and look stills before building. Without it, build from the idea alone.

Probe the machine first. Create the story, character, world, and camera modules for this idea using the scripts here as a template. Show the storyboard and wait for approval. Then build, render a grey preview, and wait for its approval. Continue through final delivery without more manual gates.

## Requirements

- Blender 5.x. A GPU is optional; the machine probe selects a practical plan.
- ffmpeg on PATH.
- Python 3.11+. Install `pip install -r requirements.txt` for the finish stage.
- Set `BLENDER` to a Blender executable when it is not discoverable. Set `AUDIO_SAMPLES_DIR` when the audio sample folder is elsewhere. Set `BUDGET_HOURS` for the render budget (default 3).

## Machine plan

`probe_machine.py` measures one frame and records the actual probe. Plans are estimates, never measured render promises.

| Machine result | Plan |
| --- | --- |
| Measured projection fits budget | Full resolution, Cycles, up to 64 spp |
| Projection is up to 2x budget | 75% resolution and 32–40 spp |
| Much slower or no usable GPU | EEVEE, or shorten the film to fit |
| VRAM at or below 4 GB | Subdivision render levels at most 2; avoid volumetrics |

The probe writes `build/probe.json` and `build/plan.json`. Review those estimates with the user before storyboard approval. The plan cannot detect every scene-specific cost; per-shot calibration refines the render estimate.

## Pipeline

Run commands from the skill folder. Every stage can be rerun; frame renders skip files that already exist. Logs and state are stored under `build/`.

1. **Probe:** `python scripts/run_film.py probe`
2. **Storyboard gate:** write the idea-specific storyboard, then wait. After the user approves: `python scripts/run_film.py approve storyboard`
3. **Build and grey preview:** build `build/film.blend` with idea-specific Blender Python modules, then `python scripts/run_film.py grey`. Share `build/grey_preview.mp4` and wait for timing/motion approval.
4. **Grey gate:** after approval run `python scripts/run_film.py approve grey`
5. **Audit:** `python scripts/run_film.py audit`. Both geometry and eye/shell audit must report zero bad frames before colour rendering.
6. **Calibrate:** `python scripts/run_film.py calibrate` writes per-shot render calibration.
7. **Look stills:** `python scripts/run_film.py stills` renders one midpoint per shot at 64% and 50 spp. Inspect the set before final render.
8. **Budgeted render:** `python scripts/run_film.py render`. Uses the plan budget, resumes existing frames, and adapts samples from calibration.
9. **Finish and publish:** `python scripts/run_film.py finish`, `python scripts/run_film.py compare`, `python scripts/run_film.py publish`.

Run all eligible stages with `python scripts/run_film.py all`; inspect the planned sequence with `python scripts/run_film.py all --dry-run`. The runner stops at either approval gate. Use `python scripts/run_film.py --help` for stage names.

There are exactly two human approvals: storyboard and grey preview. Record them with `approve storyboard` and `approve grey` respectively. Machine estimates, look stills, and audit output are reported for review but are not additional approval gates.

## Look recipe

- Set shader colours as linear values, accounting for their brighter display appearance. Keep skin warm and saturated; use restrained subsurface weight so colour remains visible.
- Give the shell a layered amber gradient, readable dark bands, and subtle wear near its apex.
- Keep visible sclera around a large iris, a dark pupil, and a small bright catchlight. Avoid an iris that fills the entire eye.
- Separate the camera-facing sky from lighting with a camera-ray light-path setup. Keep ambient sky contribution restrained.
- Use light haze, readable background focus, warm grass, and small pale flowers.
- Make wet ground patches with a low-roughness soil mask that follows the character or water path. Keep bump subtle.
- Grade in post with `GRADE='contrast=1.1:saturation=1.2:gamma=0.98'`; compare grade variants on stills before changing shaders.

## Audits and common mistakes

- Check body and shell ground penetration, sole gap, prop intersections, and eyes intersecting the body or shell. Zero bad frames is required.
- Check motion at playback speed; a still image can hide timing and intersection problems.
- Never rebuild a `.blend` that an active render is reading. Write a new scene file.
- Use absolute output paths for `still.py`; relative output paths are rejected.
- Preserve existing frames for resume. Confirm the intended output directory before moving or replacing renders.
- Treat render time as an estimate until measured per shot. Keep a single render job on a GPU.
- Keep post output H.264 video with AAC audio. Do not invent credits, names, or affiliate links in publishing copy.

## Automated and idea-specific work

The shared scripts handle machine probing, plan files, approval state, grey preview encoding, audits, calibration, stills, resumable budget rendering, temporal stabilisation, grading/muxing, comparison layout, and publish-copy template. The agent writes each new idea's story and storyboard, character design/mesh, world and props, animation, shot cameras and final scene assembly, starting from the modules in `scripts/`. Supply an audio mix or assets for the new film; this public template does not bundle sample recordings.
