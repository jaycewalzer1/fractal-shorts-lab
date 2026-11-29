"""Soft, close-mic "satisfying" sound styles for the fractal Shorts, all synthesized here in numpy.

Why: 2026-11-28 night Jayce: "i really fucking hate the metronome sound effect the pulse audios all suck, the
sounds should be 'satisfying' like asmr". No samples, recordings or downloaded audio: every sound below is
built from noise and sines in this file.

Styles (zoom.make_audio dispatches every name in STYLES here):
  asmr_sand     kinetic-sand cutting: dense soft grains in slow irregular strokes, a little low squish under them
  asmr_glass    sparse soft crystal taps (modal synthesis, inharmonic partials, pentatonic), long shimmering tails
  asmr_bubbles  small water bubbles and droplets (rising chirped sines), sometimes in little clusters, over a quiet
                water bed
  asmr_rain     soft rain on a window (fine patter, a few closer drops, a wash) over a warm low hum that swells
                mid-loop
  asmr_velvet   a breathy brown-noise whoosh through a slowly moving band-pass, with a faint warm drone

Rules every style keeps:
  * Nothing on a grid. Event times come from gamma-distributed gaps, so there is no beat or tick to count.
  * Exactly periodic over n samples. Noise beds are made in the frequency domain (an FFT of n bins is periodic by
    construction), every filter is applied circularly, event tails that run past the end wrap onto the start, and
    every tone or slow LFO has a whole number of cycles per loop. So the wrap needs no crossfade and has no dip.
  * Soft: a circular high-pass at 70 Hz (no sub rumble) and a gentle roll-off above ~7 kHz (no harsh highs).
  * Level: integrated loudness set to -16 LUFS (BS.1770 K-weighting with gating, measured on the loop itself),
    then a circular look-ahead limiter holds the sample peak at -2 dBFS so the AAC true peak stays under -1 dBFS.
  * Tied to the picture: `rate` (zoom speed, D / dur / 3.5, about 1 for a normal zoom) sets density and
    brightness, and the seam-ease speed profile (spec seam_ease, when given) makes the texture thin out and
    darken as the zoom slows into the loop point and pick up again after it.
"""
import numpy as np

STYLES = ("asmr_sand", "asmr_glass", "asmr_bubbles", "asmr_rain", "asmr_velvet")
TARGET_LUFS = -16.0
CEIL_DB = -2.0


# ---------------------------------------------------------------- circular building blocks
def freqs(n, sr):
    return np.fft.rfftfreq(n, 1 / sr)


def circ_filter(x, mag):
    """Filter a periodic signal by a magnitude response given on the rfft bins (zero phase, circular)."""
    return np.fft.irfft(np.fft.rfft(x) * mag, len(x))


def band(f, lo, hi, order=2):
    """Smooth band-pass magnitude (Butterworth-like, no phase): high-pass at lo, low-pass at hi."""
    f = np.maximum(f, 1e-3)
    hp = 1 / np.sqrt(1 + (lo / f) ** (2 * order)) if lo else 1.0
    lp = 1 / np.sqrt(1 + (f / hi) ** (2 * order)) if hi else 1.0
    return hp * lp


def peak_bp(f, fc, octaves):
    """Bell-shaped band-pass in log frequency, `octaves` wide at about -9 dB."""
    return np.exp(-0.5 * (np.log2(np.maximum(f, 1e-3) / fc) / (octaves / 2.2)) ** 2)


def noise(n, rng, f, tilt=0.0, lo=None, hi=None, order=2):
    """Periodic noise: white spectrum * f^(-tilt/2) (tilt 1 = pink, 2 = brown) * band(lo, hi), unit RMS."""
    spec = rng.standard_normal(len(f)) + 1j * rng.standard_normal(len(f))
    spec *= np.maximum(f, 20.0) ** (-tilt / 2)
    spec *= band(f, lo, hi, order)
    spec[0] = 0
    x = np.fft.irfft(spec, n)
    return x / max(x.std(), 1e-12)


def lfo(n, cycles, phase=0.0):
    """Periodic 0..1 raised-cosine LFO with a whole number of cycles per loop."""
    t = np.arange(n) / n
    return 0.5 * (1 - np.cos(2 * np.pi * (max(1, int(cycles)) * t + phase)))


def slow_random(n, rng, per_loop):
    """Smooth periodic random curve in [0, 1] (a few random Fourier components)."""
    t = np.arange(n) / n
    x = np.zeros(n)
    for k in range(1, per_loop + 1):
        x += rng.standard_normal() / k * np.cos(2 * np.pi * (k * t + rng.random()))
    x -= x.min()
    return x / max(x.max(), 1e-12)


def gaps(dur, mean, rng, shape=2.5, min_gap=0.0):
    """Irregular event times in [0, dur): gamma gaps (shape 2.5 sits between clumpy Poisson and a clock),
    started at a random phase so the loop point is never an event by design."""
    t, out = rng.uniform(0, mean), []
    while t < dur:
        out.append(t)
        t += max(min_gap, rng.gamma(shape, mean / shape))
    return np.array(out)


def thin(times, dens, dur, rng):
    """Keep each event with probability dens(t) (dens is a 0..1 curve over the loop)."""
    if not len(times):
        return times
    idx = np.minimum((times / dur * len(dens)).astype(int), len(dens) - 1)
    return times[rng.random(len(times)) < dens[idx]]


def grain(n, sr, rng, attack_ms, decay_ms):
    """Spectrum (rfft over n) of one soft grain: a noise burst with a raised-cosine attack and an exponential
    decay. Convolving a sparse impulse train with it (circularly) turns clicks into soft little grains."""
    m = int(sr * (attack_ms + 6 * decay_ms) / 1000)
    t = np.arange(m) / sr * 1000
    k = rng.standard_normal(m) * np.where(t < attack_ms, 0.5 * (1 - np.cos(np.pi * t / max(attack_ms, 1e-6))),
                                           np.exp(-(t - attack_ms) / decay_ms))
    k /= np.sqrt((k ** 2).sum())
    return np.fft.rfft(np.concatenate([k, np.zeros(n - m)]))


def grains(train, sr, rng, attack_ms, decay_ms, mag, kernels=8):
    """Convolve a sparse impulse train with soft grains (circularly), then filter by `mag`. The impulses are
    dealt out over several different grain kernels so no single kernel's spectral ripple colours the whole
    texture (one shared kernel gave a faint comb-like tone)."""
    n = len(train)
    which = rng.integers(0, kernels, n)
    spec = np.zeros(n // 2 + 1, complex)
    for i in range(kernels):
        spec += np.fft.rfft(np.where(which == i, train, 0.0)) * grain(n, sr, rng, attack_ms, decay_ms)
    return np.fft.irfft(spec * mag, n)


def place(buf, start, w):
    """Add w into buf from sample `start`, wrapping past the end onto the start (tails longer than the loop
    wrap more than once)."""
    n = len(buf)
    idx = (int(start) + np.arange(len(w))) % n
    np.add.at(buf, idx, w)


def soft_attack(m, sr, ms):
    k = max(1, int(sr * ms / 1000))
    a = np.ones(m)
    a[:min(k, m)] = 0.5 * (1 - np.cos(np.pi * np.arange(min(k, m)) / k))
    return a


def whole(fhz, dur):
    """Nearest frequency with a whole number of cycles per loop."""
    return max(1, round(fhz * dur)) / dur


def speed_curve(n, sr, spec):
    """Relative zoom speed over the loop (1 at cruise), from the spec's seam_ease if it has one."""
    e = (spec or {}).get("seam_ease")
    if not e:
        return np.ones(n)
    u = (np.arange(n) + 0.5) / n
    d = np.minimum(u, 1 - u) * n / sr
    half, floor = e["half_s"], e["floor"]
    w = np.where(d < half, 0.5 * (1 + np.cos(np.pi * np.clip(d / max(half, 1e-9), 0, 1))), 0.0)
    return 1 - (1 - floor) * w


# ---------------------------------------------------------------- level: BS.1770 loudness + circular limiter
def k_weight(x, sr):
    """BS.1770 K-weighting, applied circularly. The standard 48 kHz biquads are evaluated at each bin's frequency
    in Hz, so other sample rates (44.1 kHz in the non-hygiene path) get the same curve."""
    from scipy.signal import freqz
    f = freqs(len(x), sr)
    w = 2 * np.pi * f / 48000
    _, h1 = freqz([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, 0.73248077421585], worN=w)
    _, h2 = freqz([1.0, -2.0, 1.0], [1, -1.99004745483398, 0.99007225036621], worN=w)
    return np.fft.irfft(np.fft.rfft(x) * h1 * h2, len(x))


def lufs(x, sr=48000):
    """Integrated loudness of one loop cycle (400 ms blocks, 75 % overlap taken circularly, both gates)."""
    y = k_weight(x, sr) ** 2
    blk, hop = int(0.4 * sr), int(0.1 * sr)
    yy = np.concatenate([y, y[:blk]])                     # circular: blocks that straddle the wrap count too
    c = np.concatenate([[0], np.cumsum(yy)])
    starts = np.arange(0, len(x), hop)
    z = (c[starts + blk] - c[starts]) / blk
    l = -0.691 + 10 * np.log10(np.maximum(z, 1e-12))
    z = z[l > -70]
    if not len(z):
        return -70.0
    rel = -0.691 + 10 * np.log10(z.mean()) - 10
    z2 = z[-0.691 + 10 * np.log10(z) > rel]
    return float(-0.691 + 10 * np.log10(z2.mean()))


def limit(x, sr, ceil_db=CEIL_DB, look_ms=6.0):
    """Circular look-ahead peak limiter: the gain curve is a min-filter of the needed gain smoothed by a window
    no wider than the min-filter, so every sample ends at or under the ceiling and the gain wraps with the loop."""
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    c = 10 ** (ceil_db / 20)
    need = np.minimum(1.0, c / np.maximum(np.abs(x), 1e-12))
    if need.min() >= 1.0:
        return x
    L = max(1, int(sr * look_ms / 1000))
    g = minimum_filter1d(need, 2 * L + 1, mode="wrap")
    g = uniform_filter1d(g, 2 * L + 1, mode="wrap")
    g = uniform_filter1d(minimum_filter1d(g, 2 * L + 1, mode="wrap"), 2 * L + 1, mode="wrap")
    return np.clip(x * g, -c, c)


def master(x, sr, target=TARGET_LUFS):
    """Soft EQ (no sub, no harsh top), then -16 LUFS under a -2 dBFS sample ceiling."""
    f = freqs(len(x), sr)
    x = circ_filter(x, band(f, 70, 9000, order=2))
    for _ in range(8):                                    # gain, limit, re-measure (limiting lowers loudness)
        x = x * 10 ** ((target - lufs(x, sr)) / 20)
        x = limit(x, sr)
        if abs(lufs(x, sr) - target) < 0.1:
            break
    return x


# ---------------------------------------------------------------- the five styles
def sand(n, sr, rate, semis, rng, sp):
    """Kinetic sand being cut: strokes 0.6-1.5 s long with irregular gaps; inside a stroke thousands of tiny
    grains a second (sparse impulses through a soft band-pass), a few bigger crunch grains and a low squish."""
    dur, f = n / sr, freqs(n, sr)
    k = float(np.clip(rate, 0.4, 2.5))
    env = np.zeros(n)
    t = rng.uniform(0, dur)
    end = t + dur
    while t < end:                                       # strokes laid on the circle
        L = rng.uniform(0.6, 1.5) / k ** 0.25
        m = int(L * sr)
        tt = np.arange(m) / sr
        rise, fall = rng.uniform(0.08, 0.2), rng.uniform(0.25, 0.5)
        e = np.minimum(np.clip(tt / rise, 0, 1), np.clip((L - tt) / fall, 0, 1))
        e = (0.5 * (1 - np.cos(np.pi * e))) * (0.75 + 0.25 * np.sin(2 * np.pi * tt / rng.uniform(0.3, 0.7) + rng.random() * 6))
        place(env, t * sr, e * rng.uniform(0.6, 1.0))
        t += L * rng.uniform(0.75, 1.05) + rng.uniform(0.05, 0.45)   # strokes may overlap a little
    env = np.clip(env, 0, 1.2)
    act = env * (0.55 + 0.45 * sp)                       # the picture slowing into the seam thins the grains
    dens = 4200 * k ** 0.6 * act                         # grains per second
    hit = rng.random(n) < dens / sr
    amp = np.minimum(rng.lognormal(0, 0.45, n), 2.5) * np.sqrt(np.maximum(act, 0)) * rng.choice([-1.0, 1.0], n)
    train = np.where(hit, amp, 0.0)
    fc = 1800 * k ** 0.25
    bright = grains(train, sr, rng, 0.25, 0.7, peak_bp(f, fc * 1.15, 2.2) * band(f, 500, 5500, order=3))
    dark = grains(train, sr, rng, 0.25, 0.7, peak_bp(f, fc * 0.7, 2.2) * band(f, 400, 4000, order=3))
    g = np.clip(sp, 0, 1)
    fine = bright * g + dark * (1 - g)
    big = np.zeros(n)
    for t0 in gaps(dur, 1 / (45 * k ** 0.5), rng, shape=1.5):
        a = act[int(t0 * sr) % n]
        if a < 0.05:
            continue
        m = int(rng.uniform(0.002, 0.005) * sr)
        place(big, t0 * sr, a * rng.lognormal(0, 0.4) * rng.standard_normal(m) * np.exp(-np.arange(m) / (0.3 * m)))
    big = circ_filter(big, peak_bp(f, 1500, 2.2) * band(f, 300, 4500))
    squish = noise(n, rng, f, tilt=2, lo=140, hi=700) * env
    room = noise(n, rng, f, tilt=1, lo=150, hi=3000)      # a very quiet room tone, so the gaps are not dead
    return fine / max(fine.std(), 1e-12) + 1.6 * big / max(np.abs(big).max(), 1e-12) + 0.18 * squish + 0.02 * room


def glass(n, sr, rate, semis, rng, sp):
    """Soft crystal taps: 4 inharmonic partials, each a slowly beating doublet, 4-6 ms soft-mallet attack, long
    tail. Pentatonic, random-walk melody, gamma gaps; now and then a quiet double tap."""
    dur, f = n / sr, freqs(n, sr)
    k = float(np.clip(rate, 0.4, 2.5))
    root = 392.0 * 2 ** ((semis % 12) / 12)              # G4 moved by the spec's pitch (within one octave)
    scale = [0, 2, 4, 7, 9, 12, 14, 16, 19, 21]          # major pentatonic, two octaves
    ratios = np.array([1.0, 2.405, 4.53, 7.18])
    gains = np.array([1.0, 0.32, 0.11, 0.04])
    taus = np.array([1.8, 0.9, 0.4, 0.2])
    sig = np.zeros(n)
    times = gaps(dur, 1.15 / k ** 0.4, rng, shape=2.2, min_gap=0.3)
    times = thin(times, 0.35 + 0.65 * sp, dur, rng) if len(times) > 2 else times
    deg = rng.integers(2, 6)
    for t0 in times:
        deg = int(np.clip(deg + rng.choice([-2, -1, -1, 1, 1, 2, 0]), 0, len(scale) - 1))
        taps = [(t0, 1.0, deg)]
        if rng.random() < 0.15:
            taps.append((t0 + rng.uniform(0.08, 0.15), 0.45, int(np.clip(deg + rng.choice([-1, 1]), 0, len(scale) - 1))))
        for tt, vel, d in taps:
            f0 = root * 2 ** (scale[d] / 12)
            v = vel * rng.lognormal(0, 0.25) * (0.7 + 0.3 * sp[int(tt / dur * n) % n])
            m = int(min(4 * taus[0], 9.0) * sr)
            x = np.arange(m) / sr
            w = np.zeros(m)
            for r, g, tau in zip(ratios, gains, taus):
                fp = f0 * r
                if fp > 9000:
                    continue
                beat = rng.uniform(0.6, 2.5)             # Hz: the slow shimmer of a doublet mode
                w += g * v ** (1 + 0.5 * (r > 1)) * np.exp(-x / tau) * (
                    np.sin(2 * np.pi * (fp - beat / 2) * x) + 0.8 * np.sin(2 * np.pi * (fp + beat / 2) * x + rng.random()))
            place(sig, tt * sr, w * soft_attack(m, sr, rng.uniform(4, 6)))
    air = noise(n, rng, f, tilt=1, lo=300, hi=5000) * 0.012
    return sig / max(np.abs(sig).max(), 1e-12) + air


def bubbles(n, sr, rate, semis, rng, sp):
    """Bubbles: a sine whose pitch rises as it decays (f(t) = f0 (1 + xi d t), van den Doel's bubble model),
    in ones, twos and little clusters; now and then a lower, rounder droplet; over a quiet moving water bed."""
    dur, f = n / sr, freqs(n, sr)
    k = float(np.clip(rate, 0.4, 2.5))
    sig = np.zeros(n)

    def bubble(t0, f0, amp, xi):
        d = 0.7 * (0.043 * f0 + 0.0014 * f0 ** 1.5)      # damping, 1/s (0.7 x the model: a rounder bloop)
        m = int(6 / d * sr)
        x = np.arange(m) / sr
        fr = f0 * (1 + xi * d * x)
        w = amp * np.exp(-d * x) * np.sin(2 * np.pi * np.cumsum(fr) / sr)
        place(sig, t0 * sr, w * soft_attack(m, sr, 0.8))

    times = gaps(dur, 0.2 / k ** 0.5, rng, shape=1.6, min_gap=0.05)
    times = thin(times, 0.4 + 0.6 * sp, dur, rng) if len(times) > 3 else times
    for t0 in times:
        cl = 1 + (rng.geometric(0.55) - 1 if rng.random() < 0.35 else 0)
        tt = t0
        for _ in range(min(cl, 5)):
            f0 = float(np.clip(rng.lognormal(np.log(1100 * k ** 0.15), 0.35), 450, 2600))
            bubble(tt, f0, min(rng.lognormal(0, 0.25), 1.3), rng.uniform(0.25, 0.6))
            tt += rng.uniform(0.03, 0.11)
    for t0 in gaps(dur, 2.2, rng, shape=2.0, min_gap=0.5):
        bubble(t0, rng.uniform(320, 520), 1.1, rng.uniform(0.4, 0.8))
    bed = noise(n, rng, f, tilt=1, lo=200, hi=1600) * (0.6 + 0.4 * slow_random(n, rng, max(2, int(dur))))
    trickle = noise(n, rng, f, tilt=0, lo=1500, hi=4000) * slow_random(n, rng, max(3, int(2 * dur))) ** 3
    return sig / max(np.abs(sig).max(), 1e-12) + 0.06 * bed + 0.015 * trickle


def rain(n, sr, rate, semis, rng, sp):
    """Soft rain on a window: a fine patter (hundreds of tiny drops a second), a few closer drops with a small
    glassy tick, a soft wash, and a warm low hum that swells toward mid-loop and eases off into the seam."""
    dur, f = n / sr, freqs(n, sr)
    k = float(np.clip(rate, 0.4, 2.5))
    t = np.arange(n) / sr
    swell = lfo(n, max(1, round(dur / 6)))              # 0 at the seam, 1 mid-loop
    inten = (0.75 + 0.25 * slow_random(n, rng, 3)) * (0.7 + 0.3 * sp)
    pat = np.where(rng.random(n) < 1400 * k ** 0.4 * inten / sr, np.minimum(rng.lognormal(0, 0.6, n), 3.0) * rng.choice([-1.0, 1.0], n), 0.0)
    pat = grains(pat, sr, rng, 0.3, 1.2, peak_bp(f, 2200, 2.4) * band(f, 600, 5000, order=3))
    drops = np.zeros(n)
    for t0 in gaps(dur, 0.16 / k ** 0.3, rng, shape=1.3, min_gap=0.02):
        m = int(0.05 * sr)
        x = np.arange(m) / sr
        f0 = rng.uniform(1800, 3400)
        w = (0.6 * rng.standard_normal(m) * np.exp(-x / 0.0018) + np.sin(2 * np.pi * f0 * x) * np.exp(-x / 0.012))
        place(drops, t0 * sr, w * min(rng.lognormal(0, 0.35), 2.0) * soft_attack(m, sr, 0.5))
    drops = circ_filter(drops, band(f, 500, 6000))
    wash = noise(n, rng, f, tilt=1, lo=400, hi=4500)
    root = whole(130.8 * 2 ** (((semis + 6) % 12 - 6) / 12), dur)   # 98-185 Hz
    hum = np.zeros(n)
    for h, a in zip((1, 2, 3, 4), (1.0, 0.45, 0.2, 0.08)):
        for det in (-1, 1):                              # a slow chorus: partners a whole cycle apart per loop
            fr = whole(root * h, dur) + det * max(1, round(0.25 * dur)) / dur / 2
            hum += a * np.sin(2 * np.pi * fr * t + rng.random() * 6)
    hum *= (0.25 + 0.75 * swell) * (0.6 + 0.4 * sp) * min(1.0, 0.7 + 0.3 * k)
    return (pat / max(pat.std(), 1e-12) + 2.2 * drops / max(np.abs(drops).max(), 1e-12) + 0.5 * wash
            + 0.55 * hum / max(np.abs(hum).max(), 1e-12) * 3)


def velvet(n, sr, rate, semis, rng, sp):
    """A breathy whoosh: brown noise split into 18 log-spaced bands whose weights follow a band-pass that rises
    on each in-breath and falls on the slower out-breath (whole breaths per loop), loudness breathing with it;
    the sweep reaches higher when the zoom is fast. A faint warm drone (root, fifth, octave) sits under it."""
    dur, f = n / sr, freqs(n, sr)
    k = float(np.clip(rate, 0.4, 2.5))
    breaths = max(1, round(dur / 2.8))
    # breaths of unequal length (random split of the loop, +-25 %), so the breathing is not a clock either
    edges = np.concatenate([[0], np.cumsum(rng.uniform(0.75, 1.25, breaths))])
    edges = edges / edges[-1] * n
    pos = np.arange(n)
    i = np.minimum(np.searchsorted(edges, pos, side="right") - 1, breaths - 1)
    u = (pos - edges[i]) / (edges[i + 1] - edges[i])
    ins = rng.uniform(0.35, 0.45, breaths)[i]
    ph = np.where(u < ins, u / ins * 0.5, 0.5 + (u - ins) / (1 - ins) * 0.5)   # shorter in-breath, longer out-breath
    b = 0.5 * (1 - np.cos(2 * np.pi * ph))              # 0 -> 1 -> 0 per breath
    b = b * (0.55 + 0.45 * sp)
    span = 1.6 + 0.6 * min(k, 2.0)                       # octaves the band travels
    fc = 260 * 2 ** (span * b)
    white = np.fft.rfft(np.random.default_rng(rng.integers(1 << 30)).standard_normal(n))
    white *= np.maximum(f, 40.0) ** -0.85 * band(f, 90, 7000)
    centers = 120 * 2 ** (np.arange(18) * 0.42)          # 120 Hz .. ~17 kHz (the top bands carry nearly nothing)
    lc = np.log2(centers)
    lf = np.log2(np.maximum(f, 1.0))
    part = np.exp(-0.5 * ((lf[None, :] - lc[:, None]) / 0.3) ** 2)
    part /= np.sqrt((part ** 2).sum(0, keepdims=True) + 1e-12)   # power-complementary bands
    out = np.zeros(n)
    lfc = np.log2(fc)
    for i in range(len(centers)):
        bandsig = np.fft.irfft(white * part[i], n)
        wgt = np.exp(-0.5 * ((lc[i] - lfc) / 0.75) ** 2)
        out += bandsig * wgt
    out /= max(out.std(), 1e-12)
    out *= 0.35 + 0.65 * b ** 0.8
    t = np.arange(n) / sr
    root = whole(130.8 * 2 ** (((semis + 6) % 12 - 6) / 12), dur)   # 98-185 Hz
    drone = np.zeros(n)
    for r, a in ((1, 1.0), (1.5, 0.5), (2, 0.35), (3, 0.08)):
        drone += a * np.sin(2 * np.pi * whole(root * r, dur) * t + rng.random() * 6)
    drone *= 0.7 + 0.3 * lfo(n, breaths, 0.5)
    return out + 0.22 * drone / max(np.abs(drone).max(), 1e-12) * 3


# ---------------------------------------------------------------- the glass family
# 2026-11-28 night, Jayce on the five candidates: "glass was by far the best one, find more like that and mix it up".
# Same spirit as asmr_glass: soft, sparse, random-timed tonal taps with long tails, never a beat. Each style below
# picks a voice (partials, decays, attack), a scale or chord, a register and a way of spacing the notes.
MODES = {"penta": [0, 2, 4, 7, 9], "penta_minor": [0, 3, 5, 7, 10], "lydian": [0, 2, 4, 6, 7, 9, 11],
         "dorian": [0, 2, 3, 5, 7, 9, 10], "maj9": [0, 4, 7, 11, 14], "add9": [0, 2, 4, 7]}


def notes(root, mode, octaves):
    """Frequencies of a mode (or chord) from root upward over `octaves`."""
    out = [root * 2 ** ((12 * o + s) / 12) for o in range(octaves) for s in MODES[mode]]
    return sorted(set(round(f, 4) for f in out if f < root * 2 ** octaves))


def walk(rng, deg, n_notes, steps=(-2, -1, -1, 0, 1, 1, 2)):
    return int(np.clip(deg + rng.choice(steps), 0, n_notes - 1))


def modal(sr, rng, f0, vel, ratios, gains, taus, attack_ms, beat=(0.6, 2.5), doublet=0.8, max_s=9.0, vel_bright=0.5):
    """One struck note: each partial is a slowly beating doublet with its own exponential decay; harder notes are
    a little brighter. Soft raised-cosine attack (the mallet)."""
    m = int(min(4 * max(taus), max_s) * sr)
    x = np.arange(m) / sr
    w = np.zeros(m)
    for i, (r, g, tau) in enumerate(zip(ratios, gains, taus)):
        fp = f0 * r
        if fp > 8500:
            continue
        b = rng.uniform(*beat)
        w += g * vel ** (1 + vel_bright * (i > 0)) * np.exp(-x / tau) * (
            np.sin(2 * np.pi * (fp - b / 2) * x) + doublet * np.sin(2 * np.pi * (fp + b / 2) * x + rng.random() * 6))
    return w * soft_attack(m, sr, attack_ms)


def render_events(n, sr, events, voice):
    """events: (time s, f0, velocity). Tails wrap around the loop."""
    sig = np.zeros(n)
    for t0, f0, v in events:
        place(sig, t0 * sr, voice(f0, v))
    return sig / max(np.abs(sig).max(), 1e-12)


def melody(dur, rng, sp, scale, mean_gap, shape=2.2, min_gap=0.3, k=1.0, thin_floor=0.35, double=0.12,
           chord=0.0, start=None):
    """Random-walk melody on `scale` with gamma gaps; sometimes a quiet second note just after (double) or a
    note a step or two above sounded together (chord). Returns events (t, f0, vel)."""
    times = gaps(dur, mean_gap / k ** 0.4, rng, shape=shape, min_gap=min_gap)
    if len(times) > 2:
        times = thin(times, thin_floor + (1 - thin_floor) * sp, dur, rng)
    deg = rng.integers(len(scale) // 3, 2 * len(scale) // 3 + 1) if start is None else start
    n = len(sp)
    ev = []
    for t0 in times:
        deg = walk(rng, deg, len(scale))
        v = rng.lognormal(0, 0.25) * (0.7 + 0.3 * sp[int(t0 / dur * n) % n])
        ev.append((t0, scale[deg], v))
        if rng.random() < double:
            ev.append((t0 + rng.uniform(0.08, 0.16), scale[walk(rng, deg, len(scale), (-1, 1))], 0.45 * v))
        if rng.random() < chord:
            ev.append((t0 + rng.uniform(0.0, 0.03), scale[min(len(scale) - 1, deg + rng.choice([2, 3]))], 0.6 * v))
    return ev


def air(n, rng, f, level=0.012):
    return noise(n, rng, f, tilt=1, lo=300, hi=5000) * level


def glass_bowl(n, sr, rate, semis, rng, sp):
    """Singing bowl: low struck bowl, strongly beating partials (the slow wah-wah), very long tails, very sparse.
    Minor pentatonic, 196-520 Hz."""
    dur, f = n / sr, freqs(n, sr)
    k = float(np.clip(rate, 0.4, 2.5))
    sc = notes(220.0 * 2 ** (((semis + 6) % 12 - 6) / 12), "penta_minor", 2)[:8]
    ev = melody(dur, rng, sp, sc, 2.0, shape=3.0, min_gap=0.9, k=k, double=0.0)
    voice = lambda f0, v: modal(sr, rng, f0, v, [1.0, 2.71, 5.02, 7.88], [1.0, 0.45, 0.16, 0.05], [5.0, 3.0, 1.4, 0.7],
                                rng.uniform(10, 16), beat=(0.5, 2.0), doublet=1.0, max_s=14.0)
    return render_events(n, sr, ev, voice) + air(n, rng, f, 0.008)


def glass_chimes(n, sr, rate, semis, rng, sp):
    """Wind chimes in a soft breeze: gusts at irregular times, each a loose cluster of 2-6 tube strikes at random
    moments; tubes ring with free-bar partials. Lydian, 660-2000 Hz."""
    dur, f = n / sr, freqs(n, sr)
    k = float(np.clip(rate, 0.4, 2.5))
    sc = notes(659.3 * 2 ** ((semis % 12) / 12 - (1 if semis % 12 > 5 else 0)), "lydian", 2)[:10]
    ev = []
    for g0 in gaps(dur, 2.4 / k ** 0.3, rng, shape=2.0, min_gap=1.0):
        if rng.random() > 0.4 + 0.6 * sp[int(g0 / dur * n) % n]:
            continue
        L = rng.uniform(0.6, 1.6)
        for t0 in np.sort(rng.uniform(0, L, rng.integers(2, 7))):
            ev.append((g0 + t0, sc[rng.integers(len(sc))], rng.lognormal(-0.2, 0.35) * np.sin(np.pi * (t0 / L * 0.8 + 0.1))))
    voice = lambda f0, v: modal(sr, rng, f0, v, [1.0, 2.756, 5.404], [1.0, 0.3, 0.09], [2.4, 1.0, 0.4],
                                rng.uniform(2, 4), beat=(0.3, 1.2), doublet=0.6)
    return render_events(n, sr, ev, voice) + air(n, rng, f, 0.010)


def glass_kalimba(n, sr, rate, semis, rng, sp):
    """Kalimba / music-box plucks: a soft pluck (tiny filtered-noise breath) then a warm fundamental with the
    tine's high bending mode fading fast. Dorian, 220-1660 Hz, now and then a short loose run of 2-3 notes."""
    dur, f = n / sr, freqs(n, sr)
    k = float(np.clip(rate, 0.4, 2.5))
    sc = notes(293.7 * 2 ** (((semis + 6) % 12 - 6) / 12), "dorian", 2)
    ev = melody(dur, rng, sp, sc, 0.75, shape=2.0, min_gap=0.18, k=k, double=0.25)   # double: a loose 2-note run

    def voice(f0, v):
        w = modal(sr, rng, f0, v, [1.0, 6.1], [1.0, 0.22], [1.1, 0.12], 2.5, beat=(0.2, 0.8), doublet=0.3, max_s=6.0)
        m = int(0.006 * sr)
        p = rng.standard_normal(m) * np.exp(-np.arange(m) / (0.0015 * sr))
        p = np.convolve(p, np.ones(6) / 6, "same") * 0.08 * v       # a very soft thumb, low-passed
        w[:m] += p
        return w
    return render_events(n, sr, ev, voice) + air(n, rng, f, 0.008)


def glass_harmonica(n, sr, rate, semis, rng, sp):
    """Wet-finger glass harmonica: no strike, each note swells in over 0.3-0.8 s, holds a breath and fades, with a
    faint slow vibrato; two notes often overlap into a soft chord. Lydian, 520-1050 Hz, very sparse."""
    dur, f = n / sr, freqs(n, sr)
    k = float(np.clip(rate, 0.4, 2.5))
    sc = notes(523.3 * 2 ** ((semis % 12) / 12 - (1 if semis % 12 > 6 else 0)), "lydian", 1) + \
        notes(1046.5 * 2 ** ((semis % 12) / 12 - (1 if semis % 12 > 6 else 0)), "lydian", 1)[:3]
    ev = melody(dur, rng, sp, sc, 1.6, shape=2.5, min_gap=0.6, k=k, double=0.0, chord=0.35)

    def voice(f0, v):
        a, tau = rng.uniform(0.3, 0.8), rng.uniform(1.4, 2.2)
        m = int((a + 5 * tau) * sr)
        x = np.arange(m) / sr
        env = np.where(x < a, 0.5 * (1 - np.cos(np.pi * x / a)), np.exp(-(x - a) / tau))
        fr = f0 * (1 + 0.0012 * np.sin(2 * np.pi * rng.uniform(3.5, 5.0) * x) * np.clip(x / a, 0, 1))
        ph = 2 * np.pi * np.cumsum(fr) / sr
        return v * env * (np.sin(ph) + 0.1 * np.sin(2 * ph) + 0.03 * np.sin(3 * ph))
    return render_events(n, sr, ev, voice) + air(n, rng, f, 0.010)


def glass_celesta(n, sr, rate, semis, rng, sp):
    """Celesta: small felt hammer on metal bars over resonators, so almost a pure tone with a soft octave, a quick
    bright start and a medium tail. High (1050-2100 Hz), major pentatonic, sparse, sometimes two notes together."""
    dur, f = n / sr, freqs(n, sr)
    k = float(np.clip(rate, 0.4, 2.5))
    sc = notes(1046.5 * 2 ** ((semis % 12) / 12 - (1 if semis % 12 > 6 else 0)), "penta", 1) + \
        notes(2093.0 * 2 ** ((semis % 12) / 12 - (1 if semis % 12 > 6 else 0)), "penta", 1)[:2]
    ev = melody(dur, rng, sp, sc, 1.0, shape=2.2, min_gap=0.25, k=k, double=0.1, chord=0.2)
    voice = lambda f0, v: modal(sr, rng, f0, v, [1.0, 2.0, 3.98], [1.0, 0.1, 0.03], [1.5, 0.45, 0.15],
                                rng.uniform(3, 4), beat=(0.1, 0.5), doublet=0.25, max_s=7.0)
    return render_events(n, sr, ev, voice) + air(n, rng, f, 0.008)


def glass_tuned(n, sr, rate, semis, rng, sp):
    """Water glasses tuned to one chord (major 9th): rubbed-glass partials, struck softly with a fingertip, the
    notes drifting up and down the chord at random. 330-1320 Hz."""
    dur, f = n / sr, freqs(n, sr)
    k = float(np.clip(rate, 0.4, 2.5))
    sc = notes(329.6 * 2 ** ((semis % 12) / 12 - (1 if semis % 12 > 6 else 0)), "maj9", 2)[:9]
    ev = melody(dur, rng, sp, sc, 0.9, shape=2.4, min_gap=0.25, k=k, double=0.15)
    voice = lambda f0, v: modal(sr, rng, f0, v, [1.0, 2.32, 4.25, 6.63], [1.0, 0.18, 0.06, 0.02], [2.6, 1.0, 0.4, 0.2],
                                rng.uniform(3, 5), beat=(0.4, 1.5), doublet=0.7)
    return render_events(n, sr, ev, voice) + air(n, rng, f, 0.010)


GLASS_FAMILY = ("asmr_glass", "asmr_glass_bowl", "asmr_glass_chimes", "asmr_glass_kalimba", "asmr_glass_harmonica",
                "asmr_glass_celesta", "asmr_glass_tuned")
_ALL = STYLES + GLASS_FAMILY[1:]          # rng stream ids: the first five keep their old index (same sound per seed)
_FN = {"asmr_sand": sand, "asmr_glass": glass, "asmr_bubbles": bubbles, "asmr_rain": rain, "asmr_velvet": velvet,
       "asmr_glass_bowl": glass_bowl, "asmr_glass_chimes": glass_chimes, "asmr_glass_kalimba": glass_kalimba,
       "asmr_glass_harmonica": glass_harmonica, "asmr_glass_celesta": glass_celesta, "asmr_glass_tuned": glass_tuned}


def day_slots(day, csv_path=None):
    """The day's post slots, read (never written) from data/videos.csv: {id: slot index}, where slots are the
    distinct publish times that day in order. Every row counts (replaced or private copies too), so an id and
    its re-upload copy (y305 / y305c) share the slot they post in."""
    import csv, os
    p = csv_path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "videos.csv")
    if not os.path.exists(p):
        return {}
    rows = [r for r in csv.DictReader(open(p)) if (r.get("publish_pt") or "").startswith(day)]
    times = sorted(set(r["publish_pt"] for r in rows))
    return {r["id"]: times.index(r["publish_pt"]) for r in rows}


def glass_variant(video_id, day, ids=None):
    """Glass-family style and seed for one post on `day` (YYYY-MM-DD).
    The day's posts are dealt the seven variants in a day-shuffled order, so no two posts on one day share a
    variant (up to seven posts a day). Post order: `ids` if given (a list in posting order), else the video's
    publish slot that day from data/videos.csv; a video not found there takes the next free slot. The seed is
    fixed per (video, day), so a re-run gives the same sound."""
    import zlib
    if ids is not None:
        ids = list(ids)
        slot = ids.index(video_id) if video_id in ids else len(ids)
    else:
        slots = day_slots(day)
        slot = slots[video_id] if video_id in slots else len(set(slots.values()))
    order = list(GLASS_FAMILY)
    np.random.default_rng(zlib.crc32(f"glass-day-{day}".encode())).shuffle(order)
    return {"style": order[slot % len(order)], "slot": slot, "seed": zlib.crc32(f"{video_id}|{day}".encode()) % 100000}


def synth(style, n, sr=48000, rate=1.0, semitones=0.0, spec=None, seed=None):
    """One loop of `style`, exactly n samples, periodic, mastered to -16 LUFS with a -2 dBFS sample ceiling.
    Returns float64 in [-1, 1]."""
    if style not in _FN:
        raise ValueError(f"unknown asmr style {style}")
    seed = (spec or {}).get("audio_seed", seed if seed is not None else 7)
    rng = np.random.default_rng([seed, _ALL.index(style)])
    sp = speed_curve(n, sr, spec)
    x = _FN[style](int(n), sr, rate, semitones, rng, sp)
    return master(x, sr, (spec or {}).get("audio_lufs", TARGET_LUFS))   # spec audio_lufs: -14 for Shorts posts


def report(x, sr=48000):
    """Numbers for a check: sample peak dBFS, LUFS, wrap step vs typical step, share of energy <50 Hz and >8 kHz."""
    f = freqs(len(x), sr)
    p = np.abs(np.fft.rfft(x)) ** 2
    d = np.abs(np.diff(x))
    return dict(peak_dbfs=round(20 * np.log10(np.abs(x).max()), 2), lufs=round(lufs(x, sr), 2),
                wrap_step=round(float(abs(x[0] - x[-1]) / max(np.percentile(d, 99), 1e-12)), 3),
                sub50=round(float(p[f < 50].sum() / p.sum()), 5), above8k=round(float(p[f > 8000].sum() / p.sum()), 5))
