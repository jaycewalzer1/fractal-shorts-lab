"""Round 3 QA (swarm_prompt section 6) on the finals in out/r3/: numbers per video, a pass/fail per check.

    .venv/bin/python tools/r3_qa.py r3_01 [r3_02 ...]      writes reports/round3_qa.json (merged) and prints rows

Checks: 1080x1920, 30 fps, h264 + aac, 9-15 s (cap 20), hook_black_frac < 0.15, hold_worst_black_second < 0.5,
loop_seam_diff (for loops), integrated LUFS (target -14), true peak <= -1 dBTP, caption on screen in frame one
and inside the safe area (box from post.draw_caption), HUD inside the safe area (r3hud raises otherwise), title
rules (number or ?, under 70 chars, no em dash, lower case), 3 hashtags, and a grep of every piece of metadata
and on-screen text for franchise names. Also writes the probe json and the 6-frame sheet next to the mp4.
"""
import os, sys, json, re, subprocess
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "render"))
sys.path.insert(0, os.path.join(ROOT, "features"))

BANNED = ["minecraft", "mine craft", "mojang", "creeper", "enderman", "ender", "nether", "herobrine", "notch",
          "steve", "redstone", "diamond", "obsidian", "hunger games", "hunger", "mockingjay", "katniss", "peeta",
          "district", "tribute", "capitol", "cornucopia", "odds be ever", "may the odds", "reaping", "fortnite",
          "pubg", "battle royale", "roblox", "terraria", "hytale", "squid game", "apex", "warzone", "valorant",
          "portal", "the end", "speedrunner"]


def probe(path):
    q = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path],
                                  capture_output=True, text=True).stdout)
    v = [s for s in q["streams"] if s["codec_type"] == "video"][0]
    a = [s for s in q["streams"] if s["codec_type"] == "audio"]
    a = a[0] if a else {}
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-map", "0:a", "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    s = r[r.rfind("Summary:"):]
    return {"res": f"{v['width']}x{v['height']}", "fps": v["r_frame_rate"], "vcodec": v["codec_name"],
            "acodec": a.get("codec_name"), "sr": int(a.get("sample_rate", 0)), "video_s": float(v.get("duration", 0)),
            "audio_s": float(a.get("duration", 0)), "frames": int(v.get("nb_frames", 0)),
            "lufs": float(re.search(r"I:\s+(-?[\d.]+) LUFS", s).group(1)),
            "true_peak_dbtp": float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", s).group(1))}


def sheet(mp4, vid, dest, n=6):
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp4],
                               capture_output=True, text=True).stdout)
    import post
    fm = post.font("mono", 26, 500)
    W, H = 360, 640
    out = Image.new("RGB", (W * n + 6 * (n - 1), H + 44), (14, 14, 14))
    d = ImageDraw.Draw(out)
    for k in range(n):
        at = 0.0 if k == 0 else min(dur - 0.1, k * dur / (n - 1))
        f = int(round(at * 30))
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{at:.3f}", "-i", mp4, "-frames:v", "1", "-vf",
                              f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        x = k * (W + 6)
        out.paste(Image.frombuffer("RGB", (W, H), raw), (x, 44))
        d.text((x + 6, 8), f"{vid}  {at:5.2f}s  f{f}", font=fm, fill=(235, 235, 235))
    out.save(dest, quality=88)


def caption_box(spec):
    import post
    if not spec.get("caption"):
        return None, False
    L, box, _, _ = post._caption_layer(spec["caption"], spec.get("caption_y", 470) / 1920, "plate", None, 92, 62, 750)
    return [round(v) for v in box], True


def texts(spec):
    """Every string a viewer can see or read: metadata plus on-screen text."""
    out = [spec.get(k, "") for k in ("id", "title", "description", "hashtags", "caption", "spin", "series")]
    for it in spec.get("hud_items", []):
        for k in ("go_text", "text", "label"):
            if it.get(k):
                out.append(it[k])
        for e in it.get("events", []):
            out.append(e[1])
        if it["type"] == "left":
            out.append("left")
        if it["type"] in ("bars",):
            out += ["hp", "food"]
    return [t for t in out if t]


def check(vid):
    spec = json.load(open(os.path.join(ROOT, "specs", f"{vid}.json")))
    mp4 = os.path.join(ROOT, spec.get("out_dir", "out/r3"), f"{vid}.mp4")
    import extract
    p = probe(mp4)
    f = extract.measure(mp4)
    p.update({k: f[k] for k in ("dur_s", "hook_black_frac", "hold_worst_black_second", "loop_seam_diff")})
    json.dump(p, open(mp4.replace(".mp4", ".probe.json"), "w"), indent=1)
    sheet(mp4, vid, mp4.replace(".mp4", "_sheet.jpg"))
    box, _ = caption_box(spec)
    safe = (48, 134, 928, 1497)
    cap_ok = box is not None and box[0] >= safe[0] and box[2] <= safe[2] and box[1] >= safe[1] and box[3] <= safe[3]
    title = spec.get("title", "")
    tags = spec.get("hashtags", "").split()
    allt = " | ".join(texts(spec)).lower()
    hits = [b for b in BANNED if re.search(r"\b" + re.escape(b) + r"\b", allt)]
    loop = bool(spec.get("loop"))
    r = dict(id=vid, **p, caption=spec.get("caption"), caption_box=box, caption_safe=cap_ok, title=title,
             title_len=len(title), hashtags=spec.get("hashtags"), franchise_hits=hits, loop=loop, audio=spec.get("audio_note", ""))
    fails = []
    if p["res"] != "1080x1920": fails.append("res")
    if p["fps"] != "30/1": fails.append("fps")
    if p["vcodec"] != "h264" or p["acodec"] != "aac": fails.append("codec")
    if not (9 <= p["video_s"] <= 15.05): fails.append("length")
    if p["hook_black_frac"] >= 0.15: fails.append("hook_black")
    if p["hold_worst_black_second"] >= 0.5: fails.append("worst_black_second")
    if abs(p["lufs"] + 14) > 0.6: fails.append("lufs")
    if p["true_peak_dbtp"] > -1.0: fails.append("true_peak")
    if not cap_ok: fails.append("caption_safe")
    if len(title) >= 70 or not (re.search(r"\d", title) or "?" in title) or "\u2014" in title or title != title.lower():
        fails.append("title")
    if len(tags) != 3 or not all(t.startswith("#") for t in tags): fails.append("hashtags")
    if hits: fails.append("franchise")
    if any("\u2014" in t for t in texts(spec)): fails.append("em_dash")
    if loop and p["loop_seam_diff"] > spec.get("seam_max", 0.1): fails.append("loop_seam")
    r["fails"] = fails
    r["pass"] = not fails
    return r


if __name__ == "__main__":
    path = os.path.join(ROOT, "reports", "round3_qa.json")
    allr = json.load(open(path)) if os.path.exists(path) else {}
    for vid in sys.argv[1:]:
        r = check(vid)
        allr[vid] = r
        print(json.dumps({k: r[k] for k in ("id", "res", "fps", "video_s", "hook_black_frac", "hold_worst_black_second",
                                             "loop_seam_diff", "lufs", "true_peak_dbtp", "caption_safe", "franchise_hits", "fails")}))
    json.dump(allr, open(path, "w"), indent=1)
    md = ["# Round 3 QA (swarm_prompt section 6)", "",
          "Measured by tools/r3_qa.py on the finals (ffprobe, ffmpeg ebur128 true peak, features/extract.py). Caption box from "
          "render/post.py's caption layer, checked against the safe area x 48-928, y 134-1497 (bottom 22% and right 14% "
          "kept clear); the HUD raises at render time if any item leaves that box. Franchise grep covers id, title, "
          "description, hashtags, caption, spin, series and every on-screen HUD string, case-insensitive, against: "
          + ", ".join(BANNED) + ".", "",
          "| id | res | fps | s | hook black | worst black s | loop seam | LUFS | true peak dBTP | caption box (safe) | title len | franchise hits | result |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k in sorted(allr):
        r = allr[k]
        seam = f"{r['loop_seam_diff']}" + (" (loops)" if r.get("loop") else " (not a loop)")
        md.append(f"| {k} | {r['res']} | {r['fps']} | {r['video_s']:g} | {r['hook_black_frac']} | {r['hold_worst_black_second']} | "
                  f"{seam} | {r['lufs']} | {r['true_peak_dbtp']} | {r['caption_box']} ({'yes' if r['caption_safe'] else 'NO'}) | "
                  f"{r['title_len']} | {', '.join(r['franchise_hits']) or 'none'} | {'pass' if r['pass'] else 'FAIL ' + ', '.join(r['fails'])} |")
    open(os.path.join(ROOT, "reports", "round3_qa.md"), "w").write("\n".join(md) + "\n")
