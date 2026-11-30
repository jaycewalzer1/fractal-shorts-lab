"""Recreation: lines of maths written in piano-roll notes fly down a four-sided tunnel and land on piano keys.

Reference (what our viewers watch, notes/audience_watch.md): Piano Pixels' "Wrong Squares" (KkuJYgVAMNc, 15 s):
equations drawn out of MIDI notes on the four walls of a tunnel, each line played on the keys as it arrives,
counting up and then back down. Our own code, text and sound. Our text is the zoom itself: every line doubles
(2^1 = 2 up to 2^26 = 67,108,864 and back), which is what one second of a Mandelbrot zoom does about four times.

Usage: python3 render/recreate/tunnel.py [--still T]
"""
import sys, os, math, json, wave, subprocess, colorsys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W, H, FPS, DUR = 1080, 1920, 60, 15.0
NCOL = 112                      # note columns across a wall
TOP_N = 26                      # counts 2^1 .. 2^TOP_N and back
ROWS = 7                        # glyph height in notes
RPL = 13                        # roll rows per line (7 of text, 6 of gap)
DZ = 0.085                      # tunnel depth one roll row takes
ZK = 1.15                       # depth where the wall ends and the keyboard starts
F5 = {"0": "01110 10001 10011 10101 11001 10001 01110", "1": "00100 01100 00100 00100 00100 00100 01110",
      "2": "01110 10001 00001 00010 00100 01000 11111", "3": "11110 00001 00001 01110 00001 00001 11110",
      "4": "00010 00110 01010 10010 11111 00010 00010", "5": "11111 10000 11110 00001 00001 10001 01110",
      "6": "00110 01000 10000 11110 10001 10001 01110", "7": "11111 00001 00010 00100 01000 01000 01000",
      "8": "01110 10001 10001 01110 10001 10001 01110", "9": "01110 10001 10001 01111 00001 00010 01100",
      "=": "00000 00000 11111 00000 11111 00000 00000", " ": "00000 00000 00000 00000 00000 00000 00000"}
F3 = {"0": "111 101 101 111", "1": "010 110 010 111", "2": "110 001 010 111", "3": "111 011 001 111", "4": "101 101 111 001",
      "5": "111 110 001 110", "6": "011 110 101 111", "7": "111 001 010 010", "8": "111 111 101 111", "9": "111 101 011 110"}


def line_bitmap(n):
    """One line as (7 x NCOL) colour indices: 0 empty, 1 base, 2 exponent, 3 equals sign, 4 result."""
    cells = []                                   # (column bitmap rows, colour id)
    def big(ch, cid):
        cells.append(([r for r in F5[ch].split()], cid))
    big("2", 1)
    for ch in str(n):                            # exponent: small digits on the top rows
        cells.append(([r for r in F3[ch].split()] + ["000"] * 3, 2))
    big(" ", 0); big("=", 3); big(" ", 0)
    for ch in str(2 ** n):
        big(ch, 4)
    width = sum(len(c[0][0]) + 1 for c in cells) - 1
    out = np.zeros((ROWS, NCOL), np.uint8)
    x0 = (NCOL - width - 3) // 2
    for rows, cid in cells:
        for j, r in enumerate(rows):
            lean = (ROWS - 1 - j) // 2            # italic: upper rows lean right
            for i, bit in enumerate(r):
                if bit == "1" and 0 <= x0 + i + lean < NCOL:
                    out[j, x0 + i + lean] = cid
        x0 += len(rows[0]) + 1
    return out


def build_roll():
    seq = list(range(1, TOP_N + 1)) + list(range(TOP_N - 1, 0, -1))
    roll = np.zeros((len(seq) * RPL + 4, NCOL, 3), np.uint8)
    lines = []
    for li, n in enumerate(seq):
        bm = line_bitmap(n)
        hue = (li * 0.137) % 1.0
        pal = {1: colorsys.hsv_to_rgb(hue, 0.65, 1.0), 2: colorsys.hsv_to_rgb((hue + 0.33) % 1, 0.6, 1.0), 3: (1, 1, 1),
               4: colorsys.hsv_to_rgb((hue + 0.62) % 1, 0.6, 1.0)}
        base = li * RPL
        for j in range(ROWS):                     # row 0 of the glyph is its top: the far end, so it arrives last
            for c in range(NCOL):
                if bm[j, c]:
                    roll[base + (ROWS - 1 - j), c] = [int(255 * v) for v in pal[bm[j, c]]]
        lines.append((n, base, bm))
    return roll, lines, seq


def geometry(ss=2):
    """Per sub-pixel: which wall, column across it, depth. Tunnel walls meet the frame edges at depth 1."""
    w, h = W * ss, H * ss
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx, dy = (xx + 0.5 - w / 2) / (w / 2), (yy + 0.5 - h / 2) / (h / 2)      # -1..1 both ways
    floor = np.abs(dy) >= np.abs(dx)                                        # floor/ceiling vs side walls
    z = 1.0 / np.maximum(np.where(floor, np.abs(dy), np.abs(dx)), 1e-4)
    u = np.where(floor, dx * z * np.sign(dy), dy * z * -np.sign(dx))        # across the wall, mirrored on opposite walls
    side_scale = np.where(floor, 1.0, H / W)                                 # side walls are taller than the floor is wide
    col = np.floor((u * side_scale * 0.5 + 0.5) * NCOL).astype(np.int32)
    ok = (col >= 0) & (col < NCOL)
    return floor, z, np.clip(col, 0, NCOL - 1), ok, u


def keyboard_tex(u, z, floor):
    """Piano strip between depth 1 and ZK on the floor and ceiling: 52 white keys, black keys on the far part."""
    k = (u * 0.5 + 0.5) * 52
    ki = np.floor(k).astype(int); fr = k - ki
    white = np.where((fr < 0.06) | (fr > 0.94), 60, 236).astype(np.float32)
    has_black = np.isin(ki % 7, [0, 2, 3, 5, 6])                              # black key sits at the right edge of these whites (A0 layout)
    near_edge = (fr > 0.68) & has_black | (fr < 0.32) & np.isin((ki - 1) % 7, [0, 2, 3, 5, 6]) & (ki > 0)
    far_part = z > 1.0 + (ZK - 1.0) * 0.38
    tex = np.where(near_edge & far_part, 18, white)
    on = floor & (z < ZK) & (ki >= 0) & (ki < 52)
    return tex, on


def tone(f, dur, sr):
    t = np.arange(int(dur * sr)) / sr
    w = (np.sin(2 * math.pi * f * t) + 0.45 * np.sin(2 * math.pi * 2 * f * t) * np.exp(-t / 0.12) + 0.2 * np.sin(2 * math.pi * 3 * f * t) * np.exp(-t / 0.06)) * np.exp(-t / 0.22)
    w[:96] *= np.linspace(0, 1, 96)
    return w


def soundtrack(lines, t_hit, row_dt, sr=48000):
    """Each row of each line strikes the keys under its lit columns. Columns are folded onto a pentatonic scale
    so a whole line landing at once is a chord and not a smear."""
    a = np.zeros(int((DUR + 1) * sr))
    penta = [0, 2, 4, 7, 9]
    tones = {}
    for (n, base, bm), t0 in zip(lines, t_hit):
        for j in range(ROWS):
            cols = np.nonzero(bm[ROWS - 1 - j])[0]
            if not len(cols):
                continue
            steps = sorted(set(int(c * 20 / NCOL) for c in cols))            # 20 scale steps across the wall: four octaves
            g = 0.30 / math.sqrt(len(steps))
            for s in steps:
                f = 110.0 * 2 ** ((penta[s % 5] + 12 * (s // 5)) / 12)
                if s not in tones:
                    tones[s] = tone(f, 0.55, sr)
                i = int((t0 + j * row_dt) * sr)
                if 0 <= i < len(a) - len(tones[s]):
                    a[i:i + len(tones[s])] += g * tones[s]
    a = np.tanh(a[:int(DUR * sr)] * 1.1)
    a[-int(0.3 * sr):] *= np.linspace(1, 0, int(0.3 * sr))
    return (a / np.abs(a).max() * 0.89).astype(np.float32), sr


def run(still=None):
    roll, lines, seq = build_roll()
    ss = 2
    floor, z, col, ok, u = geometry(ss)
    ktex, kon = keyboard_tex(u, z, floor)
    nrows = roll.shape[0]
    # the roll moves toward the camera at a steady rate: the first line lands at 0.45 s, the last by 14.2 s
    t_first, t_last = 0.45, 14.2
    speed = (len(seq) - 1) * RPL / (t_last - t_first)                         # roll rows per second
    row_dt = 1.0 / speed
    t_hit = [t_first + li * RPL / speed for li in range(len(seq))]
    depth_rows = (z - ZK) / DZ                                                # rows beyond the keyboard edge
    fade = np.clip(1.25 - z / 16.0, 0, 1) ** 1.5 * np.clip((z - 0.98) * 30, 0, 1)
    wall = ok & (z >= ZK) & (z < 22)
    out_dir = f"{ROOT}/out/rec"; os.makedirs(out_dir, exist_ok=True)
    pipe = None
    if still is None:
        pipe = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                                 "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", f"{out_dir}/tunnel_v.mp4"], stdin=subprocess.PIPE)
    kcol = np.clip(np.floor((u * 0.5 + 0.5) * NCOL).astype(int), 0, NCOL - 1)
    beam = np.clip(1 - (z - ZK) / 0.5, 0, 1) ** 2 * (z >= ZK) * floor          # glow rising off the keys
    for fi in range(int(round(DUR * FPS))):
        t = fi / FPS
        if still is not None and t < still:
            continue
        head = (t - t_first) * speed                                          # roll row now at the keyboard edge
        r = np.floor(depth_rows + head).astype(np.int32)
        valid = wall & (r >= 0) & (r < nrows)
        img = np.zeros((H * ss, W * ss, 3), np.float32)
        img[valid] = roll[r[valid], col[valid]] * fade[valid][:, None]
        # keys: lit by whatever note is crossing the edge (and the row just before it, so a hit lasts a few frames)
        lit = np.zeros((NCOL, 3), np.float32)
        for back in range(0, 3):
            rr = int(math.floor(head)) - back
            if 0 <= rr < nrows:
                lit = np.maximum(lit, roll[rr].astype(np.float32) * (1 - back * 0.3))
        kb = np.repeat(ktex[..., None], 3, axis=2)
        lk = lit[kcol]
        has = lk.max(axis=2, keepdims=True) > 0
        kb = np.where(has, kb * 0.25 + lk * 0.85, kb)
        img[kon] = kb[kon]
        img += lk * beam[..., None] * 0.55
        frame = np.clip(img.reshape(H, ss, W, ss, 3).mean(axis=(1, 3)), 0, 255).astype(np.uint8)
        if still is not None:
            from PIL import Image
            Image.fromarray(frame).save(f"{out_dir}/tunnel_{still:.1f}.jpg", quality=92); print("still", t); return
        pipe.stdin.write(frame.tobytes())
    pipe.stdin.close(); pipe.wait()
    audio, sr = soundtrack(lines, t_hit, row_dt)
    with wave.open(f"{out_dir}/tunnel.wav", "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(sr); f.writeframes((audio * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{out_dir}/tunnel_v.mp4", "-i", f"{out_dir}/tunnel.wav", "-c:v", "copy",
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", f"{out_dir}/tunnel.mp4"], check=True)
    os.remove(f"{out_dir}/tunnel_v.mp4")
    json.dump(dict(id="tunnel", duration_s=DUR, fps=FPS, lines=len(seq), top="2^%d" % TOP_N, reference=["KkuJYgVAMNc"], renderer="render/recreate/tunnel.py"),
              open(f"{out_dir}/tunnel.json", "w"), indent=1)
    print("wrote tunnel.mp4", len(seq), "lines")


if __name__ == "__main__":
    run(float(sys.argv[sys.argv.index("--still") + 1]) if "--still" in sys.argv else None)
