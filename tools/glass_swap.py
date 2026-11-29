"""Audio-only swap to a glass-family ASMR sound (render/asmr.py), video stream copied.

  python tools/glass_swap.py <id> <src.mp4> <out.mp4> [--day YYYY-MM-DD] [--style asmr_glass...] [--seed N]
                             [--ease auto|none|C] [--lufs -14]

Without --style/--seed the pick comes from asmr.glass_variant(id, day) (day defaults to today), so posts on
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


def swap(vid, src, out, day=None, style=None, seed=None, ease="auto", lufs=-14.0, rate=None, pitch=None):
    meta_p = os.path.join(ROOT, "rendered", f"{vid}.json")
    meta = json.load(open(meta_p)) if os.path.exists(meta_p) else {}
    nf = nframes(src)
    dur = nf / seamloop.FPS
    if rate is None:
        rate = meta["depth_doublings_actual"] / dur / 3.5 if meta.get("depth_doublings_actual") else 1.0
    if pitch is None:
        pitch = meta.get("pitch_semitones", 0)
    if style is None or seed is None:
        v = asmr.glass_variant(vid, day or datetime.date.today().isoformat())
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
    r = dict(id=vid, out=out, style=style, seed=int(seed), rate=round(rate, 3), pitch=pitch, ease=ease, lufs=I,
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
    a = ap.parse_args()
    print(json.dumps(swap(a.id, a.src, a.out, a.day, a.style, a.seed, a.ease, a.lufs)), flush=True)
