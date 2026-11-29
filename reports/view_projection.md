# View projection: Nov 29 to Dec 18

Made 2026-11-29 10:30 PT with `tools/projection.py`; raw output is in `reports/view_projection.json`. No model or weights were used. It is a small statistical model built on the channel's own numbers.

## What it is built on

- **Views now:** Studio's content-list views for the 14 public fractal Shorts, read 2026-11-29 10:30 PT. Together they have 176k views. `h04` alone has 49.7k.
- **Growth:** the 2026-11-27 snapshot of 9 of those videos, used to measure how fast a Short keeps growing.
- **How fast a Short finishes:** views follow 1 - exp(-age/48.5 h). A Short gets about 63% of its views in 2 days, 86% in 4 days and 97% in a week.
- **Views per video when finished:**
  - Median 11.9k, mean 20.5k.
  - Log-normal spread: the middle 80% of videos land between about 3k and 45k.
  - One video in four or five goes past 25k.
  - The two biggest so far are 55k (`h04`) and 46k (`q01`).
- **Posts counted:** 63, from Nov 29 to Dec 11. That is the 59 already scheduled plus the 4 still rendering (sp14d, sp05b, sp08b, sp08c). 26 of the 63 are new concepts (spins, 3D, round 3); 37 are older zooms and formats with the new glass audio.

## Result

Projected new views from now to the horizon, including what the existing public videos still add (about 88k):

| horizon | slump (x0.15) | half (x0.5) | holds (x1.0) | Monte Carlo P10 | P50 | P90 |
|---|---|---|---|---|---|---|
| Dec 13 (48 h after the last post) | 270k | 696k | 1.30M | 317k | 585k | 1.17M |
| Dec 18 (one week after the last post) | 281k | 729k | 1.37M | 330k | 616k | 1.23M |

**Best single estimate: about 600k new views by Dec 18, with an 80% range of 330k to 1.2M.** Added to today's 176k, the fractal Shorts would end at roughly 0.5M to 1.4M lifetime views, with about 0.8M most likely. In 60% of the simulations at least one of the 63 posts goes past 50k.

## The three assumptions that matter

1. **Cadence.** This is the biggest unknown, and it is why the range is 4x wide.
   - Five posts a day could split the audience YouTube gives the channel. The external fractal channel lost about 20x per video in a month after going to three a day while also getting repetitive. That is the "slump" column.
   - Our own data is too early to show it either way. On Nov 28, at four a day, z101 already had 14.3k at 19 h, in line with the two-a-day videos.
   - Section 9's cadence check (median 48 h views of the first 15 five-a-day posts against the Nov 24-27 two-a-day median of about 13.6k) settles this by about Dec 3.
2. **New formats.** The 26 spins, 3D and round 3 videos are untested here, so the model gives them the same median as the zooms with extra spread either way. If the external pattern carries over (a HUD, a payoff, a question in the title), they should beat their plain twins. If it doesn't, they won't. The twin pairs decide this by about Dec 7.
3. **Hits.**
   - The total is driven by a few outliers. h04 alone is 28% of all views to date.
   - One 50k-plus hit moves the total by about 10%, and three would push it past the P90.
   - That is also why the mean (20k per post) sits well above the median (12k).

## What would change the numbers

- **Fewer views:** if the first five-a-day medians land under half of 13.6k by Dec 3, expect the low column (about 300k). Section 9 then says to drop to three a day.
- **More views:** if any spin or round 3 video passes about 40k in 48 h, the format is working, and the next batch should lean into it.
- **Stale views in the model:** the Studio numbers here are content-list counts, which update faster than Analytics. Re-run `tools/projection.py` with fresh numbers after Dec 3.
