"""Turn raw zoom renders (out/<raw>.mp4, 1080x1920) into the finished new-format Shorts in out/hq/<id>.mp4.

Formats:
  guess   "where does it end? A, B or C": 2 s still of the full set with three labelled spots, the zoom, 1 s answer
  scale   live readout of how small the screen is, if the opening frame were 1 km wide
  reverse zoom OUT instead of in (an exact loop played backwards still loops)
  race    the same zoom in two palettes, side by side: which side wins?
  versus  two different fractals stacked, same zoom speed
  spot    a perfect loop with one small thing that changes partway through: find it
  drop    slow build, the mini set lands on a hit with a flash
  plain   no change (seasonal palettes)

Usage: python3 render/post.py <format> <id> <raw> [raw2] [key=value ...]
"""
import sys, os, json, math, subprocess, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zoom

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "out")
W, H, FPS = 1080, 1920, 30
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
if not os.path.exists(BOLD):                       # macOS: same DejaVu files, shipped with matplotlib
    import matplotlib
    _mf = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf")
    BOLD, MONO = os.path.join(_mf, "DejaVuSans-Bold.ttf"), os.path.join(_mf, "DejaVuSansMono-Bold.ttf")


def frames(path):
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         stdout=subprocess.PIPE)
    n = W * H * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield Image.frombuffer("RGB", (W, H), b)
    p.wait()


def text(img, s, y, size=64, font=BOLD, fill=(255, 255, 255), x=None):
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(font, size)
    w = d.textlength(s, font=f)
    d.text(((img.width - w) / 2 if x is None else x, y), s, font=f, fill=fill, stroke_width=max(3, size // 12), stroke_fill=(0, 0, 0))


def encode(vid, frame_iter, audio_src=None, wav=None, af=None):
    """Write out/hq/<vid>.mp4. Audio comes from audio_src's track (optionally filtered) or a wav file."""
    os.makedirs(f"{OUT}/hq", exist_ok=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if wav:
        cmd += ["-i", wav, "-map", "0:v", "-map", "1:a"]
    elif audio_src:
        cmd += ["-i", audio_src, "-map", "0:v", "-map", "1:a"] + (["-af", af] if af else [])
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-maxrate", "12M", "-bufsize", "24M", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", f"{OUT}/hq/{vid}.mp4"]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = 0
    for fr in frame_iter:
        ff.stdin.write(np.asarray(fr.convert("RGB"), np.uint8).tobytes())
        n += 1
    ff.stdin.close(); ff.wait()
    return n


def meta(raw):
    return json.load(open(f"{OUT}/{raw}.json"))


def save_meta(vid, fmt, raws, extra=None):
    m = dict(meta(raws[0]))
    m.pop("frame_zoom_log10", None)
    m.update(id=vid, format=fmt, raw=raws, resolution="1080x1920", **(extra or {}))
    json.dump(m, open(f"{OUT}/{vid}.json", "w"), indent=1)
    print("done", vid, fmt)


def wav_of(path, dur, style, bpm=120):
    used = zoom.make_audio(path, dur, 0.0, 1.0, style, bpm)
    return path


# ---------------------------------------------------------------- formats
SPOTS = {"A": ("seahorse", (-0.7453, 0.1127)), "B": ("elephant", (0.275, 0.007)), "C": ("north_bulb", (-0.1592, 1.0338))}


def to_px(re, im):
    """Pixel position of a point on the opening Mandelbrot frame (center -0.75, 3.0 wide over 1080 px)."""
    return W / 2 + (re + 0.75) / 3.0 * W, H / 2 + im / 3.0 * W


def guess(vid, raw, answer):
    m = meta(raw)
    fr = list(frames(f"{OUT}/{raw}.mp4"))
    first = fr[0].copy(); d = ImageDraw.Draw(first)
    f = ImageFont.truetype(BOLD, 84)
    spots = {k: v[1] for k, v in SPOTS.items()}
    spots[answer] = tuple(m["target"])          # the correct circle sits exactly where the zoom ends
    for letter, (re, im) in spots.items():
        x, y = to_px(re, im)
        d.ellipse([x - 62, y - 62, x + 62, y + 62], outline=(255, 255, 255), width=9)
        d.ellipse([x - 62, y - 62, x + 62, y + 62], outline=(0, 0, 0), width=3)
        d.text((x + 70, y - 52), letter, font=f, fill=(255, 255, 255), stroke_width=7, stroke_fill=(0, 0, 0))
    text(first, "where does this zoom end?", 150, 70)
    text(first, "A, B or C", 245, 80, fill=(255, 225, 90))
    last = fr[-1].copy()
    text(last, f"it was {answer}", 820, 110, fill=(255, 225, 90))
    seq = [first] * (2 * FPS) + fr + [last] * FPS
    dur = len(seq) / FPS
    style = m.get("audio_style", "riser")
    wav = wav_of(f"/tmp/{vid}.wav", dur, "riser" if style == "arp" else style)   # arp banned 2026-11-28: riser instead
    encode(vid, iter(seq), wav=wav)
    save_meta(vid, "guess_where", [raw], dict(answer=answer, duration_s=round(dur, 2), on_screen_text="yes", loop_type="none"))


SIZES = [(1000, "a kilometer"), (100, "a football field"), (10, "a house"), (2, "a person"), (0.25, "a dinner plate"),
         (0.02, "a coin"), (2e-3, "an ant"), (5e-4, "a grain of sand"), (8e-5, "a human hair"), (1e-5, "a skin cell"),
         (1.5e-6, "a bacterium"), (1e-7, "a virus")]


def fmt_len(m):
    for unit, k in (("km", 1e3), ("m", 1), ("cm", 1e-2), ("mm", 1e-3), ("µm", 1e-6), ("nm", 1e-9)):
        if m >= k:
            v = m / k
            return f"{v:,.0f} {unit}" if v >= 10 else f"{v:.1f} {unit}"
    return f"{m * 1e9:.2f} nm"


def scale(vid, raw):
    m = meta(raw); zl = m["frame_zoom_log10"]
    def it():
        for i, fr in enumerate(frames(f"{OUT}/{raw}.mp4")):
            width = 1000 / 10 ** zl[min(i, len(zl) - 1)]
            near = min(SIZES, key=lambda s: abs(math.log10(s[0]) - math.log10(width)))
            text(fr, "if this screen started 1 km wide", 130, 54)
            text(fr, fmt_len(width), 1520, 120, font=MONO, fill=(255, 225, 90))
            text(fr, f"about {near[1]}", 1680, 66)
            yield fr
    encode(vid, it(), audio_src=f"{OUT}/{raw}.mp4")
    save_meta(vid, "scale_counter", [raw], dict(on_screen_text="yes", final_width_m=1000 / 10 ** zl[-1]))


def reverse(vid, raw):
    os.makedirs(f"{OUT}/hq", exist_ok=True)
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{OUT}/{raw}.mp4", "-vf", "reverse", "-af", "areverse",
                           "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-maxrate", "12M", "-bufsize", "24M",
                           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", f"{OUT}/hq/{vid}.mp4"])
    save_meta(vid, "zoom_out", [raw], dict(direction="out"))


def race(vid, raw_a, raw_b, name_a, name_b):
    def it():
        for fa, fb in zip(frames(f"{OUT}/{raw_a}.mp4"), frames(f"{OUT}/{raw_b}.mp4")):
            im = Image.new("RGB", (W, H))
            im.paste(fa.crop((270, 0, 810, H)), (0, 0))
            im.paste(fb.crop((270, 0, 810, H)), (540, 0))
            ImageDraw.Draw(im).rectangle([536, 0, 543, H], fill=(255, 255, 255))
            text(im, "which side wins?", 140, 76)
            text(im, name_a, 1700, 58, x=60)
            text(im, name_b, 1700, 58, x=600)
            yield im
    encode(vid, it(), audio_src=f"{OUT}/{raw_a}.mp4")
    save_meta(vid, "color_race", [raw_a, raw_b], dict(palette=f"{meta(raw_a)['palette']}+{meta(raw_b)['palette']}", on_screen_text="yes"))


def versus(vid, raw_top, raw_bot, name_top, name_bot):
    def it():
        for ft, fb in zip(frames(f"{OUT}/{raw_top}.mp4"), frames(f"{OUT}/{raw_bot}.mp4")):
            im = Image.new("RGB", (W, H))
            im.paste(ft.crop((0, 480, W, 1440)), (0, 0))
            im.paste(fb.crop((0, 480, W, 1440)), (0, 960))
            ImageDraw.Draw(im).rectangle([0, 956, W, 963], fill=(255, 255, 255))
            text(im, name_top, 40, 64, x=40)
            text(im, name_bot, 990, 64, x=40)
            text(im, "which one wins?", 1800, 60)
            yield im
    encode(vid, it(), audio_src=f"{OUT}/{raw_top}.mp4")
    save_meta(vid, "fractal_versus", [raw_top, raw_bot], dict(set=f"{meta(raw_top)['set']}+{meta(raw_bot)['set']}", on_screen_text="yes"))


def spot(vid, raw, cx, cy, mode="swap", start=0.45, length=0.9):
    """Inside a 70 px circle at (cx, cy) the colours rotate for `length` seconds starting at `start` of the clip."""
    n = int(round(meta(raw)["duration_s"] * FPS)); a = int(start * n); b = min(n, a + int(length * FPS))
    yy, xx = np.mgrid[0:H, 0:W]
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    alpha = (np.clip((55 - dist) / 18, 0, 1) * 0.6)[..., None]      # soft-edged, 55 px, 60% strength
    def it():
        for i, f in enumerate(frames(f"{OUT}/{raw}.mp4")):
            if a <= i < b:
                arr = np.asarray(f).astype(np.float32)
                other = arr[..., [2, 0, 1]] if mode == "swap" else np.repeat(arr.mean(axis=2, keepdims=True), 3, axis=2)
                arr = arr * (1 - alpha) + other * alpha     # partial colour swap (or greyscale) inside the circle
                f = Image.fromarray(arr.clip(0, 255).astype(np.uint8))
            else:
                f = f.copy()
            text(f, "one thing changes in this loop", 140, 56)
            text(f, "find it", 220, 76, fill=(255, 225, 90))
            yield f
    encode(vid, it(), audio_src=f"{OUT}/{raw}.mp4")
    save_meta(vid, "spot_difference", [raw], dict(on_screen_text="yes", anomaly=[cx, cy, mode, round(a / FPS, 2), round(b / FPS, 2)]))


def drop_audio(path, dur, sr=44100):
    """Riser that builds the whole clip, a beat of silence, then a hit right where the mini set lands (the loop seam)."""
    n = int(dur * sr); t = np.arange(n) / sr
    land = dur - 0.28
    x = np.clip(t / (land - 0.12), 0, 1)
    f = 80 * 2 ** (4 * x ** 1.6)
    rise = np.sin(2 * np.pi * np.cumsum(f) / sr) * x ** 2
    noise = np.random.default_rng(3).standard_normal(n) * x ** 3 * 0.35
    sig = (0.45 * rise + 0.6 * noise) * (t < land - 0.12)
    tt = np.clip(t - land, 0, None)
    hit = (np.sin(2 * np.pi * 50 * tt * np.exp(-2.5 * tt)) * np.exp(-4 * tt) * 1.6
           + np.random.default_rng(4).standard_normal(n) * np.exp(-25 * tt) * 0.6) * (t >= land)
    sig = sig + hit
    sig /= np.abs(sig).max()
    pcm = (sig * 0.8 * 32767).astype(np.int16)
    with wave.open(path, "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())


def drop(vid, raw):
    n = int(round(meta(raw)["duration_s"] * FPS)); land = n - int(0.28 * FPS)
    white = Image.new("RGB", (W, H), (255, 255, 255))
    def it():
        for i, f in enumerate(frames(f"{OUT}/{raw}.mp4")):
            if i >= land:
                f = Image.blend(f, white, 0.85 * (1 - (i - land) / (n - land)))
            yield f
    wav = f"/tmp/{vid}.wav"; drop_audio(wav, n / FPS)
    encode(vid, it(), wav=wav)
    save_meta(vid, "beat_drop", [raw], dict(audio_style="drop"))


def plain(vid, raw):
    os.makedirs(f"{OUT}/hq", exist_ok=True)
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{OUT}/{raw}.mp4", "-c:v", "libx264", "-preset", "slow",
                           "-crf", "17", "-maxrate", "12M", "-bufsize", "24M", "-pix_fmt", "yuv420p", "-c:a", "copy",
                           "-movflags", "+faststart", f"{OUT}/hq/{vid}.mp4"])
    save_meta(vid, "seasonal", [raw])


if __name__ == "__main__":
    a = sys.argv[1:]
    fn = globals()[a[0]]
    args = [int(x) if x.lstrip("-").isdigit() else (float(x) if x.replace(".", "", 1).isdigit() else x) for x in a[1:]]
    fn(*args)
