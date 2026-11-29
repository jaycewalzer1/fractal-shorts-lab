"""Build plan/new_rows/overlay.csv (videos.csv header + the section 6 columns) and plan/new_rows/overlay_features.csv
(features/extract.py measurements) for the overlay worker's finished videos. The lead merges both.
Does not touch data/videos.csv or data/features.csv.

Usage: python3 plan/new_rows/overlay_rows.py sp01 sp02 ...
"""
import csv, json, os, sys
sys.path.insert(0, "features")
import extract

NEW = ["spin", "view_mode", "caption", "caption_kind", "hud", "payoff_end", "ask_location"]
head = next(csv.reader(open("data/videos.csv")))
rows = {r["id"]: r for r in csv.DictReader(open("data/videos.csv"))}
feats = []
out = []
for vid in sys.argv[1:]:
    sp = json.load(open(f"specs/{vid}.json"))
    m = json.load(open(f"out/{vid}.json"))
    twin = rows.get(sp["twin_of"], {})
    f = extract.measure(f"out/hq/{vid}.mp4")
    feats.append(f)
    r = {k: "" for k in head + NEW}
    for k in ("set", "region", "palette", "saturation", "hue_shift", "depth_doublings", "speed_dbl_per_s", "pitch_semitones",
              "audio", "opening", "loop_type", "audio_style", "audio_bpm"):
        r[k] = twin.get(k, "")
    changes = [s for s in m["overlay_log"] if s["mode"] in ("lift", "retime", "repeat", "tail", "doors", "lowpower", "freeze_tag", "end_card", "warm")]
    loop = twin.get("loop_type", "")
    if any(s["mode"] in ("tail", "doors", "lowpower", "freeze_tag", "warm") for s in changes):
        loop = "none" if loop == "none" else "payoff_tail"      # the added payoff sits between the zoom's end and frame one
    r.update(id=vid, format="spin_2d" if sp["view_mode"] == "zoom_2d" else "spin_split", status="rendered_awaiting_review",
             title=sp["title"], title_style="question" if "?" in sp["title"] else ("number" if any(ch.isdigit() for ch in sp["title"]) else "relatable"),
             hashtags="#mandelbrot #fractal #shorts", duration_s=m["duration_s"], on_screen_text="yes", loop_type=loop,
             resolution="1080x1920", twin_of=sp["twin_of"], twin_kind=sp["spin"], format_detail=sp["payoff"],
             spin=sp["spin"], view_mode=sp["view_mode"], caption=sp["caption"], caption_kind=sp["caption_kind"], hud=sp["hud"],
             payoff_end=sp["payoff_end"], ask_location=sp["ask_location"],
             notes=(f"spec specs/{vid}.json; raw {'+'.join(m['raw'])}; cues out/hq/{vid}.cues.json (not mixed); "
                    f"hook_black_frac={f['hook_black_frac']}; changes vs twin: "
                    + ("; ".join(s.get("change") or s["mode"] for s in changes) or "overlays only")))
    if m.get("audio_style") and m["audio_style"] != r["audio_style"]:
        r["audio_style"], r["audio"], r["audio_bpm"] = m["audio_style"], "synth", "0"
        r["notes"] += (f"; music bed switched to {m['audio_style']} (arp banned 2026-11-28): the twin is the {m['audio_style']} "
                       f"re-render of {sp['twin_of']} (new id from the lead), not the arp original")
    if sp["view_mode"] == "split":
        r["set"] = "multibrot3+multibrot3.03"
    out.append(r)
os.makedirs("plan/new_rows", exist_ok=True)
with open("plan/new_rows/overlay.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=head + NEW); w.writeheader(); w.writerows(out)
with open("plan/new_rows/overlay_features.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(feats[0].keys())); w.writeheader(); w.writerows(feats)
for f in feats:
    print(f["id"], f["dur_s"], "hook_black", f["hook_black_frac"], "worst_black_s", f["hold_worst_black_second"], "seam", f["loop_seam_diff"])
