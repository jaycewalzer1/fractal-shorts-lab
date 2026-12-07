"""Build videos/: one folder per public or queued Short, plus videos/INDEX.md.

  python3 tools/build_library.py

Each folder gets meta.json, everything known about that video in one place:
  youtube   link, title, description, hashtags (from Studio: data/studio_content.csv, data/descriptions.txt)
  results   views, likes, comments, shares, subs, stayed %, average seconds, % viewed (latest row in data/snapshots.csv)
  retention the audience-retention curve when one was pulled (data/retention.csv, 100 points across the video)
  knobs     what we set when we made it (data/videos.csv)
  measured  what is actually on screen and in the sound (data/features.csv, from tools/extract.py)
  context   posts of the same template in the 72 h before it, and which use of its picture key this is
video.mp4 sits beside it when the source file is in the repo. Folder name = our id (t08), or the
YouTube id when the video has no row in data/videos.csv yet.
"""
import csv, json, os, re, datetime as dt, zoneinfo
from dupe_check import key_of, family

PT, ET = zoneinfo.ZoneInfo("America/Los_Angeles"), zoneinfo.ZoneInfo("America/New_York")
FMT = "%Y-%m-%d %H:%M"


def read(path):
    return list(csv.DictReader(open(path))) if os.path.exists(path) else []


def num(x):
    try:
        return float(x) if "." in str(x) else int(x)
    except (TypeError, ValueError):
        return None


def main():
    studio = read("data/studio_content.csv")
    ours = {r["youtube_id"]: r for r in read("data/videos.csv") if r["youtube_id"]}
    feats = {r["id"]: r for r in read("data/features.csv")}
    pulled = {r["youtube_id"]: r for r in read("data/pulled_from_queue.csv")}
    snaps = {}
    for r in read("data/snapshots.csv"):
        snaps[r["youtube_id"]] = r                      # file is in time order: last one wins
    ret = {r["youtube_id"]: r for r in read("data/retention.csv")}
    desc = {}
    if os.path.exists("data/descriptions.txt"):
        for line in open("data/descriptions.txt"):
            if "|" in line and not line.startswith("#"):
                i, d = line.rstrip("\n").split("|", 1)
                desc[i] = d
    vids = []
    for s in studio:
        when = s["published_pt"] or s["scheduled_pt"]
        if not when:
            continue
        o = ours.get(s["youtube_id"], {})
        t = dt.datetime.strptime(when, FMT).replace(tzinfo=PT)
        status = "public" if s["privacy"] == "PUBLIC" else ("pulled_private" if s["youtube_id"] in pulled else "scheduled")
        d = desc.get(s["youtube_id"]) or " ".join(x for x in (o.get("description", ""), o.get("hashtags", "")) if x)
        vids.append(dict(key=o.get("id") or s["youtube_id"], yid=s["youtube_id"], t=t, status=status, s=s, o=o, desc=d,
                         fam=family(s["title"]), pkey=key_of(s["title"])))
    vids.sort(key=lambda v: v["t"])
    seen = {}
    for v in vids:
        if v["status"] == "pulled_private":
            v["use_n"] = None
            continue
        seen[v["pkey"]] = seen.get(v["pkey"], 0) + 1
        v["use_n"] = seen[v["pkey"]]
        v["prior72"] = sum(1 for o in vids if o["fam"] == "formula" and o["status"] != "pulled_private"
                           and dt.timedelta(0) < v["t"] - o["t"] <= dt.timedelta(hours=72))
    os.makedirs("videos", exist_ok=True)
    index = []
    for v in vids:
        s, o, sn = v["s"], v["o"], snaps.get(v["yid"], {})
        folder = f"videos/{v['key']}"
        os.makedirs(folder, exist_ok=True)
        has_file = os.path.exists(f"{folder}/video.mp4")
        full = v["desc"]
        tags = re.findall(r"#\w+", full + " " + s["title"])
        meta = dict(
            id=v["key"], status=v["status"],
            youtube=dict(id=v["yid"], url=f"https://www.youtube.com/shorts/{v['yid']}",
                         studio=f"https://studio.youtube.com/video/{v['yid']}/edit",
                         title=s["title"], description=full, hashtags=sorted(set(tags), key=tags.index),
                         when_pt=v["t"].strftime(FMT), when_et=v["t"].astimezone(ET).strftime(FMT), duration_s=num(s["dur_s"])),
            results=None if v["status"] != "public" else dict(
                views=num(s["views"]), likes=num(s["likes"]), comments=num(s["comments"]),
                shares=num(sn.get("shares")), subs_gained=num(sn.get("subs")),
                stayed_to_watch_pct=num(sn.get("stayed_pct")), avg_view_s=num(sn.get("avg_view_s")),
                pct_viewed=num(sn.get("pct_viewed")), as_of_pt=s["pulled_pt"]),
            retention=None if v["yid"] not in ret else dict(
                window=ret[v["yid"]]["window"], pulled_utc=ret[v["yid"]]["pulled_utc"],
                pct_by_hundredth=[int(x) for x in ret[v["yid"]]["points"].split()]),
            context=dict(family=v["fam"], picture_key=v["pkey"], use_of_picture=v["use_n"],
                         formula_posts_prior_72h=v.get("prior72")),
            knobs={k: x for k, x in o.items() if x and k not in ("id", "youtube_id", "title", "description", "hashtags", "status", "publish_pt")},
            measured={k: (x if k.startswith("dhash_") else num(x)) for k, x in feats.get(v["key"], {}).items() if k != "id" and x != ""} or None,
            files=dict(video="video.mp4" if has_file else None,
                       spec="spec.json" if os.path.exists(f"{folder}/spec.json") else None,
                       decomposition="decomposition.md" if os.path.exists(f"{folder}/decomposition.md") else None),
            pulled_reason=pulled.get(v["yid"], {}).get("reason"))
        json.dump(meta, open(f"{folder}/meta.json", "w"), indent=1)
        index.append((v, meta, has_file))
    L = ["# Video library", "",
         "Every Short that is public or in the queue, one folder each. Built by `python3 tools/build_library.py`; do not edit by hand.",
         "`meta.json` holds the YouTube link, title, description, hashtags, results, retention (where pulled), our knobs and the measured features.",
         "`video.mp4` is there when the source file is in the repo. The worked example of a full decomposition is [t08](t08/decomposition.md).", "",
         f"{sum(1 for v, _, _ in index if v['status'] == 'public')} public, {sum(1 for v, _, _ in index if v['status'] == 'scheduled')} scheduled, "
         f"{sum(1 for _, _, f in index if f)} with a file.", "",
         "## Public, newest first", "",
         "| folder | posted (ET) | title | len | views | stayed % | % viewed | use | prior 72 h | file |", "|---|---|---|---|---|---|---|---|---|---|"]
    for v, m, f in sorted([x for x in index if x[0]["status"] == "public"], key=lambda x: x[0]["t"], reverse=True):
        r = m["results"]
        fmt = lambda x, p="{:.0f}": "" if x is None else p.format(x)
        L.append(f"| [{v['key']}]({v['key']}/meta.json) | {v['t'].astimezone(ET):%b %d %H:%M} | [{v['s']['title'][:46]}]({m['youtube']['url']}) | "
                 f"{m['youtube']['duration_s']:.0f} | {r['views']:,} | {fmt(r['stayed_to_watch_pct'], '{:.1f}')} | {fmt(r['pct_viewed'])} | "
                 f"{v['use_n']} | {v.get('prior72', '')} | {'yes' if f else ''} |")
    L += ["", "## Queue, soonest first", "", "| folder | goes out (ET) | title | len | family | file |", "|---|---|---|---|---|---|"]
    for v, m, f in [x for x in index if x[0]["status"] == "scheduled"]:
        L.append(f"| [{v['key']}]({v['key']}/meta.json) | {v['t'].astimezone(ET):%b %d %H:%M} | {v['s']['title'][:52]} | {m['youtube']['duration_s']:.0f} | {v['fam']} | {'yes' if f else ''} |")
    L += ["", "## What is missing", "",
          "- Source files for most public videos. They were rendered in sessions whose output was never committed, and YouTube downloads are not part of the workflow. New renders go straight into `videos/<id>/video.mp4`.",
          "- Videos listed under their YouTube id have no row in `data/videos.csv`, so their knobs are blank.",
          "- Retention curves exist only for the videos in `data/retention.csv`. `workflows/04_retention.md` pulls more."]
    active_folders = {v["key"] for v in vids}
    for d in os.listdir("videos"):
        mp = f"videos/{d}/meta.json"
        if d not in active_folders and os.path.exists(mp):
            m = json.load(open(mp))
            if m.get("status") == "scheduled":
                m["status"] = "pulled_private"
                yid = (m.get("youtube") or {}).get("id", "")
                if yid in pulled:
                    m["pulled_reason"] = pulled[yid].get("reason")
                json.dump(m, open(mp, "w"), indent=1)
    open("videos/INDEX.md", "w").write("\n".join(L) + "\n")
    print(f"{len(index)} folders, {sum(1 for _, _, f in index if f)} with video.mp4")


if __name__ == "__main__":
    main()
