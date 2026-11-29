"""Finish worker: the final file of the first video of each spin concept, for qa and Jayce's review.

  python tools/finish.py raw <rid> ...      render a raw (twin spec + loop variant + pinned target) into out/finish/
  python tools/finish.py build <id> ...     overlays from specs/<id>.json onto its raw -> out/hq/<id>.mp4
  python tools/finish.py final <id>=<mp4> ...   copy to rendered/final/<id>.mp4, 6-frame sheet, probe, features

Raws: the twin's own spec, with loop hygiene on and the seam ease from notes/loops.md 6 (B, C or E, the same
numbers tools/loopc_spec.py uses), frame count kept (int(d * 30)) and mandelbrot mini_match zooms pinned to the
target logged in rendered/<twin>.json, so the spin lands on the twin's mini set. The spin is the only change.

Audio of hygiene builds: rebuilt for the final length with loop.make_loop_audio from the raw's spec (same synth,
pitch and climb as the raw; 48 kHz, 1600 samples per frame, no fades, continuous wrap, seam accent for E),
then the logged cues (ding, alarm, ...) are mixed in from render/extras.py.
"""
import sys, os, json, shutil, subprocess, csv, wave
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, "render"))
sys.path.insert(0, os.path.join(ROOT, "features"))
import zoom, post, loop as seamloop
from PIL import Image, ImageDraw

post.SR = 48000                       # every build reads and writes its audio at 48 kHz
FIN = "out/finish"
FINAL = "rendered/final"

EASES = {
    "C": dict(seam_ease=dict(half_s=0.5, floor=0.15)),
    "B": dict(seam_ease=dict(half_s=0.25, floor=0.3)),
    "E": dict(seam_ease=dict(half_s=0.4, floor=0.1), seam_pulse=[0.14, 0.06], seam_accent=dict(gain=0.55, duck=0.45)),
}

# raw id -> twin spec it is built from, loop variant, optional duration change
RAWS = {
    "sp01r": dict(src="z102", ease="C"),
    "sp02r": dict(src="y302", ease="E"),
    "sp03r": dict(src="z111", ease="C"),
    "sp04r": dict(src="n507a", ease="E", morph=0.5),
    "sp05r": dict(src="s403a", ease="B", duration_s=7.5),
    "sp06r": dict(src="n501a", ease="C"),
    "sp13r": dict(src="h04r", ease="C"),
}


def raw_spec(rid):
    r = RAWS[rid]
    src = r["src"]
    s = json.load(open(f"specs/{src}.json"))
    s["audio_style"] = "riser"                     # riser only (2026-11-28: arp, pulse, pad, sfx banned)
    nf = int(round(r["duration_s"] * 30)) if "duration_s" in r else int(s["duration_s"] * 30)
    s.update(id=rid, loop_hygiene=True, out_dir=FIN, finish_source=f"specs/{src}.json", duration_s=round(nf / 30, 6),
             loop_variant=r["ease"], **EASES[r["ease"]])
    m = f"rendered/{src}.json"
    if s.get("set") == "mandelbrot" and s.get("loop") != "exact" and os.path.exists(m) and not s.get("pin_target"):
        mm = json.load(open(m))
        s["pin_target"] = [mm["target"][0], mm["target"][1], mm["target_period"]]
    os.makedirs("specs/finish", exist_ok=True)
    json.dump(s, open(f"specs/finish/{rid}.json", "w"), indent=1)
    return s


def render_raw(rid):
    if rid == "sp06f":                              # the fake half of sp06: same eased path, z^3.03 + c
        post.render_power_twin("specs/finish/sp06r.json", 3.03, "sp06f")
        return
    s = raw_spec(rid)
    meta = zoom.render(s)
    if RAWS[rid].get("morph"):
        # mini_match seam morph (loop.py morph): the last 0.5 s dissolve into the true view one cycle earlier,
        # so the end frame is the frame before frame one on the same camera path
        src, dst = f"{FIN}/{rid}.mp4", f"{FIN}/{rid}m.mp4"
        seamloop.morph_seam(s, src, dst, RAWS[rid]["morph"])
        meta["seam_morph_s"] = RAWS[rid]["morph"]
        json.dump(meta, open(f"{FIN}/{rid}m.json", "w"), indent=1)
    print("raw", rid, meta["zoom_factor"], meta.get("target"), meta.get("target_period"), flush=True)


def loop_audio(rawspec, rawmeta, n):
    """The raw's own loop synth, made for n frames (the final length, tails included)."""
    nf_raw = len(rawmeta["frame_zoom_log10"])
    rate = rawmeta["depth_doublings_actual"] / (nf_raw / 30) / 3.5
    tmp = f"{FIN}/_bed_{os.getpid()}.wav"
    seamloop.make_loop_audio(tmp, dict(rawspec, audio_style="riser"), n, rate)     # riser only
    with wave.open(tmp) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32767
    os.remove(tmp)
    return a


def build(vid):
    sp = json.load(open(f"specs/{vid}.json"))
    fin = sp.get("finish", {})
    c = post.Clip.open(sp["raw"])
    for step in sp["overlays"]:
        step = dict(step)
        mode = step.pop("mode")
        c = post.apply_overlay(c, mode, **step)
    hyg = bool(fin.get("hygiene"))
    if hyg:
        rs = json.load(open(fin["raw_spec"]))
        rm = json.load(open(os.path.splitext(sp["raw"])[0] + ".json"))
        c.audio = loop_audio(rs, rm, c.n)
        c.log.append(dict(mode="audio", style=rs.get("audio_style"), hygiene=True, change="loop audio rebuilt for the final length"))
    extra = {k: sp[k] for k in ("twin_of", "twin_kind", "spin", "view_mode", "caption", "caption_kind", "hud",
                                "payoff_end", "ask_location", "title", "loop_variant") if k in sp}
    path = c.write(vid, extra_meta=extra, hygiene=hyg, mix_cues=fin.get("mix_cues", True),
                   beds=[tuple(b) for b in fin.get("beds", [])])
    return path


# ---------------------------------------------------------------- final files
def sheet6(mp4, dest, vid):
    """6-frame contact sheet: frame one, four evenly spaced, last frame."""
    n = post.probe_frames(mp4)
    idx = [0, n // 5, 2 * n // 5, 3 * n // 5, 4 * n // 5, n - 1]
    w, h = 360, 640
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", mp4, "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)
    im = Image.new("RGB", (6 * w + 5 * 8, h + 44), (18, 18, 18))
    d = ImageDraw.Draw(im)
    f = post.font("mono", 24, 500)
    for k, i in enumerate(idx):
        x = k * (w + 8)
        im.paste(Image.fromarray(fr[min(i, len(fr) - 1)]), (x, 44))
        d.text((x + 6, 10), f"{vid}  {i / 30:.2f}s  f{i}", font=f, fill=(230, 230, 230))
    im.save(dest, quality=88)
    return dest


def probe(mp4):
    q = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                   "stream=codec_name,codec_type,width,height,r_frame_rate,duration,sample_rate,channels:format=duration",
                                   "-of", "json", mp4], capture_output=True, text=True).stdout)
    v = [s for s in q["streams"] if s["codec_type"] == "video"][0]
    a = [s for s in q["streams"] if s["codec_type"] == "audio"]
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mp4, "-map", "0:a", "-f", "f32le", "-"], capture_output=True).stdout
    pk = float(np.abs(np.frombuffer(raw, np.float32)).max()) if raw else 0     # loudest sample of any channel
    ch = int(a[0].get("channels", 1)) if a else 1
    raw = raw[: len(raw) // ch // 4 * 4]                                        # decoded_samples counts per channel
    return dict(res=f"{v['width']}x{v['height']}", fps=v["r_frame_rate"], vcodec=v["codec_name"],
                acodec=a[0]["codec_name"] if a else None, sr=int(a[0]["sample_rate"]) if a else None,
                video_s=float(v["duration"]), audio_s=float(a[0]["duration"]) if a else None,
                container_s=float(q["format"]["duration"]), frames=post.probe_frames(mp4),
                peak_dbfs=round(20 * np.log10(max(pk, 1e-9)), 2), decoded_samples=len(raw) // 4)


def final(vid, src):
    import extract
    os.makedirs(FINAL, exist_ok=True)
    dst = f"{FINAL}/{vid}.mp4"
    shutil.copyfile(src, dst)
    sheet6(dst, f"{FINAL}/{vid}_sheet.jpg", vid)
    pr = probe(dst)
    feats = extract.measure(dst)
    rows = {}
    p = "plan/new_rows/finish_features.csv"
    if os.path.exists(p):
        rows = {r["id"]: r for r in csv.DictReader(open(p))}
    rows[vid] = feats
    with open(p, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(feats.keys()))
        w.writeheader()
        w.writerows([rows[k] for k in sorted(rows)])
    pr.update({k: feats[k] for k in ("dur_s", "hook_black_frac", "hold_worst_black_second", "loop_seam_diff")})
    json.dump(pr, open(f"{FINAL}/{vid}.probe.json", "w"), indent=1)
    print("final", vid, json.dumps(pr), flush=True)
    return pr


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "raw":
        for r in a[1:]:
            render_raw(r)
    elif a[0] == "build":
        for v in a[1:]:
            build(v)
    elif a[0] == "final":
        for x in a[1:]:
            vid, _, src = x.partition("=")
            final(vid, src or f"out/hq/{vid}.mp4")
