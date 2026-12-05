"""flicker metric: mean |frame_t - frame_t-1| in static-ish regions (low gradient, far from motion)."""
import sys, os, numpy as np, cv2
def seq(d):
    fs = sorted(x for x in os.listdir(d) if x.endswith('.png'))
    return [cv2.imread(os.path.join(d, x), cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535 for x in fs]
for d in sys.argv[1:]:
    S = seq(d)
    diffs = []
    for a, b in zip(S[:-1], S[1:]):
        crop = (slice(40, 400), slice(40, 600))          # upper-left background
        diffs.append(np.abs(a[crop] - b[crop]).mean() * 255)
    print(f"{d}: mean frame-to-frame diff (8-bit levels) {np.mean(diffs):.3f}  max {np.max(diffs):.3f}")
