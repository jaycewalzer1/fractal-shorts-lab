"""Recreation: a ring bounces inside a circle and grows on every bounce until it fits, locks in place, and the
next one starts in what is left. Two rings of each rainbow colour stack inward, then the whole thing bursts.

Reference (what our viewers watch, notes/audience_watch.md): Pati's "Two of Each Color... Then Wait for the
Explosion" (ZEc5MbpiOrs, 60 s). Our own code, colours and sound: every bounce is a struck note that climbs
as the ring grows, a lock is a low bell, the burst is a chord.

Usage: python3 render/recreate/rings.py [--still T] [--dur 60]
"""
import sys, os, math, json, wave, subprocess
import numpy as np
import numba as nb

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W, H, FPS = 1080, 1920, 60
CX, CY, R0 = W / 2, H / 2, 0.45 * W
BG = (6, 9, 15)
COLORS = [(214, 16, 16), (245, 138, 16), (253, 228, 16), (26, 178, 74), (46, 110, 232), (30, 42, 140), (166, 18, 232)]
NR = 14
TH = R0 / NR                                   # band thickness
T_RING = [4.3] * 12 + [2.6, 2.0]               # seconds each ring takes to grow and lock
T0, HOLD = 0.35, 0.8                           # lead-in, and the pause before the burst
SCALE = [0, 2, 4, 7, 9]                        # major pentatonic


def plan():
    """Every straight segment of every ring: start time, start point, direction, speed, radius, stroke."""
    rng = np.random.default_rng(11)
    segs, hits, locks = [], [], []
    t = T0
    for k in range(NR):
        Rc = R0 - k * TH                        # the hole this ring bounces in
        rfin = Rc - TH / 2
        nb_ = max(7, int(round(20 * (Rc / R0) ** 0.6)))
        r0 = 4.0
        radii = [r0 + (rfin - r0) * (i / nb_) ** 1.15 for i in range(nb_ + 1)]
        stroke = [3.0 + (TH - 3.0) * (r / rfin) for r in radii]
        if k == NR - 1:                         # the last one fills the centre as a disc
            radii = [r0 + (Rc / 2 - r0) * (i / nb_) for i in range(nb_ + 1)]
            stroke = [2 * r for r in radii]
        p = np.zeros(2); a = rng.uniform(0, 2 * math.pi); u = np.array([math.cos(a), math.sin(a)])
        path = []
        for i in range(nb_):
            rho = max(Rc - radii[i] - stroke[i] / 2, 0.0)
            b = p @ u; c = p @ p - rho * rho
            d = -b + math.sqrt(max(b * b - c, 0.0))
            path.append((p.copy(), u.copy(), d, radii[i], stroke[i]))
            q = p + d * u
            n = q / max(np.linalg.norm(q), 1e-9)
            u = u - 2 * (u @ n) * n
            ang = rng.normal(0, 0.12)           # a touch of scatter so the path never settles into a star
            u = np.array([u[0] * math.cos(ang) - u[1] * math.sin(ang), u[0] * math.sin(ang) + u[1] * math.cos(ang)])
            rho2 = max(Rc - radii[i + 1] - stroke[i + 1] / 2, 0.0)
            p = n * rho2
            if u @ n > -0.05:                   # always head back into the hole
                u = u - 2 * (u @ n) * n if u @ n > 0 else -n
        total = sum(s[2] for s in path)
        v = total / T_RING[k]
        for i, (p0, u0, d, r, s) in enumerate(path):
            segs.append(dict(k=k, t0=t, t1=t + d / v, p=p0, u=u0, v=v, r=r, s=s))
            t += d / v
            hits.append((t, k, i, nb_))
        locks.append(t)
    return segs, hits, locks


def ring_alpha(dist, r, s):
    return np.clip(s / 2 + 0.5 - np.abs(dist - r), 0, 1)


def background(dist, nlocked, burst=False):
    img = np.empty((H, W, 3), np.float32); img[:] = BG
    a = ring_alpha(dist, R0 + 2.5, 3.0)[..., None]
    img = img * (1 - a) + np.array([240, 240, 240], np.float32) * a
    for k in range(nlocked):
        Rc = R0 - k * TH
        col = np.array(COLORS[k // 2], np.float32)
        if k == NR - 1:
            a = np.clip(Rc - 1.0 + 0.5 - dist, 0, 1)[..., None]
        else:
            a = ring_alpha(dist, Rc - TH / 2, TH - 2.6)[..., None]     # 2.6 px dark seam between neighbours
        img = img * (1 - a) + col * a
    return img


@nb.njit(cache=True)
def paint_squares(out, x, y, ang, size, col, alpha, n):
    for k in range(n):
        if alpha[k] <= 0: continue
        h = size[k] / 2; c, s = math.cos(ang[k]), math.sin(ang[k]); R = int(h * 1.5) + 2
        xi, yi = int(round(x[k])), int(round(y[k]))
        for dy in range(-R, R + 1):
            py = yi + dy
            if py < 0 or py >= H: continue
            for dx in range(-R, R + 1):
                px = xi + dx
                if px < 0 or px >= W: continue
                lx = (px - x[k]) * c + (py - y[k]) * s; ly = -(px - x[k]) * s + (py - y[k]) * c
                a = min(h + 0.5 - abs(lx), h + 0.5 - abs(ly))
                if a <= 0: continue
                if a > 1: a = 1.0
                a *= alpha[k]
                for ch in range(3):
                    out[py, px, ch] = out[py, px, ch] * (1 - a) + col[k, ch] * a


def confetti():
    """Squares laid along every band, thrown outward at the burst."""
    rng = np.random.default_rng(5)
    xs, ys, vx, vy, cols, sizes = [], [], [], [], [], []
    for k in range(NR):
        Rc = R0 - k * TH; r = Rc - TH / 2 if k < NR - 1 else Rc / 3
        n = max(6, int(2 * math.pi * r / 30))
        for j in range(n):
            a = 2 * math.pi * j / n + rng.uniform(-0.05, 0.05)
            sp = rng.uniform(170, 800) * (0.6 + 0.6 * r / R0)
            da = rng.normal(0, 0.35)
            xs.append(CX + r * math.cos(a)); ys.append(CY + r * math.sin(a))
            vx.append(sp * math.cos(a + da)); vy.append(sp * math.sin(a + da))
            cols.append(COLORS[k // 2]); sizes.append(rng.uniform(17, 25))
    n = len(xs)
    return dict(x=np.array(xs), y=np.array(ys), vx=np.array(vx), vy=np.array(vy), col=np.array(cols, np.float32), size=np.array(sizes),
                ang=rng.uniform(0, 2 * math.pi, n), spin=rng.normal(0, 5.0, n), n=n)


def tone(f, dur, sr, decay, bright=0.3):
    t = np.arange(int(dur * sr)) / sr
    w = np.sin(2 * math.pi * f * t) * np.exp(-t / decay) + bright * np.sin(2 * math.pi * 4 * f * t) * np.exp(-t / (decay * 0.3))
    w[:48] *= np.linspace(0, 1, 48)
    return w


def soundtrack(hits, locks, t_burst, dur, sr=48000):
    a = np.zeros(int((dur + 2) * sr))
    def add(t, w, g):
        i = int(t * sr); a[i:i + len(w)] += g * w[:len(a) - i]
    for t, k, i, nb_ in hits:
        step = (k // 2) + int(i * 10 / nb_)                     # each colour starts a step higher and climbs two octaves
        semis = SCALE[step % 5] + 12 * (step // 5)
        add(t, tone(196.0 * 2 ** (semis / 12), 0.5, sr, 0.11), 0.34)
    for k, t in enumerate(locks):
        f = 98.0 * 2 ** (SCALE[(k // 2) % 5] / 12)
        add(t, tone(f, 1.6, sr, 0.45, 0.15), 0.5); add(t, tone(f * 2, 1.2, sr, 0.3, 0.1), 0.25)
    rng = np.random.default_rng(2)
    for s in (0, 4, 7, 12, 16, 19, 24):                         # the burst: a wide major chord and a puff of noise
        add(t_burst, tone(130.81 * 2 ** (s / 12), 2.6, sr, 0.9, 0.2), 0.28)
    nz = rng.normal(0, 1, int(0.9 * sr)) * np.exp(-np.arange(int(0.9 * sr)) / (0.16 * sr))
    add(t_burst, nz, 0.22)
    for j in range(40):                                         # falling sparkle while the pieces fly
        add(t_burst + 0.05 + j * 0.055, tone(2093.0 * 2 ** (-SCALE[j % 5] / 12 - (j // 10) * 0.25), 0.3, sr, 0.05, 0.0), 0.10 * (1 - j / 45))
    a = np.tanh(a[:int(dur * sr)] * 1.2)
    a[-int(0.25 * sr):] *= np.linspace(1, 0, int(0.25 * sr))
    return (a / np.abs(a).max() * 0.89).astype(np.float32), sr


def run(still=None):
    segs, hits, locks = plan()
    t_burst = locks[-1] + HOLD
    dur = 60.0
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dist = np.hypot(xx - CX, yy - CY)
    out_dir = f"{ROOT}/out/rec"; os.makedirs(out_dir, exist_ok=True)
    pipe = None
    if still is None:
        pipe = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                                 "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", f"{out_dir}/rings_v.mp4"], stdin=subprocess.PIPE)
    conf = confetti(); bg = None; bg_n = -1; si = 0
    empty = np.empty((H, W, 3), np.float32); empty[:] = BG
    for fi in range(int(round(dur * FPS))):
        t = fi / FPS
        if still is not None and t < still:
            continue
        nlocked = sum(1 for x in locks if x <= t)
        if t < t_burst:
            if nlocked != bg_n:
                bg = background(dist, nlocked); bg_n = nlocked
            frame = bg.copy()
            while si < len(segs) - 1 and segs[si]["t1"] <= t:
                si += 1
            s = segs[si]
            if s["t0"] <= t < s["t1"] or (t < T0 and si == 0):
                tt = max(t - s["t0"], 0.0)
                p = s["p"] + s["u"] * s["v"] * tt
                px, py = CX + p[0], CY + p[1]
                R = int(s["r"] + s["s"] / 2 + 3)
                x0, x1, y0, y1 = max(int(px) - R, 0), min(int(px) + R + 1, W), max(int(py) - R, 0), min(int(py) + R + 1, H)
                d = np.hypot(xx[y0:y1, x0:x1] - px, yy[y0:y1, x0:x1] - py)
                a = (ring_alpha(d, s["r"], s["s"]) if s["k"] < NR - 1 else np.clip(s["r"] + 0.5 - d, 0, 1))[..., None]
                frame[y0:y1, x0:x1] = frame[y0:y1, x0:x1] * (1 - a) + np.array(COLORS[s["k"] // 2], np.float32) * a
        else:
            tb = t - t_burst
            frame = empty.copy()
            flash = max(0.0, 1 - tb / 0.12)
            if flash > 0:
                frame += flash * 60
            g = 520.0
            x = conf["x"] + conf["vx"] * tb * (1 / (1 + 0.55 * tb)); y = conf["y"] + conf["vy"] * tb * (1 / (1 + 0.55 * tb)) + 0.5 * g * tb * tb
            alpha = np.full(conf["n"], min(1.0, max(0.0, (dur - 0.15 - t) / 0.7)))
            paint_squares(frame, x, y, conf["ang"] + conf["spin"] * tb, conf["size"], conf["col"], alpha, conf["n"])
        img = np.clip(frame, 0, 255).astype(np.uint8)
        if still is not None:
            from PIL import Image
            Image.fromarray(img).save(f"{out_dir}/rings_{still:.1f}.jpg", quality=92); print("still", t, "locked", nlocked); return
        pipe.stdin.write(img.tobytes())
    pipe.stdin.close(); pipe.wait()
    audio, sr = soundtrack(hits, locks, t_burst, dur)
    with wave.open(f"{out_dir}/rings.wav", "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(sr); f.writeframes((audio * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{out_dir}/rings_v.mp4", "-i", f"{out_dir}/rings.wav", "-c:v", "copy",
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", f"{out_dir}/rings.mp4"], check=True)
    os.remove(f"{out_dir}/rings_v.mp4")
    json.dump(dict(id="rings", duration_s=dur, fps=FPS, rings=NR, bounces=len(hits), burst_at_s=round(t_burst, 2), reference=["ZEc5MbpiOrs"],
                   renderer="render/recreate/rings.py"), open(f"{out_dir}/rings.json", "w"), indent=1)
    print("wrote rings.mp4", "bounces", len(hits), "burst at", round(t_burst, 2))


if __name__ == "__main__":
    run(float(sys.argv[sys.argv.index("--still") + 1]) if "--still" in sys.argv else None)
