"""The duplicate gate. Run before anything is uploaded or scheduled, and in every audit.

  python3 tools/dupe_check.py            # checks data/studio_content.csv (posted + queue)
  python3 tools/dupe_check.py --strict   # exit 1 on any flag (use this before uploading)

Why this exists: insights/STALL.md. Short version: from Dec 2 2026 every post of the winning template
landed near 1K views once there were 5 or more of them in the previous 72 hours, and exact
re-posts of the two biggest hits got 793 and 1,017 views against 53K and 33K.

Rules (numbers come from insights/STALL.md; change them there first, with evidence, then here):
  D1  no title posted twice (posted or queued)
  D2  no picture key posted twice. The key is the zoom target: (region, target_key) from
      data/videos.csv when both rows have one, else the magnification in the title.
      A new colour, length or sound on an old target is still the old picture.
  D3  template density: a formula post may have at most MAX_72H formula posts in the 72 h before it
  D4  at most MAX_PER_DAY posts a day in total
  D5  no more than one sim (ball / brick / ring) in any 7 days until one clears 5K
"""
import sys, csv, re, datetime as dt, collections

MAX_72H = 3        # every formula post with <= 4 before it cleared 6K; none with >= 5 cleared 13K. 3 leaves a margin.
MAX_PER_DAY = 3
FMT = "%Y-%m-%d %H:%M"


def key_of(title):
    t = re.sub(r"#\w+", "", title).strip().lower()
    m = re.search(r"([\d.]+) (billion|million) x", t)
    if m:
        fam = "julia" if "julia" in t else "elephant" if "elephant" in t else "spiral" if "double spiral" in t else "mandelbrot"
        return f"{fam} {m.group(1)} {m.group(2)}"
    return t


def family(title):
    t = title.lower()
    if re.search(r"ball|brick|ring|chess|piano", t):
        return "sim"
    if re.search(r"mandelbrot zoom(:| in \d|,)", t) and re.search(r"in \d+ seconds", t):
        return "formula"
    return "other_zoom" if "zoom" in t else "experiment"


def load():
    pulled = set()
    try:
        pulled = {r["youtube_id"] for r in csv.DictReader(open("data/pulled_from_queue.csv"))}
    except FileNotFoundError:
        pass
    meta = {r["youtube_id"]: r for r in csv.DictReader(open("data/videos.csv")) if r["youtube_id"]}
    rows = []
    for r in csv.DictReader(open("data/studio_content.csv")):
        when = r["published_pt"] or r["scheduled_pt"]
        if not when or (r["privacy"] != "PUBLIC" and not r["scheduled_pt"]):
            continue
        if r["privacy"] != "PUBLIC" and r["youtube_id"] in pulled:
            continue
        m = meta.get(r["youtube_id"], {})
        tk = (m.get("region", ""), m.get("target_key", "")) if m.get("target_key") else None
        rows.append(dict(id=r["youtube_id"], t=dt.datetime.strptime(when, FMT), title=r["title"],
                         queued=r["privacy"] != "PUBLIC", key=key_of(r["title"]), tk=tk, fam=family(r["title"]),
                         views=int(r["views"] or 0)))
    return sorted(rows, key=lambda r: r["t"])


def check(rows):
    flags = []
    seen_title, seen_key, seen_tk = {}, {}, {}
    for r in rows:
        tl = re.sub(r"\s+", " ", r["title"].lower()).strip()
        for name, store, k in (("D1 title", seen_title, tl), ("D2 picture", seen_key, r["key"]), ("D2 target", seen_tk, r["tk"])):
            if k is None:
                continue
            if k in store and r["queued"]:
                p = store[k]
                flags.append(f"{name}: {r['id']} '{r['title'][:44]}' ({r['t']:%b %d}) repeats {p['id']} ({p['t']:%b %d}, "
                             f"{'queued' if p['queued'] else format(p['views'], ',') + ' views'})")
            store.setdefault(k, r)
        if r["queued"] and r["fam"] == "formula":
            n = sum(1 for o in rows if o["fam"] == "formula" and dt.timedelta(0) < r["t"] - o["t"] <= dt.timedelta(hours=72))
            if n > MAX_72H:
                flags.append(f"D3 density: {r['id']} '{r['title'][:44]}' ({r['t']:%b %d %H:%M}) has {n} formula posts in the 72 h before it (max {MAX_72H})")
        if r["queued"] and r["fam"] == "sim":
            n = sum(1 for o in rows if o["fam"] == "sim" and dt.timedelta(0) < r["t"] - o["t"] <= dt.timedelta(days=7))
            best = max([o["views"] for o in rows if o["fam"] == "sim" and not o["queued"]] or [0])
            if n >= 1 and best < 5000:
                flags.append(f"D5 sims: {r['id']} '{r['title'][:44]}' ({r['t']:%b %d}) is within 7 days of another sim and no sim has cleared 5K (best {best:,})")
    per_day = collections.Counter(r["t"].date() for r in rows if r["queued"])
    for d, n in sorted(per_day.items()):
        if n > MAX_PER_DAY:
            flags.append(f"D4 volume: {n} posts queued on {d:%b %d} (max {MAX_PER_DAY})")
    # dedupe D2 picture/target double reports
    out, got = [], set()
    for f in flags:
        k = re.sub(r"^D2 (picture|target)", "D2", f)
        if k not in got:
            got.add(k)
            out.append(k)
    return out


def main():
    rows = load()
    flags = check(rows)
    q = [r for r in rows if r["queued"]]
    print(f"{len(rows) - len(q)} posted, {len(q)} queued, {len(flags)} flag(s)")
    for f in flags:
        print("  " + f)
    if flags and "--strict" in sys.argv:
        sys.exit(1)


if __name__ == "__main__":
    main()
