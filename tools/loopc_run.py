"""Variant-C roll-out: re-render one scheduled loop with hygiene + seam ease C, rebuild its post.py format,
check it and log it (tools/loopc_finish.py). Usage: python3 tools/loopc_run.py <id> [<id> ...]

Each job keeps the scheduled version's picture, target, palette, length, sound style and on-screen text.
Raws go to out/loopC/, finished files to rendered/loopC/<id>.mp4.
"""
import sys, os, json, subprocess, shutil
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import loopc_spec

PY = sys.executable
FULL_ITER = {"sd01r"}   # scheduled sd01 opened on a small picture on black (keyframe cap 500); seam step 8.4x
RISER = "riser"
# id -> (kind, details). kind zoom: (source spec id, audio override). race/versus: raws + labels. spot: raw + args.
JOBS = {
    "y305": ("zoom", "y305", None), "n501a": ("zoom", "n501a", None), "z102": ("zoom", "z102", None),
    "y302": ("zoom", "y302", None), "y303da": ("zoom", "y303da", None), "n503d": ("zoom", "n503", None),
    "y302d": ("copy", "y302"), "z111": ("zoom", "z111", None), "n504": ("zoom", "n504", None),
    "n507a": ("zoom", "n507a", None), "s406a": ("zoom", "s406a", None), "s405": ("zoom", "s405", None),
    "s402": ("zoom", "s402", None), "s403a": ("zoom", "s403a", None),
    "cr02": ("race", ["cr02a", "cr02b"], ["neon", "forest"], None),
    "cr03s": ("race", ["cr03a", "cr03b"], ["ice", "fire"], RISER),
    "cr01": ("race", ["cr01a", "cr01b"], ["rainbow", "black & white"], None),
    "fv03": ("versus", ["fv03m", "fv03n"], ["Mandelbrot", "Newton fractal"], None),
    "fv01": ("versus", ["fv01m", "fv01j"], ["Mandelbrot", "Julia set"], None),
    "fv02a": ("versus", ["fv02m", "fv02c"], ["Mandelbrot", "cubic Mandelbrot"], RISER),
    "sd01": ("spot", "sd01", ["760", "560", "gray"]), "sd02": ("spot", "sd02", ["820", "1250"]),
    "sd03": ("spot", "sd03", ["360", "1095"]),
    "tx01": ("text", "s405"),
    # morphs: riser audio swap only (lead 2026-11-28 night), picture unchanged, so no ease
    "jm01": ("extras", "julia_morph", None), "mj01": ("extras", "mandel_julia_map", None),
    "mb01": ("extras", "multibrot_morph", None),   # d = 4 - 2cos(2 pi u): its speed is already 0 at the seam
    # spin concepts: (source spec of the raw, seam strategy, raw id)
    "sp02": ("spin", "y302", "E", "y302E"), "sp04": ("spin", "n507a", "E", "n507aE"), "sp05a": ("spin", "s403a", "B", "s403aB"),
}
# the old features row a re-render is compared against (the scheduled upload's measured features)
OLD = {"n503d": "n503d", "y302d": "y302d", "cr03s": "cr03", "fv02a": "fv02", "n501a": "n501", "y303da": "y303d",
       "n507a": "n507", "s406a": "s406", "s403a": "s403"}


def sh(*a):
    print("+", " ".join(a), flush=True)
    subprocess.check_call(list(a))


def raw(rid, src, audio=None):
    """Render out/loopC/<rid>.mp4 from the spec of `src` with ease C (skips if already rendered)."""
    if os.path.exists(f"out/loopC/{rid}.mp4") and os.path.exists(f"out/loopC/{rid}.json"):
        return
    s = loopc_spec.build(rid, "C", src_id=src, audio_style=audio)
    if rid in FULL_ITER:          # exact loop whose first keyframes came out black (see loop.keyframe_maxiter)
        s["exact_full_iter"] = True
        json.dump(s, open(f"specs/loopC/{rid}.json", "w"), indent=1)
    sh(PY, "render/zoom.py", f"specs/loopC/{rid}.json")


def run(vid):
    j = JOBS[vid]
    kind = j[0]
    old = OLD.get(vid, vid)
    os.makedirs("out/hq/loopC", exist_ok=True)
    if kind == "zoom":
        raw(vid, j[1], j[2])
        out, meta = f"out/loopC/{vid}.mp4", f"out/loopC/{vid}.json"
    elif kind == "copy":
        raw(j[1], j[1])
        out, meta = f"out/loopC/{j[1]}.mp4", f"out/loopC/{j[1]}.json"
    elif kind in ("race", "versus"):
        a, b = j[1]
        raw(a, a, j[3]); raw(b, b, j[3])
        sh(PY, "render/post.py", kind, f"loopC/{vid}", f"loopC/{a}", f"loopC/{b}", *j[2])
        out, meta = f"out/hq/loopC/{vid}.mp4", f"out/loopC/{a}.json"
    elif kind == "spot":
        r = j[1] + "r"
        raw(r, j[1])
        sh(PY, "render/post.py", "spot", f"loopC/{vid}", f"loopC/{r}", *j[2])
        out, meta = f"out/hq/loopC/{vid}.mp4", f"out/loopC/{r}.json"
    elif kind == "text":
        raw(j[1], j[1])
        sys.path.insert(0, os.path.join(ROOT, "render"))
        import post
        from PIL import Image, ImageDraw, ImageFont
        # extras.text_hook uses ffmpeg drawtext, which this ffmpeg build lacks. Same text, font (DejaVu Sans Bold),
        # size 72, 6 px black border, centred, tops at y=300 and 390, first 2.5 s, drawn with PIL instead.
        f = ImageFont.truetype(post.BOLD, 72)
        src = f"out/loopC/{j[1]}.mp4"
        out = f"out/hq/loopC/{vid}.mp4"
        dec = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", src, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", "30",
                                "-i", "-", "-i", src, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "17",
                                "-maxrate", "16M", "-bufsize", "32M", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", out],
                               stdin=subprocess.PIPE)
        k = 0
        while True:
            b = dec.stdout.read(1080 * 1920 * 3)
            if len(b) < 1080 * 1920 * 3:
                break
            im = Image.frombytes("RGB", (1080, 1920), b)
            if k / 30 < 2.5:
                d = ImageDraw.Draw(im)
                for line, y in (("wait for the tiny copy", 300), ("at the very end", 390)):
                    w = d.textlength(line, font=f)
                    d.text(((1080 - w) / 2, y), line, font=f, fill=(255, 255, 255), stroke_width=6, stroke_fill=(0, 0, 0), anchor="la")
            enc.stdin.write(im.tobytes()); k += 1
        enc.stdin.close(); enc.wait(); dec.wait()
        meta = f"out/loopC/{j[1]}.json"
    elif kind == "spin":
        # spin concept on a raw re-rendered with its seam strategy; post.py build draws the overlays exactly as
        # in specs/<id>.json. Its writer fades the audio 30 ms at both ends, which is a dip at every wrap, so the
        # bed is rebuilt as a seamless loop of the built length (same style, the raw's accent) and remuxed.
        _, src, ease, raw_id = j
        sys.path.insert(0, os.path.join(ROOT, "render"))
        import loop
        if not (os.path.exists(f"out/loopC/{raw_id}.mp4") and os.path.exists(f"out/loopC/{raw_id}.json")):
            loopc_spec.build(raw_id, ease, src_id=src)
            sh(PY, "render/zoom.py", f"specs/loopC/{raw_id}.json")
        sp = json.load(open(f"specs/{vid}.json"))
        sp["raw"] = f"out/loopC/{raw_id}.mp4"
        sp["overlays"] = [o for o in sp["overlays"] if o["mode"] != "audio"]     # the raw already has the riser bed
        json.dump(sp, open(f"specs/loopC/{vid}.json", "w"), indent=1)
        sh(PY, "render/post.py", "build", f"specs/loopC/{vid}.json")
        rs = json.load(open(f"specs/loopC/{raw_id}.json")); rm = json.load(open(f"out/loopC/{raw_id}.json"))
        nb = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-count_packets", "-show_entries",
                                 "stream=nb_read_packets", "-of", "csv=p=0", f"out/hq/{vid}.mp4"], capture_output=True, text=True).stdout)
        reps = max(1, round(nb / rm["n_frames"]))
        wav = f"out/loopC/{vid}_bed.wav"
        loop.make_loop_audio(wav, rs, nb, rm["depth_doublings_actual"] * reps / (nb / 30) / 3.5)
        out = f"out/hq/loopC/{vid}.mp4"
        sh("ffmpeg", "-y", "-loglevel", "error", "-i", f"out/hq/{vid}.mp4", "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
           "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags", "+faststart", out)
        meta = f"out/loopC/{raw_id}.json"
        old = src
    elif kind == "extras":
        sys.path.insert(0, os.path.join(ROOT, "render"))
        import extras, post, loop, math
        extras.BOLD, extras.MONO = post.BOLD, post.MONO   # DejaVu, as the originals were drawn
        extras.LOOP_SPEC = dict(loop_hygiene=True, audio_style="riser", **({"seam_ease": loopc_spec.EASES[j[2]]["seam_ease"]} if j[2] else {}))
        getattr(extras, j[1])(f"loopC/{vid}")
        out = f"out/hq/loopC/{vid}.mp4"
        n = int(round(json.load(open(f"out/loopC/{vid}.json"))["duration_s"] * 30))
        spec = dict(extras.LOOP_SPEC, duration_s=n / 30)
        x = [loop.warp_phase(f / n, spec, n) for f in range(n)]        # the morph parameter's progress per frame
        meta = f"out/loopC/{vid}_phase.json"
        json.dump({"audio_style": "riser", "depth_doublings_actual": 1.0, "frame_zoom_log10": [v * math.log10(2) for v in x]}, open(meta, "w"))
    sh(PY, "tools/loopc_finish.py", vid, out, meta, old, f"source {j[1]}")
    print("FINISHED", vid, flush=True)


if __name__ == "__main__":
    for v in sys.argv[1:]:
        try:
            run(v)
        except Exception as e:
            print("FAILED", v, repr(e), flush=True)
