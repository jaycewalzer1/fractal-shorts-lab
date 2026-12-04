<!-- total-views:start -->
<h1 align="center">Total views: 98,175</h1>
<p align="center"><sub>10 videos · count changed Nov 28, 2026 10:37 AM PT · latest Studio snapshot</sub></p>
<!-- total-views:end -->

# fractal-shorts-lab

**A YouTube Shorts channel run as a data experiment: every fractal zoom is rendered from a JSON spec, every title and posting time is logged, and a small model reads the analytics to pick the next batch.**

<img src="docs/media/zoom.gif" width="240" alt="A Mandelbrot zoom rendered by render/zoom.py">

Fork it for your own channel: swap `render/zoom.py` for any renderer that reads a spec, and the logging, snapshot and model loop stay the same.

Fractal zoom Shorts run as an experiment. **The metric being optimized is views** (age-adjusted views). Every chart on this page is regenerated from `data/` by `python3 model/charts.py`.

*Last updated 2026-11-30. 16 videos with view data, 75 more scheduled. Views are modeled on a log scale because one hit would otherwise decide every fit.*

## Every reel

22 posted with 235,894 views between them (the biggest: 53.2K), 75 scheduled and 17 phone songs to come. **[The board](BOARD.md) has a thumbnail of every one, posted and queued, and the same list as a table.**

<picture><source media="(prefers-color-scheme: dark)" srcset="charts/reels_dark.png"><img alt="Posted reels by views and the queue by slot" src="charts/reels_light.png"></picture>

## Where things stand

No model clearly beats guessing the average yet (best: Random forest, off by 2.4x vs 2.6x). The fits below are hints, not findings.

Strongest single relationships so far:

| Feature | r² | Direction | Lowest to highest value changes views by | n |
|---|---|---|---|---|
| Seconds promised in title | 0.72 | more is better | 6.0x | 8 |
| Audio punch | 0.54 | less is better | 0.2x | 7 |
| Motion, whole video | 0.49 | less is better | 0.2x | 7 |
| Loudness | 0.49 | more is better | 5.7x | 7 |
| Audio brightness (Hz) | 0.46 | less is better | 0.1x | 7 |

With 16 videos, an r² under about 0.25 is indistinguishable from noise, and several of these features move together (the short videos also have the time-promise titles), so no single row is a clean cause.

Features whose direction holds across resampled fits: Number in title (0/1) (up), Seconds named in title (0/1) (up), Hashtags (up), Asks for a comment (0/1) (down), Posts that day (down), Days live (down).

## How the channel is split

More than half of every day goes to the formula arm: plain Mandelbrot zooms in the recipe that has won so far, each one a cell in a designed test of colour, length, loop, description and hashtags. A few formula posts a week are the same recipe on another fractal type or region in a new colour, so there is something to switch to if the main picture fades. The rest is experiments (spins, 3D, pause games, other fractals, songs). Set by Jayce on 2026-11-30.

| Day | Formula | Experiment | Formula share |
|---|---|---|---|
| Nov 30 | 1 | 2 | 33% |
| Dec 1 | 3 | 2 | 60% |
| Dec 2 | 3 | 2 | 60% |
| Dec 3 | 3 | 1 | 75% |
| Dec 4 | 3 | 2 | 60% |
| Dec 5 | 3 | 2 | 60% |
| Dec 6 | 3 | 2 | 60% |
| Dec 7 | 3 | 2 | 60% |
| Dec 8 | 3 | 2 | 60% |
| Dec 9 | 3 | 2 | 60% |
| Dec 10 | 3 | 2 | 60% |
| Dec 11 | 0 | 2 | 0% |
| Dec 12 | 0 | 2 | 0% |
| Dec 13 | 0 | 2 | 0% |
| Dec 14 | 0 | 2 | 0% |
| Dec 15 | 0 | 2 | 0% |
| Dec 16 | 0 | 2 | 0% |
| Dec 17 | 0 | 2 | 0% |
| Dec 18 | 0 | 2 | 0% |
| Dec 19 | 0 | 2 | 0% |
| Dec 20 | 0 | 1 | 0% |
| Dec 21 | 0 | 1 | 0% |
| Dec 22 | 0 | 1 | 0% |
| Dec 23 | 0 | 1 | 0% |
| Dec 24 | 0 | 1 | 0% |

Days with no formula posts are waiting on the next batch, which is built from the results of the one before. Phone-song uploads are not in Studio until Jayce adds them, so they are not counted here.

## Is the formula still working?

The formula arm changes fractal type and colours when it fades (Jayce, 2026-11-30). Two triggers, checked on views at 48 hours: the last three formula posts all under the channel median, or the arm's median for the last 7 days of posts under 70% of the 7 days before.

Not enough data yet: 0 formula posts have a 48-hour number, the check needs 6. Batch 1 posts Dec 1-8. A first mix (three Julia sets, three other Mandelbrot regions, six new colours) is already scheduled for Dec 9-10.

## When to post

Every post's publish time is logged and the time of day is one of the knobs being tuned. Formula posts are dealt across the five slots so that no colour, length, loop, description or hashtag set has more than two of its four posts at one time of day, and the two experiment slots rotate daily so both arms see every time of day. Times are Pacific.

| Slot | Zooms with data | Median views | Against the average | Scheduled: formula | Scheduled: experiment |
|---|---|---|---|---|---|
| 09:30 | 5 | 5,269 | 0.87x | 6 | 10 |
| 12:30 | 0 |  |  | 6 | 9 |
| 13:17 | 1 | 3,177 | 0.74x | 0 | 0 |
| 15:30 | 7 | 15,977 | 1.39x | 7 | 8 |
| 18:30 | 2 | 7,880 | 0.97x | 7 | 8 |
| 21:00 | 0 |  |  | 5 | 9 |

Until the formula batch reports, a slot's number mostly reflects which videos happened to be posted there (four of the five "in 9 seconds" hits went out at 15:30), so it is not yet evidence about the time itself. A slot needs 5 or more formula posts before its number means anything.

## Does a brighter, more saturated screen hold viewers?

Hypothesis from Jayce: the brighter and more saturated the screen, the higher the retention. Brightness and saturation are measured from each file (whole video, and the first second on its own), then set against average % viewed and stayed-to-watch %.

| Feature | Outcome | Direction | r² | n |
|---|---|---|---|---|
| Brightness, first second | Average % viewed | higher holds better | 0.21 | 7 |
| Saturation, first second | Average % viewed | higher holds better | 0.16 | 7 |
| Bright x saturated, first second | Average % viewed | higher holds better | 0.15 | 7 |
| Brightness, whole video | Average % viewed | higher holds worse | 0.10 | 7 |
| Saturation, whole video | Average % viewed | higher holds better | 0.08 | 7 |
| Brightness, first second | Stayed to watch % | higher holds worse | 0.02 | 7 |
| Saturation, whole video | Stayed to watch % | higher holds worse | 0.02 | 7 |
| Bright x saturated, whole video | Average % viewed | higher holds better | 0.02 | 7 |
| Bright x saturated, first second | Stayed to watch % | higher holds worse | 0.02 | 7 |
| Saturation, first second | Stayed to watch % | higher holds worse | 0.01 | 7 |
| Bright x saturated, whole video | Stayed to watch % | higher holds worse | 0.01 | 7 |
| Brightness, whole video | Stayed to watch % | higher holds better | 0.00 | 7 |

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
