"""Turn one Studio pull (tools/studio_pull.js text dump) into data rows.

  python3 tools/ingest_studio.py data/pulls/<stamp>.txt [--dry]

- appends one row per public video to data/snapshots.csv (with snapshot_pt, the pull time in Pacific)
- rewrites data/studio_content.csv: every Short in Studio with privacy, publish/schedule time, views
- prints a reconciliation: Studio ids that data/videos.csv does not know, and rows whose status or
  time disagrees with Studio (the 1080p-swap id gotcha), so they get fixed by hand, not silently
"""
import sys, csv, datetime as dt, zoneinfo
import pandas as pd

PT = zoneinfo.ZoneInfo("America/Los_Angeles")


def parse(path):
    secs, cols, cur = {}, {}, None
    for line in open(path):
        line = line.rstrip("\n")
        if not line:
            continue
        if line.startswith("#pulled_at"):
            secs["pulled_at"] = line.split(" ", 1)[1]
        elif line.startswith("#"):
            name, header = line[1:].split(" ", 1)
            cur, cols[name], secs[name] = name, header.split("|"), []
        elif cur:
            f = line.split("|")
            secs[cur].append(dict(zip(cols[cur], f + [""] * (len(cols[cur]) - len(f)))))
    return secs


def pt(sec):
    return dt.datetime.fromtimestamp(int(sec), PT).strftime("%Y-%m-%d %H:%M") if sec and sec != "0" else ""


def main():
    path = sys.argv[1]
    p = parse(path)
    when = dt.datetime.fromisoformat(p["pulled_at"].replace("Z", "+00:00")).astimezone(PT)
    perf = {r["id"]: r for r in p.get("perf", [])}
    stayed = {r["id"]: r for r in p.get("stayed", [])}
    content = {r["id"]: r for r in p.get("content", [])}

    rows = []
    for yid in sorted(set(perf) | {k for k, r in content.items() if r["privacy"] == "PUBLIC"}):
        a, s, c = perf.get(yid, {}), stayed.get(yid, {}), content.get(yid, {})
        rows.append(dict(snapshot_date=when.strftime("%Y-%m-%d"), snapshot_pt=when.strftime("%Y-%m-%d %H:%M"), youtube_id=yid,
                         views_analytics_28d=a.get("EXTERNAL_VIEWS", ""), views_content_list=c.get("views", ""),
                         avg_view_s=a.get("AVERAGE_WATCH_TIME", ""), pct_viewed=a.get("AVERAGE_WATCH_PERCENTAGE", ""),
                         stayed_pct=s.get("SHORTS_FEED_IMPRESSIONS_VTR", ""), subs=a.get("SUBSCRIBERS_NET_CHANGE", ""),
                         shares=a.get("SHARINGS", ""), comments=a.get("COMMENTS", "") or c.get("comments", ""),
                         likes=c.get("likes", ""), note="" if a else "content list only (analytics lags a day)"))

    old = pd.read_csv("data/snapshots.csv", dtype=str).fillna("")
    if "--dry" not in sys.argv:
        if not (old.get("snapshot_pt", pd.Series(dtype=str)) == when.strftime("%Y-%m-%d %H:%M")).any():
            new = pd.concat([old, pd.DataFrame(rows, dtype=str)], ignore_index=True).fillna("")
            cols = ["snapshot_date", "snapshot_pt"] + [c for c in new.columns if c not in ("snapshot_date", "snapshot_pt")]
            new[cols].to_csv("data/snapshots.csv", index=False)
        else:
            print("pull already ingested; snapshots unchanged")
        if content:
            with open("data/studio_content.csv", "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["youtube_id", "privacy", "published_pt", "scheduled_pt", "dur_s", "views", "likes", "comments", "title", "pulled_pt"])
                for r in content.values():
                    w.writerow([r["id"], r["privacy"], pt(r["published_s"]), pt(r["scheduled_s"]),
                                round(int(r["dur_ms"] or 0) / 1000, 1), r["views"], r["likes"], r["comments"], r["title"], when.strftime("%Y-%m-%d %H:%M")])
    print(f"{len(rows)} snapshot rows for {when:%Y-%m-%d %H:%M} PT")

    # reconciliation against data/videos.csv
    v = pd.read_csv("data/videos.csv", dtype=str).fillna("")
    known = set(v["youtube_id"])
    live = {k: r for k, r in content.items() if r["privacy"] == "PUBLIC" or r["scheduled_s"]}
    unknown = [k for k in live if k not in known]
    if unknown:
        print("\nIn Studio (public or scheduled) but not in data/videos.csv:")
        for k in unknown:
            r = live[k]
            print(f"  {k}  {r['privacy']:7} {pt(r['published_s']) or pt(r['scheduled_s'])}  {r['title'][:60]}")
    if content:
        print("\nvideos.csv rows that disagree with Studio:")
        n = 0
        for _, r in v[v["status"].isin(["public", "scheduled"])].iterrows():
            c = content.get(r["youtube_id"])
            if c is None:
                print(f"  {r['id']:8} {r['youtube_id']}  status={r['status']} but not in Studio"); n += 1
                continue
            st = "public" if c["privacy"] == "PUBLIC" else ("scheduled" if c["scheduled_s"] else "private")
            t = pt(c["published_s"]) or pt(c["scheduled_s"])
            if st != r["status"] or (t and r["publish_pt"][:16] != t[:16] and len(r["publish_pt"]) > 10):
                print(f"  {r['id']:8} {r['youtube_id']}  csv {r['status']} {r['publish_pt']}  studio {st} {t}"); n += 1
        if not n:
            print("  none")


if __name__ == "__main__":
    main()
