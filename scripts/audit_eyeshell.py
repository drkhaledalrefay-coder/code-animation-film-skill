"""Eye vs shell intersection audit.  blender -b X.blend --python src/audit_eyeshell.py -- STEP [a-b]"""
import bpy, sys
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector
av = sys.argv[sys.argv.index('--') + 1:]
step = int(av[0]); a, b = (map(int, av[1].split('-')) if len(av) > 1 else (1, 480))
sc = bpy.context.scene
shell = bpy.data.objects['PIP_shell']; eyes = [bpy.data.objects[f'PIP_eye{t}'] for t in 'LR']
worst = []
bad_frames = 0
for fr in range(a, b + 1, step):
    sc.frame_set(fr); dg = bpy.context.evaluated_depsgraph_get()
    ts = BVHTree.FromObject(shell.evaluated_get(dg), dg)
    Ms = shell.matrix_world; Mi = Ms.inverted()
    out = []
    for e in eyes:
        ee = e.evaluated_get(dg); me = ee.to_mesh(); M = e.matrix_world
        depth = 0.0; clr = 9.0
        for v in list(me.vertices)[::3]:
            p = Mi @ (M @ v.co)
            loc, nrm, idx, d = ts.find_nearest(p)
            if loc is None: continue
            s = (p - loc).dot(nrm)
            if s < 0: depth = max(depth, d)
            else: clr = min(clr, d)
        ee.to_mesh_clear()
        out.append((depth, clr))
    if any(x[0] > 0.001 for x in out): bad_frames += 1
    print(f"ES f{fr:04d} L_in={out[0][0]:.3f} L_clear={out[0][1]:.3f} R_in={out[1][0]:.3f} R_clear={out[1][1]:.3f}", flush=True)
print(f"AUDIT EYESHELL SUMMARY bad frames: {bad_frames}", flush=True)
