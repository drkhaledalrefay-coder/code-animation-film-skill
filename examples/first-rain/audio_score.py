"""FIRST RAIN — score + synthesized SFX + mix.  uv run --with numpy --with scipy audio/score.py
Samples: VSCO-2-CE (CC0) single recorded notes. Everything else (SFX, rain, reverb, mix) is synthesized here."""
import os, re, glob, math
import numpy as np
from scipy.io import wavfile
from scipy import signal

SR = 48000
DUR = 21.0
FPS = 24
HERE = os.path.dirname(os.path.abspath(__file__))
VS = os.environ.get("AUDIO_SAMPLES_DIR", os.path.join(HERE, "vsco"))
rng = np.random.default_rng(42)
N = int(SR * DUR)
fr = lambda f: (f - 1) / FPS                    # film frame -> seconds

# ----------------------------------------------------------------- sampler
NOTE = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}


def midi(name):
    m = re.match(r'([A-Ga-g])([#b]?)(-?\d)', name)
    n = NOTE[m.group(1).upper()] + {'#': 1, 'b': -1, '': 0}[m.group(2)]
    return 12 * (int(m.group(3)) + 1) + n


def load(path):
    sr, x = wavfile.read(path)
    x = x.astype(np.float64)
    if x.dtype.kind == 'f' and np.abs(x).max() <= 1.5:
        pass
    else:
        x = x / (np.abs(x).max() + 1e-9)
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    x = x[:, :2]
    if sr != SR:
        x = signal.resample_poly(x, SR, sr, axis=0)
    return x / (np.abs(x).max() + 1e-9)


class Inst:
    def __init__(self, folder, vel_pref=None):
        self.s = []
        for p in glob.glob(os.path.join(VS, folder, "*.wav")):
            b = os.path.basename(p)
            m = re.search(r'(?:^|[_\- ])([A-Ga-g][#b]?-?\d)(?:[_\- .]|$)', b)
            if not m:
                continue
            v = re.search(r'_v(\d)', b)
            self.s.append((midi(m.group(1)), int(v.group(1)) if v else 1, p))
        assert self.s, folder
        self.cache = {}
        self.vel_pref = vel_pref

    def note(self, m, vel=1, dur=None, rel=0.6, att=0.0):
        cand = sorted(self.s, key=lambda t: (abs(t[0] - m), abs(t[1] - vel)))
        sm, sv, p = cand[0]
        if p not in self.cache:
            self.cache[p] = load(p)
        x = self.cache[p]
        ratio = 2 ** ((m - sm) / 12)
        idx = np.arange(0, len(x) - 1, ratio)
        y = np.stack([np.interp(idx, np.arange(len(x)), x[:, c]) for c in range(2)], 1)
        if dur is not None:
            n = int((dur + rel) * SR)
            y = y[:n].copy()
            if len(y) > int(dur * SR):
                k = len(y) - int(dur * SR)
                y[int(dur * SR):] *= np.linspace(1, 0, k)[:, None] ** 2
        if att > 0:
            k = min(int(att * SR), len(y))
            y[:k] *= np.linspace(0, 1, k)[:, None] ** 1.5
        return y


def place(buf, t, y, gain=1.0, pan=0.0):
    i = int(t * SR)
    if i >= len(buf):
        return
    y = y[: len(buf) - i]
    l, r = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
    buf[i:i + len(y), 0] += y[:, 0] * gain * l * 1.414
    buf[i:i + len(y), 1] += y[:, 1] * gain * r * 1.414


def n(name):
    return midi(name)


# ----------------------------------------------------------------- synth SFX
def env_exp(nsamp, tau):
    return np.exp(-np.arange(nsamp) / (tau * SR))


def plink(f0=900, f1=2100, dur=0.16, bright=1.0):
    """water drop: resonant bubble whose pitch rises fast + transient click."""
    t = np.arange(int(dur * SR)) / SR
    fsw = f0 + (f1 - f0) * (1 - np.exp(-t / 0.018))
    ph = 2 * np.pi * np.cumsum(fsw) / SR
    y = np.sin(ph) * np.exp(-t / 0.035)
    click = rng.normal(size=len(t)) * np.exp(-t / 0.0015) * 0.35 * bright
    b, a = signal.butter(2, [1500 / (SR / 2), 9000 / (SR / 2)], 'band')
    y = y + signal.lfilter(b, a, click)
    return np.stack([y, y], 1)


def splatter(dur=0.35, density=60, amp=0.25):
    """the burst of tiny droplets after an impact"""
    out = np.zeros((int(dur * SR), 2))
    for k in range(int(density * dur)):
        t = rng.uniform(0, dur) ** 1.6
        f0 = rng.uniform(1800, 4500)
        p = plink(f0, f0 * rng.uniform(1.2, 1.6), 0.05, 0.6) * amp * rng.uniform(0.2, 1.0) * (1 - t / dur)
        i = int(t * SR); m = min(len(p), len(out) - i)
        pan = rng.uniform(-0.6, 0.6)
        out[i:i + m, 0] += p[:m, 0] * (1 - pan) ; out[i:i + m, 1] += p[:m, 1] * (1 + pan)
    return out


def cicada(dur, amp=0.12):
    t = np.arange(int(dur * SR)) / SR
    x = rng.normal(size=len(t))
    b, a = signal.butter(4, [4200 / (SR / 2), 6800 / (SR / 2)], 'band')
    x = signal.lfilter(b, a, x)
    am = 0.55 + 0.45 * np.sin(2 * np.pi * 47 * t) ** 8
    swell = 0.6 + 0.4 * np.sin(2 * np.pi * 0.22 * t + 1.0)
    y = x * am * swell
    y /= np.abs(y).max()
    fade = np.clip(t / 0.6, 0, 1) * np.clip((dur - t) / 1.6, 0, 1) ** 1.5
    y *= fade
    y2 = np.roll(y, int(0.013 * SR))
    return np.stack([y, y2], 1) * amp


def wind(dur, amp=0.2, f_lo=180, f_hi=900):
    t = np.arange(int(dur * SR)) / SR
    x = rng.normal(size=(len(t), 2))
    out = np.zeros_like(x)
    # moving band-pass: sweep up then down
    nseg = 40
    edges = np.linspace(0, len(t), nseg + 1).astype(int)
    zi = None
    for k in range(nseg):
        c = f_lo + (f_hi - f_lo) * math.sin(math.pi * (k + 0.5) / nseg)
        b, a = signal.butter(2, [c * 0.6 / (SR / 2), c * 1.6 / (SR / 2)], 'band')
        seg = x[edges[k]:edges[k + 1]]
        if zi is None:
            zi = np.zeros((max(len(a), len(b)) - 1, 2))
        y, zi = signal.lfilter(b, a, seg, axis=0, zi=zi)
        out[edges[k]:edges[k + 1]] = y
    env = np.sin(np.pi * t / dur) ** 1.5
    out = out / np.abs(out).max() * env[:, None]
    return out * amp


def squelch(dur=1.1, amp=0.18):
    """soft wet slide of the body emerging: low-passed noise with slow formant wobble."""
    t = np.arange(int(dur * SR)) / SR
    x = rng.normal(size=len(t))
    out = np.zeros_like(x)
    nseg = 60; edges = np.linspace(0, len(t), nseg + 1).astype(int)
    zi = np.zeros(4)
    for k in range(nseg):
        c = 300 + 500 * (0.5 + 0.5 * math.sin(k * 0.9)) * (k / nseg)
        b, a = signal.butter(2, [c * 0.7 / (SR / 2), c * 1.4 / (SR / 2)], 'band')
        y, zi = signal.lfilter(b, a, x[edges[k]:edges[k + 1]], zi=zi)
        out[edges[k]:edges[k + 1]] = y
    env = np.minimum(t / 0.15, 1) * np.exp(-np.maximum(t - dur * 0.6, 0) / 0.15)
    out = out / np.abs(out).max() * env
    pops = np.zeros_like(out)
    for k in range(6):
        i = int(rng.uniform(0.1, dur * 0.85) * SR)
        p = plink(rng.uniform(250, 500), rng.uniform(500, 800), 0.06, 0.2)[:, 0] * 0.5
        pops[i:i + len(p)] += p[: len(pops) - i]
    y = out + pops
    return np.stack([y, y], 1) * amp


def boing(dur=0.45, amp=0.25):
    t = np.arange(int(dur * SR)) / SR
    f = 260 + 140 * np.exp(-t / 0.05) * np.cos(2 * np.pi * 14 * t)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.12)
    return np.stack([y, y], 1) * amp


def rattle(dur=0.5, amp=0.12):
    out = np.zeros((int(dur * SR), 2))
    for k in range(7):
        i = int(k / 7 * dur * SR * 0.9 + rng.uniform(0, 0.02) * SR)
        c = rng.normal(size=int(0.012 * SR)) * env_exp(int(0.012 * SR), 0.002)
        b, a = signal.butter(2, [1200 / (SR / 2), 5000 / (SR / 2)], 'band')
        c = signal.lfilter(b, a, c)
        out[i:i + len(c), 0] += c; out[i:i + len(c), 1] += c * 0.8
    return out / (np.abs(out).max() + 1e-9) * amp


def rain_bed(t0, t1, dens0, dens1, amp):
    """synth rain: filtered noise hiss + many tiny drop transients; density ramps."""
    out = np.zeros((N, 2))
    i0, i1 = int(t0 * SR), min(int(t1 * SR), N)
    L = i1 - i0
    tt = np.linspace(0, 1, L)
    hiss = rng.normal(size=(L, 2))
    b, a = signal.butter(2, [900 / (SR / 2), 7000 / (SR / 2)], 'band')
    hiss = signal.lfilter(b, a, hiss, axis=0)
    hiss = hiss / np.abs(hiss).max() * (0.15 + 0.85 * tt[:, None] ** 1.2) * 0.35
    edge = np.clip(tt * (t1 - t0) / 0.5, 0, 1) * np.clip((1 - tt) * (t1 - t0) / 0.5, 0, 1)
    if t1 >= DUR - 0.01:
        edge = np.clip(tt * (t1 - t0) / 0.5, 0, 1)
    out[i0:i1] += hiss * amp * edge[:, None]
    # discrete drops
    tcur = t0
    while tcur < t1:
        x = (tcur - t0) / (t1 - t0)
        dens = dens0 + (dens1 - dens0) * x
        tcur += rng.exponential(1 / dens)
        f0 = rng.uniform(1200, 5000)
        p = plink(f0, f0 * rng.uniform(1.1, 1.5), 0.04, rng.uniform(0.3, 1.0)) * rng.uniform(0.05, 0.25)
        pan = rng.uniform(-0.9, 0.9)
        i = int(tcur * SR); m = min(len(p), N - i)
        if m <= 0:
            break
        out[i:i + m, 0] += p[:m, 0] * (1 - pan) * amp
        out[i:i + m, 1] += p[:m, 1] * (1 + pan) * amp
    return out


def reverb_ir(t60=2.3, pre=0.02):
    n_ = int(t60 * SR)
    t = np.arange(n_) / SR
    ir = rng.normal(size=(n_, 2)) * np.exp(-6.9 * t / t60)[:, None]
    b, a = signal.butter(1, 6000 / (SR / 2))
    ir = signal.lfilter(b, a, ir, axis=0)
    ir = np.vstack([np.zeros((int(pre * SR), 2)), ir])
    return ir / np.sqrt((ir ** 2).sum(0))


def conv_reverb(x, ir, wet=0.3):
    y = np.stack([signal.fftconvolve(x[:, c], ir[:, c])[: len(x)] for c in range(2)], 1)
    return x * (1 - wet) + y * wet


# ----------------------------------------------------------------- score
def main():
    music = np.zeros((N, 2)); sfx = np.zeros((N, 2)); amb = np.zeros((N, 2))
    cello = Inst("Strings/Cello Section/susvib")
    viola = Inst("Strings/Viola Section/susvib")
    vln = Inst("Strings/Violin Section/susVib")
    pizz = Inst("Strings/Violin Section/Pizz")
    harp = Inst("Strings/Harp")
    glock = Inst("Percussion/Glock")
    bass = Inst("Strings/Solo Contrabass/SusNV")
    clar = Inst("Woodwinds/Clarinet/susLong")

    # ---- S1 (0-4 s): heat, stillness. Drone D, cello motif in D minor.
    place(music, 0.0, bass.note(n('D2'), 1, 7.0, 1.2, att=1.5), 0.30, -0.2)
    place(music, 0.2, cello.note(n('D3'), 1, 6.6, 1.0, att=1.8), 0.20, -0.3)
    place(music, 0.6, vln.note(n('A5'), 1, 5.6, 1.0, att=2.0), 0.06, 0.4)
    motif_m = [('A3', 1.05, 0.75), ('D4', 1.80, 0.6), ('E4', 2.40, 0.6), ('F4', 3.00, 2.9)]
    for nm, t, d in motif_m:
        place(music, t, cello.note(n(nm), 1, d, 0.9, att=0.12), 0.42, 0.1)
    place(amb, 0.0, cicada(fr(140) / 1.0, 0.10))   # cicadas fall silent as the cloud covers the sun

    # ---- S2 (4-7 s): cloud sweeps in; tension chord; the drop falls -> PLINK, then silence
    t_cloud = fr(100)
    place(amb, t_cloud - 0.3, wind(3.2, 0.16, 140, 700))
    for nm, g in (('Bb3', 0.16), ('D4', 0.12), ('G3', 0.15)):
        place(music, t_cloud, viola.note(n(nm), 1, 1.9, 0.7, att=1.0), g, -0.2)
    place(music, t_cloud + 0.4, vln.note(n('C#5'), 1, 1.5, 0.6, att=0.9), 0.08, 0.4)   # leading-tone ache
    t_hit1 = fr(150)
    place(music, t_hit1 - 0.7, vln.note(n('A5'), 1, 0.55, 0.15, att=0.5), 0.05, 0.2)
    place(sfx, t_hit1, plink(700, 1700, 0.22), 0.55)
    place(sfx, t_hit1 + 0.01, splatter(0.35, 70, 0.6), 0.5)
    place(music, t_hit1, pizz.note(n('D5'), 1, 0.4, 0.3), 0.35, 0.15)
    place(music, t_hit1 + 0.03, glock.note(n('D6'), 1, 0.9, 1.5), 0.10, 0.3)
    # light first rain begins
    amb += rain_bed(fr(150) + 0.8, fr(277) + 0.5, 1.5, 10, 0.55)

    # ---- S3 (7-11.5 s): tremble, emerge (harp rising), eyes open (glock), drop 2 on the eye (boing)
    place(sfx, fr(176), rattle(0.45, 0.10))
    place(sfx, fr(186), squelch(1.2, 0.15))
    arp = ['D3', 'F3', 'A3', 'D4', 'F4', 'A4']
    for k, nm in enumerate(arp):
        place(music, fr(188) + k * 0.16, harp.note(n(nm), 1, 1.4, 1.2), 0.26, -0.3 + k * 0.1)
    place(music, fr(188), cello.note(n('D3'), 1, 3.0, 1.0, att=0.8), 0.18, -0.2)
    place(music, fr(229), glock.note(n('A5'), 1, 0.8, 1.5), 0.14, 0.3)
    place(music, fr(240), clar.note(n('E4'), 1, 0.7, 0.4, att=0.05), 0.12, 0.1)       # "huh?"
    t_hit2 = fr(250)
    place(sfx, t_hit2, plink(1100, 2600, 0.15), 0.45, 0.2)
    place(sfx, t_hit2 + 0.01, splatter(0.25, 60, 0.5), 0.4, 0.2)
    place(sfx, t_hit2 + 0.02, boing(0.45, 0.22), 1.0, 0.25)
    for k, nm in enumerate(['A4', 'D5']):                 # tiptoe peek again
        place(music, fr(262) + k * 0.33, pizz.note(n(nm), 1, 0.3, 0.3), 0.25, 0.2)

    # ---- S4 (11.5-16 s): golden. Motif in D MAJOR (F#), full strings + harp.
    t4 = fr(277)
    place(music, t4 - 0.25, harp.note(n('D2'), 1, 2.5, 2.0), 0.3, -0.2)
    for nm, g, p in (('D3', 0.22, -0.3), ('A3', 0.17, -0.1), ('F#4', 0.12, 0.2)):
        place(music, t4, viola.note(n(nm), 1, 4.6, 1.4, att=0.9) if nm != 'D3' else cello.note(n(nm), 1, 4.6, 1.4, att=0.9), g, p)
    place(music, t4, bass.note(n('D2'), 1, 4.6, 1.6, att=1.0), 0.24, -0.1)
    motif_M = [('A4', t4 + 0.55, 0.7), ('D5', t4 + 1.25, 0.6), ('E5', t4 + 1.85, 0.6), ('F#5', t4 + 2.45, 2.0)]
    for nm, t, d in motif_M:
        place(music, t, vln.note(n(nm), 2, d, 1.0, att=0.15), 0.40, 0.25)
        place(music, t, cello.note(n(nm) - 12, 1, d, 1.0, att=0.15), 0.18, -0.25)
    for k, nm in enumerate(['D4', 'F#4', 'A4', 'D5', 'F#5', 'A5', 'D6']):
        place(music, t4 + 0.4 + k * 0.11, harp.note(n(nm), 1, 1.2, 1.5), 0.17, -0.4 + k * 0.13)
    t_hit3 = fr(333)
    place(sfx, t_hit3, plink(900, 2300, 0.18), 0.45)
    place(sfx, t_hit3 + 0.01, splatter(0.3, 60, 0.5), 0.4)
    for k, nm in enumerate(['A5', 'B5', 'C#6', 'D6', 'E6', 'F#6']):   # happy shiver sparkle
        place(music, t_hit3 + 0.05 + k * 0.05, glock.note(n(nm), 1, 0.4, 1.2), 0.08, -0.3 + k * 0.12)
    place(music, fr(352), clar.note(n('A4'), 1, 1.0, 0.6, att=0.1), 0.12, 0.0)
    place(music, fr(352) + 0.5, clar.note(n('B4'), 1, 0.5, 0.4, att=0.1), 0.10, 0.0)
    amb += rain_bed(fr(277) - 0.5, DUR, 14, 26, 0.7)

    # ---- S5 (16-20 s): resolution D - G/D - D, glock sparkles, warm fade.
    t5 = fr(385)
    chords = [(t5, ['D3', 'A3', 'F#4', 'A4']), (t5 + 1.5, ['D3', 'B3', 'G4', 'B4']), (t5 + 2.6, ['D3', 'A3', 'F#4', 'D5'])]
    for t, notes in chords:
        for k, nm in enumerate(notes):
            ins = cello if k == 0 else (viola if k < 3 else vln)
            place(music, t, ins.note(n(nm), 1, 1.6 if t < t5 + 2.5 else 2.6, 1.6, att=0.4), 0.16, -0.3 + k * 0.2)
    place(music, t5, bass.note(n('D2'), 1, 4.5, 1.5, att=0.6), 0.2)
    for k, nm in enumerate(['D6', 'A5', 'F#5', 'D6', 'A6']):
        place(music, t5 + 0.6 + k * 0.62, glock.note(n(nm), 1, 0.8, 1.6), 0.07, -0.5 + k * 0.25)
    place(music, t5 + 2.6, harp.note(n('D3'), 1, 2.5, 2.0), 0.25)
    place(music, t5 + 2.62, harp.note(n('A3'), 1, 2.5, 2.0), 0.2)
    place(music, t5 + 2.64, harp.note(n('F#4'), 1, 2.5, 2.0), 0.18)

    # ---- mix
    music = conv_reverb(music, reverb_ir(2.6), 0.32)
    sfx = conv_reverb(sfx, reverb_ir(0.9, 0.005), 0.18)
    amb = conv_reverb(amb, reverb_ir(1.4, 0.01), 0.25)
    hp = lambda x, fc: signal.sosfiltfilt(signal.butter(2, fc / (SR / 2), 'high', output='sos'), x, axis=0)
    music = hp(music, 38); sfx = hp(sfx, 70); amb = hp(amb, 90)
    mix = music * 0.9 + sfx * 1.0 + amb * 0.8
    t = np.arange(N) / SR
    fade = np.clip((DUR - 0.6 - t) / 1.1, 0, 1) ** 1.5 * np.clip(t / 0.25, 0, 1)
    mix *= fade[:, None]
    b, a = signal.butter(2, 28 / (SR / 2), 'high')
    mix = signal.lfilter(b, a, mix, axis=0)
    pk = np.abs(mix).max()
    mix = mix / pk * 0.89
    mix = np.tanh(mix * 1.05) / np.tanh(1.05) * 0.89     # gentle soft limit, no hard clipping
    out = os.path.join(HERE, "first_rain_mix.wav")
    wavfile.write(out, SR, (mix * 32767).astype(np.int16))
    for nm, x in (("stem_music", music), ("stem_sfx", sfx), ("stem_amb", amb)):
        wavfile.write(os.path.join(HERE, nm + ".wav"), SR, (x / (np.abs(x).max() + 1e-9) * 0.8 * 32767).astype(np.int16))
    print("MIX", out, "peak", np.abs(mix).max())


if __name__ == "__main__":
    main()
