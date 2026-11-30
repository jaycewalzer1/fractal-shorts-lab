# fractal-shorts-lab

**A YouTube Shorts channel run as a data experiment: every fractal zoom is rendered from a JSON spec, every title and posting time is logged, and a small model reads the analytics to pick the next batch.**

<img src="docs/media/zoom.gif" width="240" alt="A Mandelbrot zoom rendered by render/zoom.py">

Fork it for your own channel: swap `render/zoom.py` for any renderer that reads a spec, and the logging, snapshot and model loop stay the same.

Fractal zoom Shorts run as an experiment. **The metric being optimized is views** (views at last check). Every chart on this page is regenerated from `data/` by `python3 model/charts.py`.

*Last updated 2026-11-30. 9 videos with view data, 73 more scheduled. Views are modeled on a log scale because one hit would otherwise decide every fit.*

## Where things stand

No model clearly beats guessing the average yet (best: Line: Seconds named in title (0/1), off by 2.4x vs 2.7x). The fits below are hints, not findings.

Strongest single relationships so far:

| Feature | r² | Direction | Lowest to highest value changes views by | n |
|---|---|---|---|---|
| Seconds named in title (0/1) | 0.45 | more is better | 3.5x | 9 |
| Loops that fit in 14 s | 0.21 | more is better | 3.0x | 9 |
| Number in title (0/1) | 0.16 | more is better | 2.0x | 9 |
| Hashtags | 0.12 | more is better | 2.8x | 9 |
| Length (seconds) | 0.10 | less is better | 0.4x | 9 |

With 9 videos, an r² under about 0.44 is indistinguishable from noise, and several of these features move together (the short videos also have the time-promise titles), so no single row is a clean cause.

Features whose direction holds across resampled fits: Seconds named in title (0/1) (up).

## Does a brighter, more saturated screen hold viewers?

Hypothesis from Jayce: the brighter and more saturated the screen, the higher the retention. Brightness and saturation are measured from each file (whole video, and the first second on its own), then set against average % viewed and stayed-to-watch %.

No verdict yet: the published videos so far came from an older renderer and were never measured. The first measured videos get retention numbers from Nov 28 on.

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

1. New performance numbers get appended to `data/snapshots.csv` (recipe in `tools/studio_scrape.md`).
2. `python3 model/charts.py` rebuilds every chart and this README.
3. A GitHub Action runs step 2 on any push that touches `data/`, when the workflow is installed (`.github/workflows/update.yml`).

## License

MIT, see [LICENSE](LICENSE).

## More

- [What the repo is and how the loop works](docs/ABOUT.md)
- [Playbook for a review session](PLAYBOOK.md)
- [Journal](notes/journal.md)
- [What is known about the Shorts algorithm](notes/algorithm.md)
- [Current queue](queue.md)
- [Text report](reports/latest.md)
