"""Non-zoom fractal Shorts, one function per format. 1080x1920, 30 fps.

Formats (format column in data/videos.csv):
  julia_morph      the Julia set while its constant c walks once around a circle (perfect loop)
  iteration_build  the Mandelbrot set appearing as the step limit goes 1, 2, 3, ... with a counter
  mandel_julia_map a dot moving over the Mandelbrot set on top, the Julia set for that dot below
  multibrot_morph  z^d + c while the power d slides 2 -> 6 -> 2 (perfect loop)
  text_hook        an existing zoom with one line of on-screen text (A/B against the same zoom without it)
  orbit_sound      a dot slides over the Mandelbrot set with its orbit drawn as lines; the audio IS that orbit
                   (x of each iterate sets the left channel's pitch, y the right's). Spec in specs/<id>.json (sp09*)

Cue sounds (all synthesized here, written to rendered/audio/cues/<audio_style>.wav, each under 1.5 s):
  python3 render/extras.py cues            write every cue
  cue_array(name) / mix_cues(...)          for other renderers (post.py overlays) to drop a cue at a time

Usage: python3 render/extras.py <format> <id>
"""
import sys, os, math, cmath, json, subprocess, wave
import numpy as np
import numba as nb
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zoom
import loop as seamloop

# Loop hooks (render/loop.py). LOOP_SPEC = {"seam_ease": {...}, "audio_style": ...} turns on the seam ease for the
# morph loops (phase k/N goes through seamloop.warp_phase) and loop-hygiene audio in encode(). None = unchanged.
LOOP_SPEC = None


def phase(k, N):
    if LOOP_SPEC and LOOP_SPEC.get("seam_ease"):
        return seamloop.warp_phase(k / N, dict(LOOP_SPEC, duration_s=N / FPS), N)
    return k / N

W, H, FPS = 1080, 1920, 30
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
if not os.path.exists(BOLD):                       # macOS: same DejaVu files, shipped with matplotlib
    try:
        import matplotlib
        _mf = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf")
        BOLD, MONO = os.path.join(_mf, "DejaVuSans-Bold.ttf"), os.path.join(_mf, "DejaVuSansMono-Bold.ttf")
    except ImportError:                            # no matplotlib: the system's own Arial / Menlo
        BOLD, MONO = "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Menlo.ttc"


@nb.njit(parallel=True, fastmath=True, cache=True)
def field(cx0, cy0, ux, uy, w, h, maxiter, julia, jx, jy, d):
    """Smooth escape count for z -> z^d + c (d real, d=2 uses the fast path). -1 = never escaped."""
    out = np.empty((h, w), np.float32)
    for j in nb.prange(h):
        for i in range(w):
            a = i - w * 0.5
            b = j - h * 0.5
            x = cx0 + a * ux - b * uy
            y = cy0 + a * uy + b * ux
            if julia:
                zx, zy, cx, cy = x, y, jx, jy
            else:
                zx, zy, cx, cy = 0.0, 0.0, x, y
            n = 0
            r2 = zx * zx + zy * zy
            while n < maxiter and r2 < 1.0e4:
                if d == 2.0:
                    zx, zy = zx * zx - zy * zy + cx, 2 * zx * zy + cy
                else:
                    if r2 == 0.0:
                        zx, zy = cx, cy
                    else:
                        r = r2 ** (d * 0.5)
                        th = math.atan2(zy, zx) * d
                        zx, zy = r * math.cos(th) + cx, r * math.sin(th) + cy
                r2 = zx * zx + zy * zy
                n += 1
            if r2 < 1.0e4:
                out[j, i] = -1.0
            else:
                out[j, i] = n + 1.0 - math.log(0.5 * math.log(r2)) / math.log(d)
    return out


def text(img, s, y, size=64, font=BOLD, fill=(255, 255, 255)):
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(font, size)
    w = d.textlength(s, font=f)
    d.text(((img.width - w) / 2, y), s, font=f, fill=fill, stroke_width=max(3, size // 12), stroke_fill=(0, 0, 0))


def encode(vid, frames, dur, audio_style, bpm, meta):
    out = os.path.join(ROOT, "out", "hq")
    os.makedirs(out, exist_ok=True)
    wav = f"/tmp/{os.path.basename(vid)}.wav"
    if LOOP_SPEC:
        audio_style = LOOP_SPEC.get("audio_style", audio_style)     # riser-only roll-out overrides the format's style
        nfr = int(round(dur * FPS))
        used, _, _ = seamloop.make_loop_audio(wav, dict(LOOP_SPEC, audio_style=audio_style, bpm=bpm, loop="exact"), nfr, 1.0)
        aargs = ["-c:a", "aac", "-b:a", "128k", "-ar", str(seamloop.SR)]
    else:
        used = zoom.make_audio(wav, dur, 0.0, 1.0, audio_style, bpm)
        aargs = ["-c:a", "aac", "-b:a", "128k", "-shortest"]
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "17",
                           "-maxrate", "16M", "-bufsize", "32M", "-pix_fmt", "yuv420p", *aargs,
                           "-movflags", "+faststart", f"{out}/{vid}.mp4"], stdin=subprocess.PIPE)
    n = 0
    for fr in frames:
        ff.stdin.write(np.asarray(fr.convert("RGB"), np.uint8).tobytes())
        n += 1
    ff.stdin.close(); ff.wait()
    meta.update(id=vid, duration_s=round(n / FPS, 2), audio_style=audio_style, audio_bpm=used, resolution="1080x1920",
                loop_type=meta.get("loop_type", "none"))
    json.dump(meta, open(os.path.join(ROOT, "out", f"{vid}.json"), "w"), indent=1)
    print("done", vid, n, "frames")


def julia_morph(vid):
    dur, lut = 10, zoom.build_lut("blue_gold", 1.1, 0.0)
    N = dur * FPS
    s = 3.5 / H

    def frames():
        for k in range(N):
            c = 0.7885 * cmath.exp(2j * math.pi * phase(k, N))
            nu = field(0.0, 0.0, 0.0, s, W, H, 300, True, c.real, c.imag, 2.0)   # turned 90 degrees to fill 9:16
            im = Image.fromarray(zoom.colorize(nu, lut, 0.11, 0.0))
            text(im, "one number changes", 150, 76)
            text(im, "c = %+.3f %s %.3fi" % (c.real, "+" if c.imag >= 0 else "-", abs(c.imag)), 1690, 60, MONO)
            yield im
    encode(vid, frames(), dur, "pad", 120, {"format": "julia_morph", "set": "julia", "palette": "blue_gold",
                                              "loop_type": "exact", "on_screen_text": "yes"})


def iteration_build(vid):
    lut = zoom.build_lut("rainbow", 1.0, 0.0)
    s = 3.0 / W
    plan = [(n, 6) for n in range(1, 11)] + [(n, 3) for n in range(11, 41)] + [(n, 1) for n in range(41, 151)] + [(150, 40)]

    def frames():
        for n, hold in plan:
            nu = field(-0.65, 0.0, s, 0.0, W, H, n, False, 0.0, 0.0, 2.0)
            im = Image.fromarray(zoom.colorize(nu, lut, 0.16, 0.55))
            text(im, "how the Mandelbrot", 120, 64)
            text(im, "set gets drawn", 205, 64)
            text(im, "z → z² + c", 320, 96, MONO, (255, 220, 90))
            text(im, "steps: %d" % n, 1280, 110, MONO)
            text(im, "black = hasn't escaped yet", 1425, 48)
            for _ in range(hold):
                yield im
    dur = sum(h for _, h in plan) / FPS
    encode(vid, frames(), dur, "riser", 120, {"format": "iteration_build", "set": "mandelbrot", "palette": "rainbow",
                                             "on_screen_text": "yes"})


def iteration_build_bright(vid):
    """ib01 with a bright first frame (house rule: under 15% black in the first second).
    Same framing, palette, captions, step plan and audio as iteration_build. Two changes:
    1. a pixel counts as escaped once |z| > 2 (the textbook test) instead of the old 100, so the early
       steps already show colour; colours are the same smooth values as before.
    2. the finished picture (step 150) opens the video for 1 s and the closing hold is cut from 40 to
       10 frames, so length stays 10 s and the last frame cuts cleanly back to the first.
    Layout (2026-11-28): all text sits in the Shorts safe area (above 78% of the height, left of the
    right 14%). The set is 10% smaller and raised 100 px to make room; title and footnote are smaller."""
    lut = zoom.build_lut("rainbow", 1.0, 0.0)
    s = 3.3 / W
    cy0 = 100 * s                                       # set centre on row 860 instead of 960
    nu = field(-0.65, cy0, s, 0.0, W, H, 150, False, 0.0, 0.0, 2.0)
    full = zoom.colorize(nu, lut, 0.16, 0.55)
    c = (-0.65 + (np.arange(W) - W * 0.5) * s)[None, :] + 1j * (cy0 + (np.arange(H) - H * 0.5) * s)[:, None]
    z = np.zeros_like(c)
    esc = np.full(c.shape, 10 ** 6, np.int32)          # step at which |z| first passes 2
    for k in range(1, 151):
        live = esc > k
        z[live] = z[live] ** 2 + c[live]
        esc[live & (np.abs(z) > 2.0)] = k
    plan = [(150, 30)] + [(n, 6) for n in range(1, 11)] + [(n, 3) for n in range(11, 41)] + \
           [(n, 1) for n in range(41, 151)] + [(150, 10)]

    def frames():
        for n, hold in plan:
            px = full.copy()
            px[esc > n] = 0
            im = Image.fromarray(px)
            text(im, "how the Mandelbrot", 120, 64)
            text(im, "set gets drawn", 205, 64)
            text(im, "z → z² + c", 320, 96, MONO, (255, 220, 90))
            text(im, "steps: %d" % n, 1280, 110, MONO)
            text(im, "black = hasn't escaped yet", 1425, 48)
            for _ in range(hold):
                yield im
    dur = sum(h for _, h in plan) / FPS
    encode(vid, frames(), dur, "riser", 120, {"format": "iteration_build", "set": "mandelbrot", "palette": "rainbow",
                                             "on_screen_text": "yes", "loop_type": "exact", "replaces": "ib01",
                                             "opening": "finished_set_1s", "escape_radius": 2.0})


def mandel_julia_map(vid):
    dur = 12
    N = dur * FPS
    lutm, lutj = zoom.build_lut("ice", 0.9, 0.0), zoom.build_lut("ember", 1.1, 0.0)
    ph = 880                                    # panel height
    sm, sj = 2.75 / W, 3.4 / W
    top = Image.fromarray(zoom.colorize(field(-0.6, 0.0, sm, 0.0, W, ph, 400, False, 0.0, 0.0, 2.0), lutm, 0.09, 0.0))

    def frames():
        for k in range(N):
            th = 2 * math.pi * phase(k, N)
            c = 1.04 * (cmath.exp(1j * th) / 2 - cmath.exp(2j * th) / 4)       # just outside the main heart shape
            im = Image.new("RGB", (W, H), (0, 0, 0))
            im.paste(top, (0, 60))
            px, py = W / 2 + (c.real + 0.6) / sm, 60 + ph / 2 + c.imag / sm
            d = ImageDraw.Draw(im)
            d.ellipse([px - 16, py - 16, px + 16, py + 16], fill=(255, 255, 255), outline=(0, 0, 0), width=4)
            nu = field(0.0, 0.0, sj, 0.0, W, ph, 300, True, c.real, c.imag, 2.0)
            im.paste(Image.fromarray(zoom.colorize(nu, lutj, 0.12, 0.0)), (0, 1040))
            text(im, "every dot up here ↑", 935, 46)
            text(im, "is a whole fractal down here ↓", 990, 46)
            yield im
    encode(vid, frames(), dur, "pad", 120, {"format": "mandel_julia_map", "set": "mandelbrot+julia", "palette": "ice+ember",
                                              "loop_type": "exact", "on_screen_text": "yes"})


def multibrot_morph(vid):
    dur = 10
    N = dur * FPS
    lut = zoom.build_lut("neon", 1.0, 0.0)
    s = 2.9 / W

    def frames():
        for k in range(N):
            d = 4.0 - 2.0 * math.cos(2 * math.pi * phase(k, N))                       # 2 -> 6 -> 2
            nu = field(-0.15, 0.0, s, 0.0, W, H, 60, False, 0.0, 0.0, d)
            im = Image.fromarray(zoom.colorize(nu, lut, 0.2, 0.3))
            text(im, "what if the 2 isn't a 2?", 170, 72)
            text(im, "z → z^%.2f + c" % d, 1620, 88, MONO, (255, 220, 90))
            yield im
    encode(vid, frames(), dur, "pulse", 96, {"format": "multibrot_morph", "set": "multibrot", "palette": "neon",
                                              "loop_type": "exact", "on_screen_text": "yes"})


def text_hook(vid, src="s405", line1="wait for the tiny copy", line2="at the very end"):
    """Same file as an existing zoom plus one text line for the first 2.5 s. Everything else identical."""
    out = os.path.join(ROOT, "out", "hq")
    f = f"drawtext=fontfile={BOLD}:text='%s':fontcolor=white:fontsize=72:borderw=6:bordercolor=black:x=(w-text_w)/2:y=%d:enable='lt(t,2.5)'"
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(ROOT, "out", f"{src}.mp4"),
                           "-vf", (f % (line1, 300)) + "," + (f % (line2, 390)), "-c:v", "libx264", "-preset", "slow",
                           "-crf", "17", "-maxrate", "16M", "-bufsize", "32M", "-pix_fmt", "yuv420p", "-c:a", "copy",
                           "-movflags", "+faststart", f"{out}/{vid}.mp4"])
    m = json.load(open(os.path.join(ROOT, "out", f"{src}.json")))
    m.update(id=vid, format="text_hook", on_screen_text="yes", twin_of=src, resolution="1080x1920")
    json.dump(m, open(os.path.join(ROOT, "out", f"{vid}.json"), "w"), indent=1)
    print("done", vid)


# ---------- cue sounds ----------
# Small one-shot sounds for the spin overlays. Every one is synthesized from sines and noise right here,
# no samples. audio_style names are the file names. Peaks sit at -1.5 dBFS (the hum bed at -9).
SR = 44100
CUE_DIR = os.path.join(ROOT, "rendered", "audio", "cues")
CUE_PEAK_DB = -1.5


def _env(t, attack, decay):
    """Fast linear attack, exponential decay (decay = time constant in s)."""
    return np.minimum(t / max(attack, 1e-6), 1.0) * np.exp(-np.maximum(t - attack, 0) / decay)


def _bandpass(x, lo, hi, sr=SR):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / sr)
    X *= 1 / np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** 4) / np.sqrt(1 + (f / hi) ** 4)
    return np.fft.irfft(X, len(x))


@nb.njit(cache=True)
def _onepole(x, a):
    """Time-varying one-pole lowpass: y[n] = y[n-1] + a[n] (x[n] - y[n-1])."""
    y = np.empty_like(x)
    acc = 0.0
    for n in range(len(x)):
        acc += a[n] * (x[n] - acc)
        y[n] = acc
    return y


def _tail(sig, ms=40):
    k = int(ms / 1000 * SR)
    sig[-k:] *= np.linspace(1, 0, k)
    k0 = int(0.002 * SR)
    sig[:k0] *= np.linspace(0, 1, k0)
    return sig


def cue_ding(seed=0):
    """Elevator arrival bell: one strike, inharmonic bell partials, long ring."""
    t = np.arange(int(1.4 * SR)) / SR
    f0 = 830.0
    sig = np.zeros_like(t)
    for ratio, amp, dec in [(1.0, 1.0, 0.55), (2.0, 0.45, 0.35), (2.76, 0.3, 0.22), (4.07, 0.16, 0.12), (5.43, 0.08, 0.07)]:
        sig += amp * np.sin(2 * np.pi * f0 * ratio * t + ratio) * _env(t, 0.002, dec)
    sig += 0.25 * np.sin(2 * np.pi * f0 * 0.5 * t) * _env(t, 0.01, 0.4)      # soft body under the strike
    return _tail(sig, 80)


def cue_alarm(seed=0):
    """Bedside alarm: four quick beeps."""
    t = np.arange(int(1.0 * SR)) / SR
    sig = np.zeros_like(t)
    for k in range(4):
        t0 = 0.02 + k * 0.17
        u = t - t0
        on = (u >= 0) & (u < 0.11)
        g = np.where(on, np.minimum(u / 0.003, 1) * np.minimum((0.11 - u) / 0.006, 1), 0)
        tone = np.sin(2 * np.pi * 2093 * t) + 0.25 * np.sin(2 * np.pi * 4186 * t) + 0.12 * np.sin(2 * np.pi * 1046.5 * t)
        sig += g * tone
    return _tail(sig, 30)


def cue_hum(seed=0):
    """Soft room / elevator-shaft hum, exactly 1.0 s and seamless: every partial and the noise bed are
    periodic in 44100 samples, so it can be tiled for any length with no click. No fades on purpose."""
    n = SR
    t = np.arange(n) / SR
    sig = (0.6 * np.sin(2 * np.pi * 55 * t) + 0.35 * np.sin(2 * np.pi * 110 * t + 1) +
           0.12 * np.sin(2 * np.pi * 165 * t + 2) + 0.06 * np.sin(2 * np.pi * 220 * t + 3))
    sig *= 0.85 + 0.15 * np.sin(2 * np.pi * 2 * t)                                 # slow breathing, 2 per loop
    X = np.random.default_rng(seed + 7).standard_normal(n // 2 + 1) * np.exp(1j * np.random.default_rng(seed + 8).uniform(0, 2 * np.pi, n // 2 + 1))
    f = np.fft.rfftfreq(n, 1 / SR)
    X *= 1 / (1 + (f / 300) ** 2) * (f > 30)                                       # dark air, circular by construction
    air = np.fft.irfft(X, n)
    sig += 0.35 * air / np.abs(air).max()
    return sig


def cue_splash(seed=0):
    """Body hitting water: a low thump, a burst of spray that darkens as it settles, then bubbles."""
    rng = np.random.default_rng(seed + 11)
    n = int(1.3 * SR)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n)
    thump = np.sin(2 * np.pi * (90 * t - 30 * t * t)) * _env(t, 0.004, 0.07)
    spray = _bandpass(noise, 300, 7000) * _env(t, 0.008, 0.28)
    cutoff = 6000 * np.exp(-t / 0.25) + 500                                        # spray closes down to a wash
    spray = _onepole(spray, 1 - np.exp(-2 * np.pi * cutoff / SR))
    wash = _bandpass(rng.standard_normal(n), 150, 1200) * _env(t, 0.05, 0.45) * 0.5
    bub = np.zeros(n)
    for _ in range(14):
        t0 = rng.uniform(0.12, 1.0)
        f0 = rng.uniform(500, 1800)
        u = t - t0
        m = u >= 0
        bub[m] += 0.25 * np.sin(2 * np.pi * f0 * (u[m] + 6 * u[m] ** 2)) * np.exp(-u[m] / 0.025) * rng.uniform(0.4, 1)
    sig = 1.2 * thump + 2.2 * spray / np.abs(spray).max() + wash / np.abs(wash).max() * 0.6 + bub
    return _tail(sig, 60)


def cue_click(seed=0):
    """Flashlight switch: a click and the clack of the spring 20 ms later."""
    rng = np.random.default_rng(seed + 3)
    n = int(0.25 * SR)
    t = np.arange(n) / SR
    sig = np.zeros(n)
    for t0, amp, ping in [(0.01, 1.0, 3400), (0.031, 0.55, 2500)]:
        u = t - t0
        m = u >= 0
        tick = _bandpass(rng.standard_normal(n), 1500, 12000)
        sig[m] += amp * (tick[m] * np.exp(-u[m] / 0.0015) + 0.5 * np.sin(2 * np.pi * ping * u[m]) * np.exp(-u[m] / 0.006))
    return _tail(sig, 20)


def cue_lowpower(seed=0):
    """'Low power mode': two soft falling notes that sag as the frame dims."""
    n = int(1.0 * SR)
    t = np.arange(n) / SR
    sig = np.zeros(n)
    for t0, f0, ln in [(0.0, 784.0, 0.32), (0.3, 523.25, 0.65)]:
        u = t - t0
        m = (u >= 0) & (u < ln)
        f = f0 * (1 - 0.03 * np.clip(u[m] / ln, 0, 1))                             # each note droops a little
        ph = 2 * np.pi * np.cumsum(f) / SR
        g = np.minimum(u[m] / 0.01, 1) * np.exp(-u[m] / (ln * 0.6)) * np.minimum((ln - u[m]) / 0.02, 1)
        sig[m] += g * (np.sin(ph) + 0.3 * np.sin(2 * ph))
    a = 1 - np.exp(-2 * np.pi * (4000 * np.exp(-t / 0.4) + 600) / SR)              # gets duller as it goes
    return _tail(_onepole(sig, a), 40)


def cue_sting_x(seed=0):
    """Reveal sting for the red X landing on the fake: a thud and a short sour stab."""
    rng = np.random.default_rng(seed + 5)
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    thud = np.sin(2 * np.pi * (75 * t - 35 * t * t)) * _env(t, 0.003, 0.12)
    stab = np.zeros(n)
    for f in (233.08, 246.94, 349.23):                                             # Bb3, B3, F4: rubbing on purpose
        ph = 2 * np.pi * f * t
        stab += (np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.33 * np.sin(3 * ph) + 0.25 * np.sin(4 * ph)) * _env(t, 0.006, 0.22)
    stab = _onepole(stab, 1 - np.exp(-2 * np.pi * (2500 * np.exp(-t / 0.15) + 300) / SR))
    hit = _bandpass(rng.standard_normal(n), 800, 8000) * _env(t, 0.001, 0.02)
    sig = 1.3 * thud + 0.5 * stab / np.abs(stab).max() + 0.4 * hit
    return _tail(sig, 50)


def cue_sting_land(seed=0):
    """Reveal sting for the stopwatch / counter landing: a tick, then a bright open chord that rings."""
    rng = np.random.default_rng(seed + 9)
    n = int(1.2 * SR)
    t = np.arange(n) / SR
    tick = _bandpass(rng.standard_normal(n), 2000, 12000) * _env(t, 0.0005, 0.003)
    chord = np.zeros(n)
    for i, f in enumerate((1046.5, 1318.5, 1568.0, 2093.0)):                       # C6 E6 G6 C7
        t0 = 0.012 * i                                                             # tiny strum
        u = np.maximum(t - t0, 0)
        chord += (t >= t0) * (np.sin(2 * np.pi * f * u) + 0.2 * np.sin(2 * np.pi * 2.76 * f * u) * np.exp(-u / 0.08)) * _env(u, 0.004, 0.35) / (1 + 0.3 * i)
    low = np.sin(2 * np.pi * 261.63 * t) * _env(t, 0.01, 0.3) * 0.5
    sig = 0.8 * tick + chord / np.abs(chord).max() + low
    return _tail(sig, 80)


CUES = {"cue_ding": cue_ding, "cue_alarm": cue_alarm, "cue_hum": cue_hum, "cue_splash": cue_splash,
        "cue_click": cue_click, "cue_lowpower": cue_lowpower, "cue_sting_x": cue_sting_x, "cue_sting_land": cue_sting_land}
CUE_LEVEL_DB = {"cue_hum": -9.0}


def write_wav(path, sig, sr=SR, peak_db=CUE_PEAK_DB):
    """Normalise to peak_db and write 16-bit PCM. sig is (n,) mono or (n, 2) stereo."""
    sig = np.asarray(sig, np.float64)
    sig = sig / max(np.abs(sig).max(), 1e-9) * 10 ** (peak_db / 20)
    pcm = np.round(sig * 32767).astype(np.int16)
    with wave.open(path, "w") as w:
        w.setnchannels(1 if pcm.ndim == 1 else 2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return sig


def cue_array(name):
    """The cue as float samples at 44.1 kHz, scaled to its logged level (peak -1.5 dBFS, hum -9)."""
    sig = CUES[name]()
    return sig / np.abs(sig).max() * 10 ** (CUE_LEVEL_DB.get(name, CUE_PEAK_DB) / 20)


def mix_cues(n, events, sr=SR):
    """A mono bed of n samples with cues dropped in. events: [(name, at_s, gain_db)]. cue_hum is tiled
    across the whole bed when its at_s is 0 and gain is given; others play once from at_s."""
    out = np.zeros(n)
    for name, at, gain in events:
        c = cue_array(name) * 10 ** (gain / 20)
        i = int(at * sr)
        if name == "cue_hum":
            c = np.tile(c, (n - i) // len(c) + 1)
        c = c[: max(0, n - i)]
        out[i:i + len(c)] += c
    return out


def cues(*_):
    os.makedirs(CUE_DIR, exist_ok=True)
    rows = []
    for name, fn in CUES.items():
        p = os.path.join(CUE_DIR, f"{name}.wav")
        sig = write_wav(p, fn(), peak_db=CUE_LEVEL_DB.get(name, CUE_PEAK_DB))
        rows.append((name, len(sig) / SR, 20 * math.log10(np.abs(np.round(sig * 32767) / 32767).max())))
        print(f"{name:16s} {len(sig) / SR:.3f} s  peak {rows[-1][2]:.2f} dBFS  {p}")
    return rows


# ---------- orbit sonification (sp09) ----------
# The dot is a point c. Its orbit is z1 = c, z_{n+1} = z_n^2 + c, the real sequence, nothing smoothed or
# faked. One iterate is played per video frame (30 a second), and every PHRASE iterates the orbit starts
# again from z1 = c for wherever the dot is by then, so the line on screen grows and resets with the sound.
# Left channel: a tone whose pitch is set by the iterate's real part x. Right channel: pitch from its
# imaginary part y. Each channel's pitch is base * 2^v (v = x or y, clipped to [-2, 2], so +-2 octaves).
# A fixed point is a steady chord, a 2-cycle a trill, a 3-cycle a three-note riff, a chaotic orbit a
# scramble. Once |z| > 2 the orbit has escaped (it will go to infinity), so that phrase's tone breaks up
# into crackle and goes silent until the next restart. The further outside the dot is, the sooner each
# phrase breaks.
ORBIT_BASE = (220.0, 330.0)          # Hz at v = 0 for left (x) and right (y): an open fifth when z is near 0


def _catmull(keys, t):
    """Position at time t along keys [(time, complex)], Catmull-Rom through the points."""
    ts = [k[0] for k in keys]
    ps = [k[1] for k in keys]
    if t <= ts[0]:
        return ps[0]
    if t >= ts[-1]:
        return ps[-1]
    i = max(j for j in range(len(ts) - 1) if ts[j] <= t)
    u = (t - ts[i]) / (ts[i + 1] - ts[i])
    u = u * u * (3 - 2 * u) * 0.5 + u * 0.5                                         # soften the joins
    p0, p1, p2, p3 = ps[max(i - 1, 0)], ps[i], ps[i + 1], ps[min(i + 2, len(ps) - 1)]
    return 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u ** 2 + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3)


def orbit_notes(spec):
    """Per video frame: dot position c, the orbit drawn so far (z1..z_m), the note's iterate, escaped flag."""
    keys = [(k[0], complex(k[1], k[2])) for k in spec["path"]]
    nf = int(spec["duration_s"] * FPS)
    P = spec.get("phrase_iterates", 45)
    out = []
    for f in range(nf):
        c = _catmull(keys, f / FPS)
        m = f % P + 1                                     # this frame plays iterate z_m of the current c
        z, orb, esc = 0j, [], None
        for n in range(1, m + 1):
            z = z * z + c
            orb.append(z)
            if abs(z) > 2:
                esc = n
                break
        out.append(dict(c=c, orbit=orb, m=m, z=orb[-1], escaped_at=esc, broken=esc is not None and esc < m))
    return out


def orbit_audio(spec, notes, sr=SR):
    nf = len(notes)
    n = int(nf * sr / FPS)
    spf = sr / FPS
    t = np.arange(n) / sr
    lf = np.zeros((2, nf))
    gate = np.zeros(nf)
    brk = []                                               # sample index where a phrase breaks
    for k, nt in enumerate(notes):
        z = nt["z"]
        for ch, v in enumerate((z.real, z.imag)):
            lf[ch, k] = math.log2(ORBIT_BASE[ch]) + float(np.clip(v, -2, 2))
        if nt["escaped_at"] is None:
            gate[k] = 1.0
        elif nt["escaped_at"] == nt["m"]:                  # the iterate that leaves |z| <= 2
            gate[k] = 1.0
            brk.append(int(k * spf))
    idx = np.minimum((np.arange(n) / spf).astype(int), nf - 1)
    a_glide = np.full(n, 1 - math.exp(-1 / (0.006 * sr)))  # 6 ms portamento between iterates
    a_gate = np.full(n, 1 - math.exp(-1 / (0.004 * sr)))
    g = _onepole(gate[idx].astype(np.float64), a_gate)
    rng = np.random.default_rng(spec.get("seed", 0))
    chans = []
    for ch in range(2):
        f = 2 ** _onepole(lf[ch][idx].astype(np.float64), a_glide)
        ph = 2 * np.pi * np.cumsum(f) / sr
        tone = np.sin(ph) + 0.3 * np.sin(2 * ph) + 0.12 * np.sin(3 * ph)
        # breakup: when the orbit escapes, the tone is crushed, then shatters into crackle that dies away
        crack = np.zeros(n)
        for b in brk:
            L = min(int(0.45 * sr), n - b)
            u = np.arange(L) / sr
            hold = np.repeat(rng.standard_normal(L // 40 + 1), 40)[:L]                       # sample-and-hold grit
            pops = (rng.random(L) < 0.004 * np.exp(-u / 0.2)) * rng.standard_normal(L) * 3   # sparse pops
            crushed = np.tanh(2.5 * np.sin(ph[b:b + L] * (1 + 3 * u))) * np.exp(-u / 0.05)   # tone folding over (soft, no square)
            crack[b:b + L] += (0.5 * hold * np.exp(-u / 0.12) + pops + 0.6 * crushed)
        chans.append(tone * g * 0.6 + 0.5 * crack)
    sig = np.stack(chans, 1)
    sig = sig / max(np.abs(sig).max(), 1e-9) * 10 ** (spec.get("peak_db", -2.0) / 20)      # AAC adds a little
    fade = int(0.030 * sr)
    ramp = np.linspace(0, 1, fade)[:, None]
    sig[:fade] *= ramp
    sig[-fade:] *= ramp[::-1]
    return sig


def orbit_background(spec, ss=2):
    """The Mandelbrot set as the stage: bright exterior, interior a deep navy rather than black."""
    v = spec["view"]
    s = v["width"] / W / ss
    w, h = W * ss, H * ss
    cy_pix = v.get("center_px_y", H / 2) * ss
    cx0 = v["center"][0]
    cy0 = v["center"][1] + (cy_pix - h / 2) * s        # math y at the image's middle row (y up on screen)
    nu = zoom.escape(cx0, cy0, s, 0.0, w, h, 3000, 0, 0.0, 0.0)[::-1]    # rows run down in escape(); flip so +imag is up
    pal = np.array(spec.get("palette_rgb", [[40, 70, 150], [70, 150, 220], [190, 240, 255], [255, 200, 120], [240, 90, 120], [120, 60, 170]]), float)
    x = np.sqrt(np.maximum(nu, 0)) * spec.get("color_density", 0.22) + spec.get("color_phase", 0.0)
    x = x % 1.0 * len(pal)
    i0 = x.astype(int) % len(pal)
    fr = (x - np.floor(x))[..., None]
    img = pal[i0] * (1 - fr) + pal[(i0 + 1) % len(pal)] * fr
    img[nu < 0] = spec.get("interior_rgb", [22, 18, 58])
    im = Image.fromarray(img.astype(np.uint8))
    return im.resize((W, H), Image.LANCZOS) if ss != 1 else im, (cx0, cy0, s * ss)


def caption_standin(img, lines, top=150, max_right=929 - 24, size=96):
    """Stand-in for post.py's caption mode (overlay worker): big white bold text with a black outline,
    centred on the frame and shrunk until every line ends left of the Shorts UI column (right 14%)."""
    d = ImageDraw.Draw(img)
    while size > 40:
        f = ImageFont.truetype(BOLD, size)
        wmax = max(d.textlength(s, font=f) for s in lines)
        if W / 2 + wmax / 2 <= max_right:
            break
        size -= 2
    y = top
    for s in lines:
        w = d.textlength(s, font=f)
        d.text(((W - w) / 2, y), s, font=f, fill=(255, 255, 255), stroke_width=max(4, size // 11), stroke_fill=(0, 0, 0))
        y += int(size * 1.12)
    return dict(caption_size=size, caption_box=[int((W - wmax) / 2), top, int((W + wmax) / 2), y])


def orbit_frame(bg, geo, nt, spec, ss=2):
    """Frame = background + orbit polyline + the dot, drawn at ss x and downsampled for clean lines."""
    cx0, cy0, s = geo
    big = bg.resize((W * ss, H * ss), Image.BILINEAR)
    d = ImageDraw.Draw(big)

    def px(z):
        return ((W / 2 + (z.real - cx0) / s) * ss, (H / 2 - (z.imag - cy0) / s) * ss)

    pts = [px(nt["c"])] + [px(z) for z in nt["orbit"]]
    esc = nt["escaped_at"]
    lw = 4 * ss
    if len(pts) > 1:
        d.line(pts, fill=(0, 0, 0), width=lw + 4 * ss, joint="curve")
        for i in range(len(pts) - 1):
            red = esc is not None and i + 1 >= esc
            age = (len(pts) - 2 - i) / max(len(pts) - 1, 1)
            col = (255, 70, 70) if red else tuple(int(255 - 40 * age * k) for k in (0.2, 0.6, 1.0))
            d.line([pts[i], pts[i + 1]], fill=col, width=lw)
        for p in pts[1:]:
            r = 5 * ss
            d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=(255, 255, 255), outline=(0, 0, 0), width=ss)
        hx, hy = pts[-1]
        r = 14 * ss
        d.ellipse([hx - r, hy - r, hx + r, hy + r], outline=(255, 230, 90) if esc is None else (255, 70, 70), width=4 * ss)
    cxp, cyp = pts[0]
    r = 20 * ss
    d.ellipse([cxp - r, cyp - r, cxp + r, cyp + r], fill=(255, 255, 255) if esc is None else (255, 90, 90),
              outline=(0, 0, 0), width=5 * ss)
    im = big.resize((W, H), Image.LANCZOS)
    draw_orbit_caption(im, spec)
    return im


def draw_orbit_caption(im, spec):
    """spec "caption" (one line): render/post.py caption mode, same layout as the other spins.
    Old specs with only "caption_lines" keep the stand-in."""
    if spec.get("caption"):
        import post
        b = post.draw_caption(im, spec["caption"])
        return dict(caption_box=list(b), caption_renderer="render/post.py draw_caption")
    return caption_standin(im, spec["caption_lines"])


def orbit_sound(vid, mode="video"):
    """mode: video (finished mp4 in out/hq/), audio (wav + 6-frame sheet only, for concepts awaiting approval)."""
    spec = json.load(open(os.path.join(ROOT, "specs", f"{vid}.json")))
    notes = orbit_notes(spec)
    sig = orbit_audio(spec, notes)
    os.makedirs(os.path.join(ROOT, "out", "hq"), exist_ok=True)
    wav = os.path.join(ROOT, "out", f"{vid}.wav")
    pcm = np.round(sig * 32767).astype(np.int16)
    with wave.open(wav, "w") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    bg, geo = orbit_background(spec)
    nf = len(notes)
    sheet_at = [0, nf // 5, 2 * nf // 5, 3 * nf // 5, 4 * nf // 5, nf - 1]
    sheet = Image.new("RGB", (W // 3 * 6, H // 3))
    first_break = next((k / FPS for k, nt in enumerate(notes) if nt["escaped_at"] is not None), None)
    meta = dict(spec, format="orbit_sound", resolution="1080x1920", duration_s=round(nf / FPS, 2),
                audio_style="orbit_sonify", audio_peak_dbfs_wav=round(20 * math.log10(np.abs(sig).max()), 2),
                first_escape_s=first_break, phrase_s=spec.get("phrase_iterates", 45) / FPS, loop_type="none",
                on_screen_text="yes", caption=spec.get("caption") or " ".join(spec["caption_lines"]))
    cap = draw_orbit_caption(bg.copy(), spec)
    meta.update(cap)
    meta.setdefault("caption_renderer", "extras.caption_standin")

    def frames():
        for k, nt in enumerate(notes):
            fr = orbit_frame(bg, geo, nt, spec)
            if k in sheet_at:
                sheet.paste(fr.resize((W // 3, H // 3), Image.LANCZOS), (sheet_at.index(k) * W // 3, 0))
            yield fr

    if mode == "video":
        out = os.path.join(ROOT, "out", "hq", f"{vid}.mp4")
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                               "-r", str(FPS), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264",
                               "-preset", "slow", "-crf", "17", "-maxrate", "16M", "-bufsize", "32M", "-pix_fmt", "yuv420p",
                               "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
        for fr in frames():
            ff.stdin.write(np.asarray(fr, np.uint8).tobytes())
        ff.stdin.close(); ff.wait()
        meta["file"] = out
    else:
        for k in sheet_at:
            fr = orbit_frame(bg, geo, notes[k], spec)
            sheet.paste(fr.resize((W // 3, H // 3), Image.LANCZOS), (sheet_at.index(k) * W // 3, 0))
        meta["status"] = "waiting_approval"
    sheet.save(os.path.join(ROOT, "out", f"{vid}_sheet.jpg"), quality=88)
    meta["wav"] = wav
    json.dump(meta, open(os.path.join(ROOT, "out", f"{vid}.json"), "w"), indent=1)
    print("done", vid, mode, nf, "frames, first escape", first_break)
    return meta


if __name__ == "__main__":
    globals()[sys.argv[1]](*sys.argv[2:])
