"""Read this machine's capability for a code-animation film, then print a render plan.
Run: blender -b --factory-startup --python probe_machine.py -- [SECONDS_OF_FILM] [HOURS_BUDGET]
Prints a JSON block between PROBE_JSON_BEGIN / PROBE_JSON_END."""
import bpy, sys, os, json, platform, time, subprocess

a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
film_s = float(a[0]) if a else 20.0
hours = float(a[1]) if len(a) > 1 else 3.0

prefs = bpy.context.preferences.addons['cycles'].preferences
devs, backend = [], 'NONE'
for be in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
    try:
        prefs.compute_device_type = be
        prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type == be]
        if gpus:
            backend = be
            devs = [d.name for d in gpus]
            break
    except Exception:
        pass

ram_gb = None
vram_gb = None
try:
    q = subprocess.run(['nvidia-smi', '--query-gpu=memory.total', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=4)
    if q.returncode == 0:
        vals = [int(x.strip()) for x in q.stdout.splitlines() if x.strip()]
        if vals: vram_gb = round(max(vals) / 1024, 1)
except (OSError, ValueError, subprocess.TimeoutExpired):
    pass
try:
    import ctypes
    class MS(ctypes.Structure):
        _fields_ = [('l', ctypes.c_ulong), ('m', ctypes.c_ulong), ('t', ctypes.c_ulonglong), ('a', ctypes.c_ulonglong),
                    ('tp', ctypes.c_ulonglong), ('ap', ctypes.c_ulonglong), ('tv', ctypes.c_ulonglong), ('av', ctypes.c_ulonglong), ('e', ctypes.c_ulonglong)]
    ms = MS(); ms.l = ctypes.sizeof(MS); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)); ram_gb = round(ms.t / 2**30, 1)
except Exception:
    pass

# 1-frame speed test: simple lit scene at 50 % 1080p, 32 spp (comparable between machines)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'GPU' if backend != 'NONE' else 'CPU'
if backend != 'NONE':
    for d in prefs.devices:
        d.use = (d.type == backend)
sc.cycles.samples = 32; sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, 50
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32)
bpy.ops.object.modifier_add(type='SUBSURF'); bpy.context.object.modifiers[-1].render_levels = 3
bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, -1))
sc.render.filepath = os.path.join(bpy.app.tempdir, 'probe.png')
t0 = time.time(); bpy.ops.render.render(write_still=True); t1 = time.time() - t0

frames = int(film_s * 24)
# FIRST RAIN reference: RTX 3050 Ti Laptop 4 GB took ~20.5 s/frame avg at 1080p, 48-67 spp, heavy scene.
# Scale the plan by this probe vs that machine's probe time (fill REF_PROBE_S after running once there).
REF_PROBE_S = float(os.environ.get('REF_PROBE_S', 3.91))   # measured on the FIRST RAIN laptop 2026-12-04
plan = dict(engine='CYCLES' if backend != 'NONE' else 'EEVEE (CPU-only machine: Cycles too slow)',
            res_pct=100, spp=64)
budget_s = hours * 3600
est = None
if REF_PROBE_S:
    est = 20.5 * (t1 / REF_PROBE_S)          # s/frame for a FIRST-RAIN-weight scene
    if est * frames > budget_s:
        plan['spp'] = 40; plan['res_pct'] = 75 if est * frames * 0.6 > budget_s else 100
out = dict(os=platform.platform(), blender=bpy.app.version_string, gpu_backend=backend, gpus=devs, ram_gb=ram_gb,
           vram_gb=vram_gb, probe_s_per_frame=round(t1, 2), film_frames=frames, budget_hours=hours,
           est_s_per_frame_firstrain_scene=None if est is None else round(est, 1), plan=plan)
print('PROBE_JSON_BEGIN'); print(json.dumps(out, indent=1)); print('PROBE_JSON_END')
