"""Final render inside a hard time budget.  python render_budget.py OUTDIR BUDGET_S CALIB_JSON
CALIB_JSON: {"1": [a, b], ...}  per-frame seconds model t = a + b*spp measured at final resolution.
Renders shot by shot; before each shot it re-plans samples from the time left and the measured slowdown."""
import subprocess, sys, os, time, json, re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))

def blender():
    common = os.path.join(ROOT, "scripts", "common.py")
    if os.path.exists(common):
        sys.path.insert(0, os.path.dirname(common))
        from common import find_blender
        return os.environ.get("BLENDER") or find_blender()
    import glob
    candidates = glob.glob(r"C:\Program Files\Blender Foundation\Blender 5.*\blender.exe")
    mac = "/Applications/Blender.app/Contents/MacOS/Blender"
    if os.path.exists(mac):
        candidates.append(mac)
    if candidates:
        return os.environ.get("BLENDER") or candidates[0]
    raise SystemExit("Set BLENDER to the Blender executable")

B = blender()
_film = os.path.join(ROOT, "film.json")
if os.path.exists(_film):
    _shots = json.load(open(_film))["shots"]
    SHOTS = {int(x["name"]): (x["start"], x["end"]) for x in _shots}
    WEIGHT = {int(x["name"]): x["weight"] for x in _shots}
else:
    # FIRST RAIN shot table; see film.json
    SHOTS = {1: (1, 96), 2: (97, 168), 3: (169, 276), 4: (277, 384), 5: (385, 480)}
    WEIGHT = {1: 0.9, 2: 1.0, 3: 1.25, 4: 1.2, 5: 0.9}
out, budget = sys.argv[1], float(sys.argv[2])
model = {int(k): v for k, v in json.load(open(sys.argv[3])).items()}
t0 = time.time(); slow = 1.0
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
log = open(os.path.join(os.path.dirname(os.path.abspath(out)), "render_budget.log"), "a")


def say(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); log.write(s + "\n"); log.flush()


def n_left(s):
    a, b = SHOTS[s]
    return sum(1 for f in range(a, b + 1) if not os.path.exists(os.path.join(out, f"f{f:04d}.png")))


for s in SHOTS:
    left = budget - (time.time() - t0)
    rest = [k for k in SHOTS if k >= s]
    fixed = sum(n_left(k) * model[k][0] * slow for k in rest)
    var = sum(n_left(k) * model[k][1] * WEIGHT[k] * slow for k in rest)
    spp = int(max(16, min(256, (left * 0.97 - fixed) / max(var, 1e-6) * WEIGHT[s])))
    say(f"[{time.time() - t0:6.0f}s] shot {s}: {n_left(s)} frames @ {spp} spp  left {left:.0f}s  slow x{slow:.2f}")
    a, b = SHOTS[s]
    p = subprocess.Popen([B, "-b", os.environ.get("BLEND", os.path.join(ROOT, "build", "film.blend")), "--python", os.path.join(HERE, "render.py"),
                          "--", out, "100", str(spp), f"{a}-{b}"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    times = []
    for line in p.stdout:
        m = re.match(r"FRAME (\d+) ([\d.]+)s", line)
        if m:
            times.append(float(m.group(2)))
            if int(m.group(1)) % 12 == 0:
                say(f"   f{m.group(1)} {times[-1]:.1f}s  elapsed {time.time() - t0:.0f}s")
        if "Traceback" in line or "Error:" in line:
            say("   !!", line.strip())
    p.wait()
    if len(times) > 4:
        pred = model[s][0] + model[s][1] * spp
        slow = 0.5 * slow + 0.5 * (sum(times[2:]) / len(times[2:])) / pred
        say(f"   shot {s} done {sum(times) / len(times):.1f}s/frame (model {pred:.1f}s)")
say(f"RENDER COMPLETE {time.time() - t0:.0f}s")
