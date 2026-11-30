"""Recreation: balls eat a honeycomb wall outward from a hole in the middle.

Reference (what our viewers watch, notes/audience_watch.md): Virtual Lab's "This time, the Galaxy version"
(7NSBDxAcofI, 15 s) and "new version" (JXC7h6kY-eQ, 15 s). One ball starts in a small hole in a wall of
hexagonal bricks coloured in bands. Every brick a ball touches breaks and turns into another ball, so the
hole grows slowly, then all at once, until the screen is nothing but balls. Each break is a soft pop whose
pitch follows the band, so the sound climbs as the hole grows.

Our own code, colours and sound. Variants: galaxy, rainbow (the two references) and mandel (the wall is
coloured by the Mandelbrot set's escape bands and the hole is the set itself).

Usage: python3 render/recreate/eat.py <variant> [--sim] [--still T]
"""
import sys, os, math, json, wave, subprocess
import numpy as np
import numba as nb

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W, H, FPS, SUB = 1080, 1920, 60, 3
DUR = 15.16
PITCH = 14.0                      # brick centre spacing (the reference is ~9.4 px at 720 wide)
RS = PITCH * math.sqrt(3) / 2     # row spacing
RB = 6.6                          # ball radius
BG = np.array([4, 4, 8], np.uint8)

GALAXY_BALLS = [(255, 255, 255), (255, 92, 190), (86, 110, 255), (160, 100, 255), (60, 205, 235), (205, 185, 255), (120, 80, 220)]
VARIANTS = {
    "galaxy": dict(bands=[(236, 132, 44), (40, 150, 84), (190, 160, 40), (196, 44, 40), (52, 150, 60), (214, 104, 70), (22, 124, 120), (186, 150, 44), (150, 40, 34), (40, 130, 84)],
                   edges=[0.075, 0.125, 0.215, 0.33, 0.445, 0.555, 0.67, 0.80, 0.94, 1.1], field="eye", balls="galaxy", speed=250, hole=0.047),
    "rainbow": dict(bands=[(28, 80, 190), (20, 140, 170), (30, 150, 90), (120, 170, 50), (190, 180, 50), (220, 130, 40), (205, 50, 40), (200, 60, 130), (130, 50, 170), (80, 50, 160)],
                    edges=[0.11, 0.17, 0.24, 0.31, 0.39, 0.48, 0.58, 0.70, 0.84, 1.0], field="squircle", balls="band", speed=250, hole=0.047),
    "mandel": dict(bands=[(28, 80, 190), (20, 140, 170), (30, 150, 90), (120, 170, 50), (190, 180, 50), (220, 130, 40), (205, 50, 40), (200, 60, 130), (130, 50, 170), (80, 50, 160)],
                   edges=None, field="mandel", balls="band", speed=250, hole=None, start_balls=8),
}


def lattice():
    nr, nc = int(H / RS) + 3, int(W / PITCH) + 3
    r = np.arange(nr)[:, None]; c = np.arange(nc)[None, :]
    cx = (c - 1) * PITCH + (r % 2) * PITCH / 2 + 0 * r
    cy = (r - 1) * RS + 0 * c
    return cx.astype(np.float64), cy.astype(np.float64)


def mandel_nu(x, y, maxiter=400):
    """Smooth escape count for the Mandelbrot set stood on end (real axis up the screen), set = -1."""
    scale = 2.75 / (0.60 * H)                                   # the set spans 60% of the height
    c = (-(y - 0.56 * H) * scale - 0.72) + 1j * ((x - W / 2) * scale)
    z = np.zeros_like(c); nu = np.full(c.shape, -1.0); live = np.ones(c.shape, bool)
    for n in range(maxiter):
        z[live] = z[live] ** 2 + c[live]
        esc = live & (np.abs(z) > 64)
        nu[esc] = n + 1 - np.log2(np.log(np.abs(z[esc])) / math.log(64))
        live &= ~esc
    return nu


def band_field(v, cx, cy):
    """Band index per brick (-1 = no brick: the starting hole)."""
    x, y = (cx - W / 2) / W, (cy - H / 2) / W
    th = np.arctan2(y, x)
    if v["field"] == "mandel":
        nu = mandel_nu(cx, cy)
        k = np.floor(np.log2(np.maximum(nu, 0.5)) * 2.4 + 1.0).astype(int)   # thin bands near the set, wide ones far out
        k = np.clip(k.max() - k, 0, None)                                     # count outward from the set
        k = np.where(nu < 0, -1, k % len(v["bands"]))
        return k, nu
    if v["field"] == "eye":
        f = np.hypot(x, y / 1.32) * (1 + 0.10 * np.cos(2 * th) + 0.025 * np.sin(3 * th + 1.0))
    else:
        p = 3.2
        f = (np.abs(x) ** p + np.abs(y / 1.12) ** p) ** (1 / p) * (1 + 0.055 * np.sin(3 * th + 0.6) + 0.03 * np.sin(5 * th))
    k = np.searchsorted(np.array(v["edges"]), f)
    k = np.minimum(k, len(v["bands"]) - 1)
    return np.where(f < v["hole"], -1, k), f


def build_wall(band, cx, cy, colors):
    """Wall picture and the brick id under every pixel. A brick is an outlined hexagon with a darker inner ring."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    best = np.full((H, W), 1e9, np.float32); bid = np.zeros((H, W), np.int32); bu = np.zeros((H, W), np.float32)
    nr, nc = cx.shape
    r0 = np.round(yy / RS + 1).astype(int)
    for dr in (-1, 0, 1):
        r = np.clip(r0 + dr, 0, nr - 1)
        c0 = np.round((xx - (r % 2) * PITCH / 2) / PITCH + 1).astype(int)
        for dc in (-1, 0, 1):
            c = np.clip(c0 + dc, 0, nc - 1)
            dx, dy = np.abs(xx - cx[r, c]), np.abs(yy - cy[r, c])
            hd = np.maximum(dx, 0.5 * dx + (math.sqrt(3) / 2) * dy)          # hexagonal distance (pointy-top)
            m = hd < best
            best[m] = hd[m]; bid[m] = (r * nc + c)[m]
    u = best / (PITCH / 2)
    shade = np.where(u > 0.90, 0.10, np.where(u > 0.66, 1.0, np.where(u > 0.44, 0.42, 0.86))).astype(np.float32)
    col = np.array(colors, np.float32)[np.maximum(band.ravel(), 0)][bid]
    return np.clip(col * shade[..., None], 0, 255).astype(np.uint8), bid


@nb.njit(cache=True)
def step(x, y, vx, vy, n, alive, band, cx, cy, dt, hit_r, t, ev_t, ev_b, ev_x, ev_y, ne, seed_state, speed):
    nr, nc = cx.shape
    n0 = n
    for i in range(n0):
        x[i] += vx[i] * dt; y[i] += vy[i] * dt
        if x[i] < RB: x[i] = RB; vx[i] = abs(vx[i])
        if x[i] > W - RB: x[i] = W - RB; vx[i] = -abs(vx[i])
        if y[i] < RB: y[i] = RB; vy[i] = abs(vy[i])
        if y[i] > H - RB: y[i] = H - RB; vy[i] = -abs(vy[i])
        r0 = int(round(y[i] / RS + 1))
        bd, br, bc = 1e9, -1, -1
        for r in range(max(r0 - 1, 0), min(r0 + 2, nr)):
            c0 = int(round((x[i] - (r % 2) * PITCH / 2) / PITCH + 1))
            for c in range(max(c0 - 1, 0), min(c0 + 2, nc)):
                if alive[r, c]:
                    d = math.hypot(x[i] - cx[r, c], y[i] - cy[r, c])
                    if d < bd: bd, br, bc = d, r, c
        if br >= 0 and bd < hit_r:
            alive[br, bc] = False
            nx, ny = (x[i] - cx[br, bc]) / max(bd, 1e-6), (y[i] - cy[br, bc]) / max(bd, 1e-6)
            dot = vx[i] * nx + vy[i] * ny
            if dot < 0:
                vx[i] -= 2 * dot * nx; vy[i] -= 2 * dot * ny
            if ne[0] < ev_t.shape[0]:
                ev_t[ne[0]] = t; ev_b[ne[0]] = band[br, bc]; ev_x[ne[0]] = cx[br, bc]; ev_y[ne[0]] = cy[br, bc]; ne[0] += 1
            if n < x.shape[0]:
                # the broken brick becomes a ball that flies back into the hole, within 70 degrees of the wall normal
                seed_state[0] = (seed_state[0] * 1103515245 + 12345) & 0x7fffffff
                a = math.atan2(ny, nx) + ((seed_state[0] / 0x7fffffff) - 0.5) * 2.4
                seed_state[0] = (seed_state[0] * 1103515245 + 12345) & 0x7fffffff
                s = speed * (0.85 + 0.3 * seed_state[0] / 0x7fffffff)
                x[n] = x[i]; y[n] = y[i]; vx[n] = s * math.cos(a); vy[n] = s * math.sin(a)
                n += 1
    return n


@nb.njit(parallel=True, cache=True)
def paint_wall(out, wall, bid, alive_flat, bg):
    for j in nb.prange(H):
        for i in range(W):
            if alive_flat[bid[j, i]]:
                out[j, i, 0] = wall[j, i, 0]; out[j, i, 1] = wall[j, i, 1]; out[j, i, 2] = wall[j, i, 2]
            else:
                out[j, i, 0] = bg[0]; out[j, i, 1] = bg[1]; out[j, i, 2] = bg[2]


@nb.njit(cache=True)
def paint_discs(out, x, y, col, n, rad, fade):
    R = int(rad) + 2
    for k in range(n):
        f = fade[k]
        if f <= 0: continue
        xi, yi = int(round(x[k])), int(round(y[k]))
        for dy in range(-R, R + 1):
            py = yi + dy
            if py < 0 or py >= H: continue
            for dx in range(-R, R + 1):
                px = xi + dx
                if px < 0 or px >= W: continue
                a = rad + 0.5 - math.hypot(px - x[k], py - y[k])
                if a <= 0: continue
                if a > 1: a = 1.0
                a *= f
                rim = 0.78 if rad > 3 and math.hypot(px - x[k], py - y[k]) > rad - 1.3 else 1.0   # thin darker rim so balls read apart
                for ch in range(3):
                    out[py, px, ch] = np.uint8(out[py, px, ch] * (1 - a) + col[k, ch] * rim * a)


def pops(ev_t, ev_b, nb_bands, dur, sr=48000):
    """One soft pop per broken brick. Pitch steps up a pentatonic scale band by band; level drops as pops pile up."""
    n = int(dur * sr)
    a = np.zeros(n + sr, np.float64)
    scale = [0, 3, 5, 7, 10]
    rng = np.random.default_rng(7)
    tt = np.arange(int(0.09 * sr)) / sr
    counts = np.histogram(ev_t, bins=np.arange(0, dur + 0.05, 0.05))[0] / 0.05           # pops per second
    for t, b in zip(ev_t, ev_b):
        semis = scale[int(b) % 5] + 12 * (int(b) // 5) + rng.choice([0, 0, 12])
        f = 330.0 * 2 ** (semis / 12) * (1 + rng.normal(0, 0.004))
        rate = counts[min(int(t / 0.05), len(counts) - 1)]
        g = 0.55 / math.sqrt(1 + rate / 14)
        pop = (np.sin(2 * math.pi * f * tt) * np.exp(-tt / 0.022) + 0.35 * np.sin(2 * math.pi * 2.01 * f * tt) * np.exp(-tt / 0.009))
        pop[:24] *= np.linspace(0, 1, 24)
        i = int(t * sr)
        a[i:i + len(pop)] += g * pop
    a = np.tanh(a[:n] * 1.4)
    a[-int(0.02 * sr):] *= np.linspace(1, 0, int(0.02 * sr))
    return (a / max(1e-9, np.abs(a).max()) * 0.89).astype(np.float32), sr


def run(name, sim=False, still=None):
    v = VARIANTS[name]
    cx, cy = lattice()
    band, _ = band_field(v, cx, cy)
    inside = (cx > -PITCH) & (cx < W + PITCH) & (cy > -RS) & (cy < H + RS)
    alive = (band >= 0) & inside
    total = int((alive & (cx > 0) & (cx < W) & (cy > 0) & (cy < H)).sum())
    cap = int(alive.sum()) + 16
    x, y, vx, vy = (np.zeros(cap) for _ in range(4))
    rng = np.random.default_rng(3)
    n = v.get("start_balls", 1)
    hole = np.argwhere(band < 0)
    centre = hole[np.argmin((cx[band < 0] - W / 2) ** 2 + (cy[band < 0] - H * (0.5 if v["field"] != "mandel" else 0.50)) ** 2)]
    for i in range(n):
        ang = rng.uniform(0, 2 * math.pi)
        x[i], y[i] = cx[tuple(centre)] + 8 * i, cy[tuple(centre)] + 5 * i
        vx[i], vy[i] = v["speed"] * math.cos(ang), v["speed"] * math.sin(ang)
    ev_t, ev_b, ev_x, ev_y = np.zeros(cap), np.zeros(cap, np.int64), np.zeros(cap), np.zeros(cap)
    ne, seed = np.zeros(1, np.int64), np.array([20261130], np.int64)
    nframes, dt = int(round(DUR * FPS)), 1.0 / (FPS * SUB)
    colors = np.array(v["bands"], np.float32)
    ball_col = np.zeros((cap, 3), np.float32); jit = rng.uniform(0.82, 1.12, cap).astype(np.float32)
    gal = np.array(GALAXY_BALLS, np.float32)[rng.integers(0, len(GALAXY_BALLS), cap)]
    wall = bid = pipe = None
    out_dir = f"{ROOT}/out/rec"; os.makedirs(out_dir, exist_ok=True)
    if not sim:
        wall, bid = build_wall(band, cx, cy, v["bands"])
        frame = np.zeros((H, W, 3), np.uint8)
        if still is None:
            pipe = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                                     "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-maxrate", "22M", "-bufsize", "44M", "-pix_fmt", "yuv420p",
                                     f"{out_dir}/eat_{name}_v.mp4"], stdin=subprocess.PIPE)
    cur = colors[0].copy(); t = 0.0; last_ne = 0
    deb = dict(x=np.zeros(0), y=np.zeros(0), vx=np.zeros(0), vy=np.zeros(0), born=np.zeros(0), col=np.zeros((0, 3), np.float32))
    for fi in range(nframes):
        for _ in range(SUB):
            # the balls speed up as the video goes (half speed at the start, 1.6x by the end): a slow first few
            # seconds and a rush at the finish, which is how the reference paces it
            n = step(x, y, vx, vy, n, alive, band, cx, cy, dt * (0.5 + 1.1 * t / 15), PITCH / 2 + RB * 0.55, t, ev_t, ev_b, ev_x, ev_y, ne, seed, v["speed"])
            t += dt
        new = slice(last_ne, int(ne[0])); k = new.stop - new.start
        if k:
            # balls take the colour of the band being eaten right now (lighter), as in the rainbow reference
            target = colors[np.bincount(ev_b[new], minlength=len(colors)).argmax()]
            cur += (target - cur) * min(1.0, 0.04 + k / max(n, 1))
            m = min(k, 400) * 2
            pick = rng.integers(new.start, new.stop, m); ang = rng.uniform(0, 2 * math.pi, m); sp = rng.uniform(60, 240, m)
            deb = dict(x=np.concatenate([deb["x"], ev_x[pick]]), y=np.concatenate([deb["y"], ev_y[pick]]),
                       vx=np.concatenate([deb["vx"], sp * np.cos(ang)]), vy=np.concatenate([deb["vy"], sp * np.sin(ang)]),
                       born=np.concatenate([deb["born"], np.full(m, t)]), col=np.concatenate([deb["col"], colors[ev_b[pick]] * 0.9]))
        last_ne = int(ne[0])
        keep = (t - deb["born"]) < 0.38
        deb = {kk: vv[keep] for kk, vv in deb.items()}
        deb["x"] = deb["x"] + deb["vx"] / FPS; deb["y"] = deb["y"] + deb["vy"] / FPS
        if sim:
            if fi % FPS == FPS - 1 or fi == nframes - 1:
                left = int((alive & (cx > 0) & (cx < W) & (cy > 0) & (cy < H)).sum())
                print(f"t={t:5.2f} balls={n:6d} bricks left={left:6d} ({100 * left / total:5.1f}%)")
            continue
        if still is not None and t < still:
            continue
        paint_wall(frame, wall, bid, alive.ravel(), BG)
        if len(deb["x"]):
            paint_discs(frame, deb["x"], deb["y"], deb["col"], len(deb["x"]), 2.2, (1 - (t - deb["born"]) / 0.38).astype(np.float64))
        if v["balls"] == "galaxy":
            ball_col[:n] = gal[:n]
        else:
            ball_col[:n] = np.clip((cur * 0.55 + 255 * 0.45)[None, :] * jit[:n, None], 0, 255)
        paint_discs(frame, x, y, ball_col, n, RB, np.ones(n))
        if still is not None:
            from PIL import Image
            Image.fromarray(frame).save(f"{out_dir}/eat_{name}_{still:.1f}.jpg", quality=92)
            print("still", t, "balls", n); return
        pipe.stdin.write(frame.tobytes())
    if sim:
        return
    pipe.stdin.close(); pipe.wait()
    audio, sr = pops(ev_t[:int(ne[0])], ev_b[:int(ne[0])], len(colors), DUR)
    with wave.open(f"{out_dir}/eat_{name}.wav", "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(sr); f.writeframes((audio * 32767).astype(np.int16).tobytes())
    final = f"{out_dir}/eat_{name}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{out_dir}/eat_{name}_v.mp4", "-i", f"{out_dir}/eat_{name}.wav", "-c:v", "copy",
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", final], check=True)
    os.remove(f"{out_dir}/eat_{name}_v.mp4")
    done = float(ev_t[int(ne[0]) - 1])
    json.dump(dict(id=f"eat_{name}", variant=name, duration_s=DUR, fps=FPS, bricks=total, balls=int(n), wall_gone_at_s=round(done, 2),
                   reference=["7NSBDxAcofI", "JXC7h6kY-eQ"], renderer="render/recreate/eat.py"), open(f"{out_dir}/eat_{name}.json", "w"), indent=1)
    print("wrote", final, "balls", n, "wall gone at", round(done, 2))


if __name__ == "__main__":
    still = float(sys.argv[sys.argv.index("--still") + 1]) if "--still" in sys.argv else None
    run(sys.argv[1], sim="--sim" in sys.argv, still=still)
