"""First-person distance-estimator raymarcher for 9:16 Shorts (the fp* videos).

Scenes (spec "scene"):
  menger         Menger sponge cubes floating in grey fog, a plank walkway through them
  mandelbulb     power-8 Mandelbulb, seen from inside its folds (a cave)
  mandel_voxels  the Mandelbrot set as an island of block columns, height from escape count, lake inside

One key light with soft shadows, a flashlight on the camera, distance fog, a camera path through
keyframes with a little head-bob, a minimal HUD and caption, synthesized ambience. Same contract as
render/zoom.py: a spec in, out/<id>.mp4 (1080x1920, 30 fps, H.264 + AAC) and out/<id>.json out.

Backend: taichi on Metal (the Apple GPU). `--arch cpu` runs the same kernels on CPU threads.

Usage:
  python render/march.py specs/fp01.json                 full render
  python render/march.py specs/fp01.json --preview       3-frame preview sheet (first, middle, last)
  python render/march.py specs/fp01.json --frames 0,200  single stills, to tune a spot
  python render/march.py specs/fp01.json --seconds 2     short test clip of the first 2 s
  python render/march.py --contact out/fp01.mp4          6-frame contact sheet of a finished file
"""
import sys, os, json, math, time, wave, subprocess, argparse
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # post.py (caption, fonts), loop.py (hygiene)
OW, OH, FPS = 1080, 1920, 30
SAFE_RIGHT = int(OW * 0.86)        # Shorts UI sits in the right 14% ...
SAFE_BOTTOM = int(OH * 0.78)       # ... and the bottom 22%

ti = None
vec3 = None


def init_backend(arch="metal", threads=6):
    global ti, vec3
    import taichi
    ti = taichi
    if arch == "metal":
        ti.init(arch=ti.metal, offline_cache=True, log_level=ti.WARN)
    else:
        ti.init(arch=ti.cpu, cpu_max_num_threads=threads, offline_cache=True, log_level=ti.WARN)
    vec3 = ti.math.vec3
    build_kernels()


# ---------------------------------------------------------------- kernels
K = {}


def build_kernels():
    tm = ti.math

    @ti.func
    def sd_box(p, b):
        q = abs(p) - b
        return tm.length(tm.max(q, 0.0)) + ti.min(ti.max(q.x, ti.max(q.y, q.z)), 0.0)

    @ti.func
    def menger(p, half, levels):
        q = p / half
        d = sd_box(q, vec3(1.0))
        s = 1.0
        for _ in range(levels):
            qs = q * s
            a = qs - 2.0 * tm.floor(qs * 0.5) - 1.0
            s *= 3.0
            r = abs(1.0 - 3.0 * abs(a))
            da = ti.max(r.x, r.y)
            db = ti.max(r.y, r.z)
            dc = ti.max(r.z, r.x)
            c = (ti.min(da, ti.min(db, dc)) - 1.0) / s
            d = ti.max(d, c)
        return d * half

    @ti.func
    def bulb(p, power):
        w = p
        m = w.dot(w)
        dz = 1.0
        trap = 1e9
        for _ in range(8):
            if m <= 256.0:
                r = ti.sqrt(m)
                dz = power * ti.pow(r, power - 1.0) * dz + 1.0
                b = power * tm.acos(tm.clamp(w.y / r, -1.0, 1.0))
                a = power * tm.atan2(w.x, w.z)
                w = p + ti.pow(r, power) * vec3(ti.sin(b) * ti.sin(a), ti.cos(b), ti.sin(b) * ti.cos(a))
                m = w.dot(w)
                trap = ti.min(trap, m)
        return 0.25 * ti.log(m) * ti.sqrt(m) / dz, trap

    # scene parameters, set per render from the spec
    P = ti.field(ti.f32, shape=32)
    HF = ti.field(ti.f32, shape=(1024, 1024))     # heightfield for mandel_voxels
    K["P"], K["HF"] = P, HF

    @ti.func
    def columns(p):
        """Distance to the block island in HF: one column per cell, never steps more than a cell at a time."""
        cs = P[0]
        n = ti.cast(P[1], ti.i32)
        half = 0.5 * n * cs
        hmax, base = P[3], P[4]
        d, mat = 1e9, 0
        dtop = p.y - hmax - 0.01
        if dtop > cs * 1.5 or abs(p.x) > half + cs or abs(p.z) > half + cs:
            d = sd_box(p - vec3(0.0, 0.5 * (hmax + base), 0.0), vec3(half, 0.5 * (hmax - base) + 0.01, half))
            mat = 3
        else:
            ix = ti.cast(tm.floor((p.x + half) / cs), ti.i32)
            iz = ti.cast(tm.floor((p.z + half) / cs), ti.i32)
            d = cs * 1.0
            for ox, oz in ti.static(ti.ndrange((-1, 2), (-1, 2))):
                jx = ix + ox
                jz = iz + oz
                if 0 <= jx < n and 0 <= jz < n:
                    h = HF[jx, jz]
                    cx = (jx + 0.5) * cs - half
                    cz = (jz + 0.5) * cs - half
                    dc = sd_box(p - vec3(cx, 0.5 * (h + base), cz), vec3(cs * 0.5, 0.5 * (h - base), cs * 0.5))
                    if dc < d:
                        d = dc
                        mat = 3
        return d, mat

    @ti.func
    def scene(p, sid: ti.template()):
        """Returns (distance, material). material 0 stone, 1 plank/wood, 2 water, 3 grass/top."""
        d, mat = 1e9, 0
        if ti.static(sid == 0):
            # cube A at (P0,P1,P2) half P3, big cube B at (P4,P5,P6) half P7, plank half-width P8, top y P9, z from P10 to P11
            da = menger(p - vec3(P[0], P[1], P[2]), P[3], 5)
            q = p - vec3(P[4], P[5], P[6])            # big cube B, turned P12 radians about y
            cb, sb = ti.cos(P[12]), ti.sin(P[12])
            q = vec3(cb * q.x - sb * q.z, q.y, sb * q.x + cb * q.z)
            db = menger(q, P[7], 5)
            zc = 0.5 * (P[10] + P[11])
            dp = sd_box(p - vec3(0.0, P[9] - 0.06, zc), vec3(P[8], 0.06, 0.5 * (P[11] - P[10])))
            d = ti.min(da, db)
            if dp < d:
                d, mat = dp, 1
        elif ti.static(sid == 1):
            sc = P[0]
            db, trap = bulb(p / sc, 8.0)
            d = db * sc
            mat = ti.select(trap > 0.35, 0, 3)
        else:
            # voxel columns: cell size P0, grid N P1, water level P2, top P3, bottom P4; P5 = 1 drops the water
            # surface (camera underwater); mini copy of the island at (P6,P7,P8), scale P9
            d, mat = columns(p)
            mc = vec3(P[6], P[7], P[8])
            if P[9] > 0.0:
                dm, mm = columns((p - mc) / P[9])
                dm *= P[9]
                if dm < d:
                    d, mat = dm, mm
            if P[5] < 0.5:
                dw = p.y - P[2]
                if dw < d:
                    d, mat = dw, 2
        return d, mat

    @ti.func
    def normal(p, eps, sid: ti.template()):
        k1 = vec3(1, -1, -1)
        k2 = vec3(-1, -1, 1)
        k3 = vec3(-1, 1, -1)
        k4 = vec3(1, 1, 1)
        n = (k1 * scene(p + k1 * eps, sid)[0] + k2 * scene(p + k2 * eps, sid)[0] +
             k3 * scene(p + k3 * eps, sid)[0] + k4 * scene(p + k4 * eps, sid)[0])
        return n.normalized()

    @ti.func
    def soft_shadow(ro, rd, k, tmax, sid: ti.template()):
        res = 1.0
        t = 0.02
        ph = 1e10
        for _ in range(64):
            if t < tmax and res > 0.003:
                h = scene(ro + rd * t, sid)[0]
                y = h * h / (2.0 * ph)
                dd = ti.sqrt(ti.max(h * h - y * y, 0.0))
                real = 1
                if ti.static(sid == 2):
                    # the block island caps its distance at one cell; a capped value is not a real near miss
                    cap = P[0]
                    if P[9] > 0.0:
                        cap = P[0] * P[9]            # the mini copy caps at its own (smaller) cell size
                    if h >= cap * 0.999:
                        real = 0
                if real == 1:
                    res = ti.min(res, k * dd / ti.max(0.0, t - y))
                ph = h
                t += tm.clamp(h, 0.01, 0.6)
        return tm.clamp(res, 0.0, 1.0)

    @ti.func
    def ao(p, n, sid: ti.template()):
        occ = 0.0
        sca = 1.0
        for i in range(5):
            h = 0.02 + 0.12 * i
            d = scene(p + n * h, sid)[0]
            occ += (h - d) * sca
            sca *= 0.85
        return tm.clamp(1.0 - 2.2 * occ, 0.0, 1.0)

    @ti.func
    def hash3(p):
        q = tm.fract(p * 0.3183099 + vec3(0.71, 0.113, 0.419)) * 17.0
        return tm.fract(q.x * q.y * q.z * (q.x + q.y + q.z))

    def make_render(sid):
        @ti.kernel
        def render(img: ti.types.ndarray(dtype=ti.f32, ndim=3), W: ti.i32, H: ti.i32,
                   ro: vec3, fw: vec3, rt: vec3, up: vec3, tanf: ti.f32,
                   ldir: vec3, lcol: vec3, fog: vec3, fogd: ti.f32, flash: ti.f32, flash_col: vec3,
                   amb: ti.f32, tmax: ti.f32, shadow_k: ti.f32, fogmax: ti.f32, skyvis: ti.i32):
            for j, i in ti.ndrange(H, W):
                u = (2.0 * (i + 0.5) / W - 1.0) * tanf * W / H
                v = (1.0 - 2.0 * (j + 0.5) / H) * tanf
                rd = (fw + rt * u + up * v).normalized()
                pix = 2.0 * tanf / H
                t = 0.0
                hit = 0
                mat = 0
                for _ in range(320):
                    if hit == 0 and t < tmax:
                        p = ro + rd * t
                        d, m = scene(p, sid)
                        if d < pix * t * 0.6 + 1e-4:
                            hit = 1
                            mat = m
                        else:
                            t += d * 0.9
                # sky / fog colour, a little brighter toward the light and upward
                sun = ti.max(rd.dot(ldir), 0.0)
                sky = fog * (0.92 + 0.12 * rd.y) + lcol * 0.10 * ti.pow(sun, 6.0)
                col = sky
                if hit == 1:
                    p = ro + rd * t
                    n = normal(p, ti.max(pix * t * 0.5, 2e-4), sid)
                    base = vec3(0.56, 0.555, 0.54)
                    if mat == 1:
                        base = vec3(0.36, 0.31, 0.26)
                    elif mat == 2:
                        base = vec3(0.04, 0.20, 0.34)
                    elif mat == 3:
                        if ti.static(sid == 2):
                            sc_ = 1.0
                            if P[9] > 0.0 and (p - vec3(P[6], P[7], P[8])).norm() < P[0] * P[1] * P[9]:
                                sc_ = P[9]
                            hrel = (p.y - (P[7] if sc_ < 1.0 else 0.0)) / sc_
                            if n.y > 0.6:
                                base = vec3(0.34, 0.56, 0.24) * (0.85 + 0.25 * tm.clamp(hrel / P[3], 0.0, 1.0))
                                if hrel < P[2] + 0.6:
                                    base = vec3(0.80, 0.74, 0.55)
                                if hrel < P[2] - 0.3:
                                    base = vec3(0.55, 0.52, 0.42)
                            else:
                                base = vec3(0.46, 0.36, 0.26)
                            # block seams
                            cell = P[0] * sc_
                            f = tm.fract(p / cell)
                            e = ti.min(ti.min(ti.min(f.x, 1.0 - f.x), ti.min(f.z, 1.0 - f.z)), ti.min(f.y, 1.0 - f.y) + 1.0 - ti.abs(n.y))
                            base *= 0.72 + 0.28 * tm.smoothstep(0.02, 0.08, e)
                        else:
                            base = vec3(0.62, 0.50, 0.38)
                    # a faint per-block variation so stone does not look like plastic
                    g = hash3(tm.floor(p * 6.0))
                    base *= 0.88 + 0.2 * g
                    occ = ao(p, n, sid)
                    dif = tm.clamp(n.dot(ldir), 0.0, 1.0)
                    sh = 0.0
                    if dif > 0.0:
                        sh = soft_shadow(p + n * 0.002, ldir, shadow_k, 40.0, sid)
                    sky_l = 0.5 + 0.5 * n.y
                    if skyvis == 1:
                        # how much open fog this point sees: soft shadows toward three directions around the normal
                        a1 = (n + vec3(0.0, 1.2, 0.0)).normalized()
                        a2 = (n + vec3(0.9, 0.3, 0.4)).normalized()
                        a3 = (n + vec3(-0.9, 0.3, -0.4)).normalized()
                        vis = (soft_shadow(p + n * 0.004, a1, 2.0, 12.0, sid) * 0.5 +
                               soft_shadow(p + n * 0.004, a2, 2.0, 12.0, sid) * 0.25 +
                               soft_shadow(p + n * 0.004, a3, 2.0, 12.0, sid) * 0.25)
                        sky_l *= 0.15 + 0.85 * vis
                    lin = lcol * dif * sh * 1.25 + fog * amb * sky_l * occ + fog * 0.08 * occ
                    # flashlight: a cone around the view direction, falls off with distance
                    if flash > 0.0:
                        cone = tm.smoothstep(0.86, 0.985, rd.dot(fw))
                        fd = tm.clamp(-rd.dot(n), 0.0, 1.0)
                        lin += flash_col * flash * (0.35 + 0.65 * cone) * fd * (1.0 / (1.0 + 0.35 * t * t)) * (0.4 + 0.6 * occ)
                    col = base * lin
                    if mat == 2:
                        col += sky * 0.25 * (0.3 + 0.7 * ti.pow(1.0 - ti.abs(rd.dot(n)), 3.0)) + lcol * 0.8 * ti.pow(ti.max((rd - 2.0 * rd.dot(n) * n).dot(ldir), 0.0), 60.0)
                    fo = (1.0 - ti.exp(-t * fogd)) * fogmax
                    col = col * (1.0 - fo) + sky * fo
                img[j, i, 0] = col.x
                img[j, i, 1] = col.y
                img[j, i, 2] = col.z
        return render

    K["render"] = {0: make_render(0), 1: make_render(1), 2: make_render(2)}


SCENES = {"menger": 0, "mandelbulb": 1, "mandel_voxels": 2}


# ---------------------------------------------------------------- scene setup
def setup_scene(spec):
    sc = spec.get("scene_params", {})
    P = np.zeros(32, np.float32)
    s = spec["scene"]
    if s == "menger":
        P[0:3] = sc.get("cube_center", [0, 0, 0]); P[3] = sc.get("cube_half", 3.0)
        P[4:7] = sc.get("big_center", [0, 4, 40]); P[7] = sc.get("big_half", 18.0)
        P[12] = math.radians(sc.get("big_turn_deg", 0.0))
        P[8] = sc.get("plank_half_width", 0.35); P[9] = sc.get("plank_top", -1.0)
        P[10], P[11] = sc.get("plank_z", [-14.0, 5.5])
    elif s == "mandelbulb":
        P[0] = sc.get("scale", 1.0)
    else:
        n = int(sc.get("grid", 512)); cs = float(sc.get("cell", 0.25))
        c0 = sc.get("center", [-0.6, 0.0]); width = sc.get("width", 3.2)
        xs = c0[0] + (np.arange(n) + 0.5 - n / 2) / n * width
        ys = c0[1] + (np.arange(n) + 0.5 - n / 2) / n * width
        cr, ci = np.meshgrid(xs, ys, indexing="ij")
        c = cr + 1j * ci; z = np.zeros_like(c); it = np.full(c.shape, -1.0)
        for k in range(sc.get("maxiter", 200)):
            m = it < 0
            z[m] = z[m] ** 2 + c[m]
            esc = m & (np.abs(z) > 2)
            it[esc] = k
        # height from escape count: the far outside is sea, the band along the edge of the set climbs into
        # hills, and the set itself (never escapes) is a deep lake with its floor at lake_floor
        hmax, water, sea = sc.get("height", 6.0), 0.0, sc.get("sea_level", 0.3)
        f = np.minimum(np.log1p(np.maximum(it, 0)) / math.log(1 + sc.get("iter_top", 60)), 1)
        h = np.maximum((f - sea) / (1 - sea) * hmax, -1.5)
        lake = sc.get("lake_floor", -8.0)
        h = np.where(it < 0, lake, h)
        h = np.round(h / cs) * cs                    # whole blocks
        hf = np.zeros((1024, 1024), np.float32); hf[:n, :n] = h
        K["HF"].from_numpy(hf)
        P[0], P[1], P[2], P[3], P[4] = cs, n, water, hmax, lake - 2.0
        P[6:9] = sc.get("mini_center", [0, 0, 0]); P[9] = sc.get("mini_scale", 0.0)
        K["voxel_map"] = lambda cr, ci: ((cr - c0[0]) / width * n * cs, (ci - c0[1]) / width * n * cs)
    K["P"].from_numpy(P)


# ---------------------------------------------------------------- camera
def hermite(keys, t):
    """Piecewise cubic Hermite through (time, vector) keys, finite-difference tangents, clamped ends."""
    ts = np.array([k[0] for k in keys], float)
    vs = np.array([k[1] for k in keys], float)
    if t <= ts[0]:
        return vs[0]
    if t >= ts[-1]:
        return vs[-1]
    i = int(np.searchsorted(ts, t, side="right")) - 1

    def tan(k):
        if k == 0 or k == len(ts) - 1:
            return np.zeros(vs.shape[1])
        return (vs[k + 1] - vs[k - 1]) / (ts[k + 1] - ts[k - 1])
    h = ts[i + 1] - ts[i]
    s = (t - ts[i]) / h
    h00, h10, h01, h11 = 2 * s**3 - 3 * s**2 + 1, s**3 - 2 * s**2 + s, -2 * s**3 + 3 * s**2, s**3 - s**2
    return h00 * vs[i] + h10 * h * tan(i) + h01 * vs[i + 1] + h11 * h * tan(i + 1)


class Camera:
    def __init__(self, spec):
        path = spec["path"]
        self.pos = [(k[0], k[1:4]) for k in path]
        self.look = [(k[0], k[4:7]) for k in path]
        hb = spec.get("head_bob", {})
        self.amp, self.hz, self.sway, self.roll = hb.get("amp", 0.03), hb.get("step_hz", 1.8), hb.get("sway", 0.012), hb.get("roll_deg", 0.5)
        self.vmax = max(np.linalg.norm(hermite(self.pos, t + 0.02) - hermite(self.pos, t)) / 0.02
                        for t in np.arange(0, spec["duration_s"], 0.05)) or 1.0
        # walking phase integrates speed, so steps slow down when the walk slows down
        dt = 1 / FPS / 4
        self.phase_t, ph, tt = [0.0], [0.0], 0.0
        while tt < spec["duration_s"] + 1:
            ph.append(ph[-1] + self.hz * self.speed(tt) * dt); tt += dt; self.phase_t.append(tt)
        self.phase = np.array(ph)
        self.phase_t = np.array(self.phase_t)
        # end_ease {"half_s": 0.5, "floor": 0.15}: the camera slows to `floor` x cruise over the last half_s
        # seconds (raised cosine), so the move eases into the last frame instead of stopping dead at the wrap.
        # The path still ends where it did at t = duration (cruise runs a hair faster to make up the time).
        self.warp_t = None
        e = spec.get("end_ease")
        if e:
            dur = spec["duration_s"]
            tt = np.linspace(0, dur, 4001)
            d = dur - tt
            w = np.where(d < e["half_s"], 0.5 * (1 + np.cos(np.pi * np.clip(d / e["half_s"], 0, 1))), 0.0)
            sp = 1 - (1 - e["floor"]) * w
            cum = np.concatenate([[0], np.cumsum((sp[1:] + sp[:-1]) / 2 * np.diff(tt))])
            self.warp_tt, self.warp_t = tt, cum / cum[-1] * dur

    def warp(self, t):
        if self.warp_t is None:
            return t
        return float(np.interp(t, self.warp_tt, self.warp_t))

    def speed(self, t):
        return float(np.linalg.norm(hermite(self.pos, t + 0.02) - hermite(self.pos, t - 0.02)) / 0.04 / self.vmax)

    def steps(self, dur):
        """Times where a foot lands (whole numbers of walking phase)."""
        out, k = [], 1
        for t, ph in zip(self.phase_t, self.phase):
            if ph >= k and t < dur:
                out.append(round(float(t), 3)); k += 1
        return out

    def at(self, t):
        t = self.warp(t)
        p = hermite(self.pos, t)
        la = hermite(self.look, t)
        fw = la - p; fw /= np.linalg.norm(fw)
        rt = np.cross(fw, [0, 1, 0]); rt /= np.linalg.norm(rt)
        up = np.cross(rt, fw)
        ph = float(np.interp(t, self.phase_t, self.phase))
        sp = min(1.0, self.speed(t))
        bob = self.amp * sp * (1 - abs(math.cos(math.pi * ph))) - self.amp * sp * 0.5
        sway = self.sway * sp * math.sin(math.pi * ph)
        p = p + up * bob + rt * sway
        roll = math.radians(self.roll) * sp * math.sin(math.pi * ph)
        rt, up = rt * math.cos(roll) + up * math.sin(roll), up * math.cos(roll) - rt * math.sin(roll)
        # look down very slightly in step with the bob, like a head does
        fw = fw - up * bob * 0.15; fw /= np.linalg.norm(fw)
        return p, fw, rt, up


# ---------------------------------------------------------------- timeline
def flashlight(spec, t):
    """Flashlight strength (0..1) and battery % at time t. Flickers before it dies."""
    fl = spec.get("flashlight")
    if not fl:
        return 0.0, None
    die = fl.get("die_at", 1e9)
    b0, b1 = fl.get("battery_start", 100), fl.get("battery_end", 4)
    bat = b0 + (b1 - b0) * min(t / die, 1.0)
    if t >= die:
        return 0.0, 0
    on = fl.get("strength", 1.0)
    for (a, b) in fl.get("flicker", []):       # [start, end] windows where the light cuts out
        if a <= t < b:
            on = 0.0
    if t > die - 1.2:
        on *= 0.75 + 0.25 * math.sin(t * 90)    # browning out
    return on, bat


def exposure(spec, t):
    if spec.get("exposure_keys"):                 # [[t, gain], ...], e.g. a burst of light at the end
        ks = spec["exposure_keys"]
        return float(np.interp(t, [k[0] for k in ks], [k[1] for k in ks]))
    fd = spec.get("fade_after_die")
    fl = spec.get("flashlight") or {}
    if not fd or "die_at" not in fl or t < fl["die_at"]:
        return 1.0
    x = min((t - fl["die_at"]) / fd.get("over_s", 1.0), 1.0)
    x = x * x * (3 - 2 * x)
    return 1.0 + (fd.get("to", 0.15) - 1.0) * x


def hud_value(spec, cam, t):
    kind = spec.get("hud", "none")
    dur = spec["duration_s"]
    if kind == "depth":
        # metres walked, read off the path (1 scene unit = spec "metres_per_unit")
        ts = np.linspace(0, t, max(2, int(t * 20)))
        pts = np.array([hermite(cam.pos, x) for x in ts])
        return float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum()) * spec.get("metres_per_unit", 1.5)
    if kind == "oxygen":
        return max(0.0, 1.0 - t / dur)
    if kind == "altitude":
        return float(cam.at(t)[0][1]) * spec.get("metres_per_unit", 1.5)
    return None


# ---------------------------------------------------------------- HUD + caption (stand-in until render/post.py exposes one)
def font(kind, size):
    """Vendored OFL fonts only (render/fonts: Inter, JetBrains Mono), the same ones post.py uses. The old
    stand-in picked system fonts (Helvetica Neue, SF Mono), which are not ours to put in a video."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import post
    return post.font("sans" if kind == "caption" else "mono", size, 750 if kind == "caption" else 500)


class Hud:
    """Thin white line art, monospace numbers. Our own layout: a label over a number at top left,
    a five-cell battery outline next to it. Everything stays out of the bottom 22% and right 14%."""

    def __init__(self, spec):
        self.spec = spec
        self.cap = spec.get("caption", "")
        self.fcap = font("caption", 10)
        size = 96
        while size > 40:                              # fit the caption inside the safe width, centred
            self.fcap = font("caption", size)
            if self.fcap.getlength(self.cap) <= 2 * (SAFE_RIGHT - OW / 2) - 40:
                break
            size -= 4
        self.cap_size = size
        self.flab = font("mono", 30)
        self.fnum = font("mono", 64)
        self.fpct = font("mono", 30)

    def draw(self, img, t, value, bat, flash_on):
        d = ImageDraw.Draw(img)
        white = (255, 255, 255)
        x0, y0 = 64, 150
        kind = self.spec.get("hud", "none")
        if kind in ("depth", "altitude"):
            lab = "depth" if kind == "depth" else "alt"
            d.text((x0, y0), lab, font=self.flab, fill=white, stroke_width=2, stroke_fill=(0, 0, 0))
            d.text((x0, y0 + 36), f"{value:06.1f}", font=self.fnum, fill=white, stroke_width=3, stroke_fill=(0, 0, 0))
            w = self.fnum.getlength(f"{value:06.1f}")
            d.text((x0 + w + 10, y0 + 66), "m", font=self.flab, fill=white, stroke_width=2, stroke_fill=(0, 0, 0))
            # a little tick ruler under the number that scrolls with the value
            yl = y0 + 118
            d.line([(x0, yl), (x0 + 300, yl)], fill=white, width=2)
            off = (value * 20) % 30
            for k in range(11):
                xx = x0 + k * 30 - off
                if x0 <= xx <= x0 + 300:
                    d.line([(xx, yl), (xx, yl - (12 if k % 5 == 0 else 6))], fill=white, width=2)
        elif kind == "oxygen":
            d.text((x0, y0), "o2", font=self.flab, fill=white, stroke_width=2, stroke_fill=(0, 0, 0))
            d.rectangle([x0, y0 + 44, x0 + 420, y0 + 74], outline=white, width=3)
            d.rectangle([x0 + 6, y0 + 50, x0 + 6 + int(408 * value), y0 + 68], fill=white)
        if bat is not None:
            bx, by = 640, y0 + 44
            bw, bh = 170, 64
            low = bat < 15
            blink = low and int(t * 4) % 2 == 0
            col = white if not blink else (255, 255, 255, 0)
            if not blink:
                d.rectangle([bx, by, bx + bw, by + bh], outline=white, width=3)
                d.rectangle([bx + bw, by + 20, bx + bw + 10, by + bh - 20], fill=white)
                cells = int(math.ceil(bat / 20.0))
                for k in range(cells):
                    cx = bx + 9 + k * 31
                    d.rectangle([cx, by + 9, cx + 24, by + bh - 9], fill=white)
            pct = f"{int(round(bat)):3d}%"
            d.text((bx, by - 44), "light" if flash_on else "light off", font=self.flab, fill=white, stroke_width=2, stroke_fill=(0, 0, 0))
            d.text((bx + 40, by + bh + 8), pct, font=self.fpct, fill=white, stroke_width=2, stroke_fill=(0, 0, 0))
        if self.cap:
            # post.py caption mode: one line, Inter, white plate, checked against the Shorts safe area.
            # It sits under the HUD block (caption_y px from the top), not at post.py's default 10%.
            import post
            self.cap_box = post.draw_caption(img, self.cap, y=self.spec.get("caption_y", 420) / OH)
        return img


# ---------------------------------------------------------------- audio
def make_audio(spec, cam, path, sr=44100):
    """Synth ambience: low drone and wind, footsteps on the head-bob, a flashlight hum that cuts out with
    the light, and a click when it dies. Returns the cue list (written to out/<id>_cues.json)."""
    dur = spec["duration_s"]
    n = int(round(dur * sr))
    t = np.arange(n) / sr
    rng = np.random.default_rng(7)
    L = np.zeros(n); R = np.zeros(n)
    # wind: brown noise, slowly swelling, decorrelated per side
    for ch, seed in ((L, 1), (R, 2)):
        w = np.cumsum(np.random.default_rng(seed).standard_normal(n)); w -= np.convolve(w, np.ones(4410) / 4410, "same")
        w /= np.abs(w).max() + 1e-9
        ch += 0.35 * w * (0.7 + 0.3 * np.sin(2 * np.pi * t / 5.3 + seed))
    # drone: two low tones a hair apart so they beat
    drone = 0.22 * np.sin(2 * np.pi * 55 * t) + 0.16 * np.sin(2 * np.pi * 55.4 * t) + 0.08 * np.sin(2 * np.pi * 82.4 * t)
    L += drone; R += drone
    fl = spec.get("flashlight") or {}
    die = fl.get("die_at")
    inside = spec.get("inside_s", [])
    cues = {"flashlight_click": [], "flashlight_off": None, "reveal": spec.get("reveal_at"),
            "steps": cam.steps(dur) if spec.get("footsteps", True) else []}
    # footsteps: dull thud + a scuff, with a short echo while inside the cube
    for ts in cues["steps"]:
        i0 = int(ts * sr); m = min(n - i0, int(0.35 * sr))
        if m <= 0:
            continue
        tt = np.arange(m) / sr
        thud = np.sin(2 * np.pi * 70 * tt * np.exp(-tt * 8)) * np.exp(-tt * 28)
        scuff = rng.standard_normal(m) * np.exp(-tt * 45) * 0.25
        s = 0.55 * (thud + scuff)
        echo = any(a <= ts < b for a, b in inside)
        for k, (dl, g) in enumerate([(0, 1.0)] + ([(0.07, 0.35), (0.15, 0.18), (0.24, 0.08)] if echo else [])):
            j0 = i0 + int(dl * sr); mm = min(n - j0, m)
            if mm > 0:
                (L if k % 2 else R)[j0:j0 + mm] += s[:mm] * g * (0.9 if k else 1)
                (R if k % 2 else L)[j0:j0 + mm] += s[:mm] * g * (0.8 if k else 1)
    # flashlight hum, gated by the light itself
    gate = np.array([flashlight(spec, x)[0] for x in np.arange(0, dur, 1 / 200)])
    gate = np.interp(t, np.arange(len(gate)) / 200, gate)
    hum = (0.05 * np.sin(2 * np.pi * 120 * t) + 0.025 * np.sin(2 * np.pi * 240 * t) + 0.012 * np.sign(np.sin(2 * np.pi * 60 * t))) * gate
    L += hum; R += hum

    def click(at, gain=0.9):
        i0 = int(at * sr); m = min(n - i0, int(0.06 * sr))
        if m <= 0:
            return
        tt = np.arange(m) / sr
        c = (np.sin(2 * np.pi * 2300 * tt) * 0.6 + rng.standard_normal(m) * 0.5) * np.exp(-tt * 160)
        L[i0:i0 + m] += gain * c; R[i0:i0 + m] += gain * c
        cues["flashlight_click"].append(round(at, 3))
    for a, b in fl.get("flicker", []):
        click(a, 0.4); click(b, 0.4)
    if die is not None:
        click(die, 1.0)
        cues["flashlight_off"] = die
        # after the light goes: the drone sinks, a slow sub swell under the reveal
        x = np.clip((t - die) / 1.2, 0, 1)
        sub = 0.35 * np.sin(2 * np.pi * 36.7 * t) * x * (1 - 0.4 * x)
        L += sub; R += sub
    if spec.get("reveal_at"):
        x = np.clip((t - spec["reveal_at"]) / 1.5, 0, 1)
        sw = 0.12 * x * (np.sin(2 * np.pi * 110 * t) + 0.5 * np.sin(2 * np.pi * 164.8 * t))
        L += sw; R += sw
    if spec.get("fall_wind"):
        sp = np.interp(t, np.arange(0, dur, 0.05), [cam.speed(x) for x in np.arange(0, dur, 0.05)])
        for ch, seed in ((L, 3), (R, 4)):
            w = np.random.default_rng(seed).standard_normal(n)
            w = np.convolve(w, np.ones(6) / 6, "same")                 # rushing air, brighter than the ambience wind
            ch += spec["fall_wind"] * w * sp ** 2
    sa = spec.get("underwater_after")
    if sa is not None:
        sa = max(sa, 0.0); i0 = int(sa * sr)
        cues["splash"] = sa if spec.get("splash_flash_s", 0.3) > 0 else None
        # muffle everything after the splash (cheap low-pass), then add the splash itself and some bubbles
        for ch in (L, R):
            ch[i0:] = np.convolve(ch[i0:], np.ones(60) / 60, "same") * 0.8
        m = min(n - i0, int(0.9 * sr)); tt = np.arange(m) / sr
        sp_ = rng.standard_normal(m) * np.exp(-tt * 7) * 0.9 + np.sin(2 * np.pi * 60 * tt) * np.exp(-tt * 10) * 0.8
        if cues["splash"] is not None:
            L[i0:i0 + m] += sp_; R[i0:i0 + m] += sp_
        for k in range(14):
            b0 = i0 + int((0.2 + rng.random() * (dur - sa - 0.4)) * sr); bm = min(n - b0, int(0.05 * sr))
            if bm > 0:
                tb = np.arange(bm) / sr
                f0 = 500 + rng.random() * 700
                bub = np.sin(2 * np.pi * f0 * tb * (1 + 3 * tb)) * np.exp(-tb * 70) * 0.25
                L[b0:b0 + bm] += bub; R[b0:b0 + bm] += bub * 0.8
    st = np.stack([L, R], 1)
    st -= st.mean(0)
    st *= 10 ** (-3 / 20) / max(np.abs(st).max(), 1e-9)          # peak at -3 dBFS
    if spec.get("loop_hygiene"):
        # loop hygiene (notes/loops.md 1): no fade to silence at the ends, the waveform made continuous
        # across the wrap with loop.py's 8 ms correction, exact sample count (set by the caller's sr and n)
        import loop as seamloop
        for k in range(2):
            st[:, k], _ = seamloop.fix_wrap(st[:, k], sr=sr)
        st *= 10 ** (-3 / 20) / max(np.abs(st).max(), 1e-9)
    else:
        f = int(0.03 * sr)
        st[:f] *= np.linspace(0, 1, f)[:, None]; st[-f:] *= np.linspace(1, 0, f)[:, None]
    with wave.open(path, "w") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((st * 32767).astype(np.int16).tobytes())
    return cues


# ---------------------------------------------------------------- frame
def grade(rgb, spec, t, f):
    """Linear rgb -> display rgb: exposure, a soft filmic curve, vignette and a touch of grain."""
    ex = exposure(spec, t) * spec.get("exposure", 1.0)
    x = np.maximum(rgb * ex, 0)
    x = x * (1 + x / 6.0) / (1 + x)                                 # soft shoulder
    x = np.power(np.clip(x, 0, 1), 1 / 2.2)
    h, w = x.shape[:2]
    yy, xx = np.ogrid[:h, :w]
    r2 = ((xx - w / 2) / (w / 2)) ** 2 * 0.7 + ((yy - h / 2) / (h / 2)) ** 2 * 0.5
    x *= (1 - spec.get("vignette", 0.22) * np.clip(r2, 0, 1.5))[..., None]
    g = np.random.default_rng(f).standard_normal((h, w, 1)).astype(np.float32) * spec.get("grain", 0.012)
    return np.clip(x + g, 0, 1)


class Renderer:
    def __init__(self, spec, res=None):
        self.spec = spec
        self.sid = SCENES[spec["scene"]]
        setup_scene(spec)
        self.cam = Camera(spec)
        self.hud = Hud(spec)
        rw, rh = res or tuple(spec.get("render_res", [OW, OH]))
        self.ss = spec.get("supersample", 1)
        self.rw, self.rh = rw * self.ss, rh * self.ss
        self.buf = np.zeros((self.rh, self.rw, 3), np.float32)
        lt = spec.get("light", {})
        ld = np.array(lt.get("dir", [-0.45, 0.8, -0.35]), float)
        self.ldir = ld / np.linalg.norm(ld)
        self.lcol = lt.get("color", [1.0, 0.96, 0.88])
        self.fog = spec.get("fog", {}).get("color", [0.62, 0.63, 0.65])
        self.fogd = spec.get("fog", {}).get("density", 0.06)

    def frame(self, f):
        t = f / FPS
        s = self.spec
        p, fw, rt, up = self.cam.at(t)
        fl, bat = flashlight(s, t)
        # underwater after a splash: drop the water surface, swap in the water's own fog
        uw = s.get("underwater_after")
        under = uw is not None and t >= uw
        fogc, fogd, fogmax, lcol = self.fog, self.fogd, s.get("fog", {}).get("max", 1.0), self.lcol
        if under:
            u = s.get("underwater", {})
            fogc, fogd, fogmax = u.get("fog_color", [0.12, 0.34, 0.40]), u.get("fog_density", 0.12), 1.0
            lcol = u.get("light_color", [0.55, 0.85, 0.9])
        if self.sid == 2:
            K["P"][5] = 1.0 if under else 0.0
        K["render"][self.sid](self.buf, self.rw, self.rh, vec3(*p), vec3(*fw), vec3(*rt), vec3(*up),
                              math.tan(math.radians(s.get("fov_deg", 72)) / 2), vec3(*self.ldir), vec3(*lcol),
                              vec3(*fogc), fogd, fl * s.get("flashlight", {}).get("power", 2.2),
                              vec3(*s.get("flashlight", {}).get("color", [1.0, 0.9, 0.72])),
                              s.get("ambient", 0.55), s.get("tmax", 120.0), s.get("shadow_k", 10.0),
                              fogmax, int(s.get("sky_visibility", 1)))
        ti.sync()
        x = self.buf
        if self.ss > 1:
            x = x.reshape(self.rh // self.ss, self.ss, self.rw // self.ss, self.ss, 3).mean((1, 3))
        x = grade(x, s, t, f)
        if s.get("white_keys"):                   # [[t, amount], ...]: blend toward daylight white, e.g. breaking the surface
            ks = s["white_keys"]
            k = float(np.interp(t, [a[0] for a in ks], [a[1] for a in ks]))
            x = x * (1 - k) + np.array([1.0, 0.99, 0.94], np.float32) * k
        if under and t - uw < s.get("splash_flash_s", 0.3):
            k = 1 - (t - uw) / s.get("splash_flash_s", 0.3)
            x = x * (1 - k) + np.array([0.92, 0.97, 1.0], np.float32) * k
        img = Image.fromarray((x * 255 + 0.5).astype(np.uint8))
        if img.size != (OW, OH):
            img = img.resize((OW, OH), Image.LANCZOS)
        return self.hud.draw(img, t, hud_value(s, self.cam, t), bat if s.get("hud_battery", True) else None, fl > 0)


def out_dir(spec):
    d = os.path.join(ROOT, spec.get("out_dir", "out"))
    os.makedirs(d, exist_ok=True)
    return d


def contact_sheet(mp4, n=6, dest=None):
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp4],
                               capture_output=True, text=True).stdout)
    ims = []
    for k in range(n):
        at = min(dur - 0.04, k * dur / (n - 1)) if k else 0
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{at:.3f}", "-i", mp4, "-frames:v", "1",
                              "-vf", "scale=360:640", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        ims.append((at, Image.frombuffer("RGB", (360, 640), raw)))
    sheet = Image.new("RGB", (360 * 3 + 40, 640 * 2 + 90), (20, 20, 20))
    d = ImageDraw.Draw(sheet)
    fm = font("mono", 22)
    for k, (at, im) in enumerate(ims):
        x, y = 10 + (k % 3) * 370, 10 + (k // 3) * 690
        sheet.paste(im, (x, y))
        d.text((x, y + 645), f"{at:5.2f} s", font=fm, fill=(230, 230, 230))
    dest = dest or mp4.replace(".mp4", "_contact.jpg")
    sheet.save(dest, quality=88)
    return dest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", nargs="?")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--frames")
    ap.add_argument("--seconds", type=float)
    ap.add_argument("--arch", default="metal", choices=["metal", "cpu"])
    ap.add_argument("--threads", type=int, default=6)
    ap.add_argument("--contact")
    a = ap.parse_args()
    if a.contact:
        print(contact_sheet(a.contact)); return
    spec = json.load(open(a.spec))
    init_backend(a.arch, a.threads)
    od = out_dir(spec)
    vid = spec["id"]
    dur = spec["duration_s"]
    nf = int(round(dur * FPS))
    r = Renderer(spec)
    if a.preview or a.frames:
        fl = [int(x) for x in a.frames.split(",")] if a.frames else [0, nf // 2, nf - 1]
        ims = []
        for f in fl:
            t0 = time.time(); im = r.frame(f); dt = time.time() - t0
            im.save(f"{od}/{vid}_t{f:03d}.jpg", quality=88); ims.append(im)
            print(f"frame {f} ({f / FPS:.2f} s): {dt:.2f} s", flush=True)
        if a.preview:
            sheet = Image.new("RGB", (OW // 2 * len(ims), OH // 2))
            for i, im in enumerate(ims):
                sheet.paste(im.resize((OW // 2, OH // 2), Image.LANCZOS), (i * OW // 2, 0))
            sheet.save(f"{od}/{vid}_preview.jpg", quality=85)
            print(f"{od}/{vid}_preview.jpg")
        return
    if a.seconds:
        nf = int(a.seconds * FPS); vid = vid + "_test"
    t0 = time.time()
    wav = f"{od}/{vid}.wav"
    hyg = bool(spec.get("loop_hygiene"))
    # hygiene: 48 kHz, exactly 1600 samples per frame, no -shortest (both tracks are exact already)
    cues = make_audio(dict(spec, duration_s=nf / FPS), r.cam, wav, sr=48000 if hyg else 44100)
    aargs = ["-c:a", "aac", "-b:a", "160k"] + (["-ar", "48000"] if hyg else ["-shortest"])
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}",
                           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "17",
                           "-maxrate", "12M", "-bufsize", "24M", "-pix_fmt", "yuv420p", *aargs,
                           "-movflags", "+faststart", f"{od}/{vid}.mp4"], stdin=subprocess.PIPE)
    times = []
    for f in range(nf):
        t1 = time.time()
        im = r.frame(f)
        times.append(time.time() - t1)
        ff.stdin.write(im.tobytes())
        if f in (0, nf // 2, nf - 1):
            im.save(f"{od}/{vid}_f{f:03d}.jpg", quality=85)
        if f % 30 == 0:
            print(f"{vid} frame {f}/{nf} {times[-1]:.2f} s/frame", flush=True)
    ff.stdin.close(); ff.wait()
    # the wav stays next to the mp4 (gitignored) so the sound cues can be checked or remixed
    rw, rh = spec.get("render_res", [OW, OH])
    meta = dict(spec, renderer="march", backend=f"taichi-{a.arch}", resolution=f"{OW}x{OH}", render_res=f"{rw}x{rh}",
                supersample=r.ss, view_mode="first_person_3d", frames=nf, s_per_frame=round(float(np.mean(times)), 3),
                s_per_frame_max=round(float(np.max(times)), 3), render_s=round(time.time() - t0, 1), cues=cues)
    json.dump(meta, open(f"{od}/{vid}.json", "w"), indent=1)
    json.dump(cues, open(f"{od}/{vid}_cues.json", "w"), indent=1)
    print(vid, "done", meta["s_per_frame"], "s/frame", meta["render_s"], "s total", flush=True)


if __name__ == "__main__":
    main()
