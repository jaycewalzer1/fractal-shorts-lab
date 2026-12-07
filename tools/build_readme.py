"""Write README.md: what is getting views and what is not, from videos/*/meta.json.

  python3 tools/build_library.py && python3 tools/build_readme.py

No model and no charts. Videos are sorted into plain-language types, each type gets a verdict from its
median views, and the page lists the best, the worst, the last ten posts and the next week of the queue.
Only videos at least 24 hours old count toward a verdict.
"""
import json, os, re, statistics as st, datetime as dt, zoneinfo

ET = zoneinfo.ZoneInfo("America/New_York")
WORKING, DEAD = 10000, 3000

TYPES = [  # (name, what it is) in the order they are tested
    ("Sim", "Ball, brick and ring simulations"),
    ("Copy", "A second or third video on a picture already posted"),
    ("Recipe, spaced", "Plain Mandelbrot zoom, 8-10 s, at most 4 like it in the 72 h before"),
    ("Recipe, crowded", "The same video with 5 or more like it in the 72 h before"),
    ("Recipe, wrong length", "Plain Mandelbrot zoom at 4-7 s or 11 s and over"),
    ("Other fractal, same recipe", "Newton and cubic zooms built like the recipe"),
    ("Zoom with a twist", "Long zooms, named regions, loop games, guess-the-ending"),
    ("Other formats", "Counters, pause games, 3D, stories, sound pieces"),
]


def kind(m):
    c, t, d = m["context"], m["youtube"]["title"].lower(), m["youtube"]["duration_s"]
    if c["family"] == "sim":
        return "Sim"
    if (c["use_of_picture"] or 1) > 1:
        return "Copy"
    if c["family"] == "formula":
        if 8 <= d <= 10:
            return "Recipe, spaced" if (c["formula_posts_prior_72h"] or 0) <= 4 else "Recipe, crowded"
        return "Recipe, wrong length"
    if re.search(r"newton fractal zoom|cubic mandelbrot", t):
        return "Other fractal, same recipe"
    return "Zoom with a twist" if c["family"] == "other_zoom" else "Other formats"


def verdict(v):
    if len(v) < 3:
        return "Too few to call"
    m = st.median(v)
    return "**Working**" if m >= WORKING else "**Not working**" if m < DEAD else "Mixed"


def k(n):
    return f"{n / 1000:.1f}K" if n >= 1000 else str(n)


def main():
    lib = [json.load(open(f"videos/{d}/meta.json")) for d in sorted(os.listdir("videos")) if os.path.exists(f"videos/{d}/meta.json")]
    pub = [m for m in lib if m["status"] == "public"]
    for m in pub:
        m["t"] = dt.datetime.strptime(m["youtube"]["when_et"], "%Y-%m-%d %H:%M").replace(tzinfo=ET)
        m["kind"] = kind(m)
    pub.sort(key=lambda m: m["t"])
    asof = dt.datetime.strptime(max(m["results"]["as_of_pt"] for m in pub), "%Y-%m-%d %H:%M").replace(tzinfo=zoneinfo.ZoneInfo("America/Los_Angeles")).astimezone(ET)
    old = [m for m in pub if (asof - m["t"]).total_seconds() >= 86400]
    strip_tags = lambda s: re.sub(r"#\w+", "", s).strip()
    link = lambda m: f"[{strip_tags(m['youtube']['title'])[:48]}]({m['youtube']['url']})"
    views = lambda m: m["results"]["views"]
    stay = lambda m: "" if m["results"]["stayed_to_watch_pct"] is None else f"{m['results']['stayed_to_watch_pct']:.0f}%"
    mark = lambda m: "🟢" if views(m) >= WORKING else "🔴" if views(m) < DEAD else "🟡"
    total = sum(views(m) for m in pub)
    last10, prev10 = old[-10:], old[-20:-10]
    L = ["# fractal-shorts-lab", "",
         "Runs the YouTube Shorts channel [JJ (@jjwalzer)](https://www.youtube.com/@jjwalzer): fractal zooms, posted and measured as an experiment. **Views are the metric.**", "",
         f"*Numbers as of {asof:%b %-d, %Y, %-I:%M %p} ET. This page is written by `tools/build_readme.py`; do not edit it by hand.*", "",
         "## Right now", "",
         f"- **{k(total)} views** across {len(pub)} public Shorts. {sum(1 for m in lib if m['status'] == 'scheduled')} more in the queue.",
         f"- **Last 10 posts: median {k(int(st.median([views(m) for m in last10])))}.** The 10 before them: median {k(int(st.median([views(m) for m in prev10])))}.",
         f"- {sum(views(m) >= WORKING for m in last10)} of the last 10 cleared 10K. {sum(views(m) >= WORKING for m in prev10)} of the 10 before did.",
         "- Why, and what is being done about it: [insights/STALL.md](insights/STALL.md). The plan: [OPTIMAL.md](OPTIMAL.md).", "",
         "## What is working and what is not", "",
         f"🟢 10K or more · 🟡 in between · 🔴 under 3K. Verdict is from the median; a type needs 3 videos to get one.", "",
         "| | Type | What it is | Videos | Median | Best | Verdict |", "|---|---|---|---|---|---|---|"]
    rows = []
    for name, what in TYPES:
        v = [views(m) for m in old if m["kind"] == name]
        if v:
            med = st.median(v)
            rows.append((med, f"| {'🟢' if med >= WORKING else '🔴' if med < DEAD else '🟡'} | **{name}** | {what} | {len(v)} | {k(int(med))} | {k(max(v))} | {verdict(v)} |"))
    L += [r for _, r in sorted(rows, reverse=True)]
    L += ["", "The short version: one plain 8-10 second zoom on a new target, not more than one a day. Everything else has lost so far, and so has the same video posted too often or twice.", "",
          "## Best 10", "", "| | Video | Posted | Length | Views | Stayed | Type |", "|---|---|---|---|---|---|---|"]
    for m in sorted(pub, key=views, reverse=True)[:10]:
        L.append(f"| {mark(m)} | {link(m)} | {m['t']:%b %-d} | {m['youtube']['duration_s']:.0f} s | {views(m):,} | {stay(m)} | {m['kind']} |")
    L += ["", "## Worst 10 (at least a day old)", "", "| | Video | Posted | Length | Views | Stayed | Type |", "|---|---|---|---|---|---|---|"]
    for m in sorted(old, key=views)[:10]:
        L.append(f"| {mark(m)} | {link(m)} | {m['t']:%b %-d} | {m['youtube']['duration_s']:.0f} s | {views(m):,} | {stay(m)} | {m['kind']} |")
    L += ["", "## Last 10 posts", "", "| | Video | Posted (ET) | Views | Type |", "|---|---|---|---|---|"]
    for m in reversed(pub[-10:]):
        fresh = " (under a day old)" if m not in old else ""
        L.append(f"| {mark(m) if m in old else '⏳'} | {link(m)} | {m['t']:%b %-d %-I:%M %p} | {views(m):,}{fresh} | {m['kind']} |")
    q = sorted([m for m in lib if m["status"] == "scheduled"], key=lambda m: m["youtube"]["when_et"])
    L += ["", "## Going out next", "", "| When (ET) | Video | Length |", "|---|---|---|"]
    for m in q[:8]:
        t = dt.datetime.strptime(m["youtube"]["when_et"], "%Y-%m-%d %H:%M")
        L.append(f"| {t:%a %b %-d, %-I:%M %p} | {strip_tags(m['youtube']['title'])[:60]} | {m['youtube']['duration_s']:.0f} s |")
    L += ["", f"{len(q)} queued in all: [videos/INDEX.md](videos/INDEX.md).", "",
          "## Where things are", "",
          "| | |", "|---|---|",
          "| [RECOVERY_100K.md](RECOVERY_100K.md) | 100K+/day recovery & 3D-relief pipeline, safe Studio/API automation, curated Dec 9-30 schedule |",
          "| [OPTIMAL.md](OPTIMAL.md) | The best-supported video, how to vary it, when to post, the rules |",
          "| [insights/INSIGHTS.md](insights/INSIGHTS.md) | Every current belief with its evidence, the tests running, what was retired |",
          "| [insights/STALL.md](insights/STALL.md) | Why views fell 85% on Dec 2, 2026 |",
          "| [videos/](videos/INDEX.md) | Every Short, one folder each. [t08](videos/t08/decomposition.md) is taken apart in full |",
          "| [workflows/](workflows/README.md) | How an agent does each YouTube operation in Chrome |",
          "| [engines/](engines/README.md) | Other fractal generators, one command to clone |",
          "| [AUDIT.md](AUDIT.md) | The weekly audit, and how to run it on your own computer |",
          "| [CLAUDE.md](CLAUDE.md) | Map of the repo |", ""]
    open("README.md", "w").write("\n".join(L))
    print("README.md written:", len(pub), "public,", len(old), "counted")


if __name__ == "__main__":
    main()
