"""Measure a representative frame interval; Blender usage: probe.py -- START-END."""
import bpy, os, sys, time, json
av=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
start,end=map(int,av[0].split('-')) if av else (1,bpy.context.scene.frame_end)
sc=bpy.context.scene; sc.render.resolution_percentage=100; sc.render.image_settings.file_format='PNG'
prefs=bpy.context.preferences.addons.get('cycles')
if sc.render.engine=='CYCLES' and prefs:
    p=prefs.preferences
    for backend in ('OPTIX','CUDA','HIP','METAL','ONEAPI'):
        try:
            p.compute_device_type=backend; p.get_devices()
            if any(d.type==backend for d in p.devices):
                for d in p.devices: d.use=d.type==backend
                sc.cycles.device='GPU'; break
        except Exception: pass
    else: sc.cycles.device='CPU'
sample=max(start,min(end,(start+end)//2)); sc.frame_set(sample)
sc.render.resolution_percentage=int(os.environ.get('RENDER_PCT','100'))
times=[]
for spp in (24,48):
    if sc.render.engine=='CYCLES': sc.cycles.samples=spp
    else: sc.eevee.taa_render_samples=spp
    sc.render.filepath=os.path.join(bpy.app.tempdir,f'calib_{sample}_{spp}.png')
    t=time.perf_counter(); bpy.ops.render.render(write_still=True); times.append(time.perf_counter()-t)
b=(times[1]-times[0])/24; a=max(0,times[0]-24*b)
print('CALIB_JSON '+json.dumps([a,b]),flush=True)
