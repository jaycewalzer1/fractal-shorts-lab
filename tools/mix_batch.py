"""The mix batch: the formula recipe on other fractal types and regions in colours the arm has not used.

Reads specs/mx*.json and the render sidecars out/<id>.json; writes plan/mix_batch1.csv (the design and the
slots) and plan/mix_uploads.csv (title, description, hashtags, Eastern date and time, file size and parts,
as typed into Studio). Description and hashtags are held at batch 1's control level so the picture is the
only thing that differs from a batch 1 post at the same time of day.

Usage: python3 tools/mix_batch.py
"""
import csv, json, os, glob, datetime as dt
from formula_upload_plan import human

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLOTS = {"mx01": "2026-12-09 15:30", "mx02": "2026-12-09 18:30", "mx03": "2026-12-09 21:00",
         "mx04": "2026-12-10 09:30", "mx05": "2026-12-10 12:30", "mx06": "2026-12-10 21:00"}
NAME = {"julia": ("Julia set zoom", "#juliaset #fractal #math #shorts"), "mandelbrot": ("Mandelbrot zoom", "#mandelbrot #fractal #math #shorts")}
ASK = "Where should the next zoom go? Comment a spot and I'll render it."

if __name__ == "__main__":
    design, ups = [], []
    for i, when in SLOTS.items():
        spec = json.load(open(f"{ROOT}/specs/{i}.json"))
        m = json.load(open(f"{ROOT}/out/{i}.json")) if os.path.exists(f"{ROOT}/out/{i}.json") else {}
        name, tags = NAME[spec["set"]]
        z = m.get("zoom_factor")
        n = human(z) if z else "?"
        et = dt.datetime.strptime(when, "%Y-%m-%d %H:%M") + dt.timedelta(hours=3)
        f = f"{ROOT}/out/hq/{i}.mp4"
        design.append(dict(id=i, publish_pt=when, set=spec["set"], region=spec["region"], palette=spec["palette"], duration_s=spec["duration_s"],
                           cta="comment_where", hashtags=tags, zoom_factor=z or "", loop_type=m.get("loop_type", ""), black_frac_mean=m.get("black_frac_mean", "")))
        ups.append(dict(id=i, publish_pt=when, et_date=f"{et.strftime('%b')} {et.day}, {et.year}", et_time=et.strftime("%I:%M %p").lstrip("0"),
                        size=os.path.getsize(f) if os.path.exists(f) else "", parts=len(glob.glob(f"{ROOT}/out/chunks/{i}.part*")),
                        title=f"{name}: {n} x in {spec['duration_s']} seconds", description=f"{name}, {n} x in {spec['duration_s']} seconds. {ASK}", hashtags=tags, zoom_factor=z or ""))
    for path, rows in (("plan/mix_batch1.csv", design), ("plan/mix_uploads.csv", ups)):
        with open(f"{ROOT}/{path}", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    for u in ups:
        print(u["id"], u["et_date"], u["et_time"], u["size"], u["parts"], "|", u["title"])
