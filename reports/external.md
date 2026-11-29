# External bucket: what other fractal channels' numbers say

Built by `model/external.py` from `data/external/`. 478 Shorts from 1 channel(s), public stats as of 2026-11-28. Views are lifetime views at that date.

Read `notes/external_findings.md` for what this means and what to test. This file is only the numbers.

## Scale check against our own videos

Ours (latest snapshot, 9 videos with 500+ views): median 5,729, max 49,825.
Theirs, all 478: median 10,671, max 20,459,402.
Theirs, last 60 posted: median 3,755.

## Two eras

| era              |   n |   median_views |   p90_views |   max_views |
|:-----------------|----:|---------------:|------------:|------------:|
| 2025_low_cadence |  46 |         216487 |     1373820 |    20459402 |
| volume_era       | 432 |           9209 |       27683 |      394425 |

## By month (posting rate against views per video)

| month   |   posted |   median_views |   max_views |   median_len_s |
|:--------|---------:|---------------:|------------:|---------------:|
| 2025-03 |        4 |         428504 |     1863181 |             16 |
| 2025-04 |        7 |         174818 |     3622463 |             16 |
| 2025-05 |        1 |         160740 |      160740 |             18 |
| 2025-06 |        1 |        2613088 |     2613088 |             15 |
| 2025-07 |        8 |         225757 |      378491 |             16 |
| 2025-08 |       11 |         423252 |    20459402 |             16 |
| 2025-09 |        4 |         198234 |      358991 |             22 |
| 2025-10 |        3 |         159414 |      265745 |             17 |
| 2025-11 |        7 |         118826 |      567207 |             17 |
| 2025-12 |       79 |          11594 |       70550 |             20 |
| 2026-01 |       96 |           9577 |       39663 |             19 |
| 2026-02 |       80 |          23554 |      394425 |             19 |
| 2026-03 |       87 |           7932 |       40493 |             19 |
| 2026-04 |       22 |           6931 |       10645 |             20 |
| 2026-06 |        4 |           2825 |        3015 |             26 |
| 2026-07 |       41 |           3368 |        5659 |             30 |
| 2026-08 |       14 |           7462 |       12628 |             22 |
| 2026-11 |        9 |           2393 |       10182 |             30 |

## Inside the volume era only (Dec 2025 on), so era does not drive the comparison

### Length

| len_bucket   |   n |   median_views |   p90_views |   max_views |
|:-------------|----:|---------------:|------------:|------------:|
| <=13         |   8 |           6128 |       19013 |       20313 |
| 14-17        |  95 |          12375 |       28759 |       41878 |
| 18-21        | 189 |          10457 |       27749 |       70550 |
| 22-26        |  85 |          10085 |       27936 |      394425 |
| 27-35        |  37 |           4196 |       20357 |       84443 |
| 36+          |  18 |           2901 |        4567 |        9177 |

### Frame shape

| aspect   |   n |   median_views |   p90_views |   max_views |
|:---------|----:|---------------:|------------:|------------:|
| square   | 328 |           9996 |       27671 |       70550 |
| vertical | 104 |           7874 |       27606 |      394425 |

### Title features (rank correlation with views, and median views with and without)

| feature           |   spearman |   n_with |   median_with |   median_without |
|:------------------|-----------:|---------:|--------------:|-----------------:|
| title_words       |       0.33 |          |               |                  |
| posts_same_day    |       0.24 |          |               |                  |
| t_number          |       0.15 |      113 |         13428 |             8421 |
| has_shorts_tag    |       0.13 |      236 |         10306 |             8317 |
| t_meme_relatable  |       0.1  |       87 |         11191 |             8851 |
| t_mandelbrot      |       0.09 |       61 |         11191 |             9163 |
| t_first_person    |       0.07 |       89 |         10645 |             8939 |
| t_series_day_part |       0.06 |       15 |         13721 |             9169 |
| t_second_person   |       0.05 |       83 |         10770 |             9151 |
| t_poetic          |       0.05 |       35 |         14072 |             9151 |
| t_3d              |       0.04 |      117 |         10085 |             9151 |
| t_skull           |       0.04 |       39 |         12539 |             9163 |
| n_emoji           |       0.03 |          |               |                  |
| t_liminal_horror  |       0.03 |       25 |         10085 |             9199 |
| t_question        |       0.02 |      105 |          9151 |             9393 |
| t_ask_viewer      |      -0    |       30 |          9739 |             9188 |
| t_why_warning     |      -0.06 |       17 |          6769 |             9246 |
| t_math_term       |      -0.08 |       18 |          6585 |             9418 |
| t_pov             |      -0.11 |        9 |          6523 |             9393 |
| t_scale_claim     |      -0.11 |       57 |          7391 |             9721 |
| n_hashtags        |      -0.14 |          |               |                  |
| desc_len          |      -0.16 |          |               |                  |
| n_keywords        |      -0.22 |          |               |                  |
| duration_s        |      -0.27 |          |               |                  |

With 432 videos a rank correlation needs to be about 0.1 in size to be distinguishable from zero, and many features move together with posting date.

## Their own remakes of their hits

| remake                                              | original                                         |   original_views | remake_date   |   remake_views | remake_as_pct   |
|:----------------------------------------------------|:-------------------------------------------------|-----------------:|:--------------|---------------:|:----------------|
| same series: never touch strange fractal structures | This is why you don’t go deep in a 3D fractal 💀  |         20459402 | 2025-09-09    |         358991 | 1.75%           |
| pt. 2                                               | This is why you don’t go deep in a 3D fractal 💀  |         20459402 | 2025-09-05    |         255781 | 1.25%           |
| song meme remake                                    | Everyone in 2022 when this song dropped 😭🔥 #shor |          2613088 | 2025-07-07    |         112626 | 4.31%           |
| eye/FPS challenge remake                            | Try not to Hallucinate Challenge 👀🩸 #shorts #fra |          3622463 | 2025-04-13    |          86261 | 2.38%           |
| universe-scale zoom remake                          | The universe is over 10⁻¹⁰⁰⁰⁰ times smaller than |          1785352 | 2025-12-04    |          13367 | 0.75%           |
| same cube fly-in, no game HUD, black background     | This is why you don’t go deep in a 3D fractal 💀  |         20459402 | 2025-12-30    |           6628 | 0.03%           |

## Measured from frames (sample of 40: top 16 by views, 10 mid, 10 lowest older than a month, 5 from Jayce's history)

Medians per group. Eight frames per video (0 s, 0.5 s, 1 s, then 15/35/60/85% and the last frame) at 96 px. `open_*` is the first frame, `hook_*` the first second, `look_*` all eight. Same definitions of saturation, brightness and black fraction as `features/extract.py`, but far fewer frames, so compare groups here, not against `data/features.csv`.

|                |      bot |     hist |       mid |        top |
|:---------------|---------:|---------:|----------:|-----------:|
| views          | 2417.5   | 5950     | 10186.5   | 576528     |
| duration_s     |   38.05  |   20.89  |    19.39  |     19.67  |
| open_black     |    0.622 |    0.197 |     0.566 |      0.141 |
| open_bright    |    0.184 |    0.5   |     0.156 |      0.339 |
| open_sat       |    0.53  |    0.334 |     0.551 |      0.324 |
| hook_black     |    0.339 |    0.186 |     0.545 |      0.167 |
| hook_bright    |    0.312 |    0.477 |     0.194 |      0.389 |
| hook_sat       |    0.589 |    0.35  |     0.506 |      0.272 |
| hook_motion    |    0.195 |    0.088 |     0.062 |      0.14  |
| look_sat       |    0.562 |    0.516 |     0.544 |      0.427 |
| look_bright    |    0.265 |    0.414 |     0.312 |      0.36  |
| black_mean     |    0.399 |    0.24  |     0.316 |      0.259 |
| loop_seam_diff |    0.172 |    0.209 |     0.15  |      0.319 |

## What is on screen (coded by eye from the same 40)

### view_mode

| view_mode         |   bot |   hist |   mid |   top |
|:------------------|------:|-------:|------:|------:|
| first_person_game |     0 |      0 |     0 |     5 |
| flythrough_3d     |     1 |      0 |     2 |     2 |
| multi_scene       |     3 |      0 |     0 |     1 |
| object_on_black   |     1 |      3 |     4 |     0 |
| particle_sim      |     3 |      1 |     1 |     0 |
| pattern_static    |     1 |      0 |     0 |     0 |
| screen_recording  |     0 |      0 |     1 |     0 |
| split_compare     |     1 |      0 |     0 |     2 |
| zoom_2d           |     0 |      0 |     2 |     6 |

### caption

| caption     |   bot |   hist |   mid |   top |
|:------------|------:|-------:|------:|------:|
| caption     |     1 |      0 |     2 |     8 |
| none        |     2 |      3 |     0 |     4 |
| small_label |     7 |      1 |     8 |     3 |
| unclear     |     0 |      0 |     0 |     1 |

### opens_on

| opens_on     |   bot |   hist |   mid |   top |
|:-------------|------:|-------:|------:|------:|
| dark_tiny    |     2 |      1 |     2 |     0 |
| inside       |     5 |      0 |     3 |     8 |
| title_card   |     1 |      0 |     0 |     0 |
| whole_object |     2 |      3 |     5 |     8 |

### dim

| dim   |   bot |   hist |   mid |   top |
|:------|------:|-------:|------:|------:|
| 2d    |     4 |      1 |     5 |     7 |
| 3d    |     4 |      3 |     5 |     7 |
| mixed |     2 |      0 |     0 |     2 |

### payoff_end

| payoff_end   |   bot |   hist |   mid |   top |
|:-------------|------:|-------:|------:|------:|
| no           |    10 |      4 |    10 |    12 |
| yes          |     0 |      0 |     0 |     4 |
