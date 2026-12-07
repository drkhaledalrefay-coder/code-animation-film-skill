# Code Animation Film

A Claude skill that turns one idea into a 3D animated short made entirely in Blender Python code, with no AI video generator.

## Install and connect

1. Install [Blender 5.2](https://www.blender.org/download/).
2. Copy this folder to your Claude skills folder: Windows `%USERPROFILE%\.claude\skills\code-animation-film`; Mac `~/.claude/skills/code-animation-film`. You can also use `SKILL.md` directly.
3. Follow [SKILL.md Step 0](SKILL.md#step-0-connect-claude-to-blender), then register Blender MCP: `claude mcp add blender -s user -- uvx --python 3.12 mcp-for-blender`.
4. Quick test: call `get_addon_status`, then `get_scene_info` through Blender MCP, or run `blender -b --factory-startup --python scripts/check_blender_connection.py`.

## The film

![FIRST RAIN preview](media/FIRST_RAIN_v3_loop_preview.gif)

[Watch the full 20 s film with sound](media/FIRST_RAIN_v3_preview_720p.mp4) · [Full film on YouTube](https://youtu.be/VTrayWlE5Qs) · [YouTube Short](https://youtube.com/shorts/Huvo1QdGOi0) · [How it was made (blog)](https://joodframe.com/blog/first-rain-code-short) · [joodframe.com](https://joodframe.com)

| 0:03 | 0:09 |
|---|---|
| ![Still at 0:03](media/still_v3_3s.jpg) | ![Still at 0:09](media/still_v3_9s.jpg) |
| 0:14 | 0:19 |
| ![Still at 0:14](media/still_v3_14s.jpg) | ![Still at 0:19](media/still_v3_19s.jpg) |

## What the film is

FIRST RAIN follows a small snail sealed in its shell during a drought. The first rain falls, and the snail comes out; a drop hits its eye stalk, then it rests in the golden rain and glides away, leaving a wet trail. Claude Opus 5.5 wrote the film code in Python for Blender 5.2 with Cycles. The final film uses no AI video generator.

## The one-shot prompt

```text
Use the code-animation-film skill. Idea: <one or two sentences>. Image (optional): <path to a reference image>. Length: <15-30> s. Render budget: <hours> h.
Read this machine first, plan to its limits, show me the storyboard, then build everything in Blender with code.
```

The image line is optional. If you give a reference image, the skill uses it as the look and character reference for the storyboard and look stills before it builds. Without it, the skill builds from the idea alone.

Replace only the idea, image, length and budget.

## What the skill does, one-shot

1. **Probe:** measure a Blender frame on the machine.
2. **Storyboard gate:** show the storyboard and wait for approval before building.
3. **Build:** create the film in Blender code.
4. **Grey preview:** make a timing and motion preview; wait for approval before the colour render.
5. **Audits:** check the build, including eyes against the shell.
6. **Look stills:** test and compare the visual treatment.
7. **Budgeted render:** set render work to fit the measured machine speed and time budget.
8. **Grade + mux:** finish the image, grade it, and add sound.
9. **Comparison videos:** make moving comparisons where requested.
10. **Publish texts:** prepare the accompanying text.

The two approval gates are the storyboard and the grey preview.

## How it reads your machine

The probe runs one timed test frame in Blender. The plan then adjusts resolution, samples, engine or film length to fit the hours you give. No time is promised before it is measured.

| Measured speed | Plan |
|---|---|
| Estimated render fits the budget | 1080p, Cycles, 48–64 samples per pixel (spp), rain and dust particles, about 1,100 grass blades. |
| Estimated render takes up to twice the budget | 1080p at 75%, 32–40 spp, fewer grass blades and particles, with noise stabilisation at finish. |
| Much slower, or no GPU | Use EEVEE for the final film or make a shorter film. Do not start a render that cannot finish within the budget. |

## Requirements

- Blender 5.x; the reference film was built with Blender 5.2.
- A GPU is optional. Cycles can use CUDA, OPTIX, HIP or Metal. Without a supported GPU, the skill switches to EEVEE or a shorter film.
- `ffmpeg` on PATH.
- Python 3.11+, `numpy` and `opencv-python-headless` (see `requirements.txt`).
- Sound samples are not included. The score uses CC0 VSCO single notes; the sample folder is about 360 MB. Set `AUDIO_SAMPLES_DIR` to its location.

## Real render numbers

These are measurements from one machine: an RTX 3050 Ti Laptop GPU with 4 GB VRAM and 31 GB RAM. The render used one job at a time. Samples were adaptive, 48–67 spp.

| Shot | Frames | Seconds per frame |
|---|---:|---:|
| 1 | 96 | 8.6 s |
| 2 | 72 | 16.1 s |
| 3 | 108 | 22.2 s |
| 4 | 108 | 19.1 s |
| 5 | 96 | 35.6 s |

The probe took 3.91 s for one frame. The full 20 s film took about 2 h 45 min to render on that machine. These are that machine's numbers, not a general estimate.

## The AI comparison

The same grey preview was given to Google Flow Omni and Seedance on Higgsfield, with and without three reference images. Flow had the prettiest look, but invented camera moves and story details; literal per-second prompts and written colour descriptions helped. Seedance without references followed motion best, but copied the clay shapes, giving the snail a plastic body and ball eyes. Three Seedream reference images improved colour only. Testing stopped after about 100 credits.

**Verdict:** code = full motion control, zero credits, same result every time; AI = richer look. V3 got close on the character, not yet on light richness.

## Lessons from the film

- Shader colours are linear, so a pastel ramp can render near-white.
- Subsurface weight 1.0 washed out the colour; 0.5 worked.
- An eye inside the shell at 0:13 was found and fixed with an eye-versus-shell audit.
- Comparing at real speed catches errors that thumbnails miss.

## Repo layout

```text
SKILL.md
scripts/
examples/first_rain/   film facts (FACTS.md, film.json)
examples/first-rain/   full source + rebuild guide
media/
film.json
requirements.txt
LICENSE
```

See the [FIRST RAIN source and rebuild guide](examples/first-rain/README.md).

## Credits

- Claude Opus 5.5 (Claude Code) wrote the code.
- Blender made and rendered the film.
- VSCO 2 Community Edition single-note samples (CC0) were used for sound.
- Higgsfield was used for the AI comparison tests.

## License

MIT, see [LICENSE](LICENSE).
