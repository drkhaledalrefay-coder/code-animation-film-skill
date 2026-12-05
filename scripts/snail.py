"""PIP the snail: procedural quad cage body + stalks, log-spiral shell, eyes, lids, rig."""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix, Quaternion

RING = 16


def catmull(pts, n):
    pts = np.asarray(pts, float)
    P = np.vstack([pts[0] * 2 - pts[1], pts, pts[-1] * 2 - pts[-2]])
    out = []
    segs = len(pts) - 1
    for k in range(n):
        t = k / (n - 1) * segs
        i = min(int(t), segs - 1)
        f = t - i
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f * f
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * f ** 3))
    return np.array(out)


def interp(vals, n):
    vals = np.asarray(vals, float)
    x = np.linspace(0, 1, len(vals))
    return catmull(np.stack([x, vals], 1), n)[:, 1]


# spine of the body (x forward, z up). Neck rises at the front into the head.
SPINE_PTS = [(-1.30, 0, 0.14), (-0.90, 0, 0.20), (-0.30, 0, 0.25), (0.40, 0, 0.27),
             (0.98, 0, 0.38), (1.30, 0, 0.72), (1.40, 0, 1.10), (1.38, 0, 1.40)]
W_PTS = [0.22, 0.70, 0.92, 0.95, 0.90, 0.90, 1.00, 0.92]   # lateral width
H_PTS = [0.14, 0.34, 0.46, 0.52, 0.68, 0.88, 1.00, 0.90]   # thickness along n
FLAT = [1.0, 1.0, 1.0, 1.0, 0.8, 0.3, 0.0, 0.0]            # foot sole flatness
NR = 26


def spine():
    P = catmull(SPINE_PTS, NR)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    Y = np.array([0, 1.0, 0])
    N = np.cross(T, Y)
    N /= np.linalg.norm(N, axis=1)[:, None]
    return P, T, N


def coons(b, n=4):
    """b: boundary of (n+1)x(n+1) grid, 4n points CCW starting at (0,0). returns grid[i][j]."""
    g = [[None] * (n + 1) for _ in range(n + 1)]
    idx = 0
    path = [(i, 0) for i in range(n)] + [(n, j) for j in range(n)] + \
           [(i, n) for i in range(n, 0, -1)] + [(0, j) for j in range(n, 0, -1)]
    for (i, j) in path:
        g[i][j] = b[idx]; idx += 1
    for i in range(1, n):
        for j in range(1, n):
            u, v = i / n, j / n
            c = ((1 - v) * g[i][0] + v * g[i][n] + (1 - u) * g[0][j] + u * g[n][j]
                 - ((1 - u) * (1 - v) * g[0][0] + u * (1 - v) * g[n][0]
                    + (1 - u) * v * g[0][n] + u * v * g[n][n]))
            g[i][j] = c
    return g, path


def ring_shape(w, h, flat):
    pts = []
    for i in range(RING):
        a = 2 * math.pi * i / RING
        c, s = math.cos(a), math.sin(a)
        y = (w / 2) * math.copysign(abs(c) ** 0.85, c)
        n = (h / 2) * math.copysign(abs(s) ** 0.85, s)
        if s < 0:   # sole: flatten underside
            n = n * (1 - 0.55 * flat) - (h / 2) * 0.0
        pts.append((y, n))
    return pts


def build_body():
    P, T, N = spine()
    Wd, Hd, Fl = interp(W_PTS, NR), interp(H_PTS, NR), interp(FLAT, NR)
    verts, uvs_s, uvs_v, faces = [], [], [], []
    rings = []
    for k in range(NR):
        shp = ring_shape(Wd[k], Hd[k], Fl[k])
        ring = []
        for i, (y, n) in enumerate(shp):
            p = P[k] + np.array([0, y, 0]) + N[k] * n
            ring.append(len(verts)); verts.append(p)
            uvs_s.append(k / (NR - 1)); uvs_v.append(i / RING)
        rings.append(ring)
    for k in range(NR - 1):
        for i in range(RING):
            a, b = rings[k][i], rings[k][(i + 1) % RING]
            c, d = rings[k + 1][(i + 1) % RING], rings[k + 1][i]
            faces.append((a, b, c, d))

    def cap(ring, tangent_sign, k):
        # ring index i -> boundary path; ring starts at +y (a=0). path starts at grid (0,0).
        # rotate so that grid corner (0,0) sits at ring index 14 (a=315 deg: +y,-n)
        b_idx = [ring[(14 + j) % RING] for j in range(RING)]
        b = [np.array(verts[i]) for i in b_idx]
        g, path = coons(b)
        center = np.mean(b, axis=0)
        span = max(np.linalg.norm(b[0] - b[8]), 1e-3)
        gid = [[None] * 5 for _ in range(5)]
        for (pi, (i, j)) in enumerate(path):
            gid[i][j] = b_idx[pi]
        for i in range(1, 4):
            for j in range(1, 4):
                u, v = i / 4, j / 4
                r2 = ((u - .5) ** 2 + (v - .5) ** 2) / 0.5
                p = g[i][j] + T[k] * tangent_sign * span * 0.24 * (1 - r2)
                gid[i][j] = len(verts); verts.append(p)
                uvs_s.append(1.0 if tangent_sign > 0 else 0.0); uvs_v.append(0.75)
        fl = []
        for i in range(4):
            for j in range(4):
                q = (gid[i][j], gid[i + 1][j], gid[i + 1][j + 1], gid[i][j + 1])
                if tangent_sign < 0:
                    q = q[::-1]
                fl.append(((i, j), q))
        return gid, fl

    _, tail_faces = cap(rings[0], -1, 0)
    head_gid, head_faces = cap(rings[-1], +1, NR - 1)
    # orientation check: the body faces above are (ring k -> k+1) quads; caps chosen to agree
    for _, q in tail_faces:
        faces.append(q)
    stalk_quads = {}
    for (ij, q) in head_faces:
        stalk_quads[ij] = q
    return verts, faces, uvs_s, uvs_v, stalk_quads, (P, T, N)


def _quad_center(verts, q):
    return np.mean([verts[i] for i in q], axis=0)


STALK_LEN = 0.46
STALK_SEG = 7


def stalk_dir(side):
    # side: +1 = left(+y), -1 = right
    d = np.array([0.42, 0.40 * side, 1.0])
    return d / np.linalg.norm(d)


def stalk_path(base, side):
    d = stalk_dir(side)
    pts = []
    for k in range(STALK_SEG + 1):
        t = k / STALK_SEG
        bend = np.array([0.10, 0.0, 0.0]) * math.sin(t * math.pi)   # gentle forward curve
        pts.append(base + d * STALK_LEN * t + bend)
    return np.array(pts)


def add_stalks(verts, faces, uvs_s, uvs_v, stalk_quads):
    info = {}
    used = []
    for side, ij in ((+1, (3, 1)), (-1, (0, 1))):
        # grid i runs from +y (ring a=315) side? determine by actual y of quad center
        pass
    # choose by geometry: the two front-most quads at the lateral extremes of the head cap
    cand = []
    for ij, q in stalk_quads.items():
        c = _quad_center(verts, q)
        cand.append((ij, q, c))
    left = max(cand, key=lambda e: e[2][1] * 1.0 + e[2][2] * 1.2 + e[2][0] * 0.6)
    right = max(cand, key=lambda e: -e[2][1] * 1.0 + e[2][2] * 1.2 + e[2][0] * 0.6)
    keep = []
    for ij, q in stalk_quads.items():
        if q is left[1] or q is right[1]:
            continue
        faces.append(q)
    for side, (ij, q, c) in ((+1, left), (-1, right)):
        base = c.copy()
        path = stalk_path(base, side)
        offs = [np.array(verts[i]) - base for i in q]
        prev = list(q)
        d = stalk_dir(side)
        radii = [1.0, 0.85, 0.72, 0.66, 0.66, 0.72, 0.90, 1.10]
        ring_ids = [prev]
        for k in range(1, STALK_SEG + 1):
            cur = []
            for o in offs:
                o2 = o - d * np.dot(o, d)          # project offset into plane perpendicular to stalk
                o2 = o2 / max(np.linalg.norm(o2), 1e-6) * np.linalg.norm(o) * 0.9
                cur.append(len(verts)); verts.append(path[k] + o2 * radii[k])
                uvs_s.append(1.0 + k / STALK_SEG); uvs_v.append(0.0)
            for i in range(4):
                a, b = prev[i], prev[(i + 1) % 4]
                faces.append((a, b, cur[(i + 1) % 4], cur[i]))
            prev = cur; ring_ids.append(cur)
        faces.append(tuple(prev))
        info[side] = dict(path=path, rings=ring_ids, dir=d)
    return info


def make_mesh(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.validate()
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


def shell_mesh(turns=3.3, nv=28, per_turn=56):
    k = math.log(2.15) / (2 * math.pi)
    tmax = turns * 2 * math.pi
    R, rr, A = 0.50, 0.53, 0.95
    nu = int(turns * per_turn)
    verts, faces, uv = [], [], []
    for iu in range(nu + 1):
        th = tmax * iu / nu
        w = math.exp(k * (th - tmax))
        cx, cz = R * w * math.cos(th), R * w * math.sin(th)
        cy = -A * (1 - w) ** 1.25           # apex spire toward -y (the side cameras see)
        r = rr * w
        # tangent in xz plane
        tx, tz = -math.sin(th) + k * math.cos(th), math.cos(th) + k * math.sin(th)
        tl = math.hypot(tx, tz); tx, tz = tx / tl, tz / tl
        nx, nz = cx, cz
        nl = math.hypot(nx, nz) or 1; nx, nz = nx / nl, nz / nl
        for iv in range(nv):
            a = 2 * math.pi * iv / nv
            # cross-section slightly egg-shaped
            ca, sa = math.cos(a), math.sin(a)
            rad = r * (1 + 0.06 * ca)
            px = cx + rad * ca * nx
            pz = cz + rad * ca * nz
            py = cy + rad * sa * 1.05
            verts.append((px, py, pz)); uv.append((iu / nu, iv / nv))
    for iu in range(nu):
        for iv in range(nv):
            a = iu * nv + iv; b = iu * nv + (iv + 1) % nv
            faces.append((a, b, b + nv, a + nv))
    ap = dict(theta=tmax, center=(R, 0, 0), radius=rr)
    return verts, faces, uv, ap


def quad_sphere(name, radius, level=4):
    bpy.ops.mesh.primitive_cube_add(size=2)
    ob = bpy.context.active_object
    ob.name = name
    me = ob.data
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=2 ** level - 1, use_grid_fill=True)
    for v in bm.verts:
        c = v.co.copy()
        x, y, z = c.x, c.y, c.z
        # cube -> sphere (equal-area-ish mapping)
        sx = x * math.sqrt(max(0, 1 - y * y / 2 - z * z / 2 + y * y * z * z / 3))
        sy = y * math.sqrt(max(0, 1 - z * z / 2 - x * x / 2 + z * z * x * x / 3))
        sz = z * math.sqrt(max(0, 1 - x * x / 2 - y * y / 2 + x * x * y * y / 3))
        v.co = Vector((sx, sy, sz)) * radius
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return ob
