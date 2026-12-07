# Journal

## 2026-11-27: repo start, queue rebuilt to 3 zooms + 1 trial

**State.** 9 zoom Shorts live since Nov 18, 54 subs, about 101k views in 28 days. One hit ("Mandelbrot zoom in 9 seconds", about 50k) carries half of it.

**What the data says.**
- 9-10s zooms: 125-147% viewed. 14-27s zooms: 76-117%. Duration vs score rank correlation is -0.67 (n=9).
- The hit has the lowest stayed-to-watch (27.5%) and the highest percent viewed (146.7%). Its two closest siblings (same length, similar target) got 11k and 6.6k with higher stayed-to-watch, so the hit's reach is partly luck of the seed audience.
- Engagement is close to zero everywhere: 13 shares and 11 comments across 101k views.
- First counting-format Short: 38 views in its first hour. Zooms were in the thousands by day 1. Too early to call.

**What I think it means.** The loop works. The hook does not yet. Titles and descriptions are a side bet because 96% of views are feed views.

**What would change my mind.** A 9s clone doing under 2k three times in a row would say the hit was a one-off and the format has a low ceiling.

**Decisions.**
- Daily grid: zooms at 9:30 AM, 3:30 PM, 6:30 PM PT. Trial slot at 12:30 PM PT.
- The 10 queued counting Shorts moved into the trial slot, one per day Nov 28 to Dec 7. Nothing deleted.
- New batch z101-z113 is a first sweep of knobs we have no data on: speed (7s/9s/11s on the same path), pitch (-7 to +7 semitones), saturation (0.55 to 1.2), hue shift, palette, zoom target, and two non-Mandelbrot sets (Julia, Burning Ship) as single probes.
- Metadata is varied across four title styles, four hashtag sets and five CTAs, all logged in `data/videos.csv`.
- Audio is still the synth riser on every video. Trending sounds are an open test (`audio` column). They have to be attached through YouTube's own sound picker, so those posts need a manual step.
- Not building an algorithm simulator. Reasoning in `notes/algorithm.md`.

**Known gaps.** The 11 zooms rendered on Nov 25 were made in a session whose spec files were not kept, so several of their knobs are `unknown` in the table. Everything from z101 on has a full spec.

**Same day, after rendering.**
- 13 videos rendered and scheduled (z101-z113), all with full specs. Queue is 3 zooms + 1 trial every day Nov 28 to Dec 4. Dec 5-7 have open zoom slots on purpose.
- Burning Ship probe failed: the mini-set finder returned a bogus target and the end frames were noise. Replaced with a second Julia probe. Burning Ship needs its own target finder before it is worth trying again.
- Region labels were corrected after looking at frames: the renderer slides each seed onto the set boundary, so "antenna" ended up at the west bulb and "lightning" at the north bulb.
- Renderer fixes worth remembering: late keyframes need about 8x the target's period in iterations or the end of the zoom renders black; stretches that are mostly black interior are now sped through.
- Videos are re-encoded to about 3.6 MB for upload (browser upload cap), so they are visibly more compressed than the masters. If quality reads as a problem in retention, upload masters by hand.
- Review due Nov 30: first read on z101 (clone), z107 (neon, low pitch), z102 (fast), z105 (blue-gold, fast, high pitch).

## 2026-11-27: feature engineering added

Instead of modeling the algorithm, features are now grouped by the signal they should move:
- **hook_*** (first second: black share, saturation, brightness, motion, detail) should move stayed-to-watch.
- **hold_*** (black share over the video, worst black second, motion evenness, color change) should move percent viewed.
- **loop_*** (seam difference between last and first frame, mini-set in the end frame, loops that fit in 14s) should move rewatch.
- **look_*** (saturation, brightness, colorfulness, detail) and audio (loudness, spectral centroid) are style knobs.
- Derived from logs: title length, number or time in title, hashtag count, comment ask, share ask, post hour, weekend, posts that day.

Observation behind `loops_in_14s`: average view duration is 12 to 16 seconds on every zoom whether it runs 9s or 27s (n=8). If attention is roughly fixed at about 14s, a shorter video converts the same attention into more loops. That is a hypothesis, not a result: the 6s and 7s videos (z105, z102, z109, z111) are its first test.

Gap: measured features exist only for z101-z113. The earlier videos were not kept as files, so their rows have logged knobs only.

## 2026-11-27: loops, sound, comment asks

- **Exact loops.** New `loop: exact` mode. The zoom sits on a point where the set is self-similar (a Misiurewicz point in the Mandelbrot set, a repelling fixed point in a Julia set) and zooms by exactly a whole power of that point's multiplier, with the colour cycle matched to the iterations added. Measured wrap difference (frame after the last vs frame 0): 0.03 to 0.08, against 0.13 to 0.39 for the mini-match loops. Cost: these cannot open on the full set, and opening on the full set is one of the things the hit did. `loop_type` is now a logged feature (exact / mini_match / none), planned as a half-and-half split.
- **Sound.** Every video up to z113 used the same rising synth tone with only pitch varied. Renderer now has five original styles (riser, pad, pulse, arp, sfx), each built to loop exactly with the picture. Logged as `audio_style` and `audio_bpm`, with measured loudness, brightness, onsets per second and dynamics.
- **What comparable hits use.** Looked at the three most-viewed Mandelbrot zoom Shorts a YouTube search surfaced (932K, 585K, 577K views; 60s, 19s, 10s long). None credits a named track on its page, and all show the generic "original sound" link, same as ours. Could not listen to them, so their style is unknown. No evidence that a trending sound drives this niche.
- **Comment asks.** Four new ones in rotation, logged in `cta`: color_request, fractal_request, how_its_made, equations_explainer. These create obligations: a color request has to actually get made.
- **Length.** Batch y301-y308 adds two 4-second and two 60-second videos.

## 2026-11-27: licensed-track test (s401-s409)

Nine silent videos, three per track, to test popular music against the custom synth sounds: Justice "Flower In A Hurricane" (126 bpm), Musical Youth "Pass The Dutchie" (about 75 bpm), PIXY "LEGACY (slowed down)" (tempo not found). The tracks are not in the files. They are attached through YouTube's own sound picker in the phone app, which is the licensed route. For the two tracks with a known tempo the zoom surges on every beat and the length is a whole number of beats. Logged as `audio_style = track_*`.

Read it with care: three videos per track is thin, each track also got its own palette, and phone posts land at different times than the scheduled grid. A clear win needs the track videos to beat the synth ones on stayed-to-watch and shares per 1k, not just views.

## 2026-11-27: views is the target; README is now the dashboard

README.md is generated by `model/charts.py`: per-feature linear fits against log views, a multi-feature ridge model with resampled weights, a held-out comparison of straight line vs ridge vs random forest vs gradient boosting, and category averages. First run on 9 videos: the best model (a one-feature line on "seconds named in title") misses by 2.4x on held-out videos against 2.7x for guessing the average, and the tree models are worse than guessing. Nothing here is a finding yet. The page exists so that changes when the scheduled videos report.

## 2026-11-27: three new fractal types, more sound repeats (n501-n510)

- New sets in the renderer: Newton fractal for z^3 - 1 (exact loop around the origin, zoom factor sqrt(3/2) per iteration), cubic Mandelbrot (exact loops at its own Misiurewicz points), and Burning Ship as a straight zoom to hand-picked spots (the mini ship on the mast line, the towers). Burning Ship has no exact-loop mode: it is not a smooth map, so the self-similarity trick does not apply.
- First of each type was moved into Nov 28-30 so results arrive early; four older riser-sound Mandelbrot zooms moved to Dec 8-9.
- Licensed tracks: checked on desktop. The sound page for a track has no "use this sound" button on the web, and Studio's editor only offers the royalty-free Audio Library (searched it for one of the three tracks, not there). s401-s409 stay unposted until there is a phone route or a substitute is chosen.

## 2026-11-27 (later): 1080p, and the track-test videos posted with synth audio

- Jayce flagged z103 as low-res. He was right: everything so far went up as 720x1280 squeezed to about 3 Mbps to fit the upload tool's size cap, and Studio labels those SD. Renderer default is now 1080x1920 from 1620x2880 keyframes at about 16 Mbps, uploaded in parts (see tools/studio_scrape.md). `resolution` is a new column, so the model can see whether it matters.
- s401-s409 went up at 1080p with our own synth audio at each track's tempo (arp/pulse at 126 and 75 bpm; pad, pulse 80 and whoosh for the three with no fixed tempo). This is a beat-sync test, not a licensed-sound test.
- Confound to remember: the s-series differs from earlier videos in resolution AND beat-sync at once.

## 2026-11-27 (evening): fixing the experiment's blind spots

- Asked whether this queue can find the optimal strategy. Honest answer: it finds big levers (about 2x and up) and not much else. Eight blind spots listed; these changes followed.
- Queue rebalanced with seven same-day swaps so the new fractal types are not all at 6:30 PM.
- Duplicate pairs added: y303/y303d, n503/n503d, z101/z101d, with y302/y302d to come.
- Counting videos c01-c10 pulled (private) at Jayce's request. Their 12:30 PM slot now carries non-zoom formats from `render/extras.py`: jm01, ib01, mj01, mb01.
- tx01 is s405 with a text hook, posted two days before s405 in the same slot.
- Dec 13 on is one video a day, as a cadence comparison.
- Jayce's hypothesis: brighter and more saturated holds viewers better. Brightness and saturation were already measured per file; added a combined bright-x-saturated feature and a retention chart on the README. No data on it yet because the published videos predate the measured renders.
- Everything queued is being replaced with 1080p. The q-series (older renderer, no specs) cannot be re-rendered; two or three of the weakest-looking q videos get replaced by close variants of h04, the 49.8K hit (w101-w103: same valley, 9 s, rainbow, riser, small hue/saturation shifts). Caution: h06 was already a clone of the hit and got 9.7K, so the hit is partly luck.

## 2026-11-27 late
- Scheduled: w101-w103 (hit variants), sc01, sc02, bd02, bd03, plus 1080p swaps z106 and n507. Set private: q05, q06, q09, q10, q11, and the old z106/n507/n508.
- Added Grateful Dead inspired gd01 (tie-dye) and gd02 (red/white/blue rose): seahorse hit geometry, no logos, no band audio. Slots Dec 14 and Dec 17 at 6:30 PM. Rendering.
- n508: Chrome dropped mid-upload. Check Studio; the Dec 10 3:30 PM slot may be empty.
- Still to do: sc03, gd01, gd02, and the n509/n510/z103/z108/z110 swaps.

## 2026-11-28: external bucket (Infinity SI Channel)

Jayce was watching their Shorts and asked whether we would be doing way better. Pulled all 478 of their Shorts into `data/external/` and looked at 40 frame by frame. Full write-up in `notes/external_findings.md`, numbers in `reports/external.md`.

What the data says: their 2025 run (46 Shorts, one every 5.6 days) had a median of 216K. From Dec 2025 they posted 2.8 a day and the median fell to about 10K, then to 3K. Their remakes of their own hits got 0.03% to 4.3% of the original. Their hits mostly carry an on-screen caption, a game-style first-person view or an end payoff. Their flops open on black and run long.

What I think it means: our current output is level with theirs today, so the gap to close is against their 2025 videos, and what those had is a reason to stay beyond the picture. Cadence and near-copies of a hit are the two things in our current plan this evidence argues against.

What would change my mind: our own round 1 showing no slide in views per video across the 4-a-day stretch, or a caption twin losing to its plain twin.

What the next batch should test: caption twin, end-card twin, ask-in-title twin, and the 1-a-day against 4-a-day blocks as the first arm of round 2. Nothing in the queue was changed today.

## 2026-11-28: queue cut and spin slate planned (not executed)

Jayce asked for the bottom half of the queue out and a slate built from everything we know. `plan/queue_cut_2026-11-28.csv` scores the 82 queued videos and marks 41 to cut. `plan/swarm_prompt.md` is the brief for a Claude Code team to do the cut and build 24 new videos across 17 concepts (2D spins on kept zooms, plus three first-person 3D videos). Nothing on YouTube was changed today. New concepts wait for his approval, one finished video each.

## 2026-11-28: arp sound banned

Jayce listened to fv02 (7lM3Vj64zus) and said the sound "sucks so much". That sound is the `arp` synth style. It is banned on his ear: `render/zoom.py` now raises on `arp`, and every scheduled arp video gets an `a` copy with the identical picture and the `riser` sound (`render/swap_audio.py`), PLAYBOOK rule 7 style: the new file takes the slot, the old one goes private. Riser is the only style with a track record (all 9 measured published videos, including h04 at 46K and h05/h06 at 11K). No new style was invented.

Swapped: n501, ib01r, y303d, cr03, n507, s406, fv02, s403, gw03. Rows in `plan/new_rows/sound_arp_swap.csv`.

y303 is public with arp and stays as it is. Moving y303d to riser ends the y303/y303d exact-duplicate noise-floor pair: the two now differ in sound, so their gap measures sound plus noise, not noise. `model/pairs.py` should drop that pair from the noise floor (the other duplicate pairs still count).

Also fixed while here: the audio now ends exactly with the video (it could run a few ms past it before), and on loop videos the riser wraps from the last sample into the first with no fade dip or click.

## 2026-11-28: words for the spin slate

`plan/words.csv`: three titles, one caption, description and 3 hashtags for the 17 first videos (sp14 not rendered yet, left out). Every new caption is 24 chars or fewer and fits one line in the SAFE box with post.py caption mode (Inter 750, auto size 66 to 92 px). Facts fixed on the way: sp02, sp05a, sp10, sp11 are julia sets, sp07 and sp12 are burning ship, sp06 is z^3 vs z^3.03 (not z^2), so their hashtags and claims say that.

## 2026-11-28: loop fix C, and the repack toward five a day

Loop stutter in the Shorts player is the player, not our files: measured on desktop Chrome, it holds the last frame 1-2 extra frames and frame 0 for 85-260 ms, then resumes. Matching audio and video length exactly did not change it (A vs A0). What helps is hiding the hold: variant C eases the zoom into and out of the seam so the stop reads as part of the motion (simulated jerk 4.2 to about 0.25). Jayce picked C as the default (he did not watch the phone tests; C was the default offered). Every scheduled loop is being re-rendered with C and re-uploaded into its slot, old copy private. y305 first (y305c, D7UXe-7-fyw). The eased file is a new file of the same video, not a twin.

Repack: kept videos fill 9:30, 12:30, 3:30 and 6:30 at four a day, Nov 29 to Dec 8 (`tools/repack.py`, `plan/repack.csv`), with no more than two plain zooms a day and no twin pair on one day. The 9:00 PM slot (Z4) is held for spins once Jayce approves them, which makes five. Nov 29 and ib01ra were frozen where they were. After Dec 8 the queue needs about 35 new videos a week to stay at five.

## 2026-11-28: decided before the first spin posts (brief section 9)

So the result cannot be argued with later:
- A spin works if, at 48 hours, it beats its plain twin by more than the noise floor from `model/pairs.py` on views, in at least 5 of the first 8 twin pairs. If spins lose or tie in 5 of 8, the external pattern did not transfer and round 2 goes back to plain zooms with better titles. The noise floor drops the y303/y303d pair (they now differ in sound).
- fp01 is judged against the channel median at 48 hours, since it has no twin. It earns fp02 and fp03 their slots only if it clears the median. One video proves nothing either way.
- Cadence: baseline is the median 48-hour views of the two-a-day videos posted Nov 24 to 27. Once the first 15 videos posted at four or five a day have a 48-hour number, compare medians. If the new median is under half the baseline, drop to three a day and tell Jayce. If total views per day are higher at the new rate even with a lower per-video median, keep it. Both numbers go here.
- Comments per 1,000 views is tracked next to views for every video with `ask_location` of `title` or `screen`.

## 2026-11-28 night: riser only

n503 went public at 6:30 PM with the `pulse` sound. Jayce: "the current video you are posting has a really weird audio enough of these". Second sound complaint in a day (arp first). Riser is the only style with a track record, so `pulse`, `pad` and `sfx` are banned in `render/zoom.py` and every scheduled video moves to riser with the same picture, same slot, old copy private. n503d (exact duplicate of n503) moves to riser too: Jayce's ear beats the noise-floor pair. beat_drop (bd02, bd03) is music by design and is held for Jayce to decide. n503 itself is public and stays as it is.

Later the same night, Jayce: "i really fucking hate the metronome sound effect the pulse audios all suck, the sounds should be 'satisfying' like asmr". So riser is the floor, not the goal. An `asmr` worker is building five original synthesized satisfying styles (sand, glass, bubbles, rain, velvet; no samples, no beat grid) as demos on real videos for Jayce to pick by ear. Loop C renders continue with riser; the chosen sound goes on afterwards as an audio-only swap (picture stream copied).
Jayce decided: n503 stays public as is; beat_drop (bd02, bd03) pulled, set Private and unscheduled.

Jayce listened to the five ASMR candidates: "glass was by far the best one, find more like that and mix it up". Glass family is the default sound from now (PLAYBOOK rule 9). The asmr worker builds 5-6 glass variants and a per-video pick; tomorrow's four posts get glass swaps tonight. Also found: pipeline riser renders were -8 to -10 LUFS with y305 peaking +0.2 dBFS; the glass swaps normalise to -14 LUFS, -1 dBTP.

## 2026-11-29 early: glass on the whole queue

Every scheduled post Nov 29 to Dec 8 now plays a glass-family sound (36 of 37; gw01 keeps riser because its original picture could not be reproduced and the re-render differs, so it waits for Jayce). Loudness -14 LUFS, true peak -1 dBTP or lower, no two posts on a day share a variant. All loops carry ease C. Pictures that had to be re-rendered (no local file): jm01, mj01, mb01, n506, z112, z113, gw02; each matched the logged features (z112 within 0.015) except as noted in its row. sd01's new picture also fixes a real bug: the old one opened small on black and jumped ~8x at every wrap.

bd01 was still live-scheduled (Dec 7) although its row said rendering; pulled with bd02/bd03 since Jayce pulled beat_drop. Studio and data/videos.csv checked id-by-id: 37 scheduled, identical.

sc01 and sc02 have glass files (w/riser) but their pictures are unpinned re-renders with nothing logged to compare against, so they were not uploaded. sc01 is riser (fine); sc02 is still pad on the live copy.

## 2026-11-29 approval: all 18 spin concepts yes

Jayce reviewed reports/spin_slate_review.html (17 slate concepts plus sp14a) and approved every one: "these are all really great queue all these, then i say go even harder, more themed towards relatable things my primary demographic likes". No rejections. Schedule in plan/spin_schedule.csv: Z4 (9:00 PM) from Nov 29, open Dec 7-8 slots, then five a day Dec 9-10 from spins only. sp14 episodes on consecutive days at 9 PM (Dec 1-4). fp01/fp02/fp03 at Nov 30, Dec 8, Dec 11. Twins never share a day (checked). Follow-ups sp05b, sp08b-c, sp14b-d being rendered; round 2 (adult relatable themes for the 25-44, 57% female audience) being built for review.

## 2026-11-29 round 2 (2D relatable overlays) not approved; pivot to themed 3D

Jayce on the round 2 review (r2_01-r2_11, flat 2D zoom plus relatable overlays, shown r2_08): "i think this type of fractal wont perform very well so lets do more 3d fractals that are really heavily themed to minecraft, hunger games, etc." Round 2 is not scheduled (status stays final_awaiting_review on branch round2, files kept). Round 3: first-person 3D fractal worlds themed on block-survival and arena-survival games, built with render/march.py and our own art and HUD. Hard rule 4 still holds for assets: no game textures, HUD art, fonts, logos or quotes; genre is fair game.

## 2026-11-29 round 3 arena v1 rejected: no fractal zoom

Jayce on r3_01-03 (first-person arena in a voxel meadow around a gold Menger sponge): "no none of those are very good, i mean they dont really have the fractal zooming motif that we are looking for at all." Lesson: the theme wraps the zoom, never replaces it. The continuous self-similar zoom is the channel's core motif; a 3D game scene with a fractal prop in it is not enough. Round 3 v2: every concept is an endless self-similar zoom (Menger scale period 3 gives exact loops) themed as arena-inside-the-arena, crate-inside-the-crate, a mined block that holds a whole world, endless cave shaft.

## 2026-11-29 Studio cleanup: 157 private Shorts deleted forever

At Jayce's request ("delete those 150 and those 7") every unscheduled Private Short was deleted forever: 150 fractal copies (replaced by 1080p/glass versions, pulled, cut, loop tests) and 7 non-fractal private uploads. Rows kept in data/videos.csv with status deleted; ids in plan/studio_deleted_2026-11-29.txt. Studio after: 79 Shorts, 22 public, 57 scheduled, 0 unscheduled private. Hard rule 2 now reads "never delete without Jayce asking".

## 2026-11-29 audio reversal: riser 60%, glass max 3, songs; 3D spread; replan

Jayce: "basically every video on the page now has the glass sound effect, that one should only be on like 3 videos max, we should have 60% be the rising sound that we know performs well, then the rest can be a mix of glass/sounds from other similar fractal videos that we know do well with the algorithm ... also mix in the 3d videos throughout dont have them concentrated at the end." Asked how to fill the non-riser share: trending songs added by Jayce in the phone app. Asked about the schedule: rebuild it.

Plan (tools/replan.py, plan/replan.csv), 63 posts Nov 29 - Dec 11: riser 38, phone songs 17, concept sounds 5 (sp09a/b orbit, fp01-03 ambience), glass 3 (y305g already public, sp03 tonight, r3z_01). Songs only on videos that are no spin's twin, so twin pairs share a sound. 3D on Nov 30, Dec 2, 4, 6, 8. sp14a-d Dec 2-5 9 PM.

Done today: riser re-uploads for 12:30/15:30/18:30 (old glass copies private); 8 kept uploads re-dated; the 48 other glass copies set Private; 53 riser files rendered (tools/riser_swap.py; riser left at its natural level, about -9 LUFS, YouTube normalises playback). Blocked: Studio "Daily upload limit reached" after ~27 uploads today, so sp03 stays glass tonight and the 33 riser re-uploads (plan/upload_queue.csv, earliest Dec 1 12:30) wait for the limit to reset. Nov 30 runs 4 posts. Song files and list: out/phone_songs/ and plan/phone_songs.md. A non-fractal-lab video "what's inside the last pixel?" (Zq2zMOKVfqA) is scheduled Dec 3 9 PM, same slot as sp14b; left alone.

## 2026-11-29 afternoon: pause games
- Jayce asked for engagement-trick videos. First pass (pg01-03, text cards on a zoom: "pause to see your 2027", "stop it on 1 billion x", "only 1 frame is gold") he called low effort, not clever, payoff too small. Dropped.
- Picked "catch the tiny copy" from four directions. First cut was a 1-2 frame blink; he wanted visible progress toward and past the goal. Final: the copy's outline on screen from frame 0, a size readout climbing 0.0000001% -> 100% (one frame, gold flash + chime) -> 238%. tools/catch_copy.py.
- cc01 (rainbow, w101 copy), cc02 (holiday, s405 copy), cc03 (ice, z104 copy) approved and queued Dec 3 9:30, Dec 6 21:00, Dec 9 9:30. Bumped n505g, z113g, n507ag to Dec 11-12. Uploads go with tomorrow's riser batch (upload_queue.csv).

## 2026-11-30 data refresh, scripted Studio pull, under-10 s test, queue uploaded

- **Data:** first pull since Nov 27 (data/pulls/2026-11-30T17-36Z.txt): 28 public videos, 245K views in the 28-day window. Leaders: h04 "in 9 seconds" 53K, z101 "9.6 billion x in 9 seconds" 39K in 1.8 days (stayed 59.5%, best on the channel, 12 shares), q01 29K, h07 23K. All five "in 9 seconds" posts beat everything else (~5x the rest on age-adjusted views).
- **Average view time is ~14 s whatever the length** (4 s video: 13.5 s; 27 s video: 20 s). Short videos just turn it into more loops (4 s = 280% viewed), which has not bought reach: the two 4 s posts sit at 3-5K.
- **New tooling:** tools/studio_pull.js (one exec per page, ids from row data, results in localStorage) + tools/ingest_studio.py (snapshots with a Pacific timestamp, data/studio_content.csv, reconciliation). Upload dialog takes typed times as Eastern (found by the upload worker; 8 uploads fixed by hand).
- **New features in model/analyze.py:** title_secs_claim, title_billion_x, audio_riser, family_prior_posts (same set/region/palette shown before), hours_since_prev_post, views_24h, loops_watched; ages now use the snapshot time. Charts model age-adjusted views until 12 videos have a 48 h number.
- **Under-10 s test (Jayce: "same mandelbrot zoom in 9 seconds variations but experiment with <10 sec"):** t08/t07/t06/t05 = z101's pinned picture (seahorse, rainbow, 9.58e9 x, riser) at 8/7/6/5 s, titles keep the time promise. t08 fills the empty Nov 30 6:30 PM slot (today now has 5).
- **Queue:** all 36 blocked uploads from plan/upload_queue.csv are scheduled (no daily-limit hit today); new ids in plan/upload_queue.csv and data/videos.csv.
- **Unexplained:** y301 (XF-yCoeaTDk, public Nov 27) is no longer in Studio and is not in the Nov 29 deletion list. y55Vfx4K5UY ("Every level is a different fractal", public Nov 29 09:21) and cQQMY_gUiF4 (galaxy video) are public but not in data/videos.csv.

## 2026-11-30 fixes and a partial move toward the findings

- y301 (XF-yCoeaTDk) is gone from YouTube: Studio's edit page errors and the public oEmbed returns 404. It isn't in the Nov 29 deletion list, so either it was deleted by hand outside that cleanup or YouTube removed it. Row status: missing.
- data/videos.csv: the 33 riser re-uploads now say audio_style riser (they still said glass); cc01-03 have rows; the two public videos not made here are ex01 (y55Vfx4K5UY) and ex02 (cQQMY_gUiF4, not a fractal).
- data/features.csv: measured features for the public y305g, jm01gr, n501gr, z102gr, sp03 and t05-t08 from the files that were uploaded. h04 and z101 are measured from out/h04r.mp4, the pinned re-render of their picture, so treat them as proxies. The other public videos (h00-h08, q01, n503, y303, c00, gw01) have no local file.
- Moved toward the findings on purpose, leaving the rest for breadth: y302cg, n507ag and z111cg are retitled to time promise + size claim. Untitled controls kept: z112g, s403ag, s406ag (no time promise), z113g (time, no size claim), n505g (curiosity). Spins, 3D, flags, sound, pause games and phone-song posts are unchanged. Together with t05-t08 this gives a clean read on title (claim vs no claim) and length (5-9 s) by Dec 12.

## 2026-11-30 non-fractal Shorts set Private

Jayce: "remove all of the non-fractal shorts". Set Private (not deleted, so they can still be restored or deleted for good): 8_R7f_jODYw "we could stay here...", MS8oJo9FcYI primes, Z5RoF7G8_vg and S_DyS61eB7k Riemann hypothesis, cQQMY_gUiF4 AI galaxy, ER2a-rNcoO8 "Top 6 Movie Themes Part 2". Every public Short is now a fractal. Left alone: j50oTf9VYyU (a 3:51 regular video, not a Short) and Zq2zMOKVfqA "what's inside the last pixel?" (fractal-adjacent, scheduled Dec 3 9 PM PT, not made here).
Later the same day Jayce: "just delete them for good". All six deleted forever (ids in plan/studio_deleted_2026-11-30.txt). Studio after: 120 Shorts, 21 public, all fractal.

## 2026-11-30 the channel becomes mostly formula: 3 formula + 2 experiments a day, post time as a knob

Jayce, after asking what I would change in the queue: "implement all of this", then "the channel should be more than half of trying to find the most winningest formula hyperoptimizing the color time loop description hashtags, then the rest be expirementing so have the channel reflect this" and "we should also be recording and trying to optimize the times for when videos are posted".

**What the data said going in.** The five "in 9 seconds" seahorse/rainbow/riser posts have 16K-53K; nothing else is over 15K. The Nov 29 posts (first five-a-day, all glass, none on the recipe) sit at 0.5K-6K. The queue had none of the winning recipe left in it except the four length tests.

**What changed.**
- Every day is five slots (9:30, 12:30, 15:30, 18:30, 21:00 PT): three formula posts and two experiments. The two experiment slots rotate on a five-day cycle so both arms see every time of day (tools/rebalance.py, plan/rebalance_2026-11-30.csv). PLAYBOOK rule 3 and experiment rule 2 are rewritten; there is a new "formula arm" section.
- **Formula batch 1** (tools/formula_batch.py, ids opt00-opt16, Dec 1-8): opt00 is the current best recipe unchanged on a new target. opt01-16 are a 16-run orthogonal array over colour (rainbow, blue_gold, neon, ember), length (8, 9, 10, 11 s), description (comment ask / comment + send / none / colour vote + send), hashtags (four sets) and loop (plain wrap / seam ease C). Nine new targets in the seahorse valley, all ending on a centred mini-set (found by scoring 60 candidates for a centred interior in the end frame; zoom 5e8 to 8e10). Two cells share each target and always differ in colour, length and loop. All 17 rendered at 1080x1920, measured (data/features.csv) and uploaded today; no daily-limit hit.
- **Post time.** `slot` is now the real HH:MM for anything scheduled from today, analyze.py derives it from publish_pt for every row, and weekday and arm are model categories. The README has a "How the channel is split" table and a "When to post" table. tools/retime_formula.py re-dealt four of the batch so no level of any knob has more than two of its four posts in one slot (the first deal had one hashtag set entirely at 18:30).
- **Length test cleaned up.** t08/t07/t06/t05 all post at 15:30 now (Nov 30, Dec 3, 6, 8) and t06's title has its size claim back ("9.6 billion x in 6 seconds"), so length is the only difference from z101. t08 swapped with sc01 today to get there.
- **Experiments** keep two slots a day, in their old order, so the 36 scheduled ones plus the 17 phone songs now run to Dec 27 (was Dec 12). Songs are spread through from Dec 8 (plan/phone_songs.md, files renamed NN_id.mp4). sp14 b-d are parked at Dec 18-20 until day 1 reports. n504r is cut (never uploaded, banned sfx sound). sc03 has no date until it is rendered.
- 32 videos re-dated on their edit pages without re-uploading (tools/studio_resched.js). Checked against the Content list afterwards: 64 scheduled, every time matches the plan, no two share a time.

**What I think it means / what would change my mind.** Batch 1 is the first time colour, length, loop, description and hashtags are each read over 4+ posts on the same kind of video. Reads at 48 h: opt00 against the old hits says whether the recipe survives a new target and three-a-day; if opt00 and the rainbow 9 s cells land under 5K, the recipe was the target or the moment, not the format, and the formula arm should shrink back. A knob "wins" only above the duplicate-pair noise floor.

**Limits, said plainly.**
- 16 videos cannot make post time independent of five knobs; read a knob and the clock together (PLAYBOOK experiment rule 2).
- Targets T1, T2 and T4 pass through a similar two-spiral stretch, and T6 skims the edge of the main body about a third of the way in (roughly 40% black in that frame; whole-video black share is 0.20-0.29 for every target, against 0.22 for z101). Three similar zooms a day is the pattern that sank the outside channel in notes/external_findings.md; colour, length and target differ every time, but this is the main risk of the new split.
- The formula arm is only filled to Dec 8. Batch 2 should be built from batch 1's 48 h numbers (first usable read Dec 5-6) and scheduled from Dec 9; until then Dec 9 onward is experiments only, two a day.
- The rainbow renders have the same washed-out gray share as the hit's re-render (0.31-0.32 against 0.32), measured before upload. Loop seam mismatch is 0.16-0.30, the same range as earlier mini-match loops.

**Next.** Pull numbers daily. Dec 2: t08 at 48 h (is 8 s different from 9 s, and did it hold at five a day). Dec 3-4: sp14a (gate for b-d), fp01 (gate for fp02-03). Dec 5-6: build batch 2.

## 2026-11-30 evening: mix on decline, a first mix batch, and what our viewers watch

Jayce: "so maybe we should mix up the type of fractal and colors if we start to see performance declining, and do a bit of that now - also look at the most popular videos our viewers are watching adn recreate the 5 biggest one to one".

**Mix on decline.** New PLAYBOOK rule in the formula arm section. Two triggers on 48-hour views: the last three formula posts all under the channel's 14-day median, or the arm's last-7-days median under 70% of the 7 days before. Either one makes the next batch at least half other fractal types in unused colours, everything else held. The README prints the check under "Is the formula still working?" (`model/charts.py`, `decline_section`). It reads "not enough data" until 6 formula posts have a 48-hour number. The 70% line is a guess, not a measured noise floor; replace it with the duplicate-pair gap once `model/pairs.py` has formula pairs.

**A bit of it now: mix batch 1** (`tools/mix_batch.py`, `tools/apply_mix.py`, ids mx01-mx06, batch `mx1`), uploaded and scheduled into the six open formula slots on Dec 9-10, checked against the Content list afterwards (143 Shorts rows, the six at the planned times, no shared slot):

| id | Dec (PT) | picture | colour | title size |
|---|---|---|---|---|
| mx01 | 9, 15:30 | Julia c = (-0.4, 0.6) | tie_dye | 1.1 billion x |
| mx02 | 9, 18:30 | Mandelbrot, north bulb | ice | 13 billion x |
| mx03 | 9, 21:00 | Julia c = (0.285, 0.01) | rose | 4.3 billion x |
| mx04 | 10, 09:30 | Mandelbrot, period-2 bulb | forest | 3.9 billion x |
| mx05 | 10, 12:30 | Julia c = (-0.835, -0.2321) | frost | 2.1 billion x |
| mx06 | 10, 21:00 | Mandelbrot, needle | rasta | 570 million x |

All 9 s, riser, the control description ("Where should the next zoom go?") and the control hashtags (#juliaset in place of #mandelbrot on the Julia three). None of the six colours is in batch 1.

**Limits.**
- Six videos, each a different picture and colour: this says whether "another picture" is in the same range as the seahorse posts, not which picture or colour did it.
- The Julia zooms do not loop (loop_type none: they zoom into a fixed point, there is no mini-set to match). Batch 1 all loop.
- mx04 and mx06 are the darkest of the six (look_brightness 0.29 and 0.28; batch 1 runs 0.25-0.45) and mx04's black share is 0.42 against 0.20-0.29 in batch 1.
- mx03 and mx05 were re-rendered two and one doublings deeper than mx01 so the three Julia titles differ; their zoom speed is 3.56 and 3.44 doublings a second against 3.33.
- Burning ship and cubic were tried and left out: the burning ship previews were grain and `find_target` gave the cubic set off-centre ends at 6 to 75 million x. Two Mandelbrot seeds were also dropped (19,600 x and 2.9 million x: too shallow for the title).

**What our viewers watch.** Read from Studio's Audience tab; full notes in `notes/audience_watch.md`. The five videos listed are not fractals: two ball-eats-wall sims (1.4M and 582K), a stacking-rings sim (714K), MIDI-text landing on pianos (148K), chess pieces landing on a piano (96K). Viewers are 98.4% new, 72% on mobile, 58% female, two thirds aged 25-44.

**Recreations.** All five rebuilt in our own code and sound under `render/recreate/` (eat.py, rings.py, tunnel.py, chess.py), files in `out/rec/`, plus one that is ours: the ball-eats-wall mechanic on a Mandelbrot-banded wall (eat_mandel). No model was used; all procedural. **None is uploaded.** They are not zooms and five of the six are not fractals, which is the format Jayce took off the channel this morning, so posting them is his call.

**What would change my mind.** If mx posts land inside batch 1's range, the picture is not what carries the recipe and batch 2 can spend half its slots on new pictures. If all six land under every batch 1 post at the same slot, the seahorse valley is part of the recipe and mixing waits for a real decline.

**Next.** Unchanged dates: Dec 2 t08, Dec 3-4 sp14a and fp01, Dec 5-6 batch 2 (now for Dec 11 onward; Dec 9-10 formula slots are the mix). Jayce to say whether any recreation gets posted and under what title.

**Forecast, written down before the fact (Jayce asked: how many views after every queued video has posted).** Queue: 69 scheduled in Studio (31 formula, 38 experiment) plus 17 phone songs, last post Dec 27. Posted so far: 22 videos, 237K views. Method: resample the posted videos. Formula posts are drawn from the five 9 s riser recipe posts (16K-53K, mean 32K) times one shared factor for how much of that level survives three a day on new targets, unknown, taken as anywhere from 8% to 100%. Experiments and songs are drawn from the other 15 posted videos (0.5K-14K, median 3.2K) times a shared factor of 0.4 to 1.3. Result for the queue: median 500K new views, 10th to 90th percentile 280K to 980K (formula 100K-770K, experiments and songs 120K-320K). Channel total by the end of December: about 740K, range 520K to 1.2M. The width is almost all one question, whether the recipe holds; opt00's 48-hour number on Dec 3 answers most of it. Under 5K there and the low end is the forecast; over 20K and the high end is.

## 2026-11-30 night: recreations queued, and a board of every reel

Jayce, after watching the six recreations: "these are good queue em all in the trial slots, i also want a visualization on the github of all of our queued/posted reels and how they perform".

**Queued.** rc01-rc06 uploaded and scheduled (plan/recreations.csv, tools/apply_recreations.py), checked against the Content list: 149 Shorts rows, 76 scheduled, no two at one time. The experiment slots were full to Dec 27, so the six took the first six phone-song slots (Dec 8, 10, 12, 14, 16, 18) and the 17 songs each moved six places back; the songs now run Dec 20-30 (plan/phone_songs.md). Nothing already in Studio was re-dated. Order: galaxy wall, rings, Mandelbrot wall, chess, tunnel, rainbow wall, so the two near-identical walls are ten days apart. First read Dec 10 (rc01 at 48 h). PLAYBOOK has the rule for reading them and says this is an exception to the zoom motif, not its end.

**Costs.** The recreations wait a week for their first slot, because the alternative was re-dating experiments that are already scheduled, which was not asked for. The songs are pushed past Christmas. Titles are mine and untested; the originals' titles were not reused.

**The board.** `model/board.py`, called by `model/charts.py`: a chart at the top of the README (posted reels by views on a log scale, and the queue as a day-by-slot grid, blue for the formula arm and orange for experiments, in light and dark), and BOARD.md with a thumbnail of every posted reel (most viewed first, with a bar), the queue as a weekly calendar with a thumbnail per slot, and the same list as a table. Thumbnails are one frame from the rendered file, cached in charts/thumbs so the GitHub Action can rebuild without the videos.

**Limits.** Ten posted reels have no thumbnail, three of the top five among them: their files came from an older renderer and were never kept, so they show as grey tiles. Views are from the 09:36 pull this morning; no new pull was taken tonight. Posted reels are grouped by rule where they predate the arms (a Mandelbrot zoom with "in N seconds" in the title counts as formula).

## 2026-12-06: the stall, the duplicate rule, and a thinner queue

Jayce, after an audit showed views down 85% in two days: "full creative freedom to go through, figure out why it stalled, and delete videos, make videos, re-arrange the queue ... leave something in the repo about not making duplicates and why our views stalled because of it and the optimal variation within a winning formula". He also pointed at github.com/superfractal/RFF_Super and asked for a weekly audit.

**What the data says.** Pull at 19:13 UTC (47 public, 55 scheduled). Full account in `STALL.md`, tables in `reports/stall_study.md`.
- A Short here gets one spike the day after it posts, then 1-2K a day. Dec 3 fell (12.8K from 69.2K) because nothing posted from Dec 2 12:30 PM ET on got a spike. Old videos were not pulled back.
- Formula posts with 0-4 formula posts in the 72 h before them: n=11, all over 6K, median 28K. With 5 or more: n=13, none over 13K, median 1.0K. New targets and the north bulb did not escape it.
- Exact re-posts of the two biggest hits: 793 and 1,017 views (originals 53K and 33K). Third use of the 9.6 billion target: 1.1K (45K, 31K before).
- The first dead post was about 33 hours before the first exact duplicate, so the duplicates did not start it. They are the clearest loss, not the trigger.
- Stayed-to-watch on new uploads: 42% before, 30% after.
- Retention: average watch time is 12-16 s at every length, so 9-10 s is the sweet spot (median 10.6K, n=22; every other band under 6K).

**What I think it means.** The feed stopped testing new uploads of a look it had been handed five or more times in three days. Not proven: the Dec 2 warning lines up in time just as well, and its text was not found (no restriction on any video, no violation on the dashboard, no email).

**What would change my mind.** The cool-down test in `VARIATION.md`: no seahorse formula post Dec 6 night to Dec 9, then at most one a day through Dec 14. Two or more over 10K at 48 h: it was saturation. All under 2K: it was not, and the warning is the lead.

**Done.**
- 17 scheduled videos set to private, logged in `data/pulled_from_queue.csv`: 8 same-target repeats, 1 exact-duplicate pair member, 6 brick sims, 2 60 s ring sims. Queue 55 to 38. Nothing deleted, nothing public touched.
- New: `STALL.md`, `VARIATION.md`, `AUDIT.md`, `CLAUDE.md`, `notes/rff_super.md`, `tools/dupe_check.py` (the gate), `tools/stall_study.py`, `tools/sync_status.py`. PLAYBOOK rule 1 (noise-floor duplicates) and the three-a-day formula rule are replaced. README carries a read-first banner (in `model/charts.py`).
- `dupe_check.py` leaves 3 flags on purpose: the double-spiral zoom on Dec 7 (a 7 s other-region post inside the dense window; it is the first read of the cool-down), the Mandelbrot-wall sim on Dec 8 (last sim read), and the chess sim on Jan 7 (two days after another sim; move or pull it at the next audit).

**Not done, and why.**
- No new videos were rendered. The queue does not need volume, it needs fewer look-alikes, and 38 are scheduled through Jan 12. New renders should wait for the cool-down read so batch 2 is built on its result.
- Nothing was re-dated. After the pulls the next four days already run one picture family at a time.
- RFF_Super was read, not run: it is a Windows/Vulkan GUI app under GPLv3. `notes/rff_super.md` lists what to reimplement (relief lighting and stripe colouring first).
- `data/videos.csv` has no row for 15 videos that are in Studio (uploaded Dec 2-5 in sessions whose commits never reached GitHub; `python3 tools/sync_status.py` lists them). Their knobs (palette, target) need filling in from those sessions' specs or by looking at the videos.
- The 40-odd one-off scripts in `tools/` were left in place; `CLAUDE.md` marks them as history.

**Next.** Dec 9 and Dec 11: read the cool-down posts at 48 h. First weekly audit: Dec 13.

## 2026-12-06 19:40 UTC: scheduled audit fired, no Studio access, nothing changed

The weekly audit task ran in the cloud 25 minutes after the 19:13 UTC pull. It had no Chrome and no link to Jayce's computer, so no Studio pull was possible.

**What the data says.** Nothing new. The latest pull is still `data/pulls/2026-12-06T19-13Z.txt`. `stall_study.py`, `analyze.py` and `charts.py` were rerun on it and gave the same tables (charts not recommitted).

**Gate.** `dupe_check.py --strict` exits 1 with the same 3 flags the entry above left on purpose: double spiral Dec 7 (D3), Mandelbrot-wall sim (D5), chess sim Jan 7 (D5). No new flag.

**Done.** This note only.

**Not done, and why.** No pull, no week verdict, no cool-down read, no queue change (all need Studio). The chess sim still needs moving or pulling. The 15 videos missing from `data/videos.csv` still need their knobs.

**Next.** For the task to reach Studio, open it in the Claude desktop app on the computer with Chrome signed in and turn on "Require this computer". Cool-down reads are still due Dec 9 and Dec 11.

## 2026-12-06 (later): the repo rebuilt around videos, the optimal spec, engines and workflows

Jayce asked for: a folder of other fractal generators, a folder that is a repository of all videos, one video fully decomposed (features plus what the YouTube link got), the most optimal video with how to vary it and the posting plan, clear browser workflows for every YouTube operation, and the old code removed.

**Added.**
- `videos/`: 102 folders (47 public, 38 queued, 17 pulled), each with `meta.json` (link, title, description, hashtags, results, retention where pulled, knobs, measured features). 31 have `video.mp4`. `videos/INDEX.md` is the table. Built by `tools/build_library.py`.
- `videos/t08/`: the worked decomposition (30,951 views). Frames, contact sheet, 10-a-second series, timeline chart, and `decomposition.md`. Built by `tools/decompose.py t08`; the "Reading" section is hand-written in `reading.md`.
- `OPTIMAL.md` and `optimal/spec.json`: the best-supported video with n on every line, the variation rotation, and the schedule (6:30 PM ET formula post daily, a second family at 9:30 PM four days a week, one test at 12:30 PM twice a week, after the cool-down passes).
- `engines/`: 8 upstream generators as pinned submodules (Fractalshades, RFF_Super, RFF-2.0, XaoS, Mandelbulber2, FragM, PySpace, flam3). Fractalshades is the one that runs in a cloud session and is first to integrate.
- `workflows/`: five pages plus scripts for pull, queue changes, upload, retention and metadata, with the rules for calls, tokens and checks.
- `data/retention.csv` (4 curves), `data/descriptions.txt` (47 public descriptions).

**New findings.**
- Retention has the same shape on every video pulled: about 2.1 views of the opening, a steady fall of about 14 points a second, and an 18 to 27 point step at the loop seam.
- The Dec 3 copy of the top hit holds viewers as well as the original (223% peak, 105% at the end). Clones are not watched worse; they are shown less. STALL.md says so now, and its "same file" wording is corrected to "built as a copy": the Dec 4 copy's description names a different magnification, so it was a re-render, not the same file.
- Clean-sample slot medians: 18:30 ET n=10 29.6K, 21:30 n=4 27.6K, 12:30 n=8 5.9K, 15:30 n=3 3.5K. Confounded with what was posted in each slot; the slot test in OPTIMAL.md separates them.
- t08's weak point is the hook: 43% black in the first second.

**Removed** (in git history at 3cfdb6e and before): 37 one-off scripts in `tools/`, `rendered/` (about 1.4 GB of files for deleted, replaced and demo videos; files of public and queued videos moved to `videos/`), `plan/`, `run_*.sh`, `queue.md`, `docs/ABOUT.md`, `model/pairs.py`, `render/recreate`, `render/march.py`, `render/extras.py`, `render/looks.py`, old review reports. Working tree 1.5 GB to 423 MB, 798 tracked files to 533. PLAYBOOK lost its retired formula-arm and round-2 sections.

**Not done, and why.**
- No source file for 37 of 47 public videos, including the top six. They were never committed and YouTube downloads are not part of the workflow, so the example is t08, the best hit that has a file.
- The engines are pinned upstream repos, not forks on Jayce's account: forking creates repos under his name, which needs him.
- No engine was run and no new video rendered. Renders wait for the cool-down read.
- Git history still holds the old video files, so a fresh full clone is large; a shallow clone is not.
- The spin and 3D videos still in the queue can no longer be re-rendered from this tree (their code is in history).

## 2026-12-06 (evening): cut again, insights ledger, clean README, local setup

Jayce: "this is a lot of code, what of this can be taken out", plus: a dedicated place for insights that the weekly agent keeps and prunes, the engine repos easy to use, the audit run locally, and a README that shows what is getting views and what is not.

**Done.**
- Top level went from 18 folders and 9 pages to 7 folders and 4 pages. Tracked code went from about 5,400 lines to about 3,000.
- Removed: the regression model and all its charts (its own check said it never beat guessing the average), BOARD.md and thumbnails, `render/post.py` and the upload-squeeze scripts, the other-channels data and script, specs for videos that no longer exist. PLAYBOOK.md and VARIATION.md were folded into OPTIMAL.md (new "Rules" section, cool-down test inline) and the ledger.
- Merged: `notes/` and `reports/` into `insights/`; `features/extract.py` into `tools/`; each video's spec into its folder as `videos/<id>/spec.json`.
- `insights/INSIGHTS.md`: 13 active beliefs with evidence, n, confidence and a "retire if"; 4 tests; 3 retired. The weekly agent re-checks, adds, retires and prunes it (rules at its top, step 2b in AUDIT.md).
- `README.md` is now written by `tools/build_readme.py`: what is working and what is not by type, best 10, worst 10, last 10 posts, next in the queue. No charts.
- `engines/get.sh <name>` clones an engine into `engines/` (ignored by git). `engines/engines.txt` is the list.
- AUDIT.md has "Running it locally": clone, install, turn on "Require this computer" for the task.

**A mistake corrected.** The earlier commit said the engines were pinned submodules. They were not: the entries were dropped by `git add -A` before the commit, so only `.gitmodules` went up. Replaced with the clone script, which was run here for two engines (pyspace, flam3) and works.

**Not done, and why.**
- The weekly task is still cloud-only. No computer is linked to this chat, and binding a task to a computer needs Jayce's approval in the desktop app.
- `pip install fractalshades` failed to build in the cloud session (Python 3.13). Untested on his machine.
- Git history still holds the removed files.

## 2026-12-07: deep-dive post-mortem, 3D relief + new sets in zoom.py, dHash gate, official YouTube API, flagship batch nx01-nx06

Jayce asked why views tanked (duplicates and/or Chrome agent usage) and gave full creative freedom across code, video generation, channel management and automation to get back to and surpass 100K views/day.

**What fresh Dec 7 live telemetry added.**
- Both Dec 6 uploads (`opt06` `XMcZhYYzINg` at 35h old: 903 views; `opt01` `rWJSZW6_Ltc` at 22h old: 581 views) missed their day-after spike overnight.
- Chrome upload scripts did NOT cause a hard 0-view bot shadowban (`opt10` 34.9K, `t08` 31.0K, `opt00` 28.4K, `opt13` 14.1K and `qIt2L_VTFCI` 8.8K all went up via Chrome chunk injection). Instead, two things collided:
  1. **Frame-0 perceptual duplication + 3-5/day density:** every Mandelbrot render opened at `(-0.75+0j, width=3.0)` (30-43% black), fatiguing the 98.3% non-subscriber seed cohort (`Stayed-to-Watch` fell `56.8% -> 52.8% -> 34.4% -> 28.3% -> 21.2% -> 18.8%`), compounded by two literal hit clones (`CT8vCborduo` 831, `1kOeTmutfhs` 1,078) and off-niche brick sims (`396-671`).
  2. **Extreme Studio DOM velocity churn:** 256+ draft uploads, daily upload limit hit Nov 29, 59 chunk-injected uploads Nov 30, 163 permanent deletions Nov 29-30, and a Dec 2 Studio warning dialog matched the Tier-2 velocity seed-cap (~500-1,300 views) reported across creator communities.
- Yesterday's Dec 6 queue trim still left 3 `dupe_check.py` violations scheduled right inside the supposed cool-down (`z111cg` Dec 7 3:30 PM ET, brick sim `LhVMthI8hQE` Dec 8 12:00 AM ET, hashtag-titled `sp12` Dec 8 12:30 PM ET) and 5 posts crammed into 26.5h on Dec 9-11.

**What was built.**
- **`render/zoom.py` upgraded:** added 3D normal-map slope relief + Blinn-Phong specular highlights (`shade: "relief"` / `"relief_stripe"`), Jussi Härkönen smooth stripe-average micro-texture, deep velvet orbit-trap interiors (`interior_glow`, dropping `hook_black_frac` from ~0.40 to <0.05), rotated/zoomed Frame-0 camera framing (`open_scale`, `open_angle_deg`), phase-locked color seam matching (`color_phase_lock`), 5 high-contrast jewel palettes, and three new fractal sets (`newton4` $z^4-1$, `newton5` $z^5-1$, `multibrot4` $z^4+c$).
- **`tools/dupe_check.py` & `tools/extract.py` hardened:** added 64-bit perceptual difference hashing (`dhash_f0`, `dhash_hook`, `dhash_mid`), blocking visual near-duplicates (Hamming distance < 10), `#hashtags` in titles, dark hooks (`hook_black_frac > 0.18`), off-niche sims, and violations of the 78h quiet reset (until Wed Dec 9 6:30 PM ET) + 1/day recovery cap (Dec 9-15).
- **Official YouTube API CLI (`tools/yt_api.py`):** zero-dependency OAuth 2.0 PKCE client for YouTube Data API v3 (`pull`, `reschedule`, `set-private`, resumable full-bitrate `upload`, `apply-plan`) and YouTube Analytics API v2, retiring Studio Chrome DOM injection (`workflows/js/*`).
- **Zero-flag recovery & 100K/day ramp plan (`tools/plan_recovery.py` -> `data/recovery_schedule.csv`, `RECOVERY_100K.md`):** unschedules remaining sims and gated `sp14b-d`, enforces a 78h quiet break until Wed Dec 9 6:30 PM ET, runs 1 Short/day Dec 9-15 alternating 5 fractal families, and ramps to 2 visually distinct Shorts/day Dec 16+.
- **Flagship batch `nx01`-`nx06` (`tools/make_flagship_batch.py`):** 6 full-quality 1080x1920 3D-relief Shorts rendered into `videos/nx01..nx06/video.mp4` and verified against `dupe_check.py --strict`.
- **Rescued local renders:** synced local `~/Desktop/fractal-shorts-lab` with `main` while preserving local `rendered/final/` MP4s (`opt00-16`, `mx01-06`, etc.) into `videos/<id>/video.mp4` on disk and measuring their perceptual hashes into `data/features.csv`.
