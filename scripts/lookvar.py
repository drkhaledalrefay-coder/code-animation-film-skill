"""Fast look variants in one process (no rebuild).  blender -b BLEND --python src/lookvar.py -- OUTDIR FRAME PCT 'name:k=v,k=v' ...
keys: sun_e, sun_az (deg, absolute), sun_el (deg), fill, rim, sky (scene sky_strength), cloud (0/1 visible), exp, haze (comp amount)
CPU render (GPU stays with the final), compositor on so the frame is judged as it will look."""
import bpy, sys, os, math

a = sys.argv[sys.argv.index('--') + 1:]
out = os.path.abspath(a[0]); fr = int(a[1]); pct = int(a[2]); specs = a[3:]
os.makedirs(out, exist_ok=True)
sc = bpy.context.scene
bpy.context.preferences.addons['cycles'].preferences.compute_device_type = 'NONE'
sc.cycles.device = 'CPU'; sc.render.threads_mode = 'FIXED'; sc.render.threads = 8
sc.cycles.denoiser = 'OPENIMAGEDENOISE'; sc.cycles.samples = 32
sc.render.resolution_percentage = pct
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'


def mute_all(idb):
    # Blender 5 layered actions have no action.fcurves: drop the action, the evaluated values of this frame stay
    ad = getattr(idb, 'animation_data', None)
    if ad and ad.action:
        ad.action = None


sc.frame_set(fr)
O = bpy.data.objects
sun, fill, rim = O['SUN'], O['FILL'], O['RIM']
base = dict(sun_e=sun.data.energy, sun_el=90 - math.degrees(sun.rotation_euler[0]), sun_az=math.degrees(sun.rotation_euler[2]),
            fill=fill.data.energy, rim=rim.data.energy, sky=float(sc.get('sky_strength', 1.0)),
            cloud=0 if O['CLOUD'].hide_render else 1, exp=sc.view_settings.exposure, fstop=sc.camera.data.dof.aperture_fstop)
haze_node = None
ng = sc.compositing_node_group
if ng:
    haze_node = next((n for n in ng.nodes if n.type == 'MATH'), None)
base['haze'] = haze_node.inputs[1].default_value if haze_node else 0
print("LOOKVAR base", {k: round(v, 2) for k, v in base.items()}, flush=True)
for idb in (sun, sun.data, fill.data, rim.data, O['CLOUD'], sc, sc.camera.data):
    mute_all(idb)
if ng:
    mute_all(ng)
for spec in specs:
    name, _, kv = spec.partition(':')
    v = dict(base)
    for p in filter(None, kv.split(',')):
        k, val = p.split('='); v[k] = float(val)
    sun.data.energy = v['sun_e']; fill.data.energy = v['fill']; rim.data.energy = v['rim']
    sun.rotation_euler = (math.radians(90 - v['sun_el']), 0, math.radians(v['sun_az']))
    sc['sky_strength'] = v['sky']; O['CLOUD'].hide_render = v['cloud'] < 0.5
    sc.view_settings.exposure = v['exp']; sc.camera.data.dof.aperture_fstop = v['fstop']
    if haze_node:
        haze_node.inputs[1].default_value = v['haze']
    sc.render.filepath = os.path.join(out, f"f{fr:04d}_{name}.png")
    bpy.ops.render.render(write_still=True)
    print("LOOKVAR wrote", name, {k: round(x, 2) for k, x in v.items()}, flush=True)
print("LOOKVAR DONE")
