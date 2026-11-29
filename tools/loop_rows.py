"""Write plan/new_rows/loop.csv: one data/videos.csv-shaped row per loop-test variant (private tests)."""
import csv, json, os
cols = next(csv.reader(open("data/videos.csv")))
os.makedirs("plan/new_rows", exist_ok=True)
rows = []
for k in ("A", "A0", "B", "C", "D", "E"):
    vid = f"loop{k}_y302"
    s = json.load(open(f"specs/{vid}.json")); m = json.load(open(f"out/{vid}.json"))
    r = {c: "" for c in cols}
    r.update(id=vid, format="loop_test", status="rendered_private_test", set=s["set"], region=s["region"], palette=s["palette"],
             saturation=s["saturation"], hue_shift=s["hue_shift"], duration_s=m["duration_s"], depth_doublings=m["depth_doublings_actual"],
             speed_dbl_per_s=round(m["depth_doublings_actual"] / m["duration_s"], 2), pitch_semitones=s["pitch_semitones"],
             audio="synth_" + s["audio_style"], opening="spiral", on_screen_text="no", loop_type="exact", audio_style=s["audio_style"],
             audio_bpm=m.get("audio_bpm", 0), resolution="1080x1920", twin_of="y302", twin_kind=s["twin_kind"],
             format_detail=json.dumps({x: s[x] for x in ("seam_ease", "seam_pulse", "seam_accent", "align_av") if s.get(x)}),
             notes="private loop-seam test for the Shorts player, not for the public queue. " + s["note"])
    rows.append(r)
w = csv.DictWriter(open("plan/new_rows/loop.csv", "w", newline=""), fieldnames=cols)
w.writeheader(); w.writerows(rows)
print(len(rows), "rows")
