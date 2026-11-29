"""Pause-game prototypes: a game layer on top of a finished zoom (2026-11-29, Jayce asked for engagement tricks).

    .venv/bin/python tools/pause_games.py [pg01 pg02 pg03]

The zoom underneath stays untouched; the game is a header plus one element that changes every frame or two, so
landing on a result means pausing (or rewatching). Audio is copied from the base, so the loop and riser stay as they
are. Writes out/pause/<id>.mp4 plus a contact sheet out/pause/<id>_sheet.jpg.

  pg01  pause to see your 2027      a card that flips through 2027 outcomes every 2 frames
  pg02  stop it on 1 billion x      the live zoom counter; one frame reads exactly 1,000,000,000x
  pg03  only 1 frame is gold        one frame tinted gold with "you found it"
"""
import json, os, subprocess, sys
import numpy as np
import matplotlib
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
BOLD = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf", "DejaVuSans-Bold.ttf")
W, H, FPS = 1080, 1920, 30
BASE = os.path.join(ROOT, "out", "h04r.mp4")
OUT = os.path.join(ROOT, "out", "pause")

YEAR = ["new job", "glow up", "trip abroad", "big raise", "new love", "new pet", "own place", "debt free",
        "best friend", "new city", "dream car", "promotion", "healthy era", "wedding", "side hustle",
        "baby", "peace", "lots of money"]


def frames(path):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         stdout=subprocess.PIPE)
    while True:
        b = p.stdout.read(W * H * 3)
        if len(b) < W * H * 3:
            break
        yield Image.fromarray(np.frombuffer(b, np.uint8).reshape(H, W, 3))
    p.wait()


def text(d, s, y, size, fill=(255, 255, 255), stroke=(0, 0, 0)):
    f = ImageFont.truetype(BOLD, size)
    w = d.textlength(s, font=f)
    d.text(((W - w) / 2, y), s, font=f, fill=fill, stroke_width=max(3, size // 12), stroke_fill=stroke)


def card(img, s, y=820, size=92):
    d = ImageDraw.Draw(img, "RGBA")
    f = ImageFont.truetype(BOLD, size)
    w = d.textlength(s, font=f)
    d.rounded_rectangle(((W - w) / 2 - 48, y - 30, (W + w) / 2 + 48, y + size + 40), 36, fill=(255, 255, 255, 235))
    d.text(((W - w) / 2, y), s, font=f, fill=(20, 20, 20))


def pg01(i, img, z):
    d = ImageDraw.Draw(img)
    text(d, "PAUSE TO SEE", 230, 84)
    text(d, "YOUR 2027", 330, 110, fill=(255, 214, 90))
    card(img, YEAR[(i // 2) % len(YEAR)])
    return img


def pg02(i, img, z, hit):
    d = ImageDraw.Draw(img)
    text(d, "STOP IT ON", 230, 84)
    text(d, "1,000,000,000x", 330, 100, fill=(255, 214, 90))
    v = 10 ** 9 if i == hit else round(10 ** z[i])
    card(img, f"{v:,}x", size=88)
    return img


def pg03(i, img, z, gold):
    d = ImageDraw.Draw(img)
    if i == gold:
        a = np.asarray(img, np.float32)
        lum = a.mean(axis=2, keepdims=True) / 255
        img = Image.fromarray(np.clip(lum * np.array([255, 200, 60]) + 30, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(img)
        text(d, "YOU FOUND IT", 820, 110, fill=(255, 255, 255))
        text(d, "comment GOLD", 960, 72)
    text(d, "ONLY 1 FRAME", 230, 84)
    text(d, "IS GOLD", 330, 110, fill=(255, 214, 90))
    text(d, "pause on it", 470, 64)
    return img


def build(vid):
    z = json.load(open(BASE.replace(".mp4", ".json")))["frame_zoom_log10"]
    hit = int(np.argmin([abs(v - 9) for v in z]))
    gold = int(len(z) * 0.69)
    fn = {"pg01": lambda i, im: pg01(i, im, z), "pg02": lambda i, im: pg02(i, im, z, hit),
          "pg03": lambda i, im: pg03(i, im, z, gold)}[vid]
    os.makedirs(OUT, exist_ok=True)
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-i", BASE, "-map", "0:v", "-map", "1:a", "-c:v", "libx264",
                           "-preset", "slow", "-crf", "17", "-maxrate", "16M", "-bufsize", "32M", "-pix_fmt", "yuv420p",
                           "-c:a", "copy", "-movflags", "+faststart", f"{OUT}/{vid}.mp4"], stdin=subprocess.PIPE)
    sheet = []
    for i, im in enumerate(frames(BASE)):
        im = fn(i, im.copy())
        ff.stdin.write(np.asarray(im, np.uint8).tobytes())
        if i in (20, 120, hit if vid == "pg02" else gold if vid == "pg03" else 200):
            sheet.append(im.resize((360, 640)))
    ff.stdin.close(); ff.wait()
    s = Image.new("RGB", (360 * len(sheet), 640))
    for k, im in enumerate(sheet):
        s.paste(im, (360 * k, 0))
    s.save(f"{OUT}/{vid}_sheet.jpg", quality=85)
    print("done", vid, "hit" if vid == "pg02" else "", hit if vid == "pg02" else gold if vid == "pg03" else "")


if __name__ == "__main__":
    for v in sys.argv[1:] or ["pg01", "pg02", "pg03"]:
        build(v)
