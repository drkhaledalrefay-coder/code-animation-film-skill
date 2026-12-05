"""Render selected frames from a built scene. Usage: still.py OUTDIR PERCENT SPP FRAMES."""
import os, sys
import bpy
from common import load_film_config

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
if len(args) != 4: raise SystemExit("Usage: blender -b build/film.blend --python scripts/still.py -- OUTDIR PERCENT SPP FRAMES")
out, pct, spp, fr = args[0], int(args[1]), int(args[2]), args[3]
if not os.path.isabs(out): raise SystemExit("OUTDIR must be an absolute path")
sc = bpy.context.scene; sc.render.resolution_percentage = pct
if sc.render.engine == 'CYCLES': sc.cycles.samples = spp
if '-' in fr: a,b=map(int,fr.split('-',1)); frames=range(a,b+1)
else: frames=[int(x) for x in fr.split(',')]
os.makedirs(out,exist_ok=True)
for f in frames:
    path=os.path.join(out,f"f{f:04d}.png")
    if os.path.exists(path): continue
    sc.frame_set(f); sc.render.filepath=path; bpy.ops.render.render(write_still=True); print(f"STILL {f}",flush=True)
