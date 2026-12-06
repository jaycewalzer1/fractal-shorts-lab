> Background note. Where it names `PLAYBOOK.md`, `model/`, `plan/` or `specs/`, those were folded into `OPTIMAL.md` and `insights/INSIGHTS.md` or removed on 2026-12-06.

# External bucket: what Infinity SI Channel teaches us

2026-11-28. Source: every Short on their channel tab (478), plus 40 of them looked at frame by frame. Numbers were in `data/external/` (removed 2026-12-06, in git history): `reports/external.md` and rebuild with `python3 model/external.py`. Data is in `data/external/`.

Why this channel: all six fractal Shorts in Jayce's watch history on Nov 28 were theirs. 150K subscribers, about 1.1K videos total.

## Short answer to "wouldn't we be doing way better?"

Against what they post now, we already are level or ahead. Their last 60 Shorts have a median of 3,755 views. Our 9 measured videos have a median of 5,729 and a best of 49,825.

Against what they did in 2025, no. 46 Shorts, median 216K, one at 20.5M. That run is the thing worth learning from, and so is how it ended.

## Findings, strongest first

### 1. Their views per video fell about 20x the month they went from one a week to three a day

- Mar to Nov 2025: 46 Shorts in 259 days (one every 5.6 days). Median 216K. Total 40.7M views (20.2M without the one giant).
- Dec 2025 to Mar 2026: 342 Shorts (2.8 a day). Median about 10K. Total 5.6M views.
- So 7x more videos produced a quarter of the views, even leaving the 20M video out.
- It kept sliding: median 3.4K by Jul 2026, 2.4K in Nov 2026.

What this does not prove: that cadence caused it. Three things changed in the same month. They posted more, the content shifted from captioned zooms and game-style videos to abstract renders, and it could also be a platform change. Also, the 2025 list has no video under 86K, which is suspiciously clean. They may have deleted the flops, which would inflate the 2025 median.

Why it still matters for us: `PLAYBOOK.md` rule 5 says outside evidence shows no per-video penalty at 2 to 4 a day. This is one channel in our exact niche where the opposite happened. We are at 4 a day of near-identical zooms until Dec 17.

Next test: the round 2 cadence test (alternate 1-a-day and 4-a-day blocks) should be the first arm, not an afterthought. Decide the kill rule now: if 1-a-day blocks beat 4-a-day blocks on total views per day, not just per video, we drop to 1.

### 2. A hit does not transfer to its remakes

Their own follow-ups to their own hits:

| Original | Remake | Remake got |
|---|---|---|
| 20.5M cube dive | "pt. 2", a month later | 1.25% |
| 20.5M cube dive | same series, new structure | 1.75% |
| 3.6M FPS challenge | same idea two days later | 2.4% |
| 2.6M song meme | same meme nine days later | 4.3% |
| 1.8M universe-scale zoom | same title idea, Dec 2025 | 0.75% |
| 20.5M cube dive | same cube, no game HUD, Dec 2025 | 0.03% |

Best case a remake keeps under 5%. Our own data says the same thing: the 49.8K video's close variants are at 2K to 11K.

What it means: the plan to swap weak videos for near-copies of our one hit has a low ceiling. Keep a few as noise-floor twins. Do not fill the queue with them.

### 3. The top videos give the viewer a reason to stay that is not the fractal

Coded by eye on 40 videos (16 top, 24 others):

- **A real caption on screen** (a question, a meme line, a challenge): 8 of the top 16, 3 of the other 24. Examples: "What might be there?", "Which is more infinite?", a fake FPS counter that climbs while the caption asks how much your eye can handle.
- **First-person game view** (HUD, held item, hotbar): 5 of the top 16, 0 of the other 24. The 20.5M video is this.
- **A payoff at the end** (size comparison card, "THINK AGAIN", a reveal): 4 of the top 16, 0 of the other 24.
- **Split-screen "which one" comparison**: 2 of the top 16.
- A plain 2D Mandelbrot zoom with no text is in the top 4 (1.86M, 12 seconds, opens on the full set). So our format can hit there. It is the exception in their top 16, not the pattern.

Confound: the top 16 are all from 2025 and the others are almost all later, so this is tangled up with finding 1. Treat as a hypothesis.

Next test: twins. Same zoom file posted with and without (a) a question caption held on screen, (b) an end card that pays off the title, (c) a climbing counter (zoom depth, "x smaller than an atom"). Our `on_screen_text` column already exists. We have one video with it.

### 4. They get about 15 to 20 times more comments per view than we do

Theirs: 0.9 to 1.4 comments per 1,000 views, 12 to 14 likes per 1,000. Ours: 6 comments on 95.7K views, 0.06 per 1,000.

Their titles and captions ask something answerable ("Which D fractals do you like?", "What should we name this?", "wrong answers only"). Ours describe the video. Our comment asks live in the description, which almost nobody opens on a Short.

Next test: move the ask into the title or onto the screen for one arm.

### 5. Do not open on black

Measured on the first frame:

| | top 16 | mid 10 | bottom 10 |
|---|---|---|---|
| share of frame that is black | 0.14 | 0.57 | 0.62 |
| brightness | 0.34 | 0.16 | 0.18 |
| saturation | 0.32 | 0.55 | 0.53 |

Their flops open on a small object in a black frame, or an empty black frame. Their hits open with the frame full.

On Jayce's hypothesis (brighter and more saturated holds viewers): brightness goes the right way here. Saturation goes the wrong way. Their top videos are the least saturated group (the 20.5M video is grey fog). Same era confound applies, and n is 36. It does not kill the hypothesis. It does say saturation alone is not what their hits had in common.

We are mostly fine on this already: our median `hook_black_frac` is 0.08. A few of ours go up to 0.73 and those are worth checking against their views.

### 6. Length: 14 to 26 seconds is flat, 27 and up falls off

Inside the volume era only (432 videos): median about 10K to 12K anywhere from 14 to 26 seconds, 4.2K at 27 to 35, 2.9K at 36 and up. No video over 36 seconds passed 10K. Rank correlation of length with views is -0.27.

Under 14 seconds they only have 8 videos, so no read. On our channel 9 seconds beats 14 to 27.

What it means: the two 60-second tests will probably lose. Still worth running, they are already rendered. Do not add more long ones until they report.

### 7. Titles: numbers and longer titles do better, jargon does worse

Inside the volume era:

- Number in the title: median 13.4K against 8.4K (n=113). Matches our own early signal.
- Longer titles: rank correlation 0.33, the strongest single feature.
- Math terms in the title (Julia, attractor, z^, Minkowski): 6.6K against 9.4K (n=18).
- Scale claims (universe, infinite, bigger than space): 7.4K against 9.7K (n=57). It worked in 2025 and wore out.
- `#shorts` tag: 10.3K against 8.3K. Small.
- Long descriptions and keyword lists: negative. Probably a date effect, they added them late.
- Question marks, skull emoji, emoji count: nothing.

Dates drive a lot of this. Treat only the number and jargon rows as worth a test.

### 8. Things that looked like they might matter and do not

- Square against vertical: no difference (10.0K against 7.9K median, same 90th percentile). Most of their hits are square with black bars, so filling the screen is not required.
- 60 fps against 30 fps: no difference.
- 4K uploads: their 20.5M video is 2160p, their 1.86M video is 1440p. No pattern.

## What I got wrong on the first pass

On Nov 28 I said their 3D work "costs more and performs worse" than a 2D zoom. That was from their latest 40 only. Across all 478, 3D and 2D are even (7 and 7 in the top 16), and their biggest video by 5x is 3D. What separates their hits is the game framing and captions, not the dimension.

## Limits

- One channel. Their audience, age and subscriber base are not ours. Nothing here goes into `model/analyze.py`.
- Public numbers only: no retention, no stayed-to-watch, no traffic source.
- Lifetime views at very different ages (some videos are 20 months old, some 3 days). Most views on a Short land in the first days, so this matters mainly for the Nov 2026 rows.
- The frame sample is 40 videos, picked by views, and the on-screen coding is one pass by eye from 8 small frames per video. Sound was not captured at all, and their top 3 include a song meme, so sound is a known blind spot.
- The channel tab showed 478 Shorts. Anything they deleted or made private is missing.
