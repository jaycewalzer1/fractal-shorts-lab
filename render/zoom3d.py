"""Endless first-person 3D fractal zooms with a survival-game theme (round 3, second pass).

Each scene is a world W that contains a copy of itself scaled by 1/9 about a fixed point F. The renderer draws
levels L = lo..hi of that nesting (level L is W scaled by 9^-L about F) and flies the camera straight at F on an
exponential path, p(t) = F + (P0 - F) * 9^(-t/T). After one period T the camera is 9x closer and sees exactly
what it saw at t = 0, one level deeper, so the video loops with no seam. Everything that has a size in the
shading (fog, shadow reach, AO, block texture) is measured in the scale of the level it belongs to, so the
picture is the same at every depth.

Scenes (spec "scene"):
  arena_nest  a floating meadow island with a gold Menger sponge in the middle, a ring of steel start pads with
              players, trees and crates; the sponge's hollow centre holds the next arena (1/9 scale)
  block_nest  a block world (grass, dirt, stone, trees, a torch) with one block mined out in the middle; the
              hole holds the next world (1/9 scale, exactly one block wide)
  crate_nest  the same kind of world with an open supply crate in the middle; the next world sits in the crate

Same contract as render/march.py: spec in, out/r3/<id>.mp4 (1080x1920, 30 fps, H.264 + AAC) and <id>.json out.
Backend: taichi on Metal.

  python render/zoom3d.py specs/r3z_01.json [--frames 0,150] [--seconds 2]
"""
import sys, os, json, math, time, subprocess, argparse
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
OW, OH, FPS = 1080, 1920, 30
ti = None
K = {}
SCENES = {"arena_nest": 0, "block_nest": 1, "crate_nest": 2}
# fixed points (level-0 world coords)
FIX = {0: (0.0, 0.0, 0.0), 1: (0.0, -0.75, 0.0), 2: (0.0, 0.375, 0.0)}
# materials
GRASS, DIRT, STONE, GOLD, METAL, LEAF, LOG, CRATE, LAMP, FIG0, ORE, TORCH = range(1, 13)


def build(kinds=(0, 1, 2)):
    global ti
    K["kinds"] = kinds
    import taichi
    ti = taichi
    ti.init(arch=ti.metal, offline_cache=True, log_level=ti.WARN)
    tm = ti.math
    vec3 = tm.vec3
    PR = ti.field(ti.f32, shape=32)
    K["PR"] = PR

    @ti.func
    def box(p, c, h):
        q = abs(p - c) - h
        return tm.length(tm.max(q, 0.0)) + ti.min(ti.max(q.x, ti.max(q.y, q.z)), 0.0)

    @ti.func
    def menger(p, half, levels: ti.template()):
        q = p / half
        d = box(q, vec3(0.0), vec3(1.0))
        s = 1.0
        for _ in ti.static(range(levels)):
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
    def h3(a, b, c):
        q = tm.fract(vec3(a, b, c) * vec3(0.1031, 0.1030, 0.0973))
        q += q.dot(vec3(q.y, q.z, q.x) + 33.33)
        return tm.fract((q.x + q.y) * q.z)

    @ti.func
    def arena(w):
        """Level-0 arena. Sponge: half 0.5 at the origin. Island top at y = -0.5, half 1.35."""
        d = menger(w, 0.5, 4)
        m = GOLD
        di = box(w, vec3(0.0, -0.62, 0.0), vec3(1.35, 0.12, 1.35))
        if di < d:
            d, m = di, GRASS
        # 12 start pads at radius 0.95, a player on each
        ang = ti.atan2(w.z, w.x)
        k = tm.floor(ang / (2.0 * 3.14159265 / 12.0) + 0.5)
        a = k * 2.0 * 3.14159265 / 12.0
        c = vec3(0.95 * ti.cos(a), -0.5, 0.95 * ti.sin(a))
        dp = box(w, c + vec3(0.0, 0.006, 0.0), vec3(0.035, 0.006, 0.035))
        if dp < d:
            d, m = dp, METAL
        df = box(w, c + vec3(0.0, 0.034, 0.0), vec3(0.008, 0.022, 0.006))
        if df < d:
            d, m = df, FIG0 + (ti.cast(k, ti.i32) + 12) % 4
        dh = box(w, c + vec3(0.0, 0.064, 0.0), vec3(0.008, 0.008, 0.008))
        if dh < d:
            d, m = dh, LOG
        # trees on a ring at 1.22, between the pads
        a2 = (tm.floor(ang / (2.0 * 3.14159265 / 10.0)) + 0.5) * 2.0 * 3.14159265 / 10.0
        ct = vec3(1.22 * ti.cos(a2), -0.5, 1.22 * ti.sin(a2))
        dt = box(w, ct + vec3(0.0, 0.05, 0.0), vec3(0.012, 0.05, 0.012))
        if dt < d:
            d, m = dt, LOG
        dl = box(w, ct + vec3(0.0, 0.12, 0.0), vec3(0.045, 0.035, 0.045))
        if dl < d:
            d, m = dl, LEAF
        # crates around the foot of the sponge
        a3 = (tm.floor(ang / (2.0 * 3.14159265 / 16.0)) + 0.5) * 2.0 * 3.14159265 / 16.0
        cc = vec3(0.62 * ti.cos(a3), -0.5 + 0.018, 0.62 * ti.sin(a3))
        dc = box(w, cc, vec3(0.018, 0.018, 0.018))
        if dc < d:
            d, m = dc, CRATE
        return d, m

    @ti.func
    def blocks(w, crate: ti.template()):
        """Level-0 block world: 9x9 blocks, 3 deep, top at y = 0. block_nest: the middle block mined out.
        crate_nest: an open crate (one block) stands in the middle instead."""
        d = box(w, vec3(0.0, -1.5, 0.0), vec3(4.5, 1.5, 4.5))
        m = GRASS
        if ti.static(not crate):
            d = ti.max(d, -box(w, vec3(0.0, 0.0, 0.0), vec3(0.5, 1.0, 0.5)))
        else:
            dc = ti.max(box(w, vec3(0.0, 0.5, 0.0), vec3(0.5, 0.5, 0.5)), -box(w, vec3(0.0, 0.56, 0.0), vec3(0.44, 0.5, 0.44)))
            if dc < d:
                d, m = dc, CRATE
        # a little hill, trees, a torch by the hole
        dh = ti.min(box(w, vec3(-3.0, 0.5, 2.5), vec3(1.5, 0.5, 1.0)), box(w, vec3(-3.5, 1.5, 3.0), vec3(1.0, 0.5, 0.5)))
        if dh < d:
            d, m = dh, GRASS
        dso = box(w, vec3(3.0, 0.5, 0.0), vec3(1.0, 0.5, 1.0))
        if dso < d:
            d, m = dso, STONE
        for i in ti.static(range(5)):
            tx = ti.static([2.5, -2.5, 3.5, -3.5, -1.5][i])
            tz = ti.static([-2.5, -2.5, 3.5, -0.5, -3.0][i])
            dtr = box(w, vec3(tx, 1.5, tz), vec3(0.5, 1.5, 0.5))
            if dtr < d:
                d, m = dtr, LOG
            dlf = box(w, vec3(tx, 3.5, tz), vec3(1.5, 1.0, 1.5))
            if dlf < d:
                d, m = dlf, LEAF
        dto = box(w, vec3(1.5, 0.3, 0.5), vec3(0.0625, 0.3, 0.0625))
        if dto < d:
            d, m = dto, TORCH
        return d, m

    @ti.func
    def scene(p, kind: ti.template()):
        F = vec3(PR[0], PR[1], PR[2])
        d, m, lev = 1e9, 0, 0.0
        for L in ti.static(range(-3, 4)):
            s = ti.static(9.0 ** (-L))
            w = F + (p - F) / s
            dd, mm = 0.0, 0
            if ti.static(kind == 0):
                dd, mm = arena(w)
            elif ti.static(kind == 1):
                dd, mm = blocks(w, False)
            else:
                dd, mm = blocks(w, True)
            dd *= s
            if dd < d:
                d, m, lev = dd, mm, s
        return d, m, lev

    @ti.func
    def normal(p, eps, kind: ti.template()):
        k1 = vec3(1, -1, -1)
        k2 = vec3(-1, -1, 1)
        k3 = vec3(-1, 1, -1)
        k4 = vec3(1, 1, 1)
        n = (k1 * scene(p + k1 * eps, kind)[0] + k2 * scene(p + k2 * eps, kind)[0] +
             k3 * scene(p + k3 * eps, kind)[0] + k4 * scene(p + k4 * eps, kind)[0])
        return n.normalized()

    @ti.func
    def shadow(ro, rd, s, kind: ti.template()):
        res = 1.0
        k = s * PR[18]
        t = 0.002 * k
        for _ in range(80):
            if t < 3.0 * k and res > 0.01:
                h = scene(ro + rd * t, kind)[0]
                res = ti.min(res, 10.0 * h / t)
                t += tm.clamp(h, 0.001 * k, 0.1 * k)
        return tm.clamp(res, 0.0, 1.0)

    @ti.func
    def ao(p, n, s, kind: ti.template()):
        occ = 0.0
        sca = 1.0
        for i in range(5):
            h = (0.002 + 0.008 * i) * s * PR[16] * 27.0
            dd = scene(p + n * h, kind)[0]
            occ += (h - dd) / (s * PR[16] * 27.0) * 30.0 * sca
            sca *= 0.8
        return tm.clamp(1.0 - occ, 0.0, 1.0)

    def make(kind):
        @ti.kernel
        def render(img: ti.types.ndarray(dtype=ti.f32, ndim=3), W: ti.i32, H: ti.i32, ro: vec3, fw: vec3, rt: vec3,
                   up: vec3, tanf: ti.f32, cs: ti.f32, tt: ti.f32):
            sun = vec3(PR[3], PR[4], PR[5]).normalized()
            scol = vec3(PR[6], PR[7], PR[8])
            zen = vec3(PR[9], PR[10], PR[11])
            hor = vec3(PR[12], PR[13], PR[14])
            fogd = PR[15]
            bsz = PR[16]                         # block size at level 0
            amb = PR[17]
            for j, i in ti.ndrange(H, W):
                u = (2.0 * (i + 0.5) / W - 1.0) * tanf * W / H
                v = (1.0 - 2.0 * (j + 0.5) / H) * tanf
                rd = (fw + rt * u + up * v).normalized()
                pix = 2.0 * tanf / H
                t = 0.0
                hit = 0
                m = 0
                lev = 1.0
                lm, ll_ = 0, 1.0
                for _ in range(500):
                    if hit == 0 and t < 400.0 * cs:
                        d, mm, ll = scene(ro + rd * t, kind)
                        lm, ll_ = mm, ll
                        if d < pix * t * 0.7 + 1e-6 * cs:
                            hit, m, lev = 1, mm, ll
                        else:
                            t += d * 0.9
                if hit == 0 and t < 400.0 * cs:      # ran out of steps grazing a surface: shade where we got to
                    hit, m, lev = 1, lm, ll_
                y = rd.y
                sky = hor + (zen - hor) * ti.pow(ti.max(y, 0.0), 0.6)
                if y < 0:
                    sky = hor * 0.9
                sky += scol * 0.12 * ti.pow(ti.max(rd.dot(sun), 0.0), 12.0)
                col = sky
                if hit == 1:
                    p = ro + rd * t
                    n = normal(p, ti.max(pix * t * 0.5, 1e-6 * cs), kind)
                    # block grid of this level: texel coords on the face
                    b = bsz * lev
                    F0 = vec3(PR[0], PR[1], PR[2])
                    wl = F0 + (p - F0) / lev          # the hit in its own level's coordinates
                    q = wl / bsz
                    an = abs(n)
                    uu, vv = q.x, q.z
                    if an.x > 0.5:
                        uu, vv = q.z, q.y
                    elif an.z > 0.5:
                        uu, vv = q.x, q.y
                    fu, fv = tm.fract(uu), tm.fract(vv)
                    tu, tv = tm.floor(fu * 16.0), tm.floor(fv * 16.0)
                    cell = tm.floor(q - n * 0.01)
                    hn = h3(cell.x * 17.0 + tu * 1.31, cell.y * 13.0 + tv * 1.77, cell.z * 11.0 + tu * 0.37 + tv * 2.9)
                    hb = h3(cell.x, cell.y, cell.z)
                    edge = ti.min(ti.min(fu, 1.0 - fu), ti.min(fv, 1.0 - fv))
                    base = vec3(0.5)
                    emit = vec3(0.0)
                    if m == GRASS:
                        if n.y > 0.5:
                            base = vec3(0.30, 0.55, 0.20) * (0.84 + 0.26 * hn)
                        else:
                            dirt = vec3(0.45, 0.31, 0.20) * (0.76 + 0.4 * hn)
                            base = dirt
                            if ti.static(kind >= 1):
                                lv = wl.y / bsz      # height in blocks below this level's top
                                if lv > -1.0 / 16.0 * (3.0 + tm.floor(h3(cell.x, tu, 1.0) * 3.0)):
                                    base = vec3(0.30, 0.55, 0.20) * (0.8 + 0.3 * hn)
                                elif lv < -1.0:
                                    base = vec3(0.48, 0.48, 0.49) * (0.8 + 0.3 * hn)
                                    if h3(cell.x * 7.0 + tu * 3.1, cell.y * 5.0 + tv * 2.3, cell.z) > 0.93:
                                        base = vec3(0.45, 0.95, 1.0)
                                        emit = vec3(0.2, 0.6, 0.8) * 0.6
                            else:
                                if tv > 12.0 + tm.floor(h3(cell.x * 3.0 + tu, cell.z * 5.0 + tu, 1.0) * 3.0) and an.y < 0.5:
                                    base = vec3(0.30, 0.55, 0.20) * (0.8 + 0.3 * hn)
                    elif m == STONE:
                        base = vec3(0.50, 0.50, 0.51) * (0.78 + 0.32 * hn)
                        if h3(cell.x * 7.0 + tu * 3.1, cell.y * 5.0 + tv * 2.3, cell.z + 3.0) > 0.92:
                            base = vec3(0.45, 0.95, 1.0)
                            emit = vec3(0.2, 0.6, 0.8) * 0.6
                    elif m == GOLD:
                        base = vec3(0.95, 0.62, 0.12) * (0.86 + 0.16 * hn) * (0.9 + 0.2 * hb)
                        if hn > 0.965:
                            base = vec3(1.0, 0.95, 0.75)
                    elif m == METAL:
                        base = vec3(0.80, 0.82, 0.85) * (0.92 + 0.1 * hn)
                        emit = vec3(0.6, 0.85, 1.0) * 0.25
                    elif m == LEAF:
                        base = vec3(0.18, 0.42, 0.14) * ti.select(hn > 0.82, 0.5, ti.select(hn > 0.5, 1.15, 0.9))
                    elif m == LOG:
                        base = vec3(0.40, 0.29, 0.17) * (0.65 + 0.45 * h3(cell.x * 5.0 + tu, cell.z * 3.0 + tu * 0.7, 2.0))
                    elif m == CRATE:
                        base = vec3(0.70, 0.52, 0.28) * ti.select(tv % 4.0 == 0.0, 0.62, 1.0) * (0.9 + 0.15 * hn)
                        if edge < 0.12:
                            base = vec3(0.30, 0.22, 0.14)
                    elif m == TORCH:
                        base = vec3(0.42, 0.30, 0.18)
                        if wl.y > 0.27:
                            base = vec3(1.0, 0.85, 0.5)
                            emit = vec3(1.0, 0.7, 0.3) * 3.0
                    elif m >= FIG0 and m < FIG0 + 4:
                        k = m - FIG0
                        base = ti.select(k == 0, vec3(0.85, 0.2, 0.2), ti.select(k == 1, vec3(0.2, 0.45, 0.9),
                                         ti.select(k == 2, vec3(0.95, 0.8, 0.2), vec3(0.25, 0.7, 0.35))))
                    base *= 0.74 + 0.26 * tm.smoothstep(0.0, 0.06, edge)     # block seams
                    occ = ao(p, n, lev, kind)
                    dif = ti.max(n.dot(sun), 0.0)
                    sh = 0.0
                    if dif > 0.0:
                        sh = shadow(p + n * 0.001 * lev, sun, lev, kind)
                    face = 1.0
                    if an.x > 0.5:
                        face = 0.8
                    elif an.z > 0.5:
                        face = 0.68
                    elif n.y < -0.5:
                        face = 0.5
                    lin = scol * dif * sh + (zen * 0.55 + hor * 0.45) * amb * face * (0.35 + 0.65 * occ)
                    col = base * lin + emit
                    fo = 1.0 - ti.exp(-t / cs * fogd)
                    col = col * (1.0 - fo) + hor * fo
                img[j, i, 0] = col.x
                img[j, i, 1] = col.y
                img[j, i, 2] = col.z
        return render

    K["render"] = {k: make(k) for k in K.get("kinds", (0, 1, 2))}


def grade(x, spec, f):
    ex = spec.get("exposure", 1.0)
    x = np.maximum(x * ex, 0)
    x = x * (1 + x / 6.0) / (1 + x)
    x = np.power(np.clip(x, 0, 1), 1 / 2.2)
    m_ = x.mean(-1, keepdims=True)
    x = np.clip(m_ + (x - m_) * spec.get("saturation", 1.15), 0, 1)
    h, w = x.shape[:2]
    yy, xx = np.ogrid[:h, :w]
    r2 = ((xx - w / 2) / (w / 2)) ** 2 * 0.7 + ((yy - h / 2) / (h / 2)) ** 2 * 0.5
    x *= (1 - spec.get("vignette", 0.18) * np.clip(r2, 0, 1.5))[..., None]
    return np.clip(x, 0, 1)


def look_basis(fw, roll=0.0):
    fw = np.array(fw, float)
    fw /= np.linalg.norm(fw)
    rt = np.cross(fw, [0, 1, 0]); rt /= np.linalg.norm(rt)
    up = np.cross(rt, fw)
    if roll:
        rt, up = rt * math.cos(roll) + up * math.sin(roll), up * math.cos(roll) - rt * math.sin(roll)
    return fw, rt, up


class Zoom:
    def __init__(self, spec):
        self.s = spec
        self.kind = SCENES[spec["scene"]]
        F = np.array(FIX[self.kind])
        self.F = F
        PR = np.zeros(32, np.float32)
        PR[0:3] = F
        sd = spec.get("sun", [0.45, 0.8, 0.35])
        PR[3:6] = sd
        PR[6:9] = spec.get("sun_color", [1.45, 1.3, 1.1])
        PR[9:12] = spec.get("zenith", [0.20, 0.42, 0.88])
        PR[12:15] = spec.get("horizon", [0.70, 0.82, 0.95])
        PR[15] = spec.get("fog", 0.004)
        PR[16] = spec.get("block", 1.0 / 27.0 if self.kind == 0 else 1.0)
        PR[17] = spec.get("ambient", 1.0)
        PR[18] = spec.get("shadow_reach", 1.0)
        K["PR"].from_numpy(PR)
        rw, rh = spec.get("render_res", [720, 1280])
        self.ss = spec.get("supersample", 2)
        self.rw, self.rh = rw * self.ss, rh * self.ss
        self.buf = np.zeros((self.rh, self.rw, 3), np.float32)
        self.P0 = np.array(spec["p0"], float)
        self.T = spec["period_s"]
        self.look = spec.get("look")              # fixed view direction; default: straight at F

    def camera(self, t):
        c = 9.0 ** (-(t % self.T) / self.T)
        p = self.F + (self.P0 - self.F) * c
        fw = np.array(self.look, float) if self.look else self.F - self.P0
        sw = self.s.get("sway", 0.0)
        ph = 2 * math.pi * t / self.T                       # sway with a whole number of cycles per period
        fw = fw / np.linalg.norm(fw)
        fw, rt, up = look_basis(fw, math.radians(sw) * math.sin(ph))
        return p, fw, rt, up, c

    def frame(self, f):
        t = f / FPS
        p, fw, rt, up, c = self.camera(t)
        tanf = math.tan(math.radians(self.s.get("fov_deg", 76)) / 2)
        K["render"][self.kind](self.buf, self.rw, self.rh, ti.math.vec3(*p), ti.math.vec3(*fw), ti.math.vec3(*rt),
                               ti.math.vec3(*up), tanf, float(c), float(t))
        ti.sync()
        x = self.buf
        if self.ss > 1:
            x = x.reshape(self.rh // self.ss, self.ss, self.rw // self.ss, self.ss, 3).mean((1, 3))
        x = grade(x, self.s, f)
        img = Image.fromarray((x * 255 + 0.5).astype(np.uint8)).resize((OW, OH), Image.LANCZOS)
        import r3hud
        if not hasattr(self, "hud"):
            self.hud = r3hud.Hud(self.s)
        return self.hud.draw(img, t, dict(cam=p, zone=None, spec=self.s))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--frames")
    ap.add_argument("--seconds", type=float)
    a = ap.parse_args()
    spec = json.load(open(a.spec))
    build((SCENES[spec["scene"]],))
    od = os.path.join(ROOT, spec.get("out_dir", "out/r3"))
    os.makedirs(od, exist_ok=True)
    vid = spec["id"]
    nf = int(round(spec["duration_s"] * FPS))
    z = Zoom(spec)
    if a.frames:
        for f in [int(x) for x in a.frames.split(",")]:
            t0 = time.time(); im = z.frame(f)
            im.save(f"{od}/{vid}_t{f:03d}.jpg", quality=88)
            print(f"frame {f} ({f / FPS:.2f} s): {time.time() - t0:.2f} s", flush=True)
        return
    if a.seconds:
        nf = int(a.seconds * FPS); vid += "_test"
    import r3audio
    t0 = time.time()
    wav = f"{od}/{vid}.wav"
    cues = r3audio.make(dict(spec, duration_s=nf / FPS), wav, nf)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}",
                           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "17",
                           "-maxrate", "12M", "-bufsize", "24M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                           "-ar", "48000", "-movflags", "+faststart", f"{od}/{vid}.mp4"], stdin=subprocess.PIPE)
    times = []
    for f in range(nf):
        t1 = time.time()
        im = z.frame(f)
        times.append(time.time() - t1)
        ff.stdin.write(im.tobytes())
        if f % 30 == 0:
            print(f"{vid} frame {f}/{nf} {times[-1]:.2f} s/frame", flush=True)
    ff.stdin.close(); ff.wait()
    rw, rh = spec.get("render_res", [720, 1280])
    meta = dict(spec, renderer="zoom3d", backend="taichi-metal", resolution=f"{OW}x{OH}", render_res=f"{rw}x{rh}",
                frames=nf, s_per_frame=round(float(np.mean(times)), 3), s_per_frame_max=round(float(np.max(times)), 3),
                render_s=round(time.time() - t0, 1), audio=cues)
    json.dump(meta, open(f"{od}/{vid}.json", "w"), indent=1)
    print(vid, "done", meta["s_per_frame"], "s/frame", flush=True)


if __name__ == "__main__":
    main()
