# The optimal video, how to vary it, and when to post

One page for the question "what do we make next and when does it go out". Built from the 2026-12-06 pull: 47 public Shorts, of which 29 were posted before the stall and are the clean sample. Every claim carries its n. It is one channel over 19 days, so read "best supported", not "proven". Why the stall happened: `insights/STALL.md`. A full worked example of one video taken apart: `videos/t08/decomposition.md`.

## 1. The single best-supported video

Machine-readable: `data/optimal_spec.json`.

| Part | Value | Evidence (clean sample unless said) |
|---|---|---|
| Format | One continuous zoom, plain, no text on screen | Formula posts: n=11, median 28.2K. Other zooms: n=9, 5.4K. Experiments: n=9, 2.9K |
| Length | 9 s (8 is as good) | Formula posts: 9 s n=6 median 30.5K; 8 s n=2 32.9K; 7 s n=1 26.3K; 10 s n=1 10.0K; 4 s n=1 6.4K. All videos by band in `insights/stall_study.md` |
| Speed | 3.5 to 4.25 doublings a second | t08: 34 doublings in 8 s, no second with motion under 0.108 |
| Opening | Recognisable shape in frame 1, under 15% black in the first second | t08 opened 43% black and was mid-table on stayed-to-watch (36.5%); this is the weakest measured part of the hits |
| Ending | Centred mini-set, coloured to match frame 1 | Retention steps down 18 points at the seam on t08, 18 on the top hit, 27 on Newton: the seam is where viewers leave |
| Set and region | Mandelbrot, seahorse valley, on a **new target** | Seahorse: n=12, median 27.3K. But Newton (38.5K) and cubic (32.7K) each won as the first of their kind, n=1 each |
| Palette | Rainbow | n=10, median 27.3K. Neon 34.8K, blue-gold 25.5K, ember 10.0K, n=1 each: not enough to rank |
| Sound | Riser, constant loudness, no beat | The only family the hits used |
| Title | "Mandelbrot zoom: N billion x in 9 seconds" | With the x-number: n=6, median 29.6K. "in 9 seconds" alone: n=5, 26.3K. No real gap. Hashtags in the title: n=4, median 2.5K (all experiments) |
| Description | One line restating the title, one comment ask, 4 hashtags | Comment ask: n=9, median 28.2K. Comment + send ask: n=5, 25.5K. Neither: n=6, 5.4K (includes the 53K hit). 4 hashtags: n=11, 29.0K; 3: n=7, 6.4K |
| Post time | 6:30 PM ET | All posts at 18:30: n=10, median 29.6K. 21:30: n=4, 27.6K. 12:30: n=8, 5.9K. 15:30: n=3, 3.5K. Formula posts only: 18:30 n=6 31.8K, 12:30 n=3 25.5K, 21:30 n=2 18.1K |
| Spacing | At most 3 formula posts in the 72 h before it | 0 to 4 prior: n=11, median 28K. 5 or more: n=13, median 1.0K |

What the retention curves add (`data/retention.csv`, 4 videos): the average viewer sees the opening about 2.1 times and the ending about 0.9 times, and the curve falls about 14 points a second with no cliff before the seam. The dead Dec 3 clone has the same curve as the 53K original (223% peak, 105% at the end). So the people who watch a clone watch it just as well. What a clone loses is being shown at all.

**Where this could be wrong.** Slot, family and day are tangled: experiments were mostly given the 12:30 and 15:30 slots, so those slots look worse than they are. Palette and title form have one or two posts per level. The clean sample ends the day the channel went to three formula posts a day.

## 2. How to vary it

Hold section 1. Change the picture every time: the feed stopped testing uploads once it had been handed one look five times in three days (`insights/STALL.md`).

| Knob | Rotation | Rule |
|---|---|---|
| Target | New every video | Hard rule. `tools/dupe_check.py --strict` |
| Family | seahorse, other Mandelbrot region, Julia, Newton, cubic, Burning Ship | No family twice in a row. Seahorse at most 2 in 5 |
| Palette | rainbow, neon, blue-gold, ember, ice, rose, forest | Never the same as either of the last two posts |
| Shading | flat bands, relief lighting, stripe average (`insights/rff_super.md`, `engines/fractalshades`) | One new shading at a time, on a new target, inside the recipe |
| Length | 8 or 9 s | 7 and 10 only as single tests |
| Description ask | where next / which colour / which fractal | Rotate; all three sit in the same range |
| Engine | `render/zoom.py`; `engines/` for looks it cannot make | One engine test a week at most |

One change per post against the last good one, so a result can be read. A level needs 3 posts before it moves the plan.

## 3. Posting schedule

**Now to Dec 14: the cool-down test (already queued).** This is the test that tells saturation from a channel-level problem.
- Dec 6 evening to Dec 9: no seahorse formula post. Queued: double spiral (Dec 7), Mandelbrot-wall sim and Burning Ship (Dec 8), north bulb in ice (Dec 9 night).
- Dec 10 to 14: at most one Mandelbrot formula post a day, each a new region or palette, with Julia zooms between.
- Read each at 48 hours. **Pass:** two or more over 10K. **Fail:** all under 2K with stayed-to-watch still near 30%. **In between:** hold one a day for another week.

**If the cool-down passes (two or more posts over 10K):**

| Slot (ET) | What goes there | Why |
|---|---|---|
| 6:30 PM daily | The formula post of the day (section 1, new target, rotated palette) | Best slot in the data; one a day keeps density at 3 per 72 h |
| 9:30 PM, 4 days a week | A different family in the same recipe: Julia, Newton, cubic, Burning Ship | Second-best slot; Newton and cubic are the only non-seahorse hits |
| 12:30 PM, 2 days a week | One test: a new shading, engine, length or title form | Keeps tests off the two good slots; 12:30 worked for formula posts (n=3, 25.5K) |

That is 12 to 13 posts a week, never more than 3 in a day, never two formula posts in one day.

**If it fails (all under 2K):** stop uploads for 72 hours, find the Dec 2 warning text, and restart at one post a day at 6:30 PM for a week before adding a second slot.

**Slot test, after the cool-down.** The 18:30 lead is confounded with what was posted there. For two weeks alternate the daily formula post between 18:30 and 12:30 (same recipe, new target each time, 7 posts per slot). If the medians differ by less than 2x, slot does not matter enough to plan around.

**Review rhythm.** Every post is read at 48 hours. The weekly audit (`AUDIT.md`) re-runs sections 1 and 2 on fresh data, rewrites this page's numbers, and applies the kill rule: a family or knob level with 3 posts all under 2K leaves the rotation.

## 4. What would make a better video than this one

Things the data points at but has not tested:
1. A hook with no black: every hit so far opens dim. Predicted effect: stayed-to-watch up from the 36 to 57% range.
2. A true colour loop at the seam. Predicted effect: the 18-point step shrinks and average % viewed rises.
3. Relief-lit surface on the same recipe: a new first frame without leaving what works.
Each is one video. Post, read at 48 hours against that week's plain formula posts, and move the winner into section 1.

## 5. Rules

1. **Never post the same picture or title twice.** One target, one video. `python3 tools/dupe_check.py --strict` must pass before any upload or schedule change.
2. **One formula post a day**, at most 3 in any 72 hours, at most 3 posts a day in total.
3. **One change per post** against the last good one. A level needs 3 posts before it moves the plan.
4. **Read at 48 hours.** A Short here gets one spike the day after it posts; no spike by 48 hours means it was not picked up.
5. **Kill rule.** A family or knob level with 3 posts all under 2K at 48 hours leaves the rotation.
6. **Every upload is 1080x1920**, file kept at `videos/<id>/video.mp4`, spec at `videos/<id>/spec.json`.
7. **Sound.** Riser or a glass-family variant (`render/asmr.py`), ends with the picture, no beat grid. `arp`, `pulse`, `pad` and `sfx` are banned (Jayce, 2026-11-28).
8. **Decompose before copying a hit** (`python3 tools/decompose.py <id>`), so the next one keeps what worked and fixes what cost it.
9. **Every finding goes in `insights/INSIGHTS.md`**, with its n and the result that would retire it. This page is rebuilt from that ledger, not the other way round.
