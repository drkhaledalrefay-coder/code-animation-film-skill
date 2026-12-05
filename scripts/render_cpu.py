"""Resumable frame renderer.  blender -b build/film.blend --python src/render.py -- OUTDIR PCT SAMPLES FRAMES
FRAMES: '1-480' or '10,50,100' or 'every:8'"""
import bpy, sys, os, time
a = sys.argv[sys.argv.index('--') + 1:]
out, pct, spp, fr = os.path.abspath(a[0]), int(a[1]), int(a[2]), a[3]
sc = bpy.context.scene
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'NONE'
sc.cycles.denoiser = 'OPENIMAGEDENOISE'; sc.render.threads_mode = 'FIXED'; sc.render.threads = 10
sc.cycles.device = 'CPU'   # preview stills while the GPU is busy with the final
sc.render.resolution_percentage = pct
sc.cycles.samples = spp
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_depth = '16'
if fr.startswith('every:'):
    n = int(fr[6:]); frames = list(range(sc.frame_start, sc.frame_end + 1, n))
elif '-' in fr:
    s, e = map(int, fr.split('-')); frames = list(range(s, e + 1))
else:
    frames = [int(x) for x in fr.split(',')]
os.makedirs(out, exist_ok=True)
for f in frames:
    p = os.path.join(out, f"f{f:04d}.png")
    if os.path.exists(p): continue
    t = time.time()
    sc.frame_set(f)
    sc.render.filepath = p
    bpy.ops.render.render(write_still=True)
    print(f"FRAME {f} {time.time()-t:.1f}s", flush=True)
print("RENDER DONE", flush=True)
