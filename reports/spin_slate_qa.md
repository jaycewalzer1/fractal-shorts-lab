# Spin slate QA (2026-11-28)

The `qa` worker checked the 17 finals in `rendered/final/` cold, against swarm_prompt.md sections 2, 4 and 6 and two later rules from Jayce. The first rule bans arp, pulse, pad and sfx audio. Glass is the default. sp09a/b and fp01-03 are audio exceptions, so their audio is reported but not failed. The second rule bans metronome-like regular ticks.

How each number was measured:
- **Format:** ffprobe.
- **Loudness:** `ebur128=peak=sample+true` for LUFS and sample/true peak, cross-checked with `astats`.
- **Picture features:** `features.extract.measure()`, imported directly so that `data/features.csv` was not touched.
- **Twin seams:** read from `data/features.csv`.
- **Caption:** frame one rendered at full resolution with the bottom 22% and right 14% masked. The masked frames are in `/private/tmp/claude-501/qa/<id>_f0_masked.png` and 360 px copies are in `<id>_f0_360.png`. All 17 were looked at, along with the 17 six-frame sheets.
- **Ticks:** spectral-flux onsets. For each video the report gives the longest run of equal gaps, where two neighbouring gaps differ by less than 10%.

My re-measured features match `plan/new_rows/finish_features.csv` within 0.002 for all 17 videos.

## Results

Key: P = pass, F = fail, W = passes the written check but needs a look, n/a = check does not apply.

| id | fmt 1080x1920/30/h264+aac | len s | sample / true peak dBFS | LUFS | audio | hook_black | worst_black_s | caption f0 / 360px / safe | seam (twin) | title len, ?/#, 3 tags | brand/game | spec/row/feat | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| sp01 | P | 9.0 P | -2.0 / -1.9 P | -13.9 | glass + alarm cue, no ticks P | 0.000 P | 0.090 P | P / P / P | 0.204 (z102 0.279) P | 48 P | P | P | **PASS** |
| sp02 | P | 9.0 P | -1.9 / -1.9 P | -14.2 | glass + seam tap P | 0.000 P | 0.002 P | P / P / P | 0.058 (y302 0.140) P | 38 P | P | P (row audio_style stale) | **PASS** |
| sp03 | P | 9.0 P | -2.0 / -1.9 P | -14.0 | glass + ding P | 0.000 P | 0.235 P | P / P / P | 0.295 (z111 0.315) P | 46 P | P | P | **PASS** |
| sp04 | P | 9.0 P | -1.9 / -1.9 P | -14.1 | glass + low-power cue P | 0.000 P | 0.059 P | P / P / P | 0.179 (n507 0.343) P | 44 P | P | P | **PASS** |
| sp05a | P | 15.0 P | -2.0 / -1.9 P | -14.1 | glass P | 0.000 P | 0.000 P | P / P / P | 0.156 (s403 0.295) P | 53 P | P | P | **PASS** |
| sp06 | P | 9.0 P | -2.0 / -2.0 P | -14.0 | glass + X sting P | 0.000 P | 0.000 P | P / P / P (right edge x=925, limit 928) | 0.071 (n501 0.165) P | 36 P | P | P | **PASS** |
| sp07 | P | 9.0 P | -1.7 / -1.2 P | -13.9 | glass + shutter P | 0.100 P | 0.106 P | P / P / P | 0.165 (n505 0.142), not a loop: n/a | 49 P | P | P | **PASS** |
| sp08a | P | 9.0 P | -2.0 / -2.0 P | -14.0 | glass P | 0.000 P | 0.000 P | P / P / P | 0.263 (y305 0.287) P | 49 P | P (US flag = palette, allowed) | P | **PASS** |
| sp09a | P (stereo 44.1k) | 12.0 P | -3.3 / -3.3 P | -19.9 | orbit sonification (exception) | 0.000 P | 0.000 P | P / P / P | 0.006, no twin: n/a | 40 P | P | P | **PASS** |
| sp09b | P (stereo 44.1k) | 12.0 P | -1.6 / -1.6 P | **-3.6** | orbit sonification (exception), hard-limited | 0.000 P | 0.000 P | P / P / P | 0.007, no twin: n/a | 33 P | P | P | **PASS, W loudness** |
| sp10 | P | 9.0 P | -2.0 / -2.0 P | -14.1 | glass P | 0.000 P | 0.000 P | P / P / P | 0.143 (z113 0.258), not a loop: n/a | 56 P | P | P | **PASS, W top band** |
| sp11 | P | 12.8 P | -2.0 / -1.9 P | -14.0 | glass P | 0.000 P | 0.000 P | P / P / P | **0.198 (s406 0.149) F** | 28 P | P | P | **FAIL** |
| sp12 | P | 9.5 P | -2.0 / -2.0 P | -14.0 | glass P | 0.096 P | 0.620 (ends dark, allowed) P | P / P / P | **0.584 (n506 0.390) F** | 23 P | P | P (row audio_style stale) | **FAIL** |
| sp13 | P | 9.0 P | -2.0 / -2.0 P | -14.0 | glass + land sting P | 0.000 P | 0.222 P | P / P / P | 0.239 (h04 not in features.csv; re-render h04r 0.274) W | 52 P | P | P | **PASS, W twin** |
| fp01 | P (stereo 44.1k) | 12.0 P | -2.7 / -1.6 P | -21.9 | 3D ambience (exception): footsteps ~0.55 s apart | 0.000 P | 0.000 P | P / P / P | 0.347, no twin: n/a | 46 P | P | P | **PASS, W footsteps** |
| fp02 | P (stereo 44.1k) | 12.0 P | -3.3 / -3.1 P | -26.3 | 3D ambience (exception) | 0.000 P | 0.000 P | P / P / P | 0.048, no twin: n/a | 46 P | P (own block world and HUD, no game names) | P | **PASS** |
| fp03 | P (stereo 48k) | 12.0 P | -3.4 / -3.4 P | -14.6 | 3D ambience (exception) | 0.000 P | 0.000 P | P / P / P | 0.466, no twin: n/a | 43 P | P | P | **PASS** |

These hold for all 17 videos:
- **Title:** every title has a "?", is 23 to 56 characters, has 3 hashtags in the spec's `hashtags` field, and has no em or en dash.
- **Description and caption:** no description carries hashtags (count 0 in all 17). No caption or description has an em dash. Captions run 2 to 5 words. Nothing reads like an ad.
- **Brand grep:** I grepped every spec, every `plan/new_rows/*.csv` and `plan/words.csv` for minecraft, backrooms, roblox, fortnite, nintendo, mario, pokemon, apple, iphone, tiktok, youtube, netflix, disney, samsung, android, lego, zelda, portal, half-life and steam. There were 0 hits. The sheets show no third-party logos or HUD clones. The HUDs are thin white mono line art.
- **Caption box:** found by measuring the white plate in frame one. The rightmost edge in the set is x=927, against a limit of x=928.8 (86% of 1080). No caption pixel falls in the bottom 22%.

## Failures

1. **sp11, loop seam worse than its twin.**
   - Measured: loop_seam_diff 0.198. Twin s406 is 0.149, so the seam is 0.049 worse. The row logs this as an `exact` loop with variant C.
   - Fix: cut the last frame back to one that matches frame one, or run loop variant E with a seam morph, as done on sp04. That took sp04 from n507's 0.343 to 0.179.
   - The off-page payoff in the last frame (the wood desk) is probably what costs the seam. A short cross-fade from the desk back to the paper over the last 3 to 5 frames should bring it under 0.149.
2. **sp12, loop seam worse than its twin.**
   - Measured: loop_seam_diff 0.584. Twin n506 is 0.390.
   - The row calls it `flash_loop`. notes/loops.md expects the seam to be about 0.23 because of the intended flash, but it measures 0.584. The last frame is almost all dark (worst black second 0.62, which is allowed only because the concept ends dark), and frame one is bright blue.
   - Fix, either of:
     - Raise the end of the brightness pulse so it lands on frame one's levels before the cut.
     - Lead says the dark-to-bright cut is the payoff and waives the seam check for sp12. If so, write that down.

## Warnings (written checks pass, worth a look before Jayce sees them)

- **sp09b loudness.**
  - Integrated -3.6 LUFS, steady from 0 to 12 s (-3.5 in every 3 s window). sp09a is -19.9 LUFS and the glass finals are -14.
  - 15% of samples sit within 10% of the peak, so it is hard-limited, close to a square wave. The sample peak of -1.6 passes, but this is 10 dB louder than anything else on the channel.
  - The concept note says "keep peak level sane". Fix: re-master to -14 LUFS.
- **fp01 footsteps.**
  - Onsets land at 1.32, 1.96, 2.52, 3.04, 3.59 and 4.18 s: four near-equal gaps of about 0.55 s, then slowing.
  - The 3D ambience is a known exception, but this is the closest thing to a regular tick in the slate. No 2D spin has more than one or two equal gaps in a row.
  - Jayce should hear it. Fix if he objects: jitter the step times by ±15% or drop footsteps (`"footsteps": false`, as fp02/fp03 already have).
- **sp13 twin seam.**
  - h04 has no row in `data/features.csv` and its file is not on disk.
  - I measured the worktree re-render `.claude/worktrees/agent-aa241c2bbff553910/out/finish/h04r_twin.mp4` as a proxy: seam 0.274, against sp13's 0.239, so it passes on the proxy.
  - Fix: add an h04 row to features.csv (from the original download, if there is one).
- **sp10 top band.**
  - The "1978 / ESCAPE TIME PLOT" header sits at y≈40-105 px, inside the top 7% band that `render/post.py` SAFE also keeps clear for Shorts' search and camera icons.
  - The caption itself is fine. The ASCII panel runs edge to edge, including the right 14%, but it is picture, not caption.
  - Not part of the written check. Fix if wanted: move the header down about 100 px.
- **sp08a end frame.** The flag badge on the last frame reaches about x=955, into the right 14%. It is a graphic, not text, so not a fail.
- **Stale row audio_style.**
  - The final probes say `asmr_glass` for all 14 2D spins, but `plan/new_rows/*.csv` still says riser for most of them, `pad` for sp02 and `pulse` for sp12. Both of those are banned names.
  - Fix: update `audio_style` to `asmr_glass` in overlay.csv and looks.csv before the merge into data/videos.csv.
- **Same glass phrase reused.**
  - The glass taps land at nearly the same times in sp02, sp03, sp04, sp06, sp08a, sp10 and sp12 (about 1.0, 1.3, 1.9-2.0, 3.1-3.3, 4.8-5.1 s), and sp05a and sp11 are close.
  - They look like the same seed, which is not regular ticking. They will sound alike if they post near each other.
  - Fix: vary `audio_seed` per video.
- **fp01 and fp02 are quiet.** They measure -21.9 and -26.3 LUFS. They pass, but are much quieter than the -14 LUFS finals.
- **Payoff cues are mixed on top of glass** in sp01 (alarm), sp03 (ding), sp04 (low power), sp06 (X), sp07 (shutter) and sp13 (land) at -5 dB. These are one-shot payoff sounds from the spec, not the banned `sfx` bed style. sp01's alarm is 5 beeps about 0.2 s apart around 7.2-7.9 s, too short to read as a metronome.

Not checked: Studio (out of scope), and whether the numbers drawn on screen are true. Examples are sp13's x9,580,000,000 and sp03's B4,000,000,000.
