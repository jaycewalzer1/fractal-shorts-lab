"""Put asmr_glass audio on a finished video without touching its picture (video stream copied), at -14 LUFS
and a true peak of -1 dBTP or lower, with the audio exactly as long as the video. Made 2026-11-28 night when
Jayce picked asmr_glass for the scheduled pulse / pad videos.

Usage: python3 tools/glass_mux.py <new_id> <src.mp4> [rate=1.0] [pitch=0] [spec=path.json]
  rate: zoom renders D / duration / 3.5 (as zoom.render passes it); post.py formats 1.0.
Writes out/hq/<new_id>.mp4 and out/<new_id>_audio_check.json (swap_audio.check plus ebur128 numbers).
"""
import sys, os, re, json, subprocess
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "render"))
import asmr, swap_audio

SR, FPS = 48000, 30
LUFS, TP_MAX = -14.0, -1.0


def ebur128(path):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "ebur128=peak=true",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    tail = err[err.rfind("Summary:"):]
    i = float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail).group(1))
    tp = float(re.search(r"Peak:\s+(-?[\d.inf]+) dBFS", tail[tail.find("True peak"):]).group(1))
    return i, tp


def build(new_id, src, rate=1.0, pitch=0.0, spec=None, ceil_db=-2.0, gain_db=0.0):
    v, _, _ = swap_audio.probe(src)
    nf = int(v["nb_frames"])
    n = nf * SR // FPS                                   # 1600 samples per frame: ends exactly with the video
    asmr.TARGET_LUFS = LUFS
    lim = asmr.limit
    asmr.limit = lambda x, sr, ceil_db_=ceil_db, look_ms=6.0: lim(x, sr, ceil_db_, look_ms)
    try:
        sig = asmr.synth("asmr_glass", n, SR, float(rate), float(pitch), spec)
    finally:
        asmr.limit = lim
    sig = sig * 10 ** (gain_db / 20)
    wav = f"{swap_audio.OUT}/{new_id}_glass.wav"
    import wave
    with wave.open(wav, "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(sig, -1, 1) * 32767).astype(np.int16).tobytes())
    out = f"{swap_audio.OUT}/hq/{new_id}.mp4"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-i", wav, "-map", "0:v", "-map", "1:a",
                           "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-movflags", "+faststart", out])
    i, tp = ebur128(out)
    if tp > TP_MAX and ceil_db > -6:                     # AAC overshoot: lower the sample ceiling and redo
        return build(new_id, src, rate, pitch, spec, ceil_db - 0.5, gain_db)
    if i < LUFS - 0.5 and gain_db < 3 and tp < TP_MAX - 0.3:
        return build(new_id, src, rate, pitch, spec, ceil_db, gain_db + min(LUFS - i, TP_MAX - 0.1 - tp))
    r = swap_audio.check(new_id, src, dict(style="asmr_glass", rate=float(rate), pitch=float(pitch), sample_ceil_db=ceil_db,
                                           gain_db=round(gain_db, 2), samples=int(n), audio_sr=SR, wav=wav))
    r.update(lufs_i=i, true_peak_dbtp=tp, lufs_ok=abs(i - LUFS) <= 0.5, tp_ok=tp <= TP_MAX)
    json.dump(r, open(f"{swap_audio.OUT}/{new_id}_audio_check.json", "w"), indent=1)
    print(json.dumps({k: r[k] for k in ("id", "frames", "video_s", "audio_s", "container_s", "audio_not_longer",
                                         "lufs_i", "true_peak_dbtp", "picture_identical_to_src", "bytes", "md5")}))
    return r


if __name__ == "__main__":
    kw = dict(x.split("=", 1) for x in sys.argv[3:])
    sp = json.load(open(kw.pop("spec"))) if "spec" in kw else None
    build(sys.argv[1], sys.argv[2], spec=sp, **{k: float(v) for k, v in kw.items()})
