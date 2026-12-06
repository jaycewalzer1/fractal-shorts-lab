"""Regenerates every chart in charts/ and rewrites README.md from the current data.

Target metric: views (modeled as log10 views, because views are heavy-tailed: one hit
would otherwise decide every fit). Run after any update to data/:  python3 model/charts.py
"""
import sys, os, math, datetime
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from sklearn.linear_model import LinearRegression, RidgeCV
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import LeaveOneOut, cross_val_predict

sys.path.insert(0, os.path.dirname(__file__))
import analyze

BLUE, ORANGE, INK, INK2, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "text.color": INK, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
                     "axes.axisbelow": True, "figure.facecolor": "white", "savefig.facecolor": "white"})
NICE = {"duration_s": "Length (seconds)", "loops_in_14s": "Loops that fit in 14 s", "title_len": "Title length (characters)",
        "title_has_number": "Number in title (0/1)", "title_has_time": "Seconds named in title (0/1)", "n_hashtags": "Hashtags",
        "asks_comment": "Asks for a comment (0/1)", "asks_share": "Asks for a share (0/1)", "post_hour": "Post hour (PT)",
        "weekend": "Weekend post (0/1)", "posts_same_day": "Posts that day", "speed_dbl_per_s": "Zoom speed (doublings/s)",
        "depth_doublings": "Zoom depth (doublings)", "pitch_semitones": "Pitch shift (semitones)", "saturation": "Saturation setting",
        "hue_shift": "Hue shift", "hook_black_frac": "Black share, first second", "hook_saturation": "Saturation, first second",
        "hook_brightness": "Brightness, first second", "hook_motion": "Motion, first second", "hook_detail": "Detail, first second",
        "hold_black_frac_mean": "Black share, whole video", "hold_worst_black_second": "Worst black second",
        "hold_motion_mean": "Motion, whole video", "hold_motion_cv": "Pacing unevenness", "hold_color_change": "Color change rate",
        "loop_seam_diff": "Loop seam mismatch", "loop_end_black_center": "Mini-set in end frame", "look_saturation": "Saturation (measured)",
        "look_brightness": "Brightness (measured)", "look_colorfulness": "Colorfulness", "look_detail": "Detail",
        "audio_rms": "Loudness", "audio_centroid_hz": "Audio brightness (Hz)", "audio_onsets_per_s": "Beats per second",
        "audio_dynamics": "Audio punch", "age_d": "Days live",
        "title_secs_claim": "Seconds promised in title", "title_billion_x": "Size claim in title (0/1)", "audio_riser": "Riser sound (0/1)",
        "family_prior_posts": "Earlier posts of the same picture", "hours_since_prev_post": "Hours since previous post"}
fmt_views = FuncFormatter(lambda v, _: f"{10 ** v:,.0f}" if v < 3 else (f"{10 ** v / 1e3:.0f}K" if v < 6 else f"{10 ** v / 1e6:.1f}M"))


def data():
    d = analyze.load()
    z = d[(d["format"] == "zoom") & d["views"].notna() & (d["age_d"] > 0.5)].copy()
    # once enough videos have a same-age number, model that instead of "views whenever we last looked"
    global TARGET
    TARGET = "views at 48 hours" if z["views_48h"].notna().sum() >= 12 else "age-adjusted views"
    # until 12 videos have a 48 h number, use analyze's score: log views, scaled up for videos younger than 2 days
    z["y"] = np.log10(z["views_48h"].clip(lower=1)) if TARGET == "views at 48 hours" else z["score"]
    if TARGET == "views at 48 hours":
        z = z[z["views_48h"].notna()].copy()
    return d, z


TARGET = "age-adjusted views"
RETENTION = [("look_brightness", "Brightness, whole video"), ("look_saturation", "Saturation, whole video"),
             ("look_vivid", "Bright x saturated, whole video"), ("hook_brightness", "Brightness, first second"),
             ("hook_saturation", "Saturation, first second"), ("hook_vivid", "Bright x saturated, first second")]


def chart_retention(z):
    """Does a brighter, more saturated screen hold people? Each look feature against the two retention
    numbers: % of the video watched on average, and % who stayed instead of swiping away."""
    outs = [("pct_viewed", "Average % viewed"), ("stayed_pct", "Stayed to watch %")]
    have = z.dropna(subset=["look_brightness"]) if "look_brightness" in z.columns else z.iloc[0:0]
    rows = []
    fig, axes = plt.subplots(len(outs), len(RETENTION), figsize=(16, 6.2), squeeze=False)
    for i, (oc, on) in enumerate(outs):
        for j, (fc, fn) in enumerate(RETENTION):
            ax = axes[i][j]
            x = have[[fc, oc]].apply(pd.to_numeric, errors="coerce").dropna() if fc in have.columns else pd.DataFrame(columns=[fc, oc])
            ax.scatter(x[fc], x[oc], s=36, color=BLUE, edgecolor="white", linewidth=1.3, zorder=3)
            lab = f"n = {len(x)}"
            if len(x) >= 5 and x[fc].nunique() > 1:
                m = LinearRegression().fit(x[[fc]], x[oc]); r = np.corrcoef(x[fc], x[oc])[0, 1]
                xs = np.linspace(x[fc].min(), x[fc].max(), 20)
                ax.plot(xs, m.predict(pd.DataFrame({fc: xs})), color=INK, linewidth=2)
                lab = f"r² = {r * r:.2f}, n = {len(x)}"
                rows.append(dict(feature=fn, outcome=on, r=r, r2=r * r, n=len(x)))
            elif len(x) < 5:
                ax.text(0.5, 0.5, "waiting for data", transform=ax.transAxes, ha="center", va="center", color=INK2, fontsize=9)
            if i == 0:
                ax.set_title(fn, loc="left", fontsize=9.5, fontweight="bold")
            ax.set_xlabel(lab, fontsize=8.5, color=INK2)
            if j == 0:
                ax.set_ylabel(on)
    fig.suptitle("Brightness and saturation against retention", x=0.01, ha="left", fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.96)); fig.savefig("charts/retention_look.png", dpi=140); plt.close(fig)
    return rows


def numeric_cols(z):
    cols = [c for c in analyze.NUM + analyze.DERIVED + analyze.MEASURED if c in z.columns]
    return [c for c in cols if z[c].notna().sum() >= 5 and z[c].nunique() > 1]


def chart_leaderboard(z):
    s = z.sort_values("views")
    fig, ax = plt.subplots(figsize=(8, 0.42 * len(s) + 1.2))
    ax.barh(s["title"].str.slice(0, 46), s["views"], color=BLUE, height=0.62)
    for y, v in enumerate(s["views"]):
        ax.text(v, y, f"  {int(v):,}", va="center", fontsize=9)
    ax.set_xlabel("Views"); ax.grid(axis="y", visible=False); ax.set_xlim(0, s["views"].max() * 1.18)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v / 1e3:.0f}K"))
    ax.set_title("Views per video", loc="left", fontweight="bold")
    fig.tight_layout(); fig.savefig("charts/views_leaderboard.png", dpi=140); plt.close(fig)


def chart_regressions(z):
    rows = []
    for c in numeric_cols(z):
        x = z[[c, "y"]].dropna()
        m = LinearRegression().fit(x[[c]], x["y"])
        r = np.corrcoef(x[c], x["y"])[0, 1]
        rows.append((abs(r), c, x, m, r))
    rows.sort(reverse=True, key=lambda t: t[0])
    n = len(rows); cols = 3; R = math.ceil(n / cols)
    fig, axes = plt.subplots(R, cols, figsize=(11, 3.1 * R), squeeze=False)
    out = []
    for ax, (_, c, x, m, r) in zip(axes.ravel(), rows):
        ax.scatter(x[c], x["y"], s=42, color=BLUE, edgecolor="white", linewidth=1.5, zorder=3)
        xs = np.linspace(x[c].min(), x[c].max(), 20)
        ax.plot(xs, m.predict(pd.DataFrame({c: xs})), color=INK, linewidth=2)
        ax.yaxis.set_major_formatter(fmt_views)
        ax.set_title(NICE.get(c, c), loc="left", fontsize=10, fontweight="bold")
        span = x[c].max() - x[c].min()
        mult = 10 ** (m.coef_[0] * span)
        ax.set_title(f"r² = {r * r:.2f}, n = {len(x)}", loc="right", fontsize=8.5, color=INK2)
        out.append(dict(feature=NICE.get(c, c), key=c, r2=r * r, r=r, n=len(x), low_to_high=mult))
    for ax in axes.ravel()[n:]:
        ax.axis("off")
    for ax in axes[:, 0]:
        ax.set_ylabel("Views (log scale)")
    fig.suptitle("Each feature against views, with a straight-line fit", x=0.01, ha="left", fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.97)); fig.savefig("charts/regressions.png", dpi=140); plt.close(fig)
    return out


def chart_categories(z):
    cats = [c for c in analyze.CAT if c in z.columns]
    blocks = []
    for c in cats:
        g = z[z[c].ne("") & z[c].ne("unknown")].groupby(c)["y"].agg(["mean", "count"])
        if len(g) >= 2:
            blocks.append((c, g.sort_values("mean")))
    if not blocks:
        return
    h = sum(len(g) for _, g in blocks) * 0.3 + len(blocks) * 0.75 + 0.6
    fig, axes = plt.subplots(len(blocks), 1, figsize=(8, h), sharex=True,
                             gridspec_kw={"height_ratios": [len(g) + 1.2 for _, g in blocks]})
    mu = z["y"].mean()
    for ax, (c, g) in zip(np.atleast_1d(axes), blocks):
        ax.axvline(mu, color=INK2, linewidth=1, linestyle=(0, (3, 3)))
        ax.scatter(g["mean"], range(len(g)), s=30 + 22 * g["count"], color=BLUE, edgecolor="white", linewidth=1.5, zorder=3)
        ax.set_yticks(range(len(g))); ax.set_yticklabels([f"{str(k)[:34]}  (n={n})" for k, n in zip(g.index, g["count"])], fontsize=8.5)
        ax.set_title(c.replace("_", " "), loc="left", fontsize=10, fontweight="bold"); ax.set_ylim(-0.7, len(g) - 0.3)
        ax.grid(axis="y", visible=False)
    np.atleast_1d(axes)[-1].xaxis.set_major_formatter(fmt_views); np.atleast_1d(axes)[-1].set_xlabel("Average views (log scale)\nDashed line = channel average. Bigger dot = more videos.")
    fig.tight_layout(); fig.savefig("charts/categories.png", dpi=140); plt.close(fig)


def model_matrix(z):
    cols = [c for c in numeric_cols(z) if z[c].notna().mean() >= 0.7 and c != "loops_in_14s"] + ["age_d"]
    X = z[cols].copy()
    X = X.fillna(X.median())
    return X, cols


def chart_models(z):
    X, cols = model_matrix(z)
    y = z["y"].values
    loo = LeaveOneOut()
    best1 = max((c for c in cols if c != "age_d"), key=lambda c: abs(np.corrcoef(X[c], y)[0, 1]))
    models = {
        "Guess the average": None,
        f"Line: {NICE.get(best1, best1)}": (LinearRegression(), [best1]),
        "Ridge (all features)": (make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-1, 3, 20))), cols),
        "Random forest": (RandomForestRegressor(n_estimators=300, min_samples_leaf=2, random_state=0), cols),
        "Gradient boosting": (GradientBoostingRegressor(n_estimators=60, max_depth=2, learning_rate=0.08, random_state=0), cols),
    }
    res, preds = {}, {}
    for name, spec in models.items():
        if spec is None:
            p = np.array([np.delete(y, i).mean() for i in range(len(y))])
        else:
            p = cross_val_predict(spec[0], X[spec[1]], y, cv=loo)
        res[name] = float(np.sqrt(np.mean((y - p) ** 2))); preds[name] = p
    names = list(res); miss = [10 ** res[k] for k in names]
    fig, ax = plt.subplots(figsize=(8, 2.9))
    ax.barh(names[::-1], miss[::-1], color=[BLUE if k != "Guess the average" else "#9c9c9c" for k in names[::-1]], height=0.6)
    for i, v in enumerate(miss[::-1]):
        ax.text(v, i, f"  off by {v:.1f}x", va="center", fontsize=9)
    ax.set_xlim(1, max(miss) * 1.25); ax.grid(axis="y", visible=False)
    ax.set_xlabel("Typical miss when predicting a video it has not seen (lower is better)")
    ax.set_title("Which model predicts views best?", loc="left", fontweight="bold")
    fig.tight_layout(); fig.savefig("charts/model_compare.png", dpi=140); plt.close(fig)
    best = min((k for k in names if k != "Guess the average"), key=lambda k: res[k])
    fig, ax = plt.subplots(figsize=(5.2, 4.6))
    lo, hi = min(y.min(), preds[best].min()) - 0.15, max(y.max(), preds[best].max()) + 0.15
    ax.plot([lo, hi], [lo, hi], color=INK2, linewidth=1, linestyle=(0, (3, 3)))
    ax.scatter(preds[best], y, s=46, color=BLUE, edgecolor="white", linewidth=1.5, zorder=3)
    ax.xaxis.set_major_formatter(fmt_views); ax.yaxis.set_major_formatter(fmt_views)
    ax.set_xlabel(f"Predicted views ({best})"); ax.set_ylabel("Actual views"); ax.set_xlim(lo, hi); ax.set_ylim(lo, hi)
    ax.set_title("Predicted vs actual, each video held out in turn", loc="left", fontweight="bold", fontsize=10)
    fig.tight_layout(); fig.savefig("charts/pred_vs_actual.png", dpi=140); plt.close(fig)
    # ridge weights with bootstrap spread
    rng = np.random.default_rng(0); W = []
    Xs = (X - X.mean()) / X.std(ddof=0).replace(0, 1)
    for _ in range(300):
        i = rng.integers(0, len(y), len(y))
        if len(set(i)) < 4:
            continue
        A = Xs.values[i]; b = y[i] - y[i].mean()
        W.append(np.linalg.solve(A.T @ A + 3.0 * np.eye(A.shape[1]), A.T @ b))
    W = np.array(W); med = np.median(W, 0); lo_, hi_ = np.percentile(W, [10, 90], 0)
    o = np.argsort(med)
    fig, ax = plt.subplots(figsize=(8, 0.34 * len(cols) + 1.3))
    ax.axvline(0, color=INK2, linewidth=1)
    ax.hlines(range(len(cols)), lo_[o], hi_[o], color="#9dc8f7", linewidth=4)
    ax.scatter(med[o], range(len(cols)), s=40, color=BLUE, edgecolor="white", linewidth=1.5, zorder=3)
    ax.set_yticks(range(len(cols))); ax.set_yticklabels([NICE.get(cols[i], cols[i]) for i in o], fontsize=8.5); ax.grid(axis="y", visible=False)
    ax.set_xlabel("Effect on views when the feature goes up (right = more views). Bar = 80% of resampled fits.")
    ax.set_title("Multi-feature linear model: which way each feature pushes", loc="left", fontweight="bold")
    fig.tight_layout(); fig.savefig("charts/ridge_weights.png", dpi=140); plt.close(fig)
    stable = [(NICE.get(cols[i], cols[i]), med[i]) for i in range(len(cols)) if lo_[i] * hi_[i] > 0]
    return res, best, stable


def every_reel(d):
    """The board: one chart of posted and queued reels here, thumbnails and a table in BOARD.md (model/board.py)."""
    try:
        import board
        return board.build(d)
    except Exception as e:                        # the README still builds if the board cannot
        print("board not rebuilt:", e)
        return ["## Every reel", "", "[The board](BOARD.md): every posted and queued reel with its thumbnail and views.", ""]


def split_section(d):
    """How the scheduled channel divides between the formula arm and experiments, day by day."""
    q = d[(d["status"] == "scheduled") & d["pub"].notna()].copy()
    if "arm" not in q.columns or not q["arm"].ne("").any():
        return []
    q["day"] = q["pub"].dt.strftime("%b %-d")
    q["k"] = q["pub"].dt.date
    L = ["## How the channel is split", "",
         "More than half of every day goes to the formula arm: plain Mandelbrot zooms in the recipe that has won so far, each one a cell in a designed test of colour, length, loop, description and hashtags. A few formula posts a week are the same recipe on another fractal type or region in a new colour, so there is something to switch to if the main picture fades. The rest is experiments (spins, 3D, pause games, other fractals, songs). Set by Jayce on 2026-11-30.", "",
         "| Day | Formula | Experiment | Formula share |", "|---|---|---|---|"]
    for k, g in q.groupby("k"):
        f, e = int((g["arm"] == "formula").sum()), int((g["arm"] != "formula").sum())
        L.append(f"| {g['day'].iloc[0]} | {f} | {e} | {100 * f / (f + e):.0f}% |")
    return L + ["", "Days with no formula posts are waiting on the next batch, which is built from the results of the one before. Phone-song uploads are not in Studio until Jayce adds them, so they are not counted here.", ""]


def decline_section(d):
    """Is the formula arm fading? Two triggers (PLAYBOOK, "Mix on decline"); either one means the next batch
    changes fractal type and colours."""
    f = d[(d["arm"] == "formula") & d["pub"].notna() & d["status"].isin(["public", "scheduled"])].copy()
    f["v"] = f["views_48h"].where(f["views_48h"].notna(), f["views"].where(f["age_d"] >= 2))
    allv = d[d["pub"].notna()].copy()
    allv["v"] = allv["views_48h"].where(allv["views_48h"].notna(), allv["views"].where(allv["age_d"] >= 2))
    f, allv = f[f["v"].notna()].sort_values("pub"), allv[allv["v"].notna()]
    L = ["## Is the formula still working?", "",
         "The formula arm changes fractal type and colours when it fades (Jayce, 2026-11-30). Two triggers, checked on views at 48 hours: "
         "the last three formula posts all under the channel median, or the arm's median for the last 7 days of posts under 70% of the 7 days before.", ""]
    if len(f) < 6:
        return L + [f"Not enough data yet: {len(f)} formula posts have a 48-hour number, the check needs 6. Batch 1 posts Dec 1-8. "
                    "A first mix (three Julia sets, three other Mandelbrot regions, six new colours) is already scheduled for Dec 9-10.", ""]
    recent = allv[allv["pub"] >= allv["pub"].max() - pd.Timedelta(days=14)]
    med = recent["v"].median()
    last3 = f.tail(3)
    a = bool((last3["v"] < med).all())
    end = f["pub"].max()
    w1, w0 = f[f["pub"] > end - pd.Timedelta(days=7)], f[(f["pub"] <= end - pd.Timedelta(days=7)) & (f["pub"] > end - pd.Timedelta(days=14))]
    b = len(w1) >= 4 and len(w0) >= 4 and w1["v"].median() < 0.7 * w0["v"].median()
    L += ["| Check | Now | Tripped |", "|---|---|---|",
          f"| Last three formula posts vs channel median ({int(med):,}) | {', '.join(f'{int(x):,}' for x in last3['v'])} | {'YES' if a else 'no'} |",
          (f"| Formula median, last 7 days of posts vs the 7 before | {int(w1['v'].median()):,} vs {int(w0['v'].median()):,} | {'YES' if b else 'no'} |"
           if len(w1) >= 4 and len(w0) >= 4 else "| Formula median, last 7 days of posts vs the 7 before | needs 4 posts in each week | no |"), ""]
    by = f[f["set"].ne("")].groupby(f["set"].where(f["region"].eq("seahorse") | f["set"].ne("mandelbrot"), "mandelbrot (other regions)"))["v"].agg(["count", "median"])
    if len(by) > 1:
        L += ["| Picture | Formula posts | Median views |", "|---|---|---|"] + [f"| {k} | {int(r['count'])} | {int(r['median']):,} |" for k, r in by.iterrows()] + [""]
    L += [("**A trigger has tripped: the next formula batch is at least half other fractal types and unused colours.**" if a or b else
           "Neither has tripped. The recipe stays; the mix stays at a few posts a week so there is something to compare against."), ""]
    return L


def time_section(d, z):
    """Post time is a tuned knob: results so far by slot, and how the scheduled posts are spread over the slots."""
    rows, mu, sd = analyze.cat_table(z, "slot")
    q = d[(d["status"] == "scheduled") & d["slot"].ne("")]
    sched = q.groupby(["slot", q["arm"].where(q["arm"].eq("formula"), "experiment")]).size().unstack(fill_value=0) if len(q) else pd.DataFrame()
    L = ["## When to post", "",
         "Every post's publish time is logged and the time of day is one of the knobs being tuned. Formula posts are dealt across the five slots so that no colour, length, loop, description or hashtag set has more than two of its four posts at one time of day, and the two experiment slots rotate daily so both arms see every time of day. Times are Pacific.", "",
         "| Slot | Zooms with data | Median views | Against the average | Scheduled: formula | Scheduled: experiment |", "|---|---|---|---|---|---|"]
    have = {r["level"]: r for r in rows}
    for slot in sorted(set(have) | set(sched.index if len(sched) else [])):
        r = have.get(slot)
        f = int(sched.loc[slot].get("formula", 0)) if len(sched) and slot in sched.index else 0
        e = int(sched.loc[slot].get("experiment", 0)) if len(sched) and slot in sched.index else 0
        L.append(f"| {slot} | {r['n'] if r else 0} | {format(r['median_views'], ',') if r else ''} | {r['vs_avg'] if r else ''} | {f} | {e} |")
    return L + ["", "Until the formula batch reports, a slot's number mostly reflects which videos happened to be posted there (four of the five \"in 9 seconds\" hits went out at 15:30), so it is not yet evidence about the time itself. A slot needs 5 or more formula posts before its number means anything.", ""]


def readme(d, z, regs, res, best, stable, ret=()):
    today = datetime.date.today().isoformat()
    n = len(z); sched = int((d["status"] == "scheduled").sum())
    base = 10 ** res["Guess the average"]; b = 10 ** res[best]
    verdict = (f"**{best}** is the best model right now, typically off by {b:.1f}x on a video it has not seen, against {base:.1f}x for just guessing the average."
               if res[best] < res["Guess the average"] * 0.85 else
               f"No model clearly beats guessing the average yet (best: {best}, off by {b:.1f}x vs {base:.1f}x). The fits below are hints, not findings.")
    top = sorted(regs, key=lambda r: -r["r2"])[:5]
    L = ["# fractal-shorts-lab", "",
         "> **Start here:** [OPTIMAL.md](OPTIMAL.md) (the best-supported video, how to vary it, when to post) · [STALL.md](STALL.md) (why views fell 85% on Dec 2 2026; never post the same picture twice) · [videos/](videos/INDEX.md) (every Short, one folder each; [t08](videos/t08/decomposition.md) is taken apart in full) · [workflows/](workflows/README.md) (how an agent runs the channel in Chrome) · [engines/](engines/README.md) (other fractal generators) · [AUDIT.md](AUDIT.md) (the weekly audit). Gate: `python3 tools/dupe_check.py --strict`.", "",
         "**A YouTube Shorts channel run as a data experiment: every fractal zoom is rendered from a JSON spec, every title and posting time is logged, and a small model reads the analytics to pick the next batch.**", "",
         '<img src="docs/media/zoom.gif" width="240" alt="A Mandelbrot zoom rendered by render/zoom.py">', "",
         "Fork it for your own channel: swap `render/zoom.py` for any renderer that reads a spec, and the logging, snapshot and model loop stay the same.", "",
         "Fractal zoom Shorts run as an experiment. **The metric being optimized is views** (" + TARGET + "). Every chart on this page is regenerated from `data/` by `python3 model/charts.py`.",
         "", f"*Last updated {today}. {n} videos with view data, {sched} more scheduled. Views are modeled on a log scale because one hit would otherwise decide every fit.*", "",
         *every_reel(d),
         "## Where things stand", "", verdict, "",
         "Strongest single relationships so far:", "", "| Feature | r² | Direction | Lowest to highest value changes views by | n |", "|---|---|---|---|---|"]
    for r in top:
        L.append(f"| {r['feature']} | {r['r2']:.2f} | {'more is better' if r['r'] > 0 else 'less is better'} | {r['low_to_high']:.1f}x | {r['n']} |")
    L += ["", f"With {n} videos, an r² under about {min(0.99, 4 / n):.2f} is indistinguishable from noise, and several of these features move together (the short videos also have the time-promise titles), so no single row is a clean cause.", ""]
    if stable:
        L += ["Features whose direction holds across resampled fits: " + ", ".join(f"{k} ({'up' if v > 0 else 'down'})" for k, v in stable) + ".", ""]
    L += split_section(d) + decline_section(d) + time_section(d, z)
    L += ["## Does a brighter, more saturated screen hold viewers?", "",
          "Hypothesis from Jayce: the brighter and more saturated the screen, the higher the retention. Brightness and saturation are measured from each file (whole video, and the first second on its own), then set against average % viewed and stayed-to-watch %.", ""]
    if ret:
        L += ["| Feature | Outcome | Direction | r² | n |", "|---|---|---|---|---|"] + [f"| {r['feature']} | {r['outcome']} | {'higher holds better' if r['r'] > 0 else 'higher holds worse'} | {r['r2']:.2f} | {r['n']} |" for r in sorted(ret, key=lambda r: -r['r2'])] + [""]
    else:
        L += ["No verdict yet: the published videos so far came from an older renderer and were never measured. The first measured videos get retention numbers from Nov 28 on.", ""]
    L += ["![Brightness and saturation against retention](charts/retention_look.png)", "", "## Views per video", "", "![Views per video](charts/views_leaderboard.png)", "",
          "## Linear regression, one feature at a time", "", "Each panel is one feature against views with a least-squares line. Panels are sorted by strength of fit. A feature appears once 5 videos with view data have it.", "", "![Regressions](charts/regressions.png)", "",
          "## Multi-feature linear model", "", "A ridge regression on all features at once, refit on 300 resamples of the videos. A bar that crosses zero means the direction is not settled.", "", "![Ridge weights](charts/ridge_weights.png)", "",
          "## Do more complicated models help?", "", "Each model predicts every video after training on all the others. Random forest and gradient boosting are included so that the day they start beating the straight line is visible.", "", "![Model comparison](charts/model_compare.png)", "", "![Predicted vs actual](charts/pred_vs_actual.png)", "",
          "## Categories", "", "Average views by level for the categorical knobs (palette, title style, comment ask, loop type, sound, time slot).", "", "![Categories](charts/categories.png)", "",
          "## How this page updates", "", "1. `workflows/01_pull.md` (script `workflows/js/studio_pull.js`), run in a logged-in Studio tab, reads per-video analytics, stayed-to-watch and the full Shorts list. The dump is saved to `data/pulls/`.", "2. `python3 tools/ingest_studio.py data/pulls/<stamp>.txt` appends one timestamped row per public video to `data/snapshots.csv`, rewrites `data/studio_content.csv` and lists ids that `data/videos.csv` has wrong or is missing.", "3. `python3 model/charts.py` rebuilds every chart and this README. A GitHub Action does the same on any push that touches `data/` or `model/`.", "", "Pull at least once a day: views at a fixed age (24 h, 48 h) need two snapshots on either side of that age, and the model switches to views at 48 hours once 12 videos have one.", "",
          "## License", "", "MIT, see [LICENSE](LICENSE).", "",
          "## More", "", "- [Map of the repo](CLAUDE.md)", "- [Playbook for a review session](PLAYBOOK.md)", "- [Journal](notes/journal.md)", "- [What is known about the Shorts algorithm](notes/algorithm.md)", "- [Every reel, with thumbnails](BOARD.md)", "- [Every video and the current queue](videos/INDEX.md)", "- [Text report](reports/latest.md)", ""]
    open("README.md", "w").write("\n".join(L))


if __name__ == "__main__":
    os.makedirs("charts", exist_ok=True)
    d, z = data()
    chart_leaderboard(z)
    regs = chart_regressions(z)
    chart_categories(z)
    res, best, stable = chart_models(z)
    ret = chart_retention(d[(d["format"] == "zoom") & d["views"].notna()])
    readme(d, z, regs, res, best, stable, ret)
    print("charts + README rebuilt:", len(z), "videos;", {k: round(10 ** v, 2) for k, v in res.items()}, "best:", best)
