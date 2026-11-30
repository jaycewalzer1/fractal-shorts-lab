"""Write the audience-watch recreations into data/videos.csv and move the phone songs out of their way.

Jayce, 2026-11-30: "these are good queue em all in the trial slots". The experiment slots were full to Dec 27,
so the six recreations take the first six phone-song slots (Dec 8-18: nothing in Studio had to move, the songs
are not uploaded yet) and every song moves six places down the list; the last six land on the experiment
slots of Dec 28-30.

Reads plan/recreations.csv. Safe to re-run: rows are matched by id and the song table is rebuilt from
SONG_SLOTS. Usage: python3 tools/apply_recreations.py
"""
import csv, os, re, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAG = "recreations 2026-11-30"
SONG_SLOTS = ["2026-12-20 15:30", "2026-12-21 21:00", "2026-12-22 21:00", "2026-12-23 18:30", "2026-12-24 12:30", "2026-12-25 15:30",
              "2026-12-25 18:30", "2026-12-26 12:30", "2026-12-26 21:00", "2026-12-27 15:30", "2026-12-27 21:00",
              "2026-12-28 09:30", "2026-12-28 18:30", "2026-12-29 09:30", "2026-12-29 12:30", "2026-12-30 15:30", "2026-12-30 18:30"]


def read(path):
    return list(csv.DictReader(open(os.path.join(ROOT, path), newline="")))


if __name__ == "__main__":
    rows = read("data/videos.csv")
    cols = list(rows[0].keys())
    by = {r["id"]: r for r in rows}
    for d in read("plan/recreations.csv"):
        r = dict.fromkeys(cols, "")
        when = d["publish_pt"]
        r.update(id=d["id"], youtube_id=d["youtube_id"], format=d["format"], status="scheduled", publish_pt=when, slot=when[11:], title=d["title"],
                 title_style="plain", description=d["description"], cta="none", hashtags=d["hashtags"], set=d["set"], region="full_set" if d["set"] else "",
                 duration_s=d["duration_s"], audio="synth_" + d["audio_style"], on_screen_text="no", loop_type="none", audio_style=d["audio_style"],
                 audio_bpm="0", resolution="1080x1920", cadence="5_per_day", final_file=f"rendered/final/{d['id']}.mp4", render_res="1080x1920",
                 arm="experiment", batch="rc1",
                 notes=f"{TAG}: recreation of what our viewers watch ({d['reference']}), notes/audience_watch.md; render/recreate, file out/rec/{d['file']}.mp4; "
                       "not a zoom, approved by Jayce for the trial slots; took a phone-song slot; uploaded 2026-11-30")
        if d["id"] in by:
            by[d["id"]].update(r)
        else:
            rows.append(r); by[d["id"]] = r

    md = open(f"{ROOT}/plan/phone_songs.md").read().split("\n")
    out, n = [], 0
    for line in md:
        m = re.match(r"\| (\d+) \| [^|]+ \| (\d+)_([a-z0-9]+)\.mp4 \|(.*)$", line)
        if m:
            when = SONG_SLOTS[int(m.group(1)) - 1]
            t = dt.datetime.strptime(when, "%Y-%m-%d %H:%M")
            line = f"| {m.group(1)} | {t.strftime('%a %b')} {t.day}, {t.strftime('%I:%M %p').lstrip('0')} | {m.group(2)}_{m.group(3)}.mp4 |{m.group(4)}"
            r = by.get(m.group(3))
            if r is not None:
                r["notes"] = re.sub(r" \| " + TAG + r": phone song now due [\d\- :]+", "", r["notes"]) + f" | {TAG}: phone song now due {when}"
            n += 1
        line = line.replace("(about one every two days, from Dec 8)", "(from Dec 20, one or two a day; they moved back on 2026-11-30 to make room for six recreation videos)")
        out.append(line)
    text = "\n".join(out)
    open(f"{ROOT}/plan/phone_songs.md", "w").write(text)
    if os.path.isdir(f"{ROOT}/out/phone_songs"):
        open(f"{ROOT}/out/phone_songs/SONGS.md", "w").write(text)
    with open(f"{ROOT}/data/videos.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
    print("videos.csv:", len(rows), "rows; recreations:", [(r["id"], r["publish_pt"]) for r in rows if r["batch"] == "rc1"], "; songs re-dated:", n)
