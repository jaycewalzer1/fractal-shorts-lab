"""ASMR sound candidates on real videos (2026-11-28 night: Jayce hates the metronome/pulse sounds, wants
"satisfying" ASMR-like sound). Builds, from the finished loopC files (git show origin/w/loopC:rendered/loopC/<id>.mp4
into out/asmr_src/<id>.mp4 first, for y305, jm01, z111):

  rendered/asmr/<style>_<video>.mp4   audio swapped only (video stream copied), for y305 and jm01, styles
                                      asmr_* and riser (for comparison)
  rendered/asmr/compare.mp4           z111 once per style (riser first), a small label at the top naming it
  rendered/asmr/report.json           per file: true peak, LUFS (ffmpeg ebur128 on the mp4), decoded sample peak,
                                      sample count vs video, wrap step, beat-regularity score

Usage: NUMBA_NUM_THREADS=4 .venv/bin/python tools/asmr_demo.py
"""
import os, sys, json, subprocess, re, wave
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "render"))
os.chdir(ROOT)
import loop as seamloop
import asmr

OUT = "rendered/asmr"
SRC = "out/asmr_src"
EASE_C = {"half_s": 0.5, "floor": 0.15}       # the seam ease the loopC zooms were rendered with (tools/loopc_spec.py)
# id -> (spec for the audio, rate). rate = depth_doublings_actual / dur / 3.5, as zoom.render passes it.
VIDEOS = {
    "y305": (dict(id="y305", duration_s=4.0, pitch_semitones=5, loop_hygiene=True, seam_ease=EASE_C), 20.05 / 4 / 3.5),
    "jm01": (dict(id="jm01", duration_s=10.0, pitch_semitones=0, loop="exact", loop_hygiene=True), 1.0),   # morph: no zoom
    "z111": (dict(id="z111", duration_s=7.0, pitch_semitones=7, loop_hygiene=True, seam_ease=EASE_C), 23.32 / 7 / 3.5),
}
STYLES = list(asmr.STYLES) + ["riser"]
LABEL = {"riser": "riser (current)", "asmr_sand": "sand", "asmr_glass": "glass", "asmr_bubbles": "bubbles",
         "asmr_rain": "rain", "asmr_velvet": "velvet"}
LEVEL_RISER = True
FF = ["ffmpeg", "-y", "-loglevel", "error", "-threads", "4"]


def nframes(path):
    q = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                        "stream=nb_read_packets", "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    return int(q.strip())


def loud(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-map", "0:a", "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    s = r[r.rfind("Summary:"):]
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", s).group(1)), float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", s).group(1))


def decoded(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:a", "-f", "f32le", "-ac", "1", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def regularity(x, sr=48000):
    """Max autocorrelation of the onset envelope at lags 0.12-2 s. A metronome scores near 1; organic irregular
    events stay low. Computed circularly (it is a loop)."""
    hop = sr // 100
    e = np.sqrt((x[: len(x) // hop * hop].reshape(-1, hop) ** 2).mean(1))
    o = np.maximum(np.diff(np.concatenate([e, e[:1]])), 0)
    o = o - o.mean()
    ac = np.fft.irfft(np.abs(np.fft.rfft(o)) ** 2, len(o))
    ac /= max(ac[0], 1e-12)
    return round(float(ac[12:min(200, len(o) // 2)].max()), 3)


def build_wav(style, vid, nf):
    spec, rate = VIDEOS[vid]
    spec = dict(spec, audio_style=style)
    wav = f"{OUT}/tmp_{style}_{vid}.wav"
    seamloop.make_loop_audio(wav, spec, nf, rate)
    with wave.open(wav) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32767
    if style == "riser" and LEVEL_RISER:
        # The pipeline's riser is peak-normalized to 0.7 and lands near -8 to -10 LUFS, 6-8 dB louder than the
        # candidates; louder always sounds "better" in an A/B, so the comparison copy is brought to the same -16 LUFS.
        x = asmr.limit(x * 10 ** ((asmr.TARGET_LUFS - asmr.lufs(x)) / 20), seamloop.SR)
        with wave.open(wav, "w") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(seamloop.SR)
            w.writeframes((x * 32767).astype(np.int16).tobytes())
    return wav, x


def swap(style, vid):
    src = f"{SRC}/{vid}.mp4"
    nf = nframes(src)
    wav, x = build_wav(style, vid, nf)
    out = f"{OUT}/{style.replace('asmr_', '')}_{vid}.mp4"
    subprocess.check_call(FF + ["-i", src, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                                *seamloop.ffmpeg_audio_args(VIDEOS[vid][0]), "-movflags", "+faststart", out])
    os.remove(wav)
    lu, tp = loud(out)
    y = decoded(out)
    d = np.abs(np.diff(x))
    return dict(file=out, style=style, video=vid, rate=round(VIDEOS[vid][1], 3), lufs=lu, true_peak_dbtp=tp,
                wav_peak_dbfs=round(20 * np.log10(np.abs(x).max()), 2), wav_lufs=round(asmr.lufs(x), 2),
                wav_samples=len(x), video_frames=nf, samples_match=len(x) == nf * seamloop.SPF,
                decoded_samples=len(y), wrap_step_vs_p99=round(float(abs(x[0] - x[-1]) / np.percentile(d, 99)), 3),
                regularity=regularity(x))


def label_png(style, path, w=1080, h=1920):
    import post
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = post.font("sans", 58, 600)
    s = LABEL[style]
    tw = d.textlength(s, font=f)
    d.text(((w - tw) / 2, 170), s, font=f, fill=(255, 255, 255, 255), stroke_width=4, stroke_fill=(0, 0, 0, 200))
    img.save(path)


def compare():
    src = f"{SRC}/z111.mp4"
    nf = nframes(src)
    segs, auds = [], []
    for style in STYLES[-1:] + STYLES[:-1]:              # riser first as the reference
        png, seg = f"{OUT}/tmp_{style}.png", f"{OUT}/tmp_seg_{style}.mp4"
        label_png(style, png)
        subprocess.check_call(FF + ["-i", src, "-i", png, "-filter_complex", "[0:v][1:v]overlay=0:0,scale=720:1280:flags=lanczos,format=yuv420p",
                                    "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "21",
                                    "-maxrate", "5M", "-bufsize", "10M", seg])   # 720p, 5 Mb/s cap: well under GitHub's 100 MB
        wav, x = build_wav(style, "z111", nf)
        os.remove(wav); os.remove(png)
        segs.append(seg); auds.append(x)
    xf = int(0.02 * seamloop.SR)                          # 20 ms crossfade between styles, none inside a style
    a = auds[0]
    for b in auds[1:]:
        r = np.linspace(0, 1, xf)
        a = np.concatenate([a[:-xf], a[-xf:] * (1 - r) + b[:xf] * r, b[xf:]])
    a = np.concatenate([a, np.zeros(xf * (len(auds) - 1))])   # keep the total equal to the picture
    wav = f"{OUT}/tmp_compare.wav"
    with wave.open(wav, "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(seamloop.SR)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())
    lst = f"{OUT}/tmp_list.txt"
    open(lst, "w").write("".join(f"file '{os.path.basename(s)}'\n" for s in segs))
    subprocess.check_call(FF + ["-f", "concat", "-safe", "0", "-i", lst, "-i", wav, "-map", "0:v", "-map", "1:a",
                                "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags", "+faststart",
                                f"{OUT}/compare.mp4"])
    for s in segs:
        os.remove(s)
    os.remove(lst); os.remove(wav)
    lu, tp = loud(f"{OUT}/compare.mp4")
    return dict(file=f"{OUT}/compare.mp4", order=[LABEL[s] for s in STYLES[-1:] + STYLES[:-1]], seconds_each=nf / 30,
                lufs=lu, true_peak_dbtp=tp)


if __name__ == "__main__":
    rows = []
    for vid in ("y305", "jm01"):
        for style in STYLES:
            r = swap(style, vid)
            print(json.dumps(r), flush=True)
            rows.append(r)
    c = compare()
    print(json.dumps(c), flush=True)
    json.dump({"swaps": rows, "compare": c}, open(f"{OUT}/report.json", "w"), indent=1)
