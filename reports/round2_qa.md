# Round 2 QA (2026-11-29)

Every round 2 final in `rendered/final/r2_*.mp4` was checked against swarm_prompt section 6 and Jayce's sound rules (glass family only, no regular tick or beat grid) by `tools/round2_qa.py`. Raw numbers are in `reports/round2_qa.json`. Masked frame ones (bottom 22% and right 14% shaded) and 360 px copies are in `out/r2/qa/` (gitignored). I looked at all 11 of them and at the 6-frame sheets, and at a frame 0.7 s before the end of each one, to check the payoff.

Caveat: this QA was run by the worker that built the videos, with a script. It is not the cold, separate `qa` worker that round 1 had. The lead may want a second look.

How each number was measured:
- **Format:** ffprobe.
- **Loudness:** ffmpeg `ebur128=peak=true` on the encoded file.
- **Picture:** `features/extract.measure` gives hook_black, worst black second and loop seam.
- **Twin seam:** the twin's scheduled glass file, measured the same way. y301 is the exception: there the twin seam is from the ease-C re-render. The public y301 logs 0.138 in data/features.csv.
- **Caption and safe area:** every overlay box logged in `out/<id>.json`. All must stay above y=1497, left of x=928 and below y=134.
- **Brands:** grep over the title, caption, description, hashtags and every overlay string (list in the script, including messenger, bank, store and phone-OS names).
- **Ticks:** spectral-flux onsets, and the longest run of neighbouring gaps that sit within 10% of each other. 4 or more fails.

| id | 1080x1920/30/h264+aac | s | sample / true peak | LUFS | hook black | worst black s | seam (twin) | caption box (x0,y0,x1,y1) | title chars | equal-gap run (onsets) | brand | audio | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| r2_01 | P | 9 | -1.99 / -2.0 | -14.0 | 0.000 | 0.000 | 0.055 (n503dg 0.088) | (54, 192, 921, 308) | 35 | 0 (9) | 0 hits | asmr_glass_bowl | **PASS** |
| r2_02 | P | 9 | -2.0 / -2.0 | -14.2 | 0.000 | 0.001 | 0.035 (y302cg 0.055) | (49, 192, 927, 317) | 54 | 2 (14) | 0 hits | asmr_glass_chimes | **PASS** |
| r2_03 | P | 12.8 | -1.99 / -2.0 | -14.2 | 0.001 | 0.001 | 0.038 (s406ag 0.063) | (57, 192, 919, 314) | 50 | 0 (1) | 0 hits | asmr_glass_harmonica | **PASS** |
| r2_04 | P | 9 | -2.0 / -2.0 | -14.0 | 0.000 | 0.000 | 0.045 (n501ag 0.070) | (56, 192, 920, 314) | 47 | 2 (24) | 0 hits | asmr_glass_kalimba | **PASS** |
| r2_05 | P | 12 | -1.99 / -2.0 | -14.2 | 0.000 | 0.000 | 0.064 (y303dacg 0.093) | (54, 192, 922, 323) | 47 | 0 (20) | 0 hits | asmr_glass_celesta | **PASS** |
| r2_06 | P | 9 | -2.0 / -2.0 | -14.0 | 0.000 | 0.011 | 0.073 (z113g 0.258) | (50, 192, 925, 327) | 41 | 0 (10) | 0 hits | asmr_glass_tuned | **PASS** |
| r2_07 | P | 9 | -2.0 / -2.0 | -14.0 | 0.000 | 0.004 | 0.024 (n504cg 0.032) | (179, 192, 901, 334) | 37 | 0 (17) | 0 hits | asmr_glass | **PASS** |
| r2_08 | P | 9 | -2.0 / -2.0 | -13.9 | 0.000 | 0.044 | 0.057 (s403ag 0.103) | (57, 192, 919, 310) | 38 | 0 (7) | 0 hits | asmr_glass_bowl | **PASS** |
| r2_09 | P | 9 | -1.99 / -2.0 | -14.0 | 0.000 | 0.000 | 0.097 (z112g 0.393) | (52, 192, 923, 314) | 38 | 0 (13) | 0 hits | asmr_glass_chimes | **PASS** |
| r2_10 | P | 9 | -2.0 / -2.0 | -14.0 | 0.000 | 0.000 | 0.041 (y301 0.055) | (62, 192, 913, 308) | 41 | 0 (3) | 0 hits | asmr_glass_harmonica | **PASS** |
| r2_11 | P | 9 | -1.99 / -2.0 | -14.0 | 0.103 | 0.204 | 0.081 (n506g 0.391) | (49, 192, 926, 310) | 43 | 2 (16) | 0 hits | asmr_glass_kalimba | **PASS** |

These hold for all 11 videos:
- **Title:** every title has a "?", runs 35 to 54 characters, has 3 hashtags and no em or en dash.
- **Caption:** one line, 4 to 6 words, at most 24 characters, no build warned about a second line. It is on screen in frame one.
- **Overlay boxes:** every chat panel, notification stack, checklist, receipt, readout and status panel sits inside the safe area. None has a box outside.
- **Frame one:** every frame one has the caption plus the overlay in its opening state (first bubble, first card, starting counter).
- **Logging:** spec (`specs/r2_*.json`), row (`plan/new_rows/round2.csv`) and features (`plan/new_rows/round2_features.csv`) exist for each.

## Fixed on the way

1. **Captions too long.**
   - Three captions needed two lines or a font under 62 px: "almost done with the laundry", "planning one dinner with the girls" and "bedtime with my 4 year old".
   - They were cut to 24 characters or fewer: "almost done with laundry", "us planning one dinner" and "bedtime with my 4yo".
   - r2_03's caption also repeated the chat line, so it became "me replying to one text".
2. **r2_07 seam.**
   - Measured 0.039 against its twin n504cg at 0.032, which is a fail.
   - Fix: the seam dissolve was lengthened from 5 to 8 frames, giving 0.024.
3. **r2_08 tick-like taps.**
   - The bill notifications landed about 0.9 s apart three times in a row (onsets 2.17, 2.97, 3.88, 4.77, 5.68), which made a near-regular tap.
   - Fix: the times were spread to 1.1 / 2.0 / 3.15 / 3.7 / 4.85 / 5.6 s. The equal-gap run is now 0.
4. **r2_04 counter went down.**
   - The "left" count was counting unchecked rows, so it fell when items were checked.
   - Fix: it now follows explicit counts, 3 up to 13, and only goes up.
5. **Frame one was missing items.** Overlays placed at t=0 faded in, so frame one lacked the first bubble or row. They are now fully on screen from frame one.
6. **Text size.**
   - Small text was raised: bubbles from 46 to 52 px, notification title and body from 40/37 to 46/42, the status panel from 40 to 46, the compose field from 42 to 48.
   - Even so, bubbles and notification bodies are smaller than the captions (about 14-17 px at 360 px wide). They are readable, but worth a phone check.

## Watch for (pass, but worth a look)

- **r2_11:** hook black 0.103, the darkest opener of the round (the burning ship hull). It is under 0.15.
- **r2_04 and r2_07:** the busiest tap tracks (24 and 17 onsets). The gaps are irregular, but listen for clutter.
- **r2_03 and r2_05:** these run 12.8 s and 12 s. The jokes need the time, but they are longer than the 9 s that did best in round 1.
- **r2_10:** the twin picture is a fresh ease-C re-render of y301, not the uploaded file, so the pair compares a re-render.
- **Numbers on screen:** totals, balance and meeting time are invented, and the arithmetic is consistent. The receipt sums to $153.73, and the payday balance ends at $3.12 after the r2_07 grocery total.

Not checked: Studio (out of scope) and listening on a phone speaker.
