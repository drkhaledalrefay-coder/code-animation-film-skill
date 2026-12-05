"""Resumable frame renderer.  blender -b build/film.blend --python src/render.py -- OUTDIR PCT SAMPLES FRAMES
FRAMES: '1-480' or '10,50,100' or 'every:8'"""
import bpy, sys, os, time
import json
from pathlib import Path
a = sys.argv[sys.argv.index('--') + 1:]
out, pct, spp, fr = os.path.abspath(a[0]), int(a[1]), int(a[2]), a[3]
sc = bpy.context.scene
plan_path=Path(__file__).resolve().parent.parent/'build'/'plan.json'
plan=json.loads(plan_path.read_text()) if plan_path.exists() else {'engine':'CYCLES'}
if plan.get('engine','CYCLES').upper()=='EEVEE':
    try: sc.render.engine='BLENDER_EEVEE_NEXT'
    except TypeError: sc.render.engine='BLENDER_EEVEE'
    sc.eevee.taa_render_samples=int(spp)
else:
    sc.render.engine='CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    backend=next((x for x in ('OPTIX','CUDA','HIP','METAL','ONEAPI') if any(d.type==x for d in prefs.devices)),None)
    if backend:
        prefs.compute_device_type=backend; prefs.get_devices()
        for d in prefs.devices: d.use=d.type==backend
        sc.cycles.device='GPU'
    else: sc.cycles.device='CPU'
    sc.cycles.samples = spp
sc.render.resolution_percentage = pct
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
