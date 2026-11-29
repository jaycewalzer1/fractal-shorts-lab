"""Round 3 audio: soft wind bed + a glass-family voice (render/asmr.py) + a few gentle one-off cues.

All synthesized here, nothing sampled. No beat, no tick, no footsteps, no riser: cues are single events at the
times the spec gives (a soft distant boom when someone is out, a low whoosh, a glass chime, a soft landing).
48 kHz stereo, exactly nf x 1600 samples, -14 LUFS integrated with a -2 dBFS sample ceiling (true peak checked
after encoding by the QA step).

spec keys:
  audio_style  "r3"            (marks this mixer)
  audio_bed    {"wind": 0.5, "glass": "asmr_glass_chimes", "glass_gain": 0.6, "seed": 3, "drone": 0.0}
  audio_cues   [[t, kind, gain], ...]  kind: boom | whoosh | chime | land | shimmer | hush
  loop         true: tails wrap onto the start (the file loops); false: 25 ms fade at both ends
"""
import os, sys, json, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import asmr

SR = 48000
SPF = 1600


def env(m, attack, decay):
    t = np.arange(m) / SR
    a = np.minimum(t / max(attack, 1e-4), 1.0)
    a = 0.5 * (1 - np.cos(np.pi * a))
    return a * np.exp(-np.maximum(t - attack, 0) / decay)


def lowpass(x, fc):
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(np.fft.rfft(x) / np.sqrt(1 + (f / fc) ** 4), len(x))


def cue(kind, rng):
    if kind == "boom":           # far away: a dull low thump with a slow soft tail, no crack
        m = int(2.2 * SR)
        t = np.arange(m) / SR
        body = np.sin(2 * np.pi * (52 * t - 6 * t * t)) * env(m, 0.03, 0.55)
        rum = lowpass(rng.standard_normal(m), 140) * env(m, 0.05, 0.8) * 2.5
        x = body + rum
        echo = np.zeros(m)
        d = int(0.42 * SR)
        echo[d:] = x[:m - d] * 0.28
        return lowpass(x + echo, 220)
    if kind == "whoosh":         # air moving past, a slow swell and fall
        m = int(1.2 * SR)
        n = lowpass(rng.standard_normal(m), 1800)
        w = np.sin(np.pi * np.arange(m) / m) ** 2
        return n * w * 0.6
    if kind == "chime":          # one soft glass strike
        m = int(2.5 * SR)
        t = np.arange(m) / SR
        f0 = 784.0
        x = sum(g * np.sin(2 * np.pi * f0 * r * t) * np.exp(-t / tau) for r, g, tau in
                [(1.0, 1.0, 1.4), (2.405, 0.3, 0.7), (4.53, 0.1, 0.3)])
        return x * np.minimum(t / 0.005, 1) * 0.6
    if kind == "land":           # soft landing on blocks: a muffled low thud, once
        m = int(0.6 * SR)
        t = np.arange(m) / SR
        x = np.sin(2 * np.pi * 70 * t * np.exp(-t * 6)) * env(m, 0.004, 0.09) + lowpass(rng.standard_normal(m), 400) * env(m, 0.002, 0.05) * 0.6
        return x * 0.9
    if kind == "shimmer":        # a soft rising glassy wash (the gate), not a riser: short and quiet
        m = int(2.0 * SR)
        t = np.arange(m) / SR
        x = np.zeros(m)
        for k, f in enumerate([523.25, 659.25, 783.99, 1046.5, 1318.5]):
            x += np.sin(2 * np.pi * f * t + k) * np.exp(-((t - 0.25 * k - 0.4) / 0.45) ** 2) * 0.3
        return x
    if kind == "hush":           # a breath of filtered noise
        m = int(1.6 * SR)
        return lowpass(rng.standard_normal(m), 900) * np.sin(np.pi * np.arange(m) / m) ** 3 * 0.5
    raise ValueError(kind)


def make(spec, path, nf):
    n = nf * SPF
    dur = n / SR
    bed = spec.get("audio_bed", {})
    rng = np.random.default_rng(bed.get("seed", 3))
    f = asmr.freqs(n, SR)
    L = np.zeros(n)
    R = np.zeros(n)
    w = bed.get("wind", 0.5)
    if w:
        for ch, k in ((L, 0), (R, 1)):
            x = asmr.noise(n, np.random.default_rng(bed.get("seed", 3) * 10 + k), f, tilt=2.0, lo=60, hi=900)
            ch += w * 0.22 * x * (0.65 + 0.35 * asmr.slow_random(n, np.random.default_rng(40 + k), 3))
    if bed.get("drone"):
        t = np.arange(n) / SR
        fz = asmr.whole(55.0, dur) if hasattr(asmr, "whole") else 55.0
        dr = bed["drone"] * 0.08 * (np.sin(2 * np.pi * fz * t) + 0.5 * np.sin(2 * np.pi * fz * 1.5 * t))
        L += dr
        R += dr
    g = bed.get("glass")
    if g:
        x = asmr.synth(g, n, SR, spec={"audio_seed": bed.get("seed", 3), "audio_lufs": -16.0})
        gg = bed.get("glass_gain", 0.6)
        L += x * gg
        R += x * gg
    cues = []
    loop = spec.get("loop", False)
    for c in spec.get("audio_cues", []):
        at, kind = c[0], c[1]
        gain = c[2] if len(c) > 2 else 1.0
        pan = c[3] if len(c) > 3 else 0.0
        x = cue(kind, rng) * gain
        i0 = int(at * SR)
        if loop:
            asmr.place(L, i0, x * (1 - pan) ** 0.5)
            asmr.place(R, i0, x * (1 + pan) ** 0.5)
        else:
            m = min(len(x), n - i0)
            if m > 0:
                L[i0:i0 + m] += x[:m] * (1 - pan) ** 0.5
                R[i0:i0 + m] += x[:m] * (1 + pan) ** 0.5
        cues.append([round(at, 3), kind, gain])
    st = np.stack([L, R], 1)
    st -= st.mean(0)
    target = spec.get("audio_lufs", -14.0)
    def loud(s):     # BS.1770 sums the two channels' power (approximately: per-channel gated loudness)
        return 10 * np.log10(10 ** (asmr.lufs(s[:, 0], SR) / 10) + 10 ** (asmr.lufs(s[:, 1], SR) / 10))
    for _ in range(8):
        st *= 10 ** ((target - loud(st)) / 20)
        st = np.stack([asmr.limit(st[:, 0], SR), asmr.limit(st[:, 1], SR)], 1)
        if abs(loud(st) - target) < 0.1:
            break
    if not loop:
        k = int(0.025 * SR)
        st[:k] *= np.linspace(0, 1, k)[:, None]
        st[-k:] *= np.linspace(1, 0, k)[:, None]
    with wave.open(path, "w") as wv:
        wv.setnchannels(2); wv.setsampwidth(2); wv.setframerate(SR)
        wv.writeframes((np.clip(st, -1, 1) * 32767).astype(np.int16).tobytes())
    return {"cues": cues, "bed": bed, "lufs_target": target}
