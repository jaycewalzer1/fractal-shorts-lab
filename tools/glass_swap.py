"""Audio-only swap to a glass-family ASMR sound (render/asmr.py), video stream copied.

  python tools/glass_swap.py <id> <src.mp4> <out.mp4> [--day YYYY-MM-DD] [--style asmr_glass...] [--seed N]
                             [--ease auto|none|C] [--lufs -14] [--meta <base id>] [--log plan/glass_swaps.csv --source ...]

Without --style/--seed the pick comes from asmr.glass_variant(id, day) (day defaults to the id's publish date in data/videos.csv, else today), so posts on
the same day never share a variant. The audio is exactly frames x 1600 samples at 48 kHz, periodic (clean wrap),
-14 LUFS integrated with a -2 dBFS sample ceiling; the result is measured with ffmpeg ebur128 and the tool
fails if the true peak is over -1 dBTP or the sample count is off.

Rate and pitch come from rendered/<id>.json when it exists (rate = depth_doublings_actual / dur / 3.5, as
zoom.render passes it); otherwise rate 1, pitch 0. --ease auto: seam ease C (half 0.5 s, floor 0.15, the loopC
zoom ease) when the source is a loopC zoom, none otherwise.
"""
import os, sys, json, subprocess, re, wave, argparse, datetime
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "render"))
import loop as seamloop
import asmr

EASE_C = {"half_s": 0.5, "floor": 0.15}


def nframes(path):
    q = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                        "stream=nb_read_packets", "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    return int(q.strip())


def loud(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-map", "0:a", "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    s = r[r.rfind("Summary:"):]
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", s).group(1)), float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", s).group(1))


def decoded_len(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:a", "-f", "f32le", "-ac", "1", "-"],
                         capture_output=True).stdout
    return len(raw) // 4


def post_day(vid):
    """The id's publish date (YYYY-MM-DD) from data/videos.csv (read only), or None."""
    import csv
    for r in csv.DictReader(open(os.path.join(ROOT, "data", "videos.csv"))):
        if r["id"] == vid and r.get("publish_pt"):
            return r["publish_pt"][:10]
    return None


def swap(vid, src, out, day=None, style=None, seed=None, ease="auto", lufs=-14.0, rate=None, pitch=None, meta_id=None):
    meta_p = os.path.join(ROOT, "rendered", f"{meta_id or vid}.json")
    meta = json.load(open(meta_p)) if os.path.exists(meta_p) else {}
    nf = nframes(src)
    dur = nf / seamloop.FPS
    if rate is None:
        rate = meta["depth_doublings_actual"] / dur / 3.5 if meta.get("depth_doublings_actual") else 1.0
    if pitch is None:
        pitch = meta.get("pitch_semitones", 0)
    if style is None or seed is None:
        day = day or post_day(vid) or datetime.date.today().isoformat()
        v = asmr.glass_variant(vid, day)
        style = style or v["style"]
        seed = v["seed"] if seed is None else seed
    if ease == "auto":
        ease = "C" if ("loopC" in src and meta.get("depth_doublings_actual")) else "none"
    spec = dict(id=vid, duration_s=dur, pitch_semitones=pitch, loop="exact", loop_hygiene=True, audio_style=style,
                audio_seed=seed, audio_lufs=lufs, **({"seam_ease": EASE_C} if ease == "C" else {}))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    wav = out + ".tmp.wav"
    seamloop.make_loop_audio(wav, spec, nf, rate)
    with wave.open(wav) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32767
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-i", wav, "-map", "0:v", "-map", "1:a",
                           "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart", out])
    os.remove(wav)
    I, tp = loud(out)
    d = np.abs(np.diff(x))
    r = dict(id=vid, day=day, out=out, style=style, seed=int(seed), rate=round(rate, 3), pitch=pitch, ease=ease, lufs=I,
             true_peak_dbtp=tp, wav_peak_dbfs=round(20 * np.log10(np.abs(x).max()), 2), frames=nf,
             samples=len(x), samples_match=len(x) == nf * seamloop.SPF, decoded_samples=decoded_len(out),
             wrap_step_vs_p99=round(float(abs(x[0] - x[-1]) / np.percentile(d, 99)), 3))
    if not r["samples_match"] or r["decoded_samples"] != len(x) or tp > -1.0:
        raise SystemExit(f"check failed: {r}")
    return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("id"); ap.add_argument("src"); ap.add_argument("out")
    ap.add_argument("--day"); ap.add_argument("--style"); ap.add_argument("--seed", type=int)
    ap.add_argument("--ease", default="auto", choices=["auto", "none", "C"]); ap.add_argument("--lufs", type=float, default=-14.0)
    ap.add_argument("--meta", help="id whose rendered/<id>.json gives rate and pitch (the picture's base id, e.g. y302 for y302c)")
    ap.add_argument("--log", help="append a row to this csv (e.g. plan/glass_swaps.csv)")
    ap.add_argument("--source", default="", help="where the picture came from, for the log")
    a = ap.parse_args()
    r = swap(a.id, a.src, a.out, a.day, a.style, a.seed, a.ease, a.lufs, meta_id=a.meta)
    print(json.dumps(r), flush=True)
    if a.log:
        import csv
        new = not os.path.exists(a.log)
        with open(a.log, "a", newline="") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(["id", "day", "out", "source", "style", "seed", "ease", "rate", "lufs", "true_peak_dbtp",
                            "frames", "samples", "samples_ok", "wrap_step_vs_p99"])
            w.writerow([r["id"], r["day"], r["out"], a.source, r["style"], r["seed"], r["ease"], r["rate"], r["lufs"],
                        r["true_peak_dbtp"], r["frames"], r["samples"], r["samples_match"] and r["decoded_samples"] == r["samples"],
                        r["wrap_step_vs_p99"]])
