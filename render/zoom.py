"""Parametric fractal zoom renderer for 9:16 Shorts.

Every knob that can differ between two videos lives in the spec dict, and the
full spec plus derived numbers (depth, speed, target) is written next to the
mp4 as <id>.json so the tracking repo knows exactly what each video was.

Usage: python3 render/zoom.py specs/<id>.json [--preview]
"""
import sys, json, math, cmath, os, subprocess, colorsys, wave, time
import numpy as np
import numba as nb
from PIL import Image

KW, KH = 1080, 1920          # keyframe size
OW, OH = 720, 1280           # output size
FPS = 30

KINDS = {"mandelbrot": 0, "julia": 1, "burning_ship": 2, "multibrot3": 3}
# opening shot per set: (center, width of the 9:16 frame in the complex plane)
OPEN = {"mandelbrot": (-0.75 + 0j, 3.0), "julia": (0j, 3.3),
        "burning_ship": (-0.45 - 0.55j, 4.0), "multibrot3": (0j, 2.9)}


@nb.njit(parallel=True, fastmath=True, cache=True)
def escape(cx0, cy0, ux, uy, W, H, maxiter, kind, jx, jy):
    """Smooth escape count per pixel, -1 for interior. Pixel step is the
    complex number u=(ux,uy); rows step by i*u."""
    out = np.empty((H, W), np.float32)
    for j in nb.prange(H):
        for i in range(W):
            a = i - W * 0.5
            b = j - H * 0.5
            x = cx0 + a * ux - b * uy
            y = cy0 + a * uy + b * ux
            if kind == 1:
                zx, zy, cx, cy = x, y, jx, jy
            else:
                zx, zy, cx, cy = 0.0, 0.0, x, y
            if kind == 0:
                q = (cx - 0.25) ** 2 + cy * cy
                if q * (q + (cx - 0.25)) < 0.25 * cy * cy or (cx + 1.0) ** 2 + cy * cy < 0.0625:
                    out[j, i] = -1.0
                    continue
            n = 0
            px, py = zx, zy
            chk, lam = 8, 0
            esc = False
            while n < maxiter:
                if kind == 2:
                    zx, zy = abs(zx), abs(zy)
                if kind == 3:
                    x2 = zx * zx
                    y2 = zy * zy
                    zx, zy = zx * (x2 - 3 * y2) + cx, zy * (3 * x2 - y2) + cy
                else:
                    zx, zy = zx * zx - zy * zy + cx, 2 * zx * zy + cy
                n += 1
                r2 = zx * zx + zy * zy
                if r2 > 65536.0:
                    esc = True
                    break
                if (zx - px) ** 2 + (zy - py) ** 2 < 1e-26:
                    break
                lam += 1
                if lam == chk:
                    px, py = zx, zy
                    lam = 0
                    chk *= 2
            if esc:
                p = 3.0 if kind == 3 else 2.0
                out[j, i] = n + 1 - math.log(0.5 * math.log(r2)) / math.log(p) + math.log(math.log(256.0)) / math.log(p)
            else:
                out[j, i] = -1.0
    return out


# ---------- target finding (where the zoom ends) ----------
def step(z, c, kind):
    if kind == "burning_ship":
        z = complex(abs(z.real), abs(z.imag))
    return z ** 3 + c if kind == "multibrot3" else z * z + c


def atom_periods(c, kind, N=20000):
    z, best, out = 0j, 1e9, []
    for n in range(1, N + 1):
        z = step(z, c, kind)
        a = abs(z)
        if a > 1e3:
            break
        if a < best:
            best = a
            out.append(n)
    return out


def zp(c, p, kind):
    z = 0j
    for _ in range(p):
        z = step(z, c, kind)
        if abs(z) > 1e6:
            return complex(1e6, 1e6)
    return z


def nucleus(c, p, kind):
    """Newton for z_p(c)=0. Analytic for holomorphic sets, finite differences for the ship."""
    for _ in range(80):
        if kind in ("mandelbrot", "multibrot3"):
            z, dz = 0j, 0j
            d = 3 if kind == "multibrot3" else 2
            for _ in range(p):
                dz = d * z ** (d - 1) * dz + 1
                z = z ** d + c
                if abs(z) > 1e6:
                    return None
            if dz == 0:
                return None
            s = z / dz
            c -= s
            if abs(s) < 1e-17:
                break
        else:
            h = 1e-9 * max(1e-6, abs(zp(c, p, kind)))
            h = max(h, 1e-14)
            f0 = zp(c, p, kind)
            fx = (zp(c + h, p, kind) - f0) / h
            fy = (zp(c + 1j * h, p, kind) - f0) / h
            det = fx.real * fy.imag - fy.real * fx.imag
            if det == 0:
                return None
            dx = (f0.real * fy.imag - fy.real * f0.imag) / det
            dy = (fx.real * f0.imag - f0.real * fx.imag) / det
            c -= complex(dx, dy)
            if abs(complex(dx, dy)) < 1e-16:
                break
    return c if abs(zp(c, p, kind)) < 1e-6 else None


def mandel_size(c, p):
    l, b, z = 1 + 0j, 1 + 0j, 0j
    for _ in range(1, p):
        z = z * z + c
        l = 2 * z * l
        b = b + 1 / l
    return 1 / (b * l * l)


def interior_radius(c, p, kind, guess):
    """Empirical size of a mini-set: mean distance from nucleus to the edge of its interior."""
    def inside(pt):
        z = 0j
        for _ in range(40 * p + 400):
            z = step(z, pt, kind)
            if abs(z) > 4:
                return False
        return True
    rs = []
    for k in range(6):
        d = cmath.exp(1j * (0.4 + k * math.pi / 3))
        lo, hi = 0.0, guess
        while inside(c + hi * d) and hi < 1:
            hi *= 2
        for _ in range(18):
            mid = (lo + hi) / 2
            if inside(c + mid * d):
                lo = mid
            else:
                hi = mid
        rs.append(lo)
    return float(np.median(rs))


def escape_time(c, kind, N=20000):
    z = 0j
    for n in range(N):
        z = step(z, c, kind)
        if abs(z) > 4:
            return n
    return N


def to_boundary(c_out, c_in, kind, T=4000):
    """Slide an outside point toward an inside point until it sits right on the edge
    (escape time around T). Edge points see a long ladder of nearby mini-sets."""
    for _ in range(70):
        mid = (c_out + c_in) / 2
        if escape_time(mid, kind, T) < T:
            c_out = mid
        else:
            c_in = mid
    return c_out


def ladder(c, kind, main_r):
    out = []
    for p in atom_periods(c, kind, 6000):
        if p < 3 or (kind != "mandelbrot" and p > 1200):
            continue
        n = nucleus(c, p, kind)
        if n is None or abs(n - c) > 0.3:
            continue
        if kind == "mandelbrot":
            s = mandel_size(n, p)
        else:
            s = complex(interior_radius(n, p, kind, 1e-13) / main_r, 0)
        if 0 < abs(s) < 0.2:
            out.append((n, s, p, -math.log2(abs(s))))
    return out


def find_target(kind, seed, depth, valley=(-0.7453, 0.1127)):
    """Pick the mini-set near `seed` whose size is closest to 2^-depth. If the ladder of minis
    visible from the seed is not deep enough, hop into the deepest one's own valley and look
    again; each hop adds a layer of scenery. Returns (nucleus, sigma, period)."""
    main_r = interior_radius(0j, 1, kind, 0.3) if kind != "mandelbrot" else 1
    inside = 0j
    c, best = seed, None
    for hop in range(6):
        c = to_boundary(c, inside, kind)
        cands = ladder(c, kind, main_r)
        for cand in cands:
            if best is None or abs(cand[3] - depth) < abs(best[3] - depth):
                best = cand
        if not cands or max(x[3] for x in cands) >= depth:
            break
        deep = max(cands, key=lambda x: x[3])
        if deep[3] > 40:
            break
        inside = deep[0]
        c = deep[0] + deep[1] * complex(*valley) * 1.3
    if best is None:
        raise SystemExit("no target found near seed")
    return best[:3]


# ---------- colour ----------
PALETTES = {
    "rainbow": None,  # HSV cycle, built below
    "blue_gold": [(0, 7, 100), (32, 107, 203), (237, 255, 255), (255, 170, 0), (0, 2, 0)],
    "ember": [(10, 0, 0), (120, 10, 0), (255, 90, 0), (255, 220, 120), (60, 0, 10)],
    "ice": [(2, 6, 30), (20, 80, 160), (120, 220, 255), (245, 255, 255), (60, 40, 140)],
    "neon": [(10, 0, 30), (255, 0, 160), (40, 240, 255), (250, 255, 120), (90, 0, 200)],
    "forest": [(0, 12, 6), (10, 110, 60), (190, 240, 120), (255, 250, 220), (0, 60, 70)],
    "mono": [(0, 0, 0), (90, 90, 100), (255, 255, 255), (150, 150, 160), (20, 20, 25)],
}


def build_lut(name, saturation=1.0, hue_shift=0.0, n=2048):
    t = np.linspace(0, 1, n, endpoint=False)
    if name == "rainbow":
        rgb = np.array([colorsys.hsv_to_rgb(x, 0.85, 0.55 + 0.45 * math.sin(2 * math.pi * x * 3) ** 2) for x in t])
    else:
        pts = np.array(PALETTES[name] + [PALETTES[name][0]], float) / 255
        xs = np.linspace(0, 1, len(pts))
        rgb = np.stack([np.interp(t, xs, pts[:, k]) for k in range(3)], 1)
    out = np.empty_like(rgb)
    for i, (r, g, b) in enumerate(rgb):
        h, s, v = colorsys.rgb_to_hsv(r, g, b)
        out[i] = colorsys.hsv_to_rgb((h + hue_shift) % 1, min(1, s * saturation), v)
    return (out * 255).astype(np.uint8)


def colorize(nu, lut, density, phase):
    idx = ((np.sqrt(np.maximum(nu, 0)) * density + phase) % 1.0 * len(lut)).astype(np.int32) % len(lut)
    img = lut[idx]
    img[nu < 0] = 0
    return img


# ---------- audio ----------
def make_audio(path, dur, semitones=0.0, rate=1.0, sr=44100):
    """Shepard-Risset riser: endlessly rising tone, so the audio loops with the picture.
    semitones shifts the whole thing; rate is octaves climbed per second."""
    t = np.arange(int(dur * sr)) / sr
    base = 55.0 * 2 ** (semitones / 12)
    sig = np.zeros_like(t)
    n_oct = 7
    for k in range(n_oct):
        pos = (k + t * rate / 1.0 * (1 / 3)) % n_oct      # position in octaves
        f = base * 2 ** pos
        amp = np.exp(-0.5 * ((pos - n_oct / 2) / 1.3) ** 2)
        phase = 2 * np.pi * np.cumsum(f) / sr
        sig += amp * (np.sin(phase) + 0.25 * np.sin(2 * phase))
    sig += 0.5 * np.sin(2 * np.pi * base * t) * 0.6          # low drone
    sig /= np.abs(sig).max()
    fade = int(0.04 * sr)
    sig[:fade] *= np.linspace(0, 1, fade)
    sig[-fade:] *= np.linspace(1, 0, fade)
    pcm = (sig * 0.7 * 32767).astype(np.int16)
    with wave.open(path, "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(pcm.tobytes())


# ---------- main ----------
def geometry(spec):
    """Where the zoom goes. Specs that share set/seed/depth/valley share keyframes."""
    kind = spec["set"]
    C0, W0 = OPEN[kind]
    if kind == "julia":
        jc = complex(*spec["julia_c"])
        nuc = P = (1 - cmath.sqrt(1 - 4 * jc)) / 2          # repelling fixed point: spirals all the way down
        L = cmath.log(2.0 ** -spec["depth_doublings"]) + 2j * math.pi * spec.get("spin_turns", 0)
        period = 1
    else:
        jc = 0j
        nuc, s, period = find_target(kind, complex(*spec["seed"]), spec["depth_doublings"],
                                     tuple(spec.get("valley", (-0.7453, 0.1127))))
        s *= spec.get("end_frame_scale", 1.5 if kind == "mandelbrot" else 1.0)  # size estimate runs small
        # the end frame is the opening frame mapped onto the mini (c -> nuc + s*c),
        # so the whole video is one log-spiral zoom around the fixed point P and it loops
        P = nuc / (1 - s)
        L = cmath.log(s) + 2j * math.pi * spec.get("spin_turns", 0)
    D = -L.real / math.log(2)
    return dict(kind=kind, C0=C0, W0=W0, jc=jc, nuc=nuc, P=P, L=L, D=D, period=period, nk=math.ceil(D) + 1)


def keyframes(g, only=None):
    nk, L, P, C0 = g["nk"], g["L"], g["P"], g["C0"]
    u0 = g["W0"] / KW
    m_end = max(4000, 8 * g["period"]) if g["kind"] != "julia" else 1200
    out = []
    for k in (only or range(nk)):
        sk = cmath.exp(L * k / (nk - 1))
        ck = P + (C0 - P) * sk
        u = u0 * sk
        mi = int(500 + (m_end - 500) * k / (nk - 1))
        out.append(escape(ck.real, ck.imag, u.real, u.imag, KW, KH, mi, KINDS[g["kind"]], g["jc"].real, g["jc"].imag))
    return out


def render(spec, g=None, nus=None, preview=False):
    t0 = time.time()
    g = g or geometry(spec)
    kind, dur, L, D, nk, P, C0 = g["kind"], spec["duration_s"], g["L"], g["D"], g["nk"], g["P"], g["C0"]
    u0 = g["W0"] / KW
    lut = build_lut(spec["palette"], spec.get("saturation", 1.0), spec.get("hue_shift", 0.0))
    dens, phase = spec.get("color_density", 0.09), spec.get("color_phase", 0.0)
    if nus is None:
        nus = keyframes(g, [0, nk // 2, nk - 1] if preview else None)
    kimgs = [Image.fromarray(colorize(nu, lut, dens, phase)) for nu in nus]
    out_dir = spec.get("out_dir", "out")
    os.makedirs(out_dir, exist_ok=True)
    vid = spec["id"]
    meta = dict(spec, depth_doublings_actual=round(D, 2), zoom_factor=float(f"{2 ** D:.3g}"),
                speed_doublings_per_s=round(D / dur, 2), rotation_turns=round(L.imag / (2 * math.pi), 3),
                target=[g["nuc"].real, g["nuc"].imag], target_period=g["period"], n_keyframes=nk)
    if preview:
        sheet = Image.new("RGB", (OW // 2 * 3, OH // 2))
        for i, im in enumerate(kimgs):
            sheet.paste(im.resize((OW // 2, OH // 2), Image.LANCZOS), (i * OW // 2, 0))
        sheet.save(f"{out_dir}/{vid}_preview.jpg", quality=85)
        print(vid, "preview", meta["zoom_factor"], meta["target_period"], round(time.time() - t0, 1), "s", flush=True)
        return meta
    nf = int(dur * FPS)
    wav = f"{out_dir}/{vid}.wav"
    make_audio(wav, dur, spec.get("pitch_semitones", 0.0), D / dur / 3.5)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}",
                           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "22",
                           "-maxrate", "6M", "-bufsize", "12M",
                           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart",
                           f"{out_dir}/{vid}.mp4"], stdin=subprocess.PIPE)
    off0 = (C0 - P) / u0
    # feathered mask so the sharper next keyframe covers the center of each frame
    m = np.zeros((KH, KW), np.float32); e = 48
    ramp = np.minimum(np.arange(KW), np.arange(KW)[::-1])[None, :]
    rampy = np.minimum(np.arange(KH), np.arange(KH)[::-1])[:, None]
    mask_src = Image.fromarray((np.clip(np.minimum(ramp, rampy) / e, 0, 1) * 255).astype(np.uint8))

    def warp(img, r, resample):
        o = off0 * (r - 1)
        a, b, d, e2 = r.real, -r.imag, r.imag, r.real
        cx = KW / 2 + o.real - a * KW / 2 - b * KH / 2
        cy = KH / 2 + o.imag - d * KW / 2 - e2 * KH / 2
        return img.transform((KW, KH), Image.AFFINE, (a, b, cx, d, e2, cy), resample=resample)

    # spend less time on stretches where the frame is mostly the black interior
    black = np.array([float((nu < 0).mean()) for nu in nus])
    seg = np.maximum(0.12, 1 - (black[:-1] + black[1:]) / 2) ** 1.5
    cum = np.concatenate([[0], np.cumsum(seg)])
    meta["black_frac_mean"] = round(float(black.mean()), 3)
    for f in range(nf):
        tgt = f / nf * cum[-1]
        k = min(int(np.searchsorted(cum, tgt, side="right")) - 1, nk - 2)
        x = k + (tgt - cum[k]) / seg[k]
        r = cmath.exp(L * (x - k) / (nk - 1))
        r2 = cmath.exp(L * (x - k - 1) / (nk - 1))
        fr = warp(kimgs[k], r, Image.BICUBIC)
        fr.paste(warp(kimgs[k + 1], r2, Image.BILINEAR), (0, 0), warp(mask_src, r2, Image.BILINEAR))
        fr = fr.resize((OW, OH), Image.LANCZOS)
        ff.stdin.write(fr.tobytes())
        if f in (0, nf // 2, nf - 1):
            fr.save(f"{out_dir}/{vid}_f{f:03d}.jpg", quality=85)
    ff.stdin.close(); ff.wait()
    os.remove(wav)
    meta["render_s"] = round(time.time() - t0, 1)
    json.dump(meta, open(f"{out_dir}/{vid}.json", "w"), indent=1)
    print(vid, "done", meta["zoom_factor"], meta["speed_doublings_per_s"], meta["render_s"], "s", flush=True)
    return meta


def render_group(specs):
    """Render several specs that share a zoom path, computing the keyframes once."""
    g = geometry(specs[0])
    nus = keyframes(g)
    return [render(sp, g, nus) for sp in specs]


if __name__ == "__main__":
    if "--preview" in sys.argv:
        render(json.load(open(sys.argv[1])), preview=True)
    else:
        specs = [json.load(open(p)) for p in sys.argv[1:]]
        render_group(specs)
