# How much to vary inside a winning formula

The recipe that wins is narrow. The picture inside it has to keep changing. This page says which is which, with the evidence, so the next batch neither clones the hit nor wanders off it. Numbers are from the 2026-12-06 pull; rerun `tools/stall_study.py` and update them.

## Hold these (the recipe)

| Part | Value | Evidence |
|---|---|---|
| Length | 8 to 10 s | 9-10 s: n=22, median 10.6K. 7-8 s: 2.1K. 4-5 s: 5.9K. 11-13 s: 3.0K. 14 s+: never past 13.4K |
| Motion | One continuous zoom that ends on something centred, clean loop | Newton (38.5K) and cubic (32.7K) kept this and worked; morphs, counters and games did not (all under 5.5K) |
| Title | Plain, a number and a time: "<what> zoom: N x in T seconds" | 12 of the top 13 |
| Sound | Riser / glass family, ends with the picture | Only family with a track record |

Viewers give a Short about 12 to 16 seconds whatever its length (median average watch time is 12 s at 4 s long and 15 s at 13 s long). That is why 9 s wins: it is the longest video most of them see more than once (1.35 loops) without the view ending mid-zoom.

## Change these every time

| Part | Rule | Evidence |
|---|---|---|
| Target | New for every video. Never reused, in any colour or length | STALL.md table 2: third use of one target, 1.1K against 45K |
| First frame | Must not look like any of the last 5 posts' first frames | New uploads' stayed-to-watch fell from 42% to 30% once the feed was full of one look |
| Palette | Rotate; do not post the same palette twice running | After the break the two ember posts got 12.9K and 2.6K; the four rainbow and blue-gold seahorse posts got 0.1K to 1.1K. n=2 against 4: a hint, not a finding |
| Fractal family | At least 2 posts in 5 are not the seahorse valley: other Mandelbrot regions, Julia, Newton, cubic, Burning Ship | Newton 38.5K and cubic 32.7K are the only non-seahorse hits, and both were the first of their kind |
| Title number | Follows from the target, so it changes by itself. Never engineer the same number twice | |

## Volume

- Formula posts: **one a day**, max 3 in any 72 h (`tools/dupe_check.py`, D3).
- Everything: max 3 posts a day. The channel's best week ran at 2 a day.
- A second daily slot goes to a different family (Julia, Newton, cubic, another region), which the gate does not count as a formula post only if its title and first frame are plainly different.
- Sims (balls, bricks, rings): 396, 493 and 475 views on three posts. One more may run as a last read; no more are built unless one clears 5K.

## The cool-down test (Dec 7 to Dec 14)

This is the test that tells saturation from a channel-level problem.

- Dec 6 evening to Dec 9: no seahorse formula post at all. Scheduled: double spiral (Dec 7), Mandelbrot-wall sim and Burning Ship (Dec 8), north bulb in ice (Dec 9 night).
- Dec 10 to 14: at most one Mandelbrot formula post a day, each a new region or palette (period-2 bulb forest, needle rasta, 83 billion neon), with Julia zooms between.
- Read each at 48 hours.
  - **Two or more over 10K:** saturation was the cause. Keep one a day and build batch 2 to this page.
  - **All under 2K with stayed-to-watch still near 30%:** it is not density. Find the warning text, stop uploading for 72 hours, and write the result into STALL.md.
  - **In between:** hold one a day for another week before changing anything.

## What RFF_Super is for

`notes/rff_super.md`. In short: it is a Windows/Vulkan GUI renderer and cannot run in a cloud session, but its shading catalogue is the list of ways to make two zooms look like different videos without leaving the recipe. That is the supply for the "first frame" and "palette" rows above.
