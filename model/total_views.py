"""Writes the big "Total views" counter at the top of README.md.

Total = sum over every video of its best-known view count:
  - the live public count from the YouTube Data API, when YOUTUBE_API_KEY is set
    (cached in data/live_views.csv), else
  - the latest Studio snapshot in data/snapshots.csv (max of the two view columns).
Private/deleted videos keep their last snapshot so views already earned still count.

Run: python3 model/total_views.py            (README counter only)
     python3 model/total_views.py --fetch    (pull live counts first, needs YOUTUBE_API_KEY)
"""
import os, sys, json, datetime, urllib.request, urllib.parse
from zoneinfo import ZoneInfo
import pandas as pd

START, END = "<!-- total-views:start -->", "<!-- total-views:end -->"
LIVE = "data/live_views.csv"


def fetch_live():
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        print("YOUTUBE_API_KEY not set, using snapshots only")
        return
    ids = sorted(set(pd.read_csv("data/videos.csv", dtype=str)["youtube_id"].dropna()) - {""})
    rows, now = [], datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    for i in range(0, len(ids), 50):
        q = urllib.parse.urlencode({"part": "statistics", "id": ",".join(ids[i:i + 50]), "key": key})
        with urllib.request.urlopen(f"https://www.googleapis.com/youtube/v3/videos?{q}", timeout=30) as r:
            for it in json.load(r).get("items", []):
                rows.append({"youtube_id": it["id"], "views": int(it["statistics"].get("viewCount", 0)), "fetched_utc": now})
    if rows:
        pd.DataFrame(rows).to_csv(LIVE, index=False)
    print(f"live counts for {len(rows)} of {len(ids)} videos")


def total():
    s = pd.read_csv("data/snapshots.csv").sort_values("snapshot_date").groupby("youtube_id").tail(1)
    best = s.set_index("youtube_id")[["views_analytics_28d", "views_content_list"]].max(axis=1).fillna(0)
    if os.path.exists(LIVE):
        live = pd.read_csv(LIVE).set_index("youtube_id")["views"]
        best = pd.concat([best, live], axis=1).max(axis=1)
    best = best[best > 0]
    return int(best.sum()), len(best)


def block():
    n, vids = total()
    stamp = datetime.datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%b %-d, %Y %-I:%M %p PT")
    src = "live YouTube counts + Studio snapshots" if os.path.exists(LIVE) else "latest Studio snapshot"
    return "\n".join([START, f'<h1 align="center">Total views: {n:,}</h1>',
                      f'<p align="center"><sub>{vids} videos · count changed {stamp} · {src}</sub></p>', END])


def write_readme(path="README.md"):
    txt = open(path).read() if os.path.exists(path) else ""
    new = block()
    if START in txt and END in txt:
        old = txt[txt.index(START):txt.index(END)]
        same = lambda b: [l.split(" · count changed")[0] for l in b.splitlines()[:3]]
        if same(old) == same(new):
            return  # count unchanged: leave the file alone so hourly runs don't make empty commits
        txt = txt[:txt.index(START)] + new + txt[txt.index(END) + len(END):]
    else:
        txt = new + "\n\n" + txt
    open(path, "w").write(txt)


if __name__ == "__main__":
    if "--fetch" in sys.argv:
        fetch_live()
    write_readme()
    print("total views:", f"{total()[0]:,}")
