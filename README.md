# fractal-shorts-lab

Fractal zoom Shorts run as an experiment. **The metric being optimized is views** (age-adjusted views). Every chart on this page is regenerated from `data/` by `python3 model/charts.py`.

*Last updated 2026-11-30. 16 videos with view data, 47 more scheduled. Views are modeled on a log scale because one hit would otherwise decide every fit.*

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

## More

- [What the repo is and how the loop works](docs/ABOUT.md)
- [Playbook for a review session](PLAYBOOK.md)
- [Journal](notes/journal.md)
- [What is known about the Shorts algorithm](notes/algorithm.md)
- [Current queue](queue.md)
- [Text report](reports/latest.md)
