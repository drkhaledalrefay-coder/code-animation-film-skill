"""Temporal stabiliser: motion-compensated blend of neighbouring frames to remove low-sample shimmer.
uv run --with numpy --with opencv-python-headless finish.py IN_DIR OUT_DIR
Within each shot, frame t is blended with prev/next frames warped onto it by optical flow. Pixels where the
warped neighbour disagrees (occlusion, fast motion, rain streaks) keep the original, so nothing ghosts."""
import sys, os, json, numpy as np, cv2
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
_FILM = os.path.abspath(os.path.join(HERE, "..", "..", "film.json"))
if os.path.exists(_FILM):
    SHOTS = [(x["start"], x["end"]) for x in json.load(open(_FILM))["shots"]]
else:
    # FIRST RAIN shot table; see film.json
    SHOTS = [(1, 96), (97, 168), (169, 276), (277, 384), (385, 480)]
IN, OUT = sys.argv[1], sys.argv[2]


def shot_of(f):
    for a, b in SHOTS:
        if a <= f <= b:
            return a, b


def load(f):
    p = os.path.join(IN, f"f{f:04d}.png")
    return cv2.imread(p, cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535.0


def gray(x):
    g = cv2.cvtColor(x, cv2.COLOR_BGR2GRAY)
    return np.clip(np.sqrt(g) * 255, 0, 255).astype(np.uint8)


DIS = None


def warp(src, src_g, dst_g):
    global DIS
    if DIS is None:
        DIS = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    flow = DIS.calc(dst_g, src_g, None)          # dst -> src displacement
    h, w = dst_g.shape
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    return cv2.remap(src, gx + flow[..., 0], gy + flow[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def job(f):
    a, b = shot_of(f)
    cur = load(f); cg = gray(cur)
    acc = cur.copy(); wsum = np.ones(cur.shape[:2], np.float32)
    for nb in (f - 1, f + 1):
        if nb < a or nb > b:
            continue
        x = load(nb)
        wx = warp(x, gray(x), cg)
        d = np.abs(wx - cur).max(-1)
        # agreement weight: tolerate sample noise, reject real differences
        tol = 0.012 + 0.06 * np.sqrt(np.clip(cur.max(-1), 0, 1))
        w = np.clip(1 - (d / tol - 1), 0, 1) * 0.6
        w = cv2.GaussianBlur(w, (0, 0), 1.2)
        acc += wx * w[..., None]; wsum += w
    out = acc / wsum[..., None]
    cv2.imwrite(os.path.join(OUT, f"f{f:04d}.png"), np.clip(out * 65535, 0, 65535).astype(np.uint16))
    return f


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    frames = sorted(int(n[1:5]) for n in os.listdir(IN) if n.endswith('.png'))
    todo = [f for f in frames if not os.path.exists(os.path.join(OUT, f"f{f:04d}.png"))]
    with ProcessPoolExecutor(6) as ex:
        for f in ex.map(job, todo):
            if f % 24 == 0:
                print("FINISH", f, flush=True)
    print("FINISH DONE", flush=True)
