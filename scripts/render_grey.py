"""Grey clay previz of the whole film (same animation, cameras, cuts) for review and as a Seedance video reference.
blender -b build/film.blend --python src/render_grey.py -- OUTDIR [WIDTH] [FRAMES a-b]
Everything clay grey except the eyes (pupils carry the acting) and the hero drops; no particle rain, no haze."""
import bpy, sys, os, time

argv = sys.argv[sys.argv.index('--') + 1:]
out = os.path.abspath(argv[0]); W = int(argv[1]) if len(argv) > 1 else 1280
a, b = (map(int, argv[2].split('-')) if len(argv) > 2 else (1, 480))
os.makedirs(out, exist_ok=True)
sc = bpy.context.scene


def clay(name, rgb, rough=0.55):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (*rgb, 1)
    p.inputs['Roughness'].default_value = rough
    return m


C_CHAR = clay("clay_char", (0.62, 0.62, 0.62), 0.45)   # snail: slightly lighter so it reads off the ground
C_SHELL = clay("clay_shell", (0.46, 0.46, 0.46), 0.4)
C_SET = clay("clay_set", (0.30, 0.30, 0.30), 0.8)
C_PLANT = clay("clay_plant", (0.40, 0.40, 0.40), 0.7)
keep = ("PIP_eye", "water", "drop")
for ob in bpy.data.objects:
    if ob.type != 'MESH':
        continue
    n = ob.name.lower()
    if n.startswith("rain") or n.startswith("splashes") or n.startswith("dust"):
        for md in ob.modifiers:
            if md.type == 'PARTICLE_SYSTEM':
                md.show_render = False
        continue
    if "cloud" in n or "sundisc" in n:
        ob.hide_render = True
        continue
    for i, slot in enumerate(ob.material_slots):
        mn = (slot.material.name if slot.material else "").lower()
        if any(k.lower() in mn or k.lower() in n for k in keep):
            continue
        if n.startswith("pip_shell"):
            m = C_SHELL
        elif n.startswith("pip"):
            m = C_CHAR
        elif any(k in n for k in ("clover", "grass", "flower", "leaf")):
            m = C_PLANT
        else:
            m = C_SET
        slot.link = 'OBJECT'; ob.material_slots[i].material = m

# plain studio world, no compositor haze
wd = bpy.data.worlds.new("grey_world"); wd.use_nodes = True
bg = next(n for n in wd.node_tree.nodes if n.type == 'BACKGROUND')
bg.inputs[0].default_value = (0.55, 0.57, 0.6, 1); bg.inputs[1].default_value = 0.6
sc.world = wd
sc.render.use_compositing = False
sc.view_settings.look = 'None'; sc.view_settings.exposure = -0.5
for ob in bpy.data.objects:
    if ob.type == 'LIGHT':
        ob.data.energy = ob.data.energy  # keep the shot lights (key/fill/rim timing stays readable)
try:
    sc.render.engine = 'BLENDER_EEVEE'
except TypeError:
    sc.render.engine = 'BLENDER_EEVEE_NEXT'
sc.eevee.taa_render_samples = 16
sc.render.resolution_x = W; sc.render.resolution_y = W * 9 // 16; sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.render.use_motion_blur = False
for c in [o for o in bpy.data.objects if o.type == 'CAMERA']:
    c.data.dof.use_dof = False          # Seedance needs crisp shapes, not macro blur
print("GREY particles off:", [o.name for o in bpy.data.objects if any(m.type == 'PARTICLE_SYSTEM' and not m.show_render for m in o.modifiers)], flush=True)
for f in range(a, b + 1):
    p = os.path.join(out, f"f{f:04d}.png")
    if os.path.exists(p):
        continue
    t = time.time(); sc.frame_set(f); sc.render.filepath = p
    bpy.ops.render.render(write_still=True)
    print(f"GREY {f} {time.time() - t:.1f}s", flush=True)
print("GREY DONE", flush=True)
