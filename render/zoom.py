"""Parametric fractal zoom renderer for 9:16 Shorts.

Every knob that can differ between two videos lives in the spec dict, and the
full spec plus derived numbers (depth, speed, target) is written next to the
mp4 as <id>.json so the tracking repo knows exactly what each video was.

Usage: python3 render/zoom.py videos/<id>/spec.json [--preview]
"""
import sys, json, math, cmath, os, subprocess, colorsys, wave, time
import numpy as np
import numba as nb
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import loop as seamloop   # render/loop.py: loop hygiene, seam ease/pulse/accent

# HQ=1 (default): 1080x1920 output from 1620x2880 keyframes. HQ=0: the old 720x1280 from 1080x1920.
HQ = os.environ.get("HQ", "1") == "1"
KW, KH = (1620, 2880) if HQ else (1080, 1920)   # keyframe size
OW, OH = (1080, 1920) if HQ else (720, 1280)    # output size
FPS = 30

KINDS = {"mandelbrot": 0, "julia": 1, "burning_ship": 2, "multibrot3": 3, "newton": 4}
# opening shot per set: (center, width of the 9:16 frame in the complex plane)
OPEN = {"mandelbrot": (-0.75 + 0j, 3.0), "julia": (0j, 3.3),
        "burning_ship": (-0.45 - 0.55j, 4.0), "multibrot3": (0j, 2.9), "newton": (0j, 3.0)}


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
            if kind == 4:
                # Newton's method on z^3 - 1: colour by which root the point falls to and how fast
                zx, zy = x, y
                n = 0
                f2 = 1.0
                while n < maxiter:
                    ax2 = zx * zx - zy * zy
                    ay2 = 2 * zx * zy
                    fx = ax2 * zx - ay2 * zy - 1.0
                    fy = ax2 * zy + ay2 * zx
                    f2 = fx * fx + fy * fy
                    if f2 < 1e-12:
                        break
                    den = 3.0 * (ax2 * ax2 + ay2 * ay2)
                    if den == 0.0:
                        zx += 1e-9
                        continue
                    zx -= (fx * ax2 + fy * ay2) / den
                    zy -= (fy * ax2 - fx * ay2) / den
                    n += 1
                frac = math.log2(max(math.log(max(f2, 1e-300)) / math.log(1e-12), 1.0))
                ang = math.atan2(zy, zx)
                root = 0.0 if abs(ang) < 1.0 else (1.0 if ang > 0 else 2.0)
                out[j, i] = (n - frac) + 1000.0 * root
                continue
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


def misiurewicz(seed, kmax=40, pmax=2, radius=0.03, d=2):
    """Find a Misiurewicz point near `seed`: a c whose critical orbit lands, after k steps, exactly on a
    repelling cycle of period p. Around such a point the Mandelbrot set is asymptotically self-similar
    under multiplication by the cycle's multiplier lam (Tan Lei 1990), which is what makes an exact loop
    possible. Returns (c, lam, k, p) preferring gentle spirals."""
    found = []
    for p in range(1, pmax + 1):
        for k in range(2, kmax + 1):
            c = seed
            ok = False
            for _ in range(60):
                z, dz, zk, dzk = 0j, 0j, None, None
                for n in range(k + p):
                    if n == k:
                        zk, dzk = z, dz
                    dz = d * z ** (d - 1) * dz + 1
                    z = z ** d + c
                    if abs(z) > 1e6:
                        break
                if abs(z) > 1e6 or zk is None or dz == dzk:
                    break
                step_ = (z - zk) / (dz - dzk)
                c -= step_
                if abs(step_) < 1e-16:
                    ok = True
                    break
            if not ok or abs(c - seed) > radius:
                continue
            orb = [0j]
            for n in range(k + p):
                orb.append(orb[-1] ** d + c)
            if min(abs(w) for w in orb[1:]) < 1e-7 or abs(orb[k - 1] - orb[k - 1 + p]) < 1e-9:
                continue                      # periodic critical point, or preperiod shorter than k
            lam = 1 + 0j
            for w in orb[k:k + p]:
                lam *= d * w ** (d - 1)
            if abs(lam) > 1.02 and not any(abs(c - f[0]) < 1e-12 for f in found):
                found.append((c, lam, k, p))
    if not found:
        raise SystemExit("no Misiurewicz point near seed")
    return min(found, key=lambda f: (abs(abs(f[1]) - 1.12), abs(f[0] - seed)))


# ---------- colour ----------
PALETTES = {
    "rainbow": None,  # HSV cycle, built below
    "blue_gold": [(0, 7, 100), (32, 107, 203), (237, 255, 255), (255, 170, 0), (0, 2, 0)],
    "ember": [(10, 0, 0), (120, 10, 0), (255, 90, 0), (255, 220, 120), (60, 0, 10)],
    "ice": [(2, 6, 30), (20, 80, 160), (120, 220, 255), (245, 255, 255), (60, 40, 140)],
    "neon": [(10, 0, 30), (255, 0, 160), (40, 240, 255), (250, 255, 120), (90, 0, 200)],
    "forest": [(0, 12, 6), (10, 110, 60), (190, 240, 120), (255, 250, 220), (0, 60, 70)],
    "rasta": [(10, 60, 20), (20, 160, 60), (250, 210, 30), (220, 40, 30), (40, 10, 5)],
    "mono": [(0, 0, 0), (90, 90, 100), (255, 255, 255), (150, 150, 160), (20, 20, 25)],
    # seasonal
    "candy_cane": [(255, 255, 255), (220, 20, 40), (255, 235, 235), (170, 0, 20), (40, 0, 5)],
    "frost": [(5, 15, 40), (140, 190, 240), (250, 252, 255), (170, 220, 255), (30, 60, 120)],
    "holiday": [(0, 40, 15), (20, 140, 60), (255, 210, 60), (200, 20, 30), (10, 5, 5)],
    # psychedelic / jam-band look (generic tie-dye, no logos)
    "tie_dye": [(255, 20, 110), (255, 140, 0), (255, 235, 0), (30, 220, 90), (0, 150, 255), (140, 40, 255)],
    "rose": [(120, 0, 20), (230, 20, 50), (255, 245, 240), (30, 70, 200), (5, 10, 60)],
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


def colorize(nu, lut, density, phase, linear=False, newton=False):
    # linear mode: colour repeats every 1/density iterations, so a zoom that adds a whole number of
    # palette cycles' worth of iterations comes back to exactly the same colours
    v = np.maximum(nu, 0) if linear else np.sqrt(np.maximum(nu, 0))
    if newton:
        root = np.floor(v / 1000.0)
        v = v - 1000.0 * root
        phase = phase + root / 3.0
    idx = ((v * density + phase) % 1.0 * len(lut)).astype(np.int32) % len(lut)
    img = lut[idx]
    img[nu < 0] = 0
    return img


# ---------- audio ----------
# Styles that may not be rendered any more. make_audio raises on them so nothing can slip one into a video.
BANNED_STYLES = {"arp": "arp is banned 2026-11-28, Jayce: sound sucks",
                 # 2026-11-28 night, on n503 (pulse): "really weird audio, enough of these". Riser is the only style
                 # with a track record, so the other untested synth styles go too.
                 "pulse": "pulse is banned 2026-11-28, Jayce: really weird audio, enough of these",
                 "pad": "pad is banned 2026-11-28: riser only (Jayce: enough of these weird audios)",
                 "sfx": "sfx is banned 2026-11-28: riser only (Jayce: enough of these weird audios)"}


def make_audio(path, dur, semitones=0.0, rate=1.0, style="riser", bpm=120, sr=44100, n=None, seamless=False, fade=True, spec=None):
    """Original synth audio, written so it loops exactly with the picture.
    styles: riser (endless rising Shepard tone), pad (slow ambient chord), pulse (kick + bass),
            sfx (whoosh that builds to an impact right at the loop point). arp, pulse, pad, sfx are banned (BANNED_STYLES).
            asmr_sand, asmr_glass, asmr_bubbles, asmr_rain, asmr_velvet: soft ASMR textures from render/asmr.py
            (periodic over exactly n samples and mastered to -16 LUFS by asmr.synth).
    n: exact sample count (pass frames * sr / FPS so the audio ends exactly with the video).
    seamless: for loop videos. The signal runs on past the end and that overshoot is crossfaded into the
            start, so the last sample flows straight into the first with no click and no fade dip.
    Returns the bpm actually used (snapped so a whole number of beats fits the duration)."""
    if style in BANNED_STYLES:
        raise ValueError(BANNED_STYLES[style])
    n = int(dur * sr) if n is None else int(n)
    if style.startswith("asmr_"):
        # render/asmr.py: soft ASMR textures, periodic over exactly n samples and already mastered (-16 LUFS,
        # -2 dBFS sample peak), so no seamless crossfade, no peak normalize and no fade here.
        import asmr
        sig = asmr.synth(style, n, sr, rate, semitones, spec)
        with wave.open(path, "w") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            w.writeframes((np.clip(sig, -1, 1) * 32767).astype(np.int16).tobytes())
        return 0
    xf = int(0.08 * sr) if seamless else 0
    t = np.arange(n + xf) / sr
    base = 55.0 * 2 ** (semitones / 12)
    beats = max(2, round(dur * bpm / 60))
    bpm = beats * 60 / dur
    bt = t * bpm / 60                                   # time in beats
    sig = np.zeros(n + xf)
    if style == "silent":
        pass
    elif style == "riser":
        octs = max(1, round(dur * rate / 3))             # whole octaves climbed, so the end meets the start
        for k in range(7):
            pos = (k + t / dur * octs) % 7
            f = base * 2 ** pos
            ph = 2 * np.pi * np.cumsum(f) / sr
            sig += np.exp(-0.5 * ((pos - 3.5) / 1.3) ** 2) * (np.sin(ph) + 0.25 * np.sin(2 * ph))
        sig += 0.3 * np.sin(2 * np.pi * base * t)
    elif style == "pad":
        for i, st in enumerate([0, 7, 12, 15, 19, 26]):  # minor add9 voicing
            f = base * 2 * 2 ** (st / 12)
            f = round(f * dur) / dur                     # whole cycles per loop
            trem = 0.75 + 0.25 * np.sin(2 * np.pi * (i + 1) * t / dur)
            sig += trem * (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)) / (1 + i * 0.3)
    elif style == "pulse":
        ph = bt % 1
        kick = np.sin(2 * np.pi * 50 * ph / (bpm / 60) * np.exp(-6 * ph) * 4) * np.exp(-9 * ph)
        off = (bt + 0.5) % 1
        bassf = base * 2
        bass = np.sin(2 * np.pi * bassf * t) * np.exp(-5 * off) * 0.7
        hat = np.random.default_rng(1).standard_normal(len(t)) * np.exp(-40 * ((bt * 2) % 1)) * 0.12
        sig = 1.2 * kick + bass + hat
    elif style == "sfx":
        x = t / dur
        noise = np.random.default_rng(2).standard_normal(len(t))
        k = np.cumsum(noise) ; k = k - np.linspace(k[0], k[-1], len(t))       # brown-ish noise
        k /= np.abs(k).max()
        f = base * 2 * 2 ** (3 * x ** 2)
        whoosh = (0.4 * k * x ** 1.5 + 0.6 * np.sin(2 * np.pi * np.cumsum(f) / sr) * x ** 2)
        hit = np.sin(2 * np.pi * 45 * t * np.exp(-3 * t)) * np.exp(-5 * t) * 1.5  # impact at the loop point (t=0)
        sig = whoosh + hit
    if seamless:
        r = np.sin(0.5 * np.pi * np.arange(xf) / xf)    # equal-power: the overshoot fades out as the start fades in
        sig[:xf] = sig[:xf] * r + sig[n:n + xf] * np.sqrt(1 - r * r)
        sig = sig[:n]
    sig /= max(np.abs(sig).max(), 1e-9)
    if fade and not seamless:   # loops skip the fade: a fade to silence at both ends is a click/dip at every wrap
        fn = int(0.01 * sr)
        sig[:fn] *= np.linspace(0, 1, fn); sig[-fn:] *= np.linspace(1, 0, fn)
    pcm = (sig * 0.7 * 32767).astype(np.int16)
    with wave.open(path, "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return round(bpm, 1) if style == "pulse" else 0


# ---------- main ----------
def geometry(spec):
    """Where the zoom goes. Specs that share set/seed/depth/valley share keyframes."""
    kind = spec["set"]
    C0, W0 = OPEN[kind]
    if spec.get("loop") == "exact":
        # Exact loop: sit on a point where the set is self-similar under multiplication by lam, and zoom
        # by exactly lam^m. Frame at t=1 is then the frame at t=0 (up to an error that shrinks with the
        # starting scale), and each lam-step adds exactly p iterations to every pixel's escape count.
        if kind == "julia":
            jc = complex(*spec["julia_c"])
            c0 = (1 - cmath.sqrt(1 - 4 * jc)) / 2
            lam, k, p = 2 * c0, 0, 1
        elif kind == "newton":
            # near z=0 Newton's map for z^3-1 looks like 1/(3z^2), and far out it looks like 2z/3,
            # so the picture around 0 repeats every time you zoom by sqrt(3/2), one iteration deeper
            jc, c0, lam, k, p = 0j, 0j, complex(math.sqrt(1.5), 0), 0, 1
        else:
            jc = 0j
            c0, lam, k, p = misiurewicz(complex(*spec["seed"]), radius=spec.get("search_radius", 0.03), d=3 if kind == "multibrot3" else 2)
        m = max(2, round(spec["depth_doublings"] * math.log(2) / math.log(abs(lam))))
        theta = m * cmath.phase(lam)
        j = round((spec.get("spin_turns", 0) * 2 * math.pi - theta) / (2 * math.pi))
        L = complex(-m * math.log(abs(lam)), -(theta + 2 * math.pi * j))
        D = -L.real / math.log(2)
        cycles = spec.get("color_cycles") or max(1, round(m * p * 0.035))
        return dict(kind=kind, C0=c0, W0=spec.get("start_width", 2e-3), jc=jc, nuc=c0, P=c0, L=L, D=D, period=p,
                    nk=math.ceil(D) + 1, full_iter=bool(spec.get("exact_full_iter")), exact=dict(m=m, p=p, k=k, lam=[lam.real, lam.imag], density=cycles / (m * p),
                                                    maxiter=int(600 + 4 * (k + math.log(1e3 / spec.get("start_width", 2e-3) * 2 ** D) / math.log(abs(lam)) * p))))
    if spec.get("loop") == "plain":
        # straight zoom from the full set to a chosen spot, no loop matching
        center = complex(*spec["center"])
        sc = spec["end_width"] / W0
        P = (center - C0 * sc) / (1 - sc)
        L = cmath.log(sc) + 2j * math.pi * spec.get("spin_turns", 0)
        return dict(kind=kind, C0=C0, W0=W0, jc=0j, nuc=center, P=P, L=L, D=-L.real / math.log(2), period=1,
                    nk=math.ceil(-L.real / math.log(2)) + 1, maxiter=spec.get("maxiter", 2000))
    if kind == "julia":
        jc = complex(*spec["julia_c"])
        nuc = P = (1 - cmath.sqrt(1 - 4 * jc)) / 2          # repelling fixed point: spirals all the way down
        L = cmath.log(2.0 ** -spec["depth_doublings"]) + 2j * math.pi * spec.get("spin_turns", 0)
        period = 1
    else:
        jc = 0j
        if spec.get("pin_target") and kind == "mandelbrot":
            # reproduce an earlier render exactly: pin the mini-set it ended on ([re, im, period] from its meta)
            re_, im_, period = spec["pin_target"]
            nuc = nucleus(complex(re_, im_), int(period), kind)
            s, period = mandel_size(nuc, int(period)), int(period)
        else:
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
    if g.get("exact"):
        m_end = g["exact"]["maxiter"]
    if g.get("maxiter"):
        m_end = g["maxiter"]
    out = []
    for k in (only or range(nk)):
        sk = cmath.exp(L * k / (nk - 1))
        ck = P + (C0 - P) * sk
        u = u0 * sk
        mi = seamloop.keyframe_maxiter(g, k, nk, m_end, int(500 + (m_end - 500) * k / (nk - 1)))
        out.append(escape(ck.real, ck.imag, u.real, u.imag, KW, KH, mi, KINDS[g["kind"]], g["jc"].real, g["jc"].imag))
    return out


def render(spec, g=None, nus=None, preview=False):
    t0 = time.time()
    g = g or geometry(spec)
    kind, dur, L, D, nk, P, C0 = g["kind"], spec["duration_s"], g["L"], g["D"], g["nk"], g["P"], g["C0"]
    u0 = g["W0"] / KW
    lut = build_lut(spec["palette"], spec.get("saturation", 1.0), spec.get("hue_shift", 0.0))
    dens, phase = spec.get("color_density", 0.09), spec.get("color_phase", 0.0)
    ex = g.get("exact")
    if ex:
        dens = ex["density"]
    if nus is None:
        nus = keyframes(g, [0, nk // 2, nk - 1] if preview else None)
    kimgs = [Image.fromarray(colorize(nu, lut, dens, phase, linear=bool(ex), newton=(kind == "newton"))) for nu in nus]
    out_dir = spec.get("out_dir", "out")
    os.makedirs(out_dir, exist_ok=True)
    vid = spec["id"]
    meta = dict(spec, depth_doublings_actual=round(D, 2), zoom_factor=float(f"{2 ** D:.3g}"),
                speed_doublings_per_s=round(D / dur, 2), rotation_turns=round(L.imag / (2 * math.pi), 3),
                target=[g["nuc"].real, g["nuc"].imag], target_period=g["period"], n_keyframes=nk)
    if ex:
        meta["exact_loop"] = ex
    if not preview:
        # the frame that would come right after the last one is keyframe nk-1; a perfect loop means it equals frame 0
        a = np.asarray(kimgs[0].resize((OW, OH), Image.LANCZOS), np.float32)
        b = np.asarray(kimgs[-1].resize((OW, OH), Image.LANCZOS), np.float32)
        meta["loop_wrap_diff"] = round(float(np.abs(a - b).mean() / 255), 4)
    if preview:
        sheet = Image.new("RGB", (OW // 2 * 3, OH // 2))
        for i, im in enumerate(kimgs):
            sheet.paste(im.resize((OW // 2, OH // 2), Image.LANCZOS), (i * OW // 2, 0))
        sheet.save(f"{out_dir}/{vid}_preview.jpg", quality=85)
        print(vid, "preview", meta["zoom_factor"], meta["target_period"], round(time.time() - t0, 1), "s", flush=True)
        return meta
    nf = seamloop.n_frames(spec)
    wav = f"{out_dir}/{vid}.wav"
    meta["loop_type"] = "exact" if ex else ("mini_match" if kind != "julia" and spec.get("loop") != "plain" else "none")
    if seamloop.hygiene(spec):
        dur = nf / FPS
        meta["audio_bpm"], meta["audio_wrap_jump"], meta["audio_samples"] = seamloop.make_loop_audio(wav, spec, nf, D / dur / 3.5)
        meta.update(duration_s=round(dur, 4), n_frames=nf, audio_sr=seamloop.SR, loop_hygiene=True)
    else:
        # audio is exactly nf frames long (never longer than the picture) and, for loops, wraps with no click
        meta["audio_bpm"] = make_audio(wav, dur, spec.get("pitch_semitones", 0.0), D / dur / 3.5, spec.get("audio_style", "riser"),
                                       spec.get("bpm", 120), n=nf * 44100 // FPS, seamless=meta["loop_type"] != "none")
    meta["audio_style"] = spec.get("audio_style", "riser")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}",
                           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "16" if HQ else "22",
                           "-maxrate", "12M" if HQ else "6M", "-bufsize", "24M" if HQ else "12M",
                           "-pix_fmt", "yuv420p", *seamloop.ffmpeg_audio_args(spec), "-movflags", "+faststart",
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
    seg = seamloop.periodic_seg(np.maximum(0.12, 1 - (black[:-1] + black[1:]) / 2) ** 1.5, spec)
    cum = np.concatenate([[0], np.cumsum(seg)])
    meta["black_frac_mean"] = round(float(black.mean()), 3)
    # optional beat sync: the zoom surges on every beat of a track at `beat_bpm`, and the duration is
    # snapped to a whole number of beats so the loop lands on the beat too
    beats = round(dur * spec["beat_bpm"] / 60) if spec.get("beat_bpm") else 0
    amp = spec.get("beat_strength", 0.8)
    meta["frame_zoom_log10"] = []      # zoom factor of every frame, for on-screen counters
    for f in range(nf):
        u = seamloop.warp_phase(f / nf, spec, nf)
        if beats:
            u = u + amp * math.sin(2 * math.pi * beats * u) / (2 * math.pi * beats)
        tgt = u * cum[-1]
        k = min(int(np.searchsorted(cum, tgt, side="right")) - 1, nk - 2)
        x = k + (tgt - cum[k]) / seg[k]
        meta["frame_zoom_log10"].append(round(-L.real * x / (nk - 1) / math.log(10), 4))
        r = cmath.exp(L * (x - k) / (nk - 1))
        r2 = cmath.exp(L * (x - k - 1) / (nk - 1))
        fr = warp(kimgs[k], r, Image.BICUBIC)
        fr.paste(warp(kimgs[k + 1], r2, Image.BILINEAR), (0, 0), warp(mask_src, r2, Image.BILINEAR))
        fr = seamloop.post_frame(fr.resize((OW, OH), Image.LANCZOS), f, nf, spec)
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
