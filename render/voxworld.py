"""Block worlds for march.py's `voxel` scene (round 3: block-survival and arena-survival fractal worlds).

A world is a dense grid of block ids (uint8), one block = one world unit, built in numpy from the spec's
"world" list of ops, plus two light grids (sky light and block light, 0..15 each, spread one level per block
through open cells). Everything here is our own: block colours and patterns are procedural (render/march.py
shades them), no textures are loaded from anywhere.

Ops (spec "world": [{"op": ..., ...}, ...], applied in order):
  fill            from, to, mat                         solid box
  ground          y, mat, top (mat), dirt (layers)      flat ground: stone below, dirt layers, a top block
  mandel_island   origin [x,z], size, center, width, maxiter, base_y, height, sea_y   Mandelbrot island:
                  height from escape count, grass/sand/dirt/stone strata, sea around, the set itself a plateau
                  or a lake (inside: "lake" | "plateau" | "flat")
  menger          at [x,y,z], level, mat, (mat2, ore)   voxel Menger sponge, 3^level blocks on a side
  bulb            center, radius, mat, (power, rim, rim_mat, hollow_y)  voxelised Mandelbulb
  ring            center, radius, count, y, mat, (pad, light) ring of start platforms
  trees           region [x0,z0,x1,z1], count, seed     trunk + leaf blob on grass tops
  scatter         region box, mat, prob, (on: mat)      random blocks replacing `on` (ores in stone, flowers)
  torches         list [[x,y,z], ...]                   torch blocks
  gate            at, w, h, axis                        frame of frame blocks, glowing inside
  carve           from, to                              set to air
  water           from, to                              water where air
"""
import math
import numpy as np

AIR, GRASS, DIRT, STONE, DEEP, SAND, WATER, LOG, LEAVES, PLANK, ORE, LAVA, TORCH, GATE, FRAME, METAL, GOLD, \
    CRATE, SNOW, SPONGE, LAMP, RED, PATH, MOSS = range(24)
NAMES = dict(air=AIR, grass=GRASS, dirt=DIRT, stone=STONE, deep=DEEP, sand=SAND, water=WATER, log=LOG,
             leaves=LEAVES, plank=PLANK, ore=ORE, lava=LAVA, torch=TORCH, gate=GATE, frame=FRAME, metal=METAL,
             gold=GOLD, crate=CRATE, snow=SNOW, sponge=SPONGE, lamp=LAMP, red=RED, path=PATH, moss=MOSS)
# base colours (linear-ish rgb); march.py adds the per-block pattern
COLORS = {
    GRASS: (0.30, 0.55, 0.20), DIRT: (0.45, 0.31, 0.20), STONE: (0.48, 0.48, 0.49), DEEP: (0.24, 0.25, 0.30),
    SAND: (0.86, 0.78, 0.55), WATER: (0.10, 0.28, 0.55), LOG: (0.40, 0.29, 0.17), LEAVES: (0.18, 0.42, 0.14),
    PLANK: (0.66, 0.50, 0.30), ORE: (0.45, 0.46, 0.48), LAVA: (1.0, 0.42, 0.08), TORCH: (1.0, 0.80, 0.45),
    GATE: (0.30, 0.85, 1.0), FRAME: (0.13, 0.10, 0.18), METAL: (0.78, 0.80, 0.83), GOLD: (0.95, 0.62, 0.12),
    CRATE: (0.70, 0.52, 0.28), SNOW: (0.93, 0.95, 0.98), SPONGE: (0.82, 0.74, 0.52), LAMP: (1.0, 0.86, 0.55),
    RED: (0.80, 0.16, 0.14), PATH: (0.62, 0.55, 0.38), MOSS: (0.32, 0.45, 0.28),
}
# block light each emitter gives off (0..15)
EMIT = {TORCH: 14, LAVA: 15, GATE: 12, LAMP: 15, ORE: 4}
# cells that light passes through
CLEAR = (AIR, TORCH, GATE)


def mat(x):
    return NAMES[x] if isinstance(x, str) else int(x)


def _sl(a, b):
    return tuple(slice(int(min(p, q)), int(max(p, q)) + 1) for p, q in zip(a, b))


def mandel_iter(cr, ci, maxiter):
    c = cr + 1j * ci
    z = np.zeros_like(c)
    it = np.full(c.shape, -1.0)
    for k in range(maxiter):
        m = it < 0
        z[m] = z[m] ** 2 + c[m]
        esc = m & (np.abs(z) > 2)
        it[esc] = k
    return it


def menger_mask(n_level):
    s = 3 ** n_level
    idx = np.arange(s)
    keep = np.ones((s, s, s), bool)
    x, y, z = np.meshgrid(idx, idx, idx, indexing="ij")
    for k in range(n_level):
        d = 3 ** k
        a, b, c = (x // d) % 3 == 1, (y // d) % 3 == 1, (z // d) % 3 == 1
        keep &= ~((a & b) | (b & c) | (a & c))
    return keep


def bulb_mask(n, power=8.0, iters=10):
    """n^3 samples of the Mandelbulb over [-1.2, 1.2]^3. Returns (inside, trap) arrays."""
    g = (np.arange(n) + 0.5) / n * 2.4 - 1.2
    x, y, z = np.meshgrid(g, g, g, indexing="ij")
    px, py, pz = x.copy(), y.copy(), z.copy()
    wx, wy, wz = x.copy(), y.copy(), z.copy()
    inside = np.ones(x.shape, bool)
    trap = np.full(x.shape, 1e9)
    for _ in range(iters):
        r = np.sqrt(wx * wx + wy * wy + wz * wz) + 1e-12
        out = r > 2.0
        inside &= ~out
        b = power * np.arccos(np.clip(wy / r, -1, 1))
        a = power * np.arctan2(wx, wz)
        rp = r ** power
        wx = np.where(out, wx, px + rp * np.sin(b) * np.sin(a))
        wy = np.where(out, wy, py + rp * np.cos(b))
        wz = np.where(out, wz, pz + rp * np.sin(b) * np.cos(a))
        trap = np.minimum(trap, np.where(out, 1e9, wx * wx + wy * wy + wz * wz))
    return inside, trap


def build(spec_world, size, V=None, info=None):
    nx, ny, nz = size
    if V is None:
        V = np.zeros((nx, ny, nz), np.uint8)
    info = {} if info is None else info
    for o in spec_world:
        op = o["op"]
        if op == "fill":
            if o.get("if_air"):
                sub = V[_sl(o["from"], o["to"])]
                sub[sub == AIR] = mat(o["mat"])
            else:
                V[_sl(o["from"], o["to"])] = mat(o["mat"])
        elif op == "carve":
            V[_sl(o["from"], o["to"])] = AIR
        elif op == "water":
            s = _sl(o["from"], o["to"])
            sub = V[s]
            sub[sub == AIR] = WATER
        elif op == "ground":
            y = int(o["y"])
            V[:, :max(0, y - 4), :] = mat(o.get("stone", "stone"))
            V[:, max(0, y - 4):y, :] = mat(o.get("dirt", "dirt"))
            V[:, y, :] = mat(o.get("top", "grass"))
        elif op == "mandel_island":
            ox, oz = o.get("origin", [0, 0])
            sx = int(o.get("size", nx))
            c0 = o.get("center", [-0.6, 0.0])
            w = o.get("width", 3.2)
            g = c0[0] + (np.arange(sx) + 0.5 - sx / 2) / sx * w
            h_ = c0[1] + (np.arange(sx) + 0.5 - sx / 2) / sx * w
            cr, ci = np.meshgrid(g, h_, indexing="ij")
            it = mandel_iter(cr, ci, o.get("maxiter", 200))
            base, hmax, sea = o.get("base_y", 30), o.get("height", 24), o.get("sea_y", 30)
            f = np.minimum(np.log1p(np.maximum(it, 0)) / math.log(1 + o.get("iter_top", 40)), 1)
            lo = o.get("edge_lo", 0.35)
            h = base - 6 + np.maximum(f - lo, -0.2) / (1 - lo) * hmax
            inside = it < 0
            mode = o.get("inside", "plateau")
            if mode == "plateau":
                h = np.where(inside, base + o.get("plateau", 4), h)
            elif mode == "lake":
                h = np.where(inside, base - o.get("lake_depth", 8), h)
            elif mode == "flat":
                h = np.where(inside, base + 1, h)
            h = np.round(h).astype(int)
            h = np.clip(h, 1, ny - 2)
            for i in range(sx):
                X = ox + i
                if not 0 <= X < nx:
                    continue
                for j in range(sx):
                    Z = oz + j
                    if not 0 <= Z < nz:
                        continue
                    t = h[i, j]
                    V[X, :max(0, t - 4), Z] = STONE
                    V[X, max(0, t - 4):t, Z] = DIRT
                    top = GRASS if t > sea + 1 else SAND
                    if inside[i, j] and mode == "plateau":
                        top = mat(o.get("inside_top", "grass"))
                    V[X, t, Z] = top
                    if t < sea:
                        V[X, t + 1:sea + 1, Z] = WATER
            info["island_h"] = h
            info["island_inside"] = inside
            info["island_origin"] = (ox, oz)
            # mapping from the complex plane to block coords
            info["c_to_xz"] = lambda re, im: (ox + (re - c0[0]) / w * sx + sx / 2, oz + (im - c0[1]) / w * sx + sx / 2)
        elif op == "menger":
            lv = int(o["level"])
            m = menger_mask(lv)
            sc = int(o.get("scale", 1))
            if sc > 1:
                m = m.repeat(sc, 0).repeat(sc, 1).repeat(sc, 2)
            s = 3 ** lv * sc
            x0, y0, z0 = [int(v) for v in o["at"]]
            sub = V[x0:x0 + s, y0:y0 + s, z0:z0 + s]
            mk = m[:sub.shape[0], :sub.shape[1], :sub.shape[2]]
            if o.get("carve"):                         # the holes become air in whatever was there
                sub[~mk] = AIR
            if o.get("mat") is not None:
                sub[mk] = mat(o["mat"])
            if o.get("mat2"):                          # a second block on the outer shell rows, for contrast
                yy = np.arange(sub.shape[1])[None, :, None]
                band = (yy % int(o.get("band", 9))) < sc
                sub[mk & np.broadcast_to(band, mk.shape)] = mat(o["mat2"])
            if o.get("ore"):
                rng = np.random.default_rng(o.get("seed", 3))
                r = rng.random(sub.shape) < o["ore"]
                sub[mk & r] = ORE
        elif op == "bulb":
            R = int(o["radius"])
            n = 2 * R
            inside, trap = bulb_mask(n, o.get("power", 8.0))
            cx, cy, cz = [int(v) for v in o["center"]]
            sl = (slice(cx - R, cx + R), slice(cy - R, cy + R), slice(cz - R, cz + R))
            sub = V[sl]
            msk = inside[:sub.shape[0], :sub.shape[1], :sub.shape[2]]
            if o.get("below_y") is not None:           # cut it flat at the bottom (sits on the ground)
                yy = np.arange(n)[None, :, None] + cy - R
                msk = msk & (yy >= o["below_y"])
            sub[msk] = mat(o["mat"])
            if o.get("rim_mat"):
                tr = trap[:sub.shape[0], :sub.shape[1], :sub.shape[2]]
                sub[msk & (tr < o.get("rim", 0.5))] = mat(o["rim_mat"])
        elif op == "ring":
            cx, cz = o["center"]
            R, cnt, y = o["radius"], int(o["count"]), int(o["y"])
            pad = int(o.get("pad", 1))
            pts = []
            for k in range(cnt):
                a = 2 * math.pi * k / cnt + math.radians(o.get("start_deg", 0))
                px, pz = int(round(cx + R * math.cos(a))), int(round(cz + R * math.sin(a)))
                V[px - pad:px + pad + 1, y, pz - pad:pz + pad + 1] = mat(o.get("mat", "metal"))
                V[px - pad:px + pad + 1, max(0, y - o.get("pillar", 0)):y, pz - pad:pz + pad + 1] = mat(o.get("pillar_mat", "metal"))
                if o.get("light"):
                    V[px - pad - 1, y, pz] = LAMP
                pts.append((px + 0.5, y + 1.0, pz + 0.5))
            info.setdefault("ring", []).extend(pts)
        elif op == "trees":
            x0, z0, x1, z1 = o["region"]
            rng = np.random.default_rng(o.get("seed", 1))
            placed = 0
            for _ in range(o["count"] * 20):
                if placed >= o["count"]:
                    break
                x, z = int(rng.integers(x0, x1)), int(rng.integers(z0, z1))
                ko = o.get("keep_out")
                if ko and (x - ko[0]) ** 2 + (z - ko[1]) ** 2 < ko[2] ** 2:
                    continue
                col = V[x, :, z]
                top = np.nonzero(col)[0]
                if not len(top) or col[top[-1]] != GRASS:
                    continue
                y = top[-1] + 1
                hgt = int(rng.integers(4, 7))
                if y + hgt + 3 >= ny or x < 3 or z < 3 or x > nx - 4 or z > nz - 4:
                    continue
                if (V[x - 2:x + 3, y:y + hgt + 2, z - 2:z + 3] != AIR).any():
                    continue
                for dy in range(hgt - 2, hgt + 2):
                    r = 2 if dy < hgt else 1
                    for dx in range(-r, r + 1):
                        for dz in range(-r, r + 1):
                            if abs(dx) == r and abs(dz) == r and (dy == hgt + 1 or rng.random() < 0.5):
                                continue
                            V[x + dx, y + dy, z + dz] = LEAVES
                V[x, y:y + hgt, z] = LOG
                placed += 1
        elif op == "scatter":
            s = _sl(o["from"], o["to"])
            sub = V[s]
            rng = np.random.default_rng(o.get("seed", 5))
            on = mat(o.get("on", "stone"))
            r = rng.random(sub.shape) < o["prob"]
            sub[(sub == on) & r] = mat(o["mat"])
        elif op == "torches":
            for p in o["list"]:
                V[int(p[0]), int(p[1]), int(p[2])] = TORCH
        elif op == "gate":
            x, y, z = [int(v) for v in o["at"]]
            w, h = int(o.get("w", 4)), int(o.get("h", 5))
            if o.get("axis", "x") == "x":
                V[x - 1:x + w + 1, y - 1:y + h + 1, z] = FRAME
                V[x:x + w, y:y + h, z] = GATE
            else:
                V[x, y - 1:y + h + 1, z - 1:z + w + 1] = FRAME
                V[x, y:y + h, z:z + w] = GATE
        elif op == "outline":                          # light up the edge of the set: glowing blocks on the rim
            ins = info["island_inside"]
            h = info["island_h"]
            ox, oz = info["island_origin"]
            edge = ins & ~(np.roll(ins, 1, 0) & np.roll(ins, -1, 0) & np.roll(ins, 1, 1) & np.roll(ins, -1, 1))
            m = mat(o.get("mat", "lamp"))
            for i, j in zip(*np.nonzero(edge)):
                V[ox + i, h[i, j], oz + j] = m
        elif op == "hut":                              # a small plank hut with log corners, a door and a window
            x, y, z = [int(v) for v in o["at"]]
            w, d, hh = int(o.get("w", 5)), int(o.get("d", 5)), int(o.get("h", 4))
            V[x:x + w, y:y + hh, z:z + d] = PLANK
            V[x + 1:x + w - 1, y:y + hh - 1, z + 1:z + d - 1] = AIR
            for cx in (x, x + w - 1):
                for cz in (z, z + d - 1):
                    V[cx, y:y + hh, cz] = LOG
            V[x + w // 2, y:y + 2, z + d - 1] = AIR              # door, facing +z
            V[x, y + 1, z + d // 2] = AIR                        # window
            V[x - 1:x + w + 1, y + hh, z - 1:z + d + 1] = LOG    # roof
            for p in o.get("torches", []):
                V[x + p[0], y + p[1], z + p[2]] = TORCH
        else:
            raise ValueError(f"unknown world op {op}")
    return V, info


def _spread(L, open_, steps):
    """Each step a cell takes max(itself, neighbour - 1), open cells only."""
    L = L.astype(np.int16)
    for _ in range(steps):
        M = L.copy()
        for ax in range(3):
            for sh in (1, -1):
                R = np.roll(L, sh, axis=ax)
                idx = [slice(None)] * 3
                idx[ax] = slice(0, 1) if sh == 1 else slice(-1, None)
                R[tuple(idx)] = 0
                np.maximum(M, R - 1, out=M)
        M[~open_] = 0
        if np.array_equal(M, L):
            break
        L = M
    return np.clip(L, 0, 15).astype(np.uint8)


def light(V, sky_steps=10, block_steps=14):
    """Sky light: 15 in every open cell with open sky straight above (water and leaves pass it at -2 per
    block), then spread sideways and down. Block light: emitters, spread through open cells."""
    open_ = np.isin(V, CLEAR) | (V == WATER) | (V == LEAVES)
    solid = ~open_
    # sky light from the top down per column
    nx, ny, nz = V.shape
    S = np.zeros(V.shape, np.int16)
    cur = np.full((nx, nz), 15, np.int16)
    for y in range(ny - 1, -1, -1):
        v = V[:, y, :]
        cur = np.where(solid[:, y, :], 0, np.where((v == WATER) | (v == LEAVES), np.maximum(cur - 2, 0), cur))
        S[:, y, :] = cur
    S = _spread(S, open_, sky_steps)
    B = np.zeros(V.shape, np.int16)
    for m, e in EMIT.items():
        B[V == m] = e
    em = B > 0
    B = _spread(B, open_ | em, block_steps)
    return S, B
