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

KINDS = {"mandelbrot": 0, "julia": 1, "burning_ship": 2, "multibrot3": 3, "newton": 4,
         "newton4": 5, "newton5": 6, "multibrot4": 7}
# opening shot per set: (center, width of the 9:16 frame in the complex plane)
OPEN = {"mandelbrot": (-0.75 + 0j, 3.0), "julia": (0j, 3.3),
        "burning_ship": (-0.45 - 0.55j, 4.0), "multibrot3": (0j, 2.9), "multibrot4": (0j, 2.8),
        "newton": (0j, 3.0), "newton4": (0j, 3.0), "newton5": (0j, 3.0)}
NEWTON_DEG = {"newton": 3, "newton4": 4, "newton5": 5}
MULTIBROT_DEG = {"mandelbrot": 2, "multibrot3": 3, "multibrot4": 4}


@nb.njit(parallel=True, fastmath=True, cache=True)
def escape(cx0, cy0, ux, uy, W, H, maxiter, kind, jx, jy, stripe_freq=0.0, stripe_amp=0.0, interior_glow=0.0):
    """Smooth escape count per pixel, < 0 for interior. Pixel step is the
    complex number u=(ux,uy); rows step by i*u. Supports stripe-average micro-texture
    and orbit-trap distance encoding on interior points."""
    out = np.empty((H, W), np.float32)
    for j in nb.prange(H):
        for i in range(W):
            a = i - W * 0.5
            b = j - H * 0.5
            x = cx0 + a * ux - b * uy
            y = cy0 + a * uy + b * ux
            if kind == 4 or kind == 5 or kind == 6:
                # Newton's method on z^d - 1 (d = 3, 4, 5): colour by root basin and smooth convergence
                deg = 3 if kind == 4 else (4 if kind == 5 else 5)
                dm1 = deg - 1
                zx, zy = x, y
                n = 0
                f2 = 1.0
                st_prev, st_cur = 0.0, 0.0
                while n < maxiter:
                    r2_n = zx * zx + zy * zy
                    if r2_n < 1e-12:
                        if r2_n == 0.0:
                            zx = 1e-9
                            r2_n = 1e-18
                        ang0 = -(deg - 1.0) * math.atan2(zy, zx)
                        mag0 = (r2_n ** (-0.5 * (deg - 1.0))) / float(deg)
                        zx = mag0 * math.cos(ang0)
                        zy = mag0 * math.sin(ang0)
                        n += 1
                        continue
                    if r2_n > 1e12:
                        ratio = float(deg - 1) / float(deg)
                        # Analytic O(1) fast-forward down to |z| ~ 1e4
                        r_cur = math.sqrt(r2_n)
                        k_skip = int(math.floor(math.log(r_cur / 1e4) / math.log(float(deg) / float(deg - 1))))
                        if k_skip > 1:
                            if n + k_skip >= maxiter:
                                k_skip = maxiter - n
                            sc_k = ratio ** k_skip
                            zx *= sc_k
                            zy *= sc_k
                            n += k_skip
                        else:
                            zx *= ratio
                            zy *= ratio
                            n += 1
                        if stripe_freq > 0.0:
                            st_prev = st_cur
                            st_cur = 0.5 * (1.0 + math.sin(stripe_freq * math.atan2(zy, zx)))
                        continue
                    # Compute z^(deg-1) and z^deg
                    if deg == 3:
                        pz_x = zx * zx - zy * zy
                        pz_y = 2.0 * zx * zy
                    elif deg == 4:
                        x2, y2 = zx * zx, zy * zy
                        pz_x = zx * (x2 - 3.0 * y2)
                        pz_y = zy * (3.0 * x2 - y2)
                    else:
                        x2, y2 = zx * zx, zy * zy
                        x3, y3 = zx * (x2 - 3.0 * y2), zy * (3.0 * x2 - y2)
                        pz_x = x3 * zx - y3 * zy
                        pz_y = x3 * zy + y3 * zx
                    zd_x = pz_x * zx - pz_y * zy
                    zd_y = pz_x * zy + pz_y * zx
                    fx = zd_x - 1.0
                    fy = zd_y
                    f2 = fx * fx + fy * fy
                    if f2 < 1e-12:
                        break
                    den = float(deg * deg) * (pz_x * pz_x + pz_y * pz_y)
                    if den == 0.0:
                        zx += 1e-9
                        continue
                    # step = (z^d - 1) / (d * z^(d-1)) = (fx + i fy)(pz_x - i pz_y) / (d * |pz|^2)
                    inv = float(deg) / den
                    zx -= (fx * pz_x + fy * pz_y) * inv
                    zy -= (fy * pz_x - fx * pz_y) * inv
                    if stripe_freq > 0.0:
                        st_prev = st_cur
                        st_cur = 0.5 * (1.0 + math.sin(stripe_freq * math.atan2(zy, zx)))
                    n += 1
                frac = math.log2(max(math.log(max(f2, 1e-300)) / math.log(1e-12), 1.0))
                frac_clamped = min(max(frac, 0.0), 1.0)
                ang = math.atan2(zy, zx)
                if ang < 0.0:
                    ang += 2.0 * math.pi
                root = math.floor(((ang + math.pi / deg) % (2.0 * math.pi)) / (2.0 * math.pi / deg))
                val = (n - frac)
                if stripe_freq > 0.0 and stripe_amp != 0.0:
                    val += stripe_amp * ((1.0 - frac_clamped) * st_cur + frac_clamped * st_prev)
                out[j, i] = val + 1000.0 * root
                continue
            if kind == 1:
                zx, zy, cx, cy = x, y, jx, jy
            else:
                zx, zy, cx, cy = 0.0, 0.0, x, y
            in_main = False
            if kind == 0:
                q = (cx - 0.25) ** 2 + cy * cy
                if q * (q + (cx - 0.25)) < 0.25 * cy * cy or (cx + 1.0) ** 2 + cy * cy < 0.0625:
                    if interior_glow <= 0.0:
                        out[j, i] = -1.0
                        continue
                    in_main = True
            lim = 28 if in_main else maxiter
            n = 0
            px, py = zx, zy
            chk, lam = 8, 0
            esc = False
            min_trap = 1e9
            s0, s1, s2 = 0.0, 0.0, 0.0
            while n < lim:
                if kind == 2:
                    zx, zy = abs(zx), abs(zy)
                if kind == 3:
                    x2 = zx * zx
                    y2 = zy * zy
                    zx, zy = zx * (x2 - 3.0 * y2) + cx, zy * (3.0 * x2 - y2) + cy
                elif kind == 7:
                    x2 = zx * zx
                    y2 = zy * zy
                    zx, zy = x2 * x2 - 6.0 * x2 * y2 + y2 * y2 + cx, 4.0 * zx * zy * (x2 - y2) + cy
                else:
                    zx, zy = zx * zx - zy * zy + cx, 2.0 * zx * zy + cy
                n += 1
                r2 = zx * zx + zy * zy
                if interior_glow > 0.0 and n > 1:
                    # Orbit trap to origin + cross axes + unit ring for rich interior filaments
                    ring = abs(math.sqrt(r2) - 0.45)
                    cross = min(abs(zx), abs(zy))
                    tr = min(ring, cross * 1.4)
                    if tr < min_trap:
                        min_trap = tr
                if stripe_freq > 0.0:
                    s0, s1 = s1, s2
                    s2 = 0.5 * (1.0 + math.sin(stripe_freq * math.atan2(zy, zx)))
                if r2 > 65536.0:
                    esc = True
                    break
                if (zx - px) ** 2 + (zy - py) ** 2 < 1e-28:
                    break
                lam += 1
                if lam == chk:
                    px, py = zx, zy
                    lam = 0
                    chk *= 2
            if esc:
                p = 3.0 if kind == 3 else (4.0 if kind == 7 else 2.0)
                frac = 1.0 - math.log(0.5 * math.log(r2)) / math.log(p) + math.log(math.log(256.0)) / math.log(p)
                nu_val = n + frac
                if stripe_freq > 0.0 and stripe_amp != 0.0 and n >= 3:
                    w = min(max(frac, 0.0), 1.0)
                    st_avg = 0.5 * ((1.0 - w) * (s0 + s1) + w * (s1 + s2))
                    nu_val += stripe_amp * (st_avg - 0.5)
                out[j, i] = nu_val
            else:
                if interior_glow > 0.0 and min_trap < 1e8:
                    out[j, i] = -1.0 - min(min_trap, 4.0)
                else:
                    out[j, i] = -1.0
    return out


# ---------- target finding (where the zoom ends) ----------
def step(z, c, kind):
    if kind == "burning_ship":
        z = complex(abs(z.real), abs(z.imag))
    if kind == "multibrot3":
        return z ** 3 + c
    if kind == "multibrot4":
        return z ** 4 + c
    return z * z + c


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
        if kind in ("mandelbrot", "multibrot3", "multibrot4"):
            z, dz = 0j, 0j
            d = MULTIBROT_DEG[kind]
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
    # high-contrast jewel / metallic palettes for 3D relief shading
    "gold_obsidian": [(12, 18, 58), (35, 95, 210), (245, 250, 255), (255, 190, 40), (130, 45, 10)],
    "cyber_orchid": [(18, 6, 48), (165, 20, 210), (255, 65, 175), (250, 245, 255), (20, 225, 255)],
    "emerald_gold": [(8, 36, 32), (18, 155, 105), (185, 255, 210), (255, 205, 65), (35, 65, 95)],
    "solar_flare": [(24, 6, 38), (155, 18, 65), (255, 95, 20), (255, 240, 175), (70, 35, 145)],
    "arctic_aurora": [(10, 20, 56), (20, 165, 220), (140, 255, 215), (255, 245, 255), (175, 55, 225)],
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


def colorize(nu, lut, density, phase, linear=False, newton_roots=0, shade="flat",
             light_angle_deg=45.0, relief_strength=1.35, specular=0.28, interior_glow=0.0):
    # linear mode: colour repeats every 1/density iterations, so a zoom that adds a whole number of
    # palette cycles' worth of iterations comes back to exactly the same colours
    ext = nu >= 0
    raw_v = np.maximum(nu, 0.0)
    if newton_roots:
        root = np.floor(raw_v / 1000.0)
        iter_v = raw_v - 1000.0 * root
        v = iter_v if linear else np.sqrt(np.maximum(iter_v, 0.0))
        ph = phase + root / float(newton_roots)
    else:
        iter_v = raw_v
        v = iter_v if linear else np.sqrt(raw_v)
        ph = phase
    idx = ((v * density + ph) % 1.0 * len(lut)).astype(np.int32) % len(lut)
    img = lut[idx].astype(np.float32)

    if shade in ("relief", "relief_stripe"):
        # Continuous height field for normal-map / slope shading.
        # In linear (exact-loop) mode, iter_v * 0.12 has an additive-invariant gradient across loop wraps!
        if linear:
            h = np.where(ext, iter_v * 0.12, -2.0 * np.clip(-(nu + 1.0), 0.0, 4.0))
        else:
            h = np.where(ext, np.log2(iter_v + 2.0) * 1.6, -1.5 * np.clip(-(nu + 1.0), 0.0, 4.0))
        gy, gx = np.gradient(h)
        # Soft-clamp extreme singular spikes right on the 1-pixel boundary
        scale = 1.0 / np.sqrt(1.0 + 0.25 * (gx * gx + gy * gy))
        gx = gx * scale * relief_strength
        gy = gy * scale * relief_strength
        inv_n = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
        nx, ny, nz = -gx * inv_n, -gy * inv_n, inv_n
        az = math.radians(light_angle_deg)
        el = math.radians(38.0)
        lx, ly, lz = math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)
        hx, hy, hz = lx, ly, lz + 1.0
        hn = math.sqrt(hx * hx + hy * hy + hz * hz)
        hx, hy, hz = hx / hn, hy / hn, hz / hn
        ndotl = np.maximum(0.0, nx * lx + ny * ly + nz * lz)
        ndoth = np.maximum(0.0, nx * hx + ny * hy + nz * hz)
        diff = 0.42 + 0.76 * ndotl
        spec_hl = specular * (ndoth ** 20)
        img = img * diff[..., None] + 255.0 * spec_hl[..., None]

    if interior_glow > 0.0:
        # Deep velvet obsidian/jewel interior (high contrast against bright 3D boundary ridges, never flat grey)
        trap = np.clip(-(nu + 1.0), 0.0, 4.0)
        glow_idx = ((trap * 0.35 + phase + 0.15) % 1.0 * len(lut)).astype(np.int32) % len(lut)
        glow_col = lut[glow_idx].astype(np.float32)
        rim = np.exp(-3.2 * trap)
        interior_rgb = glow_col * (0.04 + 0.16 * rim)[..., None] * float(interior_glow) + np.array([6.0, 8.0, 18.0], dtype=np.float32)
        img = np.where(ext[..., None], img, np.clip(interior_rgb, 6.0, 90.0))
    else:
        img[~ext] = 0.0

    return np.clip(img, 0, 255).astype(np.uint8)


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
    if spec.get("open_offset"):
        C0 = C0 + complex(*spec["open_offset"])
    if spec.get("open_scale"):
        W0 = W0 * float(spec["open_scale"])
    rot0 = cmath.exp(1j * math.radians(float(spec.get("open_angle_deg", 0.0))))
    if spec.get("loop") == "exact":
        # Exact loop: sit on a point where the set is self-similar under multiplication by lam, and zoom
        # by exactly lam^m. Frame at t=1 is then the frame at t=0 (up to an error that shrinks with the
        # starting scale), and each lam-step adds exactly p iterations to every pixel's escape count.
        if kind == "julia":
            jc = complex(*spec["julia_c"])
            sign = -1 if spec.get("julia_fixed_branch", "-") == "-" else 1
            c0 = (1 + sign * cmath.sqrt(1 - 4 * jc)) / 2
            lam, k, p = 2 * c0, 0, 1
        elif kind in NEWTON_DEG:
            # near z=0 Newton's map for z^d-1 scales by (d/(d-1))^(1/(d-1)) per extra outer iteration
            deg = NEWTON_DEG[kind]
            lam_real = (deg / (deg - 1.0)) ** (1.0 / (deg - 1.0))
            jc, c0, lam, k, p = 0j, 0j, complex(lam_real, 0), 0, 1
        else:
            jc = 0j
            deg = MULTIBROT_DEG.get(kind, 2)
            raw_seed = complex(*spec["seed"])
            # Make sure outer point actually escapes (|c| = 2.0 along seed ray) before bisecting to boundary
            ray_out = 2.0 * raw_seed / max(abs(raw_seed), 1e-9) if abs(raw_seed) > 1e-9 else (2.0 + 0j)
            m_seed = to_boundary(ray_out, 0j, kind, T=300) if spec.get("snap_boundary", True) else raw_seed
            c0, lam, k, p = misiurewicz(m_seed, radius=spec.get("search_radius", 0.25), d=deg)
        m = max(2, round(spec["depth_doublings"] * math.log(2) / math.log(abs(lam))))
        theta = m * cmath.phase(lam)
        j = round((spec.get("spin_turns", 0) * 2 * math.pi - theta) / (2 * math.pi))
        L = complex(-m * math.log(abs(lam)), -(theta + 2 * math.pi * j))
        D = -L.real / math.log(2)
        cycles = spec.get("color_cycles") or max(1, round(m * p * 0.035))
        sw = spec.get("start_width", 2e-3)
        return dict(kind=kind, C0=c0, W0=sw, rot0=rot0, jc=jc, nuc=c0, P=c0, L=L, D=D, period=p,
                    nk=math.ceil(D) + 1, full_iter=bool(spec.get("exact_full_iter")),
                    exact=dict(m=m, p=p, k=k, lam=[lam.real, lam.imag], density=cycles / (m * p),
                               maxiter=int(600 + 4 * (k + math.log(1e3 / sw * 2 ** D) / math.log(abs(lam)) * p))))
    if spec.get("loop") == "plain":
        # straight zoom from the full set to a chosen spot, no loop matching
        center = complex(*spec["center"])
        sc = spec["end_width"] / W0
        P = (center - C0 * sc) / (1 - sc)
        L = cmath.log(sc) + 2j * math.pi * spec.get("spin_turns", 0)
        return dict(kind=kind, C0=C0, W0=W0, rot0=rot0, jc=0j, nuc=center, P=P, L=L, D=-L.real / math.log(2), period=1,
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
    return dict(kind=kind, C0=C0, W0=W0, rot0=rot0, jc=jc, nuc=nuc, P=P, L=L, D=D, period=period, nk=math.ceil(D) + 1)


def keyframes(g, only=None, spec=None):
    nk, L, P, C0 = g["nk"], g["L"], g["P"], g["C0"]
    u0 = (g["W0"] / KW) * g.get("rot0", 1.0)
    m_end = min(9000, max(4000, 6 * g["period"])) if g["kind"] != "julia" else 1200
    if g.get("exact"):
        m_end = g["exact"]["maxiter"]
    if g.get("maxiter"):
        m_end = g["maxiter"]
    sp = spec or {}
    shade = sp.get("shade", "flat")
    stripe_freq = float(sp.get("stripe_freq", 3.0 if shade == "relief_stripe" else 0.0))
    stripe_amp = float(sp.get("stripe_amp", 0.85 if stripe_freq > 0 else 0.0))
    iglow = float(sp.get("interior_glow", 0.0))
    out = []
    for k in (only or range(nk)):
        sk = cmath.exp(L * k / (nk - 1))
        ck = P + (C0 - P) * sk
        u = u0 * sk
        mi = seamloop.keyframe_maxiter(g, k, nk, m_end, int(500 + (m_end - 500) * k / (nk - 1)))
        out.append(escape(ck.real, ck.imag, u.real, u.imag, KW, KH, mi, KINDS[g["kind"]],
                          g["jc"].real, g["jc"].imag, stripe_freq, stripe_amp, iglow))
    return out


def _best_seam_phase_delta(nu0, nu_end, lut, dens, phase0, linear, n_roots, color_kw):
    """Find delta in [0, 1) so colorize(nu_end, phase0 + delta) best matches colorize(nu0, phase0)."""
    step_y, step_x = max(1, nu0.shape[0] // 160), max(1, nu0.shape[1] // 90)
    s0 = nu0[::step_y, ::step_x]
    s1 = nu_end[::step_y, ::step_x]
    ref = colorize(s0, lut, dens, phase0, linear=linear, newton_roots=n_roots, **color_kw).astype(np.float32)
    best_d, best_err = 0.0, 1e9
    for d in np.linspace(0.0, 1.0, 64, endpoint=False):
        cand = colorize(s1, lut, dens, phase0 + float(d), linear=linear, newton_roots=n_roots, **color_kw).astype(np.float32)
        err = float(np.abs(ref - cand).mean())
        if err < best_err:
            best_err, best_d = err, float(d)
    return best_d


def render(spec, g=None, nus=None, preview=False):
    t0 = time.time()
    g = g or geometry(spec)
    kind, dur, L, D, nk, P, C0 = g["kind"], spec["duration_s"], g["L"], g["D"], g["nk"], g["P"], g["C0"]
    u0 = (g["W0"] / KW) * g.get("rot0", 1.0)
    lut = build_lut(spec["palette"], spec.get("saturation", 1.0), spec.get("hue_shift", 0.0))
    dens, phase = spec.get("color_density", 0.09), spec.get("color_phase", 0.0)
    ex = g.get("exact")
    if ex:
        dens = ex["density"]
    if nus is None:
        nus = keyframes(g, [0, nk // 2, nk - 1] if preview else None, spec=spec)
    n_roots = NEWTON_DEG.get(kind, 0)
    color_kw = dict(
        shade=spec.get("shade", "flat"),
        light_angle_deg=float(spec.get("light_angle_deg", 45.0)),
        relief_strength=float(spec.get("relief_strength", 1.35)),
        specular=float(spec.get("specular", 0.28)),
        interior_glow=float(spec.get("interior_glow", 0.0)),
    )
    phase_delta = 0.0
    if spec.get("color_phase_lock") and not ex and len(nus) >= 2:
        d_opt = _best_seam_phase_delta(nus[0], nus[-1], lut, dens, phase, bool(ex), n_roots, color_kw)
        extra_cycles = int(spec.get("phase_cycles", 1))
        phase_delta = d_opt + extra_cycles
    n_k = len(nus)
    kimgs = [
        Image.fromarray(colorize(
            nu, lut, dens,
            phase + phase_delta * (idx_k / max(1, n_k - 1)),
            linear=bool(ex), newton_roots=n_roots, **color_kw
        ))
        for idx_k, nu in enumerate(nus)
    ]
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
    nus = keyframes(g, spec=specs[0])
    return [render(sp, g, nus) for sp in specs]


if __name__ == "__main__":
    if "--preview" in sys.argv:
        render(json.load(open(sys.argv[1])), preview=True)
    else:
        specs = [json.load(open(p)) for p in sys.argv[1:]]
        render_group(specs)
