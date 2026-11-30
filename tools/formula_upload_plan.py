"""Titles, descriptions, Eastern schedule strings and 4.8 MB upload parts for the formula batch.
Reads plan/formula_batch1.csv, plan/rebalance_2026-11-30.csv and out/<id>.json (for the real zoom factor).
Writes plan/formula_uploads.csv; with --chunk also re-splits out/hq/<id>.mp4 into out/chunks/<id>.partNN."""
import csv, json, os, sys, math, glob, subprocess, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def human(z):
    v, unit = (z / 1e9, "billion") if z >= 1e9 else (z / 1e6, "million")
    if v < 10:
        s = f"{v:.1f}".rstrip("0").rstrip(".")
    else:
        k = int(math.floor(math.log10(v))) - 1
        s = str(int(round(v / 10 ** k) * 10 ** k))
    return f"{s} {unit}"


def describe(cta, n, t):
    base = f"Mandelbrot zoom, {n} x in {t} seconds."
    return {"comment_where": base + " Where should the next zoom go? Comment a spot and I'll render it.",
            "comment_where+send": base + " Where should the next zoom go? Comment a spot and I'll render it. Send this to someone who'd watch it 10 times.",
            "none": base,
            "palette_vote+send": base + f" Which color should the next one be? Comment it. Send this to someone who needs {t} seconds of calm."}[cta]


if __name__ == "__main__":
    when = {r["id"]: r["new_pt"] for r in csv.DictReader(open(f"{ROOT}/plan/rebalance_2026-11-30.csv"))}
    rows = []
    for r in csv.DictReader(open(f"{ROOT}/plan/formula_batch1.csv")):
        mp = f"{ROOT}/out/{r['id']}.json"
        if not os.path.exists(mp) or not os.path.exists(f"{ROOT}/out/hq/{r['id']}.mp4"):
            continue
        m = json.load(open(mp))
        n = human(m["zoom_factor"])
        et = dt.datetime.strptime(when[r["id"]], "%Y-%m-%d %H:%M") + dt.timedelta(hours=3)
        if "--chunk" in sys.argv:
            for p in glob.glob(f"{ROOT}/out/chunks/{r['id']}.part*"):
                os.remove(p)
            subprocess.run(["split", "-b", "4800000", "-d", f"{ROOT}/out/hq/{r['id']}.mp4", f"{ROOT}/out/chunks/{r['id']}.part"], check=True)
        rows.append(dict(id=r["id"], publish_pt=when[r["id"]], et_date=et.strftime("%b ") + str(et.day) + et.strftime(", %Y"),
                         et_time=et.strftime("%I:%M %p").lstrip("0"), size=os.path.getsize(f"{ROOT}/out/hq/{r['id']}.mp4"),
                         parts=len(glob.glob(f"{ROOT}/out/chunks/{r['id']}.part*")),
                         title=f"Mandelbrot zoom: {n} x in {r['duration_s']} seconds",
                         description=describe(r["cta"], n, r["duration_s"]), hashtags=r["hashtags"], zoom_factor=m["zoom_factor"]))
    rows.sort(key=lambda x: x["publish_pt"])
    with open(f"{ROOT}/plan/formula_uploads.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    for x in rows:
        print(x["id"], x["publish_pt"], "|", x["et_date"], x["et_time"], "|", x["size"], x["parts"], "|", x["title"], "|", x["description"], "|", x["hashtags"])
