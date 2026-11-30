"""Basic quant read of what is working. Deliberately simple.

Reads data/videos.csv (what each video is) and data/snapshots.csv (how it did),
writes reports/latest.md. The report is meant to be read by a person or an LLM
next to notes/journal.md, not obeyed blindly: with a few dozen videos, the
numbers are hints, and the report says how weak each hint is.

Run: python3 model/analyze.py [--suggest N]
"""
import sys, math, random
import numpy as np
import pandas as pd

CAT = ["format", "set", "region", "palette", "title_style", "cta", "hashtags", "slot", "weekday", "arm", "loop_variant", "on_screen_text", "loop_type", "audio_style", "resolution", "cadence",
       "spin", "view_mode", "caption", "caption_kind", "hud", "payoff_end", "ask_location"]
NUM = ["duration_s", "speed_dbl_per_s", "depth_doublings", "pitch_semitones", "saturation", "hue_shift"]
DERIVED = ["loops_in_14s", "title_len", "title_has_number", "title_has_time", "n_hashtags", "asks_comment", "asks_share",
           "post_hour", "weekend", "posts_same_day", "title_secs_claim", "title_billion_x", "audio_riser",
           "family_prior_posts", "hours_since_prev_post"]
MEASURED = ["hook_black_frac", "hook_saturation", "hook_brightness", "hook_motion", "hook_detail",
            "hold_black_frac_mean", "hold_worst_black_second", "hold_motion_mean", "hold_motion_cv", "hold_color_change",
            "loop_seam_diff", "loop_end_black_center", "look_saturation", "look_brightness", "look_colorfulness",
            "look_detail", "look_vivid", "hook_vivid", "audio_rms", "audio_centroid_hz", "audio_onsets_per_s", "audio_dynamics"]
PRIOR_N = 3      # shrinkage: a level needs ~3 videos before it is trusted over the global mean


def load():
    v = pd.read_csv("data/videos.csv", dtype=str).fillna("")
    s = pd.read_csv("data/snapshots.csv")
    s["snap_t"] = snap_time(s)
    s = s.sort_values("snap_t").groupby("youtube_id").tail(1)
    d = v.merge(s, on="youtube_id", how="left")
    d["views"] = d[["views_analytics_28d", "views_content_list"]].max(axis=1)
    d["pub"] = pd.to_datetime(d["publish_pt"], errors="coerce", format="mixed")
    d["age_d"] = (d["snap_t"] - d["pub"]).dt.total_seconds() / 86400
    # score: log views, with a mild age correction (most Shorts views land in the first 2 days)
    d["score"] = np.log10(d["views"].clip(lower=1)) - np.log10(d["age_d"].clip(lower=0.25, upper=2) / 2)
    for c in NUM:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    # metadata and posting-context features, derived from what is already logged
    d["title_len"] = d["title"].str.len()
    d["title_has_number"] = d["title"].str.contains(r"\d").astype(float)
    d["title_has_time"] = d["title"].str.contains(r"\d+ seconds", case=False).astype(float)
    d["n_hashtags"] = d["hashtags"].str.count("#")
    d["asks_comment"] = d["description"].str.contains("comment", case=False).astype(float)
    d["asks_share"] = d["description"].str.contains("send this", case=False).astype(float)
    d["post_hour"] = d["pub"].dt.hour + d["pub"].dt.minute / 60
    # post time is a knob being tuned (2026-11-30): the slot is the real publish time, not the old Z1/X/Z2 label
    d["slot_label"] = d["slot"]
    d["slot"] = d["pub"].dt.strftime("%H:%M").where(d["pub"].notna() & d["publish_pt"].str.len().gt(10), "")
    d["weekday"] = d["pub"].dt.day_name().fillna("")
    if "arm" not in d.columns:
        d["arm"] = ""
    d["weekend"] = (d["pub"].dt.dayofweek >= 5).astype(float)
    d["posts_same_day"] = d.groupby(d["pub"].dt.date)["id"].transform("count")
    d["loops_in_14s"] = 14 / d["duration_s"]
    # the N the title promises ("in 9 seconds"), and the "9.6 billion x" kind of size claim
    d["title_secs_claim"] = pd.to_numeric(d["title"].str.extract(r"(\d+(?:\.\d+)?) seconds", expand=False), errors="coerce")
    d["title_billion_x"] = d["title"].str.contains(r"(?:billion|trillion|million) x", case=False).astype(float)
    d["audio_riser"] = d["audio_style"].eq("riser").astype(float)
    # same picture again: how many earlier posts already showed this set/region/palette (fatigue or a proven picture?)
    fam = d["set"] + "/" + d["region"] + "/" + d["palette"]
    live = d["pub"].notna() & d["status"].isin(["public", "scheduled"]) & ~fam.str.contains("unknown")
    d["family_prior_posts"] = np.nan
    for f, g in d[live].sort_values("pub").groupby(fam[live]):
        d.loc[g.index, "family_prior_posts"] = range(len(g))
    # spacing: hours since the channel's previous post
    order = d[d["pub"].notna() & d["status"].isin(["public", "scheduled"])].sort_values("pub")
    d.loc[order.index, "hours_since_prev_post"] = order["pub"].diff().dt.total_seconds() / 3600
    # outcome-side: how many times the average viewer saw the loop (not a predictor, read with the report)
    d["loops_watched"] = pd.to_numeric(d["avg_view_s"], errors="coerce") / d["duration_s"]
    # measured-from-file features (features/extract.py), where the file was available
    import os
    if os.path.exists("data/features.csv"):
        d = d.merge(pd.read_csv("data/features.csv"), on="id", how="left")
        # "vivid" = bright AND saturated at once (Jayce's hypothesis: brighter, more saturated screens hold viewers)
        d["look_vivid"] = d["look_saturation"] * d["look_brightness"]
        d["hook_vivid"] = d["hook_saturation"] * d["hook_brightness"]
    d = d.merge(fixed_age(v), on="youtube_id", how="left")
    return d


def snap_time(s):
    """When each snapshot was taken (Pacific). Old rows only have a date; those were read about 10:00."""
    when = (s["snapshot_pt"] if "snapshot_pt" in s.columns else pd.Series([""] * len(s), index=s.index)).fillna("").astype(str)
    return pd.to_datetime(when.where(when.str.len() > 10, s["snapshot_date"].astype(str) + " 10:00"), format="mixed")


def fixed_age(v):
    """Views at exactly 24 h, 48 h and 7 d after publish, read off the daily snapshots by interpolating
    (on a log scale) between the two snapshots either side of that age. Comparing videos at the same
    age removes the head start older videos have. Empty until a video has snapshots on both sides."""
    s = pd.read_csv("data/snapshots.csv")
    s["t"] = snap_time(s)
    s["v"] = s[["views_analytics_28d", "views_content_list"]].max(axis=1)
    pub = dict(zip(v["youtube_id"], pd.to_datetime(v["publish_pt"], errors="coerce", format="mixed")))
    rows = []
    for yid, g in s.dropna(subset=["v"]).groupby("youtube_id"):
        p = pub.get(yid)
        if p is None or pd.isna(p):
            continue
        age = ((g["t"] - p).dt.total_seconds() / 3600).values
        lv = np.log10(g["v"].clip(lower=1).values)
        o = np.argsort(age); age, lv = age[o], lv[o]
        r = {"youtube_id": yid}
        for name, h in (("views_24h", 24), ("views_48h", 48), ("views_7d", 168)):
            r[name] = round(10 ** float(np.interp(h, age, lv))) if len(age) >= 2 and age[0] <= h <= age[-1] else np.nan
        rows.append(r)
    return pd.DataFrame(rows, columns=["youtube_id", "views_24h", "views_48h", "views_7d"])


def cat_table(z, col):
    g = z[z[col].ne("") & z[col].ne("unknown")]
    mu, sd = z["score"].mean(), max(z["score"].std(ddof=0), 0.15)
    out = []
    for lvl, grp in g.groupby(col):
        n = len(grp)
        shrunk = (grp["score"].sum() + PRIOR_N * mu) / (n + PRIOR_N)
        se = sd / math.sqrt(n + PRIOR_N)
        out.append(dict(level=lvl, n=n, median_views=int(grp["views"].median()), pct_viewed=round(grp["pct_viewed"].mean(), 1),
                        stayed=round(grp["stayed_pct"].mean(), 1), shrunk_score=round(shrunk, 3), se=round(se, 3),
                        vs_avg=f"{10 ** (shrunk - mu):.2f}x"))
    return sorted(out, key=lambda r: -r["shrunk_score"]), mu, sd


def main():
    d = load()
    z = d[(d["format"] == "zoom") & d["views"].notna() & (d["age_d"] > 0.5)].copy()
    L = [f"# Report ({d['snapshot_date'].dropna().max()})", "",
         f"Zoom videos with data: **{len(z)}**. Treat everything below as a hint, not a result, until a level has 5+ videos.", ""]
    L += ["## Leaderboard", "", "| video | views | % viewed | stayed | subs | age (d) |", "|---|---|---|---|---|---|"]
    for _, r in z.sort_values("views", ascending=False).iterrows():
        L.append(f"| {r['title']} | {int(r['views']):,} | {r['pct_viewed']} | {r['stayed_pct']} | {r['subs']} | {r['age_d']:.1f} |")
    L += ["", "## By feature (shrunk toward the average; `vs_avg` is the multiplier on views)", ""]
    tables = {}
    for col in CAT:
        t, mu, sd = cat_table(z, col)
        tables[col] = (t, mu, sd)
        if len(t) < 2:
            continue
        L += [f"### {col}", "", "| level | n | median views | % viewed | stayed | vs avg |", "|---|---|---|---|---|---|"]
        L += [f"| {r['level']} | {r['n']} | {r['median_views']:,} | {r['pct_viewed']} | {r['stayed']} | {r['vs_avg']} |" for r in t] + [""]
    L += ["## Numeric knobs (Spearman rank correlation with score)", "", "| knob | n | rho | read |", "|---|---|---|---|"]
    waiting = []
    for c in NUM + DERIVED + [m for m in MEASURED if m in z.columns] + ["pct_viewed", "stayed_pct"]:
        x = z[[c, "score"]].dropna()
        if len(x) >= 4 and x[c].nunique() > 1:
            rho = x[c].rank().corr(x["score"].rank())
            strength = "weak" if abs(rho) < 0.4 else ("moderate" if abs(rho) < 0.7 else "strong")
            L.append(f"| {c} | {len(x)} | {rho:+.2f} | {strength}{', small n' if len(x) < 10 else ''} |")
        else:
            waiting.append(c)
    if waiting:
        L += ["", "No data yet for: " + ", ".join(waiting) + "."]
    # which signal does each feature move? (the three YouTube names, not just views)
    L += ["", "## Feature vs signal (rank correlation; only shown at n >= 6)", "", "| feature | vs stayed | vs % viewed | n |", "|---|---|---|---|"]
    for c in NUM + DERIVED + [m for m in MEASURED if m in z.columns]:
        x = z[[c, "stayed_pct", "pct_viewed"]].dropna()
        if len(x) >= 6 and x[c].nunique() > 1:
            L.append(f"| {c} | {x[c].rank().corr(x['stayed_pct'].rank()):+.2f} | {x[c].rank().corr(x['pct_viewed'].rank()):+.2f} | {len(x)} |")
    # honest check: does a tiny ridge model beat "predict the average"?
    X = z[["duration_s"]].copy()
    X["rainbow"] = (z["palette"] == "rainbow").astype(float)
    X["time_in_title"] = z["title_style"].isin(["time_promise", "number_time"]).astype(float)
    ok = X.notna().all(axis=1)
    X, y = X[ok].values, z.loc[ok, "score"].values
    if len(y) >= 6:
        Xs = (X - X.mean(0)) / np.where(X.std(0) == 0, 1, X.std(0))
        err_m, err_b = [], []
        for i in range(len(y)):
            tr = np.arange(len(y)) != i
            A = Xs[tr]
            w = np.linalg.solve(A.T @ A + 2.0 * np.eye(A.shape[1]), A.T @ (y[tr] - y[tr].mean()))
            err_m.append(y[i] - (y[tr].mean() + Xs[i] @ w))
            err_b.append(y[i] - y[tr].mean())
        rm, rb = np.sqrt(np.mean(np.square(err_m))), np.sqrt(np.mean(np.square(err_b)))
        verdict = "beats" if rm < rb * 0.8 else "does NOT clearly beat"
        L += ["", "## Sanity check", "",
              f"Leave-one-out error of a 3-feature ridge model (duration, rainbow, time in title): **{rm:.2f}** log10 views "
              f"vs **{rb:.2f}** for just predicting the average. The model {verdict} the average, so "
              + ("its feature weights are worth reading." if rm < rb * 0.8 else "do not trust model-picked settings yet; keep exploring.")]
    if "--suggest" in sys.argv:
        n = int(sys.argv[sys.argv.index("--suggest") + 1])
        random.seed()
        L += ["", f"## Suggested next {n} (Thompson sampling: mostly exploit, some explore)", ""]
        for i in range(n):
            pick = {}
            for col in ["set", "region", "palette", "title_style", "cta"]:
                t, mu, sd = tables[col]
                draws = [(random.gauss(r["shrunk_score"], r["se"]), r["level"]) for r in t]
                draws.append((random.gauss(mu, sd / math.sqrt(PRIOR_N)), "NEW (untested level)"))
                pick[col] = max(draws)[1]
            L.append(f"{i + 1}. " + ", ".join(f"{k}={v}" for k, v in pick.items()))
    open("reports/latest.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
