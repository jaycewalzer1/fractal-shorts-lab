"""Riser audio swap with the picture stream copied bit for bit (riser only, 2026-11-28 night).

Usage: python3 tools/loopc_reaudio.py <src.mp4> <new_id> <raw_meta.json> [old_features_id] [note]
  Builds the riser loop bed with render/loop.make_loop_audio (two cycles, crossfade, no fades) for the file's
  exact frame count, at the raw zoom's rate and pitch, remuxes it with -c:v copy to rendered/loopC/<new_id>.mp4,
  checks the video stream is identical to the source, and logs the row via tools/loopc_finish.py.
"""
import sys, os, json, subprocess
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, "render"))
import loop

src, vid, rawmeta = sys.argv[1:4]
old = sys.argv[4] if len(sys.argv) > 4 else vid
note = sys.argv[5] if len(sys.argv) > 5 else ""
m = json.load(open(rawmeta))
nf = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-count_packets", "-show_entries", "stream=nb_read_packets",
                         "-of", "csv=p=0", src], capture_output=True, text=True).stdout)
rate = float(m.get("depth_doublings_actual", 1.0)) / (nf / 30) / 3.5 if "target" in m else 1.0   # zoom raws: same rate rule as zoom.render; morphs: 1.0 as extras
spec = {"audio_style": "riser", "pitch_semitones": m.get("pitch_semitones", 0.0), "loop": "exact"}
os.makedirs("out/loopC/swap", exist_ok=True)
wav = f"out/loopC/swap/{vid}.wav"
loop.make_loop_audio(wav, spec, nf, rate)
dst = f"rendered/loopC/{vid}.mp4"
subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                       "-c:a", "aac", "-b:a", "128k", "-ar", str(loop.SR), "-movflags", "+faststart", dst])


def vmd5(p):
    return subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-map", "0:v", "-c", "copy", "-f", "md5", "-"], capture_output=True, text=True).stdout.strip()


same = vmd5(src) == vmd5(dst)
if not same:
    raise SystemExit(f"{vid}: video stream changed in the remux")
env = dict(os.environ, AUDIO_STYLE="riser")
subprocess.check_call([sys.executable, "tools/loopc_finish.py", vid, dst, rawmeta, old,
                       f"riser audio swap on {src} (video stream bit-identical, rate {rate:.3f}); {note}"], env=env)
