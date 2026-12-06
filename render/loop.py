"""Seamless-loop helpers for render/zoom.py: file hygiene, seam easing, seam accents, and measurement.

Why this exists (measured by the lead in the real Shorts player, 2026-11-28): even a mathematically
perfect loop stops for 4-8 frames at every wrap. The last frame stays up 42-91 ms instead of 33 ms (the
player waits for the end of the longest track, and the audio runs a little past the video), then the
player seeks to 0 and frame 0 stays up 83-258 ms while its decoder restarts. We cannot remove the
decoder restart. We can (1) make the file as clean as possible so nothing of ours adds to the stop,
and (2) shape the picture and sound around the seam so the stop is less visible.

Spec keys read here (all optional):
  loop_hygiene   default true for loops. 48 kHz audio, exact sample count (1600 samples per frame),
                 no fade-to-silence at the ends, waveform continuity fixed at the wrap, frame count
                 rounded instead of truncated.
  align_av       true: snap duration to a whole number of 32-frame blocks (1.0667 s), the period at which
                 30 fps frames and 1024-sample AAC frames at 48 kHz line up exactly (9.6 s = 288 frames).
  seam_ease      {"half_s": 0.25, "floor": 0.3}: zoom speed eases down to `floor` x cruise over the last
                 and first `half_s` seconds (raised cosine). The loop stays exact: only the timing moves.
  seam_pulse     [0.22, 0.10]: blend toward white on frames 0, 1, ... so the player's hold on frame 0
                 reads as a flash on the beat.
  seam_accent    {"gain": 0.55, "duck": 0.5}: a soft mallet hit at t=0 and a short duck of the bed over
                 the last 0.15 s, so the audio restart lands on a hit after a breath instead of mid-note.

CLI:
  python3 render/loop.py probe out/hq/<id>.mp4 ...        ffprobe per-stream durations + decoded sample count
  python3 render/loop.py seam out/hq/<id>.mp4 ...         seam continuity (pixel + motion), JSON
  python3 render/loop.py sim out/<id>.json ...            simulated-player jerk scores
  python3 render/loop.py preview <out.mp4> <hold> id ...  side-by-side preview, loop x4 with simulated hold
"""
import sys, os, json, math, cmath, subprocess, wave
import numpy as np

FPS = 30
SR = 48000
SPF = SR // FPS            # 1600 audio samples per video frame at 48 kHz
ALIGN = 32                 # 32 frames = 51200 samples = 50 AAC frames of 1024


# ---------------------------------------------------------------- spec helpers
def is_loop(spec):
    """Same rule as zoom.render's loop_type: exact, or mini_match (non-Julia zoom without loop=plain)."""
    return spec.get("loop") == "exact" or (spec.get("loop") is None and spec.get("set") != "julia")


def hygiene(spec):
    return spec.get("loop_hygiene", True) and is_loop(spec)


def n_frames(spec):
    """Frame count. Hygiene rounds (7.619 s -> 229 frames, not 228); align_av snaps to 32-frame blocks."""
    dur = spec["duration_s"]
    if spec.get("align_av"):
        return max(ALIGN, int(round(dur * FPS / ALIGN)) * ALIGN)
    return int(round(dur * FPS)) if hygiene(spec) else int(dur * FPS)


# ---------------------------------------------------------------- timing (seam ease)
def speed_profile(u, dur, half_s, floor):
    """Relative zoom speed at phase u in [0, 1). 1 at cruise, `floor` right at the seam."""
    d = np.minimum(u, 1 - u) * dur
    w = np.where(d < half_s, 0.5 * (1 + np.cos(np.pi * np.clip(d / max(half_s, 1e-9), 0, 1))), 0.0)
    return 1 - (1 - floor) * w


_WARP = {}


def warp_phase(u, spec, nf):
    """Map frame phase u = f/nf to zoom phase x with x(0)=0, x(1)=1 and a periodic speed, so an exact
    loop stays exact. Without seam_ease this is the identity."""
    e = spec.get("seam_ease")
    if not e:
        return u
    key = (nf, spec["duration_s"], e["half_s"], e["floor"])
    if key not in _WARP:
        fine = 64
        uu = (np.arange(nf * fine) + 0.5) / (nf * fine)
        s = speed_profile(uu, nf / FPS, e["half_s"], e["floor"])
        cum = np.concatenate([[0], np.cumsum(s)])
        _WARP[key] = cum / cum[-1]
    cum = _WARP[key]
    pos = u * (len(cum) - 1)
    i = min(int(pos), len(cum) - 2)
    return float(cum[i] + (cum[i + 1] - cum[i]) * (pos - i))


def keyframe_maxiter(g, k, nk, m_end, default):
    """Iteration cap for keyframe k. zoom.keyframes ramps 500 -> m_end. For an exact loop whose opening needs more
    than 500 iterations (sd01, the Julia dendrite at width 1e-4) the first keyframes come out mostly black, so frame 0
    is a small picture on black and the wrap jumps (seam step 8x). exact_full_iter: start at m_end and add the m*p
    iterations the zoom adds, so every keyframe resolves the same detail and the loop closes."""
    if g.get("full_iter") and g.get("exact"):
        ex = g["exact"]
        return int(m_end + ex["m"] * ex["p"] * k / (nk - 1))
    return default


def periodic_seg(seg, spec):
    """zoom.render spends less time on mostly-black keyframe segments (seg = time weight per segment, the
    zoom speed is 1/seg). Speed is then a step function that can differ a lot between the last and the first
    segment, so the zoom speed jumps at the wrap (n507: the first frame step ran at 0.57x the last one).
    For loops: smooth the weights circularly (3 taps) and give the first and last segment the same weight,
    so the speed is continuous across the wrap and steadier between keyframes. Total time is unchanged."""
    if not hygiene(spec) or len(seg) < 3 or spec.get("loop_keep_weights"):
        return seg
    tot = seg.sum()
    s = (np.roll(seg, 1) + 2 * seg + np.roll(seg, -1)) / 4
    s[0] = s[-1] = 0.5 * (s[0] + s[-1])
    return s * tot / s.sum()


# ---------------------------------------------------------------- picture (seam pulse)
def post_frame(img, f, nf, spec):
    """Brightness pulse on the first frames after the seam (PIL image in, PIL image out)."""
    p = spec.get("seam_pulse")
    if not p or f >= len(p) or p[f] <= 0:
        return img
    from PIL import Image
    return Image.blend(img, Image.new("RGB", img.size, (255, 255, 255)), float(p[f]))


# ---------------------------------------------------------------- audio
def fix_wrap(sig, sr=SR, ms=8):
    """Make the waveform continuous across the wrap: the value that would follow the last sample (linear
    prediction) is pulled onto sample 0 with a short raised-cosine correction on the tail."""
    pred = 2 * sig[-1] - sig[-2]
    d = sig[0] - pred
    typical = np.abs(sig[2:] - 2 * sig[1:-1] + sig[:-2])      # the same prediction error inside the signal
    if abs(d) <= 4 * np.percentile(typical, 99):
        return sig, float(abs(d))                             # already continuous: leave it alone
    k = int(sr * ms / 1000)
    w = 0.5 * (1 - np.cos(np.pi * np.arange(1, k + 1) / k))
    sig = sig.copy()
    sig[-k:] += d * w
    return sig, float(abs(d))


def accent(n, sr, base_hz, gain=0.55, duck=0.5, duck_s=0.15):
    """(additive hit, multiplicative bed envelope), both periodic over n samples."""
    t = np.arange(n) / sr
    f0 = base_hz * 8                                   # three octaves over the pad root
    atk = np.clip(t / 0.003, 0, 1)
    hit = atk * (np.sin(2 * np.pi * f0 * t) * np.exp(-t / 0.35)
                 + 0.5 * np.sin(2 * np.pi * f0 * 2.76 * t) * np.exp(-t / 0.12)
                 + 0.8 * np.sin(2 * np.pi * 55 * t * np.exp(-6 * t)) * np.exp(-t / 0.09))
    dur = n / sr
    tail = np.clip((t - (dur - duck_s)) / duck_s, 0, 1)    # 0 -> 1 over the last duck_s
    head = np.clip(1 - t / 0.25, 0, 1)                      # 1 -> 0 over the first 0.25 s
    dip = np.maximum(0.5 * (1 - np.cos(np.pi * tail)), 0.5 * (1 - np.cos(np.pi * head)))
    env = 1 - (1 - duck) * dip
    return gain * hit, env


def make_loop_audio(path, spec, nf, rate):
    """Write a 48 kHz mono wav whose length is exactly nf video frames and that wraps continuously.
    Uses zoom.make_audio for the sound itself (no fades), then fixes the wrap and adds the accent."""
    import zoom
    n = nf * SPF
    dur = n / SR
    tmp = path + ".raw.wav"
    style = spec.get("audio_style", "riser")
    # The riser's voice phases do not close over one cycle. Render two cycles (same whole number of octaves
    # per cycle) and crossfade the start of the cycle with its natural continuation, so the wrap carries on
    # exactly where the last sample was heading. pad is periodic by construction; beat styles start on a hit.
    two = style in ("riser", "sfx")
    if style == "riser":
        octs = max(1, round(dur * rate / 3))
        rate = 3 * octs / dur
    asmr = style.startswith("asmr_")     # render/asmr.py: periodic over exactly n samples, mastered to -16 LUFS
    bpm = zoom.make_audio(tmp, 2 * dur if two else dur, spec.get("pitch_semitones", 0.0), rate, style,
                          spec.get("bpm", 120), sr=SR, fade=False, n=n if asmr else None, spec=spec if asmr else None)
    with wave.open(tmp) as w:
        sig = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32767
    os.remove(tmp)
    sig = np.concatenate([sig, np.zeros(max(0, (2 if two else 1) * n - len(sig)))])
    if two:
        xf = int(0.04 * SR)
        wgt = 0.5 * (1 - np.cos(np.pi * np.arange(xf) / xf))
        head = sig[:xf] * wgt + sig[n:n + xf] * (1 - wgt)    # sample 0 == the sample after the last one
        sig = np.concatenate([head, sig[xf:n]])
    sig = sig[:n]
    if len(sig) and spec.get("audio_style") != "silent":
        sig, jump = fix_wrap(sig)
        a = spec.get("seam_accent")
        if a:
            hit, env = accent(n, SR, 55.0 * 2 ** (spec.get("pitch_semitones", 0.0) / 12), a.get("gain", 0.55), a.get("duck", 0.5))
            sig = sig * env + hit
        if not asmr:                     # asmr styles keep their loudness (a peak normalize would undo it)
            sig = sig / max(np.abs(sig).max(), 1e-9) * 0.7
        elif a:
            sig = sig * min(1.0, 10 ** (-2 / 20) / max(np.abs(sig).max(), 1e-9))
    else:
        jump = 0.0
    pcm = (sig * 32767).astype(np.int16)
    with wave.open(path, "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return bpm, round(jump, 4), n


def ffmpeg_audio_args(spec):
    """Encoder args for the mux. Hygiene: 48 kHz AAC, and no -shortest (both tracks are exact already)."""
    if hygiene(spec):
        return ["-c:a", "aac", "-b:a", "128k", "-ar", str(SR)]
    return ["-c:a", "aac", "-b:a", "128k", "-shortest"]


# ---------------------------------------------------------------- measurement
def probe(path):
    """Per-stream durations, start times, edit-list-applied decoded audio sample count."""
    q = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                   "stream=codec_type,duration,start_time,nb_frames,sample_rate:format=duration",
                                   "-of", "json", path], capture_output=True, text=True).stdout)
    out = {"file": path, "bytes": os.path.getsize(path), "container_s": float(q["format"]["duration"])}
    for s in q["streams"]:
        k = s["codec_type"]
        out[f"{k}_s"] = float(s["duration"]); out[f"{k}_start"] = float(s["start_time"]); out[f"{k}_packets"] = int(s["nb_frames"])
        if k == "audio":
            out["audio_sr"] = int(s["sample_rate"])
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:a", "-f", "s16le", "-ac", "1", "-"],
                         capture_output=True).stdout
    out["audio_decoded_samples"] = len(raw) // 2
    if "audio_sr" in out:
        out["audio_decoded_s"] = round(out["audio_decoded_samples"] / out["audio_sr"], 6)
        # AAC encoder: 1024 priming samples + padding to a whole frame are in the packets, the edit list hides them
        out["aac_overhang_ms_without_editlist"] = round((out["audio_packets"] * 1024 / out["audio_sr"] - out["video_s"]) * 1000, 1)
        a = np.frombuffer(raw, np.int16).astype(np.float64) / 32767
        if len(a) > 4:
            step = np.abs(np.diff(a)).mean()
            out["audio_wrap_jump_vs_mean_step"] = round(float(abs(a[0] - (2 * a[-1] - a[-2])) / max(step, 1e-9)), 2)
    # keyframe at 0 and no duplicate at the seam is checked in seam()
    k = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "frame=key_frame,pict_type",
                        "-read_intervals", "%+#1", "-of", "csv=p=0", path], capture_output=True, text=True).stdout.split()
    out["frame0"] = k[0] if k else ""
    return out


def gray_frames(path, w=270, h=480):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-vf", f"scale={w}:{h}:flags=area", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32) / 255


def flow_mag(a, b):
    """Mean optical-flow magnitude between two gray frames (Farneback via OpenCV if present, else a
    gradient-normalised difference, which is proportional to flow for small motion)."""
    try:
        import cv2
        f = cv2.calcOpticalFlowFarneback((a * 255).astype(np.uint8), (b * 255).astype(np.uint8), None, 0.5, 3, 21, 3, 5, 1.1, 0)
        return float(np.sqrt((f ** 2).sum(-1)).mean())
    except ImportError:
        gy, gx = np.gradient((a + b) / 2)
        g = np.sqrt(gx ** 2 + gy ** 2)
        return float(np.abs(b - a).sum() / max(g.sum(), 1e-9))


def seam(path):
    """Seam continuity at full frame rate. pixel: |frame0 - last| over the median consecutive diff
    (1.0 means the wrap looks like any other frame step; 0 would mean a duplicate frame). motion: the
    flow magnitude across the wrap over the median flow magnitude mid-video."""
    f = gray_frames(path)
    n = len(f)
    d = np.abs(np.diff(f, axis=0)).mean(axis=(1, 2))
    wrap = float(np.abs(f[0] - f[-1]).mean())
    mid = slice(n // 4, 3 * n // 4)
    fl_mid = [flow_mag(f[i], f[i + 1]) for i in range(n // 2 - 4, n // 2 + 4)]
    fl_wrap = flow_mag(f[-1], f[0])
    fl_near = [flow_mag(f[i], f[i + 1]) for i in (0, 1, n - 3, n - 2)]
    return {"file": os.path.basename(path), "frames": n, "wrap_diff": round(wrap, 4),
            "step_diff_median": round(float(np.median(d[mid])), 4),
            "pixel_wrap_ratio": round(wrap / max(float(np.median(d[mid])), 1e-9), 3),
            "seam_step_ratio_neighbors": round(wrap / max(float(np.mean(np.r_[d[:2], d[-2:]])), 1e-9), 3),
            "flow_wrap": round(fl_wrap, 3), "flow_mid_median": round(float(np.median(fl_mid)), 3),
            "flow_near_seam": [round(x, 3) for x in fl_near],
            "flow_wrap_ratio": round(fl_wrap / max(float(np.median(fl_mid)), 1e-9), 3),
            "dup_at_seam": bool(wrap < 0.1 * float(np.median(d[mid])))}


# ---------------------------------------------------------------- simulated player
# Player models from the lead's requestVideoFrameCallback measurements (desktop Chrome, Shorts):
#   last frame shown 33 ms + extra_last (1-2 frames), seek ~5 ms, frame 0 held `hold` frames total.
#   "pause": playback resumes at frame 1 after the hold (timeline delayed).
#   "catchup": the clock kept running, so after the hold the player shows the frame due now (skips).
CASES = [dict(name=f"last+{el} hold{h} {m}", extra_last=el, hold=h, mode=m)
         for m in ("pause", "catchup") for el in (1, 2) for h in (3, 5, 8)]


def displayed(x, case, loops=3):
    """Zoom progress x per frame (one cycle, x[0]=0, period 1) -> displayed progress on a 1/30 s grid
    over `loops` cycles with the player's wrap behaviour. Unwrapped (adds 1 per cycle)."""
    n = len(x)
    seq = []
    for c in range(loops):
        if c == 0:
            seq += [c + x[i] for i in range(n)]
            continue
        seq += [seq[-1]] * case["extra_last"]          # last frame held longer
        h = case["hold"]
        seq += [c + x[0]] * h                          # frame 0 held h frames in total
        if case["mode"] == "pause":
            start = 1
        else:
            start = min(h + case["extra_last"], n - 1)  # catch up with the wall clock
        seq += [c + x[i] for i in range(start, n)]
    return np.array(seq)


def jerk_scores(x, case):
    """Scores, all in units of cruise speed (speed per 1/30 s frame) so variants compare:
      jerk: sum of squared frame-to-frame speed changes over a window around the wrap. A full stop and
            restart at cruise is 1^2 + 1^2 = 2.0; the same speed change spread over many frames scores
            near 0. (Total variation would not do: it is 2.0 for any path down to 0 and back.)
      max_step: the largest single-frame speed change in the window (1.0 = cruise to dead stop).
      seam_rms: rms of (speed - cruise) over the window, played through the player.
      jump: catch-up skip after the hold, in cruise frames (0 in pause mode)."""
    n = len(x)
    v_true = np.diff(np.r_[x, 1 + x[0]])
    cruise = float(np.median(v_true))
    seq = displayed(x, case)
    v = np.diff(seq) / cruise
    w0 = n
    win = slice(max(0, w0 - 24), w0 + case["extra_last"] + case["hold"] + 24)
    vv = v[win]
    dv = np.diff(vv)
    start = min(case["hold"] + case["extra_last"], n - 1)
    jump = float((x[start] - x[0]) / cruise) if case["mode"] == "catchup" else 0.0
    return dict(jerk=round(float((dv ** 2).sum()), 3), max_step=round(float(np.abs(dv).max()), 3),
                seam_rms=round(float(np.sqrt(((vv - 1) ** 2).mean())), 3), jump=round(jump, 2))


def pacing_cost(x):
    """How visible the deliberate slow-down is on a perfect player: rms of speed/cruise - 1 over the cycle."""
    v = np.diff(np.r_[x, 1 + x[0]])
    v = v / np.median(v)
    return round(float(np.sqrt(((v - 1) ** 2).mean())), 3), round(float(v.min()), 3)


def progress_from_meta(m):
    """Per-frame zoom progress from <id>.json (frame_zoom_log10), normalised so a cycle is 1."""
    z = np.array(m["frame_zoom_log10"], float)
    total = m["depth_doublings_actual"] * math.log10(2)
    return z / total


def sim(meta_paths):
    rows = []
    for p in meta_paths:
        m = json.load(open(p))
        x = progress_from_meta(m)
        pc, vmin = pacing_cost(x)
        r = {"id": m["id"], "pacing_rms": pc, "seam_speed": vmin}
        allj = []
        for c in CASES:
            s = jerk_scores(x, c)
            allj.append(s)
            r[c["name"]] = s
        for mode in ("pause", "catchup"):
            sub = [s for s, c in zip(allj, CASES) if c["mode"] == mode]
            for k in ("jerk", "max_step", "seam_rms") + (("jump",) if mode == "catchup" else ()):
                r[f"{mode}_{k}"] = round(float(np.mean([s[k] for s in sub])), 3)
        rows.append(r)
    return rows


def image_sim(path, case, loops=3):
    """Image-based check of the same thing: motion energy (mean |diff| between displayed frames) through
    the simulated player, seam window over mid-video. Includes the flash, so D/E score the pulse too."""
    f = gray_frames(path, 135, 240)
    n = len(f)
    idx = []
    for c in range(loops):
        if c == 0:
            idx += list(range(n)); continue
        idx += [n - 1] * case["extra_last"] + [0] * case["hold"]
        idx += list(range(1 if case["mode"] == "pause" else min(case["hold"] + case["extra_last"], n - 1), n))
    e = np.array([np.abs(f[b] - f[a]).mean() for a, b in zip(idx[:-1], idx[1:])])
    base = float(np.median(e[n // 4: 3 * n // 4]))
    w = e[n - 18: n + case["extra_last"] + case["hold"] + 18] / base
    return round(float(np.abs(np.diff(w)).sum()), 2), round(float(np.sqrt(((w - 1) ** 2).mean())), 3)


# ---------------------------------------------------------------- mini_match geometry
def refine_mini(spec, w=108, h=192):
    """mini_match loops end on the opening frame mapped onto a mini set, c -> nuc + s*c. The size s comes from
    an estimate times a fudge (end_frame_scale 1.5). Fit the complex s (scale and rotation) so the end frame's
    interior mask matches the opening frame's, and report the colour mismatch that is left.
    Returns dict with the current and refined s, mask mismatch, and colour mismatch for both."""
    import zoom
    from scipy.optimize import minimize
    kind = spec["set"]
    C0, W0 = zoom.OPEN[kind]
    nuc, s_est, period = zoom.find_target(kind, complex(*spec["seed"]), spec["depth_doublings"],
                                          tuple(spec.get("valley", (-0.7453, 0.1127))))
    s_cur = s_est * spec.get("end_frame_scale", 1.5 if kind == "mandelbrot" else 1.0)
    u0 = W0 / w
    K = zoom.KINDS[kind]
    mi_end = max(4000, 8 * period)
    nu0 = zoom.escape(C0.real, C0.imag, u0, 0.0, w, h, 500, K, 0.0, 0.0)

    def end(s):
        c = nuc + s * C0; u = u0 * s
        return zoom.escape(c.real, c.imag, u.real, u.imag, w, h, mi_end, K, 0.0, 0.0)

    m0 = nu0 < 0

    def mask_err(v):
        return float(((end(complex(v[0], v[1])) < 0) != m0).mean())

    lut = zoom.build_lut(spec["palette"], spec.get("saturation", 1.0), spec.get("hue_shift", 0.0))
    dens, ph = spec.get("color_density", 0.09), spec.get("color_phase", 0.0)
    img0 = zoom.colorize(nu0, lut, dens, ph).astype(np.float32)

    def color_err(nu):
        return float(np.abs(zoom.colorize(nu, lut, dens, ph).astype(np.float32) - img0).mean() / 255)

    best = None
    for sc in (0.6, 0.8, 1.0, 1.25, 1.5, 1.8, 2.2):        # coarse scale sweep first: the mask error is bumpy
        for rot in (-0.15, 0, 0.15):
            s = s_est * sc * complex(math.cos(rot), math.sin(rot))
            e = mask_err([s.real, s.imag])
            if best is None or e < best[0]:
                best = (e, s)
    r = minimize(mask_err, [best[1].real, best[1].imag], method="Nelder-Mead",
                 options=dict(xatol=abs(s_est) * 1e-3, fatol=1e-4, maxiter=200, initial_simplex=[
                     [best[1].real, best[1].imag], [best[1].real * 1.05, best[1].imag],
                     [best[1].real, best[1].imag + abs(best[1]) * 0.05]]))
    s_ref = complex(*r.x)
    nu_c, nu_r = end(s_cur), end(s_ref)
    # best iteration offset: colours after subtracting kappa from the end frame's escape counts
    ext = (nu_r > 0) & (nu0 > 0)
    kappa = float(np.median(nu_r[ext] - nu0[ext])) if ext.any() else 0.0
    nu_k = np.where(nu_r > 0, np.maximum(nu_r - kappa, 0.01), nu_r)
    return {"id": spec["id"], "period": period, "s_est": [s_est.real, s_est.imag], "scale_cur_over_est": spec.get("end_frame_scale", 1.5),
            "scale_ref_over_est": round(abs(s_ref) / abs(s_est), 3), "rot_ref_deg": round(math.degrees(cmath.phase(s_ref / s_est)), 2),
            "mask_err_cur": round(mask_err([s_cur.real, s_cur.imag]), 4), "mask_err_ref": round(mask_err(r.x), 4),
            "color_err_cur": round(color_err(nu_c), 4), "color_err_ref": round(color_err(nu_r), 4),
            "kappa_iters": round(kappa, 1), "color_err_ref_offset": round(color_err(nu_k), 4)}


def morph_seam(spec, src, dst, morph_s=0.5):
    """Seam morph for mini_match loops. The last frame of a mini_match zoom is the opening frame mapped onto a
    mini set, which is only roughly a copy of the full set (mask mismatch 7-29%, see refine_mini). Over the last
    `morph_s` seconds, dissolve each frame into the true view the zoom would show if it were zooming into frame 0
    from further out (same camera path, one cycle earlier, rendered directly). The last frame then is the view one
    step before frame 0, so the wrap becomes an ordinary frame step in both pixels and motion.
    src: the raw render (out/<id>.mp4, with out/<id>.json beside it). dst: output mp4 (audio copied)."""
    import zoom
    from PIL import Image
    m = json.load(open(os.path.splitext(src)[0] + ".json"))
    g = zoom.geometry(spec)
    L, P, C0, W0 = g["L"], g["P"], g["C0"], g["W0"]
    zl = np.array(m["frame_zoom_log10"])
    prog = zl * math.log(10) / -L.real                     # 0 .. ~1 over the clip
    nf = len(zl); K = max(2, int(round(morph_s * FPS)))
    lut = zoom.build_lut(spec["palette"], spec.get("saturation", 1.0), spec.get("hue_shift", 0.0))
    dens, ph = spec.get("color_density", 0.09), spec.get("color_phase", 0.0)
    OW, OH, KW, KH = zoom.OW, zoom.OH, zoom.KW, zoom.KH
    pre = []
    for f in range(nf - K, nf):
        sk = cmath.exp(L * (prog[f] - 1))
        c = P + (C0 - P) * sk
        u = W0 / KW * sk
        nu = zoom.escape(c.real, c.imag, u.real, u.imag, KW, KH, 500, zoom.KINDS[g["kind"]], 0.0, 0.0)
        pre.append(np.asarray(Image.fromarray(zoom.colorize(nu, lut, dens, ph)).resize((OW, OH), Image.LANCZOS), np.float32))
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", src, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, OH, OW, 3).copy()
    for j, f in enumerate(range(nf - K, nf)):
        t = (j + 1) / K
        a = t * t * (3 - 2 * t)
        fr[f] = np.clip(fr[f] * (1 - a) + pre[j] * a, 0, 255).astype(np.uint8)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}", "-r", str(FPS),
                           "-i", "-", "-i", src, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf",
                           "16" if zoom.HQ else "22", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", dst], stdin=subprocess.PIPE)
    ff.stdin.write(fr.tobytes()); ff.stdin.close(); ff.wait()
    return dst


# ---------------------------------------------------------------- previews
def preview(out, case, paths, labels, loops=4, w=360, h=640, with_audio=None):
    """Grid preview at 60 fps: every source frame shown 2 refreshes, last frame + extra_last, frame 0 held
    `hold` frames, pause model. Repeats the loop `loops` times. with_audio: wav/mp4 path whose audio is
    played with the same timeline (silence while frozen)."""
    from PIL import Image, ImageDraw, ImageFont
    clips = []
    for p in paths:
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", p, "-vf", f"scale={w}:{h}:flags=area", "-f", "rawvideo",
                              "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        clips.append(np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3))
    cols = min(3, len(clips)); rows = math.ceil(len(clips) / cols)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 26)
    except OSError:
        font = ImageFont.load_default()

    def timeline(n):
        t = []
        for c in range(loops):
            if c > 0 and case:
                t += [n - 1] * (2 * case["extra_last"]) + [0] * (2 * case["hold"] - 2)
            t += [i for i in range(n) for _ in (0, 1)]
        return t
    tls = [timeline(len(c)) for c in clips]
    T = max(len(t) for t in tls)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{cols * w}x{rows * h}",
           "-r", "60", "-i", "-"]
    wav = None
    if with_audio:
        wav = out + ".wav"
        a = subprocess.run(["ffmpeg", "-v", "error", "-i", with_audio, "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                           capture_output=True).stdout
        a = np.frombuffer(a, np.int16)
        spr = SR // 60
        parts = []
        for c in range(loops):
            if c > 0 and case:
                parts.append(np.zeros(spr * (2 * case["extra_last"] + 2 * case["hold"] - 2), np.int16))
            parts.append(a)
        with wave.open(wav, "w") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR); wf.writeframes(np.concatenate(parts).tobytes())
        cmd += ["-i", wav, "-c:a", "aac", "-b:a", "128k"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for k in range(T):
        canvas = Image.new("RGB", (cols * w, rows * h))
        for j, (c, t) in enumerate(zip(clips, tls)):
            im = Image.fromarray(c[t[min(k, len(t) - 1)]])
            d = ImageDraw.Draw(im)
            d.text((12, 10), labels[j], font=font, fill=(255, 255, 255), stroke_width=3, stroke_fill=(0, 0, 0))
            canvas.paste(im, ((j % cols) * w, (j // cols) * h))
        ff.stdin.write(canvas.tobytes())
    ff.stdin.close(); ff.wait()
    if wav:
        os.remove(wav)
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "probe":
        for p in a[1:]:
            print(json.dumps(probe(p)))
    elif a[0] == "seam":
        for p in a[1:]:
            print(json.dumps(seam(p)))
    elif a[0] == "sim":
        for r in sim(a[1:]):
            print(json.dumps({k: v for k, v in r.items() if not isinstance(v, dict)}))
    elif a[0] == "imgsim":
        # imgsim <mp4> ... : image-based jerk (includes flashes), mean over the player cases
        for p in a[1:]:
            res = {m: np.mean([image_sim(p, c) for c in CASES if c["mode"] == m], axis=0).round(3).tolist()
                   for m in ("pause", "catchup")}
            print(json.dumps({"file": os.path.basename(p), "img_jerk_rms": res}))
    elif a[0] == "mini":
        # mini <spec.json> ... : fit the mini_match end frame, report mask and colour mismatch
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        for p in a[1:]:
            print(json.dumps(refine_mini(json.load(open(p)))), flush=True)
    elif a[0] == "reaudio":
        # reaudio <id> ... : rebuild the loop audio from videos/<id>/spec.json and remux it onto out/<id>.mp4 (video
        # stream copied untouched). Used when only the sound changes (arp/pad -> riser on 2026-11-28).
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        for vid in a[1:]:
            spec = json.load(open(f"videos/{vid}/spec.json")); meta = json.load(open(f"out/{vid}.json"))
            nf = len(meta["frame_zoom_log10"]); dur = nf / FPS
            wav = f"out/{vid}.loop.wav"
            bpm, jump, ns = make_loop_audio(wav, spec, nf, meta["depth_doublings_actual"] / dur / 3.5)
            subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", f"out/{vid}.mp4", "-i", wav, "-map", "0:v", "-map", "1:a",
                                   "-c:v", "copy", *ffmpeg_audio_args(spec), "-movflags", "+faststart", f"out/{vid}.re.mp4"])
            os.replace(f"out/{vid}.re.mp4", f"out/{vid}.mp4"); os.remove(wav)
            meta.update(audio_style=spec.get("audio_style"), audio_bpm=bpm, audio_wrap_jump=jump, audio_samples=ns)
            json.dump(meta, open(f"out/{vid}.json", "w"), indent=1)
            print("reaudio", vid, spec.get("audio_style"), ns, flush=True)
    elif a[0] == "morph":
        # morph <spec.json> <src.mp4> <dst.mp4> [seconds]
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        print(morph_seam(json.load(open(a[1])), a[2], a[3], float(a[4]) if len(a) > 4 else 0.5))
    elif a[0] == "sweep":
        # analytic: speed-only scores for a grid of seam eases on a 288-frame loop, no render needed
        nf = 288
        for half in (0.0, 0.15, 0.25, 0.4, 0.5, 0.75):
            for fl in (1.0, 0.5, 0.3, 0.15, 0.1, 0.05):
                if (half == 0) != (fl == 1.0):
                    continue
                sp = {"duration_s": nf / FPS, "seam_ease": {"half_s": half, "floor": fl} if half else None}
                x = np.array([warp_phase(f / nf, sp, nf) for f in range(nf)])
                pc, vmin = pacing_cost(x)
                sc = {m: np.mean([[jerk_scores(x, c)[k] for k in ("jerk", "max_step")] for c in CASES if c["mode"] == m], axis=0).round(3).tolist()
                      for m in ("pause", "catchup")}
                print(json.dumps({"half_s": half, "floor": fl, "pacing_rms": pc, "pause[jerk,max_step]": sc["pause"],
                                  "catchup[jerk,max_step]": sc["catchup"]}))
