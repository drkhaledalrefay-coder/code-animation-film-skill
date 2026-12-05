"""FIRST RAIN: build the whole film (world, PIP, acting, drops, rain, lights, cameras) -> build/film.blend"""
import bpy, json, sys, os, math
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from mathutils import Vector, Quaternion, Matrix, Euler
import character, world, snail
from anim import *
from nodes import NT, principled

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SHOTS = {1: (1, 96), 2: (97, 168), 3: (169, 276), 4: (277, 384), 5: (385, 480)}
HIT1, HIT2, HIT3 = 150, 250, 333


def in_shot(f, s):
    a, b = SHOTS[s]; return (np.asarray(f) >= a) & (np.asarray(f) <= b)


def per_shot(f, vals):
    """piecewise-constant by shot; vals: {shot: array_or_scalar}"""
    out = np.zeros(len(f))
    for s, v in vals.items():
        m = in_shot(f, s)
        out = np.where(m, np.broadcast_to(v, f.shape), out)
    return out


# ------------------------------------------------------------------ scene
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = F0, F1
sc.render.fps = 24
for k in ("wet", "storm", "gold", "sky_strength"):
    sc[k] = 0.0
coll = sc.collection
we = bpy.data.objects.new("WET_SHELL", None); coll.objects.link(we); we.scale = (1e-3,) * 3
water_patch = bpy.data.objects.new('WATER_PATCH', None); coll.objects.link(water_patch); water_patch.scale = (1e-3,) * 3

ground = world.soil(coll)
peb = world.pebbles(coll)
clov = world.clover(coll)
leaf = world.dry_leaf(coll)
gr = world.grass(coll)
flw = world.flowers(coll)
L = world.sky_and_lights(coll, sc)
pip = character.build(coll)
rig, body, shell = pip['rig'], pip['body'], pip['shell']
pb = rig.pose.bones
f = FR.astype(float)


def bone_axis(bname, axis_world):
    M = rig.data.bones[bname].matrix_local.to_3x3()
    return (M.inverted() @ Vector(axis_world)).normalized()


def bone_vec(bname, v_world):
    M = rig.data.bones[bname].matrix_local.to_3x3()
    return M.inverted() @ Vector(v_world)


class Chan:
    """accumulate per-frame rotations (world-axis angles) / locations / scales per bone."""
    def __init__(self):
        self.rot = {}; self.loc = {}; self.scl = {}

    def r(self, b, axis, ang):
        self.rot.setdefault(b, []).append((axis, np.asarray(ang, float) * np.ones(len(f))))

    def l(self, b, vec_world, amt):
        self.loc.setdefault(b, []).append((vec_world, np.asarray(amt, float) * np.ones(len(f))))

    def s(self, b, amt_xyz):
        self.scl[b] = [np.asarray(a, float) * np.ones(len(f)) for a in amt_xyz]

    def apply(self):
        for b, lst in self.rot.items():
            Q = np.zeros((len(f), 4))
            axes = [bone_axis(b, a) for a, _ in lst]
            for i in range(len(f)):
                q = Quaternion()
                for ax, (_, ang) in zip(axes, lst):
                    q = q @ Quaternion(ax, ang[i])
                Q[i] = q
            for k in range(4):
                fast_key(pb[b], 'rotation_quaternion', Q[:, k], k)
        for b, lst in self.loc.items():
            V = np.zeros((len(f), 3))
            for vw, amt in lst:
                lv = bone_vec(b, vw)
                V += np.outer(amt, np.array(lv))
            for k in range(3):
                fast_key(pb[b], 'location', V[:, k], k)
        for b, s in self.scl.items():
            for k in range(3):
                fast_key(pb[b], 'scale', s[k], k)


C = Chan()
Y = (0, 1, 0); Z = (0, 0, 1); X = (1, 0, 0)

# ---------------------------------------------------------------- acting curves
# tuck: sealed until S3, then the body pours out
emerge = keys(f, [(186, 0.0), (214, 1.0)], lambda t: ease_out(t, 2.2))
tuck = 1 - emerge
# tremble before emerging (shell rocks)
tremble = impulse(f, 176, 0.035, 2.2, 0.35)
shell_rock = impulse(f, HIT1, 0.06, 0.75, 0.13) + tremble
C.r("root", Y, shell_rock)
# contact fix: during the pour-out the foot extends slower than the root rises -> drop the root by the measured gap
_cf = os.path.join(ROOT, "build", "contact_fix.json")
_cfix = np.zeros(len(f))
if os.path.exists(_cf):
    _t = np.array(json.load(open(_cf)), float)
    _cfix = np.interp(f, _t[:, 0], _t[:, 1], left=0, right=0)
C.l("root", (0, 0, -1), 0.112 + spring(tuck, 0.3, 0.25) * 0.232 + _cfix)   # rest sole sits 0.11 high: ground it, keep tucked height
C.r("root", X, impulse(f, HIT1 + 1, 0.025, 0.9, 0.15))

# neck/head retracted while tucked: S3 drawn back + shrunk; anticipation squash just before pop-out
neck_in = spring(tuck, 0.35, 0.22)
C.l("S3", (-1, 0, 0), neck_in * 1.0)
C.l("S3", (0, 0, 1), neck_in * 0.10)
C.r("S3", Y, neck_in * 0.6)
sq = np.clip(neck_in, 0, 1)
pre = impulse(f, 205, 0.05, 0.5, 0.25)        # stretch/squash overshoot as the head pops
C.s("S3", (1 - 0.9 * sq, 1 - 0.9 * sq + pre * 2, 1 - 0.9 * sq))

# head look / tilt (world y = pitch, z = yaw)
look_up = keys(f, [(226, 0.0), (240, 1.0), (249, 1.0), (251, 0.2), (268, 0.55), (276, 0.6),
                   (277, 0.25), (300, 0.9), (330, 0.95), (352, 0.6), (384, 0.7), (385, 0.2), (480, 0.15)])
flinch = keys(f, [(249, 0.0), (251, 1.0), (262, 1.0), (275, 0.0)], lambda t: ease_out(t, 2))
flinch = np.where(f < 262, keys(f, [(249, 0.0), (252, 1.0)], lambda t: ease_out(t, 3)), flinch)
stretch = keys(f, [(286, 0.0), (316, 1.0), (350, 1.0), (366, 0.4), (384, 0.5), (385, 0.0)])
shiver = impulse(f, HIT3, 0.11, 1.6, 0.14)
glide = keys(f, [(392, 0.0), (480, 1.0)], lambda t: np.clip(t, 0, 1) ** 1.6 * (3 - 2 * np.clip(t, 0, 1)))
yaw = keys(f, [(230, 0.0), (244, -0.12), (258, 0.05), (300, 0.0), (352, 0.0), (362, 0.25), (372, -0.18), (384, -0.1),
               (385, 0.0), (420, 0.18), (480, 0.1)])
breath = 0.012 * np.sin(f / 24 * 2 * math.pi * 0.35)

C.r("S4", Y, -0.38 * look_up + 0.25 * flinch - 0.25 * stretch + spring(shiver, 0.5, 0.3) * 0.0)
C.r("S5", Y, -0.30 * look_up + 0.30 * flinch - 0.12 * stretch + breath)
C.r("S5", Z, spring(yaw, 0.2, 0.25) + shiver)
C.r("S4", Z, 0.5 * spring(yaw, 0.15, 0.25) - 0.5 * shiver)
C.r("S5", X, impulse(f, HIT3 + 1, 0.06, 1.3, 0.13))
C.s("S4", (1 + 0.02 * flinch - 0.03 * stretch, 1 + 0.10 * stretch - 0.10 * flinch, 1 + 0.02 * flinch - 0.03 * stretch))
C.s("S2", (1 + 0.02 * np.sin(glide * 18), 1 + 0.035 * np.sin(glide * 18 + 1.0), 1.0))
C.s("S1", (1.0, 1 + 0.035 * np.sin(glide * 18 + 2.2), 1.0))
C.l("root", (1, 0, 0), glide * 0.85)

EYEFIX_K = float(os.environ.get('EYEFIX_K', 0.45)); EYEFIX_S = float(os.environ.get('EYEFIX_S', 0.7))
# stalks: curled forward when tucked, unroll with overlap, flinch on hit (left), wiggle on shiver
unroll = keys(f, [(196, 0.0), (226, 1.0)], lambda t: ease_out(t, 2.0))
for tag, side in (("L", 1), ("R", -1)):
    delay = 0 if tag == "L" else 3
    u = spring(np.roll(unroll, delay), 0.30, 0.20)
    u[:delay] = 0
    curl = 1 - u
    hit = (flinch if tag == "L" else flinch * 0.35)
    for j, b in enumerate(("0", "1", "2")):
        name = tag + b
        lag = spring(-0.30 * look_up + 0.15 * flinch, 0.18 - 0.04 * j, 0.22)
        wig = spring(shiver * (1.4 + j * 0.6) * side, 0.32, 0.12)
        C.r(name, Y, curl * (0.55 + 0.25 * j) + hit * (-0.75 if j == 0 else -0.35) * 1.0 + (lag + 0.30 * look_up) * 0.6
            + spring(np.gradient(glide) * 8, 0.15, 0.2) * 0.25)
        C.r(name, X, side * (wig * 0.5 + 0.06 * stretch))
        if j == 0:   # keep the eyes clear of the shell while the head tilts back (audit_eyeshell)
            C.r(name, Y, (1.0 if tag == "L" else 0.6) * (EYEFIX_K * np.clip(look_up, 0, 1) * (f >= 230) + EYEFIX_S * stretch))
    # whole-stalk droop when it pulls back
    C.s(tag + "0", (1, 1 - 0.32 * hit, 1))
C.apply()

# ---------------------------------------------------------------- body tuck shape key + shell lift
kb = body.data.shape_keys.key_blocks["tuck"]
fast_key(kb, 'value', tuck, -1)

# ---------------------------------------------------------------- eyes: lids, gaze, pupils
blink_t = [226, 290, 362, 440]
def blink(at, dur=6):
    return np.clip(1 - np.abs(f - at - dur / 2) / (dur / 2), 0, 1) ** 0.7
lid = keys(f, [(1, 1.0), (210, 1.0), (218, 0.0)], lambda t: ease_out(t, 2))     # closed while tucked, then open
lid = lid + sum(blink(t) for t in blink_t[1:])
hitL = keys(f, [(249, 0.0), (251, 1.0), (258, 1.0), (266, 0.15), (276, 0.0)])
bliss = keys(f, [(300, 0.0), (312, 0.82), (346, 0.82), (354, 0.0)])
wide = keys(f, [(230, 0.0), (236, 1.0), (248, 0.6), (266, 0.8), (276, 0.9), (277, 0.2), (300, 0.0),
                (352, 0.0), (358, 1.0), (384, 0.7), (385, 0.4), (480, 0.2)])
for tag in "LR":
    e = pip['eyes'][tag]
    close = np.clip(lid + (hitL if tag == "L" else hitL * 0.5) + bliss, 0, 1)
    ang = -0.66 - 0.18 * wide + close * (0.66 + 0.18 * wide + 1.05)          # radians around local y
    fast_key(e['lid'], 'rotation_euler', ang, 1)
    side = 1 if tag == "L" else -1
    fast_key(e['lid'], 'rotation_euler', side * (0.10 * bliss - 0.06 * hitL), 0)
    low = 0.32 - 0.40 * bliss - 0.10 * close
    fast_key(e['low'], 'rotation_euler', low, 1)
    # gaze: yaw/pitch in eye-local space
    gp = keys(f, [(230, 0.0), (238, -0.35), (249, -0.30), (262, -0.05), (276, -0.25), (277, -0.2), (330, -0.25),
                  (360, -0.15), (384, 0.0), (385, 0.05), (480, 0.05)])
    gy = keys(f, [(230, 0.0), (240, side * 0.10), (360, side * 0.05), (366, 0.25), (374, -0.20), (384, 0.0),
                  (385, -0.15), (430, -0.3), (480, -0.2)]) - side * 0.05
    sacc = np.zeros_like(f)
    Q = np.array([Euler((0, gp[i], gy[i])).to_quaternion() for i in range(len(f))])
    for k in range(4):
        fast_key(e['eye'], 'rotation_quaternion', Q[:, k], k)
    pupil = keys(f, [(1, 0.24), (240, 0.30), (277, 0.30), (330, 0.36), (384, 0.36), (385, 0.32), (480, 0.34)])
    fast_key(e['eye'], '["pupil"]', pupil, -1)
    # sealed shell must read empty: eyes + lids shrink to nothing while tucked (head is still inside the mantle as they grow)
    vis = np.clip(emerge / 0.3, 0, 1); vis = vis * vis * (3 - 2 * vis)
    for part in ('eye', 'lid', 'low'):
        sc0 = tuple(e[part].scale)
        for k in range(3):
            fast_key(e[part], 'scale', np.maximum(vis, 1e-3) * sc0[k], k)
smile = keys(f, [(1, 0.0), (240, 0.0), (300, 0.55), (334, 0.95), (352, 1.0), (384, 0.9), (385, 0.7), (480, 0.8)])
smile = smile - 0.35 * keys(f, [(249, 0.0), (251, 1.0), (262, 1.0), (276, 0.0)])
mopen = keys(f, [(210, 0.0), (216, 0.35), (226, 0.1), (232, 0.0), (238, 0.6), (249, 0.4), (252, 0.0), (334, 0.0), (338, 0.7), (350, 0.5), (360, 0.9), (372, 0.3), (384, 0.2)])
fast_key(body, '["smile"]', smile, -1)
fast_key(body, '["mouth_open"]', mopen, -1)

# ---------------------------------------------------------------- world state curves
wet = keys(f, [(1, 0.0), (150, 0.0), (270, 0.18), (277, 0.25), (384, 0.8), (385, 0.85), (480, 1.0)])
storm = keys(f, [(1, 0.0), (104, 0.0), (140, 0.75), (276, 0.85), (277, 0.25), (480, 0.2)])
gold = keys(f, [(1, 0.0), (276, 0.0), (277, 0.75), (330, 0.95), (480, 1.0)])
skys = keys(f, [(1, 0.15), (104, 0.15), (140, 0.18), (276, 0.18), (277, 0.5), (480, 0.55)])   # v2: sky no longer floods the key
for k, v in (("wet", wet), ("storm", storm), ("gold", gold), ("sky_strength", skys)):
    fast_key(sc, f'["{k}"]', v, -1)
for c in clov:
    fresh = keys(f, [(1, 0.0), (390, 0.0), (452, 1.0)], lambda t: ease_out(t, 2.0)) + impulse(f, 452, 0.04, 0.5, 0.12)
    fast_key(c.data.shape_keys.key_blocks["wilt"], 'value', 1 - fresh, -1)
    fast_key(c, '["fresh"]', np.clip(fresh, 0, 1), -1)

# ---------------------------------------------------------------- lights
def sun_rot(elev, az):
    th = math.radians(90 - elev); ph = math.radians(az)
    return th, ph

sun, fill, rim = L['sun'], L['fill'], L['rim']
s1 = sun_rot(30, 212); s4 = sun_rot(8.5, 255)   # v2: low side/back noon-ish sun, long shadows
fast_key(sun, 'rotation_euler', per_shot(f, {1: s1[0], 2: s1[0], 3: s1[0], 4: s4[0], 5: s4[0]}), 0)
fast_key(sun, 'rotation_euler', per_shot(f, {1: s1[1], 2: s1[1], 3: s1[1], 4: s4[1], 5: s4[1]}), 2)
sun_e = per_shot(f, {1: 10.0, 2: keys(f, [(97, 10.0), (140, 3.4)]), 3: 3.4, 4: keys(f, [(277, 7.0), (320, 9.5)]), 5: 9.0})
fast_key(sun.data, 'energy', sun_e, -1)
for k, (a, b) in enumerate(zip((1.0, 0.97, 0.90), (1.0, 0.56, 0.26))):
    fast_key(sun.data, 'color', per_shot(f, {1: a, 2: a, 3: a, 4: b, 5: b}), k)
fast_key(sun.data, 'angle', per_shot(f, {1: 0.02, 2: 0.03, 3: 0.03, 4: 0.05, 5: 0.05}), -1)

# visible sun disc for the golden shots (camera-only; the SUN lamp does the lighting)
th, ph = math.radians(90 - 8.5), math.radians(255)
sdir = Vector((math.sin(ph) * math.sin(th), -math.cos(ph) * math.sin(th), math.cos(th)))
disc = snail.quad_sphere("SUNDISC", 2.2, 3)
bpy.context.collection.objects.unlink(disc); coll.objects.link(disc)
disc.location = Vector((1, 0, 1)) + sdir * 160
dm = bpy.data.materials.new("sundisc"); dnt = NT(dm)
de = dnt.n('ShaderNodeEmission', Strength=60.0); de.inputs['Color'].default_value = (1.0, 0.62, 0.30, 1)
dnt.out(de); dm.cycles.emission_sampling = 'NONE'
disc.data.materials.append(dm)
for a_ in ('visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_volume_scatter', 'visible_shadow'):
    setattr(disc, a_, False)
fast_key(disc, 'hide_render', per_shot(f, {1: 1, 2: 1, 3: 1, 4: 0, 5: 0}), -1)

# cloud: a shadow-only sheet sweeping in during S2, gone for the low sun of S4/S5
cl = bpy.data.objects.new("CLOUD", bpy.data.meshes.new("cloud")); coll.objects.link(cl)
cl.data.from_pydata([(-40, -40, 0), (40, -40, 0), (40, 40, 0), (-40, 40, 0)], [], [(0, 1, 2, 3)])
cm = bpy.data.materials.new("cloud"); nt = NT(cm)
tco = nt.n('ShaderNodeTexCoord').outputs['Object']
sx = nt.n('ShaderNodeSeparateXYZ'); nt.link(tco, sx.inputs[0])
cn = nt.noise(tco, 0.12, 4).outputs['Fac']
edge = nt.maprange(nt.math('ADD', sx.outputs['X'], nt.math('MULTIPLY', cn, 9.0)), -2.0, 6.0, 0.0, 1.0, 'SMOOTHSTEP')
tr = nt.n('ShaderNodeBsdfTransparent'); df = nt.n('ShaderNodeBsdfDiffuse'); df.inputs['Color'].default_value = (0, 0, 0, 1)
mx = nt.n('ShaderNodeMixShader'); nt.link(nt.math('MULTIPLY', edge, 0.93), mx.inputs['Fac'])
nt.link(tr.outputs[0], mx.inputs[1]); nt.link(df.outputs[0], mx.inputs[2]); nt.out(mx)
cl.data.materials.append(cm)
for a in ('visible_camera', 'visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_volume_scatter'):
    setattr(cl, a, False)
cl.rotation_euler = (0, 0, math.radians(32 + 180))
# sheet local +x points away from the sun direction; slide it across
sweep = keys(f, [(100, -48.0), (140, -4.0), (276, 0.0)], lambda t: smooth(t))
cx = per_shot(f, {1: -60.0, 2: sweep, 3: sweep, 4: -200.0, 5: -200.0})
d = Vector((math.cos(math.radians(212)), math.sin(math.radians(212)), 0))
for k in range(2):
    fast_key(cl, 'location', -cx * d[k], k)
fast_key(cl, 'location', np.full(len(f), 9.0), 2)

fill.data.color = (0.75, 0.85, 1.0)
fill.location = (6, -8, 7); fill.rotation_euler = (Vector((0.5, 0, 0.8)) - fill.location).to_track_quat('-Z', 'Y').to_euler()
fast_key(fill.data, 'energy', per_shot(f, {1: 0, 2: keys(f, [(100, 0), (140, 120)]), 3: 1000, 4: 380, 5: 450}), -1)   # v2: no flat front fill; S3 warm key vs cool rim
for k, (a, b) in enumerate(zip((0.75, 0.85, 1.0), (1.0, 0.82, 0.62))):
    fast_key(fill.data, 'color', per_shot(f, {1: a, 2: a, 3: b, 4: b, 5: b}), k)
rim.location = (-4.5, 1.6, 2.0); rim.rotation_euler = (Vector((0.8, 0, 1.2)) - rim.location).to_track_quat('-Z', 'Y').to_euler()
fast_key(rim.data, 'energy', per_shot(f, {1: 0, 2: keys(f, [(110, 0), (150, 2500)]), 3: 3500, 4: 1600, 5: 1100}), -1)   # v2: rim separates PIP
for k, (a, b) in enumerate(zip((0.7, 0.82, 1.0), (1.0, 0.62, 0.30))):
    fast_key(rim.data, 'color', per_shot(f, {1: a, 2: a, 3: a, 4: b, 5: b}), k)
fast_key(sc.view_settings, 'exposure', per_shot(f, {1: -0.9, 2: keys(f, [(100, -0.9), (140, -0.3)]), 3: -0.3, 4: -0.7, 5: -0.7}), -1)

# ---------------------------------------------------------------- drops
def mat_water():
    m = bpy.data.materials.new("water"); nt = NT(m)
    g = nt.n('ShaderNodeBsdfGlass', IOR=1.33, Roughness=0.0)
    g.inputs['Color'].default_value = (0.95, 0.98, 1.0, 1)
    # backlit sparkle: refracted low sun cannot be path-sampled (caustic), so add the glint it would make
    lw = nt.n('ShaderNodeLayerWeight', Blend=0.35)
    gold = nt.attr('gold', 'VIEW_LAYER').outputs['Fac']
    em = nt.n('ShaderNodeEmission'); em.inputs['Color'].default_value = (1.0, 0.72, 0.42, 1)
    nt.link(nt.math('MULTIPLY', nt.math('MULTIPLY', gold, 2.2), nt.math('SUBTRACT', 1.0, lw.outputs['Facing'])), em.inputs['Strength'])
    add = nt.n('ShaderNodeAddShader'); nt.link(g.outputs[0], add.inputs[0]); nt.link(em.outputs[0], add.inputs[1])
    nt.out(add)
    m.cycles.emission_sampling = 'NONE'
    return m

WM = mat_water()

def droplet(name, r):
    ob = snail.quad_sphere(name, r, 3)
    bpy.context.collection.objects.unlink(ob); coll.objects.link(ob)
    ob.data.materials.append(WM)
    ob.modifiers.new("sub", 'SUBSURF').levels = 1
    return ob


def eval_world(frame, fn):
    sc.frame_set(frame); bpy.context.view_layer.update()
    return fn()


def shell_top():
    dg = bpy.context.evaluated_depsgraph_get()
    e = shell.evaluated_get(dg); me = e.to_mesh()
    co = np.array([shell.matrix_world @ v.co for v in me.vertices]); e.to_mesh_clear()
    i = np.argmax(co[:, 2] - 0.35 * np.abs(co[:, 1]))
    return Vector(co[i])


def eye_top(tag):
    eo = pip['eyes'][tag]['eye']
    return eo.matrix_world.translation + Vector((0, 0, character.EYE_R * eo.matrix_world.to_scale()[0]))


def head_top():
    p = rig.matrix_world @ pb["S5"].tail
    return p + Vector((-0.05, 0, 0.05))


def hero_drop(name, hit_frame, target, r=0.11, fall=16, splash_n=10, drift=(0.0, 0.0)):
    d = droplet(name, r)
    g = 0.95 / fall ** 2 * 8.0          # reach target exactly at hit_frame
    t = f - hit_frame
    h0 = 0.5 * g * fall ** 2
    z = target.z + np.where(t < 0, 0.5 * g * t * t, 0.0)
    xs = target.x + np.where(t < 0, drift[0] * t, 0.0); ys = target.y + np.where(t < 0, drift[1] * t, 0.0)
    vis = ((t >= -fall) & (t <= 2)).astype(float)
    imp = np.clip(t / 2.0, 0, 1)
    sxy = np.where(t < 0, 0.92, 1.0 + 1.1 * imp) * vis
    sz = np.where(t < 0, 1.12, 1.0 - 0.75 * imp) * vis
    for k, arr in enumerate((xs, ys, z - r * (1 - sz) * 0.0)):
        fast_key(d, 'location', arr, k)
    for k, arr in enumerate((sxy, sxy, sz)):
        fast_key(d, 'scale', np.maximum(arr, 1e-4), k)
    # splash: tiny droplets on ballistic arcs
    rng = np.random.default_rng(hash(name) % 1000)
    for s in range(splash_n):
        sd = droplet(f"{name}_s{s}", r * rng.uniform(0.18, 0.32))
        a = rng.uniform(0, 2 * math.pi); vh = rng.uniform(0.035, 0.075); vz = rng.uniform(0.05, 0.10)
        tt = np.clip(t - 1, 0, None)
        life = rng.uniform(9, 14)
        alive = ((t >= 1) & (t <= life)).astype(float)
        fast_key(sd, 'location', target.x + math.cos(a) * vh * tt, 0)
        fast_key(sd, 'location', target.y + math.sin(a) * vh * tt, 1)
        fast_key(sd, 'location', target.z + 0.04 + vz * tt - 0.5 * 0.012 * tt * tt, 2)
        sh = alive * np.clip(1 - tt / life, 0.2, 1)
        for k in range(3):
            fast_key(sd, 'scale', np.maximum(sh * (1.25 if k == 2 else 0.9), 1e-4), k)
    return d


p1 = eval_world(HIT1, shell_top)
hero_drop("DROP1", HIT1, p1, 0.13, 16, 12, (0.004, 0.0))
we.location = p1 - shell.matrix_world.translation * 0
wsc = keys(f, [(HIT1, 0.0), (HIT1 + 14, 1.1), (270, 1.6)], lambda t: ease_out(t, 2.5))
for k in range(3):
    fast_key(we, 'scale', np.maximum(wsc, 1e-3), k)
we.parent = shell; we.matrix_parent_inverse = shell.matrix_world.inverted()
p2 = eval_world(HIT2, lambda: eye_top("L"))
hero_drop("DROP2", HIT2, p2, 0.085, 13, 8)
p3 = eval_world(HIT3, head_top)
hero_drop("DROP3", HIT3, p3, 0.10, 14, 10)

# ---------------------------------------------------------------- background rain (particles)
rd = droplet("RAINDROP", 0.022); rd.scale = (1, 1, 2.6); rd.location = (0, 0, -50)
rd.hide_render = False
def rain(name, count, fstart, fend, size=16):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(1.0, 0.0, 13.0))
    em = bpy.context.active_object; em.name = name
    bpy.context.collection.objects.unlink(em); coll.objects.link(em)
    em.modifiers.new("ps", 'PARTICLE_SYSTEM')
    ps = em.particle_systems[0].settings
    ps.count = count; ps.frame_start = fstart; ps.frame_end = fend; ps.lifetime = 22
    ps.emit_from = 'FACE'; ps.normal_factor = 0.0
    ps.object_align_factor = (0.4, 0.15, -24.0)
    ps.effector_weights.gravity = 0.0
    ps.render_type = 'OBJECT'; ps.instance_object = rd
    ps.particle_size = 1.0; ps.size_random = 0.5
    ps.use_rotations = False
    ps.physics_type = 'NEWTON'
    em.show_instancer_for_render = False
    em.show_instancer_for_viewport = False
    return em
rain("RAIN_LIGHT", 900, 140, 280)
rain("RAIN_GOLD", 14000, 270, 480)
# ground splashes: tiny droplets kicked up where rain lands (statistically matched to the rain rate)
sd = droplet("SPLASHDROP", 0.011); sd.location = (0, 0, -60)
bpy.ops.mesh.primitive_plane_add(size=11, location=(1.2, 0.0, 0.015))
sp = bpy.context.active_object; sp.name = "SPLASHES"
bpy.context.collection.objects.unlink(sp); coll.objects.link(sp)
sp.modifiers.new("ps", 'PARTICLE_SYSTEM')
pss = sp.particle_systems[0].settings
pss.count = 9000; pss.frame_start = 280; pss.frame_end = 480; pss.lifetime = 6; pss.lifetime_random = 0.5
pss.normal_factor = 1.6; pss.factor_random = 1.2; pss.effector_weights.gravity = 1.0
pss.render_type = 'OBJECT'; pss.instance_object = sd; pss.size_random = 0.6
sp.show_instancer_for_render = False; sp.show_instancer_for_viewport = False
for ob in [ground, body, shell] + clov:
    cm_ = ob.modifiers.new("col", 'COLLISION')
    ob.collision.use_particle_kill = True
rd.location = (0, 0, -50)



# dust motes: sunlit specks drifting in the dry noon air (S1-S2) -> the air is alive, not empty
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.009, location=(0, 0, -70))
mote = bpy.context.active_object; mote.name = "MOTE"
bpy.context.collection.objects.unlink(mote); coll.objects.link(mote)
mm_ = bpy.data.materials.new("mote"); mnt = NT(mm_)
mnt.out(principled(mnt, **{'Base Color': (1.0, 0.86, 0.62, 1), 'Roughness': 0.6,
                           'Emission Color': (1.0, 0.80, 0.55, 1), 'Emission Strength': 0.6}))
mm_.cycles.emission_sampling = 'NONE'
mote.data.materials.append(mm_)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0.0, 0.0, 1.2))
dv_ = bpy.context.active_object; dv_.name = "DUST"; dv_.scale = (5.0, 4.0, 1.3)
bpy.context.collection.objects.unlink(dv_); coll.objects.link(dv_)
dv_.modifiers.new("ps", 'PARTICLE_SYSTEM')
dps = dv_.particle_systems[0].settings
dps.count = 1200; dps.frame_start = -60; dps.frame_end = -59; dps.lifetime = 600
dps.emit_from = 'VOLUME'; dps.normal_factor = 0.0; dps.factor_random = 0.02
dps.physics_type = 'NEWTON'; dps.effector_weights.gravity = 0.0; dps.brownian_factor = 0.015; dps.drag_factor = 0.4
dps.render_type = 'OBJECT'; dps.instance_object = mote; dps.particle_size = 1.0; dps.size_random = 0.7
dv_.show_instancer_for_render = False; dv_.show_instancer_for_viewport = False
for a_ in ('visible_shadow', 'visible_diffuse', 'visible_glossy', 'visible_transmission'):
    setattr(dv_, a_, False)
fast_key(dv_, 'hide_render', np.where(f <= 168, 0, 1), -1)
# ---------------------------------------------------------------- cameras
foc = bpy.data.objects.new("FOCUS", None); coll.objects.link(foc)
def cam(name, path, look, lens, fstop):
    c = bpy.data.objects.new(name, bpy.data.cameras.new(name)); coll.objects.link(c)
    c.data.lens = lens; c.data.sensor_width = 36
    c.data.dof.use_dof = True; c.data.dof.aperture_fstop = fstop; c.data.dof.focus_object = foc
    c.data.dof.aperture_blades = 7; c.data.clip_start = 0.05
    return c

def place(c, s, pos_keys, look_keys, foc_keys=None):
    a, b = SHOTS[s]
    P = np.stack([keys(f, [(a, p0[i]), (b, p1[i])], smoother) for i in range(3) for p0, p1 in [pos_keys]], 1)
    T = np.stack([keys(f, [(a, t0[i]), (b, t1[i])], smoother) for i in range(3) for t0, t1 in [look_keys]], 1)
    for k in range(3):
        fast_key(c, 'location', P[:, k], k)
    E = np.array([list((Vector(T[i]) - Vector(P[i])).to_track_quat('-Z', 'Y').to_euler()) for i in range(len(f))])
    E = np.unwrap(E, axis=0)
    for k in range(3):
        fast_key(c, 'rotation_euler', E[:, k], k)
    return T

cams = {}
cams[1] = cam("CAM_S1", None, None, 30, 2.4)   # v2: cracks read
cams[2] = cam("CAM_S2", None, None, 50, 0.32)
cams[3] = cam("CAM_S3", None, None, 40, 0.28)
cams[4] = cam("CAM_S4", None, None, 42, 0.32)
cams[5] = cam("CAM_S5", None, None, 32, 0.32)
T1 = place(cams[1], 1, ((8.6, -6.6, 0.42), (7.3, -5.6, 0.48)), ((0.2, 0.2, 0.9), (0.1, 0.1, 0.85)))
T2 = place(cams[2], 2, ((3.0, -3.7, 1.75), (2.7, -3.35, 1.70)), ((-0.15, 0.0, 1.55), (-0.15, 0.0, 1.5)))
T3 = place(cams[3], 3, ((6.2, -1.9, 1.0), (5.7, -1.75, 1.15)), ((1.15, 0.0, 1.17), (1.2, 0.0, 1.55)))
T4 = place(cams[4], 4, ((5.4, -2.6, 0.75), (5.0, -2.35, 0.95)), ((1.0, 0.0, 1.35), (1.05, 0.0, 1.5)))
T5 = place(cams[5], 5, ((3.6, -3.2, 1.2), (8.6, -7.8, 3.9)), ((1.2, 0.0, 1.0), (1.7, 0.3, 0.6)))
# eye lights: one small lamp riding each camera, linked to the eyes only -> catchlights (the life in the eyes)
eyes_coll = bpy.data.collections.new("EYE_RECEIVERS")
for tag in "LR":
    eyes_coll.objects.link(pip['eyes'][tag]['eye'])
for s_, c_ in cams.items():
    ld = bpy.data.lights.new(f"EYELIGHT_S{s_}", 'POINT'); ld.shadow_soft_size = 0.04; ld.use_shadow = False
    lo = bpy.data.objects.new(f"EYELIGHT_S{s_}", ld); coll.objects.link(lo)
    lo.parent = c_; lo.location = (0.12, 0.18, 0.0)
    lo.light_linking.receiver_collection = eyes_coll
    fast_key(ld, 'energy', np.where(in_shot(f, s_), {1: 0.0, 2: 0.0, 3: 160.0, 4: 90.0, 5: 140.0}[s_], 0.0), -1)
# focus follows the subject per shot
FP = np.zeros((len(f), 3))
for s in SHOTS:
    m = in_shot(f, s)
    if s == 1: tgt = np.array([-0.3, 0, 1.0])
    elif s == 2: tgt = np.array([-0.2, 0, 1.6])
    elif s == 3: tgt = np.array([1.55, 0, 1.64])
    elif s == 4: tgt = np.array([1.55, 0, 1.79])
    else: tgt = np.array([1.2, 0, 1.09])
    FP[m] = tgt
FP[:, 0] += np.where(f >= 385, glide * 0.85, 0)
for k in range(3):
    fast_key(foc, 'location', FP[:, k], k)
for s, (a, b) in SHOTS.items():
    mk = sc.timeline_markers.new(f"S{s}", frame=a); mk.camera = cams[s]
sc.camera = cams[1]

# look3: sample the animated root world matrix and drive a floor-level puddle from rig-space X.
root_x_driver = water_patch.driver_add("location", 0).driver
root_x_driver.type = 'SCRIPTED'
root_x_var = root_x_driver.variables.new(); root_x_var.name = 'root_x'; root_x_var.type = 'SINGLE_PROP'
root_x_var.targets[0].id = rig; root_x_var.targets[0].data_path = 'pose.bones[\"root\"].location[0]'
root_x_driver.expression = 'root_x - (1.0 if frame >= 385 else 0.0)'
water_patch.location.y = 0.0; water_patch.location.z = 0.01
for axis, expr in ((0, '0.001 if frame < 277 else (1.0 if frame < 385 else 2.4)'),
                   (1, '0.001 if frame < 277 else (1.0 if frame < 385 else 0.65)'),
                   (2, '0.001 if frame < 277 else 1.0')):
    drv = water_patch.driver_add("scale", axis).driver
    drv.type = 'SCRIPTED'; drv.expression = expr
sc.frame_set(450); bpy.context.view_layer.update()
root_bone = rig.pose.bones["root"]
root_world_test = rig.matrix_world @ (root_bone.matrix @ root_bone.bone.head_local)
patch_world_test = water_patch.matrix_world.translation
print("WATER_PATCH_MEASURE frame=450 root_world=", tuple(round(float(v), 4) for v in root_world_test),
      "patch_world=", tuple(round(float(v), 4) for v in patch_world_test), flush=True)
sc.frame_set(1); bpy.context.view_layer.update()
# ---------------------------------------------------------------- render settings
sc.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'; prefs.get_devices()
for dv in prefs.devices:
    dv.use = dv.type == 'OPTIX'
cy = sc.cycles
cy.device = 'GPU'
cy.samples = 64; cy.adaptive_threshold = 0.02; cy.use_adaptive_sampling = True
cy.use_denoising = True
try:
    cy.denoiser = 'OPTIX'
except Exception:
    pass
cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
cy.max_bounces = 6; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 6
cy.transparent_max_bounces = 12; cy.volume_bounces = 0
cy.sample_clamp_indirect = 6.0; cy.sample_clamp_direct = 0
cy.blur_glossy = 1.0
cy.caustics_reflective = False; cy.caustics_refractive = False
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
sc.render.use_persistent_data = True
sc.view_settings.view_transform = 'AgX'
try:
    sc.view_settings.look = 'AgX - Punchy'
except Exception:
    pass
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sc.render.film_transparent = False
sc.view_layers[0].use_pass_mist = True
sc.world.mist_settings.start = 6.0; sc.world.mist_settings.depth = 30.0; sc.world.mist_settings.falloff = 'QUADRATIC'
# ---------------------------------------------------------------- compositor: aerial haze (mist pass) + soft bloom
try:
    ng = bpy.data.node_groups.new("FR_comp", "CompositorNodeTree")
    sc.compositing_node_group = ng
    ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    rl = ng.nodes.new('CompositorNodeRLayers')
    go = ng.nodes.new('NodeGroupOutput')
    mm = ng.nodes.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'; mm.use_clamp = True
    ng.links.new(rl.outputs['Mist'], mm.inputs[0])
    hz = ng.nodes.new('CompositorNodeRGB'); hz.name = "HAZE"
    mix = ng.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    ng.links.new(mm.outputs[0], mix.inputs['Factor'])
    ins = [i for i in mix.inputs if i.type == 'RGBA']
    ng.links.new(rl.outputs['Image'], ins[0]); ng.links.new(hz.outputs[0], ins[1])
    gl = ng.nodes.new('CompositorNodeGlare')
    try:
        gl.glare_type = 'BLOOM'
    except Exception:
        gl.inputs['Type'].default_value = 'Bloom'
    for k, v in (('Threshold', 1.2), ('Strength', 0.35), ('Size', 0.6), ('Saturation', 1.0)):
        if k in gl.inputs:
            try:
                gl.inputs[k].default_value = v
            except Exception as e:
                print("glare", k, e)
    mixo = [o for o in mix.outputs if o.type == 'RGBA'][0]
    ng.links.new(mixo, gl.inputs['Image'])
    ng.links.new(gl.outputs['Image'], go.inputs[0])
    hamt = per_shot(f, {1: 0.02, 2: 0.03, 3: 0.02, 4: 0.10, 5: 0.10})  # look3   # v2: depth only, no wash
    fast_key(mm.inputs[1], 'default_value', hamt, -1)
    hcol = {1: (0.95, 0.90, 0.80), 2: (0.62, 0.68, 0.76), 3: (0.55, 0.62, 0.70), 4: (1.0, 0.70, 0.40), 5: (1.0, 0.72, 0.45)}
    for k in range(3):
        fast_key(hz.outputs[0], 'default_value', per_shot(f, {s: c[k] for s, c in hcol.items()}), k)
    print("COMP OK")
except Exception as e:
    import traceback; traceback.print_exc(); print("COMP FAILED", e)
sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=os.environ.get("FILM_OUT", os.path.join(ROOT, "build", "film.blend")))
print("BUILD OK")
