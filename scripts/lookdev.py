import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from mathutils import Vector
import character

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc["wet"] = 0.0
coll = sc.collection
we = bpy.data.objects.new("WET_SHELL", None); coll.objects.link(we); we.scale = (0.001,) * 3
pip = character.build(coll)
view = sys.argv[-1]
for t in 'LR':
    pip['eyes'][t]['lid'].rotation_euler = (0, math.radians(-38), 0)
    pip['eyes'][t]['low'].rotation_euler = (0, math.radians(18), 0)
pip['body']['smile'] = 0.6


def look(cam, target):
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); coll.objects.link(cam); sc.camera = cam
P = {"front": ((6.2, -3.4, 1.7), (0.6, 0, 1.0), 50), "side": ((0.3, -8.5, 1.4), (0.1, 0, 0.9), 45),
     "face": ((4.0, -1.0, 1.65), (1.45, 0, 1.55), 70), "back": ((-6, 3.5, 2.8), (0, 0, 1), 45)}[view]
cam.location = P[0]; look(cam, P[1]); cam.data.lens = P[2]
g = bpy.data.objects.new("ground", bpy.data.meshes.new("g")); coll.objects.link(g)
g.data.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
gm = bpy.data.materials.new("gm"); gm.use_nodes = True
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.35, 0.3, 0.25, 1)
g.data.materials.append(gm)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); coll.objects.link(sun)
sun.rotation_euler = (math.radians(50), 0, math.radians(30)); sun.data.energy = 3; sun.data.angle = math.radians(3)
rim = bpy.data.objects.new("rim", bpy.data.lights.new("rim", "AREA")); coll.objects.link(rim)
rim.location = (-3, 3, 4); look(rim, (0.5, 0, 1)); rim.data.energy = 300; rim.data.size = 2
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.45, 0.55, 0.7, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.8
sc.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'; prefs.get_devices()
for d in prefs.devices:
    d.use = d.type == 'OPTIX'
sc.cycles.device = 'GPU'
sc.cycles.samples = 96
sc.cycles.use_denoising = True
sc.view_settings.view_transform = 'AgX'
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.render.filepath = os.path.join(os.path.dirname(__file__), "..", "build", f"look_{view}.png")
bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.dirname(__file__), "..", "build", "lookdev.blend"))
