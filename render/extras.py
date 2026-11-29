"""Non-zoom fractal Shorts, one function per format. 1080x1920, 30 fps.

Formats (format column in data/videos.csv):
  julia_morph      the Julia set while its constant c walks once around a circle (perfect loop)
  iteration_build  the Mandelbrot set appearing as the step limit goes 1, 2, 3, ... with a counter
  mandel_julia_map a dot moving over the Mandelbrot set on top, the Julia set for that dot below
  multibrot_morph  z^d + c while the power d slides 2 -> 6 -> 2 (perfect loop)
  text_hook        an existing zoom with one line of on-screen text (A/B against the same zoom without it)

Usage: python3 render/extras.py <format> <id>
"""
import sys, os, math, cmath, json, subprocess
import numpy as np
import numba as nb
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zoom

W, H, FPS = 1080, 1920, 30
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
if not os.path.exists(BOLD):                       # macOS: same DejaVu files, shipped with matplotlib
    import matplotlib
    _mf = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf")
    BOLD, MONO = os.path.join(_mf, "DejaVuSans-Bold.ttf"), os.path.join(_mf, "DejaVuSansMono-Bold.ttf")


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
    wav = f"/tmp/{vid}.wav"
    used = zoom.make_audio(wav, dur, 0.0, 1.0, audio_style, bpm)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "17",
                           "-maxrate", "16M", "-bufsize", "32M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
                           "-shortest", "-movflags", "+faststart", f"{out}/{vid}.mp4"], stdin=subprocess.PIPE)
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
            c = 0.7885 * cmath.exp(2j * math.pi * k / N)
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
    encode(vid, frames(), dur, "arp", 120, {"format": "iteration_build", "set": "mandelbrot", "palette": "rainbow",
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
    encode(vid, frames(), dur, "arp", 120, {"format": "iteration_build", "set": "mandelbrot", "palette": "rainbow",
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
            th = 2 * math.pi * k / N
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
            d = 4.0 - 2.0 * math.cos(2 * math.pi * k / N)                       # 2 -> 6 -> 2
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


if __name__ == "__main__":
    globals()[sys.argv[1]](sys.argv[2])
