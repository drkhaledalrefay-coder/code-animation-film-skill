"""Assemble PIP: body mesh + rig + weights, shell, eyes, lids, materials."""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix, Euler
import snail
from nodes import NT, principled

EYE_R = 0.25
SHELL_ROT = math.radians(200)


def link(ob, coll):
    coll.objects.link(ob)
    return ob


# ---------------------------------------------------------------- materials
def mat_body():
    m = bpy.data.materials.new("PIP_skin")
    nt = NT(m)
    tc = nt.n('ShaderNodeTexCoord')
    obj = tc.outputs['Object']
    ps = nt.attr('ps').outputs['Fac']
    pv = nt.attr('pv').outputs['Fac']
    # top/bottom: world-ish up of object normal
    sep = nt.n('ShaderNodeSeparateXYZ'); nt.link(nt.n('ShaderNodeNewGeometry').outputs['Normal'], sep.inputs[0])
    upness = nt.maprange(sep.outputs['Z'], -0.6, 0.8)
    mott = nt.noise(obj, 6.0, 6, 0.6)
    mott2 = nt.noise(obj, 22.0, 4, 0.5)
    base_top = nt.ramp(mott.outputs['Fac'], [(0.35, (0.80, 0.24, 0.15, 1)), (0.55, (0.92, 0.32, 0.20, 1)), (0.75, (1.0, 0.42, 0.28, 1))])  # look3b peach (linear)
    base_bot = (1.0, 0.50, 0.34, 1)  # look3b
    col = nt.mix(upness, base_bot, base_top)
    freck = nt.maprange(mott2.outputs['Fac'], 0.62, 0.72)
    col = nt.mix(nt.math('MULTIPLY', freck, 0.25), col, (0.70, 0.38, 0.32, 1))  # look3
    # cheeks: warm blush on the head front
    dv = nt.math('SUBTRACT', pv, 0.75)
    cheek_d = nt.math('ADD', nt.math('POWER', nt.math('SUBTRACT', nt.math('ABSOLUTE', dv), 0.11), 2.0),
                      nt.math('POWER', nt.math('SUBTRACT', ps, 0.80), 2.0))
    cheek = nt.maprange(cheek_d, 0.0, 0.005, 0.70, 0.0, 'SMOOTHSTEP')
    col = nt.mix(cheek, col, (0.95, 0.52, 0.45, 1))
    # mouth: a curved crease on the face, smile amount from object property
    smile = nt.attr('["smile"]', 'OBJECT').outputs['Fac']
    open_ = nt.attr('["mouth_open"]', 'OBJECT').outputs['Fac']
    curve = nt.math('ADD', 0.86, nt.math('MULTIPLY', nt.math('MULTIPLY', dv, dv), nt.math('MULTIPLY', smile, 9.0)))
    dist = nt.math('ABSOLUTE', nt.math('SUBTRACT', ps, curve))
    span = nt.maprange(nt.math('ABSOLUTE', dv), 0.030, 0.050, 1.0, 0.0, 'SMOOTHSTEP')
    width = nt.math('ADD', 0.0035, nt.math('MULTIPLY', nt.math('MULTIPLY', open_, nt.maprange(nt.math('ABSOLUTE', dv), 0.0, 0.04, 1.0, 0.0, 'SMOOTHSTEP')), 0.010))
    mouth = nt.math('MULTIPLY', nt.maprange(nt.math('DIVIDE', dist, width), 0.6, 1.0, 1.0, 0.0, 'SMOOTHSTEP'), span)
    col = nt.mix(mouth, col, (0.22, 0.07, 0.08, 1))
    # skin bump: tubercles + fine grain + mouth crease
    wob = nt.vmath('ADD', obj, nt.vmath('MULTIPLY', nt.noise(obj, 5.0, 2).outputs['Color'], (0.12, 0.12, 0.12)))
    vor = nt.voronoi(wob, 11.0, 'DISTANCE_TO_EDGE', rand=0.9)
    grooves = nt.maprange(vor.outputs['Distance'], 0.0, 0.14, 0.35, 1.0, 'SMOOTHSTEP')
    grain = nt.noise(obj, 90.0, 3, 0.5).outputs['Fac']
    h = nt.math('ADD', nt.math('MULTIPLY', grooves, upness), nt.math('MULTIPLY', grain, 0.25))
    h = nt.math('SUBTRACT', h, nt.math('MULTIPLY', mouth, 1.6))
    bump = nt.n('ShaderNodeBump', Strength=0.16, Distance=0.01)
    nt.link(h, bump.inputs['Height'])
    wet = nt.attr('wet', 'VIEW_LAYER').outputs['Fac']
    p = principled(nt, **{'Base Color': col, 'Roughness': 0.36, 'Subsurface Weight': 0.5,
                          'Subsurface Radius': (1.0, 0.40, 0.22), 'Subsurface Scale': 0.06,
                          'Coat Weight': nt.math('ADD', 0.55, nt.math('MULTIPLY', wet, 0.4)),
                          'Coat Roughness': nt.math('SUBTRACT', 0.16, nt.math('MULTIPLY', wet, 0.1)),
                          'Normal': bump.outputs['Normal'],
                          'Specular IOR Level': 0.5})
    p.subsurface_method = 'RANDOM_WALK_SKIN'
    nt.out(p)
    return m


def mat_shell():
    m = bpy.data.materials.new("PIP_shell")
    nt = NT(m)
    uvn = nt.n('ShaderNodeUVMap', _uv_map='shellUV')
    sep = nt.n('ShaderNodeSeparateXYZ'); nt.link(uvn.outputs['UV'], sep.inputs[0])
    u, v = sep.outputs['X'], sep.outputs['Y']
    obj = nt.n('ShaderNodeTexCoord').outputs['Object']
    # spiral bands follow the whorl (function of v around the tube)
    warp = nt.noise(obj, 3.0, 3).outputs['Fac']
    vv = nt.math('ADD', v, nt.math('MULTIPLY', nt.math('SUBTRACT', warp, 0.5), 0.04))
    def cyc(c):
        d = nt.math('SUBTRACT', nt.math('FLOORED_MODULO', nt.math('ADD', nt.math('SUBTRACT', vv, c), 0.5), 1.0), 0.5)
        return nt.math('ABSOLUTE', d)
    band1 = nt.maprange(cyc(0.0), 0.056, 0.096, 1, 0, 'SMOOTHSTEP')
    band2 = nt.math('MAXIMUM', nt.maprange(cyc(0.13), 0.0192, 0.0384, 1, 0, 'SMOOTHSTEP'), nt.maprange(cyc(0.87), 0.0192, 0.0384, 1, 0, 'SMOOTHSTEP'))
    band3 = nt.math('MAXIMUM', nt.maprange(cyc(0.24), 0.0128, 0.0256, 1, 0, 'SMOOTHSTEP'), nt.maprange(cyc(0.76), 0.0128, 0.0256, 1, 0, 'SMOOTHSTEP'))
    bands = nt.math('MAXIMUM', band1, nt.math('MAXIMUM', band2, band3))
    # growth lines across the whorl: many fine ridges along u
    gl = nt.n('ShaderNodeTexWave', _wave_type='BANDS', _bands_direction='X', _wave_profile='SAW')
    nt.link(uvn.outputs['UV'], gl.inputs['Vector'])
    gl.inputs['Scale'].default_value = 170.0
    gl.inputs['Distortion'].default_value = 2.5
    gl.inputs['Detail'].default_value = 2.0
    flame = nt.noise(None, 1.0, 2)
    nt.link(nt.vmath('MULTIPLY', obj, (2.0, 8.0, 2.0)), flame.inputs['Vector'])
    base = nt.ramp(nt.noise(obj, 4.0, 5).outputs['Fac'],
                   [(0.3, (0.62, 0.26, 0.04, 1)), (0.55, (0.90, 0.50, 0.10, 1)), (0.75, (1.0, 0.70, 0.25, 1))])  # look3
    base = nt.mix(nt.maprange(flame.outputs['Fac'], 0.5, 0.65, 0, 0.45), base, (0.48, 0.25, 0.10, 1))
    col = nt.mix(nt.math('MULTIPLY', bands, 0.95), base, (0.06, 0.02, 0.005, 1))  # look3
    apex = nt.maprange(u, 0.0, 0.30, 0.35, 0.0)            # older whorls paler/worn
    col = nt.mix(nt.math('MULTIPLY', apex, 0.12 / 0.35), col, (0.78, 0.70, 0.60, 1))  # look3
    lip = nt.maprange(u, 0.975, 0.995, 0.0, 0.85, 'SMOOTHSTEP')
    col = nt.mix(lip, col, (0.80, 0.62, 0.42, 1))
    # wet patch (empty "WET_SHELL" drives a sphere of wetness) + global wetness
    wtc = nt.n('ShaderNodeTexCoord')
    wo = bpy.data.objects.get('WET_SHELL')
    if wo is not None:
        wtc.object = wo
    wl = nt.vmath('LENGTH', wtc.outputs['Object'])
    wn = nt.noise(obj, 9.0, 4).outputs['Fac']
    wpatch = nt.maprange(nt.math('ADD', wl, nt.math('MULTIPLY', wn, 0.5)), 0.85, 1.05, 1.0, 0.0, 'SMOOTHSTEP')
    wet = nt.math('MAXIMUM', wpatch, nt.attr('wet', 'VIEW_LAYER').outputs['Fac'], clamp=True)
    col = nt.mix(nt.math('MULTIPLY', wet, 0.45), col, nt.mix(1.0, col, (0.0, 0.0, 0.0, 1), blend='MULTIPLY'))
    col = nt.mix(nt.math('MULTIPLY', wet, 0.35), col, (0.05, 0.02, 0.01, 1))
    rough = nt.mix(wet, nt.maprange(gl.outputs['Fac'], 0, 1, 0.28, 0.45), 0.06, 'FLOAT')
    hgt = nt.math('ADD', nt.math('MULTIPLY', gl.outputs['Fac'], 1.0), nt.math('MULTIPLY', nt.noise(obj, 40.0, 3).outputs['Fac'], 0.5))
    bump = nt.n('ShaderNodeBump', Strength=0.28, Distance=0.01)
    nt.link(hgt, bump.inputs['Height'])
    p = principled(nt, **{'Base Color': col, 'Roughness': rough, 'Subsurface Weight': 0.35,
                          'Subsurface Radius': (1.0, 0.55, 0.25), 'Subsurface Scale': 0.08,
                          'Coat Weight': nt.math('ADD', 0.35, nt.math('MULTIPLY', wet, 0.65)),
                          'Coat Roughness': nt.mix(wet, 0.22, 0.03, 'FLOAT'),
                          'Normal': bump.outputs['Normal']})
    nt.out(p)
    return m


def mat_eye():
    m = bpy.data.materials.new("PIP_eye")
    nt = NT(m)
    obj = nt.n('ShaderNodeTexCoord').outputs['Object']
    sep = nt.n('ShaderNodeSeparateXYZ'); nt.link(obj, sep.inputs[0])
    ln = nt.vmath('LENGTH', obj)
    cosang = nt.math('DIVIDE', sep.outputs['X'], ln)
    ang = nt.math('ARCCOSINE', cosang)                    # 0 at the pupil centre (+x)
    pupil_r = nt.math('MULTIPLY', nt.attr('["pupil"]', 'OBJECT').outputs['Fac'], 1.4)   # radians, scaled with the iris
    iris_r = 0.62  # look3
    az = nt.math('ARCTAN2', sep.outputs['Z'], sep.outputs['Y'])
    streak = nt.noise(None, 1.0, 3)
    comb = nt.n('ShaderNodeCombineXYZ')
    nt.link(nt.math('MULTIPLY', az, 3.0), comb.inputs['X']); nt.link(nt.math('MULTIPLY', ang, 14.0), comb.inputs['Y'])
    nt.link(comb.outputs['Vector'], streak.inputs['Vector'])
    streak.inputs['Scale'].default_value = 2.5
    r01 = nt.math('DIVIDE', ang, iris_r)
    iris = nt.ramp(r01, [(0.0, (1.0, 0.78, 0.25, 1)), (0.40, (0.92, 0.50, 0.10, 1)), (0.78, (0.52, 0.24, 0.05, 1)), (0.93, (0.10, 0.05, 0.02, 1)), (1.0, (0.03, 0.02, 0.015, 1))])
    iris = nt.mix(nt.maprange(streak.outputs['Fac'], 0.35, 0.75, 0.35, 0.0), iris, (0.95, 0.75, 0.35, 1))
    sclera = nt.ramp(ang, [(0.9, (0.95, 0.95, 0.93, 1)), (2.4, (0.95, 0.95, 0.93, 1))])  # look3
    in_iris = nt.maprange(ang, iris_r - 0.03, iris_r + 0.02, 1.0, 0.0, 'SMOOTHSTEP')
    col = nt.mix(in_iris, sclera, iris)
    in_pupil = nt.maprange(nt.math('SUBTRACT', ang, pupil_r), -0.02, 0.02, 1.0, 0.0, 'SMOOTHSTEP')
    col = nt.mix(in_pupil, col, (0.006, 0.005, 0.005, 1))
    p = principled(nt, **{'Base Color': col, 'Roughness': 0.35,
                          'Subsurface Weight': nt.math('MULTIPLY', nt.math('SUBTRACT', 1.0, in_iris), 0.6),
                          'Subsurface Radius': (1.0, 0.3, 0.2), 'Subsurface Scale': 0.03,
                          'Coat Weight': 1.0, 'Coat Roughness': 0.02, 'Coat IOR': 1.4})
    nt.out(p)
    return m


# ---------------------------------------------------------------- build
def build(coll):
    v, f, us, uvv, sq, (P, T, N) = snail.build_body()
    stalks = snail.add_stalks(v, f, us, uvv, sq)
    me = snail.make_mesh("PIP_body", v, f)
    for nm, arr in (("ps", us), ("pv", uvv)):
        a = me.attributes.new(nm, 'FLOAT', 'POINT')
        a.data.foreach_set('value', np.asarray(arr, np.float32))
    body = link(bpy.data.objects.new("PIP_body", me), coll)
    body["smile"] = 0.0
    body["mouth_open"] = 0.0
    body.data.materials.append(mat_body())

    # ---- rig
    arm = bpy.data.armatures.new("PIP_rig")
    rig = link(bpy.data.objects.new("PIP_rig", arm), coll)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones
    root = eb.new("root"); root.head = (0, 0, 0); root.tail = (0, 0, 0.5)
    spine_idx = [0, 5, 10, 14, 18, 21, 25]
    prev = root
    for j in range(len(spine_idx) - 1):
        b = eb.new(f"S{j}")
        b.head = Vector(P[spine_idx[j]]); b.tail = Vector(P[spine_idx[j + 1]])
        b.parent = prev
        b.use_connect = j > 0
        prev = b
    head_bone = prev.name
    for side, tag in ((+1, "L"), (-1, "R")):
        path = stalks[side]['path']
        ids = [0, 2, 5, 7]
        pb = eb[head_bone]
        for j in range(3):
            b = eb.new(f"{tag}{j}")
            b.head = Vector(path[ids[j]]); b.tail = Vector(path[ids[j + 1]])
            b.parent = pb; b.use_connect = j > 0
            pb = b
        # eye bone: from tip, pointing forward
        e = eb.new(f"{tag}eye")
        tip = Vector(path[-1]) + Vector(stalks[side]['dir']) * (EYE_R * 0.55)
        e.head = tip; e.tail = tip + Vector((0.3, 0, 0))
        e.parent = pb
    bpy.ops.object.mode_set(mode='OBJECT')
    for pbn in rig.pose.bones:
        pbn.rotation_mode = 'QUATERNION'

    # ---- weights (analytic, smooth tents along the spine / stalks)
    centers = [(spine_idx[j] + spine_idx[j + 1]) / 2 / (snail.NR - 1) for j in range(len(spine_idx) - 1)]
    groups = {}
    for j in range(len(centers)):
        groups[f"S{j}"] = body.vertex_groups.new(name=f"S{j}")
    for tag in "LR":
        for j in range(3):
            groups[f"{tag}{j}"] = body.vertex_groups.new(name=f"{tag}{j}")

    def tent(s, cs):
        w = np.zeros(len(cs))
        if s <= cs[0]:
            w[0] = 1; return w
        if s >= cs[-1]:
            w[-1] = 1; return w
        for j in range(len(cs) - 1):
            if cs[j] <= s <= cs[j + 1]:
                t = (s - cs[j]) / (cs[j + 1] - cs[j])
                t = t * t * (3 - 2 * t)
                w[j] = 1 - t; w[j + 1] = t
        return w

    stalk_vert = {}
    for side, tag in ((+1, "L"), (-1, "R")):
        for k, ring in enumerate(stalks[side]['rings']):
            if k == 0:
                continue
            for vi in ring:
                stalk_vert[vi] = (tag, k / snail.STALK_SEG)
    for vi in range(len(v)):
        if vi in stalk_vert:
            tag, t = stalk_vert[vi]
            w = tent(t, [0.12, 0.5, 0.88])
            for j in range(3):
                if w[j] > 1e-4:
                    groups[f"{tag}{j}"].add([vi], float(w[j]), 'REPLACE')
        else:
            s = min(us[vi], 1.0)
            w = tent(s, centers)
            for j in range(len(centers)):
                if w[j] > 1e-4:
                    groups[f"S{j}"].add([vi], float(w[j]), 'REPLACE')
    body.parent = rig
    mod = body.modifiers.new("arm", 'ARMATURE'); mod.object = rig
    sub = body.modifiers.new("sub", 'SUBSURF'); sub.levels = 2; sub.render_levels = 3

    # ---- shell: aperture pointing forward at the bottom, sitting on the back
    sv, sf, suv, ap = snail.shell_mesh()
    sm = snail.make_mesh("PIP_shell", sv, sf)
    uvl = sm.uv_layers.new(name="shellUV")
    for poly in sm.polygons:
        for li in poly.loop_indices:
            vi = sm.loops[li].vertex_index
            uvl.data[li].uv = suv[vi]
    shell = link(bpy.data.objects.new("PIP_shell", sm), coll)
    sol = shell.modifiers.new("solid", 'SOLIDIFY'); sol.thickness = 0.035; sol.offset = -1
    ss = shell.modifiers.new("sub", 'SUBSURF'); ss.levels = 1; ss.render_levels = 2
    SC = 1.32
    Rm = Euler((math.radians(-4), SHELL_ROT, math.radians(3))).to_matrix().to_4x4() @ Matrix.Scale(SC, 4)
    pts = np.array([Rm @ Vector(p) for p in sv])
    # sit the shell on the back: lowest shell point over the foot at x~-0.15 lands at z~0.40
    off = Vector((0.18 - pts[:, 0].mean(), -0.02 - pts[:, 1].mean(), 0.38 - pts[:, 2].min()))
    W = Matrix.Translation(off) @ Rm
    parent_to_bone(shell, rig, "S2", W)
    shell.data.materials.append(mat_shell())
    # mantle: soft skin plug filling the aperture so the shell never looks hollow
    bpy.context.view_layer.update()
    nv = 28
    last = np.array([shell.matrix_world @ Vector(sv[i]) for i in range(len(sv) - nv, len(sv))])
    prevr = np.array([shell.matrix_world @ Vector(sv[i]) for i in range(len(sv) - 2 * nv, len(sv) - nv)])
    c = last.mean(0); nrm = c - prevr.mean(0); nrm /= np.linalg.norm(nrm)
    rad = np.linalg.norm(last - c, axis=1).mean()
    mantle = snail.quad_sphere("PIP_mantle", 1.0, 3)
    bpy.context.collection.objects.unlink(mantle); coll.objects.link(mantle)
    mantle.data.materials.append(body.data.materials[0])
    mantle.modifiers.new("sub", 'SUBSURF').levels = 2
    rot = Vector((0, 0, 1)).rotation_difference(Vector(nrm)).to_matrix().to_4x4()
    Wm = Matrix.Translation(Vector(c) - Vector(nrm) * rad * 0.18) @ rot @ Matrix.Diagonal((rad * 0.93, rad * 0.93, rad * 0.42, 1))
    parent_to_bone(mantle, rig, "S2", Wm)
    # ---- tuck shape key (snail withdrawn into its shell): everything collapses into the aperture
    body.shape_key_add(name="Basis")
    tuck = body.shape_key_add(name="tuck"); tuck.value = 0.0
    A = np.array(c) - nrm * rad * 0.55
    for i, kv in enumerate(tuck.data):
        p = np.array(kv.co)
        s_ = us[i] if i < len(us) else 1.0
        w = 1.0 - min(max((s_ - 0.42) / 0.20, 0.0), 1.0)      # foot only; neck/head retract via the rig
        w = w * w * (3 - 2 * w)
        q = A + (p - A) * np.array([0.06, 0.26, 0.10])   # v2: foot fully inside the shell when sealed
        kv.co = Vector(p + (q - p) * w)

    # ---- eyes + lids parented to eye bones
    eye_m = mat_eye()
    eyes = {}
    for tag in "LR":
        eb_ = rig.data.bones[f"{tag}eye"]
        ctr = rig.matrix_world @ eb_.head_local
        eye = snail.quad_sphere(f"PIP_eye{tag}", EYE_R, 4)
        bpy.context.collection.objects.unlink(eye); coll.objects.link(eye)
        eye["pupil"] = 0.26
        eye.data.materials.append(eye_m)
        eye.modifiers.new("sub", 'SUBSURF').levels = 1
        parent_to_bone(eye, rig, f"{tag}eye", ctr)
        eye.rotation_mode = 'QUATERNION'
        lid = make_lid(f"PIP_lid{tag}", EYE_R * 1.035)
        coll.objects.link(lid)
        lid.data.materials.append(body.data.materials[0])
        parent_to_bone(lid, rig, f"{tag}eye", ctr)
        lid.rotation_mode = 'XYZ'
        low = make_lid(f"PIP_low{tag}", EYE_R * 1.03, top=False)
        coll.objects.link(low)
        low.data.materials.append(body.data.materials[0])
        parent_to_bone(low, rig, f"{tag}eye", ctr)
        low.rotation_mode = 'XYZ'
        eyes[tag] = dict(eye=eye, lid=lid, low=low)
    return dict(body=body, rig=rig, shell=shell, eyes=eyes, stalks=stalks, mantle=mantle)


def parent_to_bone(ob, rig, bone, world):
    """Bone-parent keeping a world placement; afterwards loc/rot are local offsets (identity at rest)."""
    if not isinstance(world, Matrix):
        world = Matrix.Translation(world)
    ob.parent = rig; ob.parent_type = 'BONE'; ob.parent_bone = bone
    bpy.context.view_layer.update()
    pb = rig.pose.bones[bone]
    tail = rig.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.length, 0))
    ob.matrix_parent_inverse = tail.inverted() @ world
    ob.location = (0, 0, 0); ob.rotation_euler = (0, 0, 0); ob.scale = (1, 1, 1)


def make_lid(name, r, top=True, segs=48, rings=20):
    """Spherical cap 'visor' around +z (top lid) or -z (lower lid); thickness via solidify.
    Open/close by rotating around local y."""
    import bmesh
    me = bpy.data.meshes.new(name)
    verts, faces = [], []
    max_pol = math.radians(100 if top else 55)
    for i in range(rings + 1):
        pol = max_pol * i / rings
        for j in range(segs):
            az = 2 * math.pi * j / segs
            x = math.sin(pol) * math.cos(az); y = math.sin(pol) * math.sin(az); z = math.cos(pol)
            verts.append((x * r, y * r, (z if top else -z) * r))
    # pole: collapse first ring
    pole = len(verts); verts.append((0, 0, r if top else -r))
    for i in range(rings):
        for j in range(segs):
            a = i * segs + j; b = i * segs + (j + 1) % segs
            q = (a, b, b + segs, a + segs)
            faces.append(q if top else q[::-1])
    me.from_pydata(verts, [], faces)
    # weld the zero-radius first ring to the pole
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    s = ob.modifiers.new("solid", 'SOLIDIFY'); s.thickness = r * 0.07; s.offset = 1
    s.use_rim = True
    ob.modifiers.new("sub", 'SUBSURF').levels = 2
    return ob
