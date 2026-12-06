# Playbook: how to run a review session

**Read `OPTIMAL.md`, `STALL.md` and `VARIATION.md` first.** Where this page and those two disagree, they win; sections below dated before 2026-12-06 (the formula arm's three-a-day batches, twins, recreations in every experiment slot) are history.

Written for whoever picks this up next, human or LLM. The goal of a session is to end with (a) fresh numbers in `data/`, (b) a journal entry that says what we now believe and why, and (c) specs for the next batch.

## 1. Pull numbers
Follow `workflows/01_pull.md`. `tools/ingest_studio.py` appends to `data/snapshots.csv` (never overwrite old rows); `tools/sync_status.py` updates `status` in `data/videos.csv`; `tools/build_library.py` rebuilds `videos/`.

## 2. Run the quant pass
Then `python3 model/charts.py` to rebuild the README graphs. For any newly rendered files: `python3 features/extract.py out/<id>.mp4`. `python3 model/analyze.py --suggest 6`, then read `reports/latest.md`.

## 3. Look at the videos, not just the table
The table cannot see why something worked. For the top 2 and bottom 2 since the last session:
- pull the retention curve (`workflows/04_retention.md`) and, where the file exists, run `python3 tools/decompose.py <id>`; note where people leave and how big the step at the loop seam is
- read the comments
- look at frames from the video (`out/<id>_f*.jpg`) and say in words what is on screen in the first second
Write this into `notes/journal.md`.

## 4. Decide
Rules of thumb, in priority order:
1. **Do not conclude from one video.** A level needs 3+ videos before it moves the plan, 5+ before it becomes a default.
2. **Change one or two knobs per video** against the current best, so the comparison means something.
3. **One formula post a day, at most 3 in any 72 hours (2026-12-06, replaces "three formula posts and two experiments a day").** Every formula post with 4 or fewer in the 72 hours before it cleared 6K (n=11, median 28K); none with 5 or more cleared 13K (n=13, median 1.0K). Other slots go to other families (Julia, Newton, cubic, other regions). Max 3 posts a day in total. See `VARIATION.md` for what to hold and what to change, and for the open cool-down test.
4. **Views are the metric being optimized** (set 2026-11-27). Stayed to watch, % viewed, shares and subs per 1k are tracked as explanations for why views moved, and as a check that a views gain is not only loop inflation (public views count every replay).
5. **Keep videos different enough that a viewer who sees three in a row would not call them the same video.** See the repetitive-content section in `notes/algorithm.md`. New zoom targets count as different. A hue shift alone does not.
6. Metadata (title, description, hashtags, CTA) is varied and logged but expected to matter less than the first second of video, because almost all views come from the Shorts feed.

## 5. Write it down
Journal entry format: date, what the data says, what I think it means, what would change my mind, what the next batch tests. Then add the new specs and rows.

## Current beliefs (update these, with dates)
- 2026-12-06: The stall of Dec 2 is best explained by too many same-template posts (5+ in 72 h). Exact duplicates return about 2% of the original. Not ruled out: the Dec 2 warning. `STALL.md`.
- 2026-12-06: Viewers give a Short 12 to 16 seconds whatever its length, so 9-10 s is the longest length most see more than once. 9-10 s median 10.6K (n=22); every other band under 6K.
- 2026-12-06: Sims (ball, brick, ring) are at the floor: 396, 475, 493 views.
- 2026-11-27: Shorter is better. 9-10s videos get 125-147% viewed, 14-27s get 76-117%. n=9, one channel, confounded with title and target.
- 2026-11-27: The hit won on rewatch and reach, not on hook. It has the lowest stayed-to-watch (27.5%) of any zoom, which is what broad distribution does to that number.
- 2026-11-27: Counting format looks weak on day 1 (38 views in the first hour). Not enough data. It lives in the trial slot until it has 3 posts.
- 2026-11-27: No evidence yet on pitch, saturation, hue, speed at fixed duration, or non-Mandelbrot sets. Batch z101-z113 is the first test of those.

## Experiment rules (rewritten 2026-12-06)

1. **No duplicates, ever.** Re-posts built as copies of the two biggest hits got 793 and 1,017 views against 53K and 33K; the third use of one target got 1.1K against 45K. One target, one video. `python3 tools/dupe_check.py --strict` must pass before any upload or schedule change. `STALL.md`.
2. **Compare at the same age.** The target is views at 48 hours. A Short here gets one spike the day after it posts; no spike by 48 hours means it was not picked up.
3. **One change per post** against the last good one. A level needs 3 posts before it moves the plan, 5 before it becomes a default.
4. **Slots and volume** are in `OPTIMAL.md` section 3: formula post at 6:30 PM ET, at most 3 posts a day, never two formula posts in one day.
5. **Kill rule.** A family or knob level with 3 posts all under 2K at 48 hours leaves the rotation.
6. **Every upload is 1080x1920**, and its file is kept in `videos/<id>/video.mp4`.
7. **Sound.** Riser or a glass-family variant (`render/asmr.py`), -14 LUFS, ends with the picture, no beat grid. `arp`, `pulse`, `pad` and `sfx` are banned (Jayce, 2026-11-28).
8. **Decompose before copying.** Before building on a hit, run `tools/decompose.py` on it (or read `videos/t08/decomposition.md`) so the copy keeps what worked and fixes what cost it.

## What was here

The formula-arm batch mechanics (three a day, orthogonal arrays, twins), the recreations rule and the round-2 plan were removed on 2026-12-06. Their tools are gone and STALL.md explains why the approach is retired. `data/batches/` keeps the two batch designs; git history has the rest.
