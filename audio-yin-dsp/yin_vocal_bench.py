#!/usr/bin/env python3
"""Zero-dependency Python 3 vocal pitch DSP benchmark matching PitchArc's YIN + 1.0.2 octave cleaner."""
import math, random, statistics

SR = 48000.0

def cents_err(meas, ref):
    return 1200.0 * math.log2(meas / ref)

def biquad_butterworth(fc, sr, highpass):
    w = 2.0 * math.pi * fc / sr
    cw, sw = math.cos(w), math.sin(w)
    a = sw / math.sqrt(2.0)
    a0 = 1.0 + a
    b0 = ((1.0 + cw) * 0.5 if highpass else (1.0 - cw) * 0.5) / a0
    b1 = (-(1.0 + cw) if highpass else (1.0 - cw)) / a0
    return (b0, b1, b0, (-2.0 * cw) / a0, (1.0 - a) / a0)

def apply_biquad(x, c):
    b0, b1, b2, a1, a2 = c
    y = [0.0] * len(x)
    x1 = x2 = y1 = y2 = 0.0
    for i, x0 in enumerate(x):
        y0 = b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        y[i], x2, x1, y2, y1 = y0, x1, x0, y1, y0
    return y

def vocal_bandpass(samples, sr=SR):
    mean = sum(samples) / len(samples)
    centered = [v - mean for v in samples]
    pad = min(256, len(centered) - 1)
    f0, fn = centered[0], centered[-1]
    padded = ([2.0 * f0 - centered[pad - i] for i in range(pad)]
              + centered
              + [2.0 * fn - centered[len(centered) - 2 - i] for i in range(pad)])
    out = apply_biquad(apply_biquad(padded, biquad_butterworth(48.0, sr, True)),
                       biquad_butterworth(2600.0, sr, False))
    return out[pad:pad + len(centered)]

def naive_dft_peak(samples, sr=SR, min_f=70.0, max_f=1100.0):
    n = len(samples)
    best_f, best_p = 0.0, -1.0
    for k in range(int(min_f * n / sr), int(max_f * n / sr) + 1):
        ang = 2.0 * math.pi * k / n
        re = sum(samples[i] * math.cos(ang * i) for i in range(n))
        im = sum(samples[i] * math.sin(ang * i) for i in range(n))
        p = re * re + im * im
        if p > best_p:
            best_p, best_f = p, k * sr / n
    return best_f

def yin_detect(samples, sr=SR, use_bp=True, interp_on="diff", thr=0.15):
    x = vocal_bandpass(samples, sr) if use_bp else samples
    half = len(x) // 2
    min_lag = max(2, int(sr / 1155.0))
    max_lag = min(half - 2, int(math.ceil(sr / 73.6)))
    diff = [0.0] * (max_lag + 1)
    for tau in range(1, max_lag + 1):
        diff[tau] = sum((x[j] - x[j + tau]) ** 2 for j in range(half))
    cmndf = [1.0] * (max_lag + 1)
    run = 0.0
    for tau in range(1, max_lag + 1):
        run += diff[tau]
        cmndf[tau] = (diff[tau] * tau / run) if run > 1e-12 else 1.0
    best, t = -1, min_lag
    while t <= max_lag:
        if cmndf[t] < thr:
            while t + 1 <= max_lag and cmndf[t + 1] < cmndf[t]:
                t += 1
            best = t
            break
        t += 1
    if best == -1:
        best = min(range(min_lag, max_lag + 1), key=lambda k: cmndf[k])
    vals = diff if interp_on == "diff" else cmndf
    c = best
    if 1 < c < max_lag:
        if vals[c - 1] < vals[c]: c -= 1
        elif vals[c + 1] < vals[c]: c += 1
    s0, s1, s2 = vals[c - 1], vals[c], vals[c + 1]
    denom = 2.0 * (2.0 * s1 - s2 - s0)
    shift = max(-0.5, min(0.5, (s2 - s0) / denom)) if abs(denom) > 1e-12 else 0.0
    return sr / (c + shift), 1.0 - cmndf[best]

def clean_octave_glitches(frames):
    out = [dict(f) for f in frames]
    def stable(s):
        if s < 0 or s + 3 > len(frames): return None
        grp = frames[s:s + 3]
        notes = [f["midi"] for f in grp if f["midi"] is not None and f["conf"] >= 0.8]
        if len(notes) != 3 or max(notes) - min(notes) >= 0.8 or grp[2]["t"] - grp[0]["t"] >= 0.1:
            return None
        return statistics.median(notes)
    for i, fr in enumerate(frames):
        left = stable(i - 3)
        if left is None or fr["midi"] is None or fr["t"] - frames[i - 1]["t"] >= 0.06:
            continue
        shift = round((fr["midi"] - left) / 12.0) * 12.0
        if abs(shift) not in (12.0, 24.0) or abs(fr["midi"] - shift - left) >= 0.85:
            continue
        j = i
        while (j < len(frames) and frames[j]["t"] - fr["t"] <= 0.31
               and frames[j]["t"] - frames[j - 1]["t"] < 0.06
               and frames[j]["midi"] is not None and abs(frames[j]["midi"] - fr["midi"]) < 1.0):
            j += 1
        right = stable(j)
        if (j > i and right is not None and abs(right - left) <= 4.25
                and frames[j]["t"] - fr["t"] <= 0.31 and frames[j]["t"] - frames[j - 1]["t"] < 0.06
                and (j - i <= 3 or all(frames[k]["conf"] < 0.95 for k in range(i, j)))):
            for k in range(i, j):
                out[k]["midi"] = frames[k]["midi"] - shift
    return out

def synth(f0, amps, rumble=(0.0, 0.0), hiss=(0.0, 0.0), noise=0.0, seed=42, n=2048):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        t = i / SR
        v = sum(a * math.sin(2.0 * math.pi * f0 * (h + 1) * t) for h, a in enumerate(amps))
        if rumble[0]: v += rumble[0] * math.sin(2.0 * math.pi * rumble[1] * t)
        if hiss[0]:   v += hiss[0] * math.sin(2.0 * math.pi * hiss[1] * t)
        if noise:     v += noise * rng.uniform(-1.0, 1.0)
        out.append(v)
    return out

if __name__ == "__main__":
    cases = [
        ("C1: Baritone A2 110.0Hz (2.4x 2nd harm)", 110.0, synth(110.0, (0.35, 0.85, 0.50, 0.25), noise=0.05)),
        ("C2: Tenor C3 130.8Hz + 25Hz desk rumble", 130.8128, synth(130.8128, (0.45, 0.75, 0.35), rumble=(1.8, 25.0), noise=0.08, seed=7)),
        ("C3: Tenor C3 130.8Hz + 50Hz mains hum", 130.8128, synth(130.8128, (0.55, 0.85, 0.40), rumble=(0.55, 50.0), noise=0.06, seed=9)),
        ("C4: Soprano A4 440Hz + 30Hz pop + 7.2k hiss", 440.0, synth(440.0, (0.60, 0.45, 0.20), rumble=(1.2, 30.0), hiss=(0.35, 7200.0), noise=0.20, seed=7)),
    ]
    print(f"{'Case':44s} | {'DFT2048':>14s} | {'YIN(noBP)':>14s} | {'YIN(CMNDF)':>15s} | {'YIN(raw d)':>15s}")
    print("-" * 112)
    for name, ref, sig in cases:
        f_dft = naive_dft_peak(sig)
        f_nobp, _ = yin_detect(sig, use_bp=False, interp_on="diff")
        f_cm, _ = yin_detect(sig, use_bp=True, interp_on="cmndf")
        f_raw, _ = yin_detect(sig, use_bp=True, interp_on="diff")
        print(f"{name:44s} | {f_dft:6.1f}({cents_err(f_dft,ref):+5.0f}c) | {f_nobp:6.1f}({cents_err(f_nobp,ref):+5.0f}c) | {f_cm:6.2f}({cents_err(f_cm,ref):+6.1f}c) | {f_raw:6.2f}({cents_err(f_raw,ref):+6.1f}c)")
    frames = [{"t": i / 50.0, "midi": 69.0 if (i == 20 or 60 <= i < 120) else 57.0, "conf": 0.99} for i in range(150)]
    naive_f = [dict(f, midi=57.0 if abs(f["midi"] - 57.0) > 6.0 else f["midi"]) for f in frames]
    clean_f = clean_octave_glitches(frames)
    print("\nCase 5 (50fps: 1-frame A4 glitch @20 + 1.2s sustained A4 leap @60..119):")
    print(f"  Naive folder    -> @20: MIDI {naive_f[20]['midi']:.1f} (fixed), @80: MIDI {naive_f[80]['midi']:.1f} (CRUSHED -1200c)")
    print(f"  Bracketed 1.0.2 -> @20: MIDI {clean_f[20]['midi']:.1f} (fixed), @80: MIDI {clean_f[80]['midi']:.1f} (PRESERVED 0.0c)")
