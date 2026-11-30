"""Write the mix batch into data/videos.csv.

Reads plan/mix_batch1.csv and plan/mix_uploads.csv (tools/mix_batch.py), plan/mix_ids.csv (id,youtube_id,
read back from Studio's Content list) and the render sidecars out/<id>.json. Rows are matched by id, so it
is safe to re-run. Usage: python3 tools/apply_mix.py
"""
import csv, json, os, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(path):
    return list(csv.DictReader(open(os.path.join(ROOT, path), newline="")))


if __name__ == "__main__":
    rows = read("data/videos.csv")
    cols = list(rows[0].keys())
    by = {r["id"]: r for r in rows}
    ups = {r["id"]: r for r in read("plan/mix_uploads.csv")}
    ids = {r["id"]: r["youtube_id"] for r in read("plan/mix_ids.csv")}
    for d in read("plan/mix_batch1.csv"):
        i, when = d["id"], d["publish_pt"]
        m = json.load(open(f"{ROOT}/out/{i}.json"))
        spec = json.load(open(f"{ROOT}/specs/{i}.json"))
        r = dict.fromkeys(cols, "")
        r.update(id=i, youtube_id=ids.get(i, ""), format="zoom", status="scheduled" if ids.get(i) else "queued_upload", publish_pt=when, slot=when[11:],
                 title=ups[i]["title"], title_style="number_time", description=ups[i]["description"], cta=d["cta"], hashtags=d["hashtags"],
                 set=d["set"], region=d["region"], palette=d["palette"], saturation="1.0", hue_shift="0.0", duration_s=d["duration_s"],
                 depth_doublings=str(m.get("depth_doublings_actual", "")), speed_dbl_per_s=str(m.get("speed_doublings_per_s", "")), pitch_semitones="0",
                 audio="synth_riser", opening="full_set", on_screen_text="no", loop_type=m.get("loop_type", ""), audio_style="riser", audio_bpm="0",
                 resolution="1080x1920", cadence="5_per_day", final_file=f"rendered/final/{i}.mp4", render_res="1080x1920", arm="formula", batch="mx1")
        where = f"c = {tuple(spec['julia_c'])}" if "julia_c" in spec else f"seed {tuple(spec['seed'])}"
        r["notes"] = (f"mix batch 1 (tools/mix_batch.py): the formula recipe on another picture, {d['set']} {where}, palette new to the formula arm; "
                      f"spec specs/{i}.json, zoom {m['zoom_factor']:.3g} x, black_frac_mean={m.get('black_frac_mean')}; uploaded 2026-11-30")
        if i in by:
            by[i].update(r)
        else:
            rows.append(r); by[i] = r
        if not os.path.exists(f"{ROOT}/rendered/final/{i}.mp4"):
            shutil.copy(f"{ROOT}/out/hq/{i}.mp4", f"{ROOT}/rendered/final/{i}.mp4")
    with open(f"{ROOT}/data/videos.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
    print("videos.csv:", len(rows), "rows; mix rows:", [(r["id"], r["youtube_id"], r["publish_pt"]) for r in rows if r["batch"] == "mx1"])
