"""Write specs/r3_*.json for round 3 (first-person block-survival and arena-survival fractal worlds).

    .venv/bin/python tools/r3_specs.py            all
    .venv/bin/python tools/r3_specs.py r3_01      one

Every spec renders with render/march.py (scene "voxel"). Coordinates are blocks (1 block = 1 world unit).
"""
import json, math, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
COMMON = dict(renderer="march", scene="voxel", view_mode="first_person_3d", render_res=[720, 1280], supersample=2,
              out_dir="out/r3", audio_style="r3", payoff_end="yes", ask_location="title", fov_deg=74,
              vignette=0.18, grain=0.01, bloom=0.35, caption_y=470, exposure=0.8, saturation=1.25)
SPECS = {}


def spec(fn):
    SPECS[fn.__name__.replace("s_", "")] = fn
    return fn


ZSPECS = {}


def zspec(fn):
    ZSPECS[fn.__name__.replace("s_", "")] = fn
    return fn


def ring_pts(c, r, n, deg0=90.0):
    return [(c[0] + r * math.cos(math.radians(deg0 + 360 * k / n)), c[1] + r * math.sin(math.radians(deg0 + 360 * k / n))) for k in range(n)]


def arena_world(C=(160, 160), ground=40, ring_r=60, n=12, level=3, scale=2, crates=True, lamps=False):
    """The arena: a meadow, a gold voxel Menger sponge in the middle (3^level x scale blocks a side) with supply
    crates in its tunnels and at its foot, a ring of steel start pads, a forest around, mossy sponge hills at
    the edges."""
    S = 3 ** level * scale
    x0, z0 = C[0] - S // 2, C[1] - S // 2
    w = [
        {"op": "ground", "y": ground},
        {"op": "menger", "at": [x0, ground + 1, z0], "level": level, "scale": scale, "mat": "gold",
         **({"mat2": "lamp", "band": 18} if lamps else {})},
        {"op": "ring", "center": list(C), "radius": ring_r, "count": n, "y": ground + 1, "pad": 1, "mat": "metal", "start_deg": 90},
        {"op": "trees", "region": [8, 8, 312, 312], "count": 260, "seed": 4, "keep_out": [C[0], C[1], ring_r + 16]},
    ]
    if crates:
        import random
        rr = random.Random(9)
        for k in range(30):
            a = rr.uniform(0, 2 * math.pi)
            d = rr.uniform(S * 0.62, S * 0.85)
            x, z = int(C[0] + d * math.cos(a)), int(C[1] + d * math.sin(a))
            hgt = rr.choice([1, 1, 2])
            w.append({"op": "fill", "from": [x, ground + 1, z], "to": [x, ground + hgt, z], "mat": "crate", "if_air": True})
        # crates on the floor of the sponge's ground-level tunnels
        w.append({"op": "scatter", "from": [x0, ground + 1, z0], "to": [x0 + S - 1, ground + 1, z0 + S - 1], "mat": "crate",
                  "prob": 0.06, "on": "air", "seed": 2})
    for (x, z) in [(30, 30), (263, 30), (30, 263), (263, 263)]:
        w.append({"op": "menger", "at": [x, ground + 1, z], "level": 3, "mat": "stone", "mat2": "moss", "band": 9})
    return w


def lerp_keys(keys, t):
    for (t0, *a), (t1, *b) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            u = (t - t0) / max(t1 - t0, 1e-9)
            return [x + (y - x) * u for x, y in zip(a, b)]
    return keys[-1][1:]


@spec
def s_r3_01():
    """Arena ep 1: the countdown on the start pad."""
    C, G, RR = (160, 160), 40, 96
    pts = ring_pts(C, RR, 12)
    me = pts[0]
    eye = G + 2 + 1.62
    players = []
    rng = __import__("random").Random(5)
    out_t = 10.55
    for k, (x, z) in enumerate(pts[1:], 1):
        to_mid = k % 3 != 0          # most sprint for the middle, a few run for the trees
        tx = C[0] + (x - C[0]) * (0.62 if to_mid else 1.5)
        tz = C[1] + (z - C[1]) * (0.62 if to_mid else 1.5)
        go = 8.0 + rng.uniform(0.0, 0.35)
        keys = [[0, x, G + 2, z], [go, x, G + 2, z], [go + 0.25, x, G + 1, z], [12.0, tx, G + 1, tz]]
        if k == 1:                   # the neighbour on the left cuts across in front of us, and is out at out_t
            keys = [[0, x, G + 2, z], [8.05, x, G + 2, z], [8.3, x, G + 1, z - 1], [out_t, 140.0, G + 1, 200.0], [12, 146, G + 1, 190]]
        players.append({"keys": keys, "color": k % 6, "head": 7 if k % 2 else 6, **({"out_at": out_t} if k == 1 else {})})
    pos_out = lerp_keys(players[0]["keys"], out_t)
    path = [
        [0.0, me[0], eye, me[1], C[0] - 4, G + 44, C[1]],
        [2.6, me[0], eye, me[1], C[0] - 46, G + 22, C[1] + 2],
        [5.0, me[0], eye, me[1], C[0] - 96, G + 14, C[1] + 56],
        [7.4, me[0], eye, me[1], C[0] - 4, G + 38, C[1]],
        [8.0, me[0], eye, me[1] - 0.1, C[0], G + 30, C[1]],
        [8.4, me[0], eye - 1.0, me[1] - 1.6, C[0] - 4, G + 28, C[1]],
        [10.35, C[0] + 0.3, G + 1 + 1.62, 242.0, C[0] - 14, G + 26, C[1]],
        [11.2, C[0] + 0.6, G + 1 + 1.62, 238.0, C[0] - 16, G + 32, C[1]],
        [12.0, C[0] + 0.8, G + 1 + 1.62, 235.0, C[0] - 14, G + 38, C[1]],
    ]
    return dict(
        id="r3_01", spin="arena_countdown", series="the arena", episode=1, duration_s=12, fov_deg=88,
        caption="8 seconds. run or hide?", caption_kind="question", hud="arena_countdown",
        title="8 seconds on the platform. run to the middle or hide?",
        description="day 1 in the fractal arena. 12 on the pads, one gold sponge in the middle.",
        hashtags="#fractal #survival #shorts",
        world_size=[320, 128, 320], world=arena_world(C, G, ring_r=RR),
        sun_keys=[[0, 30, 300], [12, 29, 302]], fog_density=0.0013,
        players=players,
        beams=[{"at": [x, z], "y0": G + 2, "y1": G + 60, "color": [0.9, 0.95, 1.0], "width": 0.4, "visible": [0, 8.0]}
               for (x, z) in pts[1:]] +
              [{"at": [pos_out[0], pos_out[2]], "y0": G + 1, "y1": G + 400, "color": [1.0, 0.55, 0.45], "width": 0.9,
                "visible": [out_t, 99], "fade": [out_t, out_t + 0.5]}],
        particles=[{"kind": "burst", "t0": out_t, "origin": [pos_out[0], pos_out[1] + 1.0, pos_out[2]], "count": 70,
                    "speed": 5.0, "up": 5.0, "life": 1.6, "size": 0.35, "color": [1.0, 0.8, 0.7], "bright": 4.0}],
        path=path, head_bob={"amp": 0.07, "step_hz": 2.6, "sway": 0.03, "roll_deg": 0.8},
        hud_items=[{"type": "left", "keys": [[0, 12], [out_t, 11]]},
                   {"type": "feed", "events": [[out_t, "#5 is out"]], "hold": 1.65},
                   {"type": "countdown", "t0": 0.0, "t1": 8.0, "from": 8, "go_text": "go", "y": 0.5}],
        audio_bed={"wind": 0.55, "glass": "asmr_glass_bowl", "glass_gain": 0.55, "seed": 21},
        audio_cues=[[8.0, "whoosh", 0.7], [out_t, "boom", 1.0, -0.3]],
        cues={"go": 8.0, "out": out_t}, reveal_at=out_t,
        loop=False, audio_note="wind bed + glass bowl; one whoosh at go, one soft distant boom when #5 is out",
    )


@spec
def s_r3_02():
    """Arena ep 2: a supply drop lands in the meadow. Inside the crate: a glowing sponge."""
    C, G, RR = (160, 160), 40, 96
    cam0 = (78.5, G + 1 + 1.62, 262.5)
    drop = (113, 224)                      # where it lands (block x, z)
    H = 2                                  # half size of the falling crate
    land = 4.6
    open_t = 10.6
    rival = [[0, 150, G + 1, 186], [5.4, 150, G + 1, 186], [10.0, drop[0] + 9.0, G + 1, drop[1] - 8.0], [12, drop[0] + 8, G + 1, drop[1] - 7]]
    world = arena_world(C, G, ring_r=RR)
    edits = [
        {"t": land, "op": "fill", "from": [drop[0] - H, G + 1, drop[1] - H], "to": [drop[0] + H - 1, G + 2 * H, drop[1] + H - 1], "mat": "crate"},
        # it opens: the crate is gone and a glowing level-2 sponge sits where it was
        {"t": open_t, "op": "carve", "from": [drop[0] - H, G + 1, drop[1] - H], "to": [drop[0] + H - 1, G + 2 * H, drop[1] + H - 1]},
        {"t": open_t, "op": "menger", "at": [drop[0] - 4, G + 1, drop[1] - 4], "level": 2, "mat": "gold", "relight": True},
    ]
    path = [
        [0.0, *cam0, drop[0], G + 70, drop[1]],
        [2.5, *cam0, drop[0], G + 40, drop[1]],
        [land, cam0[0], cam0[1], cam0[2], drop[0], G + 8, drop[1]],
        [5.3, cam0[0] + 0.6, cam0[1], cam0[2] - 1.0, drop[0], G + 6, drop[1]],
        [10.2, drop[0] - 10.5, G + 1 + 1.62, drop[1] + 11.5, drop[0], G + 2.5, drop[1]],
        [12.0, drop[0] - 10.0, G + 1 + 1.62, drop[1] + 11.0, drop[0] + 3.0, G + 9.0, drop[1] - 3.0],
    ]
    dist = []
    for t in [0, land, 5.3, 6.5, 7.5, 8.5, 9.5, 10.2, 11, 12]:
        q = lerp_keys([[k[0], k[1], k[3]] for k in path], t)
        dist.append([t, max(0.0, math.hypot(q[0] - drop[0], q[1] - drop[1]) - H)])
    return dict(
        id="r3_02", spin="arena_supply_drop", series="the arena", episode=2, duration_s=12, fov_deg=84,
        caption="free loot or a trap?", caption_kind="question", hud="arena_drop",
        title="supply drop 40 m away. 9 people left. do you go for it?",
        description="day 2 in the fractal arena. inside the crate: a tiny copy of the thing in the middle.",
        hashtags="#fractal #survival #shorts",
        world_size=[320, 128, 320], world=world, edits=edits,
        sun_keys=[[0, 13, 70], [12, 15, 72]], fog_density=0.0016,
        boxes=[{"keys": [[0, drop[0], G + 118, drop[1]], [land, drop[0], G + 1 + H, drop[1]]], "half": [H, H, H], "mat": "crate",
                "visible": [0, land]}],
        players=[{"keys": rival, "color": 0, "head": 7, "in_at": 5.0}],
        beams=[{"at": [drop[0], drop[1]], "y0": G + 1, "y1": G + 125, "color": [0.55, 0.95, 1.0], "width": 1.6, "visible": [0, open_t]},
               {"at": [drop[0], drop[1]], "y0": G + 1, "y1": G + 125, "color": [0.45, 0.8, 0.8], "width": 1.3,
                "visible": [open_t, 99], "fade": [open_t, open_t + 0.4]}],
        particles=[{"kind": "burst", "t0": land, "origin": [drop[0], G + 1.5, drop[1]], "count": 80, "speed": 9.0, "up": 2.0,
                    "life": 1.2, "size": 0.45, "color": [0.9, 0.85, 0.75], "bright": 1.6},
                   {"kind": "burst", "t0": open_t, "origin": [drop[0], G + 6, drop[1]], "count": 90, "speed": 6.0, "up": 6.0,
                    "life": 1.4, "size": 0.25, "color": [1.0, 0.85, 0.45], "bright": 4.0},
                   {"kind": "float", "origin": [cam0[0] + 6, G + 5, cam0[2] - 8], "spread": [16, 5, 16], "count": 40,
                    "size": 0.05, "color": [1.0, 0.9, 0.6], "bright": 2.0}],
        path=path, head_bob={"amp": 0.07, "step_hz": 2.6, "sway": 0.03, "roll_deg": 0.8},
        hud_items=[{"type": "left", "keys": [[0, 9], [8.2, 8]]},
                   {"type": "value", "label": "drop", "keys": dist, "unit": "m"},
                   {"type": "feed", "events": [[8.2, "#7 is out"]], "hold": 2.0}],
        audio_bed={"wind": 0.5, "glass": "asmr_glass_chimes", "glass_gain": 0.5, "seed": 22},
        audio_cues=[[land, "land", 0.9], [8.2, "boom", 0.9, 0.4], [open_t, "chime", 1.0], [open_t + 0.05, "shimmer", 0.7]],
        cues={"land": land, "out": 8.2, "open": open_t}, reveal_at=open_t,
        loop=False, audio_note="wind bed + glass chimes; soft thud when the drop lands, one distant boom, a chime and glassy shimmer when it opens",
    )


@spec
def s_r3_03():
    """Arena ep 3: caught outside the zone. Run through the wall before it eats your health."""
    C, G, RR = (160, 160), 40, 96
    a = math.radians(141)
    d0, d1 = 122.0, 62.0
    p0 = (C[0] + d0 * math.cos(a), C[1] + d0 * math.sin(a))
    p1 = (C[0] + d1 * math.cos(a), C[1] + d1 * math.sin(a))
    eye = G + 1 + 1.62
    def at(d):
        return (C[0] + d * math.cos(a), C[1] + d * math.sin(a))
    cross = 4.6
    out_t = 10.5
    path = [
        [0.0, p0[0], eye, p0[1], C[0] - 4, G + 22, C[1] + 6],
        [cross - 0.6, at(100)[0], eye, at(100)[1], C[0], G + 16, C[1]],
        [cross + 0.4, at(88)[0], eye, at(88)[1], C[0], G + 18, C[1]],
        [10.0, at(67)[0], eye, at(67)[1], C[0] + 6, G + 24, C[1]],
        [10.7, at(64.5)[0], eye, at(64.5)[1], C[0] + 40, G + 14, C[1] + 60],
        [12.0, at(63.5)[0], eye, at(63.5)[1], at(110)[0] + 10, G + 10, at(110)[1] + 10],
    ]
    # the wall: 112 -> 70 over the video; we cross it at `cross`
    zone = {"center": list(C), "keys": [[0, 108], [12, 72]], "color": [0.30, 0.62, 1.0], "strength": 1.0}
    hp = [[0, 1.0], [cross, 0.42], [12, 0.42]]
    return dict(
        id="r3_03", spin="arena_zone", series="the arena", episode=3, duration_s=12, fov_deg=84,
        caption="i'm outside the zone. run", caption_kind="dread", hud="arena_zone",
        title="the zone closes in 12 seconds. do you make it in?",
        description="day 3 in the fractal arena. the wall does not stop.",
        hashtags="#fractal #survival #shorts",
        world_size=[320, 128, 320], world=arena_world(C, G, ring_r=RR), zone=zone,
        sun_keys=[[0, 22, 200], [12, 20, 202]], fog_density=0.0015,
        players=[{"keys": [[0, 186, G + 1, 120], [12, 175, G + 1, 135]], "color": 3, "head": 6, "out_at": out_t},
                 {"keys": [[0, 120, G + 1, 112], [12, 128, G + 1, 128]], "color": 1, "head": 7}],
        path=path, head_bob={"amp": 0.08, "step_hz": 2.7, "sway": 0.03, "roll_deg": 0.9},
        hud_items=[{"type": "left", "keys": [[0, 4], [out_t, 3]]},
                   {"type": "bars", "hp": hp},
                   {"type": "feed", "events": [[out_t, "#9 is out"]], "hold": 1.5},
                   {"type": "zone", "keys": [[0, 12], [12, 0]], "center": list(C), "world_r": 130, "label": "zone"}],
        audio_bed={"wind": 0.6, "glass": "asmr_glass_harmonica", "glass_gain": 0.5, "seed": 23},
        audio_cues=[[cross - 0.3, "hush", 0.9], [out_t, "boom", 1.0, 0.35]],
        cues={"cross": cross, "out": out_t}, reveal_at=out_t,
        loop=False, audio_note="wind bed + glass harmonica; a soft hush through the wall, one distant boom when #9 is out",
    )


@spec
def s_r3_04():
    """Arena ep 4: the final two, on top of the gold sponge at blue hour. The zone closes on the other one."""
    C, G, RR = (160, 160), 40, 96
    S = 54
    top = G + 1                           # standing on the meadow at the sponge's foot
    eye = top + 1.62
    zc = (140.0, 226.0)
    out_t = 9.7
    rival_p = (152.5, 216.0)
    path = [
        [0.0, 145.0, eye, 224.0, rival_p[0] + 2, top + 9, rival_p[1] - 10],
        [4.0, 145.6, eye, 223.2, rival_p[0] + 1, top + 6, rival_p[1] - 6],
        [8.5, 146.2, eye, 222.5, rival_p[0], top + 2.5, rival_p[1] - 1],
        [10.1, 146.3, eye, 222.4, rival_p[0], top + 4, rival_p[1] - 3],
        [10.9, 146.4, eye, 222.3, 152, top + 30, 196],
        [12.0, 146.5, eye, 222.2, 152, top + 50, 192],
    ]
    fw = [{"kind": "burst", "t0": t0, "origin": o, "count": 60, "speed": 9.0, "up": 2.0, "life": 1.6, "size": 1.0,
           "color": c, "bright": 5.0}
          for t0, o, c in [(10.8, [156, top + 66, 196], [1.0, 0.75, 0.3]),
                           (11.1, [138, top + 74, 192], [0.5, 0.9, 1.0]),
                           (11.4, [168, top + 70, 188], [1.0, 0.5, 0.6])]]
    return dict(
        id="r3_04", spin="arena_last_one", series="the arena", episode=4, duration_s=12, fov_deg=80,
        caption="2 left. it's me or them", caption_kind="dread", hud="arena_final",
        title="final 2 on top of a fractal. who wins, me or them?",
        description="last day in the fractal arena.",
        hashtags="#fractal #survival #shorts",
        world_size=[320, 128, 320], world=arena_world(C, G, ring_r=RR, lamps=True),
        zone={"center": list(zc), "keys": [[0, 42], [out_t, 21.0], [12, 17]], "color": [0.35, 0.65, 1.0], "strength": 0.5},
        sun_keys=[[0, -5, 250], [12, -7, 252]], fog_density=0.002, exposure=1.0, sky_gain=1.0,
        block_light={"strength": 1.8, "color": [1.0, 0.78, 0.45]},
        players=[{"at": [rival_p[0], top, rival_p[1]], "color": 1, "head": 7, "out_at": out_t}],
        beams=[{"at": [rival_p[0], rival_p[1]], "y0": top, "y1": top + 400, "color": [1.0, 0.55, 0.45], "width": 0.9,
                "visible": [out_t, 99], "fade": [out_t, out_t + 0.4]}],
        particles=[{"kind": "burst", "t0": out_t, "origin": [rival_p[0], top + 1.0, rival_p[1]], "count": 70, "speed": 4.0,
                    "up": 4.0, "life": 1.4, "size": 0.14, "color": [1.0, 0.8, 0.7], "bright": 2.5}] + fw,
        path=path, head_bob={"amp": 0.02, "step_hz": 0.8, "sway": 0.02, "roll_deg": 0.4},
        hud_items=[{"type": "left", "keys": [[0, 2], [out_t, 1]]},
                   {"type": "feed", "events": [[out_t, "#4 is out"]], "hold": 1.3},
                   {"type": "zone", "keys": [[0, 9.6], [out_t, 0], [12, 0]], "center": list(zc), "world_r": 48, "label": "zone"},
                   {"type": "text", "text": "last one standing", "at": [490, 860], "size": 84, "weight": 700, "anchor": "mm",
                    "visible": [10.5, 99]}],
        audio_bed={"wind": 0.45, "glass": "asmr_glass_celesta", "glass_gain": 0.6, "seed": 24},
        audio_cues=[[out_t, "boom", 1.0, 0.2], [10.5, "chime", 0.9]],
        cues={"out": out_t, "win": 10.5}, reveal_at=10.5,
        loop=False, audio_note="wind bed + glass celesta; one boom when #4 is out, one chime on the win; the sparks in the sky are silent",
    )


_cache = {}


def built(world, size):
    key = json.dumps(world)
    if key not in _cache:
        sys.path.insert(0, os.path.join(ROOT, "render"))
        import voxworld
        _cache[key] = voxworld.build(world, size)
    return _cache[key]


def top(V, x, z):
    """y of the first open cell above the highest solid block at column (x, z)."""
    col = V[int(x), :, int(z)]
    nz = [i for i in range(len(col)) if col[i] not in (0, 12)]
    return (nz[-1] + 1) if nz else 0


ISLAND = {"op": "mandel_island", "origin": [16, 16], "size": 288, "center": [-0.6, 0.0], "width": 3.0, "maxiter": 200,
          "base_y": 30, "height": 22, "sea_y": 30, "inside": "plateau", "plateau": 3, "iter_top": 40, "edge_lo": 0.3}


@spec
def s_r3_05():
    """Block survival day 1: sunset on the Mandelbrot island, torches on, the set's edge lights up at night."""
    size = [320, 112, 320]
    hut = (196, 34, 150)
    world = [ISLAND,
             {"op": "trees", "region": [20, 20, 300, 300], "count": 140, "seed": 7, "keep_out": [hut[0] + 2, hut[2] + 2, 9]},
             {"op": "hut", "at": list(hut), "w": 5, "d": 5, "h": 4, "torches": [[-1, 0, 6], [5, 0, 6], [2, 0, -1]]},
             {"op": "torches", "list": [[hut[0] + 2, 34, hut[2] + 10], [hut[0] + 9, 34, hut[2] + 3]]}]
    V, info = built(world, size)
    cx, cz = 236.0, 171.0
    y0 = top(V, cx, cz) + 1.62
    path = [
        [0.0, cx, y0, cz, hut[0] + 2, 36, hut[2] + 2],
        [6.0, cx - 4.0, y0, cz - 0.8, hut[0] + 2, 36, hut[2] + 2],
        [9.5, cx - 7.0, y0, cz - 1.4, hut[0] - 10, 38, hut[2]],
        [12.0, cx - 8.0, y0, cz - 1.5, 120, 44, 158],
    ]
    for k in path:
        k[2] = top(V, k[1], k[3]) + 1.62
    glow = 10.4
    return dict(
        id="r3_05", spin="block_day1", series="day n", episode=1, duration_s=12, fov_deg=80,
        caption="day 1. sun's going down", caption_kind="dread", hud="day_bars",
        title="day 1 in a world made of fractals. would you survive the night?",
        description="the island is the mandelbrot set. the hut is mine.",
        hashtags="#fractal #survival #shorts",
        world_size=size, world=world, edits=[{"t": glow, "op": "outline", "mat": "lamp", "relight": True}],
        sun_keys=[[0, 9, 268], [6, 2, 268], [9.5, -6, 268], [12, -12, 268]], fog_density=0.0025, exposure=0.95,
        block_light={"strength": 1.9, "color": [1.0, 0.74, 0.42]},
        particles=[{"kind": "float", "origin": [hut[0] + 2, 36, hut[2] + 6], "spread": [20, 4, 20], "count": 30, "size": 0.05,
                    "color": [1.0, 0.85, 0.4], "bright": 2.5}],
        path=path, head_bob={"amp": 0.05, "step_hz": 1.6, "sway": 0.02, "roll_deg": 0.5},
        hud_items=[{"type": "day", "day": 1, "clock_keys": [[0, 18 * 60 + 40], [12, 21 * 60 + 5]]},
                   {"type": "bars", "hp": [[0, 1.0], [12, 1.0]], "food": [[0, 0.7], [12, 0.55]]}],
        audio_bed={"wind": 0.45, "glass": "asmr_glass_kalimba", "glass_gain": 0.55, "seed": 25},
        audio_cues=[[glow, "shimmer", 0.8]],
        cues={"glow": glow}, reveal_at=glow,
        loop=False, audio_note="wind bed + glass kalimba; one soft glassy shimmer when the edge of the set lights up",
    )


@spec
def s_r3_06():
    """Block survival: dig straight down, break into the hollow centre of a buried Menger sponge."""
    size = [128, 160, 128]
    sx, sz = 58, 58                         # the 2x2 shaft
    world = [{"op": "ground", "y": 140},
             {"op": "menger", "at": [23, 40, 23], "level": 4, "carve": True, "mat": "stone", "mat2": "deep", "band": 9},
             {"op": "scatter", "from": [23, 40, 23], "to": [103, 120, 103], "mat": "ore", "prob": 0.035, "on": "stone", "seed": 8},
             {"op": "scatter", "from": [23, 40, 23], "to": [103, 120, 103], "mat": "lamp", "prob": 0.006, "on": "deep", "seed": 9},
             {"op": "fill", "from": [23, 38, 23], "to": [103, 39, 103], "mat": "lava"},
             {"op": "scatter", "from": [0, 121, 0], "to": [127, 135, 127], "mat": "ore", "prob": 0.02, "on": "stone", "seed": 10},
             {"op": "carve", "from": [sx, 122, sz], "to": [sx + 1, 141, sz + 1]},
             {"op": "torches", "list": [[sx - 1, 141, sz + 2], [sx + 2, 141, sz - 1], [sx + 1, 133, sz + 1], [sx, 126, sz]]}]
    # the shaft is lit as if dug (light computed with it open), then filled back in at t = 0 and dug block by block
    edits = [{"t": 0.0, "op": "fill", "from": [sx, 122, sz], "to": [sx + 1, 135, sz + 1], "mat": "stone"},
             {"t": 0.0, "op": "fill", "from": [sx, 136, sz], "to": [sx + 1, 139, sz + 1], "mat": "dirt"},
             {"t": 0.0, "op": "fill", "from": [sx, 140, sz], "to": [sx + 1, 140, sz + 1], "mat": "grass"},
             {"t": 0.0, "op": "scatter", "from": [sx, 122, sz], "to": [sx + 1, 135, sz + 1], "mat": "ore", "prob": 0.15, "on": "stone", "seed": 3}]
    import random
    rr = random.Random(6)
    t = 0.9
    path = [[0.0, sx + 1.0, 141 + 1.62, sz + 1.0, sx + 1.3, 120, sz + 1.6]]
    depth = [[0.0, 0.0]]
    for y in range(140, 121, -1):           # 19 layers in ~9.3 s, at an uneven pace
        edits.append({"t": round(t, 3), "op": "carve", "from": [sx, y, sz], "to": [sx + 1, y, sz + 1]})
        if y in (133, 126):
            edits.append({"t": round(t + 0.2, 3), "op": "torches", "list": [[sx + 1, 133, sz + 1]] if y == 133 else [[sx, 126, sz]]})
        land = t + 0.16
        path.append([round(land, 3), sx + 1.0, y + 1.62, sz + 1.0, sx + 1.3, y - 20, sz + 1.6])
        depth.append([round(land, 3), 141 - y])
        t += rr.uniform(0.36, 0.62)
    brk = 10.35
    edits.append({"t": brk, "op": "carve", "from": [sx + 1, 121, sz], "to": [sx + 1, 121, sz + 1]})
    edits.append({"t": brk + 0.55, "op": "carve", "from": [sx, 121, sz + 1], "to": [sx, 121, sz + 1]})
    path = [k for k in path if k[0] < brk - 0.1]
    yy = path[-1][2]
    path += [[brk, sx + 0.7, yy, sz + 0.7, sx + 1.6, 60, sz + 1.4], [12.0, sx + 0.85, yy - 0.15, sz + 0.75, sx + 1.8, 40, sz + 1.3]]
    return dict(
        id="r3_06", spin="block_dig_down", series="dig", episode=1, duration_s=12, fov_deg=82,
        caption="digging straight down. what could go wrong", caption_kind="relatable", hud="depth",
        title="i dug straight down into a fractal. how deep would you go?",
        description="it was hollow the whole time.",
        hashtags="#fractal #survival #shorts",
        world_size=size, world=world, edits=edits,
        sun_keys=[[0, 55, 30], [12, 55, 30]], fog_density=0.004, exposure=1.0,
        block_light={"strength": 2.0, "color": [1.0, 0.74, 0.42]},
        exposure_keys=[[0, 1.0], [brk, 1.0], [12, 1.5]],
        particles=[{"kind": "rise", "origin": [63, 41, 63], "spread": [26, 40, 26], "count": 60, "period": 5.0, "size": 0.25,
                    "color": [1.0, 0.5, 0.15], "bright": 3.0}],
        path=path, head_bob={"amp": 0.0, "step_hz": 0.0, "sway": 0.01, "roll_deg": 0.3},
        hud_items=[{"type": "value", "label": "depth", "keys": depth + [[12, depth[-1][1]]], "unit": "m"},
                   {"type": "feed", "events": [[brk + 0.3, "it's hollow. 81 m down"]], "hold": 2.0}],
        audio_bed={"wind": 0.35, "glass": "asmr_glass_tuned", "glass_gain": 0.55, "seed": 26},
        audio_cues=[[brk, "hush", 1.0], [brk + 0.2, "chime", 0.8]],
        cues={"break": brk}, reveal_at=brk,
        loop=False, audio_note="low wind + glass tuned; no digging sounds (they would tick); a hush and one chime when the floor opens",
    )


@spec
def s_r3_07():
    """Parkour across floating Menger sponge islands, ending on a giant sponge in the sky."""
    size = [256, 192, 256]
    import random
    rr = random.Random(12)
    isl = []                     # (x, y, z, level) of each island, the top face is y + 3^level
    x, y, z = 40, 96, 210
    isl.append((x, y, z, 2))
    for k in range(7):
        x += rr.choice([4, 5, 5])
        z -= rr.choice([4, 5, 6])
        y += rr.choice([0, 1, 1])
        isl.append((x, y, z, 1))
    big = (x + 2, y - 50, z - 60, 4)          # 81 wide, top 1 block above the last small one
    big = (big[0] - 20, y + 3 - 81 + 1, z - 70, 4)
    world = [{"op": "menger", "at": [i[0], i[1], i[2]], "level": i[3], "mat": "sponge"} for i in isl]
    world.append({"op": "menger", "at": [big[0], big[1], big[2]], "level": 4, "mat": "sponge", "mat2": "moss", "band": 27})
    world.append({"op": "trees", "region": [big[0] + 2, big[2] + 2, big[0] + 78, big[2] + 78], "count": 14, "seed": 3})
    world.append({"op": "fill", "from": [big[0], big[1] + 80, big[2]], "to": [big[0] + 80, big[1] + 80, big[2] + 80], "mat": "grass", "if_air": False})
    def topc(i):
        s_ = 3 ** i[3]
        return (i[0] + s_ / 2, i[1] + s_, i[2] + s_ / 2)
    jt = [1.0, 2.15, 3.05, 4.4, 5.4, 6.75, 7.85, 9.25]
    path = []
    cur = topc(isl[0])
    def look_from(p, q):
        return [q[0] + (q[0] - p[0]) * 3, q[1] - 1.0, q[2] + (q[2] - p[2]) * 3]
    nxt = topc(isl[1])
    path.append([0.0, cur[0] - 2.0, cur[1] + 1.62, cur[2] + 2.0, *look_from(cur, nxt)])
    land_pt = (big[0] + 12, big[1] + 81, big[2] + 66)
    targets = [topc(i) for i in isl[1:]] + [land_pt]
    for k, tj in enumerate(jt):
        a = cur
        b = targets[k]
        dur = 0.72
        for u in [0.0, 0.25, 0.5, 0.75, 1.0]:
            px = a[0] + (b[0] - a[0]) * u
            pz = a[2] + (b[2] - a[2]) * u
            py = a[1] + (b[1] - a[1]) * u + 1.3 * 4 * u * (1 - u) + 1.62
            nn = targets[k + 1] if k + 1 < len(targets) else (b[0] - 6, b[1], b[2] - 30)
            path.append([round(tj + dur * u, 3), px, py, pz, *look_from(b, nn)])
        cur = b
    # last 1.5 s: on the big sponge, turn round and look down at the islands and the drop
    path.append([11.2, land_pt[0] - 0.5, land_pt[1] + 1.62, land_pt[2] - 1.0, isl[3][0], isl[3][1] - 30, isl[3][2]])
    path.append([12.0, land_pt[0] - 0.6, land_pt[1] + 1.62, land_pt[2] - 1.2, isl[1][0], isl[1][1] - 45, isl[1][2] + 4])
    path.sort(key=lambda k: k[0])
    heights = [[k[0], k[2] - 1.62] for k in path]
    return dict(
        id="r3_07", spin="block_sky_parkour", series="parkour", episode=1, duration_s=12, fov_deg=86,
        caption="don't look down", caption_kind="dread", hud="jumps",
        title="8 jumps across fractal sky islands. how far would you get?",
        description="every island is a sponge. the last one is a big one.",
        hashtags="#fractal #parkour #shorts",
        world_size=size, world=world, sky_steps=10,
        sun_keys=[[0, 35, 140], [12, 35, 142]], fog_density=0.0028,
        path=path, head_bob={"amp": 0.03, "step_hz": 1.4, "sway": 0.02, "roll_deg": 1.0},
        hud_items=[{"type": "jumps", "keys": [[0, 0]] + [[tj + 0.72, k + 1] for k, tj in enumerate(jt)], "of": 8},
                   {"type": "value", "label": "height", "keys": heights, "unit": "m"}],
        audio_bed={"wind": 0.7, "glass": "asmr_glass", "glass_gain": 0.5, "seed": 27},
        audio_cues=[[jt[-1] + 0.72, "chime", 0.9]],
        cues={"jumps": jt, "landed": jt[-1] + 0.72}, reveal_at=jt[-1] + 0.72,
        loop=False, audio_note="wind bed + glass; no jump or landing sounds (they would fall into a rhythm); one chime on the last landing",
    )


@spec
def s_r3_08():
    """Block survival: step through a glowing gate in a gold sponge, come out in a world with a giant Mandelbulb."""
    size = [320, 128, 320]
    gx, gz = 186, 150
    G = 34
    world = [ISLAND,
             {"op": "trees", "region": [20, 20, 300, 300], "count": 140, "seed": 7, "keep_out": [gx + 9, gz + 9, 14]},
             {"op": "menger", "at": [gx, G, gz], "level": 2, "scale": 2, "mat": "gold"}]
    # glowing sheet in the sponge's central tunnel (6x6 blocks), facing +z
    world.append({"op": "fill", "from": [gx + 6, G + 6, gz + 8], "to": [gx + 11, G + 11, gz + 9], "mat": "gate"})
    V, info = built(world, size)
    cam_z0 = gz + 34
    y_at = top(V, gx + 9, cam_z0)
    sw = 10.25
    path = [
        [0.0, gx + 9.0, y_at + 1.62, cam_z0, gx + 9.0, G + 9, gz + 9],
        [5.0, gx + 9.0, max(y_at, G + 6) + 1.62, gz + 24, gx + 9.0, G + 9, gz + 9],
        [8.0, gx + 9.0, G + 6 + 1.62 + 0.3, gz + 18.5, gx + 9.0, G + 9, gz + 8],
        [sw, gx + 9.0, G + 6 + 1.62, gz + 9.2, gx + 9.0, G + 8.6, gz],
        # other side: same gate, now facing a world with a giant mandelbulb
        [sw + 0.02, 160.0, 60 + 1.62, 262.0, 160.0, 66, 150.0],
        [12.0, 160.0, 60 + 1.62, 258.0, 160.0, 74, 150.0],
    ]
    other = [{"op": "carve", "from": [0, 0, 0], "to": [319, 127, 319]},
             {"op": "fill", "from": [0, 0, 0], "to": [319, 8, 319], "mat": "deep"},
             {"op": "fill", "from": [0, 9, 0], "to": [319, 12, 319], "mat": "lava"},
             {"op": "bulb", "center": [160, 66, 150], "radius": 58, "mat": "deep", "rim": 0.25, "rim_mat": "ore"},
             {"op": "fill", "from": [150, 12, 254], "to": [170, 59, 274], "mat": "frame"},
             {"op": "fill", "from": [156, 60, 262], "to": [164, 60, 270], "mat": "gold"}]
    edits = [dict(o, t=sw) for o in other]
    edits[-1]["relight"] = True
    return dict(
        id="r3_08", spin="block_gate", series="the gate", episode=1, duration_s=12, fov_deg=80,
        caption="should i go in?", caption_kind="question", hud="day_bars",
        title="would you step through? (it's a mandelbulb on the other side)",
        description="day 4. found this in the middle of the island.",
        hashtags="#fractal #survival #shorts",
        world_size=size, world=world, edits=edits, tmax=700,
        sun_keys=[[0, 30, 120], [12, 30, 120]], fog_density=0.0022,
        sky_tint={"from": sw, "zenith": [0.10, 0.03, 0.12], "horizon": [0.55, 0.16, 0.12], "sun": [1.2, 0.45, 0.25],
                  "ambient": 0.9, "stars": 0.4, "sun_dir": [14, 200]},
        white_keys=[[0, 0], [sw - 0.45, 0.0], [sw, 0.95], [sw + 0.35, 0.0], [12, 0]],
        block_light={"strength": 2.0, "color": [1.0, 0.62, 0.35]},
        particles=[{"kind": "float", "origin": [gx + 9, G + 9, gz + 10], "spread": [8, 8, 4], "count": 50, "size": 0.06,
                    "color": [0.5, 0.95, 1.0], "bright": 3.0},
                   {"kind": "rise", "origin": [160, 13, 200], "spread": [140, 60, 100], "count": 80, "period": 6, "size": 0.5,
                    "color": [1.0, 0.45, 0.12], "bright": 3.0}],
        path=path, head_bob={"amp": 0.05, "step_hz": 1.8, "sway": 0.02, "roll_deg": 0.5},
        hud_items=[{"type": "day", "day": 4, "clock_keys": [[0, 13 * 60 + 10], [12, 13 * 60 + 13]]},
                   {"type": "bars", "hp": [[0, 0.9], [12, 0.9]], "food": [[0, 0.6], [12, 0.6]]}],
        audio_bed={"wind": 0.4, "glass": "asmr_glass_bowl", "glass_gain": 0.6, "seed": 28},
        audio_cues=[[sw - 1.6, "shimmer", 0.9], [sw, "hush", 1.0], [sw + 0.3, "boom", 0.5]],
        cues={"through": sw}, reveal_at=sw,
        loop=False, audio_note="wind bed + glass bowl; glassy shimmer and a hush going through, a far low rumble on the other side",
    )


ZOOM = dict(renderer="zoom3d", view_mode="first_person_3d", render_res=[720, 1280], supersample=2, out_dir="out/r3",
            audio_style="r3", ask_location="title", loop=True, loop_type="exact_zoom", payoff_end="no", seam_max=0.1,
            vignette=0.16, caption_y=470)


def crossings(T, c_cross, periods):
    """Times the camera passes into the next level: c(t) = 9^(-t/T) = c_cross (mod one period)."""
    t0 = -T * math.log(c_cross) / math.log(9)
    return [round(t0 + k * T, 3) for k in range(periods)]


@zspec
def s_r3z_01():
    """The arena inside the arena: dive into the gold sponge, inside it is the same arena 9x smaller, forever."""
    T, P = 5.0, 2
    cx = crossings(T, 0.5 / 3.0, P)                  # through the sponge's face: p.z = 3c = 0.5
    return dict(
        id="r3z_01", spin="arena_nest", series="the arena", episode=1, scene="arena_nest", duration_s=T * P, period_s=T,
        p0=[0.0, 0.6, 3.0], fov_deg=76, sway=0.6, exposure=1.15, saturation=1.25, ambient=0.75,
        sun=[0.5, 0.85, 0.55], sun_color=[1.6, 1.45, 1.2],
        caption="arena inside an arena", caption_kind="relatable", hud="arena_depth",
        title="how many arenas deep would you go?",
        description="12 on the pads, a gold sponge in the middle, and another arena inside it. it doesn't stop.",
        hashtags="#fractal #survival #shorts",
        hud_items=[{"type": "left", "keys": [[0, 12]]},
                   {"type": "left", "prefix": "arena", "keys": [[0, 1]] + [[t, k + 2] for k, t in enumerate(cx)]}],
        audio_bed={"wind": 0.5, "glass": "asmr_glass_chimes", "glass_gain": 0.55, "seed": 31},
        audio_cues=[[t, "hush", 0.55] for t in cx],
        cues={"next_arena": cx}, zoom_per_period=9,
        audio_note="wind bed + glass chimes, periodic so the loop wraps clean; a soft hush each time we pass into the next arena",
    )


@zspec
def s_r3z_02():
    """Mined one block and found a whole world in it; dive into that world's mined block, forever."""
    T, P = 5.0, 2
    cx = crossings(T, 6.75 / 21.35, P)              # past the rim of the hole we stand next to
    return dict(
        id="r3z_02", spin="block_nest", series="worlds deep", episode=1, scene="block_nest", duration_s=T * P, period_s=T,
        p0=[0.0, 20.6, 12.0], look=[0.0, -0.9, -1.0], fov_deg=76, sway=0.5, exposure=1.1, saturation=1.3,
        ambient=0.55, shadow_reach=6.0, fog=0.002, sun=[0.45, 0.85, 0.3], sun_color=[1.7, 1.55, 1.3],
        zenith=[0.22, 0.42, 0.85], horizon=[0.72, 0.78, 0.86],
        caption="found a world in 1 block", caption_kind="relatable", hud="worlds_deep",
        title="i mined 1 block and found a whole world inside. how deep?",
        description="every world has one block missing. there's another world in it.",
        hashtags="#fractal #survival #shorts",
        hud_items=[{"type": "left", "prefix": "world", "keys": [[0, 1]] + [[t, k + 2] for k, t in enumerate(cx)]}],
        audio_bed={"wind": 0.45, "glass": "asmr_glass_kalimba", "glass_gain": 0.55, "seed": 32},
        audio_cues=[[t, "hush", 0.55] for t in cx],
        cues={"next_world": cx}, zoom_per_period=9,
        audio_note="wind bed + glass kalimba, periodic so the loop wraps clean; a soft hush each time we drop into the next world",
    )


@zspec
def s_r3z_03():
    """The supply crate had another crate in it: an open crate in a block world, the next world inside it, forever."""
    T, P = 5.0, 2
    F = 0.375
    eye_w = (0.0, 1.62, 0.8)                         # standing at the crate, level coords
    p0 = [0.0, F + 9 * (eye_w[1] - F), 9 * eye_w[2]]
    cx = crossings(T, (1.0 - F) / (p0[1] - F), P)     # past the crate's rim (y = 1 in level coords)
    return dict(
        id="r3z_03", spin="crate_nest", series="supply drop", episode=1, scene="crate_nest", duration_s=T * P, period_s=T,
        p0=p0, look=[0.0, -0.84, -1.0], fov_deg=76, sway=0.5, exposure=1.1, saturation=1.25,
        ambient=0.55, shadow_reach=6.0, fog=0.002, sun=[0.5, 0.85, 0.25], sun_color=[1.7, 1.5, 1.25],
        zenith=[0.22, 0.42, 0.85], horizon=[0.74, 0.76, 0.80],
        caption="crate inside the crate", caption_kind="relatable", hud="drop_depth",
        title="opened the supply crate. there was another inside. how many?",
        description="every crate has a whole world in it. and that world has a crate.",
        hashtags="#fractal #survival #shorts",
        hud_items=[{"type": "left", "keys": [[0, 9]]},
                   {"type": "left", "prefix": "crate", "keys": [[0, 1]] + [[t, k + 2] for k, t in enumerate(cx)]}],
        audio_bed={"wind": 0.45, "glass": "asmr_glass_celesta", "glass_gain": 0.55, "seed": 33},
        audio_cues=[[t, "hush", 0.5] for t in cx],
        cues={"next_crate": cx}, zoom_per_period=9,
        audio_note="wind bed + glass celesta, periodic so the loop wraps clean; a soft hush each time we drop into the next crate",
    )


def main():
    ids = sys.argv[1:] or sorted(SPECS) + sorted(ZSPECS)
    for i in ids:
        s = dict(ZOOM, **ZSPECS[i]()) if i in ZSPECS else dict(COMMON, **SPECS[i]())
        json.dump(s, open(os.path.join(ROOT, "specs", f"{i}.json"), "w"), indent=1)
        print("wrote", f"specs/{i}.json")


if __name__ == "__main__":
    main()
