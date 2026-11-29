"""Read of the external bucket: other channels' fractal Shorts, kept apart from our own data.

Reads data/external/videos.csv (public stats, one row per video), frames.csv (measured
from 8 sampled frames of a hand-picked sample) and inspection.csv (what is on screen,
coded by eye). Writes reports/external.md. Nothing here feeds model/analyze.py or the
README charts: another channel's views are not comparable to ours, so this is a source
of hypotheses to test, not training data.

Run: python3 model/external.py
"""
import numpy as np
import pandas as pd

E = "data/external/"



def md(d):
    try:
        return d.to_markdown()
    except ImportError:                      # tabulate not installed
        d = d.reset_index()
        head = "| " + " | ".join(map(str, d.columns)) + " |\n|" + "---|" * len(d.columns)
        return head + "\n" + "\n".join("| " + " | ".join(map(str, r)) + " |" for r in d.itertuples(index=False))


def summ(g):
    return pd.Series({"n": len(g), "median_views": int(g.views.median()),
                      "p90_views": int(g.views.quantile(.9)), "max_views": int(g.views.max())})


def main():
    v = pd.read_csv(E + "videos.csv")
    f = pd.read_csv(E + "frames.csv")
    ins = pd.read_csv(E + "inspection.csv").fillna("")
    v["pub"] = pd.to_datetime(v.publish_pt)
    v["month"] = v["pub"].dt.to_period("M").astype(str)
    out = ["# External bucket: what other fractal channels' numbers say", "",
           f"Built by `model/external.py` from `data/external/`. {len(v)} Shorts from {v.channel.nunique()} channel(s), "
           f"public stats as of {v.snapshot_date.max()}. Views are lifetime views at that date.", "",
           "Read `notes/external_findings.md` for what this means and what to test. This file is only the numbers.", ""]

    # our own videos, for scale
    try:
        s = pd.read_csv("data/snapshots.csv").sort_values("snapshot_date").groupby("youtube_id").tail(1)
        ours = s[["views_analytics_28d", "views_content_list"]].max(axis=1)
        ours = ours[ours >= 500]
        out += ["## Scale check against our own videos", "",
                f"Ours (latest snapshot, {len(ours)} videos with 500+ views): median {int(ours.median()):,}, max {int(ours.max()):,}.",
                f"Theirs, all {len(v)}: median {int(v.views.median()):,}, max {int(v.views.max()):,}.",
                f"Theirs, last 60 posted: median {int(v.sort_values('pub').tail(60).views.median()):,}.", ""]
    except FileNotFoundError:
        pass

    out += ["## Two eras", "", md(v.groupby("era").apply(summ, include_groups=False)), "",
            "## By month (posting rate against views per video)", "",
            md(v.groupby("month").agg(posted=("views", "size"), median_views=("views", "median"),
                                      max_views=("views", "max"), median_len_s=("duration_s", "median")).astype(int)), ""]

    vol = v[v.era == "volume_era"].copy()
    vol["len_bucket"] = pd.cut(vol.duration_s, [0, 13, 17, 21, 26, 35, 999], labels=["<=13", "14-17", "18-21", "22-26", "27-35", "36+"])
    out += ["## Inside the volume era only (Dec 2025 on), so era does not drive the comparison", "",
            "### Length", "", md(vol.groupby("len_bucket", observed=True).apply(summ, include_groups=False)), "",
            "### Frame shape", "", md(vol.groupby("aspect").apply(summ, include_groups=False)), "",
            "### Title features (rank correlation with views, and median views with and without)", ""]
    rows = []
    lv = np.log10(vol.views)
    for c in [c for c in vol if c.startswith("t_")] + ["has_shorts_tag"]:
        a, b = vol[vol[c] == 1].views, vol[vol[c] == 0].views
        if len(a) >= 8 and len(b) >= 8:
            rows.append((c, round(vol[c].rank().corr(lv.rank()), 2), len(a), int(a.median()), int(b.median())))
    for c in ["title_words", "n_hashtags", "n_emoji", "duration_s", "desc_len", "n_keywords", "posts_same_day"]:
        rows.append((c, round(vol[c].rank().corr(lv.rank()), 2), "", "", ""))
    out += [md(pd.DataFrame(rows, columns=["feature", "spearman", "n_with", "median_with", "median_without"])
               .sort_values("spearman", ascending=False).set_index("feature")), "",
            f"With {len(vol)} videos a rank correlation needs to be about 0.1 in size to be distinguishable from zero, "
            "and many features move together with posting date.", ""]

    # remakes of their own hits
    pairs = [("cxMHFmNNm2A", "hOw6ZaR4k4A", "same series: never touch strange fractal structures"),
             ("cxMHFmNNm2A", "DbYq0", "pt. 2"), ("yJR6Afw9u0c", None, "song meme remake"),
             ("DHoai6UQj3o", None, "eye/FPS challenge remake"), ("D0dvDPhjPEA", "-M-RkNA6AGI", "universe-scale zoom remake"),
             ("cxMHFmNNm2A", "9NGkzTVUH-k", "same cube fly-in, no game HUD, black background")]
    by = v.set_index("youtube_id")
    find = {"pt. 2": v[v.title.str.contains("3D fractal 💀 pt. 2", regex=False)].youtube_id,
            "song meme remake": v[v.title.str.contains("2022 Went CRAZY", regex=False)].youtube_id,
            "eye/FPS challenge remake": v[v.title.str.contains("Your Eye can't handle", regex=False)].youtube_id}
    rr = []
    for hit, rem, label in pairs:
        if label in find:
            if not len(find[label]):
                continue
            rem = find[label].iloc[0]
        if rem not in by.index or hit not in by.index:
            continue
        rr.append((label, by.title[hit][:48], int(by.views[hit]), by.publish_pt[rem][:10], int(by.views[rem]),
                   f"{100 * by.views[rem] / by.views[hit]:.2f}%"))
    out += ["## Their own remakes of their hits", "",
            md(pd.DataFrame(rr, columns=["remake", "original", "original_views", "remake_date", "remake_views", "remake_as_pct"]).set_index("remake")), ""]

    num = ["views", "duration_s", "open_black", "open_bright", "open_sat", "hook_black", "hook_bright", "hook_sat",
           "hook_motion", "look_sat", "look_bright", "black_mean", "loop_seam_diff"]
    out += ["## Measured from frames (sample of 40: top 16 by views, 10 mid, 10 lowest older than a month, 5 from Jayce's history)", "",
            "Medians per group. Eight frames per video (0 s, 0.5 s, 1 s, then 15/35/60/85% and the last frame) at 96 px. "
            "`open_*` is the first frame, `hook_*` the first second, `look_*` all eight. Same definitions of saturation, "
            "brightness and black fraction as `features/extract.py`, but far fewer frames, so compare groups here, not against `data/features.csv`.", "",
            md(f.groupby("group")[num].median().round(3).T), "",
            "## What is on screen (coded by eye from the same 40)", ""]
    for c in ["view_mode", "caption", "opens_on", "dim", "payoff_end"]:
        out += [f"### {c}", "", md(ins.groupby("group")[c].value_counts().unstack(fill_value=0).T), ""]
    open("reports/external.md", "w").write("\n".join(out))
    print("wrote reports/external.md")


if __name__ == "__main__":
    main()
