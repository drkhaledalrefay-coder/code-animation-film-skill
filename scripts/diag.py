"""Light diagnostic: what dominates a frame.  blender -b build/film_v2.blend --python src/diag.py -- OUTDIR FRAME [FRAME..]
Loads once, per frame: prints evaluated look values + sun/camera angle, renders (CPU, 25%) full / sun-only / sky-only, no compositor."""
import bpy, sys, os, math
from mathutils import Vector

a = sys.argv[sys.argv.index('--') + 1:]
out = os.path.abspath(a[0]); frames = [int(x) for x in a[1:]]
os.makedirs(out, exist_ok=True)
sc = bpy.context.scene
bpy.context.preferences.addons['cycles'].preferences.compute_device_type = 'NONE'
sc.cycles.device = 'CPU'; sc.render.threads_mode = 'FIXED'; sc.render.threads = 6
sc.cycles.denoiser = 'OPENIMAGEDENOISE'; sc.cycles.samples = 24
sc.render.resolution_percentage = 25; sc.render.use_compositing = False
sc.render.image_settings.file_format = 'PNG'
lights = [o for o in sc.objects if o.type == 'LIGHT']
bg = next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND')


def mute(ob_or_data, path):
    ad = ob_or_data.animation_data
    if ad and ad.action:
        for fc in getattr(ad.action, 'fcurves', []) or []:
            if fc.data_path == path:
                fc.mute = True


for fr in frames:
    sc.frame_set(fr)
    cam = sc.camera
    sun = bpy.data.objects['SUN']
    sdir = sun.matrix_world.to_3x3() @ Vector((0, 0, -1))          # light travel direction
    cdir = cam.matrix_world.to_3x3() @ Vector((0, 0, -1))          # camera view direction
    ang = math.degrees(sdir.angle(cdir))                             # 0 = sun behind camera (front-lit), 180 = backlit
    print(f"DIAG f{fr} cam={cam.name} look={sc.view_settings.look!r} exp={sc.view_settings.exposure:.2f} "
          f"sky_strength={sc.get('sky_strength', 'NA')} storm={sc.get('storm', 'NA')} "
          f"sun_e={sun.data.energy:.2f} sun_elev={90 - math.degrees(sun.rotation_euler[0]):.0f} "
          f"sun_vs_view={ang:.0f}deg  lights={[(l.name, round(l.data.energy, 1), l.hide_render) for l in lights]}", flush=True)
    E = {l.name: l.data.energy for l in lights}
    for l in lights:
        mute(l.data, 'energy')
    for tag in ('full', 'sun', 'sky'):
        for l in lights:
            l.data.energy = 0.0 if tag == 'sky' else (E[l.name] if (tag == 'full' or l.name == 'SUN') else 0.0)
        # sky term: world shader strength is driven by a view-layer attribute -> scale the background node instead
        bg.inputs['Strength'].default_value = 1.0
        if tag == 'sun':
            sc.world.cycles_visibility.diffuse = False; sc.world.cycles_visibility.glossy = False
        else:
            sc.world.cycles_visibility.diffuse = True; sc.world.cycles_visibility.glossy = True
        sc.render.filepath = os.path.join(out, f"f{fr:04d}_{tag}.png")
        bpy.ops.render.render(write_still=True)
        print("DIAG wrote", tag, flush=True)
print("DIAG DONE")
