"""Recreation: six lanes of chess pieces hop down a checkerboard and each one lands on a piano key in time.

Reference (what our viewers watch, notes/audience_watch.md): FunnyFailAll's "Chess Pieces Playing Piano!"
(3IiIqbzwsFc, 14 s): starfield, a checkerboard floor running to the horizon, queues of coloured pawns, knights,
bishops, rooks, queens and kings hopping toward a keyboard, one piece landing per note, a heap building at the
front that tumbles away at the end. Our own code, sprites (drawn from a system font's chess glyphs), tune
(a pentatonic line written for this, six pitches, one per lane) and sound.

Usage: python3 render/recreate/chess.py [--still T]
"""
import sys, os, math, json, wave, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
from scipy import ndimage as ndi

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W, H, FPS, DUR = 1080, 1920, 60, 14.2
HY, YK = 0.17 * H, 0.79 * H                    # horizon, top edge of the keyboard
FONT = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"
PIECES = [("♟", "♙", (245, 245, 240), 0.80), ("♞", "♘", (250, 190, 40), 0.95), ("♝", "♗", (50, 200, 110), 1.0),
          ("♜", "♖", (70, 130, 240), 0.95), ("♛", "♕", (240, 70, 90), 1.08), ("♚", "♔", (170, 100, 240), 1.12)]
LANE_X = [(i - 2.5) * 0.155 * W for i in range(6)]
H0 = 0.118 * H                                  # sprite height at the keyboard edge (scale 1.0)
Z0, DZQ = 1.32, 0.42                            # depth of the front of the queue, spacing down the queue
STEP, T_START = 0.18, 0.6
TUNE = "0 1 2 3 4 5 . 5 4 3 2 . 3 . 1 2 0 . 2 3 5 4 3 . 4 2 3 1 2 0 . . 0 2 3 5 . 5 4 5 3 4 2 3 . 1 3 2 4 3 5 . 4 5 3 4 2 3 1 2 0 1 2 3 4 5 . 012345"
PITCH = [261.63, 293.66, 329.63, 392.00, 440.00, 523.25]     # C D E G A C
JUMP = 0.30                                     # seconds a piece is in the air on its way to the key


def sprite(i, S=440):
    fill, line, col, _ = PIECES[i]
    f = ImageFont.truetype(FONT, 360)
    m = Image.new("L", (S, S), 0); ImageDraw.Draw(m).text((S / 2, S / 2 + 10), fill, font=f, fill=255, anchor="mm")
    l = Image.new("L", (S, S), 0); ImageDraw.Draw(l).text((S / 2, S / 2 + 10), line, font=f, fill=255, anchor="mm")
    solid = ndi.binary_fill_holes(np.array(ImageChops.lighter(m, l)) > 100)
    solid = Image.fromarray((solid * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))
    outline = solid.filter(ImageFilter.MaxFilter(13))
    sh = np.clip(np.linspace(1.12, 0.8, S)[:, None] * np.linspace(1.08, 0.86, S)[None, :], 0, 1.25)
    base = np.clip(np.array(col)[None, None, :] * sh[..., None], 0, 255); dark = np.array(col) * 0.26
    so, ol, ln = (np.array(x)[..., None] / 255 for x in (solid, outline, l))
    rgb = dark * (1 - so) + base * so
    rgb = rgb * (1 - ln * 0.75 * so) + dark * ln * 0.75 * so
    a = np.zeros((S, S, 4), np.uint8); a[..., :3] = rgb; a[..., 3] = np.maximum(so, ol)[..., 0] * 255
    im = Image.fromarray(a, "RGBA")
    return im.crop(im.getbbox())


def backdrop():
    """Stars, checkerboard floor fading into the distance, keyboard. The camera never moves, so this is drawn once."""
    ss = 2
    w, h = W * ss, H * ss
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); yy /= ss; xx /= ss
    img = np.zeros((h, w, 3), np.float32)
    img[...] = np.array([4, 5, 14], np.float32) + np.clip((yy - HY * 0.2) / H, 0, 1)[..., None] * np.array([6, 8, 22], np.float32)
    z = (YK - HY) / np.maximum(yy - HY, 1e-3)
    xw = (xx - W / 2) * z
    cell = 0.155 * W
    chk = (np.floor(xw / cell + 0.5) + np.floor(z / 0.42)) % 2
    fog = np.clip(1.2 - z / 6.5, 0, 1) ** 1.6
    floor = (np.where(chk[..., None] > 0, np.array([58, 62, 96], np.float32), np.array([20, 22, 44], np.float32))) * fog[..., None]
    onfloor = (yy > HY) & (yy < YK)
    img[onfloor] = np.maximum(img[onfloor], floor[onfloor])
    out = img.reshape(H, ss, W, ss, 3).mean(axis=(1, 3))
    rng = np.random.default_rng(4)
    for _ in range(260):                          # stars, above and over the dark far floor
        x, y = rng.integers(0, W), rng.integers(0, int(YK * 0.62)); b = rng.uniform(60, 230)
        out[y, x] = np.maximum(out[y, x], b)
        if b > 190 and 0 < x < W - 1 and 0 < y < H - 1:
            out[y - 1:y + 2, x] = np.maximum(out[y - 1:y + 2, x], b * 0.5); out[y, x - 1:x + 2] = np.maximum(out[y, x - 1:x + 2], b * 0.5)
    # keyboard: 26 white keys, black keys on the upper 58%
    ky0 = int(YK); kw = W / 26
    kb = np.full((H - ky0, W, 3), 232, np.float32)
    kb *= np.linspace(0.86, 1.0, H - ky0)[:, None, None]
    xs = np.arange(W)
    kb[:, (xs % kw) < 2.2] = 70
    for k in range(26):
        if k % 7 in (0, 1, 3, 4, 5):              # C D F G A have a black key on their right
            x0, x1 = int((k + 1) * kw - kw * 0.30), int((k + 1) * kw + kw * 0.30)
            kb[:int((H - ky0) * 0.58), max(x0, 0):min(x1, W)] = 16
    kb[:5] = 30
    out[ky0:] = kb
    return np.clip(out, 0, 255).astype(np.uint8), kw


def piano(f, dur, sr):
    t = np.arange(int(dur * sr)) / sr
    w = np.zeros_like(t)
    for k, g in enumerate([1.0, 0.55, 0.32, 0.18, 0.10, 0.06], 1):
        fk = f * k * math.sqrt(1 + 0.0004 * k * k)
        w += g * np.sin(2 * math.pi * fk * t) * np.exp(-t * (1.8 + 0.9 * k))
    w += 0.25 * np.random.default_rng(int(f)).normal(0, 1, len(t)) * np.exp(-t / 0.004)      # hammer
    w[:64] *= np.linspace(0, 1, 64)
    return w


def run(still=None):
    steps = TUNE.split()
    notes = []                                   # (time, lane)
    for s, tok in enumerate(steps):
        if tok != ".":
            for ch in tok:
                notes.append((T_START + s * STEP, int(ch)))
    t_end = notes[-1][0]
    t_tumble = t_end + 0.55
    per_lane = [[t for t, l in notes if l == L] for L in range(6)]
    spr = [sprite(i) for i in range(6)]
    bg, kw = backdrop()
    rng = np.random.default_rng(9)
    cache = {}

    def scaled(i, hpx, fog=1.0, rot=0.0):
        key = (i, int(hpx), round(fog, 2), round(rot, 1))
        if key not in cache:
            s = spr[i]; hp = max(int(hpx), 3)
            im = s.resize((max(int(s.width * hp / s.height), 2), hp), Image.LANCZOS)
            if fog < 0.995:
                a = np.array(im, np.float32); a[..., :3] *= fog; im = Image.fromarray(a.astype(np.uint8), "RGBA")
            if rot:
                im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
            cache[key] = im
        return cache[key]

    def proj(xw, z):
        return W / 2 + xw / z, HY + (YK - HY) / z

    # where each landed piece ends up: on its key first, then leaning on the heap
    land = {}
    for L in range(6):
        for n, t in enumerate(per_lane[L]):
            jx = 0 if n == 0 else rng.uniform(-0.055, 0.055) * W
            land[(L, n)] = dict(x=W / 2 + LANE_X[L] + jx, y=YK + 26 - min(n, 9) * 13 - rng.uniform(0, 10), rot=0.0 if n == 0 else rng.uniform(-32, 32),
                                vx=rng.uniform(-420, 420) + LANE_X[L] * 0.9, vy=rng.uniform(-1500, -700), spin=rng.uniform(-420, 420))
    out_dir = f"{ROOT}/out/rec"; os.makedirs(out_dir, exist_ok=True)
    pipe = None
    if still is None:
        pipe = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                                 "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", f"{out_dir}/chess_v.mp4"], stdin=subprocess.PIPE)
    xs = np.arange(W, dtype=np.float32)
    for fi in range(int(round(DUR * FPS))):
        t = fi / FPS
        if still is not None and t < still:
            continue
        frame = bg.astype(np.float32)
        # lit keys and the glow above them
        for L in range(6):
            last = [x for x in per_lane[L] if x <= t]
            if not last:
                continue
            age = t - last[-1]
            a = max(0.0, 1 - age / 0.55)
            if a <= 0:
                continue
            col = np.array(PIECES[L][2], np.float32)
            kx = W / 2 + LANE_X[L]; k0 = int(kx // kw * kw) + 3; k1 = int(kx // kw * kw + kw) - 1
            frame[int(YK) + 5:, k0:k1] = frame[int(YK) + 5:, k0:k1] * (1 - 0.8 * a) + col * 0.8 * a
            g = np.exp(-((xs - kx) / 34) ** 2)[None, :, None] * np.linspace(0, 1, 420)[:, None, None] ** 2 * 0.42 * a
            y0 = int(YK) - 420
            frame[y0:int(YK)] = frame[y0:int(YK)] * (1 - g) + col * g
        im = Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8))
        draw = []                                # (depth for sorting, image, x centre, y base)
        flying, heap = [], []
        for L in range(6):
            times = per_lane[L]
            # how far the queue has advanced: one slot per departure, eased over the jump
            adv = sum(min(1.0, max(0.0, (t - (x - JUMP)) / JUMP)) for x in times)
            done = sum(1 for x in times if x - JUMP <= t)
            for n in range(done, done + 34):     # still queued
                slot = n - adv
                z = Z0 + slot * DZQ + [0.0, 0.09, 0.03, 0.12, 0.05, 0.10][L] * min(slot, 1.0)   # lanes a little out of step
                if z > 15: break
                x, y = proj(LANE_X[L], z)
                hop = abs(math.sin(math.pi * (t / (2 * STEP) + n * 0.37 + L * 0.21))) * 0.30 * H0 / z
                fog = float(np.clip(1.25 - z / 9.0, 0.16, 1.0))
                draw.append((z, scaled(L, H0 * PIECES[L][3] / z, fog), x, y - hop))
            for n in range(done):
                x = times[n]; d = land[(L, n)]
                if t < x:                        # in the air: from the front of the queue to its spot
                    u = 1 - (x - t) / JUMP
                    sx, sy = proj(LANE_X[L], Z0)
                    px = sx + (d["x"] - sx) * u; py = sy + (d["y"] - sy) * u - math.sin(math.pi * u) * 0.11 * H
                    sc = (1 / Z0) + (1 - 1 / Z0) * u
                    flying.append((x, scaled(L, H0 * PIECES[L][3] * sc, 1.0, round(d["rot"] * u / 4) * 4), px, py))
                elif t < t_tumble:
                    sq = 1 - 0.10 * max(0.0, 1 - (t - x) / 0.12)            # a small squash on landing
                    heap.append((x, scaled(L, H0 * PIECES[L][3] * sq, 1.0, d["rot"]), d["x"], d["y"]))
                else:                            # the heap is thrown up and falls away
                    tau = t - t_tumble
                    px = d["x"] + d["vx"] * tau; py = d["y"] + d["vy"] * tau + 0.5 * 4200 * tau * tau
                    if py < H + 300:
                        heap.append((x, scaled(L, H0 * PIECES[L][3], 1.0, round((d["rot"] + d["spin"] * tau) / 3) * 3), px, py))
        for z, s, x, y in sorted(draw, key=lambda q: -q[0]):
            im.paste(s, (int(round(x - s.width / 2)), int(round(y - s.height))), s)
        for _, s, x, y in sorted(heap, key=lambda q: q[0]) + sorted(flying, key=lambda q: q[0]):
            im.paste(s, (int(round(x - s.width / 2)), int(round(y - s.height * (0.5 if s.height > H0 * 1.25 else 1.0) - (0 if s.height <= H0 * 1.25 else H0 * 0.5)))), s)
        if still is not None:
            im.save(f"{out_dir}/chess_{still:.1f}.jpg", quality=92); print("still", t); return
        pipe.stdin.write(im.tobytes())
    pipe.stdin.close(); pipe.wait()
    sr = 48000
    a = np.zeros(int((DUR + 2) * sr))
    tones = [piano(f, 1.8, sr) for f in PITCH]
    for t, L in notes:
        i = int(t * sr); a[i:i + len(tones[L])] += 0.5 * tones[L]
    for j, t in enumerate(np.arange(T_START, t_end, STEP * 4)):          # a quiet low note under each bar
        w = piano([65.41, 98.0, 110.0, 87.31][j % 4], 1.4, sr); i = int(t * sr); a[i:i + len(w)] += 0.33 * w
    for j in range(14):                                                   # the heap going over: a quick run down the keys
        w = piano(1046.5 * 2 ** (-[0, 3, 5, 7, 10][j % 5] / 12 - (j // 5)), 0.6, sr); i = int((t_tumble + j * 0.045) * sr); a[i:i + len(w)] += 0.22 * w
    a = np.tanh(a[:int(DUR * sr)] * 1.1); a[-int(0.3 * sr):] *= np.linspace(1, 0, int(0.3 * sr))
    with wave.open(f"{out_dir}/chess.wav", "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(sr); f.writeframes((a / np.abs(a).max() * 0.89 * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{out_dir}/chess_v.mp4", "-i", f"{out_dir}/chess.wav", "-c:v", "copy",
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", f"{out_dir}/chess.mp4"], check=True)
    os.remove(f"{out_dir}/chess_v.mp4")
    json.dump(dict(id="chess", duration_s=DUR, fps=FPS, notes=len(notes), tumble_at_s=round(t_tumble, 2), reference=["3IiIqbzwsFc"], renderer="render/recreate/chess.py"),
              open(f"{out_dir}/chess.json", "w"), indent=1)
    print("wrote chess.mp4", len(notes), "notes, tumble at", round(t_tumble, 2))


if __name__ == "__main__":
    run(float(sys.argv[sys.argv.index("--still") + 1]) if "--still" in sys.argv else None)
