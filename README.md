# fractal-shorts-lab

> **Read first: [STALL.md](STALL.md)** (why views fell 85% on Dec 2 2026, and the rule that came out of it: never post the same picture twice, one formula post a day) and **[VARIATION.md](VARIATION.md)** (what to hold and what to change inside the winning recipe). The gate is `python3 tools/dupe_check.py --strict`. Weekly audit: [AUDIT.md](AUDIT.md). Reuse, density and retention tables: [reports/stall_study.md](reports/stall_study.md).

**A YouTube Shorts channel run as a data experiment: every fractal zoom is rendered from a JSON spec, every title and posting time is logged, and a small model reads the analytics to pick the next batch.**

<img src="docs/media/zoom.gif" width="240" alt="A Mandelbrot zoom rendered by render/zoom.py">

Fork it for your own channel: swap `render/zoom.py` for any renderer that reads a spec, and the logging, snapshot and model loop stay the same.

Fractal zoom Shorts run as an experiment. **The metric being optimized is views** (age-adjusted views). Every chart on this page is regenerated from `data/` by `python3 model/charts.py`.

*Last updated 2026-12-06. 28 videos with view data, 44 more scheduled. Views are modeled on a log scale because one hit would otherwise decide every fit.*

## Every reel

41 posted with 509,734 views between them (the biggest: 53.5K), 44 scheduled and 17 phone songs to come. **[The board](BOARD.md) has a thumbnail of every one, posted and queued, and the same list as a table.**

<picture><source media="(prefers-color-scheme: dark)" srcset="charts/reels_dark.png"><img alt="Posted reels by views and the queue by slot" src="charts/reels_light.png"></picture>

## Where things stand

**Random forest** is the best model right now, typically off by 2.8x on a video it has not seen, against 3.8x for just guessing the average.

Strongest single relationships so far:

| Feature | r² | Direction | Lowest to highest value changes views by | n |
|---|---|---|---|---|
| Motion, whole video | 0.14 | less is better | 0.2x | 17 |
| Detail | 0.11 | less is better | 0.2x | 17 |
| Worst black second | 0.09 | less is better | 0.3x | 17 |
| Earlier posts of the same picture | 0.08 | less is better | 0.2x | 20 |
| Size claim in title (0/1) | 0.08 | less is better | 0.5x | 28 |

With 28 videos, an r² under about 0.14 is indistinguishable from noise, and several of these features move together (the short videos also have the time-promise titles), so no single row is a clean cause.

Features whose direction holds across resampled fits: Length (seconds) (down), Seconds promised in title (up), Days live (up).

## How the channel is split

More than half of every day goes to the formula arm: plain Mandelbrot zooms in the recipe that has won so far, each one a cell in a designed test of colour, length, loop, description and hashtags. A few formula posts a week are the same recipe on another fractal type or region in a new colour, so there is something to switch to if the main picture fades. The rest is experiments (spins, 3D, pause games, other fractals, songs). Set by Jayce on 2026-11-30.

| Day | Formula | Experiment | Formula share |
|---|---|---|---|
| Dec 1 | 0 | 1 | 0% |
| Dec 2 | 1 | 0 | 100% |
| Dec 4 | 0 | 2 | 0% |
| Dec 5 | 0 | 2 | 0% |
| Dec 6 | 0 | 1 | 0% |
| Dec 7 | 1 | 2 | 33% |
| Dec 8 | 0 | 1 | 0% |
| Dec 9 | 2 | 1 | 67% |
| Dec 10 | 2 | 1 | 67% |
| Dec 11 | 0 | 1 | 0% |
| Dec 12 | 1 | 1 | 50% |
| Dec 13 | 0 | 1 | 0% |
| Dec 14 | 1 | 1 | 50% |
| Dec 15 | 0 | 1 | 0% |
| Dec 16 | 0 | 1 | 0% |
| Dec 17 | 1 | 1 | 50% |
| Dec 18 | 1 | 1 | 50% |
| Dec 19 | 0 | 1 | 0% |
| Dec 20 | 0 | 1 | 0% |
| Dec 21 | 0 | 1 | 0% |
| Dec 22 | 0 | 1 | 0% |
| Dec 23 | 0 | 1 | 0% |
| Dec 24 | 0 | 1 | 0% |
| Jan 2 | 0 | 1 | 0% |
| Jan 3 | 0 | 1 | 0% |
| Jan 4 | 0 | 1 | 0% |
| Jan 5 | 0 | 1 | 0% |
| Jan 6 | 0 | 1 | 0% |
| Jan 7 | 0 | 1 | 0% |
| Jan 8 | 0 | 1 | 0% |
| Jan 10 | 0 | 1 | 0% |
| Jan 12 | 0 | 1 | 0% |

Days with no formula posts are waiting on the next batch, which is built from the results of the one before. Phone-song uploads are not in Studio until Jayce adds them, so they are not counted here.

## Is the formula still working?

The formula arm changes fractal type and colours when it fades (Jayce, 2026-11-30). Two triggers, checked on views at 48 hours: the last three formula posts all under the channel median, or the arm's median for the last 7 days of posts under 70% of the 7 days before.

| Check | Now | Tripped |
|---|---|---|
| Last three formula posts vs channel median (3,547) | 1,729, 1,349, 1,297 | YES |
| Formula median, last 7 days of posts vs the 7 before | needs 4 posts in each week | no |

| Picture | Formula posts | Median views |
|---|---|---|
| mandelbrot | 6 | 19,708 |
| mandelbrot (other regions) | 2 | 1,539 |

**A trigger has tripped: the next formula batch is at least half other fractal types and unused colours.**

## When to post

Every post's publish time is logged and the time of day is one of the knobs being tuned. Formula posts are dealt across the five slots so that no colour, length, loop, description or hashtag set has more than two of its four posts at one time of day, and the two experiment slots rotate daily so both arms see every time of day. Times are Pacific.

| Slot | Zooms with data | Median views | Against the average | Scheduled: formula | Scheduled: experiment |
|---|---|---|---|---|---|
| 09:30 | 7 | 6,404 | 0.92x | 2 | 7 |
| 12:30 | 2 | 2,311 | 0.65x | 3 | 9 |
| 13:17 | 1 | 3,547 | 0.80x | 0 | 0 |
| 15:30 | 12 | 22,473 | 1.27x | 0 | 8 |
| 18:30 | 4 | 18,808 | 1.18x | 1 | 5 |
| 21:00 | 2 | 7,105 | 0.83x | 4 | 5 |

Until the formula batch reports, a slot's number mostly reflects which videos happened to be posted there (four of the five "in 9 seconds" hits went out at 15:30), so it is not yet evidence about the time itself. A slot needs 5 or more formula posts before its number means anything.

## Does a brighter, more saturated screen hold viewers?

Hypothesis from Jayce: the brighter and more saturated the screen, the higher the retention. Brightness and saturation are measured from each file (whole video, and the first second on its own), then set against average % viewed and stayed-to-watch %.

| Feature | Outcome | Direction | r² | n |
|---|---|---|---|---|
| Brightness, whole video | Stayed to watch % | higher holds better | 0.31 | 16 |
| Brightness, first second | Stayed to watch % | higher holds better | 0.27 | 16 |
| Bright x saturated, first second | Average % viewed | higher holds better | 0.23 | 16 |
| Brightness, first second | Average % viewed | higher holds better | 0.21 | 16 |
| Bright x saturated, first second | Stayed to watch % | higher holds better | 0.15 | 16 |
| Saturation, first second | Average % viewed | higher holds better | 0.13 | 16 |
| Bright x saturated, whole video | Average % viewed | higher holds better | 0.06 | 16 |
| Saturation, whole video | Stayed to watch % | higher holds worse | 0.05 | 16 |
| Bright x saturated, whole video | Stayed to watch % | higher holds better | 0.03 | 16 |
| Brightness, whole video | Average % viewed | higher holds better | 0.02 | 16 |
| Saturation, whole video | Average % viewed | higher holds better | 0.01 | 16 |
| Saturation, first second | Stayed to watch % | higher holds better | 0.00 | 16 |

![Brightness and saturation against retention](charts/retention_look.png)

## Views per video

![Views per video](charts/views_leaderboard.png)

## Linear regression, one feature at a time

Each panel is one feature against views with a least-squares line. Panels are sorted by strength of fit. A feature appears once 5 videos with view data have it.

![Regressions](charts/regressions.png)

## Multi-feature linear model

A ridge regression on all features at once, refit on 300 resamples of the videos. A bar that crosses zero means the direction is not settled.

![Ridge weights](charts/ridge_weights.png)

## Do more complicated models help?

Each model predicts every video after training on all the others. Random forest and gradient boosting are included so that the day they start beating the straight line is visible.

![Model comparison](charts/model_compare.png)

![Predicted vs actual](charts/pred_vs_actual.png)

## Categories

Average views by level for the categorical knobs (palette, title style, comment ask, loop type, sound, time slot).

![Categories](charts/categories.png)

## How this page updates

1. `tools/studio_pull.js`, run in a logged-in Studio tab, reads per-video analytics, stayed-to-watch and the full Shorts list (steps in its header). The dump is saved to `data/pulls/`.
2. `python3 tools/ingest_studio.py data/pulls/<stamp>.txt` appends one timestamped row per public video to `data/snapshots.csv`, rewrites `data/studio_content.csv` and lists ids that `data/videos.csv` has wrong or is missing.
3. `python3 model/charts.py` rebuilds every chart and this README. A GitHub Action does the same on any push that touches `data/` or `model/`.

Pull at least once a day: views at a fixed age (24 h, 48 h) need two snapshots on either side of that age, and the model switches to views at 48 hours once 12 videos have one.

## License

MIT, see [LICENSE](LICENSE).

## More

- [What the repo is and how the loop works](docs/ABOUT.md)
- [Playbook for a review session](PLAYBOOK.md)
- [Journal](notes/journal.md)
- [What is known about the Shorts algorithm](notes/algorithm.md)
- [Every reel, with thumbnails](BOARD.md)
- [Current queue](queue.md)
- [Text report](reports/latest.md)
