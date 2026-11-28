# Report (2026-11-27)

Zoom videos with data: **9**. Treat everything below as a hint, not a result, until a level has 5+ videos.

## Leaderboard

| video | views | % viewed | stayed | subs | age (d) |
|---|---|---|---|---|---|
| Mandelbrot zoom in 9 seconds | 49,825 | 146.7 | 27.5 | 23.0 | 2.8 |
| Mandelbrot zoom, seahorse valley | 11,249 | 87.0 | 41.6 | 6.0 | 2.0 |
| Mandelbrot zoom: 34 billion x in 9 seconds | 11,054 | 140.6 | 45.7 | 1.0 | 1.8 |
| Mandelbrot zoom, smaller than an atom in 9 seconds | 6,640 | 140.3 | 50.4 | 1.0 | 1.0 |
| Can you spot where this Mandelbrot zoom loops? | 5,729 | 124.6 | 47.2 | 1.0 | 0.8 |
| Mandelbrot zoom, double spiral | 4,732 | 75.7 | 46.5 | 6.0 | 9.4 |
| Mandelbrot zoom, wait for the tiny one | 3,790 | 112.2 | 47.5 | 2.0 | 3.0 |
| v03 elephant 13s | 2,672 | 117.1 | 52.7 | 3.0 | 3.9 |
| Mandelbrot zoom that loops forever | 2,446 | nan | 41.0 | nan | 3.8 |

## By feature (shrunk toward the average; `vs_avg` is the multiplier on views)

### region

| level | n | median views | % viewed | stayed | vs avg |
|---|---|---|---|---|---|
| seahorse | 3 | 11,249 | 124.8 | 38.3 | 1.53x |
| double_spiral | 1 | 4,732 | 75.7 | 46.5 | 0.87x |
| elephant | 1 | 2,672 | 117.1 | 52.7 | 0.76x |
| spiral | 1 | 2,446 | nan | 41.0 | 0.74x |

### palette

| level | n | median views | % viewed | stayed | vs avg |
|---|---|---|---|---|---|
| rainbow | 2 | 30,439 | 143.6 | 36.6 | 1.56x |
| blue_gold | 1 | 6,640 | 140.3 | 50.4 | 1.12x |

### title_style

| level | n | median views | % viewed | stayed | vs avg |
|---|---|---|---|---|---|
| time_promise | 1 | 49,825 | 146.7 | 27.5 | 1.57x |
| number_time | 1 | 11,054 | 140.6 | 45.7 | 1.11x |
| plain | 2 | 7,990 | 81.4 | 44.0 | 0.96x |
| curiosity | 2 | 5,215 | 126.2 | 49.0 | 0.94x |
| rewatch | 2 | 4,087 | 124.6 | 44.1 | 0.89x |
| none | 1 | 2,672 | 117.1 | 52.7 | 0.76x |

### cta

| level | n | median views | % viewed | stayed | vs avg |
|---|---|---|---|---|---|
| loops+comment_where | 1 | 5,729 | 124.6 | 47.2 | 1.16x |
| palette_vote+send | 1 | 6,640 | 140.3 | 50.4 | 1.12x |
| comment_where+send | 1 | 11,054 | 140.6 | 45.7 | 1.11x |
| none | 6 | 4,261 | 107.7 | 42.8 | 0.85x |

### hashtags

| level | n | median views | % viewed | stayed | vs avg |
|---|---|---|---|---|---|
| #mandelbrot #fractal #math #shorts | 3 | 6,640 | 135.2 | 47.8 | 1.28x |
| #fractal #math #shorts | 5 | 4,732 | 105.4 | 40.8 | 0.95x |

### slot

| level | n | median views | % viewed | stayed | vs avg |
|---|---|---|---|---|---|
| Z2 | 4 | 8,391 | 137.3 | 40.4 | 1.26x |
| Z1 | 3 | 6,640 | 113.2 | 46.5 | 1.00x |
| off-slot | 1 | 2,672 | 117.1 | 52.7 | 0.76x |

### on_screen_text

| level | n | median views | % viewed | stayed | vs avg |
|---|---|---|---|---|---|
| no | 8 | 6,184 | 118.9 | 44.1 | 1.07x |
| yes | 1 | 3,790 | 112.2 | 47.5 | 0.83x |

## Numeric knobs (Spearman rank correlation with score)

| knob | n | rho | read |
|---|---|---|---|
| duration_s | 9 | -0.67 | moderate, small n |
| loops_in_14s | 9 | +0.67 | moderate, small n |
| title_len | 9 | +0.32 | weak, small n |
| title_has_number | 9 | +0.35 | weak, small n |
| title_has_time | 9 | +0.64 | moderate, small n |
| n_hashtags | 9 | +0.61 | moderate, small n |
| asks_comment | 9 | +0.55 | moderate, small n |
| asks_share | 9 | +0.31 | weak, small n |
| post_hour | 9 | +0.25 | weak, small n |
| posts_same_day | 9 | +0.14 | weak, small n |
| pct_viewed | 8 | +0.69 | moderate, small n |
| stayed_pct | 9 | -0.20 | weak, small n |

No data yet for: speed_dbl_per_s, depth_doublings, pitch_semitones, saturation, hue_shift, weekend, hook_black_frac, hook_saturation, hook_brightness, hook_motion, hook_detail, hold_black_frac_mean, hold_worst_black_second, hold_motion_mean, hold_motion_cv, hold_color_change, loop_seam_diff, loop_end_black_center, look_saturation, look_brightness, look_colorfulness, look_detail, look_vivid, hook_vivid, audio_rms, audio_centroid_hz, audio_onsets_per_s, audio_dynamics.

## Feature vs signal (rank correlation; only shown at n >= 6)

| feature | vs stayed | vs % viewed | n |
|---|---|---|---|
| duration_s | +0.03 | -0.93 | 8 |
| loops_in_14s | -0.03 | +0.93 | 8 |
| title_len | +0.17 | +0.21 | 8 |
| title_has_number | +0.11 | +0.76 | 8 |
| title_has_time | -0.28 | +0.85 | 8 |
| n_hashtags | -0.09 | +0.44 | 8 |
| asks_comment | +0.17 | +0.51 | 8 |
| asks_share | +0.13 | +0.50 | 8 |
| post_hour | -0.25 | +0.80 | 8 |
| posts_same_day | +0.08 | +0.58 | 8 |

## Sanity check

Leave-one-out error of a 3-feature ridge model (duration, rainbow, time in title): **0.41** log10 views vs **0.45** for just predicting the average. The model does NOT clearly beat the average, so do not trust model-picked settings yet; keep exploring.
