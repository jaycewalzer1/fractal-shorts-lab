"""Write the 2026-11-30 rebalance into data/videos.csv and plan/phone_songs.md.

Reads plan/rebalance_2026-11-30.csv (who goes where), plan/formula_batch1.csv (the formula design),
plan/formula_uploads.csv (titles and descriptions as typed into Studio), plan/formula_ids.csv
(id,youtube_id for the formula uploads, read back from Studio) and out/<id>.json (render sidecars).

Safe to re-run: rows are matched by id, and a note is only appended once.
Usage: python3 tools/apply_rebalance.py
"""
import csv, json, os, re, shutil, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAG = "rebalance 2026-11-30"
NEW_COLS = ["arm", "batch", "target_key"]


def read(path):
    return list(csv.DictReader(open(os.path.join(ROOT, path), newline=""))) if os.path.exists(os.path.join(ROOT, path)) else []


def note(r, text):
    if text not in r["notes"]:
        r["notes"] = (r["notes"] + " | " if r["notes"] else "") + text


def formula_row(cols, d, up, yid, when):
    m = json.load(open(f"{ROOT}/out/{d['id']}.json")) if os.path.exists(f"{ROOT}/out/{d['id']}.json") else {}
    r = dict.fromkeys(cols, "")
    r.update(id=d["id"], youtube_id=yid, format="zoom", status="scheduled" if yid else "queued_upload", publish_pt=when, slot=when[11:],
             title=up.get("title", ""), title_style="number_time", description=up.get("description", ""), cta=d["cta"], hashtags=d["hashtags"],
             set="mandelbrot", region="seahorse", palette=d["palette"], saturation="1.0", hue_shift="0.0", duration_s=d["duration_s"],
             depth_doublings=str(m.get("depth_doublings_actual", "")), speed_dbl_per_s=str(m.get("speed_doublings_per_s", "")), pitch_semitones="0",
             audio="synth_riser", opening="full_set", on_screen_text="no", loop_type=m.get("loop_type", ""), audio_style="riser", audio_bpm="0",
             resolution="1080x1920", cadence="5_per_day", loop_variant=d.get("loop_variant", ""), final_file=f"rendered/final/{d['id']}.mp4",
             render_res="1080x1920", arm="formula", batch="f1", target_key=d["target"])
    r["notes"] = (f"formula batch 1 (tools/formula_batch.py), spec specs/{d['id']}.json, target {d['target']}"
                  + (f", zoom {m['zoom_factor']:.3g} x, black_frac_mean={m.get('black_frac_mean')}" if m else ", not rendered yet")
                  + ("; uploaded 2026-11-30" if yid else "; NOT uploaded yet"))
    return r


if __name__ == "__main__":
    path = f"{ROOT}/data/videos.csv"
    rows = read("data/videos.csv")
    cols = list(rows[0].keys()) + [c for c in NEW_COLS if c not in rows[0]]
    for r in rows:
        for c in NEW_COLS:
            r.setdefault(c, "")
    by = {r["id"]: r for r in rows}
    plan = read("plan/rebalance_2026-11-30.csv")
    design = {r["id"]: r for r in read("plan/formula_batch1.csv")}
    ups = {r["id"]: r for r in read("plan/formula_uploads.csv")}
    ids = {r["id"]: r["youtube_id"] for r in read("plan/formula_ids.csv")}

    for p in plan:
        i, when = p["id"], p["new_pt"]
        if p["action"] == "upload":
            new = formula_row(cols, design[i], ups.get(i, {}), ids.get(i, ""), when)
            if i in by:
                by[i].update(new)
            else:
                rows.append(new); by[i] = new
            if os.path.exists(f"{ROOT}/out/hq/{i}.mp4") and not os.path.exists(f"{ROOT}/rendered/final/{i}.mp4"):
                shutil.copy(f"{ROOT}/out/hq/{i}.mp4", f"{ROOT}/rendered/final/{i}.mp4")
            continue
        r = by[i]
        r["arm"] = p["arm"]
        if p["action"] == "phone_song":
            # the row stays replaced_private (the glass copy in Studio); the song upload is Jayce's, on his phone
            r["notes"] = re.sub(r"replan: song at [\d\- :]+\(song_phone\)", "", r["notes"]).rstrip(" |;")
            note(r, f"{TAG}: phone song now due {when} (plan/phone_songs.md)")
            continue
        if r["publish_pt"][:16] != when:
            note(r, f"{TAG}: moved from {r['publish_pt'][:16]}")
        r["publish_pt"], r["slot"] = when, when[11:]

    # the two swapped today, before the plan starts
    by["t08"].update(publish_pt="2026-11-30 15:30", slot="15:30", arm="formula"); note(by["t08"], f"{TAG}: swapped with sc01 to get the 15:30 slot")
    by["sc01"].update(publish_pt="2026-11-30 18:30", slot="18:30", arm="experiment"); note(by["sc01"], f"{TAG}: swapped with t08")
    by["fp01"]["arm"] = "experiment"
    for i in ("t07", "t06", "t05"):
        note(by[i], f"{TAG}: all four length tests now post at 15:30, so length is the only thing that differs from z101")
    by["t06"].update(title="Mandelbrot zoom: 9.6 billion x in 6 seconds", title_style="number_time")
    note(by["t06"], "title was 'Mandelbrot zoom in 6 seconds'; size claim restored so the title matches t08/t07/t05")
    for i in ("s402g", "n507ag", "z111cg", "s405g"):
        by[i]["batch"] = "f0"
        note(by[i], "counted in the formula arm as an already-uploaded variant (not part of the designed batch)")
    for i in ("sp14b", "sp14c", "sp14d"):
        note(by[i], "held back to Dec 18-20 until sp14a (day 1, Dec 2 21:00) reports: pull forward if day 1 clears the channel median, cut if not. "
                    "sp14b also collided with Jayce's own 'what's inside the last pixel?' (Zq2zMOKVfqA, Dec 3 21:00)")
    by["n504r"]["status"] = "cut"
    note(by["n504r"], f"{TAG}: never uploaded, double-booked with sp08a and uses the banned sfx sound")
    if "sc03" in by and by["sc03"]["status"] == "rendering":
        by["sc03"]["publish_pt"] = ""
        note(by["sc03"], f"{TAG}: had 2026-12-17 12:30, now a formula slot; give it an experiment slot when it is rendered")

    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)

    # phone songs: same table, new order and dates; files renamed NN_<id>.mp4 so no stale date sits in the name
    songs = sorted((p for p in plan if p["action"] == "phone_song"), key=lambda p: p["new_pt"])
    md = open(f"{ROOT}/plan/phone_songs.md").read().split("\n")
    old = {}
    for line in md:
        m = re.match(r"\| \d+ \| [^|]+ \| (\S+?)_?([a-z0-9]+)\.mp4 \| (.+?) \| (.+?) \|$", line)
        if m:
            old[m.group(2)] = (m.group(1) + ("_" if m.group(1) else "") + m.group(2) + ".mp4", m.group(3), m.group(4))
    head = [l for l in md[:md.index(next(l for l in md if l.startswith("| # |")))]]
    head = [l.replace("4. Do about two a day.", "4. The dates are spread out now (about one every two days, from Dec 8): experiments get two slots a day and these share them. Upload any time before the date.") for l in head]
    table = ["| # | post at (PT) | file | title | description |", "|---|---|---|---|---|"]
    for n, p in enumerate(songs, 1):
        fname, title, desc = old[p["id"]]
        new_name = f"{n:02d}_{p['id']}.mp4"
        for folder in ("out/phone_songs",):
            src, dst = f"{ROOT}/{folder}/{fname}", f"{ROOT}/{folder}/{new_name}"
            if os.path.exists(src) and src != dst:
                os.rename(src, dst)
        t = dt.datetime.strptime(p["new_pt"], "%Y-%m-%d %H:%M")
        table.append(f"| {n} | {t.strftime('%a %b')} {t.day}, {t.strftime('%I:%M %p').lstrip('0')} | {new_name} | {title} | {desc} |")
    text = "\n".join(head + table) + "\n"
    open(f"{ROOT}/plan/phone_songs.md", "w").write(text)
    if os.path.isdir(f"{ROOT}/out/phone_songs"):
        open(f"{ROOT}/out/phone_songs/SONGS.md", "w").write(text)
    print("videos.csv:", len(rows), "rows;", sum(1 for r in rows if r["arm"] == "formula"), "formula,", sum(1 for r in rows if r["arm"] == "experiment"), "experiment;",
          "formula rows without a youtube id:", [r["id"] for r in rows if r["batch"] == "f1" and not r["youtube_id"]])
