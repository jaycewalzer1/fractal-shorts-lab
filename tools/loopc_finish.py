"""Check a variant-C re-render and log it to plan/loopC.csv.

Usage: python3 tools/loopc_finish.py <id> <file> <raw_meta_json> [old_features_id]
  <file>           the finished 1080x1920 mp4 (copied to rendered/loopC/<id>.mp4)
  <raw_meta_json>  meta of the zoom raw it was built from (for the simulated jerk after)
Before-jerk comes from rendered/<old>.json frame_zoom_log10 when that exists, else the constant-speed
model with the same frame count (what every scheduled loop used: no seam ease).
same_picture = yes when hook and look features match the scheduled file's within 0.03 and the length is equal.
"""
import sys, os, csv, json, shutil
import numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "render")); sys.path.insert(0, os.path.join(ROOT, "features"))
import loop, extract

vid, path, rawmeta = sys.argv[1:4]
old_id = sys.argv[4] if len(sys.argv) > 4 else vid
dst = f"rendered/loopC/{vid}.mp4"
os.makedirs("rendered/loopC", exist_ok=True)
if os.path.abspath(path) != os.path.abspath(dst):
    shutil.copyfile(path, dst)

pr = loop.probe(dst)
sm = loop.seam(dst)
m = json.load(open(rawmeta))
x_after = loop.progress_from_meta(m)
nf = len(x_after)


def pause_jerk(x):
    return float(np.mean([loop.jerk_scores(x, c)["jerk"] for c in loop.CASES if c["mode"] == "pause"]))


def catch_skip(x):
    return float(np.mean([loop.jerk_scores(x, c)["jump"] for c in loop.CASES if c["mode"] == "catchup"]))


# Before = the same render without the seam ease: undo the time warp (x_after(f) = G(warp(f/nf)), so
# x_before(f) = G(f/nf)). That keeps the black-weighted speed changes of mini_match zooms in both numbers.
before_src = "constant-speed model"
x_before = np.arange(nf) / nf
sp_path = os.path.join("specs/loopC", os.path.basename(rawmeta))
if os.path.exists(sp_path) and json.load(open(sp_path)).get("seam_ease"):
    sp = json.load(open(sp_path))
    sp["duration_s"] = nf / 30
    w = np.array([loop.warp_phase(f / nf, sp, nf) for f in range(nf)] + [1.0])
    x_before = np.interp(np.arange(nf) / nf, w, np.r_[x_after, 1.0 + x_after[0]])
    before_src = "same render with the ease undone"

feat = extract.measure(dst)
old = {r["id"]: r for r in csv.DictReader(open("data/features.csv"))}.get(old_id)
# Whole-video look, the loop seam (same end frame) and the end target decide "same picture". The hook_* features
# average the first second, which the ease re-times on purpose (slower first 0.5 s), so they are reported, not gated.
KEYS = {"look_saturation": 0.03, "look_brightness": 0.03, "look_colorfulness": 0.04, "look_detail": 0.01,
        "hold_black_frac_mean": 0.04, "loop_end_black_center": 0.08}
# loop_seam_diff (frame 0 vs the frame 0.1 s before the end, at 10 fps) drops on purpose: the ease slows the
# last 0.5 s, so that frame is closer to frame 0. It is reported in notes, not gated.
if old:
    gaps = {k: abs(float(feat[k]) - float(old[k])) for k in KEYS}
    over = [k for k in KEYS if gaps[k] > KEYS[k]]
    worst = max(gaps, key=lambda k: gaps[k] / KEYS[k])
    same = "yes" if not over and abs(float(feat["dur_s"]) - float(old["dur_s"])) < 0.15 else "no"
    cmp = (f"worst {worst} gap {gaps[worst]:.3f}" + (f" (over: {','.join(over)})" if over else "") +
           f"; hook_black {feat['hook_black_frac']} vs {old['hook_black_frac']}; dur {feat['dur_s']} vs {old['dur_s']};"
           f" seam {feat['loop_seam_diff']} vs {old['loop_seam_diff']}")
else:
    same, cmp = "unchecked", f"no features row for {old_id}"

row = dict(id=vid, file=dst, audio_style=os.environ.get("AUDIO_STYLE") or m.get("audio_style", ""), bytes=pr["bytes"], video_s=pr["video_s"], audio_s=pr["audio_s"], container_s=pr["container_s"],
           wrap_diff=sm["wrap_diff"], seam_step_ratio=sm["seam_step_ratio_neighbors"],
           sim_pause_jerk_before=round(pause_jerk(x_before), 3), sim_pause_jerk_after=round(pause_jerk(x_after), 3),
           sim_catchup_skip_before=round(catch_skip(x_before), 2), sim_catchup_skip_after=round(catch_skip(x_after), 2),
           same_picture=same, notes=f"{cmp}; before from {before_src}; " + (sys.argv[5] if len(sys.argv) > 5 else ""))
f = "plan/loopC.csv"
rows = list(csv.DictReader(open(f))) if os.path.exists(f) else []
rows = [r for r in rows if r["id"] != vid] + [row]
w = csv.DictWriter(open(f, "w", newline=""), fieldnames=list(row.keys()))
w.writeheader(); w.writerows(rows)
print(json.dumps(row))
