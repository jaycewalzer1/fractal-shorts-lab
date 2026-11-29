"""Deep Mandelbrot zoom renderer (perturbation), for zooms far past float64's ~1e-14 limit.

How it works
- One reference orbit Z_n is computed at high precision (gmpy2) for a single point: the nucleus of
  the mini-set the whole series ends on. Its orbit is periodic, so only Z_0..Z_p are stored, as float64
  (the Z values themselves are O(1), only their *differences* need the precision).
- Every pixel is iterated as a float64 delta dz from that orbit: dz' = 2 Z dz + dz^2 + dc, where dc is the
  pixel's offset from the reference (also float64; fine down to widths of ~1e-300).
- Rebasing (Zhuoran 2021): whenever |Z_m + dz| < |dz|, or the reference runs out, the pixel restarts
  against Z_0 with dz = Z_m + dz. This removes the classic perturbation glitches (pixels whose orbit
  passes close to 0 lose all precision relative to the reference) without a second reference.
- Skips (bilinear approximation, Heiland-Allen 2022): while a pixel's delta is tiny next to the reference,
  runs of 2^l iterations collapse to one linear map dz -> A dz + B dc, with validity radii at float64
  precision (eps = 2^-53), so skipped pixels match unskipped ones.
- Distance estimate: the derivative dz/dc rides along (through skips too), giving each pixel its distance
  to the set in pixels. Pixels on the set's edge are drawn in a light edge colour instead of per-pixel
  colour noise.
- Glitch detection: `validate` iterates random pixels directly at 1200-bit precision and compares them
  with the production kernel. Pixels away from the edge must match exactly; edge pixels (distance well
  under a pixel) are chaotic and no float64 method gets their exact count, so they are counted apart.

Target and path
- `find`: from a seed, bisect onto the edge of the set to the goal depth plus 12 digits (float64 bisection
  against a high-precision reference, re-referenced every ~13 digits), read the ladder of mini-sets that
  edge point sees, and take the one whose size is closest to 10^goal.
- Frame at depth x (doublings): width W0 * |S(x)|, S(x) = exp(L x / D), L = log(mini size), so the whole
  series also turns by the mini's angle and the very last frame is frame one mapped onto the mini.
  Centre = target + o(x) * W0 * S(x); `steer` picks o(x) for the first 10 decades so frames look away
  from big black interiors, and o glides back to the mini's framing over the last 3 decades.
- Every frame is a pure function of x, built from shared keyframes (one per doubling, cached). An
  episode is an x interval; the hand-off frame of episodes N and N+1 is the same x, so they match by
  construction. `chain` measures it on the renderer's PNGs and on the decoded raw mp4s.

Usage (from the repo root, in the project .venv: numba numpy pillow gmpy2)
  python3 render/deep.py find     specs/sp14_path.json        # target mini, written into the path spec
  python3 render/deep.py steer    specs/sp14_path.json        # centre offsets for the shallow part
  python3 render/deep.py sheet    specs/sp14_path.json 0 5 15 30   # low-res look at given depths (decades)
  python3 render/deep.py validate specs/sp14_path.json X      # kernel vs direct iteration at X doublings
  python3 render/deep.py stills   specs/sp14b.json ...        # first/last frame PNGs (raw, no overlay)
  python3 render/deep.py render   specs/sp14a.json            # out/deep/<id>_raw.mp4 and <id>.mp4 (overlay)
  python3 render/deep.py chain    specs/sp14a.json specs/sp14b.json ...   # hand-off diffs
"""
import sys, os, json, math, time, subprocess, wave
import numpy as np
import numba as nb
import gmpy2
from gmpy2 import mpc, mpfr
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUTD = os.path.join(ROOT, "out", "deep")
KW, KH = 1620, 2880          # keyframe size; set per path by set_kf (kf_scale x output size)
OW, OH = 1080, 1920
FPS = 30
PREC = 1200                   # bits, ~360 digits; plenty for 1e-110
gmpy2.get_context().precision = PREC
C0 = complex(-0.75, 0.0)      # opening frame centre (full set)
W0 = 3.0                      # opening frame width


def mpcx(s):
    """mpc from a [re, im] pair of decimal strings."""
    return mpc(mpfr(s[0]), mpfr(s[1]))


def mpstr(z, digits=None):
    d = digits or int(PREC * 0.30103) - 5
    return [gmpy2.mpfr(z.real).__format__(f".{d}e"), gmpy2.mpfr(z.imag).__format__(f".{d}e")]


# ---------- high precision helpers ----------
def nucleus(c, p, tol_rel=1e-30, steps=200):
    """Newton for z_p(c) = 0 at full precision."""
    for _ in range(steps):
        z, dz = mpc(0), mpc(0)
        for _ in range(p):
            dz = 2 * z * dz + 1
            z = z * z + c
            if abs(z) > 1e10:
                return None
        if dz == 0:
            return None
        s = z / dz
        c -= s
        if abs(s) < tol_rel:
            return c
    return None


def mini_size(c, p):
    """Size and orientation of the mini-set at nucleus c of period p (complex; mini ~ c + s*full_set)."""
    l, b, z = mpc(1), mpc(1), mpc(0)
    for _ in range(1, p):
        z = z * z + c
        l = 2 * z * l
        b = b + 1 / l
    return 1 / (b * l * l)


def ref_orbit(c, p):
    """Z_0..Z_p of the nucleus (Z_p ~ 0), as float64."""
    Z = np.zeros(p + 1, np.complex128)
    z = mpc(0)
    for n in range(1, p + 1):
        z = z * z + c
        Z[n] = complex(z)
    return Z


def ladder(c, N, smin):
    """Record minima of |z_n| along the orbit of c: candidate mini-set periods near c."""
    z, best, out = mpc(0), mpfr(1e9), []
    for n in range(1, N + 1):
        z = z * z + c
        a = abs(z)
        if a > 4:
            break
        if a < best:
            best = a
            if n >= smin:
                out.append(n)
    return out


# ---------- perturbation kernel ----------
@nb.njit(cache=True, fastmath=True)
def esc1(Zr, Zi, cx, cy, maxiter):
    """Smooth escape count of one point with offset (cx, cy) from the reference, -1 if it never escapes."""
    nref = Zr.shape[0]
    dx = 0.0
    dy = 0.0
    m = 0
    n = 0
    while n < maxiter:
        X = Zr[m]
        Y = Zi[m]
        tx = 2.0 * (X * dx - Y * dy) + dx * dx - dy * dy + cx
        ty = 2.0 * (X * dy + Y * dx) + 2.0 * dx * dy + cy
        dx = tx
        dy = ty
        m += 1
        n += 1
        zx = Zr[m] + dx
        zy = Zi[m] + dy
        r2 = zx * zx + zy * zy
        if r2 > 65536.0:
            return n + 1 - math.log(0.5 * math.log(r2)) / math.log(2.0) + math.log(math.log(256.0)) / math.log(2.0)
        if r2 < dx * dx + dy * dy or m == nref - 1:
            dx = zx
            dy = zy
            m = 0
    return -1.0


@nb.njit(parallel=True, cache=True, fastmath=True)
def pert(Zr, Zi, dcx, dcy, ux, uy, W, H, maxiter):
    out = np.empty((H, W), np.float32)
    for j in nb.prange(H):
        for i in range(W):
            a = i - W * 0.5
            b = j - H * 0.5
            out[j, i] = esc1(Zr, Zi, dcx + a * ux - b * uy, dcy + a * uy + b * ux, maxiter)
    return out


# ---------- bilinear approximation (skips long stretches where a pixel shadows the reference) ----------
@nb.njit(cache=True)
def build_bla(Zr, Zi, dcmax, eps):
    """Table of linear skips (after Heiland-Allen 2022). Level 0 entry j is the single step from reference
    index m = j + 1: dz -> A dz + B dc with A = 2 Z_m, B = 1, valid while |dz|^2 <= eps |A dz|, i.e.
    |dz| < R = eps |A|. Level l entry j covers 2^l steps from m = 1 + j 2^l, merged from two level l-1
    entries x then y: A = Ay Ax, B = Ay Bx + By, R = min(Rx, (Ry - |Bx| dcmax) / |Ax|).
    Returns flat arrays plus per-level offsets and counts."""
    M = Zr.shape[0] - 1                 # steps m = 1 .. M-1 end at index M (the reference's last point)
    n0 = M - 1
    nlev = 1
    while (1 << nlev) <= n0:
        nlev += 1
    offs = np.zeros(nlev + 1, np.int64)
    cnt = np.zeros(nlev, np.int64)
    c = n0
    for l in range(nlev):
        cnt[l] = c
        offs[l + 1] = offs[l] + c
        c = c // 2
    tot = offs[nlev]
    A = np.empty(tot, np.complex128)
    B = np.empty(tot, np.complex128)
    R = np.empty(tot, np.float64)
    for j in range(n0):
        m = j + 1
        a = 2.0 * complex(Zr[m], Zi[m])
        A[j] = a
        B[j] = 1.0
        R[j] = eps * abs(a)
    for l in range(1, nlev):
        o, op = offs[l], offs[l - 1]
        for j in range(cnt[l]):
            x, y = op + 2 * j, op + 2 * j + 1
            A[o + j] = A[y] * A[x]
            B[o + j] = A[y] * B[x] + B[y]
            ax = abs(A[x])
            ry = (R[y] - abs(B[x]) * dcmax) / ax if ax > 0 else 0.0
            R[o + j] = max(0.0, min(R[x], ry))
    return A, B, R * R, offs, cnt


@nb.njit(cache=True, fastmath=True)
def esc_bla(Zr, Zi, A, B, R2, offs, cnt, cx, cy, maxiter, ptol2=0.0):
    """esc1 plus skips: before each step, take the longest table entry that starts at this reference index
    and is valid for the current |dz|. Also carries the derivative D = dz/dc (D -> 2 z D + 1 per step,
    D -> A D + B per skip) for a distance estimate. Returns (smooth count, distance to the set); (-1, 0)
    for points that never escape."""
    nref = Zr.shape[0]
    nlev = cnt.shape[0]
    dx = 0.0
    dy = 0.0
    Dx = 0.0
    Dy = 0.0
    m = 0
    n = 0
    dc = complex(cx, cy)
    # periodicity check (Brent): an orbit that comes back to within sqrt(ptol2) of a saved point is
    # inside an attracting cycle. Only used on wide frames (ptol2 > 0), where z = Z + dz in float64 is
    # precise enough; it stops real bulbs from each costing the whole iteration budget.
    sx, sy, chk, lam = 1e9, 1e9, 8, 0
    while n < maxiter:
        skipped = False
        if m >= 1:
            jj = m - 1
            d2 = dx * dx + dy * dy
            for l in range(nlev - 1, 0, -1):
                step = 1 << l
                if jj % step != 0:
                    continue
                idx = jj >> l
                if idx >= cnt[l] or n + step > maxiter:
                    continue
                k = offs[l] + idx
                if d2 < R2[k]:
                    dz = A[k] * complex(dx, dy) + B[k] * dc
                    D = A[k] * complex(Dx, Dy) + B[k]
                    dx = dz.real
                    dy = dz.imag
                    Dx = D.real
                    Dy = D.imag
                    m += step
                    n += step
                    zx = Zr[m] + dx
                    zy = Zi[m] + dy
                    if zx * zx + zy * zy < dx * dx + dy * dy or m == nref - 1:
                        dx = zx
                        dy = zy
                        m = 0
                    skipped = True
                    break
        if skipped:
            continue
        X = Zr[m]
        Y = Zi[m]
        zx0 = X + dx
        zy0 = Y + dy
        nDx = 2.0 * (zx0 * Dx - zy0 * Dy) + 1.0
        Dy = 2.0 * (zx0 * Dy + zy0 * Dx)
        Dx = nDx
        tx = 2.0 * (X * dx - Y * dy) + dx * dx - dy * dy + cx
        ty = 2.0 * (X * dy + Y * dx) + 2.0 * dx * dy + cy
        dx = tx
        dy = ty
        m += 1
        n += 1
        zx = Zr[m] + dx
        zy = Zi[m] + dy
        r2 = zx * zx + zy * zy
        if r2 > 65536.0:
            nu = n + 1 - math.log(0.5 * math.log(r2)) / math.log(2.0) + math.log(math.log(256.0)) / math.log(2.0)
            r = math.sqrt(r2)
            de = r * math.log(r) / max(math.sqrt(Dx * Dx + Dy * Dy), 1e-300)
            return nu, de
        if ptol2 > 0.0:
            if (zx - sx) ** 2 + (zy - sy) ** 2 < ptol2:
                return -1.0, 0.0
            lam += 1
            if lam >= chk:
                sx, sy, lam, chk = zx, zy, 0, chk * 2
        if r2 < dx * dx + dy * dy or m == nref - 1:
            dx = zx
            dy = zy
            m = 0
    # out of budget: on wide frames real interiors were caught above, so this is a slow edge pixel (-2,
    # drawn in the edge colour); on deep frames it is treated as interior (-1, black)
    return (-2.0 if ptol2 > 0.0 else -1.0), 0.0


@nb.njit(parallel=True, cache=True, fastmath=True)
def pert_bla(Zr, Zi, A, B, R2, offs, cnt, dcx, dcy, ux, uy, W, H, maxiter, nre, nim, shallow, ptol2):
    """Escape counts and distance estimates in pixels (distance / |u|) for a W x H frame."""
    out = np.empty((H, W), np.float32)
    dist = np.zeros((H, W), np.float32)
    upx = math.sqrt(ux * ux + uy * uy)
    for jj in nb.prange(H):
        j = (jj * 7919) % H                            # scatter rows over threads: costly rows cluster together (H < 7919)
        for i in range(W):
            a = i - W * 0.5
            b = j - H * 0.5
            if shallow:
                # main cardioid and period-2 bulb, only while the frame is wide enough for float64 to tell
                x = nre + dcx + a * ux - b * uy
                y = nim + dcy + a * uy + b * ux
                q = (x - 0.25) ** 2 + y * y
                if q * (q + (x - 0.25)) < 0.25 * y * y or (x + 1.0) ** 2 + y * y < 0.0625:
                    out[j, i] = -1.0
                    continue
            nu, de = esc_bla(Zr, Zi, A, B, R2, offs, cnt, dcx + a * ux - b * uy, dcy + a * uy + b * ux, maxiter, ptol2)
            out[j, i] = nu
            dist[j, i] = min(de / upx, 1e6)
    return out, dist


def render_nu(Zr, Zi, dcen, u, W, H, maxiter, nuc=0j, eps=2.0 ** -53):
    """(escape counts, distance estimate in pixels) for a W x H frame centred dcen from the reference
    (nucleus nuc, float64 copy) with complex pixel step u."""
    dcmax = abs(dcen) + abs(u) * math.hypot(W, H) / 2
    A, B, R2, offs, cnt = build_bla(Zr, Zi, dcmax, eps)
    return pert_bla(Zr, Zi, A, B, R2, offs, cnt, dcen.real, dcen.imag, u.real, u.imag, W, H, maxiter,
                    nuc.real, nuc.imag, abs(u) * W > 1e-9, (1e-4 * abs(u)) ** 2 if abs(u) > 1e-11 else 0.0)


# ---------- the path ----------
class Path:
    """Everything that depends only on the target: reference orbit, scale and the steered centre.

    Frame at depth x (doublings): width W0 * |S(x)|, S(x) = exp(L x / D) with L = log(s) (so the picture
    also turns by arg(s) over the whole series and the last frame is frame one mapped onto the mini).
    Centre = T + o(x) * W0 * S(x): T is the target nucleus, o(x) the centre's offset from it in frame widths.
    o starts where the full set is centred and ends where the mini is framed the same way; in between it is
    steered (see `steer`) so the frame looks away from big black interiors."""

    def __init__(self, ps):
        global W0
        W0 = ps.get("w0", 3.0)          # opening frame width (wider = smaller set in frame one, less black early)
        self.ps = ps
        self.nuc = mpcx(ps["nucleus"])
        self.p = ps["period"]
        self.s = mini_size(self.nuc, self.p) * ps.get("end_frame_scale", 1.0)
        self.L = complex(gmpy2.log(self.s))                     # complex log: zoom + turn
        self.D = -self.L.real / math.log(2)                     # total doublings, start to the mini
        Z = ref_orbit(self.nuc, self.p)
        self.Zr, self.Zi = np.ascontiguousarray(Z.real), np.ascontiguousarray(Z.imag)
        self._mi = {}
        self.nuc64 = complex(self.nuc)
        self.o_start = complex((mpc(C0) - self.nuc) / W0)
        self.o_end = C0 / W0                                    # mini local coords: same framing as frame one
        pts = ps.get("offsets") or [[0.0, self.o_start.real, self.o_start.imag]]
        pts = [p for p in pts if p[0] < self.D - 1e-6] + [[self.D, self.o_end.real, self.o_end.imag]]
        if "glide_doublings" in ps:                             # hold the steered offset, then glide to the end
            last = pts[-2]
            pts.insert(-1, [self.D - ps["glide_doublings"], last[1], last[2]])
        self.ox = np.array([p[0] for p in pts])
        self.oz = np.array([complex(p[1], p[2]) for p in pts])

    def o(self, x):
        """Centre offset in frame widths: monotone cubic (Fritsch-Carlson) through the control points, per
        component, so pans ease in and out without overshoot."""
        xs, out = self.ox, 0j
        if x <= xs[0]:
            return complex(self.oz[0])
        if x >= xs[-1]:
            return complex(self.oz[-1])
        for comp, vals in ((1, self.oz.real), (1j, self.oz.imag)):
            h = np.diff(xs)
            dl = np.diff(vals) / h
            m = np.zeros(len(xs))
            for i in range(1, len(xs) - 1):
                if dl[i - 1] * dl[i] > 0:
                    m[i] = 3 * (h[i - 1] + h[i]) / ((2 * h[i] + h[i - 1]) / dl[i - 1] + (h[i] + 2 * h[i - 1]) / dl[i])
            i = int(np.searchsorted(xs, x, side="right")) - 1
            t = (x - xs[i]) / h[i]
            h00, h10, h01, h11 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t, -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
            out += comp * (h00 * vals[i] + h10 * h[i] * m[i] + h01 * vals[i + 1] + h11 * h[i] * m[i + 1])
        return out

    def S(self, x):
        return complex(np.exp(self.L * x / self.D))

    def frame(self, x):
        """Centre offset from the reference and the complex pixel step at depth x (keyframe grid). Both are
        plain float64: the offset is a fraction of the frame width, so no high precision is needed."""
        S = self.S(x)
        return self.o(x) * W0 * S, (W0 / KW) * S

    def maxiter(self, x):
        """Iteration budget at depth x. Escape times near the path grow with the periods of the minis it passes."""
        mi = self.ps.get("maxiter_table")
        if mi:
            xs, ys = zip(*mi)
            return int(np.interp(x, xs, ys))
        key = round(x, 6)
        if key not in self._mi:
            # probe a 72x128 version with a generous budget, then give the real frame 1.5x the slowest
            # escape seen plus headroom (unescaped pixels render black, so too low a budget shows up as black)
            dcen, u = self.frame(x)
            # shallow (under 1e5): real bulbs fill part of the frame and cost the full budget per pixel, so keep it
            # modest; deeper, skips make shadowing pixels cheap and a low cap paints the set's edge (and the
            # final mini) as a black blob, so allow 50 periods
            d = x * math.log10(2)
            big = int(5000 + 1500 * d) if d < 5 else int(50 * self.p + 20000)
            nu, _ = render_nu(self.Zr, self.Zi, dcen, u * (KW / 72), 72, 128, big, self.nuc64)
            e = nu[nu >= 0]
            wide = abs(u) > 1e-11                               # periodicity check active at keyframe resolution
            top = float(np.percentile(e, 99.5)) if wide and e.size else (float(e.max()) if e.size else 0.0)
            self._mi[key] = int(min(big, 1.5 * top + 2000)) if e.size else big
        return self._mi[key]

    def keyframe(self, k, cache=True):
        """(escape counts, distance in keyframe pixels) for keyframe k, cached on disk as one float32 array."""
        fn = os.path.join(OUTD, "kf", f"{self.ps['id']}_{KW}_w{W0:g}", f"k{k:04d}.npy")
        if cache and os.path.exists(fn):
            a = np.load(fn)
            return a[0], a[1]
        dcen, u = self.frame(k)
        nu, de = render_nu(self.Zr, self.Zi, dcen, u, KW, KH, self.maxiter(k), self.nuc64)
        if cache:
            os.makedirs(os.path.dirname(fn), exist_ok=True)
            np.save(fn, np.stack([nu, de]))
        return nu, de


# ---------- target search ----------
def orbit_of(c, T):
    """Orbit of an arbitrary point until it escapes (|z| > 1e3) or T steps, as float64; used as a
    perturbation reference for the edge search."""
    out = [0j]
    z = mpc(0)
    for _ in range(T):
        z = z * z + c
        out.append(complex(z))
        if abs(out[-1]) > 1e3:
            break
    Z = np.array(out, np.complex128)
    return np.ascontiguousarray(Z.real), np.ascontiguousarray(Z.imag)


def edge_point(c_out, c_in, digits, log=print):
    """Bisect the segment c_out -> c_in down to `digits` decimal places, staying on the escaping side.
    Each level does ~45 float64 bisection steps on offsets from a high-precision reference orbit at the
    current outside end (perturbation with rebasing), then re-references. Escape budget grows with depth."""
    while True:
        d = c_in - c_out
        lg = float(gmpy2.log10(abs(d)))
        if lg < -digits:
            return c_out
        T = int(4000 + 400 * max(0.0, -lg))
        Zr, Zi = orbit_of(c_out, T)
        dd = complex(d)
        lo, hi = 0.0, 1.0           # lo: escapes (outside), hi: does not escape within T
        for _ in range(45):
            mid = (lo + hi) / 2
            if esc1(Zr, Zi, (dd * mid).real, (dd * mid).imag, T) >= 0:
                lo = mid
            else:
                hi = mid
        c_out, c_in = c_out + d * mpfr(lo), c_out + d * mpfr(hi)
        log(f"  edge to 1e{lg:.1f}  (T={T})")


def find(ps_path):
    """Pick the target: slide from a seed onto the edge of the set to `goal` + 12 digits, read the ladder of
    mini-sets that edge point sees (record lows of |z_n|), and take the one whose size is closest to 10^goal.
    Depth grows roughly in proportion to period along such a ladder, so this keeps the period (and render
    cost) far lower than hopping mini-into-mini, where the period multiplies at every hop."""
    ps = json.load(open(ps_path))
    goal = ps["goal_log10"]
    t0 = time.time()
    c_out = mpcx([str(v) for v in ps["seed"]])
    c_in = mpcx([str(v) for v in ps.get("inside", [0.0, 0.0])])
    edge = edge_point(c_out, c_in, -goal + 12)
    print(f"edge found, {time.time() - t0:.0f}s", flush=True)
    T = ps.get("ladder_T", 200000)
    recs = ladder(edge, T, 2)
    print("ladder periods", recs[-30:], flush=True)
    cands = []
    for q in recs:
        if q < ps.get("min_period", 10):
            continue
        n2 = nucleus(edge, q, tol_rel=mpfr(10) ** (goal - 30))
        if n2 is None:
            continue
        s2 = mini_size(n2, q)
        lg = float(gmpy2.log10(abs(s2)))
        dist = float(gmpy2.log10(abs(n2 - edge) + mpfr(10) ** -400))
        cands.append(dict(period=q, log10_size=round(lg, 2), log10_dist=round(dist, 2), nuc=n2))
        print(f"  period {q}: size 1e{lg:.2f}, |nuc-edge| 1e{dist:.1f}", flush=True)
        if lg < goal - 8:
            break
    best = min(cands, key=lambda c: abs(c["log10_size"] - goal))
    ps.update(nucleus=mpstr(best["nuc"]), period=best["period"], log10_size=best["log10_size"],
              ladder=[{k: v for k, v in c.items() if k != "nuc"} for c in cands], edge=mpstr(edge, 140))
    json.dump(ps, open(ps_path, "w"), indent=1)
    print("target period", best["period"], "size 1e%.2f" % best["log10_size"], f"{time.time() - t0:.0f}s")


def steer(ps_path, dmax=10.0, step=0.125, lam=2.5, mu=0.1, n=60):
    """Choose the centre offsets o(x) for the shallow part of the path so frames avoid big black interiors.
    At each depth (every `step` decades up to `dmax`), one probe twice the frame size around the target gives
    the black share of every candidate frame position; a shortest-path pass picks the sequence that trades
    black against panning (lam * |change|^2) and drifting from the target (mu * |o|^2). Writes `offsets`."""
    ps = json.load(open(ps_path))
    set_kf(ps.get("kf_scale", 1.5))
    ps.pop("offsets", None)
    path = Path(ps)
    res = OH / OW
    grid = [complex(re, im) for re in np.linspace(-0.5, 0.5, 11) for im in np.linspace(-0.5 * res, 0.5 * res, 17)]
    decs = list(np.arange(step, dmax + 1e-9, step))
    costs = []
    for d in decs:
        x = d / math.log10(2)
        S = path.S(x)
        u = (W0 / n) * S                       # n probe pixels per frame width
        w, h = 2 * n, int(round(2 * n * res))
        nu, _ = render_nu(path.Zr, path.Zi, 0j, u, w, h, path.maxiter(x), path.nuc64)
        blk = (nu == -1).astype(np.float64)
        ii = np.pad(blk.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
        row = []
        for o in grid:
            c0, r0 = int(round(w / 2 + n * o.real - n / 2)), int(round(h / 2 + n * o.imag - n * res / 2))
            c1, r1 = c0 + n, r0 + int(round(n * res))
            c0, r0, c1, r1 = max(c0, 0), max(r0, 0), min(c1, w), min(r1, h)
            area = max((c1 - c0) * (r1 - r0), 1)
            row.append((ii[r1, c1] - ii[r0, c1] - ii[r1, c0] + ii[r0, c0]) / area)
        costs.append(np.array(row))
        print(f"  1e{d:.2f}: black at target-centred {row[len(grid) // 2]:.2f}, best {min(row):.2f}", flush=True)
    G = np.array(grid)
    acc = np.abs(G - path.o_start) ** 2 * lam + costs[0] + mu * np.abs(G) ** 2
    back = []
    for c in costs[1:]:
        trans = acc[None, :] + lam * np.abs(G[:, None] - G[None, :]) ** 2
        arg = trans.argmin(1)
        back.append(arg)
        acc = trans[np.arange(len(G)), arg] + c + mu * np.abs(G) ** 2
    j = int(acc.argmin())
    seq = [j]
    for arg in reversed(back):
        j = int(arg[j])
        seq.append(j)
    seq = seq[::-1]
    offs = [[0.0, path.o_start.real, path.o_start.imag]]
    for d, j, c in zip(decs, seq, costs):
        offs.append([round(d / math.log10(2), 4), round(G[j].real, 4), round(G[j].imag, 4)])
        print(f"  1e{d:.2f}: o = {G[j].real:+.2f}{G[j].imag:+.2f}i  black {c[j]:.2f}")
    ps["offsets"] = offs
    ps.setdefault("glide_doublings", round(3 / math.log10(2), 3))
    json.dump(ps, open(ps_path, "w"), indent=1)


def validate(ps_path, x, npix=24, seed=0):
    """Glitch check at depth x: the production kernel (perturbation + rebasing + skips) against direct
    iteration of the same pixels at full precision. A glitch shows up as a pixel far from the set's edge
    whose count is wrong. Pixels within a couple of pixels of the edge are chaotic: any float64 method
    (including a plain double render at shallow zoom) gets their exact count wrong, and they are drawn in
    the edge colour, so they are reported separately."""
    ps = json.load(open(ps_path))
    set_kf(ps.get("kf_scale", 1.5))
    path = Path(ps)
    dcen, u = path.frame(x)
    rng = np.random.default_rng(seed)
    mi = path.maxiter(x)
    cen = path.nuc + mpc(dcen)
    um = mpc(u)
    dcmax = abs(dcen) + abs(u) * math.hypot(KW, KH) / 2
    A, B, R2, offs, cnt = build_bla(path.Zr, path.Zi, dcmax, 2.0 ** -53)
    rows, bad_far, bad_edge, ok = [], 0, 0, 0
    for _ in range(npix):
        a, b = rng.uniform(-KW / 2, KW / 2), rng.uniform(-KH / 2, KH / 2)
        dc = dcen + complex(a, b) * u
        v1, de = esc_bla(path.Zr, path.Zi, A, B, R2, offs, cnt, dc.real, dc.imag, mi)
        de_px = de / abs(u)
        c = cen + mpc(a, b) * um
        z, v2 = mpc(0), -1.0
        for n in range(1, mi + 1):
            z = z * z + c
            r2 = float(abs(z)) ** 2
            if r2 > 65536.0:
                v2 = n + 1 - math.log(0.5 * math.log(r2)) / math.log(2.0) + math.log(math.log(256.0)) / math.log(2.0)
                break
        good = (v1 < 0 and v2 < 0) or (v1 >= 0 and v2 >= 0 and abs(v1 - v2) < 0.01)
        if good:
            ok += 1
        elif de_px < 2 or v1 < 0 or v2 < 0:
            bad_edge += 1
        else:
            bad_far += 1
        rows.append((round(v1, 3), round(v2, 3), round(min(de_px, 999.0), 2)))
    return dict(x=x, log10_zoom=round(x * math.log10(2), 2), maxiter=mi, pixels=npix, exact=ok,
                wrong_near_edge=bad_edge, wrong_far_from_edge=bad_far, rows=rows)


# ---------- colour ----------
PAL = {
    # bright, no stop near black, so only the interior reads as black (features/extract.py: lum < 0.04)
    # no cream stop: the set's edge is drawn cream (EDGE), so the bands stay saturated against it
    "deep_sky": [(255, 190, 70), (232, 84, 96), (120, 60, 170), (40, 110, 210), (60, 190, 225), (255, 140, 90)],
}


def lut(name, n=2048):
    pts = np.array(PAL[name] + [PAL[name][0]], float) / 255
    xs = np.linspace(0, 1, len(pts))
    t = np.linspace(0, 1, n, endpoint=False)
    return (np.stack([np.interp(t, xs, pts[:, k]) for k in range(3)], 1) * 255).astype(np.uint8)


EDGE = np.array([255, 246, 228], np.float32)        # colour of the set's edge (thin filaments, dense dust)


def colorize(nu, L, dens, phase, power=0.75, de=None, glow=1.5):
    # power map between zoom.py's sqrt and linear: shallow frames (escape counts 0-100) get the same
    # few bands as the shallow renders, deep frames (counts in the thousands) still get several cycles
    v = np.log(np.maximum(nu, 1.0)) if power == 0 else np.maximum(nu, 0) ** power   # power 0 = log
    idx = ((v * dens + phase) % 1.0 * len(L)).astype(np.int32) % len(L)
    img = L[idx]
    if de is not None:
        # distance estimate: pixels within ~glow pixels of the set fade to the edge colour, so filaments read
        # as clean bright lines and dense regions as soft light, instead of per-pixel colour noise
        t = np.sqrt(np.clip(de / glow, 0, 1))[..., None]
        img = (img * t + EDGE * (1 - t)).astype(np.uint8)
    img[nu == -2] = EDGE.astype(np.uint8)
    img[nu == -1] = 0
    return img


# ---------- frames ----------
MASK = None


def _mask():
    global MASK
    if MASK is None:
        e = 48
        ramp = np.minimum(np.arange(KW), np.arange(KW)[::-1])[None, :]
        rampy = np.minimum(np.arange(KH), np.arange(KH)[::-1])[:, None]
        MASK = Image.fromarray((np.clip(np.minimum(ramp, rampy) / e, 0, 1) * 255).astype(np.uint8))
    return MASK


class Frames:
    def __init__(self, path, spec):
        self.path = path
        ps = path.ps                                          # colour lives on the path, so hand-offs match
        self.L = lut(ps.get("palette", "deep_sky"))
        self.dens, self.phase, self.power = ps.get("color_density", 0.05), ps.get("color_phase", 0.0), ps.get("color_power", 0.75)
        self.glow = ps.get("glow_px", 1.5)
        self.cache = {}

    def img(self, k):
        if k not in self.cache:
            if len(self.cache) > 4:
                self.cache.pop(min(self.cache))
            nu, de = self.path.keyframe(k)
            self.cache[k] = Image.fromarray(colorize(nu, self.L, self.dens, self.phase, self.power, de=de, glow=self.glow))
        return self.cache[k]

    def at(self, x):
        """Output frame at depth x doublings: keyframe floor(x) zoomed in, the sharper next keyframe pasted
        over the centre. The frame for a given x is the same whichever episode asks for it."""
        k = int(math.floor(x + 1e-9))
        fr = self.warp(self.img(k), x, k, Image.BICUBIC)
        fr.paste(self.warp(self.img(k + 1), x, k + 1, Image.BILINEAR), (0, 0), self.warp(_mask(), x, k + 1, Image.BILINEAR))
        return fr.resize((OW, OH), Image.LANCZOS)

    def warp(self, img, x, k, resample):
        """Frame pixel q (relative to the centre) samples keyframe-k pixel KW (o(x) rho - o(k)) + rho q,
        rho = S(x) / S(k): the exact similarity between the two frames."""
        p = self.path
        r = p.S(x) / p.S(k)
        off = KW * (p.o(x) * r - p.o(k))
        a, b, d, e2 = r.real, -r.imag, r.imag, r.real
        cx = KW / 2 + off.real - a * KW / 2 - b * KH / 2
        cy = KH / 2 + off.imag - d * KW / 2 - e2 * KH / 2
        return img.transform((KW, KH), Image.AFFINE, (a, b, cx, d, e2, cy), resample=resample)


# ---------- overlay (stand-in until render/post.py has counter and end-card modes) ----------
FONT_B = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_M = "/System/Library/Fonts/SFNSMono.ttf"
SUP = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def _font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def shadow_text(d, xy, s, font, fill=(255, 255, 255), anchor="la"):
    x, y = xy
    for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3), (-2, -2), (2, 2), (-2, 2), (2, -2), (0, 5)):
        d.text((x + dx, y + dy), s, font=font, fill=(0, 0, 0), anchor=anchor)
    d.text((x, y), s, font=font, fill=fill, anchor=anchor)


SAFE_R = int(OW * 0.86)       # Shorts UI: keep text left of 86% of the width ...
SAFE_B = int(OH * 0.78)       # ... and above 78% of the height
LEFT = 64


def fit(d, s, path, size, maxw):
    f = _font(path, size)
    while d.textlength(s, font=f) > maxw and size > 30:
        size -= 2
        f = _font(path, size)
    return f


def power10(d, xy, mant, e, size, fill=(255, 255, 255), card=None):
    """Draw 'm.mm × 10^e' (or '10^e' when mant is None) with a raised exponent. Returns the right edge."""
    x, y = xy
    f, fe = _font(FONT_B, size), _font(FONT_B, int(size * 0.58))
    base = f"{mant} × 10" if mant else "10"
    draw = (lambda p, s, ft: card.text(p, s, font=ft, fill=fill)) if card else (lambda p, s, ft: shadow_text(d, p, s, ft, fill))
    draw((x, y), base, f)
    w = d.textlength(base, font=f)
    draw((x + w + 4, y - int(size * 0.18)), str(e), fe)
    return x + w + 4 + d.textlength(str(e), font=fe)


def overlay(img, spec, x, t, dur):
    """Stand-in for render/post.py's caption / counter / end-card modes (not merged when this was built).
    Caption from frame one, running total depth (zoom factor since day 1's opening frame), end card
    "tomorrow: 10^N" over the last 1.5 s. Everything sits inside the Shorts safe area."""
    d = ImageDraw.Draw(img)
    maxw = SAFE_R - LEFT - 16
    cap = fit(d, spec["caption"], FONT_B, 70, maxw)
    shadow_text(d, (LEFT, 210), spec["caption"], cap)
    mono = _font(FONT_M, 42)
    shadow_text(d, (LEFT, 320), "total depth", mono)
    lg = x * math.log10(2)
    if lg < 3:
        shadow_text(d, (LEFT, 372), f"{10 ** lg:,.0f}×", _font(FONT_B, 104))
    else:
        e = int(math.floor(lg + 1e-9))
        power10(d, (LEFT, 372), f"{10 ** (lg - e):.2f}", e, 104)
    shadow_text(d, (LEFT, 500), f"day {spec['day']}", mono)
    if t > dur - 1.5:
        a = min(1.0, (t - (dur - 1.5)) / 0.3)
        card = Image.new("RGBA", img.size, (0, 0, 0, 0))
        cd = ImageDraw.Draw(card)
        y0 = int(OH * 0.42)
        cd.rounded_rectangle((LEFT - 16, y0, SAFE_R - 8, y0 + 290), radius=28, fill=(12, 10, 24, int(215 * a)))
        cd.text((LEFT + 24, y0 + 36), "tomorrow:", font=_font(FONT_B, 70), fill=(255, 255, 255, int(255 * a)))
        power10(cd, (LEFT + 24, y0 + 136), None, spec["tomorrow_log10"], 118, fill=(255, 214, 110, int(255 * a)), card=cd)
        img = Image.alpha_composite(img.convert("RGBA"), card).convert("RGB")
    return img


# ---------- audio ----------
def audio(path, dur, ep_index, sr=48000):
    """Music bed is zoom.py's `riser` (the arp style is banned), pitched a semitone lower each day, with a
    soft low chime under the end card. Exactly round(dur * sr) samples, 30 ms fades at both ends."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import zoom
    bed = path + ".bed.wav"
    zoom.make_audio(bed, dur, semitones=-ep_index, rate=1.0, style="riser", sr=sr)
    with wave.open(bed) as w:
        sig = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32767
    trash(bed)
    n = int(round(dur * sr))
    sig = np.pad(sig, (0, max(0, n - len(sig))))[:n]
    sig /= max(np.abs(sig).max(), 1e-9)
    t = np.arange(n) / sr
    tc = t - (dur - 1.5)
    on = tc > 0
    chime = np.zeros(n)
    for f, a in ((220.0, 1.0), (330.0, 0.5), (440.0, 0.3)):
        chime[on] += a * np.sin(2 * np.pi * f * tc[on]) * np.exp(-2.5 * tc[on])
    sig = 0.75 * sig + 0.45 * chime
    sig /= np.abs(sig).max()
    fade = int(0.03 * sr)
    sig[:fade] *= np.linspace(0, 1, fade)
    sig[-fade:] *= np.linspace(1, 0, fade)
    pcm = (sig * 0.6 * 32767).astype(np.int16)          # peak about -4.4 dBFS
    with wave.open(path, "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def stream_durations(mp4):
    """ffprobe duration of each stream, so audio can be checked to end with the video."""
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "json", mp4],
                         capture_output=True, text=True).stdout
    return {s["codec_type"]: float(s["duration"]) for s in json.loads(out)["streams"]}


def remux(spec_path):
    """Rebuild the audio of an already rendered episode (raw and finished) without touching the video:
    new bed, trimmed to the video stream's exact length."""
    spec = json.load(open(spec_path))
    vid = spec["id"]
    for mp4 in (os.path.join(OUTD, f"{vid}_raw.mp4"), os.path.join(OUTD, f"{vid}.mp4")):
        if not os.path.exists(mp4):
            continue
        vdur = stream_durations(mp4)["video"]
        wav = os.path.join(OUTD, f"{vid}_remux.wav")
        audio(wav, vdur, spec["day"] - 1)
        tmp = mp4.replace(".mp4", ".remux.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp4, "-i", wav, "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-t", f"{vdur:.6f}", "-movflags", "+faststart", tmp],
                       check=True)
        trash(mp4)
        os.replace(tmp, mp4)
        trash(wav)
        print(mp4, stream_durations(mp4))


# ---------- episodes ----------
def set_kf(scale):
    """Keyframe size as a multiple of the output size. zoom.py uses 1.5; deep keyframes cost 50-100x more
    per pixel, so the sp14 path uses less. Part of the path, so every episode uses the same keyframes."""
    global KW, KH, MASK
    KW, KH = int(round(OW * scale / 2)) * 2, int(round(OH * scale / 2)) * 2
    MASK = None


def load(spec_path):
    spec = json.load(open(spec_path))
    ps = json.load(open(os.path.join(ROOT, spec["path_spec"])))
    set_kf(ps.get("kf_scale", 1.5))
    path = Path(ps)
    if spec["x_end"] == "end":
        spec["x_end"] = path.D                                  # last episode ends on the mini itself
    return spec, ps, path


def xs_of(spec, path):
    nf = int(round(spec["duration_s"] * FPS))
    xa, xb = spec["x_start"], spec["x_end"]
    return [xa + (xb - xa) * f / (nf - 1) for f in range(nf)]


def stills(spec_path):
    spec, ps, path = load(spec_path)
    fr = Frames(path, spec)
    os.makedirs(OUTD, exist_ok=True)
    res = {}
    for tag, x in (("first", spec["x_start"]), ("last", spec["x_end"])):
        im = fr.at(x)
        fn = os.path.join(OUTD, f"{spec['id']}_{tag}.png")
        im.save(fn)
        a = np.asarray(im, np.float32) / 255
        lum = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
        res[tag] = dict(x=x, black_frac=round(float((lum < 0.04).mean()), 3), png=fn)
    print(spec["id"], json.dumps(res))
    return res


def render(spec_path):
    spec, ps, path = load(spec_path)
    fr = Frames(path, spec)
    os.makedirs(OUTD, exist_ok=True)
    vid, dur = spec["id"], spec["duration_s"]
    xs = xs_of(spec, path)
    t0 = time.time()
    # keyframes first (parallel inside numba), so a crash leaves a resumable cache
    for k in range(int(math.floor(xs[0])), int(math.floor(xs[-1])) + 2):
        path.keyframe(k)
    print(vid, "keyframes", round(time.time() - t0, 1), "s", flush=True)
    wav = os.path.join(OUTD, f"{vid}.wav")
    audio(wav, dur, spec["day"] - 1)
    raw = os.path.join(OUTD, f"{vid}_raw.mp4")
    fin = os.path.join(OUTD, f"{vid}.mp4")
    enc = lambda out: subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}", "-r", str(FPS),
         "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-maxrate", "12M", "-bufsize", "24M",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    fr_raw, fr_fin = enc(raw), enc(fin)
    zl = []
    for f, x in enumerate(xs):
        im = fr.at(x)
        fr_raw.stdin.write(im.tobytes())
        if f in (0, len(xs) - 1):
            im.save(os.path.join(OUTD, f"{vid}_{'first' if f == 0 else 'last'}.png"))
        fin_im = overlay(im, spec, x, f / FPS, dur)
        fr_fin.stdin.write(fin_im.tobytes())
        if f in (0, len(xs) // 2, len(xs) - 1):
            fin_im.save(os.path.join(OUTD, f"{vid}_f{f:03d}.jpg"), quality=88)
        zl.append(round(x * math.log10(2), 4))
    for p in (fr_raw, fr_fin):
        p.stdin.close(); p.wait()
    meta = dict(spec, render_s=round(time.time() - t0, 1), frame_zoom_log10=zl, zoom_start_log10=zl[0], zoom_end_log10=zl[-1],
                target_period=path.p, target_log10_size=ps.get("log10_size"), renderer="render/deep.py (perturbation, rebasing)")
    json.dump(meta, open(os.path.join(OUTD, f"{vid}.json"), "w"), indent=1)
    trash(wav)
    remux(spec_path)                                            # riser bed, audio trimmed to the video's length
    print(vid, "done", meta["render_s"], "s", flush=True)
    return meta


def sheet(ps_path, xs, w=216, h=384, spec=None):
    """Low-res look at the path: one tile per depth (in decimal orders of magnitude), with black share,
    escape-count range and render time printed. Writes out/deep/<id>_sheet.jpg."""
    ps = json.load(open(ps_path))
    path = Path(ps)
    spec = spec or {}
    L = lut(ps.get("palette", "deep_sky"))
    tiles = []
    for d in xs:
        x = d / math.log10(2)
        dcen, u = path.frame(x)
        u2 = u * KW / w
        t = time.time()
        nu, de = render_nu(path.Zr, path.Zi, dcen, u2, w, h, path.maxiter(x), path.nuc64)
        dt = time.time() - t
        img = colorize(nu, L, ps.get("color_density", 0.05), ps.get("color_phase", 0.0), ps.get("color_power", 0.75),
                       de=de if ps.get("glow_px", 1.5) else None, glow=ps.get("glow_px", 1.5))
        a = img.astype(np.float32) / 255
        lum = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
        e = nu[nu >= 0]
        print(f"1e{d:g}: black {float((lum < 0.04).mean()):.3f}  interior {float((nu < 0).mean()):.3f}  "
              f"nu {np.percentile(e, 5) if e.size else 0:.0f}-{np.percentile(e, 95) if e.size else 0:.0f}  "
              f"maxiter {path.maxiter(x)}  {dt:.1f}s", flush=True)
        im = Image.fromarray(img)
        ImageDraw.Draw(im).text((6, 6), f"1e{d:g}", fill=(255, 255, 255))
        tiles.append(im)
    cols = min(8, len(tiles))
    rows = (len(tiles) + cols - 1) // cols
    sh = Image.new("RGB", (cols * w, rows * h))
    for i, im in enumerate(tiles):
        sh.paste(im, ((i % cols) * w, (i // cols) * h))
    os.makedirs(OUTD, exist_ok=True)
    fn = os.path.join(OUTD, f"{ps['id']}_sheet.jpg")
    sh.save(fn, quality=88)
    print(fn)


def trash(p):
    """Move to the macOS Trash instead of deleting."""
    if os.path.exists(p):
        subprocess.run(["osascript", "-e", f'tell application "Finder" to delete POSIX file "{os.path.abspath(p)}"'],
                       capture_output=True)


def decode_frame(mp4, which):
    """First or last decoded frame of an mp4 as float array."""
    args = ["ffmpeg", "-loglevel", "error"]
    if which == "last":
        args += ["-sseof", "-0.5"]
    args += ["-i", mp4, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    b = subprocess.run(args, capture_output=True).stdout
    n = OW * OH * 3
    k = (len(b) // n) - 1 if which == "last" else 0
    return np.frombuffer(b[k * n:(k + 1) * n], np.uint8).reshape(OH, OW, 3).astype(np.float32)


def chain(spec_paths):
    """Hand-off check, before any overlay: |last frame of N - first frame of N+1| mean / 255.
    `png` compares the renderer's own frames (lossless); `mp4` compares the decoded raw videos where both exist."""
    specs = [json.load(open(p)) for p in spec_paths]
    out = []
    for a, b in zip(specs, specs[1:]):
        r = dict(pair=f"{a['id']}->{b['id']}", x_a_end=a["x_end"], x_b_start=b["x_start"])
        pa, pb = os.path.join(OUTD, f"{a['id']}_last.png"), os.path.join(OUTD, f"{b['id']}_first.png")
        if os.path.exists(pa) and os.path.exists(pb):
            A, B = np.asarray(Image.open(pa), np.float32), np.asarray(Image.open(pb), np.float32)
            r["png_mean_abs_diff"] = round(float(np.abs(A - B).mean() / 255), 6)
            r["png_max_abs_diff"] = int(np.abs(A - B).max())
        ma, mb = os.path.join(OUTD, f"{a['id']}_raw.mp4"), os.path.join(OUTD, f"{b['id']}_raw.mp4")
        if os.path.exists(ma) and os.path.exists(mb):
            r["mp4_mean_abs_diff"] = round(float(np.abs(decode_frame(ma, "last") - decode_frame(mb, "first")).mean() / 255), 6)
        out.append(r)
        print(json.dumps(r))
    return out


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "find":
        find(args[0])
    elif cmd == "stills":
        for a in args:
            stills(a)
    elif cmd == "render":
        for a in args:
            render(a)
    elif cmd == "chain":
        chain(args)
    elif cmd == "remux":
        for a in args:
            remux(a)
    elif cmd == "steer":
        steer(args[0])
    elif cmd == "sheet":
        sheet(args[0], [float(a) for a in args[1:]])
    elif cmd == "validate":
        print(json.dumps(validate(args[0], float(args[1]))))
