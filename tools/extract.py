"""Measure features from the rendered video files themselves, so the model works on
what viewers actually saw rather than on what the spec asked for.

Usage: python3 tools/extract.py out/z101.mp4 [more.mp4 ...]   -> data/features.csv
Each feature is tied to a signal YouTube names (see insights/algorithm.md):
  hook_*   -> stayed to watch (the first second decides the swipe)
  hold_*   -> percent viewed (is there a dead stretch to leave on)
  loop_*   -> rewatch (how clean is the restart, how many loops fit in typical attention)
  look_*   -> overall style knobs (saturation, brightness, colorfulness, detail)
"""
import sys, os, csv, subprocess, colorsys
import numpy as np

W, H, FPS = 90, 160, 10
TYPICAL_ATTENTION_S = 14      # our avg view duration sits at 12-16s whatever the video length


def frames(path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-vf", f"fps={FPS},scale={W}:{H}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3).astype(np.float32) / 255


def audio(path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-ac", "1", "-ar", "22050",
                          "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32)


def sat(f):
    mx, mn = f.max(-1), f.min(-1)
    return np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)


def colorfulness(f):                       # Hasler-Susstrunk
    rg = f[..., 0] - f[..., 1]
    yb = 0.5 * (f[..., 0] + f[..., 1]) - f[..., 2]
    return float(np.sqrt(rg.std() ** 2 + yb.std() ** 2) + 0.3 * np.sqrt(rg.mean() ** 2 + yb.mean() ** 2))


def detail(f):                             # edge density: how busy the picture is
    g = f.mean(-1)
    return float(np.abs(np.diff(g, axis=-1)).mean() + np.abs(np.diff(g, axis=-2)).mean())


def dhash_hex(rgb_frame):
    """64-bit horizontal difference perceptual hash (16-char hex) from an (H, W, 3) float frame."""
    from PIL import Image
    im = Image.fromarray((np.clip(rgb_frame, 0, 1) * 255).astype(np.uint8)).convert("L").resize((9, 8), Image.BILINEAR)
    arr = np.asarray(im, dtype=np.float32)
    bits = (arr[:, 1:] > arr[:, :-1]).flatten()
    val = 0
    for b in bits:
        val = (val << 1) | int(bool(b))
    return f"{val:016x}"


def onsets(a, dur, sr=22050):
    """Beats per second, from jumps in short-window energy. 0 for drones and risers."""
    if len(a) < sr:
        return 0
    hop = 512
    e = np.array([np.sqrt((a[i:i + hop] ** 2).mean()) for i in range(0, len(a) - hop, hop)])
    d = np.diff(e)
    thr = d.std() * 2.5
    peaks = [(i) for i in range(1, len(d) - 1) if d[i] > thr and d[i] >= d[i - 1] and d[i] >= d[i + 1]]
    return round(len(peaks) / dur, 2)


def measure(path):
    f = frames(path)
    n = len(f)
    dur = n / FPS
    lum = f.mean(-1)
    black = (lum < 0.04).mean(axis=(1, 2))               # per-frame share of black pixels
    s = sat(f)
    motion = np.abs(np.diff(lum, axis=0)).mean(axis=(1, 2))
    hook = slice(0, FPS)                                  # first second
    win = np.convolve(black, np.ones(FPS) / FPS, mode="valid") if n >= FPS else black
    a = audio(path)
    spec = np.abs(np.fft.rfft(a[: 22050 * 2] * np.hanning(min(len(a), 44100)))) if len(a) >= 44100 else np.array([0.0])
    freqs = np.fft.rfftfreq(44100, 1 / 22050) if len(a) >= 44100 else np.array([0.0])
    stem = os.path.basename(path).split(".")[0]
    vid_id = os.path.basename(os.path.dirname(os.path.abspath(path))) if stem == "video" else stem
    return {
        "id": vid_id,
        "dur_s": round(dur, 1),
        "hook_black_frac": round(float(black[hook].mean()), 3),
        "hook_saturation": round(float(s[hook].mean()), 3),
        "hook_brightness": round(float(lum[hook].mean()), 3),
        "hook_motion": round(float(motion[: FPS - 1].mean()), 4),
        "hook_detail": round(detail(f[hook]), 4),
        "hold_black_frac_mean": round(float(black.mean()), 3),
        "hold_worst_black_second": round(float(win.max()), 3),
        "hold_motion_mean": round(float(motion.mean()), 4),
        "hold_motion_cv": round(float(motion.std() / max(motion.mean(), 1e-6)), 3),   # pacing evenness
        "hold_color_change": round(float(np.abs(np.diff(f.mean(axis=(1, 2)), axis=0)).mean()), 4),
        "loop_seam_diff": round(float(np.abs(f[0] - f[-1]).mean()), 3),               # 0 = perfect loop
        "loop_end_black_center": round(float((lum[-1][H // 3: 2 * H // 3, W // 4: 3 * W // 4] < 0.04).mean()), 3),  # mini-set payoff in frame
        "loops_in_typical_attention": round(TYPICAL_ATTENTION_S / dur, 2),
        "look_saturation": round(float(s.mean()), 3),
        "look_brightness": round(float(lum.mean()), 3),
        "look_colorfulness": round(colorfulness(f), 3),
        "look_detail": round(detail(f), 4),
        "audio_rms": round(float(np.sqrt((a ** 2).mean())) if len(a) else 0, 3),
        "audio_onsets_per_s": onsets(a, dur),
        "audio_dynamics": round(float(np.percentile(np.abs(a), 99) / max(np.sqrt((a ** 2).mean()), 1e-6)), 2) if len(a) else 0,
        "audio_centroid_hz": round(float((freqs * spec).sum() / max(spec.sum(), 1e-9)), 0),
        "dhash_f0": dhash_hex(f[0]),
        "dhash_hook": dhash_hex(f[min(5, n - 1)]),
        "dhash_mid": dhash_hex(f[n // 2]),
    }


if __name__ == "__main__":
    rows = [measure(p) for p in sys.argv[1:]]
    old = {}
    if os.path.exists("data/features.csv"):
        old = {r["id"]: r for r in csv.DictReader(open("data/features.csv")) if r["id"] != "video"}
    for r in rows:
        old[r["id"]] = r
    with open("data/features.csv", "w", newline="") as fh:
        all_keys = list(rows[0].keys())
        for r in old.values():
            for k in r.keys():
                if k not in all_keys:
                    all_keys.append(k)
        w = csv.DictWriter(fh, fieldnames=all_keys)
        w.writeheader()
        w.writerows([old[k] for k in sorted(old)])
    print(f"{len(rows)} measured, {len(old)} total")
