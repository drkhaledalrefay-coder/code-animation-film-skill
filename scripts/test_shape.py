import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(__file__))
import importlib, snail
importlib.reload(snail)
import numpy as np

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
v, f, us, uv, sq, _ = snail.build_body()
info = snail.add_stalks(v, f, us, uv, sq)
me = snail.make_mesh("body", v, f)
ob = bpy.data.objects.new("body", me); sc.collection.objects.link(ob)
ob.modifiers.new("sub", "SUBSURF").levels = 3
sv, sf, suv, ap = snail.shell_mesh()
sm = snail.make_mesh("shell", sv, sf)
so = bpy.data.objects.new("shell", sm); sc.collection.objects.link(so)
so.modifiers.new("sub", "SUBSURF").levels = 2
so.location = (-0.3, 0, 1.1)
mat = bpy.data.materials.new("m"); mat.use_nodes = True
ob.data.materials.append(mat); so.data.materials.append(mat)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam)
sc.camera = cam
view = sys.argv[-1]
pos = {"side": (0, -9, 1.0), "front": (8, -3, 2.5), "top": (0.1, -0.1, 9)}[view]
cam.location = pos
d = np.array([0, 0, 0.7]) - np.array(pos)
from mathutils import Vector
cam.rotation_euler = Vector(d).to_track_quat('-Z', 'Y').to_euler()
cam.data.lens = 45
light = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(light)
light.rotation_euler = (0.6, 0.3, 0.8)
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.3, 0.35, 0.4, 1)
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = 'MATCAP'
sc.render.resolution_x, sc.render.resolution_y = 900, 600
sc.render.filepath = os.path.join(os.path.dirname(__file__), "..", "build", f"shape_{view}.png")
bpy.ops.render.render(write_still=True)
