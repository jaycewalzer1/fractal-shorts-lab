"""Give a finished video a new riser soundtrack without touching its picture (video stream is copied, not
re-encoded), check it, and split it into upload parts. Made for the arp ban (2026-11-28).

Usage: python3 render/swap_audio.py <new_id> <src.mp4> [pitch=0] [rate=1.0] [loop=1]
  pitch, rate: the riser's make_audio arguments. Zoom renders use pitch_semitones and rate = D / duration / 3.5;
               post.py / extras.py formats use pitch 0, rate 1.0 (their wav_of / encode logic).
  loop=1: the audio wraps seamlessly from the last sample into the first (make_audio seamless=True).
Writes out/hq/<new_id>.mp4, out/chunks/<new_id>.partNN (3.5 MB each) and out/<new_id>_audio_check.json.
"""
import sys, os, json, math, subprocess, hashlib
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zoom

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "out")
SR, FPS, CHUNK = 44100, 30, 3500000


def probe(path):
    r = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                                            "stream=codec_type,codec_name,duration,nb_frames,width,height,r_frame_rate,sample_rate,channels",
                                            "-show_entries", "format=duration", "-of", "json", path]))
    v = next(s for s in r["streams"] if s["codec_type"] == "video")
    a = next((s for s in r["streams"] if s["codec_type"] == "audio"), None)
    return v, a, float(r["format"]["duration"])


def decode_audio(path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.float32)


def peak_dbfs(path):
    """True peak-ish: max sample over both channels of the decoded AAC."""
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-vn", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True).stdout
    a = np.frombuffer(raw, np.float32)
    return 20 * math.log10(max(float(np.abs(a).max()), 1e-9))


def swap(new_id, src, pitch=0.0, rate=1.0, loop=1, gain_db=0.0):
    v, _, _ = probe(src)
    nf = int(v["nb_frames"])
    dur = nf / FPS
    os.makedirs(f"{OUT}/hq", exist_ok=True)
    wav = f"{OUT}/{new_id}_riser.wav"
    zoom.make_audio(wav, dur, float(pitch), float(rate), "riser", n=nf * SR // FPS, seamless=bool(int(loop)))
    out = f"{OUT}/hq/{new_id}.mp4"
    af = ["-af", f"volume={gain_db}dB"] if gain_db else []
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-i", wav, "-map", "0:v", "-map", "1:a",
                           "-c:v", "copy"] + af + ["-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out])
    pk = peak_dbfs(out)
    if pk > -1.0 and gain_db > -6:                     # AAC overshoot: pull it down and redo
        return swap(new_id, src, pitch, rate, loop, gain_db - 1.5)
    return check(new_id, src, dict(pitch=float(pitch), rate=float(rate), loop=int(loop), gain_db=gain_db, wav=wav))


def check(new_id, src, extra):
    out = f"{OUT}/hq/{new_id}.mp4"
    v, a, fdur = probe(out)
    sv, _, _ = probe(src)
    au = decode_audio(out)
    d = np.abs(np.diff(au))
    seam = float(abs(au[0] - au[-1]))
    # picture identity: hash of decoded frames 0, middle and last of both files
    def fhash(path, i):
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-vf", f"select=eq(n\\,{i})", "-vframes", "1",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        return hashlib.md5(raw).hexdigest()
    nf = int(v["nb_frames"])
    same = all(fhash(out, i) == fhash(src, i) for i in (0, nf // 2, nf - 1))
    r = dict(id=new_id, src=src, width=v["width"], height=v["height"], fps=v["r_frame_rate"], frames=nf,
             video_s=float(v["duration"]), audio_s=float(a["duration"]), container_s=fdur,
             audio_not_longer=float(a["duration"]) <= float(v["duration"]) + 1e-6 and fdur <= float(v["duration"]) + 1e-6,
             audio_codec=a["codec_name"], peak_dbfs=round(peak_dbfs(out), 2),
             seam_jump=round(seam, 4), median_step=round(float(np.median(d)), 4), p99_step=round(float(np.percentile(d, 99)), 4),
             picture_identical_to_src=same, **extra)
    os.makedirs(f"{OUT}/chunks", exist_ok=True)
    data = open(out, "rb").read()
    for f in os.listdir(f"{OUT}/chunks"):              # stale parts of an earlier run of this id
        if f.startswith(f"{new_id}.part"):
            subprocess.call(["mv", f"{OUT}/chunks/{f}", os.path.expanduser("~/.Trash/")])
    parts = []
    for k in range(0, len(data), CHUNK):
        p = f"{OUT}/chunks/{new_id}.part{k // CHUNK:02d}"
        open(p, "wb").write(data[k:k + CHUNK])
        parts.append(p)
    r.update(bytes=len(data), md5=hashlib.md5(data).hexdigest(), parts=len(parts))
    json.dump(r, open(f"{OUT}/{new_id}_audio_check.json", "w"), indent=1)
    print(json.dumps(r))
    return r


if __name__ == "__main__":
    kw = dict(x.split("=", 1) for x in sys.argv[3:])
    swap(sys.argv[1], sys.argv[2], **kw)
