"""View projection for everything scheduled Nov 29 - Dec 11 (written 2026-11-29 for the wrap-up report).

    .venv/bin/python tools/projection.py

Inputs are the channel's own numbers only: Studio content-list views read 2026-11-29 10:30 PT for every public
fractal Short, and the 2026-11-27 snapshot for growth. Method:
1. Maturity curve: views(age) = V * (1 - exp(-age / tau)), tau fitted on videos seen at two ages.
2. Per-video "mature" views = observed / maturity(age), for videos at least 16 h old. Log-normal fit.
3. Each scheduled post draws mature views from that log-normal, times a cadence multiplier (shared by every post
   in a draw, because a channel-wide slowdown hits every video together) and a format multiplier (spins and 3D are
   untested here, so centred on 1 with wide spread). Views counted up to the horizon with the maturity curve.
4. Existing public videos add their remaining growth to the horizon.
Prints the scenario table and Monte Carlo percentiles; writes reports/view_projection.json.
"""
import json, datetime as dt
import numpy as np
import pandas as pd

NOW = dt.datetime(2026, 11, 29, 10, 30)
HORIZONS = {"dec13 (48 h after the last post)": dt.datetime(2026, 12, 13, 21, 0),
            "dec18 (one week after the last post)": dt.datetime(2026, 12, 18, 21, 0)}

# id, publish (PT), views now (Studio content list, 2026-11-29 10:30 PT)
OBS = [("h00", "2026-11-18 15:00", 4879), ("h01", "2026-11-23 13:17", 3066), ("h02", "2026-11-23 15:30", 2685),
       ("h03", "2026-11-24 09:30", 4950), ("h04", "2026-11-24 15:30", 49679), ("h05", "2026-11-25 09:30", 12602),
       ("h06", "2026-11-25 15:30", 14579), ("h07", "2026-11-26 09:30", 21260), ("h08", "2026-11-26 15:30", 9485),
       ("c00", "2026-11-27 09:30", 1949), ("q01", "2026-11-27 15:30", 27016), ("y303", "2026-11-28 09:30", 3665),
       ("z101", "2026-11-28 15:30", 14341), ("n503", "2026-11-28 18:30", 5111)]
# same videos on 2026-11-27 (content list, read ~11:00 PT)
SNAP = {"h04": 46386, "h05": 11022, "h06": 11054, "h00": 4732, "h03": 3790, "h07": 6640, "h01": 2672, "h02": 2410, "h08": 5729}
SNAP_T = dt.datetime(2026, 11, 27, 11, 0)


def hours(a, b):
    return (b - a).total_seconds() / 3600


def maturity(age_h, tau):
    return 1 - np.exp(-np.maximum(age_h, 0) / tau)


def fit_tau():
    best = None
    for tau in np.arange(6, 120, 0.5):
        err = 0
        for i, pub, v in OBS:
            if i in SNAP:
                p = dt.datetime.fromisoformat(pub)
                pred = maturity(hours(p, SNAP_T), tau) / maturity(hours(p, NOW), tau)
                err += (np.log(SNAP[i] / v) - np.log(pred)) ** 2
        best = min(best or (err, tau), (err, tau))
    return best[1]


def main():
    tau = fit_tau()
    mature = {}
    for i, pub, v in OBS:
        age = hours(dt.datetime.fromisoformat(pub), NOW)
        if age >= 16:
            mature[i] = v / maturity(age, tau)
    lv = np.log(list(mature.values()))
    mu, sd = lv.mean(), lv.std(ddof=1)
    d = pd.read_csv("data/videos.csv", dtype=str)
    sched = d[d.status == "scheduled"][["id", "publish_pt", "view_mode", "spin"]].copy()
    pending = pd.DataFrame([("sp14d", "2026-12-04 21:00"), ("sp05b", "2026-12-07 21:00"), ("sp08b", "2026-12-10 12:30"),
                            ("sp08c", "2026-12-11 15:30")], columns=["id", "publish_pt"])
    posts = pd.concat([sched, pending], ignore_index=True)
    posts["t"] = pd.to_datetime(posts.publish_pt)
    posts["new"] = posts.id.str.match(r"^(sp|fp|r3)")
    out = {"tau_h": tau, "mature_views": {k: round(v) for k, v in mature.items()}, "lognorm_mu": mu, "lognorm_sd": sd,
           "median_mature": float(np.exp(mu)), "mean_mature": float(np.exp(mu + sd ** 2 / 2)),
           "n_posts": len(posts), "n_new_concepts": int(posts.new.sum()), "horizons": {}}
    rng = np.random.default_rng(7)
    N = 20000
    for name, H in HORIZONS.items():
        frac = maturity(np.array([hours(t.to_pydatetime(), H) for t in posts.t]), tau)
        exist = sum(v / maturity(hours(dt.datetime.fromisoformat(p), NOW), tau) * maturity(hours(dt.datetime.fromisoformat(p), H), tau) - v
                    for i, p, v in OBS)
        # scenarios: cadence multiplier on every post
        scen = {}
        for label, cm in [("holds (5/day as good as 2/day)", 1.0), ("diluted to half", 0.5), ("external-channel slide (x0.15)", 0.15)]:
            scen[label] = round(float(np.exp(mu + sd ** 2 / 2) * cm * frac.sum() + exist))
        # Monte Carlo: cadence multiplier log-uniform 0.15..1.0; format multiplier for new concepts lognormal(0, 0.6)
        cad = np.exp(rng.uniform(np.log(0.15), np.log(1.0), N))
        base = np.exp(rng.normal(mu, sd, (N, len(posts))))
        fmt = np.where(posts.new.values, np.exp(rng.normal(0, 0.6, (N, len(posts)))), 1.0)
        tot = (base * fmt * frac).sum(1) * cad + exist
        out["horizons"][name] = {"scenarios": scen, "existing_growth": round(exist),
                                 "p10": round(float(np.percentile(tot, 10))), "p50": round(float(np.percentile(tot, 50))),
                                 "p90": round(float(np.percentile(tot, 90))),
                                 "p_any_post_over_50k": round(float(((base * fmt * cad[:, None]) > 50000).any(1).mean()), 2)}
    json.dump(out, open("reports/view_projection.json", "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
