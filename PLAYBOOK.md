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

## Experiment rules (added 2026-11-27)

1. **Noise floor first.** A few videos are posted twice as exact duplicates (same file, title, description, same time slot, a few days apart). `python3 model/pairs.py` reports how far apart identical videos land. No effect smaller than that gap counts as real.
2. **Keep knobs off the clock.** Fractal type, sound and loop type are spread across the 9:30 AM, 3:30 PM and 6:30 PM slots. Before scheduling a batch, check the slot-by-feature table so one slot does not own a feature.
3. **Compare at the same age.** The target is views at 48 hours (and 7 days), interpolated from daily snapshots by `analyze.fixed_age`. The charts switch to it automatically once 12 zooms have a 48-hour number. Early reads use stayed-to-watch % and average % viewed, which settle faster than views.
4. **One twin, one change.** To test a single idea (a text hook, a sound, a colour), post the same video with and without it and record `twin_of` / `twin_kind`.
5. **Cadence.** Dropped from round 1 on 2026-11-28 to finish sooner: everything now runs four a day through Dec 16, plus one on Dec 17. Outside evidence (YouTube staff, a 16.8K-Short same-channel study) shows no per-video penalty at 2 to 4 a day. Twins and hit variants never share a day. Round 2 should test cadence by alternating 1-a-day and 4-a-day blocks.
6. **One slot a day is not a zoom.** The 12:30 PM slot carries other formats (`format` column): julia_morph, iteration_build, mandel_julia_map, multibrot_morph. One of each first, more of whichever holds viewers.
7. **Every upload is 1080x1920.** 720p uploads are replaced: the new file takes the slot, the old video is set to private (not deleted).
8. **The `arp` sound is banned (2026-11-28, Jayce: "sucks so much").** `render/zoom.py` raises if anything asks for it. Scheduled arp videos are swapped for `<id>a` copies with the same picture and the `riser` sound, the only style with a track record (all 9 measured videos, including the 49.8K hit). The audio must end exactly with the video and, on loops, wrap with no click (`render/swap_audio.py` checks both).
9. **Glass sound family (2026-11-28 night).** `pulse` ("the metronome") and `arp` are hated; `pad` and `sfx` are banned too. Jayce wants sounds that feel satisfying, like ASMR. He heard five original synthesized candidates (sand, glass, bubbles, rain, velvet) and picked glass: "by far the best one, find more like that and mix it up". Every video uses a glass-family style (`asmr_glass*`, render/asmr.py) at -14 LUFS, true peak -1 dBTP or lower, with the variant chosen per video so no two posts on a day sound the same. Riser is retired as the default. Never a beat grid.

## Round 2 (after Dec 12)

- Take the two or three factors with the biggest gaps in round 1 that also clear the noise floor.
- Run each as its own arm with at least 10 videos, everything else held at the current best recipe.
- Randomise which slot each arm gets. Post arms interleaved, never in blocks.
- Decide before posting what result would make us drop the factor.
- Write the plan to `reports/round2_plan.md` and get Jayce's OK before uploading.
