# Playbook: how to run a review session

Written for whoever picks this up next, human or LLM. The goal of a session is to end with (a) fresh numbers in `data/`, (b) a journal entry that says what we now believe and why, and (c) specs for the next batch.

## 1. Pull numbers
Follow `tools/studio_scrape.md`. Append rows to `data/snapshots.csv`, never overwrite old ones. Update `status` in `data/videos.csv` for anything that went live.

## 2. Run the quant pass
Then `python3 model/charts.py` to rebuild the README graphs. For any newly rendered files: `python3 features/extract.py out/<id>.mp4`. `python3 model/analyze.py --suggest 6`, then read `reports/latest.md`.

## 3. Look at the videos, not just the table
The table cannot see why something worked. For the top 2 and bottom 2 since the last session:
- open the retention graph in Studio and note where people leave and whether there is a rewatch bump
- read the comments
- look at frames from the video (`out/<id>_f*.jpg`) and say in words what is on screen in the first second
Write this into `notes/journal.md`.

## 4. Decide
Rules of thumb, in priority order:
1. **Do not conclude from one video.** A level needs 3+ videos before it moves the plan, 5+ before it becomes a default.
2. **Change one or two knobs per video** against the current best, so the comparison means something.
3. **Roughly 70% exploit, 30% explore.** Exploit means the current best recipe with small changes. Explore means a level we have under 3 videos on.
4. **Views are the metric being optimized** (set 2026-11-27). Stayed to watch, % viewed, shares and subs per 1k are tracked as explanations for why views moved, and as a check that a views gain is not only loop inflation (public views count every replay).
5. **Keep videos different enough that a viewer who sees three in a row would not call them the same video.** See the repetitive-content section in `notes/algorithm.md`. New zoom targets count as different. A hue shift alone does not.
6. Metadata (title, description, hashtags, CTA) is varied and logged but expected to matter less than the first second of video, because almost all views come from the Shorts feed.

## 5. Write it down
Journal entry format: date, what the data says, what I think it means, what would change my mind, what the next batch tests. Then add the new specs and rows.

## Current beliefs (update these, with dates)
- 2026-11-27: Shorter is better. 9-10s videos get 125-147% viewed, 14-27s get 76-117%. n=9, one channel, confounded with title and target.
- 2026-11-27: The hit won on rewatch and reach, not on hook. It has the lowest stayed-to-watch (27.5%) of any zoom, which is what broad distribution does to that number.
- 2026-11-27: Counting format looks weak on day 1 (38 views in the first hour). Not enough data. It lives in the trial slot until it has 3 posts.
- 2026-11-27: No evidence yet on pitch, saturation, hue, speed at fixed duration, or non-Mandelbrot sets. Batch z101-z113 is the first test of those.
