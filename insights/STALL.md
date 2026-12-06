# Why views stalled on Dec 2, 2026, and the no-duplicates rule

Read this before planning, rendering or scheduling anything. Numbers are from the Studio pull of 2026-12-06 19:13 UTC (`data/pulls/2026-12-06T19-13Z.txt`); the tables behind them are in `insights/stall_study.md` (`python3 tools/stall_study.py <pull>` rebuilds it).

## What happened

| Day (ET) | Channel views | Posts that day |
|---|---|---|
| Nov 30 | 73.2K | 5 |
| Dec 1 | 101.4K | 5 |
| Dec 2 | 69.2K | 3 |
| Dec 3 | 12.8K | 5 |
| Dec 4 | 10.7K | 5 |
| Dec 5 | 35.3K | 3 |

A Short on this channel lives for one day. The hit gets one spike the day after it is posted (35K, 34K, 26K on the three I checked) and then drops to 1-2K a day. So a day's channel views are yesterday's uploads. Dec 3 fell because nothing posted from Dec 2 12:30 PM ET onward got a spike. Old videos were not pulled back; they had already finished.

- Videos at least a day old, posted before the break: n=29, median 10,007 views, 15 over 10K.
- Posted after the break: n=14, median 850 views, 1 over 10K.
- Stayed-to-watch on new uploads fell from 42% (median, four days before) to 30% (after). The first viewers a new upload is shown to now swipe more often.

## Why

**1. Too many of the same video (best supported).** Count the formula posts ("Mandelbrot zoom ... in N seconds") in the 72 hours before each formula post:

| Formula posts in the previous 72 h | n | Views of each |
|---|---|---|
| 0 to 4 | 11 | 53K, 16K, 26K, 33K, 6K, 45K, 26K, 31K, 35K, 28K, 10K |
| 5 or more | 13 | 0.7K, 1.7K, 1.3K, 1.1K, 0.8K, 0.8K, 1.0K, 0.7K, 7.8K, 12.9K, 2.6K, 0.5K, 0.1K (last two are under a day old) |

Every post under the line worked. Every post over it did not, including ones on brand new targets (540 million: 722 views, 8.6 billion: 784). A new region did not escape it either: the two north-bulb zooms on Dec 2 and 3 got 1.7K and 1.3K (both 7 s, so length is mixed in). While the channel posted one or two of these a day the median was about 30K. Formula batch 1 took it to three a day on Dec 1, all seahorse valley, all the same title template, and the line was crossed on Dec 2.

**2. Exact duplicates are dead on arrival (certain).**

| Picture | Use | Posted | Views |
|---|---|---|---|
| "Mandelbrot zoom in 9 seconds" | 1st | Nov 24 | 53,414 |
| re-post built as a copy: same title, description, colours and sound | 2nd | Dec 3 | 793 |
| "... (watch it twice)" | 1st | Nov 27 | 32,731 |
| re-post built as a copy: same title, colours and sound | 2nd | Dec 4 | 1,017 |
| 9.6 billion x target | 1st, 9 s | Nov 28 | 44,958 |
| same target | 2nd, 8 s | Nov 30 | 30,951 |
| same target | 3rd, 7 s | Dec 3 | 1,133 |

Copying the winner exactly (same colours, sound, title) was the Dec 2 plan. It returned 2% of the original. A re-post has nothing new for the feed to test, and the people most likely to be shown it are the ones who already saw the original. The retention curve says the same thing from the other side: the Dec 3 copy holds viewers exactly as well as the 53K original (223% at the peak, 105% at the end, `data/retention.csv`). It was not watched worse. It was shown less.

**3. What the duplicates did not do.** They did not start the stall. The first dead post (Dec 2, 12:30 PM ET, 699 views) went up about 33 hours before the first exact duplicate (Dec 3, 9:30 PM ET). The duplicates made a saturated feed worse; the saturation came first.

**4. Not ruled out: the Dec 2 warning.** Jayce saw a strike warning during the recreation uploads that day. On Dec 6 no video carries a restriction, the dashboard shows no violation, and no warning email turned up, so its text is unknown. It lines up in time with the break as well as the density does. If it turns out to be a repetitive-content or spam notice, that is the same lesson from YouTube's side (`insights/algorithm.md`, "Generic or Repetitive Content"). If it is something else, this page needs a new section.

**5. Small sample.** One channel, 47 videos, 19 days. Density, the calendar and the warning all move together, so this is the best-supported reading, not a proof. The test that separates them is the cool-down test in `OPTIMAL.md` section 3.

## The rule

1. **Never post the same picture twice.** Not the same file, not the same target in a new colour, length or sound. One target, one video, forever.
2. **Never reuse a title.**
3. **At most one formula post a day**, and never more than 3 in any 72 hours.
4. `python3 tools/dupe_check.py --strict` must pass before any upload or schedule change. It checks 1 to 3 against everything posted and queued.
5. The old experiment rule "post a few exact duplicates to measure the noise floor" is withdrawn. The measurement cost more than the noise it was meant to size.

## What was done on Dec 6

17 scheduled videos were set to private (not deleted; list and reasons in `data/pulled_from_queue.csv`): eight same-target repeats, one exact duplicate pair member, six brick sims and two 60 s ring sims. The queue went from 55 to 38 with no formula post inside 72 hours of another after Dec 7. Nothing public was removed: the dead duplicates are still up because deleting them changes nothing for the feed and they are the evidence for this page.
