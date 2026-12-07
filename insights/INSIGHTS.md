# Insights ledger

The one place for what we currently believe about this channel. Every analysis ends here: a new row, an updated row, or a retired row. `OPTIMAL.md` is built from the Active rows. Long write-ups (`STALL.md`, `stall_study.md`, a video's `decomposition.md`) are evidence that rows point to.

## How the weekly agent maintains this
1. **Re-check every Active and Testing row** against the fresh pull. Update the numbers, n and "checked" date.
2. **Add** a row for anything new the week showed. No row without an n and a "retire if".
3. **Retire** a row when its "retire if" comes true, or when it has had no supporting data for 4 weeks. Move it to Retired with the date and one line on what replaced it. Do not leave a dead belief in Active.
4. **Delete** Retired rows older than 8 weeks. Git history keeps them.
5. Keep Active under 20 rows. If it grows past that, merge rows that say the same thing.
6. After editing, bring `OPTIMAL.md` in line with any row that changed.

Confidence: **high** = n of 10 or more and a clean split, or a direct measurement. **medium** = 5 to 9, or confounded. **low** = under 5.

## Active

| id | insight | evidence | conf. | added | checked | retire if |
|---|---|---|---|---|---|---|
| I01 | A copy of a hit gets about 2% of the original's views | Two copies: 793 and 1,017 views against 53.4K and 32.7K. Third use of one target: 1.1K against 45.0K (n=3) | high | Dec 6 | Dec 6 | Never tested again on purpose. Stays as a rule |
| I02 | More than 4 formula posts in 72 hours kills the next one | 0 to 4 prior: n=11, median 28K, all over 6K. 5 or more: n=13, median 1.0K, none over 13K | medium (confounded with date and the Dec 2 warning) | Dec 6 | Dec 6 | Cool-down fails: posts at density 3 or less still land under 2K |
| I03 | 9 s (8 is as good) is the best length | 9-10 s: n=22, median 10.6K; every other band under 6K. Clean formula posts: 9 s n=6 30.5K, 8 s n=2 32.9K | high | Nov 27 | Dec 6 | Another length gets 3 posts over the 9 s median of the same weeks |
| I04 | Viewers give a Short 12 to 16 seconds whatever its length | Median average watch time is 12 s at 4 s long and 15 s at 13 s long (n=42 with analytics) | high | Nov 27 | Dec 6 | A length band's average moves outside 10 to 18 s |
| I05 | A Short's life is one spike the day after posting | 35K, 34K, 26K single-day spikes on the three checked, then 1-2K a day | medium (n=3) | Dec 6 | Dec 6 | A video gets a second spike after day 3 |
| I06 | Retention has one shape: about 2.1 views of the opening, a steady fall, a step at the loop seam | 4 curves: peak 212 to 244%, step of 18 to 27 points in the last tenth | medium (n=4) | Dec 6 | Dec 6 | A curve shows a cliff somewhere else, or no step |
| I07 | Clones are not watched worse; they are shown less | The Dec 3 copy's curve (223% peak, 105% end) matches the 53K original (215%, 95%) | medium (n=1 pair) | Dec 6 | Dec 6 | A second copy pair shows a worse curve |
| I08 | Plain zoom beats every other format | Clean sample: formula n=11 median 28.2K; other zooms n=9 5.4K; experiments n=9 2.9K | high | Nov 29 | Dec 6 | A non-zoom format gets 3 posts over 10K |
| I09 | The recipe is not Mandelbrot-only | Newton 38.5K and cubic 32.7K, each the first of its kind | low (n=1 each) | Nov 29 | Dec 6 | The next 3 non-Mandelbrot recipe posts all land under 5K at low density |
| I10 | Sims (ball, brick, ring) do not work here | 396, 475, 493 views (n=3) | medium (all posted after the stall) | Dec 6 | Dec 6 | One sim clears 5K |
| I11 | A comment ask and 4 hashtags in the description go with the better posts | Comment ask: n=9, median 28.2K; none: n=6, 5.4K. 4 hashtags: n=11, 29.0K; 3: n=7, 6.4K | low (tangled with which videos got them) | Dec 6 | Dec 6 | A twin test shows no gap |
| I12 | Hashtags in the title go with the worst posts | n=4, median 2.5K, all experiments | low (confounded) | Dec 6 | Dec 6 | A formula post with a hashtag title lands in range |
| I13 | The channel does not build an audience | 98.3% new viewers, 0.0% regular, 0.38 subs per 1K views, 30 comments on 515K views | high | Dec 6 | Dec 6 | Regular viewers pass 2% or subs per 1K pass 1.0 |
| I14 | Identical Frame-0 Mandelbrot openings erode Stayed-to-Watch across a batch | Every `zoom.py` Mandelbrot opened at `(-0.75+0j, w=3.0)` (30-43% black); VTR degraded monotonically `56.8% -> 52.8% -> 34.4% -> 28.3% -> 21.2% -> 18.8%`, and Dec 6 uploads (`opt06` 903, `opt01` 581 at 22-35h) got no day-after spike | high | Dec 7 | Dec 7 | 3 consecutive identical-Frame-0 posts hold VTR >= 48% |
| I15 | High-velocity Chrome DOM Studio churn (256+ uploads, 163 deletions) triggers Studio warnings & velocity caps | Hit daily upload cap Nov 29, 59 DOM chunk uploads Nov 30, 163 permanent deletions Nov 29-30, Studio warning dialog Dec 2; switched all mutations to official OAuth Data API v3 (`tools/yt_api.py`) + 78h quiet reset | medium | Dec 7 | Dec 7 | Stays as permanent operational rule |

## Testing

| id | question | test | reads out | pass / fail |
|---|---|---|---|---|
| T01 | Was the stall saturation, or something channel-level (the warning)? | 78h quiet reset (Dec 6 12:30 -> Dec 9 18:30 ET), then strictly 1 Short/day at 6:30 PM ET Dec 9-15 alternating families (`data/recovery_schedule.csv`) | Dec 11 to Dec 17, each post at 48 h | Pass: VTR >= 45% and 2+ posts over 10K. Fail: VTR >= 45% but all capped under 1.5K |
| T02 | Does 6:30 PM ET beat 12:30 PM? | Alternate the daily formula post between the two slots for two weeks, 7 each | After T01 passes | A gap under 2x means slot does not matter |
| T03 | Do 3D relief + stripe texture + low-black (<12%) unique Frame-0 hooks push VTR past 55% toward 100K+/video? | Flagship batch `nx01`-`nx06` (3D relief, Blinn-Phong specular, stripe average, phase-locked loop seams across `mandelbrot`, `newton5`, `multibrot4`, `julia`, `newton4`, `multibrot3`) | Dec 12 to Dec 19 | Pass: median VTR >= 52% and at least one post > 40K |
| T04 | Does a true colour loop shrink the seam step? | One recipe post with the ending coloured to match frame 1 | First post after T01 | Seam step under 10 points |

## Open questions (no test designed yet)
- What the Dec 2 strike warning said. Not found in Studio or email.
- Whether palette matters. One or two posts per palette is not enough to say.
- Why the audience skews 25 to 44 and female (58%) and whether that is real viewers or passive feed plays.

## Retired

| id | was | retired | why |
|---|---|---|---|
| R01 | Post exact duplicates to measure the noise floor | Dec 6 | I01: the measurement cost more than the noise it sized |
| R02 | Three formula posts a day in designed batches | Dec 6 | I02 |
| R03 | Recreations of what our viewers watch get every experiment slot | Dec 6 | I10 |
