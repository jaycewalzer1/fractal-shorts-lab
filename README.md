# fractal-shorts-lab

Fractal zoom Shorts run as an experiment. **The metric being optimized is views** (age-adjusted views). Every chart on this page is regenerated from `data/` by `python3 model/charts.py`.

*Last updated 2026-11-30. 16 videos with view data, 44 more scheduled. Views are modeled on a log scale because one hit would otherwise decide every fit.*

## Where things stand

No model clearly beats guessing the average yet (best: Random forest, off by 2.4x vs 2.6x). The fits below are hints, not findings.

Strongest single relationships so far:

| Feature | r² | Direction | Lowest to highest value changes views by | n |
|---|---|---|---|---|
| Seconds promised in title | 0.72 | more is better | 6.0x | 8 |
| Zoom speed (doublings/s) | 0.36 | less is better | 0.3x | 7 |
| Hashtags | 0.34 | more is better | 8.2x | 16 |
| Pitch shift (semitones) | 0.32 | less is better | 0.4x | 6 |
| Title length (characters) | 0.25 | more is better | 5.9x | 16 |

With 16 videos, an r² under about 0.25 is indistinguishable from noise, and several of these features move together (the short videos also have the time-promise titles), so no single row is a clean cause.

Features whose direction holds across resampled fits: Number in title (0/1) (up), Seconds named in title (0/1) (up), Hashtags (up), Asks for a comment (0/1) (down), Posts that day (down), Days live (down).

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
