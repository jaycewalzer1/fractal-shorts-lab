"""Take one video folder apart: picture, sound, loop, metadata, results, retention.

  python3 tools/decompose.py t08          # needs videos/t08/video.mp4 and videos/t08/meta.json

Writes into videos/<id>/:
  frames/f_00.jpg ...   one frame per second (and the last frame)
  sheet.jpg             those frames side by side, first frame beside last frame at the end
  series.csv            10 rows a second: brightness, saturation, colourfulness, detail, motion, black share,
                        centre black share, audio loudness, and retention % where a curve was pulled
  timeline.png          the same series as stacked plots on one time axis
  decomposition.md      the write-up: what is in the folder, YouTube data, results, knobs, measured features
                        against the rest of the channel, the timeline, and what it says to hold or change
Run tools/build_library.py first so meta.json is current.
"""
import sys, os, json, csv, subprocess
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "features"))
import extract  # noqa: E402

FPS = extract.FPS


def per_frame(f):
    mx, mn = f.max(-1), f.min(-1)
    sat = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0)
    lum = f @ np.array([0.299, 0.587, 0.114], np.float32)
    rg, yb = f[..., 0] - f[..., 1], 0.5 * (f[..., 0] + f[..., 1]) - f[..., 2]
    colorful = np.sqrt(rg.std((1, 2)) ** 2 + yb.std((1, 2)) ** 2) + 0.3 * np.sqrt(rg.mean((1, 2)) ** 2 + yb.mean((1, 2)) ** 2)
    gy, gx = np.abs(np.diff(lum, axis=1)).mean((1, 2)), np.abs(np.diff(lum, axis=2)).mean((1, 2))
    motion = np.r_[0, np.abs(np.diff(f, axis=0)).mean((1, 2, 3))]
    black = (lum < 0.06)
    h, w = lum.shape[1:]
    centre = black[:, h // 3: 2 * h // 3, w // 4: 3 * w // 4].mean((1, 2))
    return dict(brightness=lum.mean((1, 2)), saturation=sat.mean((1, 2)), colourfulness=colorful, detail=gy + gx,
                motion=motion, black_share=black.mean((1, 2)), centre_black=centre)


def pct_rank(value, values):
    v = sorted(x for x in values if x is not None)
    return None if not v or value is None else round(100 * sum(x <= value for x in v) / len(v))


def main():
    vid = sys.argv[1]
    d = f"videos/{vid}"
    path, meta = f"{d}/video.mp4", json.load(open(f"{d}/meta.json"))
    f = extract.frames(path)
    a = extract.audio(path)
    n, dur = len(f), len(f) / FPS
    s = per_frame(f)
    hop = 22050 // FPS
    s["audio_rms"] = np.array([np.sqrt((a[i * hop:(i + 1) * hop] ** 2).mean()) if len(a[i * hop:(i + 1) * hop]) else 0 for i in range(n)])
    t = np.arange(n) / FPS
    ret = (meta.get("retention") or {}).get("pct_by_hundredth")
    if ret:
        s["retention_pct"] = np.interp(t / dur, np.linspace(0, 1, len(ret)), ret)
    with open(f"{d}/series.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["t_s"] + list(s))
        for i in range(n):
            w.writerow([f"{t[i]:.1f}"] + [f"{s[k][i]:.4f}" for k in s])

    # frames and sheet
    os.makedirs(f"{d}/frames", exist_ok=True)
    secs = list(range(int(dur))) + [dur - 0.1]
    tiles = []
    for i, sec in enumerate(secs):
        out = f"{d}/frames/f_{i:02d}.jpg"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{sec:.3f}", "-i", path, "-frames:v", "1", "-vf", "scale=270:480", "-q:v", "4", out], check=True)
        tiles.append(Image.open(out))
    sheet = Image.new("RGB", (270 * len(tiles), 480), "black")
    for i, im in enumerate(tiles):
        sheet.paste(im, (270 * i, 0))
    sheet.save(f"{d}/sheet.jpg", quality=80)
    seam = float(np.abs(f[0] - f[-1]).mean())

    # timeline
    rows = [("retention_pct", "retention %")] if ret else []
    rows += [("motion", "motion"), ("saturation", "saturation"), ("brightness", "brightness"), ("black_share", "black share"), ("audio_rms", "loudness")]
    fig, ax = plt.subplots(len(rows), 1, figsize=(8, 1.5 * len(rows)), sharex=True)
    for x, (k, lab) in zip(ax, rows):
        x.plot(t, s[k], color="#3b5bdb", lw=1.6)
        x.set_ylabel(lab, fontsize=8)
        x.grid(alpha=0.25)
        x.tick_params(labelsize=7)
    ax[-1].set_xlabel("seconds")
    fig.suptitle(f"{vid}: {meta['youtube']['title']}", fontsize=10)
    fig.tight_layout()
    fig.savefig(f"{d}/timeline.png", dpi=110)

    # compare with the rest of the channel
    feats = list(csv.DictReader(open("data/features.csv")))
    mine = extract.measure(path)
    lib = [json.load(open(f"videos/{x}/meta.json")) for x in sorted(os.listdir("videos")) if os.path.exists(f"videos/{x}/meta.json")]
    pub = [m for m in lib if m["status"] == "public" and m["results"]]
    r, y, c = meta["results"] or {}, meta["youtube"], meta["context"]
    rank = lambda k: pct_rank(r.get(k), [m["results"].get(k) for m in pub])
    L = [f"# {vid}: {y['title']}", "",
         f"Full decomposition of one video. Built by `python3 tools/decompose.py {vid}`. The same command works on any folder in `videos/` that has a `video.mp4`.", "",
         "## What is in this folder", "",
         "| file | what it is |", "|---|---|",
         "| `video.mp4` | the file that was uploaded |",
         "| `meta.json` | YouTube link, title, description, hashtags, results, retention curve, our knobs, measured features |",
         "| `frames/` | one frame per second plus the last frame |",
         "| `sheet.jpg` | those frames side by side (last tile = last frame, compare with the first for the loop) |",
         "| `series.csv` | 10 rows a second of picture, sound and retention numbers |",
         "| `timeline.png` | the series on one time axis |",
         "| `decomposition.md` | this page |", "",
         "## 1. From the YouTube link", "",
         f"- Link: {y['url']}",
         f"- Title: {y['title']}",
         f"- Description: {y['description']}",
         f"- Hashtags: {' '.join(y['hashtags'])} ({len(y['hashtags'])})",
         f"- Posted: {y['when_et']} ET ({y['when_pt']} PT), {y['duration_s']:.0f} s",
         f"- Picture key: `{c['picture_key']}`, use number {c['use_of_picture']} of that picture. Formula posts in the 72 h before it: {c['formula_posts_prior_72h']}.", "",
         "## 2. What it got", "",
         f"As of {r.get('as_of_pt')} PT. Percentile is against the {len(pub)} public Shorts (100 = best).", "",
         "| metric | value | percentile |", "|---|---|---|"]
    for k, lab in (("views", "views"), ("likes", "likes"), ("comments", "comments"), ("shares", "shares"), ("subs_gained", "subscribers gained"),
                   ("stayed_to_watch_pct", "stayed to watch %"), ("avg_view_s", "average seconds watched"), ("pct_viewed", "average % viewed")):
        v = r.get(k)
        L.append(f"| {lab} | {'' if v is None else format(v, ',')} | {'' if rank(k) is None else rank(k)} |")
    if r.get("views"):
        L += ["", f"Per 1,000 views: {1000 * (r.get('likes') or 0) / r['views']:.1f} likes, {1000 * (r.get('shares') or 0) / r['views']:.2f} shares, "
              f"{1000 * (r.get('subs_gained') or 0) / r['views']:.2f} subscribers, {1000 * (r.get('comments') or 0) / r['views']:.2f} comments."]
    if ret:
        q = lambda p: ret[min(len(ret) - 1, int(p * (len(ret) - 1)))]
        drop = next((i for i in range(len(ret) - 1) if ret[i] - ret[i + 1] >= 10 and i > 2), None)
        L += ["", "### Retention", "",
              f"Studio's audience-retention curve, {len(ret)} points across the video. Over 100% means the average viewer saw that moment more than once.", "",
              "| moment | retention % |", "|---|---|",
              f"| first frame | {ret[0]} |", f"| peak | {max(ret)} |", f"| 25% in | {q(0.25)} |", f"| halfway | {q(0.5)} |", f"| 75% in | {q(0.75)} |", f"| last frame | {ret[-1]} |", "",
              f"The curve falls about {(max(ret) - q(0.85)) / (0.85 * dur):.0f} points a second with no cliff until "
              + (f"{100 * drop / len(ret):.0f}% of the way through ({drop / len(ret) * dur:.1f} s), where it steps down {ret[drop] - ret[drop + 1]} points: that step is the loop seam, where a share of viewers leave instead of going round again." if drop else "the end.")]
    k = meta["knobs"]
    L += ["", "## 3. What we set (knobs)", "", "| knob | value |", "|---|---|"]
    for name in ("format", "arm", "set", "region", "palette", "saturation", "hue_shift", "duration_s", "loop_type", "audio", "audio_style", "title_style", "cta", "resolution", "slot", "twin_of", "twin_kind", "notes"):
        if k.get(name):
            L.append(f"| {name} | {k[name]} |")
    if meta["files"]["spec"]:
        L.append(f"\nRender spec: `{meta['files']['spec']}`.")
    L += ["", "## 4. What is actually on screen and in the sound (measured)", "",
          f"From `features/extract.py` on the file. Percentile is against the {len(feats)} videos in `data/features.csv`.", "",
          "| feature | value | percentile | what it is for |", "|---|---|---|---|"]
    why = dict(hook_black_frac="black in the first second (swipe risk)", hook_saturation="colour in the first second", hook_brightness="brightness in the first second",
               hook_motion="movement in the first second", hook_detail="busyness in the first second", hold_black_frac_mean="black across the video",
               hold_worst_black_second="blackest single second (a place to leave)", hold_motion_mean="average movement", hold_motion_cv="how uneven the movement is",
               hold_color_change="how much the colours shift", loop_seam_diff="first frame vs last frame (0 = perfect loop)", loop_end_black_center="black in the centre at the end",
               loops_in_typical_attention="loops that fit in 14 s of attention", look_saturation="overall saturation", look_brightness="overall brightness",
               look_colorfulness="overall colourfulness", look_detail="overall busyness", audio_rms="loudness", audio_onsets_per_s="hits per second (0 = no beat)",
               audio_dynamics="loud end vs quiet start", audio_centroid_hz="brightness of the sound")
    for name, v in mine.items():
        if name in ("id",) or not isinstance(v, (int, float)):
            continue
        vals = [float(x[name]) for x in feats if x.get(name) not in (None, "")]
        L.append(f"| {name} | {v:.3g} | {pct_rank(v, vals)} | {why.get(name, '')} |")
    L += ["", "## 5. Second by second", "", "![frames](sheet.jpg)", "", "![timeline](timeline.png)", "",
          "| second | brightness | saturation | motion | black share | loudness |" + (" retention % |" if ret else ""), "|---|---|---|---|---|---|" + ("---|" if ret else "")]
    for sec in range(int(np.ceil(dur))):
        m = (t >= sec) & (t < sec + 1)
        L.append(f"| {sec} | {s['brightness'][m].mean():.2f} | {s['saturation'][m].mean():.2f} | {s['motion'][m].mean():.3f} | {s['black_share'][m].mean():.2f} | {s['audio_rms'][m].mean():.3f} |"
                 + (f" {s['retention_pct'][m].mean():.0f} |" if ret else ""))
    L += ["", f"Loop seam (mean pixel difference, first frame against last): {seam:.3f}."]
    notes = f"{d}/reading.md"
    if os.path.exists(notes):
        L += ["", open(notes).read().strip()]
    open(f"{d}/decomposition.md", "w").write("\n".join(L) + "\n")
    print("wrote", f"{d}/decomposition.md", "frames", len(tiles), "seam", round(seam, 3))


if __name__ == "__main__":
    main()
