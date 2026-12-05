"""Animation helpers: easing, overshoot-free splines, springs, keying."""
import math
import numpy as np
from mathutils import Quaternion, Vector, Matrix

F0, F1 = 1, 480
FR = np.arange(F0, F1 + 1)


def smooth(t):
    t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)


def smoother(t):
    t = np.clip(t, 0, 1); return t * t * t * (t * (6 * t - 15) + 10)


def ease_out(t, p=2.5):
    t = np.clip(t, 0, 1); return 1 - (1 - t) ** p


def ease_in(t, p=2.5):
    t = np.clip(t, 0, 1); return t ** p


def seg(f, a, b, fn=smoother):
    return fn((np.asarray(f, float) - a) / max(b - a, 1e-6))


def keys(f, pts, fn=smoother):
    """piecewise ease between (frame, value) keys; holds outside. monotone per segment -> no overshoot."""
    f = np.asarray(f, float)
    out = np.full(f.shape, float(pts[0][1]))
    for (a, va), (b, vb) in zip(pts[:-1], pts[1:]):
        m = (f >= a)
        out = np.where(m, va + (vb - va) * fn((f - a) / max(b - a, 1e-6)), out)
    return out


def spring(target, k=0.25, damp=0.18, sub=4):
    """critically-ish damped follower (per-frame samples) -> follow-through/overlap."""
    target = np.asarray(target, float)
    x = target[0]; v = 0.0
    out = []
    for t in target:
        for _ in range(sub):
            a = (t - x) * k / sub * 4 - v * damp * 4 / sub
            v += a; x += v / sub
        out.append(x)
    return np.array(out)


def impulse(f, at, amp, freq=0.9, decay=0.12):
    """damped oscillation triggered at frame `at` (a hit / shiver)."""
    t = np.asarray(f, float) - at
    return np.where(t >= 0, amp * np.sin(t * freq) * np.exp(-t * decay) * smooth(t / 1.5), 0.0)


def key_prop(idb, path, values, index=-1, interp='LINEAR'):
    for fr, v in zip(FR, values):
        if index >= 0:
            getattr(idb, path)[index] = float(v)
            idb.keyframe_insert(path, index=index, frame=int(fr))
        else:
            if path.startswith('['):
                idb[path[2:-2]] = float(v)
            else:
                setattr(idb, path, float(v))
            idb.keyframe_insert(path, frame=int(fr))
    set_interp(idb, interp)


def set_interp(idb, interp):
    ad = idb.animation_data
    if not ad or not ad.action:
        return
    for fc in iter_fcurves(ad.action):
        for kp in fc.keyframe_points:
            kp.interpolation = interp


def iter_fcurves(action):
    if hasattr(action, 'fcurves') and len(getattr(action, 'fcurves', [])):
        yield from action.fcurves
        return
    # layered actions (Blender 4.4+)
    for layer in getattr(action, 'layers', []):
        for strip in layer.strips:
            for bag in strip.channelbags:
                yield from bag.fcurves


def fast_key(idb, path, values, index=0, group=None):
    """Insert per-frame keys quickly via fcurve keyframe_points.add."""
    import bpy
    idb.keyframe_insert(path, index=index, frame=F0) if index >= 0 else idb.keyframe_insert(path, frame=F0)
    act = idb.id_data.animation_data.action
    full = idb.path_from_id(path)
    fc = None
    for c in iter_fcurves(act):
        if c.data_path == full and (index < 0 or c.array_index == index):
            fc = c
    fc.keyframe_points.clear()
    fc.keyframe_points.add(len(FR))
    co = np.empty(len(FR) * 2, np.float32); co[0::2] = FR; co[1::2] = values
    fc.keyframe_points.foreach_set('co', co)
    fc.keyframe_points.foreach_set('interpolation', np.full(len(FR), 1, np.int32))  # LINEAR
    fc.update()
    return fc
