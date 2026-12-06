# t08: Mandelbrot zoom: 9.6 billion x in 8 seconds

Full decomposition of one video. Built by `python3 tools/decompose.py t08`. The same command works on any folder in `videos/` that has a `video.mp4`.

## What is in this folder

| file | what it is |
|---|---|
| `video.mp4` | the file that was uploaded |
| `meta.json` | YouTube link, title, description, hashtags, results, retention curve, our knobs, measured features |
| `frames/` | one frame per second plus the last frame |
| `sheet.jpg` | those frames side by side (last tile = last frame, compare with the first for the loop) |
| `series.csv` | 10 rows a second of picture, sound and retention numbers |
| `timeline.png` | the series on one time axis |
| `decomposition.md` | this page |

## 1. From the YouTube link

- Link: https://www.youtube.com/shorts/c9JXzSa2JCc
- Title: Mandelbrot zoom: 9.6 billion x in 8 seconds
- Description: Mandelbrot zoom, 9.6 billion x in 8 seconds. Where should the next zoom go? Comment a spot and I'll render it. #mandelbrot #fractal #math #shorts
- Hashtags: #mandelbrot #fractal #math #shorts (4)
- Posted: 2026-11-30 18:30 ET (2026-11-30 15:30 PT), 8 s
- Picture key: `mandelbrot 9.6 billion`, use number 2 of that picture. Formula posts in the 72 h before it: 4.

## 2. What it got

As of 2026-12-06 11:13 PT. Percentile is against the 47 public Shorts (100 = best).

| metric | value | percentile |
|---|---|---|
| views | 30,951 | 87 |
| likes | 92 | 83 |
| comments | 0 | 72 |
| shares | 3 | 95 |
| subscribers gained | 11 | 88 |
| stayed to watch % | 36.5 | 45 |
| average seconds watched | 12 | 31 |
| average % viewed | 139.9 | 57 |

Per 1,000 views: 3.0 likes, 0.10 shares, 0.36 subscribers, 0.00 comments.

### Retention

Studio's audience-retention curve, 100 points across the video. Over 100% means the average viewer saw that moment more than once.

| moment | retention % |
|---|---|
| first frame | 131 |
| peak | 212 |
| 25% in | 176 |
| halfway | 152 |
| 75% in | 125 |
| last frame | 92 |

The curve falls about 14 points a second with no cliff until 88% of the way through (7.0 s), where it steps down 18 points: that step is the loop seam, where a share of viewers leave instead of going round again.

## 3. What we set (knobs)

| knob | value |
|---|---|
| format | zoom |
| arm | formula |
| set | mandelbrot |
| region | seahorse |
| palette | rainbow |
| saturation | 1.0 |
| hue_shift | 0.0 |
| duration_s | 8 |
| loop_type | mini_match |
| audio | synth_riser |
| audio_style | riser |
| title_style | number_time |
| cta | comment_where |
| resolution | 1080x1920 |
| slot | 15:30 |
| twin_of | z101 |
| twin_kind | length |
| notes | under-10 s test of z101's pinned picture (spec specs/t08.json); Jayce 2026-11-30 | rebalance 2026-11-30: swapped with sc01 to get the 15:30 slot |

Render spec: `spec.json` in this folder.

## 4. What is actually on screen and in the sound (measured)

From `tools/extract.py` on the file. Percentile is against the 107 videos in `data/features.csv`.

| feature | value | percentile | what it is for |
|---|---|---|---|
| dur_s | 8 | 35 |  |
| hook_black_frac | 0.425 | 89 | black in the first second (swipe risk) |
| hook_saturation | 0.458 | 26 | colour in the first second |
| hook_brightness | 0.26 | 21 | brightness in the first second |
| hook_motion | 0.0962 | 72 | movement in the first second |
| hook_detail | 0.0326 | 36 | busyness in the first second |
| hold_black_frac_mean | 0.09 | 57 | black across the video |
| hold_worst_black_second | 0.5 | 64 | blackest single second (a place to leave) |
| hold_motion_mean | 0.0594 | 25 | average movement |
| hold_motion_cv | 0.404 | 73 | how uneven the movement is |
| hold_color_change | 0.0216 | 73 | how much the colours shift |
| loop_seam_diff | 0.278 | 77 | first frame vs last frame (0 = perfect loop) |
| loop_end_black_center | 0.313 | 75 | black in the centre at the end |
| loops_in_typical_attention | 1.75 | 76 | loops that fit in 14 s of attention |
| look_saturation | 0.414 | 21 | overall saturation |
| look_brightness | 0.388 | 49 | overall brightness |
| look_colorfulness | 0.356 | 50 | overall colourfulness |
| look_detail | 0.0509 | 21 | overall busyness |
| audio_rms | 0.325 | 88 | loudness |
| audio_onsets_per_s | 0 | 40 | hits per second (0 = no beat) |
| audio_dynamics | 1.86 | 42 | loud end vs quiet start |
| audio_centroid_hz | 1.59e+03 | 77 | brightness of the sound |

## 5. Second by second

![frames](sheet.jpg)

![timeline](timeline.png)

| second | brightness | saturation | motion | black share | loudness | retention % |
|---|---|---|---|---|---|---|
| 0 | 0.31 | 0.46 | 0.111 | 0.43 | 0.328 | 199 |
| 1 | 0.28 | 0.31 | 0.150 | 0.28 | 0.330 | 186 |
| 2 | 0.40 | 0.49 | 0.112 | 0.00 | 0.330 | 169 |
| 3 | 0.42 | 0.37 | 0.108 | 0.00 | 0.330 | 159 |
| 4 | 0.45 | 0.41 | 0.135 | 0.00 | 0.329 | 144 |
| 5 | 0.46 | 0.47 | 0.121 | 0.00 | 0.326 | 130 |
| 6 | 0.42 | 0.40 | 0.121 | 0.00 | 0.320 | 120 |
| 7 | 0.40 | 0.41 | 0.128 | 0.02 | 0.310 | 96 |

Loop seam (mean pixel difference, first frame against last): 0.278.

## 6. Reading (written by hand, 2026-12-06)

**What the viewer sees.** Second 0: the whole Mandelbrot set, yellow-green field, instantly recognisable. Second 1: the zoom passes a black bulb that fills the right third of the frame. Seconds 2 to 6: wall-to-wall rainbow spirals, no black at all, steady motion. Second 7 to 8: lands on a centred mini-set. Sound is one riser at constant loudness with no beat.

**What worked.**
- Speed: 34 doublings in 8 s (4.25 a second). There is no second where nothing changes; the lowest motion second is still 0.108.
- The payoff is centred and arrives in the last second, so the curve has no cliff before 7.0 s.
- The average viewer saw the opening 2.1 times and the ending 0.9 times: most of the "140% viewed" is people going round once more.

**What cost it.**
- 43% of the first second is black (89th percentile for black in the hook) and the first two seconds are the dimmest of the video. Stayed-to-watch was 36.5%, mid-table. This is the one place the picture is weaker than the channel.
- The loop is a shape match only. First frame is a yellow-green whole set, last frame a rainbow mini-set (seam difference 0.278, 77th percentile, lower is better). Retention steps down 18 points at the seam.
- It was the second use of this target, 48 hours after the first. It got 31.0K against the first one's 45.0K, and the third use got 1.1K (STALL.md).

**What to carry into the next video.** Same speed, same centred ending, same title form. Route the first two seconds past colour instead of past a black bulb, and colour the ending to match the opening so the seam is a true loop. Never on this target again.
