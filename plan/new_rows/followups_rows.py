"""Build plan/new_rows/followups.csv (overlay.csv columns) for the follow-up finals sp14b-d, sp05b, sp08b, sp08c,
from their specs, rendered/final/<id>.probe.json and the sp05a / sp08a rows as templates. Read only on data/.

Usage: python3 plan/new_rows/followups_rows.py
"""
import csv, json
head = next(csv.reader(open("plan/new_rows/overlay.csv")))
tpl = {r["id"]: r for f in ("plan/new_rows/overlay.csv", "plan/new_rows/looks.csv") for r in csv.DictReader(open(f))}
twins = {r["id"]: r for r in csv.DictReader(open("data/videos.csv"))}
feats = {r["id"]: r for r in csv.DictReader(open("plan/new_rows/finish_features.csv"))}
out = []


def fin(vid, extra=""):
    p = json.load(open(f"rendered/final/{vid}.probe.json"))
    return (f"FINAL rendered/final/{vid}.mp4 (sheet {vid}_sheet.jpg): {p['dur_s']:g} s, hook_black {p['hook_black_frac']}, "
            f"worst black second {p['hold_worst_black_second']}, seam {p['loop_seam_diff']}, audio 48000 Hz peak {p['peak_dbfs']} dBFS; "
            f"{p['lufs']} LUFS, true peak {p['true_peak_dbtp']} dBTP; {p['audio_style']} seed {p['audio_seed']}{extra}"), p


for vid, chain in (("sp14b", "sp14a"), ("sp14c", "sp14b"), ("sp14d", "sp14c")):
    sp = json.load(open(f"specs/{vid}.json"))
    notes, p = fin(vid, f"; episode {sp['day']} of 4 on the shared deep path (render/deep.py, w/deep), first frame = {chain}'s "
                        f"last frame (renderer PNG diff 0.0); not a loop; glass via tools/glass_swap.py")
    r = {k: "" for k in head}
    r.update(id=vid, format="spin_2d", status="final_awaiting_review", title=sp["title"], title_style="number",
             description=sp["description"], cta="", hashtags=sp["hashtags"], set="mandelbrot", region="sp14_path", palette="deep_sky",
             saturation="1.0", hue_shift="0.0", duration_s=p["dur_s"],
             depth_doublings=round(sp["x_end"] - sp["x_start"], 2) if isinstance(sp["x_end"], (int, float)) else round(197.8 - sp["x_start"], 2),
             pitch_semitones="0", audio="synth_glass", opening="deep_continue", on_screen_text="yes", notes=notes, loop_type="none",
             audio_style=p["audio_style"], audio_bpm="0", resolution="1080x1920", twin_of="", twin_kind="", format_detail="day_series",
             spin="day_series", view_mode="zoom_2d", caption=sp["caption"], caption_kind="relatable", hud="depth", payoff_end="yes",
             ask_location="none", loop_variant="", final_file=f"rendered/final/{vid}.mp4")
    r["speed_dbl_per_s"] = round(float(r["depth_doublings"]) / p["dur_s"], 2)
    out.append(r)

for vid, base in (("sp05b", "sp05a"), ("sp08b", "sp08a"), ("sp08c", "sp08a")):
    sp = json.load(open(f"specs/{vid}.json"))
    tw = twins[sp["twin_of"]]
    extra = {"sp05b": "; caption via render/post.py (two lines at 74 px); not a loop (z112 is not), no seam ease",
             "sp08b": "; caption via render/post.py; loop variant C; target pinned from rendered/s402.json",
             "sp08c": "; caption via render/post.py; loop variant C; target pinned from rendered/s405.json; "
                      "5-frame seam cross-fade (finish.py xfade, as sp11): seam 0.268 -> 0.078 vs twin 0.216"}[vid]
    notes, p = fin(vid, extra)
    r = dict(tpl[base])
    r.update(id=vid, title=sp["title"], description=sp["description"], hashtags=sp["hashtags"], notes=notes,
             audio_style=p["audio_style"], duration_s=p["dur_s"], twin_of=sp["twin_of"], caption=sp["caption"],
             final_file=f"rendered/final/{vid}.mp4", region=tw["region"], depth_doublings=tw["depth_doublings"],
             speed_dbl_per_s=round(float(tw["depth_doublings"]) / p["dur_s"], 2), status="final_awaiting_review")
    if vid == "sp05b":
        r.update(loop_type="none", loop_variant="", format_detail="none", payoff_end="no", hue_shift=tw["hue_shift"],
                 palette=tw["palette"], opening=tw["opening"] or "full_set", pitch_semitones=tw["pitch_semitones"] or "0")
    else:
        r.update(palette="flag_" + sp["params"]["country"], pitch_semitones=tw["pitch_semitones"] or "0")
    out.append(r)

with open("plan/new_rows/followups.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=head)
    w.writeheader()
    w.writerows(out)
for r in out:
    print(r["id"], r["title"], "|", r["audio_style"], r["duration_s"])
