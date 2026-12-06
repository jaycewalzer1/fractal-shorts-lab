"""Bring data/videos.csv status and publish_pt in line with Studio (data/studio_content.csv) and
data/pulled_from_queue.csv. Run after tools/ingest_studio.py. Only touches rows whose youtube_id Studio knows.

  python3 tools/sync_status.py
"""
import csv

rows = list(csv.DictReader(open("data/videos.csv")))
cols = list(rows[0].keys())
studio = {r["youtube_id"]: r for r in csv.DictReader(open("data/studio_content.csv"))}
pulled = {r["youtube_id"] for r in csv.DictReader(open("data/pulled_from_queue.csv"))}
n = 0
for r in rows:
    s = studio.get(r["youtube_id"])
    if not s:
        # Studio's public + scheduled list does not have it: it is no longer in the queue
        if r["status"] == "scheduled":
            r["status"] = "private"
            n += 1
        continue
    if r["youtube_id"] in pulled and s["privacy"] != "PUBLIC":
        new, when = "pulled_private", r["publish_pt"]
    elif s["privacy"] == "PUBLIC":
        new, when = "public", s["published_pt"]
    elif s["scheduled_pt"]:
        new, when = "scheduled", s["scheduled_pt"]
    else:
        continue
    if (r["status"], r["publish_pt"]) != (new, when):
        r["status"], r["publish_pt"] = new, when
        n += 1
with open("data/videos.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    w.writerows(rows)
known = {r["youtube_id"] for r in rows}
missing = [s for i, s in studio.items() if i not in known and (s["privacy"] == "PUBLIC" or s["scheduled_pt"])]
print(f"{n} rows updated; {len(missing)} Studio videos have no row in data/videos.csv:")
for s in missing:
    print("  ", s["youtube_id"], s["privacy"], s["published_pt"] or s["scheduled_pt"], s["title"][:50])
