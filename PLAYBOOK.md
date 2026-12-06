# Playbook: how to run a review session

**Read `STALL.md` and `VARIATION.md` first.** Where this page and those two disagree, they win; sections below dated before 2026-12-06 (the formula arm's three-a-day batches, twins, recreations in every experiment slot) are history.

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

## Experiment rules (added 2026-11-27)

1. **No duplicates, ever (2026-12-06, replaces "noise floor first").** Exact re-posts of the two biggest hits got 793 and 1,017 views against 53K and 33K, and the third use of one target got 1.1K against 45K. One target, one video. `python3 tools/dupe_check.py --strict` must pass before any upload or schedule change. Full account: `STALL.md`. The noise floor is read from same-recipe posts on different targets, not from twins.
2. **Post time is a knob, and the other knobs stay off the clock.** Five slots a day: 9:30 AM, 12:30 PM, 3:30 PM, 6:30 PM, 9:00 PM Pacific. Every post's publish time is logged (`publish_pt`, and `slot` as HH:MM for anything scheduled from 2026-11-30; the older Z1/X/Z2 labels are legacy and the model reads the time itself). `tools/rebalance.py` and `tools/retime_formula.py` deal formula posts across the slots so no level of any knob (colour, length, loop, description, hashtags) has more than two of its four posts at one time of day, and rotate the two experiment slots on a five-day cycle so both arms see every time of day. A 16-video batch cannot make time fully independent of five knobs, so read a knob and the clock together: if a level's two best posts share a slot, re-test it at another slot before believing it. The README's "When to post" table is the read. A slot needs 5+ formula posts before its number counts; once two slots are 5+ apart by more than the noise floor, shift formula posts toward the better one but keep at least one formula post a week in every slot.
3. **Compare at the same age.** The target is views at 48 hours (and 7 days), interpolated from daily snapshots by `analyze.fixed_age`. The charts switch to it automatically once 12 zooms have a 48-hour number. Early reads use stayed-to-watch % and average % viewed, which settle faster than views.
4. **One twin, one change.** To test a single idea (a text hook, a sound, a colour), post the same video with and without it and record `twin_of` / `twin_kind`.
5. **Cadence.** Dropped from round 1 on 2026-11-28 to finish sooner: everything now runs four a day through Dec 16, plus one on Dec 17. Outside evidence (YouTube staff, a 16.8K-Short same-channel study) shows no per-video penalty at 2 to 4 a day. Twins and hit variants never share a day. Round 2 should test cadence by alternating 1-a-day and 4-a-day blocks.
6. **One slot a day is not a zoom.** The 12:30 PM slot carries other formats (`format` column): julia_morph, iteration_build, mandel_julia_map, multibrot_morph. One of each first, more of whichever holds viewers.
7. **Every upload is 1080x1920.** 720p uploads are replaced: the new file takes the slot, the old video is set to private (not deleted).
8. **The `arp` sound is banned (2026-11-28, Jayce: "sucks so much").** `render/zoom.py` raises if anything asks for it. Scheduled arp videos are swapped for `<id>a` copies with the same picture and the `riser` sound, the only style with a track record (all 9 measured videos, including the 49.8K hit). The audio must end exactly with the video and, on loops, wrap with no click (`render/swap_audio.py` checks both).
9. **Glass sound family (2026-11-28 night).** `pulse` ("the metronome") and `arp` are hated; `pad` and `sfx` are banned too. Jayce wants sounds that feel satisfying, like ASMR. He heard five original synthesized candidates (sand, glass, bubbles, rain, velvet) and picked glass: "by far the best one, find more like that and mix it up". Every video uses a glass-family style (`asmr_glass*`, render/asmr.py) at -14 LUFS, true peak -1 dBTP or lower, with the variant chosen per video so no two posts on a day sound the same. Riser is retired as the default. Never a beat grid.

## The formula arm (added 2026-11-30)

- **What it is.** Batches of plain Mandelbrot zooms into the seahorse valley, riser sound, title "Mandelbrot zoom: N x in T seconds", each on a target that ends on a centred mini-set. Every video is one cell of a designed test, so each knob is read across the whole batch, not from one twin.
- **Batch 1** (`tools/formula_batch.py`, `plan/formula_batch1.csv`, ids opt00-opt16, Dec 1-8): a 16-run orthogonal array over colour (rainbow, blue_gold, neon, ember), length (8, 9, 10, 11 s), description (comment ask, comment + send, none, colour vote + send), hashtags (four sets) and loop (plain wrap, seam ease C), plus opt00 = the current best recipe unchanged. Two cells share each target, and the pair always differs in colour, length and loop, so no cell is a near-duplicate of another.
- **How to read it.** Views at 48 hours, by level, for each knob: four posts a level (eight for loop). A level "wins" only if it clears the duplicate-pair noise floor (rule 1 above). Colour and length are read first: they change the picture, which is where the feed decides.
- **How the next batch is built.** Keep the winning level of any knob that cleared the floor, drop the worst level, and put one new level in its place (for length: step further in the direction that won). Knobs with no clear winner keep all four levels for another round. Then re-run `tools/formula_batch.py` with new targets and `tools/rebalance.py` for the dates.
- **Supply.** Three a day is 21 a week. A batch of 17 renders in about 20 minutes on three workers (`tools/formula_render.sh`) and uploads in about 40 (`tools/formula_upload_plan.py --chunk` gives titles, Eastern times and 4.8 MB parts).
- **Guard rail.** Three similar zooms a day is close to what sank a channel we studied (`notes/external_findings.md`: near-identical renders at 3 a day). New target, colour and length each time is the defence. If the formula arm's median drops under the experiments' median for a week, cut it to two a day and say so in the journal.
- **Mix on decline (Jayce, 2026-11-30: "mix up the type of fractal and colors if we start to see performance declining, and do a bit of that now").** The recipe is the title, the length, the riser and a zoom that ends on something centred. The seahorse valley and its four colours are not part of it. Two triggers, both on views at 48 hours, both printed in the README under "Is the formula still working?" (`model/charts.py`, `decline_section`): (a) the last three formula posts all land under the channel's median for the last 14 days, or (b) the arm's median for its last 7 days of posts is under 70% of the 7 days before. When either trips, the next batch is at least half other fractal types (Julia sets first, then Mandelbrot regions outside the seahorse valley) in colours the arm has not used, with title recipe, length, sound and description held, so the picture is the only thing that changed. If the mixed half beats the seahorse half, the arm moves to it.
- **A little mix always runs.** Two to six formula slots a week go to the mix even when nothing has tripped, so there is a measured alternative ready. First mix: `mx01`-`mx06` on Dec 9-10 (batch `mx1`): Julia sets at c = (-0.4, 0.6), (0.285, 0.01) and (-0.835, -0.2321), and Mandelbrot zooms off the north bulb, the period-2 bulb and the needle, in tie_dye, ice, rose, forest, frost and rasta. All 9 s, riser, control description and hashtags. Read each against the batch 1 posts at the same time of day.
- **Recreations of what our viewers watch are allowed in the experiment slots (Jayce, 2026-11-30: "these are good queue em all in the trial slots").** This is the one standing exception to "the zoom is the motif": the Audience tab's most-watched videos, rebuilt in our own code, sound and titles (`render/recreate/`, `notes/audience_watch.md`). Batch `rc1` is six posts, Dec 8-18, one every two days. Read each at 48 hours against the experiments' median and the formula arm's median. Two or more of the six over the formula median means the mechanic gets its own run; all six under the experiments' median means the audience's other tastes do not transfer to this channel and the slots go back. Refresh the Audience tab read before building more.
- **Not in the mix yet:** burning ship and the cubic set. `find_target` has no reliable centred end for them (the burning ship previews were grain, the cubic ones ended off-centre at 6 to 75 million x), so they stay in the experiment arm until the target search handles them.

## Round 2 (after Dec 12)

- Take the two or three factors with the biggest gaps in round 1 that also clear the noise floor.
- Run each as its own arm with at least 10 videos, everything else held at the current best recipe.
- Randomise which slot each arm gets. Post arms interleaved, never in blocks.
- Decide before posting what result would make us drop the factor.
- Write the plan to `reports/round2_plan.md` and get Jayce's OK before uploading.
