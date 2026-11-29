"""Audio-only swap back to riser (Jayce 2026-11-29: riser on ~60% of posts), video stream copied.

    .venv/bin/python tools/riser_swap.py <id> [<id> ...]

Source is the file that is live now: rendered/glass/<id>.mp4 for the repacked queue, else rendered/final/<id>.mp4.
Rate, ease and pitch are the ones glass_swap logged for that file (plan/glass_swaps*.csv), so the riser climbs at
the same speed as before; ids not in those logs take them from rendered/<id>.json via glass_swap. Writes
rendered/riser/<id>.mp4 and appends to plan/riser_swaps.csv.
"""
import sys, os, json, csv
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glass_swap

logs = pd.concat([pd.read_csv(p, dtype=str) for p in ("plan/glass_swaps.csv", "plan/glass_swaps_sound_worker.csv") if os.path.exists(p)])
logs["gid"] = logs["out"].str.extract(r"/([^/]+)\.mp4$")[0]
logs = logs.drop_duplicates("gid", keep="last").set_index("gid")
for vid in sys.argv[1:]:
    src = f"rendered/glass/{vid}.mp4" if os.path.exists(f"rendered/glass/{vid}.mp4") else f"rendered/final/{vid}.mp4"
    kw = {}
    if vid in logs.index:
        r = logs.loc[vid]
        kw = dict(rate=float(r["rate"]), ease=r["ease"] if r["ease"] in ("C", "none") else "none")
        base = r["id"]
        meta = f"rendered/{base}.json"
        if os.path.exists(meta):
            kw["pitch"] = json.load(open(meta)).get("pitch_semitones", 0) or 0
        else:
            kw["pitch"] = 0
    else:
        meta = next((c for c in (vid, vid[:-1], vid[:-2], vid[:-3]) if os.path.exists(f"rendered/{c}.json")), None)
        kw = dict(meta_id=meta) if meta else {}
    res = glass_swap.swap(vid, src, f"rendered/riser/{vid}.mp4", style="riser", seed=0, **kw)
    new = not os.path.exists("plan/riser_swaps.csv")
    with open("plan/riser_swaps.csv", "a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["id", "src", "rate", "pitch", "ease", "lufs", "true_peak_dbtp", "samples_ok"])
        w.writerow([vid, src, res["rate"], res["pitch"], res["ease"], res["lufs"], res["true_peak_dbtp"], res["samples_match"]])
    print(vid, res["rate"], res["pitch"], res["ease"], res["lufs"], res["true_peak_dbtp"], res["samples_match"], flush=True)
