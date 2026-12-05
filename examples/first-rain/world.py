"""Garden-floor world: cracked soil, pebbles, clover, dry leaf, background grass, sky + lights."""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix, Euler
from nodes import NT, principled
import snail

RNG = np.random.default_rng(7)


def link(ob, coll):
    coll.objects.link(ob); return ob


# ------------------------------------------------------------ cracked soil heightfield
def voronoi_cracks(X, Y, cell=0.6, seed=3):
    rng = np.random.default_rng(seed)
    gx = np.arange(math.floor(X.min() / cell) - 1, math.ceil(X.max() / cell) + 2)
    gy = np.arange(math.floor(Y.min() / cell) - 1, math.ceil(Y.max() / cell) + 2)
    pts = np.array([((i + rng.uniform(-0.1, 1.1)) * cell, (j + rng.uniform(-0.1, 1.1)) * cell) for i in gx for j in gy for _ in range(1 + (rng.random() < 0.35))])
    q = np.stack([X.ravel(), Y.ravel()], 1)
    d = np.zeros((len(q), 2)); idx = np.zeros((len(q), 2), int)
    for c0 in range(0, len(q), 16000):
        qq = q[c0:c0 + 16000]
        dd = ((qq[:, None, :] - pts[None, :, :]) ** 2).sum(-1)
        ii = np.argpartition(dd, 2, axis=1)[:, :2]
        dv = np.take_along_axis(dd, ii, 1)
        o = np.argsort(dv, 1)
        idx[c0:c0 + 16000] = np.take_along_axis(ii, o, 1)
        d[c0:c0 + 16000] = np.sqrt(np.take_along_axis(dv, o, 1))
    # distance to the bisector between nearest two seeds = true edge distance
    p1, p2 = pts[idx[:, 0]], pts[idx[:, 1]]
    mid = (p1 + p2) / 2; nrm = (p2 - p1); nrm /= np.linalg.norm(nrm, axis=1)[:, None]
    edge = np.abs(np.sum((q - mid) * nrm, 1))
    f1 = d[:, 0]
    return edge.reshape(X.shape), f1.reshape(X.shape), idx[:, 0].reshape(X.shape)


def fbm(X, Y, scale, octaves=4, seed=0):
    rng = np.random.default_rng(seed)
    out = np.zeros_like(X)
    amp = 1.0
    for o in range(octaves):
        kx, ky = rng.normal(size=2) * scale * (2 ** o)
        ph = rng.uniform(0, 2 * math.pi, 3)
        out += amp * (np.sin(X * kx + ph[0]) * np.cos(Y * ky + ph[1]) + np.sin((X + Y) * scale * 2 ** o * 0.7 + ph[2])) * 0.5
        amp *= 0.5
    return out


def soil(coll, half=9.5, res=0.025, center=(0.5, 0.0)):
    n = int(2 * half / res)
    xs = np.linspace(center[0] - half, center[0] + half, n)
    ys = np.linspace(center[1] - half, center[1] + half, n)
    X, Y = np.meshgrid(xs, ys, indexing='ij')
    edge, f1, cid = voronoi_cracks(X, Y)
    crack_w = 0.018 + 0.03 * np.clip(fbm(X, Y, 1.1, 3, 5) * 0.5 + 0.5, 0, 1) ** 2
    crack = np.clip(1 - edge / crack_w, 0, 1) ** 1.5
    # secondary, finer and partial crack network (hierarchy reads as real dried mud, not tiles)
    edge2, _, cid2 = voronoi_cracks(X + fbm(X, Y, 2.0, 2, 4) * 0.08, Y, cell=0.24, seed=8)
    keep2 = (np.random.default_rng(3).random(cid2.max() + 1) < 0.55)[cid2]
    crack2 = np.clip(1 - edge2 / (0.008 + 0.012 * np.clip(fbm(X, Y, 2.3, 2, 6) + 0.5, 0, 1)), 0, 1) * keep2 * 0.6
    crack = np.maximum(crack, crack2)
    # plates curl up slightly at their edges, cell-random tilt
    rng = np.random.default_rng(11)
    tilt = rng.normal(0, 0.008, cid.max() + 1)
    curl = np.clip(1 - edge / 0.22, 0, 1) ** 2 * 0.022
    H = curl + tilt[cid] - crack * 0.075 + fbm(X, Y, 3.0, 4, 2) * 0.006 + fbm(X, Y, 0.35, 3, 9) * 0.05
    # keep the snail's stage level: plate under PIP is flat at z=0
    stage = np.exp(-(((X - 0.4) / 2.6) ** 2 + ((Y) / 0.9) ** 2) ** 2)
    H = H * (1 - stage * 0.85) - stage * 0.0
    H -= H[np.argmin(np.abs(xs - 0.4)), np.argmin(np.abs(ys))]  # z=0 at stage centre
    verts = np.stack([X, Y, H], -1).reshape(-1, 3)
    ii = np.arange(n * n).reshape(n, n)
    a = ii[:-1, :-1].ravel(); b = ii[1:, :-1].ravel(); c = ii[1:, 1:].ravel(); d = ii[:-1, 1:].ravel()
    faces = np.stack([a, b, c, d], 1)
    me = bpy.data.meshes.new("soil")
    me.vertices.add(len(verts)); me.vertices.foreach_set('co', verts.astype(np.float32).ravel())
    me.loops.add(len(faces) * 4); me.loops.foreach_set('vertex_index', faces.astype(np.int32).ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set('loop_start', np.arange(0, len(faces) * 4, 4, dtype=np.int32))
    me.polygons.foreach_set('loop_total', np.full(len(faces), 4, np.int32))
    me.update(); me.validate()
    me.polygons.foreach_set('use_smooth', np.ones(len(faces), bool))
    for nm, arr in (("crack", crack), ("plate", (cid % 97) / 97.0)):
        at = me.attributes.new(nm, 'FLOAT', 'POINT'); at.data.foreach_set('value', arr.astype(np.float32).ravel())
    ob = link(bpy.data.objects.new("SOIL", me), coll)
    ob.data.materials.append(mat_soil())
    ob["heights"] = 0
    soil.H = (xs, ys, H)
    # far ground ring (coarse) beyond the detailed patch
    bpy.ops.mesh.primitive_plane_add(size=120, location=(0, 0, -0.04))
    far = bpy.context.active_object; far.name = "FARGROUND"
    bpy.context.collection.objects.unlink(far); coll.objects.link(far)
    far.data.materials.append(ob.data.materials[0])
    return ob


def ground_z(x, y):
    xs, ys, H = soil.H
    i = np.clip(np.searchsorted(xs, x), 1, len(xs) - 1); j = np.clip(np.searchsorted(ys, y), 1, len(ys) - 1)
    return float(H[i, j])


def mat_soil():
    m = bpy.data.materials.new("soil")
    nt = NT(m)
    obj = nt.n('ShaderNodeTexCoord').outputs['Object']
    crack = nt.attr('crack').outputs['Fac']
    plate = nt.attr('plate').outputs['Fac']
    wet = nt.attr('wet', 'VIEW_LAYER').outputs['Fac']
    patch_tc = nt.n('ShaderNodeTexCoord')
    patch_obj = bpy.data.objects.get('WATER_PATCH')
    if patch_obj is not None:
        patch_tc.object = patch_obj
    patch_dist = nt.vmath('LENGTH', patch_tc.outputs['Object'])
    patch_noise = nt.noise(obj, 5.0, 3).outputs['Fac']
    patch = nt.maprange(nt.math('ADD', patch_dist, nt.math('MULTIPLY', nt.math('SUBTRACT', patch_noise, 0.5), 0.28)), 0.78, 1.22, 1.0, 0.0, 'SMOOTHSTEP')  # look3
    n1 = nt.noise(obj, 2.5, 6, 0.6).outputs['Fac']
    n2 = nt.noise(obj, 30.0, 4, 0.6).outputs['Fac']
    grit = nt.voronoi(obj, 160.0, 'F1')
    dry = nt.ramp(nt.math('ADD', n1, nt.math('MULTIPLY', plate, 0.15)),
                  [(0.30, (0.30, 0.19, 0.11, 1)), (0.55, (0.40, 0.27, 0.16, 1)), (0.80, (0.47, 0.33, 0.21, 1))])
    dry = nt.mix(nt.math('MULTIPLY', n2, 0.35), dry, (0.30, 0.20, 0.12, 1))
    dry = nt.mix(nt.math('MULTIPLY', crack, 0.9), dry, (0.07, 0.045, 0.03, 1))
    wetc = nt.mix(1.0, dry, (0.30, 0.22, 0.16, 1), blend='MULTIPLY')
    col = nt.mix(wet, dry, wetc)
    col = nt.mix(patch, col, nt.vmath('MULTIPLY', col, (0.6, 0.6, 0.6)))  # look3
    puddle = nt.math('MULTIPLY', wet, nt.maprange(crack, 0.25, 0.6))
    rough = nt.mix(wet, nt.maprange(n2, 0, 1, 0.82, 0.95), 0.35, 'FLOAT')
    rough = nt.mix(puddle, rough, 0.04, 'FLOAT')
    rough = nt.mix(patch, rough, 0.03, 'FLOAT')  # look3
    hgt = nt.math('ADD', nt.math('MULTIPLY', grit.outputs['Distance'], 0.6), nt.math('MULTIPLY', n2, 0.5))
    hgt = nt.math('MULTIPLY', hgt, nt.math('SUBTRACT', 1.0, nt.math('MULTIPLY', puddle, 0.95)))
    bump = nt.n('ShaderNodeBump', Strength=0.45, Distance=0.006)
    nt.link(hgt, bump.inputs['Height'])
    nt.link(nt.math('MULTIPLY', 0.45, nt.math('SUBTRACT', 1.0, patch)), bump.inputs['Strength'])  # look3
    p = principled(nt, **{'Base Color': col, 'Roughness': rough, 'Normal': bump.outputs['Normal'],
                          'Specular IOR Level': nt.mix(wet, 0.35, 0.6, 'FLOAT')})
    nt.out(p)
    return m


# ------------------------------------------------------------ pebbles
def mat_pebble():
    m = bpy.data.materials.new("pebble")
    nt = NT(m)
    obj = nt.n('ShaderNodeTexCoord').outputs['Object']
    rnd = nt.n('ShaderNodeObjectInfo').outputs['Random']
    n1 = nt.noise(obj, 4.0, 6).outputs['Fac']
    col = nt.ramp(nt.math('ADD', n1, nt.math('MULTIPLY', rnd, 0.4)),
                  [(0.3, (0.10, 0.09, 0.08, 1)), (0.6, (0.22, 0.19, 0.15, 1)), (0.9, (0.33, 0.27, 0.20, 1))])
    speck = nt.maprange(nt.voronoi(obj, 40.0).outputs['Distance'], 0.0, 0.08, 1, 0)
    col = nt.mix(nt.math('MULTIPLY', speck, 0.4), col, (0.15, 0.13, 0.12, 1))
    wet = nt.attr('wet', 'VIEW_LAYER').outputs['Fac']
    col = nt.mix(nt.math('MULTIPLY', wet, 0.5), col, (0.08, 0.07, 0.06, 1))
    bump = nt.n('ShaderNodeBump', Strength=0.3, Distance=0.01)
    nt.link(nt.noise(obj, 25.0, 5).outputs['Fac'], bump.inputs['Height'])
    p = principled(nt, **{'Base Color': col, 'Roughness': nt.mix(wet, 0.7, 0.18, 'FLOAT'),
                          'Normal': bump.outputs['Normal'], 'Coat Weight': nt.math('MULTIPLY', wet, 0.25), 'Specular IOR Level': 0.3})
    nt.out(p)
    return m


def pebbles(coll, n=70):
    mat = mat_pebble()
    base = snail.quad_sphere("_peb", 1.0, 3)
    bm_src = base.data
    out = []
    for k in range(n):
        while True:
            x, y = RNG.uniform(-6, 7), RNG.uniform(-6, 6)
            if not (-2.4 < x < 3.4 and -1.2 < y < 1.2):   # keep the stage clear
                break
        s = RNG.uniform(0.05, 0.28) * (1.6 if RNG.random() < 0.15 else 1.0)
        me = bm_src.copy()
        co = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        ph = RNG.uniform(0, 10, 3)
        disp = 1 + 0.12 * np.sin(co[:, 0] * 3 + ph[0]) * np.sin(co[:, 1] * 2.5 + ph[1]) + 0.06 * np.sin(co[:, 2] * 5 + ph[2])
        co = co * disp[:, None] * np.array([1.0, RNG.uniform(0.7, 1.0), RNG.uniform(0.6, 0.9)])
        me.vertices.foreach_set('co', co.ravel())
        ob = link(bpy.data.objects.new(f"pebble{k}", me), coll)
        ob.data.materials.clear(); ob.data.materials.append(mat)
        ob.modifiers.new("sub", 'SUBSURF').levels = 1
        ob.scale = (s, s, s)
        ob.rotation_euler = (RNG.normal(0, 0.15), RNG.normal(0, 0.15), RNG.uniform(0, 6.28))
        ob.location = (x, y, ground_z(x, y) - s * 0.18)
        out.append(ob)
    bpy.data.objects.remove(base)
    return out


# ------------------------------------------------------------ clover (wilt -> fresh shape key)
def mat_leaf():
    m = bpy.data.materials.new("clover")
    nt = NT(m)
    uv = nt.attr('luv').outputs['Vector']
    sep = nt.n('ShaderNodeSeparateXYZ'); nt.link(uv, sep.inputs[0])
    fresh = nt.attr('["fresh"]', 'OBJECT').outputs['Fac']
    obj = nt.n('ShaderNodeTexCoord').outputs['Object']
    n1 = nt.noise(obj, 9.0, 5).outputs['Fac']
    green = nt.ramp(n1, [(0.3, (0.10, 0.26, 0.05, 1)), (0.7, (0.20, 0.42, 0.09, 1))])
    wilt = nt.ramp(n1, [(0.3, (0.36, 0.33, 0.12, 1)), (0.7, (0.50, 0.44, 0.20, 1))])
    col = nt.mix(fresh, wilt, green)
    # pale chevron mark of white clover + midrib/veins
    vein = nt.maprange(nt.math('ABSOLUTE', sep.outputs['X']), 0.0, 0.02, 1, 0)
    side = nt.n('ShaderNodeTexWave', _wave_type='BANDS', _bands_direction='DIAGONAL')
    nt.link(nt.vmath('MULTIPLY', nt.vmath('ABSOLUTE', uv), (1.0, 1.0, 0.0)), side.inputs['Vector'])
    side.inputs['Scale'].default_value = 9.0
    veins = nt.math('MAXIMUM', vein, nt.maprange(side.outputs['Fac'], 0.92, 1.0, 0, 0.6))
    chev_d = nt.math('ABSOLUTE', nt.math('SUBTRACT', sep.outputs['Y'], nt.math('ADD', 0.45, nt.math('MULTIPLY', nt.math('ABSOLUTE', sep.outputs['X']), 0.8))))
    chev = nt.maprange(chev_d, 0.04, 0.08, 0.5, 0)
    col = nt.mix(chev, col, (0.55, 0.62, 0.40, 1))
    col = nt.mix(nt.math('MULTIPLY', veins, 0.5), col, (0.55, 0.62, 0.32, 1))
    wet = nt.attr('wet', 'VIEW_LAYER').outputs['Fac']
    bump = nt.n('ShaderNodeBump', Strength=0.25, Distance=0.005)
    nt.link(nt.math('SUBTRACT', 0.0, veins), bump.inputs['Height'])
    p = principled(nt, **{'Base Color': col, 'Roughness': nt.mix(wet, 0.5, 0.2, 'FLOAT'),
                          'Subsurface Weight': 0.0, 'Transmission Weight': 0.0,
                          'Normal': bump.outputs['Normal'], 'Coat Weight': nt.math('MULTIPLY', wet, 0.7),
                          'Sheen Weight': 0.3})
    tr = nt.n('ShaderNodeBsdfTranslucent'); nt.link(nt.mix(1.0, col, (1.2, 1.3, 0.6, 1), blend='MULTIPLY'), tr.inputs['Color'])
    mx = nt.n('ShaderNodeMixShader'); mx.inputs['Fac'].default_value = 0.3
    nt.link(p.outputs[0], mx.inputs[1]); nt.link(tr.outputs[0], mx.inputs[2])
    nt.out(mx)
    return m


def leaflet_pts(n=14):
    """heart-shaped leaflet outline grid in (x across, y along). returns grid (n x n) of (x,y), uv."""
    g = []
    for i in range(n + 1):
        y = i / n                     # 0 at petiole, 1 at notch tip
        row = []
        width = 0.5 * math.sin(math.pi * min(y * 1.08, 1.0)) ** 0.7 * (1.0 - 0.15 * y) + 0.02
        for j in range(n + 1):
            x = (j / n - 0.5) * 2 * width
            yy = y - 0.12 * (1 - abs(x) / max(width, 1e-3)) * y ** 4   # notch at tip
            row.append((x, yy))
        g.append(row)
    return g


def clover(coll, root=(4.3, 2.1), stems=5, seed=1):
    rng = np.random.default_rng(seed)
    mat = mat_leaf()
    obs = []
    for s in range(stems):
        verts_w, verts_f, faces, luv = [], [], [], []
        L = rng.uniform(1.5, 2.1)
        azim = rng.uniform(0, 6.28)
        lean = np.array([math.cos(azim), math.sin(azim), 0])
        rx, ry = root[0] + rng.normal(0, 0.15), root[1] + rng.normal(0, 0.15)
        z0 = ground_z(rx, ry)

        def stem_pt(t, wilt):
            # fresh: upright with lean; wilted: arcs over and droops to the ground
            if wilt:
                ang = t * 2.2
                p = lean * math.sin(ang) * L * 0.55 + np.array([0, 0, 1]) * (math.sin(min(ang, 1.6)) * L * 0.45 - max(0, ang - 1.6) * 0.25 * L)
            else:
                p = lean * t * L * 0.22 + np.array([0, 0, 1]) * t * L
            return np.array([rx, ry, z0 - 0.02]) + p
        NS, NRg, rr = 24, 8, 0.045
        for wilt, V in ((False, verts_f), (True, verts_w)):
            pts = [stem_pt(k / NS, wilt) for k in range(NS + 1)]
            for k in range(NS + 1):
                t = pts[min(k + 1, NS)] - pts[max(k - 1, 0)]; t /= np.linalg.norm(t)
                a = np.cross(t, [0, 1.0, 0.0]); a /= np.linalg.norm(a); b = np.cross(t, a)
                r = rr * (1 - 0.3 * k / NS)
                for j in range(NRg):
                    an = 2 * math.pi * j / NRg
                    V.append(pts[k] + (a * math.cos(an) + b * math.sin(an)) * r)
                    if wilt:
                        luv.append((0, 0, 0))
        for k in range(NS):
            for j in range(NRg):
                q = (k * NRg + j, k * NRg + (j + 1) % NRg, (k + 1) * NRg + (j + 1) % NRg, (k + 1) * NRg + j)
                faces.append(q)
        # three leaflets at the tip
        tipf, tipw = verts_f[-1 - NRg // 2], verts_w[-1 - NRg // 2]
        top_f = np.mean(verts_f[-NRg:], 0); top_w = np.mean(verts_w[-NRg:], 0)
        g = leaflet_pts()
        nn = len(g) - 1
        size = rng.uniform(1.0, 1.2)
        for li in range(3):
            base_idx = len(verts_f)
            az = azim + li * 2 * math.pi / 3 + rng.normal(0, 0.1)
            for i in range(nn + 1):
                for j in range(nn + 1):
                    x, y = g[i][j]
                    for wilt, V, top in ((False, verts_f, top_f), (True, verts_w, top_w)):
                        if wilt:
                            # folded along midrib and hanging down
                            fold = 1.25; droop = 1.9
                            lx = math.copysign(abs(x) * math.cos(fold), x)
                            lz = abs(x) * math.sin(fold) * 0.9
                            yy = y * size
                            d = np.array([math.cos(az), math.sin(az), 0])
                            side = np.array([-math.sin(az), math.cos(az), 0])
                            p = top + d * yy * math.cos(droop) * 0.5 + side * lx * size + np.array([0, 0, 1]) * (lz * size - yy * math.sin(droop) * 0.9)
                        else:
                            cup = 0.10 * (x * 2) ** 2
                            yy = y * size
                            d = np.array([math.cos(az), math.sin(az), 0])
                            side = np.array([-math.sin(az), math.cos(az), 0])
                            p = top + d * yy * math.cos(0.25) + side * x * size + np.array([0, 0, 1]) * (yy * math.sin(0.25) + cup * size - 0.15 * yy * yy)
                        V.append(p)
                    luv.append((x, y, 0))
            for i in range(nn):
                for j in range(nn):
                    a = base_idx + i * (nn + 1) + j
                    faces.append((a, a + 1, a + nn + 2, a + nn + 1))
        me = snail.make_mesh(f"clover{s}", verts_f, faces)
        ob = link(bpy.data.objects.new(f"clover{s}", me), coll)
        ob["fresh"] = 0.0
        pad = [(0, 0, 0)] * (len(verts_f) - len(luv))
        at = me.attributes.new("luv", 'FLOAT_VECTOR', 'POINT')
        at.data.foreach_set('vector', np.asarray(pad + luv, np.float32).ravel() if len(pad) else np.asarray(luv, np.float32).ravel())
        ob.shape_key_add(name="Basis")
        k = ob.shape_key_add(name="wilt"); k.value = 1.0
        for i, kv in enumerate(k.data):
            kv.co = Vector(verts_w[i])
        sol = ob.modifiers.new("solid", 'SOLIDIFY'); sol.thickness = 0.008
        ob.modifiers.new("sub", 'SUBSURF').levels = 1
        ob.data.materials.append(mat)
        obs.append(ob)
    return obs


# ------------------------------------------------------------ dry leaf + background grass
def mat_dryleaf():
    m = bpy.data.materials.new("dryleaf")
    nt = NT(m)
    uv = nt.attr('luv').outputs['Vector']
    sep = nt.n('ShaderNodeSeparateXYZ'); nt.link(uv, sep.inputs[0])
    obj = nt.n('ShaderNodeTexCoord').outputs['Object']
    n1 = nt.noise(obj, 3.0, 6).outputs['Fac']
    col = nt.ramp(n1, [(0.3, (0.30, 0.15, 0.06, 1)), (0.55, (0.52, 0.30, 0.12, 1)), (0.8, (0.62, 0.42, 0.20, 1))])
    vein = nt.maprange(nt.math('ABSOLUTE', sep.outputs['X']), 0.0, 0.015, 1, 0)
    sw = nt.n('ShaderNodeTexWave', _wave_type='BANDS', _bands_direction='DIAGONAL')
    nt.link(nt.vmath('MULTIPLY', nt.vmath('ABSOLUTE', uv), (1.0, 0.8, 0.0)), sw.inputs['Vector'])
    sw.inputs['Scale'].default_value = 7.0
    veins = nt.math('MAXIMUM', vein, nt.maprange(sw.outputs['Fac'], 0.93, 1.0, 0, 0.7))
    col = nt.mix(nt.math('MULTIPLY', veins, 0.6), col, (0.70, 0.52, 0.30, 1))
    wet = nt.attr('wet', 'VIEW_LAYER').outputs['Fac']
    col = nt.mix(nt.math('MULTIPLY', wet, 0.4), col, (0.12, 0.06, 0.03, 1))
    bump = nt.n('ShaderNodeBump', Strength=0.4, Distance=0.006)
    nt.link(nt.math('ADD', nt.math('SUBTRACT', 0, veins), nt.math('MULTIPLY', nt.noise(obj, 40.0, 3).outputs['Fac'], 0.4)), bump.inputs['Height'])
    p = principled(nt, **{'Base Color': col, 'Roughness': nt.mix(wet, 0.75, 0.25, 'FLOAT'), 'Normal': bump.outputs['Normal']})
    tr = nt.n('ShaderNodeBsdfTranslucent'); nt.link(col, tr.inputs['Color'])
    mx = nt.n('ShaderNodeMixShader'); mx.inputs['Fac'].default_value = 0.25
    nt.link(p.outputs[0], mx.inputs[1]); nt.link(tr.outputs[0], mx.inputs[2])
    nt.out(mx)
    return m


def dry_leaf(coll, loc=(-2.4, 2.6), rot=1.1, size=2.4):
    n = 30
    verts, faces, luv = [], [], []
    for i in range(n + 1):
        y = i / n
        width = 0.34 * math.sin(math.pi * y ** 0.85) ** 0.9 * (1 + 0.035 * math.sin(y * 70))
        for j in range(n + 1):
            x = (j / n - 0.5) * 2 * width
            ax = abs(x) / 0.34
            curl = 0.35 * ax ** 2.2 + 0.15 * y ** 2.5 + 0.03 * math.sin(y * 13 + x * 9)
            p = np.array([x, y - 0.5, curl * 0.42]) * size
            verts.append(p); luv.append((x, y, 0))
    for i in range(n):
        for j in range(n):
            a = i * (n + 1) + j
            faces.append((a, a + 1, a + n + 2, a + n + 1))
    me = snail.make_mesh("dryleaf", verts, faces)
    at = me.attributes.new("luv", 'FLOAT_VECTOR', 'POINT'); at.data.foreach_set('vector', np.asarray(luv, np.float32).ravel())
    ob = link(bpy.data.objects.new("DRYLEAF", me), coll)
    ob.location = (loc[0], loc[1], ground_z(*loc) + 0.02); ob.rotation_euler = (0.05, -0.08, rot)
    ob.modifiers.new("solid", 'SOLIDIFY').thickness = 0.01
    ob.modifiers.new("sub", 'SUBSURF').levels = 1
    ob.data.materials.append(mat_dryleaf())
    return ob


def grass(coll, n=1100, inner=5.5, outer=16.0):
    """Background grass blades (curved tapered strips), dry -> they get wet."""
    m = bpy.data.materials.new("grass")
    nt = NT(m)
    rnd = nt.n('ShaderNodeObjectInfo').outputs['Random']
    h = nt.attr('gh').outputs['Fac']
    col = nt.ramp(nt.math('ADD', nt.math('MULTIPLY', rnd, 0.5), nt.math('MULTIPLY', h, 0.5)),
                  [(0.1, (0.55, 0.40, 0.12, 1)), (0.35, (0.80, 0.62, 0.25, 1)), (0.6, (0.70, 0.58, 0.22, 1)), (0.85, (0.25, 0.45, 0.08, 1))])  # look3
    p = principled(nt, **{'Base Color': col, 'Roughness': 0.55})
    tr = nt.n('ShaderNodeBsdfTranslucent'); nt.link(col, tr.inputs['Color'])
    mx = nt.n('ShaderNodeMixShader'); mx.inputs['Fac'].default_value = 0.35
    nt.link(p.outputs[0], mx.inputs[1]); nt.link(tr.outputs[0], mx.inputs[2])
    nt.out(mx)
    verts, faces, gh = [], [], []
    for k in range(n):
        while True:
            r = math.sqrt(RNG.uniform(inner ** 2, outer ** 2)); a = RNG.uniform(0, 2 * math.pi)
            x, y = 0.5 + r * math.cos(a), r * math.sin(a) * 0.9
            if (x - 0.5) * 0.62 - y * 0.78 < 1.0:   # only behind the subject (cameras sit on the +x/-y side)
                break
        L = RNG.uniform(0.8, 4.5) * (1.5 if RNG.random() < 0.2 else 1.0); w = RNG.uniform(0.04, 0.13)
        az = RNG.uniform(0, 6.28); bend = RNG.uniform(0.2, 0.9)
        d = np.array([math.cos(az), math.sin(az), 0]); side = np.array([-d[1], d[0], 0])
        base = len(verts); seg = 6
        for i in range(seg + 1):
            t = i / seg
            c = np.array([x, y, ground_z(x, y) - 0.03]) + d * bend * L * t * t * 0.6 + np.array([0, 0, L * t * (1 - 0.25 * bend * t)])
            ww = w * (1 - t) ** 0.8 + 0.004
            verts += [c - side * ww, c + side * ww]; gh += [t, t]
        for i in range(seg):
            a0 = base + 2 * i
            faces.append((a0, a0 + 1, a0 + 3, a0 + 2))
    me = snail.make_mesh("grass", verts, faces)
    at = me.attributes.new("gh", 'FLOAT', 'POINT'); at.data.foreach_set('value', np.asarray(gh, np.float32))
    ob = link(bpy.data.objects.new("GRASS", me), coll)
    ob.data.materials.append(m)
    ob.visible_shadow = False   # lets the low backlight sun reach the hero through the background
    return ob


# ------------------------------------------------------------ sky + lights
def sky_and_lights(coll, sc):
    w = bpy.data.worlds.new("sky"); sc.world = w
    nt = NT(w)
    sky = nt.n('ShaderNodeTexSky')
    try:
        sky.sky_type = 'MULTIPLE_SCATTERING'
    except Exception:
        try:
            sky.sky_type = 'NISHITA'
        except Exception:
            pass
    sky.sun_disc = False
    sky.sun_elevation = math.radians(62); sky.sun_rotation = math.radians(200)
    storm = nt.attr('storm', 'VIEW_LAYER').outputs['Fac']
    gold = nt.attr('gold', 'VIEW_LAYER').outputs['Fac']
    lp = nt.n('ShaderNodeLightPath')
    grey = (0.08, 0.10, 0.14, 1)   # v2: real storm sky
    camera_grey = (0.25, 0.32, 0.42, 1)  # look3
    skyc = nt.mix(storm, sky.outputs['Color'], grey)
    skyc = nt.mix(gold, skyc, (1.0, 0.62, 0.30, 1))
    camera_sky = nt.mix(storm, sky.outputs['Color'], camera_grey)
    camera_sky = nt.mix(gold, camera_sky, (1.0, 0.62, 0.30, 1))
    strength = nt.attr('sky_strength', 'VIEW_LAYER').outputs['Fac']
    bg = nt.n('ShaderNodeBackground'); nt.link(skyc, bg.inputs['Color']); nt.link(strength, bg.inputs['Strength'])
    bg_camera = nt.n('ShaderNodeBackground'); nt.link(camera_sky, bg_camera.inputs['Color']); bg_camera.inputs['Strength'].default_value = 1.0  # look3
    mx = nt.n('ShaderNodeMixShader'); nt.link(lp.outputs['Is Camera Ray'], mx.inputs['Fac'])
    nt.link(bg.outputs[0], mx.inputs[1]); nt.link(bg_camera.outputs[0], mx.inputs[2])
    o = nt.n('ShaderNodeOutputWorld'); nt.link(mx.outputs[0], o.inputs['Surface'])
    w.cycles_visibility.camera = True
    sun = link(bpy.data.objects.new("SUN", bpy.data.lights.new("SUN", 'SUN')), coll)
    sun.data.angle = math.radians(2.0)
    fill = link(bpy.data.objects.new("FILL", bpy.data.lights.new("FILL", 'AREA')), coll)
    fill.data.size = 6.0; fill.data.shape = 'DISK'
    rim = link(bpy.data.objects.new("RIM", bpy.data.lights.new("RIM", 'AREA')), coll)
    rim.data.size = 3.0
    for l in (fill, rim):
        l.data.cycles.is_caustics_light = False
    return dict(world=w, sky=sky, sun=sun, fill=fill, rim=rim)


def flowers(coll, n=60, inner=6.0, outer=15.0):
    m = bpy.data.materials.new("petal"); nt = NT(m)
    rnd = nt.n('ShaderNodeObjectInfo').outputs['Random']
    col = nt.ramp(rnd, [(0.0, (0.95, 0.95, 0.92, 1)), (0.7, (0.98, 0.97, 0.94, 1)), (0.85, (1.0, 0.80, 0.20, 1)), (1.0, (0.80, 0.35, 0.60, 1))])  # look3
    p = principled(nt, **{'Base Color': col, 'Roughness': 0.5, 'Sheen Weight': 0.5})
    tr = nt.n('ShaderNodeBsdfTranslucent'); nt.link(col, tr.inputs['Color'])
    mx = nt.n('ShaderNodeMixShader'); mx.inputs['Fac'].default_value = 0.4
    nt.link(p.outputs[0], mx.inputs[1]); nt.link(tr.outputs[0], mx.inputs[2]); nt.out(mx)
    sm = bpy.data.materials.new("stem"); nt2 = NT(sm)
    nt2.out(principled(nt2, **{'Base Color': (0.12, 0.22, 0.06, 1), 'Roughness': 0.6}))
    out = []
    for k in range(n):
        while True:
            r = math.sqrt(RNG.uniform(inner ** 2, outer ** 2)); a = RNG.uniform(0, 2 * math.pi)
            x, y = 0.5 + r * math.cos(a), r * math.sin(a)
            if (x - 0.5) * 0.62 - y * 0.78 < 0.5:
                break
        h = RNG.uniform(1.8, 4.5)
        verts, faces = [], []
        # petals: a flat disc of radial quads with cupping
        npet = int(RNG.integers(5, 9)); R = RNG.uniform(0.35, 0.7)
        rings, segs = 4, npet * 6
        for i in range(rings + 1):
            rr = R * i / rings
            for j in range(segs):
                an = 2 * math.pi * j / segs
                lobe = 0.75 + 0.25 * math.cos(npet * an)
                verts.append((rr * lobe * math.cos(an), rr * lobe * math.sin(an), 0.25 * (rr / R) ** 2 * R))
        for i in range(rings):
            for j in range(segs):
                a0 = i * segs + j; b0 = i * segs + (j + 1) % segs
                faces.append((a0, b0, b0 + segs, a0 + segs))
        me = snail.make_mesh(f"flower{k}", verts, faces)
        ob = link(bpy.data.objects.new(f"flower{k}", me), coll)
        ob.data.materials.append(m)
        ob.location = (x, y, ground_z(x, y) + h)
        ob.rotation_euler = (RNG.normal(0, 0.35), RNG.normal(0, 0.35), RNG.uniform(0, 6.28))
        ob.modifiers.new("solid", 'SOLIDIFY').thickness = 0.01
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.025, depth=h, location=(x, y, ground_z(x, y) + h / 2))
        st = bpy.context.active_object; st.name = f"fstem{k}"
        bpy.context.collection.objects.unlink(st); coll.objects.link(st)
        st.data.materials.append(sm)
        ob.visible_shadow = False; st.visible_shadow = False
        out.append(ob)
    return out
