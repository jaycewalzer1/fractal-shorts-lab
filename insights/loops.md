> Background note. Where it names `PLAYBOOK.md`, `model/`, `plan/` or `specs/`, those were folded into `OPTIMAL.md` and `insights/INSIGHTS.md` or removed on 2026-12-06.

> History (Nov 2026). The scripts and folders this page names (`run_hq.sh`, `rendered/`, `plan/`, `tools/finish.py`, `tools/loopc_*.py`) were removed on 2026-12-06; `render/loop.py` and the findings still stand. Files now live in `videos/<id>/video.mp4`.

# Seamless loops in the Shorts player (2026-11-28, `loop` worker, branch w/loop)

## The problem

The lead measured our public loops in the real Shorts player (desktop Chrome, requestVideoFrameCallback):
the last frame stays up 42-91 ms instead of 33, the player seeks to 0, then frame 0 stays up 83-258 ms
(about 225-258 ms at 720p for y301) before frame 1. So every wrap has a stop of about 4-8 frames even when
the loop is mathematically perfect. We cannot remove the decoder restart. This round does two things:
make the file as clean as possible, and shape the picture and sound around the seam so the stop is harder to see.

Code: `render/loop.py` (all of it), plus small hooks in `render/zoom.py`, `run_hq.sh` and `render/chunk.sh` (listed at the end).

## 1. File hygiene (on by default for loops: `loop: exact` and mini_match zooms)

What our files looked like before (old y302, 44.1 kHz, `-shortest`, 10 ms fades): ffprobe already reports
video 9.000, audio 9.000, container 9.000, because ffmpeg 9 writes an edit list that hides the AAC priming
(1024 samples) and the padding. So our files are **not** what makes the player's duration 9.021 / 4.041.
Without the edit list the audio packets run 21-40 ms past the video (389 packets x 1024 at 44.1 kHz = 9.032 s).
That is the same size as the player's overshoot, so the likely cause is YouTube's transcode, or a player that
ignores the edit list. We can't control either from our side, so we make our part exact and test alignment (A vs A0).

What hygiene does now:
- 48 kHz audio with exactly 1600 samples per video frame (288 frames -> 460800 samples, decoded count checked).
- No fade-to-silence at the ends. The old 10 ms fade-out and fade-in meant a dip to zero at every wrap.
- The audio wraps continuously. `pad` is periodic by construction. `riser` is rendered over two cycles and the
  start of the cycle is crossfaded (40 ms) with its natural continuation. Anything still discontinuous gets an
  8 ms correction. Measured after AAC: |sample0 - predicted next sample| is 0.24-1.1x an ordinary sample step.
- The frame count is rounded, not truncated (7.619 s gives 229 frames, not 228).
- No `-shortest` (both tracks are exact already). Frame 0 is an I/IDR frame (checked). There is no duplicate frame at the seam:
  the frame after the last is frame 0 (u = f/nf), and the measured wrap step looks like any other step (table below).
- The zoom speed is continuous across the wrap. zoom.py slows down on black keyframes, which made the speed a step function that
  can differ between the last and first segment (n507: first step 0.57x the last). For loops the weights are
  smoothed circularly and the first and last weights are equal (`periodic_seg`). Opt out with `loop_keep_weights`.
- `align_av: true` snaps the duration to whole 32-frame blocks (1.0667 s), where 30 fps and 1024-sample AAC frames
  line up exactly. 9.6 s = 288 frames = 450 AAC frames = 480 Opus 20 ms frames. 8.533 s would also align, but it is under the 9 s floor.

ffprobe of the deliverables (video / audio / container, decoded audio samples):

| file | video s | audio s | container s | audio packets | decoded samples | frame 0 |
|---|---|---|---|---|---|---|
| loopA0_y302 | 9.0000 | 9.0000 | 9.0000 | 423 | 432000 | I |
| loopA_y302 | 9.6000 | 9.6000 | 9.6000 | 451 | 460800 | I |
| loopB_y302 | 9.6000 | 9.6000 | 9.6000 | 451 | 460800 | I |
| loopC_y302 | 9.6000 | 9.6000 | 9.6000 | 451 | 460800 | I |
| loopD_y302 | 9.6000 | 9.6000 | 9.6000 | 451 | 460800 | I |
| loopE_y302 | 9.6000 | 9.6000 | 9.6000 | 451 | 460800 | I |

451 packets = 450 audio frames + 1 priming frame, so at 9.6 s nothing pads past the video even without the edit list.
A0 has 423 packets for 421.875 frames of audio, so a player or transcode that ignores the edit list sees 24 ms extra.
**The A vs A0 comparison in the real player is the test of whether alignment matters.**

## 2. Geometry

Seam continuity at full frame rate (`loop.py seam`). `seam_step_ratio` is |frame0 - last| over the mean of the
neighbouring frame steps (1.0 means the wrap looks like any other step). Flow is Farneback optical flow.

| video | loop | seam_step_ratio | flow across wrap / flow of neighbours |
|---|---|---|---|
| y302 (old render) | exact | 0.98 | 3.25 / 3.2-4.0 |
| s403 | exact | 0.97 | 9.6 / 7.5-10.1 |
| n501 | exact | 1.01 | 5.8 / 5.5-6.0 |
| n504r | exact | 1.00 | 2.35 / 2.37-2.42 |
| sp02 (overlay worker) | exact | 1.11 | 2.7 / 2.3-2.7 |
| sp05a | exact | 1.00 | 6.6 / 5.6-7.2 |
| z102 | mini_match | 3.29 | 12.1 / 2.2-18.1 |
| z111 | mini_match | 5.36 | 26.3 / 0.7-8.6 |
| n507 | mini_match | 2.17 | 13.8 / 0.9-7.2 |
| z111 + seam morph (new, 720p test) | mini_match | **0.87** | **0.72 / 0.57-0.92** |

- **Exact loops are already right geometrically**: the wrap is an ordinary step in both pixels and motion. All
  that is left for them is the player's hold.
- **mini_match cannot be fixed by refitting the end frame.** `loop.py mini` fits the complex scale and rotation
  of the mini-set end frame against the opening. Mask mismatch only moves 0.29->0.28 (z111), 0.24->0.23 (y305), 0.15->0.13
  (n507/s402), 0.07->0.06 (z102), 0.09->0.085 (s405). The colour mismatch stays about 0.25-0.36 (shifting the iteration offset
  gets 0.33->0.27 at best). Minis are not exact copies of the set.
- **Seam morph** (`loop.py morph`, new): over the last 0.5 s, dissolve each frame into the true view one cycle earlier
  on the same camera path (rendered directly, wider than frame 0). The last frame then becomes the real frame before frame 0.
  z111 wrap diff 0.305 -> 0.022, step ratio 5.4 -> 0.87, motion continuous. Cost: it reads as a visible 0.5 s
  dissolve from the busy mini neighbourhood to the plain opening (see `out/loop_preview/z111_morph_end.jpg`). So it trades
  a pop for a soft transition. It is not invisible. The other route is converting to `loop: exact` (z111 and y303 share the seed),
  which loses the "lands on a mini Mandelbrot" ending.

## 3. Seam strategies (variants of y302, Julia neon, riser audio)

All variants are 9.6 s and 288 frames (A0 is 9.0 s and 270 frames) with the hygiene above. Audio is `riser` everywhere (the lead banned `arp`, and `pad` was swapped
out for the one style with a track record).

| id | what |
|---|---|
| loopA0_y302 | constant speed, 9.0 s, not on the A/V grid |
| loopA_y302 | constant speed, 9.6 s, A/V aligned |
| loopB_y302 | ease: speed down to 30% over the last and first 0.25 s (raised cosine), loop still exact |
| loopC_y302 | strong ease: down to 15% over 0.5 s each side |
| loopD_y302 | constant speed + mallet hit at t=0 after a 0.15 s duck of the bed + white pulse 22% / 10% on frames 0-1 |
| loopE_y302 | "landing": ease to 10% over 0.4 s, the bed breathes out (duck to 45%), hit plus a softer 14% / 6% flash on frame 0 |

### Simulator (`loop.py sim`, `imgsim`, `sweep`)

This plays the frame sequence on the measured player timeline: the last frame held +1 or +2 frames, frame 0 held 3, 5 or 8 frames in total,
in two modes. In **pause** mode playback resumes at frame 1. In **catch-up** mode the clock kept running, so the player then shows the frame that is due, skipping some.
Speeds are in units of cruise speed per frame. `jerk` = sum of squared frame-to-frame speed changes around the wrap
(a dead stop and restart = 2; the measured pattern stops twice, on the last frame and on frame 0, so the floor is 4).
Total variation would not work as a score, because any path down to zero and back scores 2.

| variant | seam speed | pause jerk | pause max step | catch-up jerk | catch-up skip (frames) | pacing cost (rms speed dev.) | image jerk pause / catch-up |
|---|---|---|---|---|---|---|---|
| A0 | 1.00 | 4.24 | 1.04 | 100.6 | 7.1 | 0.01 | 4.70 / 6.94 |
| A | 1.00 | 4.23 | 1.04 | 100.4 | 7.1 | 0.01 | 4.62 / 6.84 |
| B | 0.32 | 0.65 | 0.38 | 39.6 | 4.4 | 0.10 | 3.64 / 5.27 |
| C | 0.15 | **0.25** | 0.19 | **9.6** | **2.1** | 0.17 | **3.05** / **4.38** |
| D | 1.00 | 4.31 | 1.06 | 96.2 | 7.0 | 0.01 | 6.83 / 8.36 |
| E | 0.11 | **0.24** | **0.15** | 12.2 | 2.4 | 0.16 | 4.94 / 6.35 |

Image jerk is the same score computed on the actual frames (mean |diff| between displayed frames, seam window over mid-video).
It counts the flash as motion, so D and E score worse there by construction. Whether a flash on the beat reads as
intended or as a glitch is a question for a person and the real player, not for this score. The `sweep` output
(`out/loop_preview/sweep.jsonl`) shows the trade-off: pause jerk falls fast down to about 0.5 s and 15%, then flattens,
while the pacing cost keeps rising. Past about 0.75 s the slow-down reads as a "breath" in every loop.

Alignment (A vs A0) makes no difference in the simulator. It can only show up in the real player's duration and last-frame hold.

### Previews (local only, out/ is not committed)

- `out/loop_preview/grid_hold.mp4`: all six side by side, 4 loops each, 60 fps, last frame +1 and frame 0 held 7
  frames (233 ms, the 720p y301 measurement), pause model.
- `out/loop_preview/loop<X>_y302_hold.mp4`: each one alone at 540x960 with its own audio, silent while frozen.
- `out/loop_preview/z111_plain_hygiene_720p.mp4` vs `z111_morph_720p.mp4`: the mini_match seam morph.

## 4. Deliverables (upload as PRIVATE tests)

`out/hq/loop<X>_y302.mp4`, 1080x1920, 30 fps, H.264 + AAC 48 kHz, split by `render/chunk.sh` into `out/chunks/`:

| id | bytes | md5 | parts |
|---|---|---|---|
| loopA0_y302 | 14584911 | b032aab22e1d9d169299efd1d9db35fe | 4 x 3500000 + 584911 |
| loopA_y302 | 15434601 | 211f42aaef90ad1247ee07b12b0377ce | 4 x 3500000 + 1434601 |
| loopB_y302 | 15339050 | 231e84e9b2a5f029a2ef8bcb0c0c8e95 | 4 x 3500000 + 1339050 |
| loopC_y302 | 15396039 | 6d408e2cba4c2d1e4960aa577c28fd2b | 4 x 3500000 + 1396039 |
| loopD_y302 | 15531131 | c3a0fb437b9b080a15064cb1a64a59b5 | 4 x 3500000 + 1531131 |
| loopE_y302 | 15467519 | c0fb7a24686b946377d4d1e28a31743d | 4 x 3500000 + 1467519 |

Specs: `specs/loop<X>_y302.json`. Metadata: `rendered/loop<X>_y302.json`. Rows: `plan/new_rows/loop.csv`.
How they were rendered: `run_hq.sh` (A0, A, B, C were rendered with pad audio, D and E with riser). After the arp ban the audio was rebuilt as riser
with `loop.py reaudio` (video stream copied untouched), then copied to out/hq and chunked again.

What to measure in round 2, per variant: reported duration, last-frame hold, frame-0 hold, and whether frame 1 comes
after the hold or frames get skipped. That last one tells pause from catch-up, and in catch-up mode the ease matters much more (skip 7.1 -> 2.1 frames).
Also the same at 1080p and 360p if the player lets you pick, and the phone app.

## 5. Recommendation (before the YouTube numbers)

1. **Hygiene on for every loop** (already the default in zoom.py on this branch). It costs nothing.
2. **Default seam ease for exact zooms: C (0.5 s to 15%).** It cuts the simulated pause jerk 17x (4.2 -> 0.25) and the
   catch-up skip 3.3x, for a gentle slow-down at the seam that reads as a breath. B is the fallback if C looks too slow.
3. **E for videos whose concept already has a beat at the seam** (bar snaps back, flash, hit): the hold lands on a hit.
   D (flash without the ease) scores no better than A on motion and should only win if people actually read the flash as intended.
4. **Alignment** (9.6 s style durations) only if A beats A0 in the real player.
5. **mini_match**: either convert to `loop: exact`, or use the seam morph if keeping the mini-set ending matters more than a 0.5 s dissolve.

## 6. Where it applies (kept queue + loop spins)

Gain = simulated pause jerk 4.2 -> about 0.25 and catch-up skip 7 -> 2 frames. The visible size of that skip scales with cruise
speed (doublings/s), so the fastest loops gain most. A re-render is needed in every case, since the seam ease changes the frames.

| id | format | loop | speed dbl/s | sound now | what applies | expected gain |
|---|---|---|---|---|---|---|
| y303d | zoom | exact | 4.99 | arp (banned) | hygiene + C, riser | high (fastest exact, 4 s: wraps every 4 s) |
| s406 | zoom | exact | 3.44 | arp (banned) | hygiene + C, riser; beats are on (beat_bpm) and compose with the ease | high |
| s403 | zoom | exact | 2.89 | arp (banned) | hygiene + C | high |
| cr02, cr01, cr03 | color_race | exact | 2.5-2.75 | sfx/pulse/arp | re-render raw with hygiene + C, rebuild via post.py | medium-high |
| n504 | zoom | exact | 2.59 | sfx | hygiene + C | medium |
| y302, y302d | zoom | exact | 2.44 | pad | hygiene + C (= loopC) | medium |
| sd01, sd02, sd03 | spot_difference | exact | 2.0-2.4 | pad | raw with hygiene + C; the anomaly window is mid-clip so no conflict | medium |
| n501, fv01-fv03, n503d | zoom / versus | exact | 2.0-2.2 | arp/pad/pulse | hygiene + C | medium |
| jm01, mj01, mb01 | extras.py morphs | exact (wrap diff 0.002-0.005) | n/a | pad/pulse | extras.py still fades its audio and uses -shortest; the same ease on the morph phase would apply, but extras.py is not hooked | low-medium (needs an extras.py hook) |
| z111, z102, n507, y305, s402, s405, tx01 | zoom | mini_match | 3.3-5.0 | riser/arp/pulse | seam morph or convert to exact; hygiene removes the fade dip | high on the seam pop itself (step ratio 2-5 -> under 1) |
| n506, z113, z112, n505, gw*, ib01, sc*, bd* | not loops | none | | | hygiene only matters if they are meant to loop; bd* already has a hit at the seam (E-like) | none to low |
| sp02 | loading bar, on y302 | exact | 2.44 | | **E**: the bar snap is the hit; ease into it | high (the concept is the seam) |
| sp04 | battery, on n507 | mini_match | 3.76 | arp (banned) | morph or exact base + E (low-power dim then 100% = the hold reads as a reboot) | high |
| sp05a | finals, on s403 | exact | 2.89 (fastest) | | B rather than C (the concept is "fast"), hygiene | medium-high |
| sp12 | noticed, on n506 | none -> flash loop | 1.07 | pulse | hygiene audio + D-style pulse already in the concept; the seam diff 0.23 is the intended flash | low-medium |
| fp03 | march.py | loop on a light burst | | | the march renderer needs the same hygiene (48 kHz exact samples, no fades, no -shortest) and an ease into the last frame; the burst is a D/E accent | medium (march.py is not hooked) |

## Changes to shared files

- `render/zoom.py`: imports `render/loop.py` as `seamloop`. `make_audio(..., fade=True)` gets a `fade` parameter (loops pass
  False; **this will conflict with the sound worker's arp ban in make_audio on w/sound**, an easy merge: keep both). In
  `render()`: `nf = seamloop.n_frames(spec)`; when `seamloop.hygiene(spec)` the audio comes from `seamloop.make_loop_audio`
  and `meta` gets `duration_s`, `n_frames`, `audio_sr`, `audio_samples`, `audio_wrap_jump`, `loop_hygiene`; the segment
  weights go through `seamloop.periodic_seg`; `u = seamloop.warp_phase(f / nf, spec, nf)`; each frame goes through
  `seamloop.post_frame` after the resize; the ffmpeg audio args come from `seamloop.ffmpeg_audio_args(spec)` (no `-shortest`
  under hygiene; non-loops unchanged).
- `run_hq.sh`: uses `.venv/bin/python` when it exists (`PY` overrides). `NUMBA_NUM_THREADS` can be set from the environment (default still 1).
- `render/chunk.sh`: `stat -c %s` does not exist on macOS, so it failed and broke run_hq's `&&` chain (no DONE, no rendered/ copy).
  It now uses `wc -c`.
- `render/post.py`: untouched. Its formats copy the raw's audio track, so they inherit hygiene from a re-rendered raw.

## 7. Roll-out of variant C (2026-11-28 night, branch w/loopC)

Jayce picked C. Every scheduled loop was re-rendered with hygiene + C (0.5 s to 15%), keeping the scheduled picture:
same spec, same length (frame count of the scheduled file), mandelbrot mini_match zooms pinned to the logged target
(`pin_target`), post.py formats rebuilt with the same arguments. Files in `rendered/loopC/<id>.mp4`, one row each in
`plan/loopC.csv` (audio_style, durations, wrap diff, seam step ratio, simulated jerk before/after, same_picture, notes).
Tools: `tools/loopc_spec.py` (spec), `tools/loopc_run.py` (render + format + check), `tools/loopc_finish.py` (check + row),
`tools/loopc_reaudio.py` (audio-only swap, picture stream copied bit for bit).

- **Sound**: arp, then pulse/pad/sfx were banned during the run. Everything rendered after the ban is riser (make_loop_audio:
  two cycles, crossfade, no fades). Files rendered before it with pad/sfx/pulse were either swapped (r/s suffix) or are
  waiting for the glass swap. The final sound goes on as an audio-only swap anyway.
- **same_picture** gate: whole-video look features within 0.03-0.04, end-of-zoom black within 0.08, same length. The
  first-second hook features and loop_seam_diff are reported but not gated: the ease re-times the first and last 0.5 s
  on purpose.
- **Simulated jerk before** = the same render with the ease undone (so black-weighted speed changes count in both).
  Exact loops: pause jerk about 4.0 -> 0.2, catch-up skip 6.8 -> 2.1 frames. Mini_match (y305, z102, z111, n507a, s405,
  s402, tx01) keep their seam pop (step ratio 3-10): the ease slows into it but cannot remove it. s405/tx01 "before"
  numbers are inflated by the beat surges (beat_bpm 75), which the ease also scales down at the seam.
- **sd01 bug found and fixed**: the scheduled sd01 opened on a small picture on black (keyframe iteration cap of 500 is
  too low for the Julia dendrite at width 1e-4), so its wrap jumped 8.4x a normal step. New spec flag
  `exact_full_iter` (`loop.keyframe_maxiter`) starts the keyframes at the full cap; sd01 now wraps at 0.97x. Its opening
  frame differs from the scheduled one for that reason (full frame instead of the black-bordered one).
- **Morphs** (jm01, mj01, mb01): re-rendered via extras.py (live files were not on this machine) with loop audio and no ease
  (picture unchanged); extras.py got a small `LOOP_SPEC` / `phase()` hook. mb01's d = 4 - 2cos(2 pi u) is already at
  zero speed at the seam.
- **n503d**: n503 picture with no ease (it is the noise-floor duplicate of n503), loop audio.
- **tx01**: ffmpeg here has no drawtext, so the two-line hook is drawn with PIL in the same font, size, border and place.
- **Spins** (sp02/sp04/sp05a): skipped on the lead's call; a finishing worker applies the ease with the captions.
  `tools/loopc_run.py` has a `spin` job kind for it (post.py build's writer fades the audio 30 ms at both ends, so it rebuilds
  the bed as a loop and remuxes).

## Finish worker (2026-11-28 night, branch w/finish): where section 6 was applied

Final files in `rendered/final/<id>.mp4` (+ `<id>_sheet.jpg`, `<id>.probe.json`), built by `tools/finish.py`
(raw -> build -> final -> reaudio). Raws are the twin's own spec with hygiene, the seam ease (same numbers as
tools/loopc_spec.py) and the twin's logged target pinned (`specs/finish/<raw>.json`).

- C: sp01 (z102), sp03 (z111), sp06 (n501a, and its z^3.03 fake half), sp13 (h04r), sp08a (y305, in looks.Path),
  sp11 (s406, in looks.Path). E: sp02 (y302). E + 0.5 s seam morph: sp04 (n507a). B: sp05a (s403a, raw at 7.5 s so
  two loops are exactly 15.0 s instead of a frame-dropping retime). sp12: hygiene audio only. fp03: march.py
  `end_ease` (camera slows to 15% over the last 0.5 s) + hygiene audio. sp07, sp10: not loops, unchanged.
- Audio of every 2D spin is `asmr_glass` (Jayce's pick) over the whole final length, the payoff cues
  (ding, alarm, low power, X, land, shutter click) mixed on top at -5 dB, mastered to -14 LUFS under a -2 dBFS
  circular limiter; the E seam hit is a glass tap at t=0. Video streams were copied for the swap.

Changes to shared files:
- `render/post.py`: `Clip.write(hygiene=, mix_cues=, beds=)` (module SR, exact samples, no fades, `fix_wrap`, no
  -shortest); `mix_cue_sounds` + `CUE_SOUND` map to extras.py cues; pre-AAC ceiling -4 dBFS when cues or hygiene;
  `m_lift(at="end")`; the stopwatch "land" cue moved to when the counter turns gold (it was on the last frame).
- `render/looks.py`: captions through `post.draw_caption` (Inter); `Path` applies `periodic_seg` and `warp_phase`;
  `encode(hygiene=)` via `loop.make_loop_audio`; `run(twin_overrides=, hygiene=)`; banned styles follow zoom.
- `render/march.py`: vendored fonts (was Helvetica Neue / SF Mono), caption via `post.draw_caption`, `end_ease`,
  hygiene audio (48 kHz exact, no fades, no -shortest) when `loop_hygiene`.
- `render/extras.py`: orbit videos use `post.draw_caption` when the spec has a one-line `caption`.
