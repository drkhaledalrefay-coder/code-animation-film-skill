"""Geometry audit per frame: sole contact, ground penetration, clover/eye/body intersections.
blender -b build/film.blend --python src/audit.py -- STEP"""
import bpy, sys, os
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector

step = int(sys.argv[sys.argv.index('--') + 1]) if '--' in sys.argv else 4
sc = bpy.context.scene
soil = bpy.data.objects['SOIL']
xs = None


def world_co(ob, dg):
    e = ob.evaluated_get(dg); me = e.to_mesh()
    co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    M = np.array(ob.matrix_world)
    co = co @ M[:3, :3].T + M[:3, 3]
    e.to_mesh_clear()
    return co


def bvh(ob, dg):
    e = ob.evaluated_get(dg)
    t = BVHTree.FromObject(e, dg)
    return t


dg = bpy.context.evaluated_depsgraph_get()
# soil height sampler from evaluated soil mesh (static)
sco = world_co(soil, dg)
n = int(round(np.sqrt(len(sco))))
SX = sco[:, 0].reshape(n, n)[:, 0]; SY = sco[:, 1].reshape(n, n)[0, :]; SZ = sco[:, 2].reshape(n, n)


def gz(p):
    i = np.clip(np.searchsorted(SX, p[:, 0]), 1, n - 1); j = np.clip(np.searchsorted(SY, p[:, 1]), 1, n - 1)
    return SZ[i, j]

body = bpy.data.objects['PIP_body']; shell = bpy.data.objects['PIP_shell']
clov = [o for o in bpy.data.objects if o.name.startswith('clover')]
eyes = [bpy.data.objects[f'PIP_eye{t}'] for t in 'LR']
rows = []
for fr in range(sc.frame_start, sc.frame_end + 1, step):
    sc.frame_set(fr); dg = bpy.context.evaluated_depsgraph_get()
    bc = world_co(body, dg)
    pen = (gz(bc) - bc[:, 2]).max()                     # >0 = body below ground
    sole = bc[bc[:, 2] < bc[:, 2].min() + 0.03]
    gap = (sole[:, 2] - gz(sole)).min()                  # lowest sole point above ground
    shc = world_co(shell, dg)
    spen = (gz(shc) - shc[:, 2]).max()
    tb = bvh(body, dg)
    hits = 0
    for c in clov:
        cc = world_co(c, dg)
        for p in cc[::7]:
            loc, nrm, idx, d = tb.find_nearest(Vector(p))
            if loc is not None and (Vector(p) - loc).dot(nrm) < 0 and d < 0.3:
                hits += 1
    eyein = 0
    for e in eyes:
        ec = world_co(e, dg)
        ctr = Vector(e.matrix_world.translation); er = (Vector(ec[0]) - ctr).length
        for p in ec[::25]:
            loc, nrm, idx, d = tb.find_nearest(Vector(p))
            # seated in its own stalk tip (socket) is by design; flag only body parts away from the socket
            if loc is not None and (Vector(p) - loc).dot(nrm) < -0.01 and (loc - ctr).length > 1.6 * er:
                eyein += 1
    rows.append((fr, pen, gap, spen, hits, eyein))
    print(f"AUDIT f{fr:04d} body_pen={pen:+.3f} sole_gap={gap:+.3f} shell_pen={spen:+.3f} clover_in_body={hits} eye_in_body={eyein}", flush=True)
r = np.array(rows)
print("AUDIT SUMMARY max body_pen %.3f  max |sole_gap| %.3f  max shell_pen %.3f  clover hits %d  eye-in-body frames %d" %
      (r[:, 1].max(), np.abs(r[:, 2]).max(), r[:, 3].max(), r[:, 4].sum(), (r[:, 5] > 0).sum()))
bad = int(np.sum((r[:, 1] > 0.01) | (np.abs(r[:, 2]) > 0.05) | (r[:, 3] > 0.01) | (r[:, 4] > 0) | (r[:, 5] > 0)))
print(f"AUDIT SUMMARY bad frames: {bad}", flush=True)
