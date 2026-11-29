"""rendered/glass/compare.mp4: the glass family on z111 (one 7 s loop each, 720p), a small label at the top
naming each variant, every one at -14 LUFS. Source: out/asmr_src/z111.mp4 (git show
origin/w/loopC:rendered/loopC/z111.mp4). Also writes rendered/glass/compare.json with per-variant numbers.

Usage: NUMBA_NUM_THREADS=4 .venv/bin/python tools/glass_compare.py
"""
import os, sys, json, subprocess, wave
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "render"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
os.chdir(ROOT)
import loop as seamloop
import asmr
from asmr_demo import nframes, loud, regularity, FF

OUT = "rendered/glass"
SRC = "out/asmr_src/z111.mp4"
SPEC = dict(id="z111", pitch_semitones=7, loop_hygiene=True, seam_ease={"half_s": 0.5, "floor": 0.15}, audio_lufs=-14.0,
            audio_seed=7)
RATE = 23.32 / 7 / 3.5
LABEL = {"asmr_glass": "glass", "asmr_glass_bowl": "singing bowl", "asmr_glass_chimes": "wind chimes",
         "asmr_glass_kalimba": "kalimba", "asmr_glass_harmonica": "glass harmonica", "asmr_glass_celesta": "celesta",
         "asmr_glass_tuned": "water glasses"}


def label_png(text, path, w=1080, h=1920):
    import post
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = post.font("sans", 58, 600)
    d.text(((w - d.textlength(text, font=f)) / 2, 170), text, font=f, fill=(255, 255, 255, 255), stroke_width=4,
           stroke_fill=(0, 0, 0, 200))
    img.save(path)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    nf = nframes(SRC)
    segs, auds, rows = [], [], []
    for style in asmr.GLASS_FAMILY:
        png, seg, wav = f"{OUT}/tmp_{style}.png", f"{OUT}/tmp_seg_{style}.mp4", f"{OUT}/tmp_{style}.wav"
        label_png(LABEL[style], png)
        subprocess.check_call(FF + ["-i", SRC, "-i", png, "-filter_complex",
                                    "[0:v][1:v]overlay=0:0,scale=720:1280:flags=lanczos,format=yuv420p", "-an",
                                    "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-maxrate", "5M", "-bufsize", "10M", seg])
        seamloop.make_loop_audio(wav, dict(SPEC, duration_s=nf / 30, audio_style=style), nf, RATE)
        with wave.open(wav) as w:
            x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32767
        os.remove(wav); os.remove(png)
        rows.append(dict(style=style, label=LABEL[style], wav_lufs=round(asmr.lufs(x), 2),
                         wav_peak_dbfs=round(20 * np.log10(np.abs(x).max()), 2), samples=len(x),
                         samples_match=len(x) == nf * seamloop.SPF, regularity=regularity(x)))
        print(json.dumps(rows[-1]), flush=True)
        segs.append(seg); auds.append(x)
    xf = int(0.02 * seamloop.SR)
    a = auds[0]
    for b in auds[1:]:
        r = np.linspace(0, 1, xf)
        a = np.concatenate([a[:-xf], a[-xf:] * (1 - r) + b[:xf] * r, b[xf:]])
    a = np.concatenate([a, np.zeros(xf * (len(auds) - 1))])
    wav = f"{OUT}/tmp_compare.wav"
    with wave.open(wav, "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(seamloop.SR)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())
    lst = f"{OUT}/tmp_list.txt"
    open(lst, "w").write("".join(f"file '{os.path.basename(s)}'\n" for s in segs))
    subprocess.check_call(FF + ["-f", "concat", "-safe", "0", "-i", lst, "-i", wav, "-map", "0:v", "-map", "1:a",
                                "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart",
                                f"{OUT}/compare.mp4"])
    for s in segs:
        os.remove(s)
    os.remove(lst); os.remove(wav)
    I, tp = loud(f"{OUT}/compare.mp4")
    res = dict(file=f"{OUT}/compare.mp4", order=[LABEL[s] for s in asmr.GLASS_FAMILY], seconds_each=nf / 30,
               lufs=I, true_peak_dbtp=tp, variants=rows)
    json.dump(res, open(f"{OUT}/compare.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "variants"}))
