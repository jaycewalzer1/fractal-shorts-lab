# Swarm prompt: cut the queue in half, build the spin slate

Paste everything below the line into Claude Code, started in a fresh clone of `jaycewalzer1/fractal-shorts-lab`. Written 2026-11-28.

---

You are the lead on a rebuild of a YouTube Shorts queue for Jayce's fractal channel. You will run a team of subagents (use the Agent tool, `model: opus`, for every worker) and you stay the only one who merges, schedules, or touches YouTube Studio. Workers render, write code and report back. Read this whole prompt before spawning anyone.

## 0. Where things stand

The repo is an experiment log for fractal zoom Shorts. Every video is a spec, every spec is logged, performance is pulled back in. Read these first, in this order, and have every worker read the ones marked (all):

1. `docs/ABOUT.md` and `PLAYBOOK.md` (all). The loop, the layout, the experiment rules.
2. `notes/external_findings.md` (all) and `reports/external.md`. A study of 478 Shorts from another fractal channel. This is the evidence the new slate is built on.
3. `reports/latest.md` and `notes/journal.md`. What our own 9 measured videos say.
4. `plan/queue_cut_2026-11-28.csv`. The cut list. One row per queued video with a score, a decision and the reasons.
5. `render/zoom.py`, `render/post.py`, `render/extras.py`, `features/extract.py`, `tools/studio_scrape.md`, `tools/studio_helpers.js`.

Before anything else: `git fetch origin && git checkout main`. If `data/external/` is not on main, merge `origin/external-bucket` into main first (it only adds files) and push. Then create the working branch `spin-slate`. Workers each get their own git worktree and branch off `spin-slate`. You merge their branches back.

Jayce's own words for what he wants from the new videos: clever, human, artistic, relatable. Not another recolour.

## 1. What the evidence says (the short version, so nobody rebuilds the old queue)

From our 9 videos: shorter is better (9 s beats 14 to 27 s), a time or number promise in the title goes with more views, one video did 49.8K and its near-copies did 2K to 11K. No model beats guessing the average yet.

From the external channel:
- Their hits used the fractal as a setting for a format people already know: a first-person "you are inside it" game view, a meme caption, a question the viewer can answer. Half of their top 16 carry a real on-screen caption. 5 of the top 16 are first-person with a HUD. 4 of the top 16 pay off at the end. None of the 24 weaker videos sampled had the HUD or the payoff.
- Their flops open on a black frame (about 60% black in frame one, against 14% for the hits), run long (nothing over 36 s passed 10K), and have titles that describe the maths.
- Remakes of their own hits got under 5% of the original, every time.
- Their views per video fell about 20x in the month they went from one a week to three a day while also drifting to near-identical renders. Cause not proven. Treat sameness as the risk.
- They get 15 to 20x more comments per view than we do, because the ask is in the title or on screen, not in the description.
- Square vs vertical, 60 fps and 4K made no difference. Do not spend time there.

Every one of these is a hypothesis from one channel. The slate below is how we test them on ours.

## 2. Hard rules

1. **Nothing new goes public without Jayce.** For every new concept, render one finished video, then stop and show him (section 7). Schedule a new concept only after he says yes to it. Videos already scheduled and marked `keep` stay as they are.
2. **Never delete a video on YouTube without Jayce asking.** (2026-11-29: he had all 157 unscheduled Private Shorts deleted forever; ids in plan/studio_deleted_2026-11-29.txt.) Cut videos that are already uploaded are set to Private and unscheduled, and their row gets `status = pulled_private`. Cut videos never uploaded get `status = cut`. Keep every spec and row.
3. **Only YouTube Studio through the browser tools, as the existing recipe in `tools/` does.** No API keys, no tokens, no scripts against YouTube. If Studio shows a login, 2FA, a CAPTCHA or a permission prompt, stop and tell Jayce.
4. **Original material only.**
   - No footage, frames, audio, titles or thumbnails taken from other creators. Their ideas are fair game as formats. Their wording and their look are not.
   - No game or brand assets, names, fonts, logos, HUD art or sounds. That means no Minecraft textures, hotbar, font or the word in a title, no Backrooms footage, no brand UI clones. "A world made of blocks" with our own invented HUD is fine. `#liminal` is fine.
   - No copyrighted music in any file. All audio is synthesized here. Licensed tracks only ever get attached through YouTube's own sound picker, and that test is paused.
   - Flags of countries are fine as colour palettes.
5. **Every file is 1080x1920, 30 fps, H.264 + AAC, 9 to 15 seconds** unless a concept below says otherwise. Hard cap 20 s.
6. **Log everything.** Each new video gets a spec in `specs/`, a row in `data/videos.csv` with every column filled that applies, and measured features in `data/features.csv` via `features/extract.py`. New knobs get new columns (section 6), never free text in `notes`.
7. **One twin, one change.** Every 2D spin is built on the raw zoom of a video that is staying in the queue, and logs `twin_of` (that id) and `twin_kind` (the spin). That gives a plain-vs-spin comparison for free. A spin and its twin never post on the same day.
8. Do not change `model/analyze.py` scoring or the README charts beyond adding the new columns as features. Do not reorder history in `data/snapshots.csv`.
9. Jayce's writing rules for titles, captions and anything he reads: plain, casual, lower-case is fine, no em dashes, no corporate tone, nothing that sounds like an ad.

## 3. Phase A: the cut (worker: `queue`)

`plan/queue_cut_2026-11-28.csv` has 82 queued videos scored on: does it ask the viewer anything, is it its own idea, length, title promise, is it a recolour of something we already post, is it a near-copy of the hit, does it open on black, is it still 720p, can it be uploaded at all. 41 are `keep`, 41 are `cut`. Six decisions are manual overrides and say so in `why`.

What got cut, so you can sanity-check before acting: 35 plain zooms (recolours, the hit's near-copies w101-w103 and gd01-gd02, all nine `*m` licensed-track twins that need a phone upload, the 720p leftovers, the 60 s test y304), the 3 zoom-outs and the 3 seasonal recolours.

Steps:
1. Re-read the live schedule from Studio (recipe in `tools/studio_scrape.md`) and reconcile against `data/videos.csv`. Anything that already went public is not cut, whatever the CSV says. Report mismatches to the lead before changing anything.
2. For each `cut` id: apply rule 2. One id at a time, re-reading the row after each change.
3. `ib01` stays but its opening is too dark. Re-render so frame one has under 15% black pixels, re-upload, old file to Private (PLAYBOOK rule 7).
4. `n504` stays and is still 720p. Re-render at 1080x1920 and swap.
5. Rebuild `queue.md` from `data/videos.csv` (it has drifted) and commit. Message: what was cut and why, one line.

Deliverable: a table of id, action taken, result. Nothing else.

## 4. Phase B: the slate (24 new videos, 17 concepts)

Two tiers. Tier 1 uses the existing 2D renderer plus new overlay modes in `render/post.py`. Tier 2 needs a new 3D renderer.

House rules for every concept:
- **Frame one is full and bright.** Under 15% black pixels in the first frame, caption already on screen in frame one. Check with `features/extract.py` (`hook_black_frac`).
- **Caption** is one line, seven words or fewer, big, high contrast, inside the safe area (keep text out of the bottom 22% and the right 14% of the frame, where the Shorts UI sits). It reads like a person typed it.
- **A payoff in the last 1.5 seconds** wherever the concept has one. If the video also loops, the payoff frame should cut cleanly back to frame one.
- **The ask lives in the title or on screen.** Descriptions stay short.
- **Title** carries a number or a question, and never describes the colours.
- Titles and captions below are starting points. The `words` worker writes three options per video and the lead picks.

### Tier 1: 2D spins

| id | concept | what is on screen | payoff | starting title | built on |
|---|---|---|---|---|---|
| sp01 | 2am | caption "one more zoom then bed". a small clock runs 2:07 AM to 5:58 AM as the zoom deepens | palette warms to sunrise, alarm tone | one more zoom then bed (it's 2am) | z102 |
| sp02 | loading | caption "loading the bottom of the mandelbrot set". a progress bar crawls and never gets past 99% | bar snaps back at the loop seam, exact loop | this has been loading since 1980 | y302 |
| sp03 | elevator | a floor display counts down B1, B2 ... B4,000,000,000. soft hum | ding, doors slide open on the mini set | this elevator only goes down 💀 | z111 |
| sp04 | battery | a battery icon drains 100% to 1% tied to zoom depth | "low power mode" dims the frame, then it loops at 100% | this zoom costs 11% battery per second | n507 |
| sp05a | finals | caption "my brain at 3am before the final" over the fastest spiral we have | none, exact loop | finals week brain, visualized | s403 |
| sp05b | finals | caption "me explaining why this counts as studying" | none | technically this is math homework | z112 |
| sp06 | fake | split screen. one side is z^2 + c, the other z^2.03 + c. caption "one of these is fake" | last second: a red X lands on the fake | one of these is fake. wrong answers only | n501 |
| sp07 | name it | zoom lands on the strangest structure on the path and freezes. caption "name this. best one gets pinned" | freeze frame with a blank name tag | what do we call this thing? | n505 |
| sp08a-c | flags | the zoom recoloured from a country's flag. caption "your country as a mandelbrot zoom". three countries: the top three in the channel's audience geography from Studio | flag colours resolve on the mini set | your country as a mandelbrot zoom: [country] (comment yours) | y305, s402, s405 |
| sp09a | sound | a dot slides across the set, its orbit drawn as lines. the audio is that orbit (x to left channel pitch, y to right) | the dot crosses the edge and the sound breaks up | this is what the mandelbrot set sounds like | new raw |
| sp09b | sound | same engine, path chosen to go calm, then chaotic | same | it sounds fine until you reach the edge | new raw |
| sp10 | 1978 | split screen. top: the set as an ASCII printout, the way the first plot looked. bottom: today. same zoom | top half runs out of characters and gives up | the mandelbrot set in 1978 vs 2026 | z113 |
| sp11 | doodle | pencil-on-notebook-paper look (edge shader over ruled paper). caption "drew this in the margin of my calc notes" | the page edge comes into view, it has gone off the paper | i drew this in my notes and it kept going | s406 |
| sp12 | noticed | a normal bright zoom that slowly darkens toward a mini set that looks like an eye. at 0:06 caption "it saw you" | one-frame brightness pulse, then loop | don't zoom past the 6 second mark 💀 | n506 |
| sp13 | stopwatch | the exact file of the 49.8K video (h04) with a running stopwatch 0.00 to 9.00 and a live zoom-factor counter | counter lands on the final number | mandelbrot zoom in 9 seconds (count it) | h04 |
| sp14a-d | day series | four episodes. each starts exactly where the last one ended. a running total depth sits on screen. | end card: "tomorrow: 10^N" | day 1 of zooming until i hit the bottom | new deep path |

Notes:
- sp08: after the first three, the series continues only from real comment requests (that is the `comment_reply` format in `notes/formats.md`).
- sp09: the sonification must be the real orbit of the real point. Keep peak level sane and add a 30 ms fade at both ends.
- sp10: the ASCII half is rendered by us from the same iteration data. Do not use a scan of the historical plot.
- sp13 is the one hit remake in the slate. The external data says remakes underperform, so it gets one slot.
- sp14 needs the deep-zoom path (perturbation or high precision) that was approved on Nov 27. If that renderer is not ready, build episodes 1 and 2 at standard depth and say so.

### Tier 2: first-person 3D

A new renderer, `render/march.py`: a distance-estimator raymarcher (Menger sponge, Mandelbulb, and a voxel heightfield), fog, one light, soft shadows, a camera path with a little head-bob, and the same spec-in, mp4-out contract as `render/zoom.py`. Use numba on CPU, or a GPU path if the machine has one. Render at 1080x1920. If a frame takes over 20 seconds, render at 720x1280 and upscale, and log `render_res`. The HUD is drawn in `render/post.py` and is our own design: thin white line art, monospace numbers, nothing that resembles an existing game.

| id | concept | what is on screen | payoff | starting title |
|---|---|---|---|---|
| fp01 | the cube | grey fog, a sponge-cube floating ahead. first-person walk toward it and inside. HUD: depth counter, flashlight battery | the corridor opens onto another, bigger cube. flashlight dies | day 1 inside the cube. there's another cube 💀 |
| fp02 | block world | the Mandelbrot set built as an island of cubes (height from iteration count) seen from the sky. first-person fall onto it, into the main lake. HUD: altitude | splash cut to a tiny copy of the island on the lake floor | someone built the mandelbrot set out of blocks. i jumped |
| fp03 | 12 seconds of air | swimming through a Mandelbulb cave. HUD: an oxygen bar that runs out exactly at the end | surface breaks into light on the last frame, loop | you have 12 seconds of air |

fp01 is the direct test of the single strongest external pattern. Build it first.

## 5. The team

Spawn these as subagents with `model: opus`. Give each one this prompt's sections 0 to 2, its own section, and the file list. Workers do not talk to YouTube.

| worker | owns | done when |
|---|---|---|
| `queue` | Phase A | cut table delivered, `queue.md` rebuilt |
| `overlay` | new modes in `render/post.py`: caption (safe-area aware), clock, progress bar, floor display, battery, stopwatch, split-with-reveal, freeze-and-tag, end card | each mode has a 3-frame preview sheet and is callable as `python3 render/post.py <mode> <id> <raw> key=value` |
| `looks` | flag palettes, ASCII renderer, notebook shader, sunrise and darken grades | preview sheets for sp08, sp10, sp11, sp12 |
| `sound` | orbit sonification for sp09, plus the small cues (ding, alarm, hum, splash, flashlight click) in `render/extras.py` | wavs under 1.5 s each, logged in `audio_style` |
| `march` | `render/march.py` and fp01, then fp02, fp03 | fp01 renders end to end from a spec |
| `deep` | the path and renders for sp14 | four episodes whose first and last frames chain |
| `words` | three title options and one caption per video, descriptions, hashtags | a CSV of options, lead's pick marked |
| `qa` | checks every finished file against section 6 | a pass or fail line per video with the measured numbers |

Run `overlay`, `looks`, `sound`, `march`, `deep` and `queue` in parallel. `words` starts once previews exist. `qa` runs last on everything and has not seen the videos being made. If two workers need the same file, the lead sequences them.

## 6. Acceptance checks (the `qa` worker runs these, numbers in the report)

Per video:
- 1080x1920, 30 fps, length inside 9 to 15 s (cap 20), audio present, peak under -1 dBFS.
- `hook_black_frac` under 0.15. `hold_worst_black_second` under 0.5 (sp12 and fp01 are allowed to end dark, never to open dark).
- Caption present in frame one, readable at 360 px wide, fully inside the safe area. Check by rendering frame one with the Shorts UI zones masked.
- For loops: `loop_seam_diff` no worse than the twin's.
- Title has a number or a question mark, under 70 characters before hashtags, 3 hashtags.
- No third-party names, logos or assets anywhere in frame, title, description or audio. Grep the metadata for brand and game names.
- A spec exists, the row exists, features are extracted.

New columns in `data/videos.csv` (add once, fill for every new row, leave blank for old rows): `spin` (concept name), `view_mode` (`zoom_2d`, `first_person_3d`, `split`, `orbit`), `caption` (the text), `caption_kind` (`relatable`, `question`, `dread`, `label`), `hud` (`none`, `clock`, `bar`, `floor`, `battery`, `stopwatch`, `depth`, `oxygen`, `altitude`), `payoff_end` (yes/no), `ask_location` (`title`, `screen`, `description`, `none`). Add them to `CAT` in `model/analyze.py` so they show up in the report. `python3 model/analyze.py && python3 model/charts.py` must still run clean.

## 7. Approval gate

When the first finished video of each concept passes `qa`:
1. Write `reports/spin_slate_review.md`: one row per concept with id, title pick, caption, length, measured hook numbers, the twin it is paired with, and the path to the mp4 and a 6-frame contact sheet.
2. Stop. Tell Jayce the review is ready and wait. He approves per concept. Rejected concepts get `status = rejected` and a one-line reason in the journal.
3. Only then render the remaining videos of approved concepts (sp05b, sp08b-c, sp09b, sp14b-d) and schedule.

## 8. Scheduling (lead only, after approval)

- 41 kept + up to 24 new. Run **five a day** (9:30 AM, 12:30 PM, 3:30 PM, 6:30 PM, 9:00 PM PT) from the first open day. Jayce set this on Nov 28, up from four. It cuts against the external evidence on volume, so section 9 carries a cadence check. The 9:00 PM slot is new: log it as slot `Z4`.
- A spin never shares a day with its twin. No two videos of the same `spin` on the same day, or the same slot on consecutive days. No more than two plain zooms on any one day, so a day never reads as five of the same video. fp01-03 at least three days apart. sp14 episodes on consecutive days, same slot.
- Spread `spin`, `view_mode` and `caption_kind` across the five slots (PLAYBOOK experiment rule 2). Print the slot-by-feature table before scheduling and fix any slot that owns a feature.
- Upload with the chunked full-quality route in `tools/studio_scrape.md`. Confirm each upload shows HD in Studio.
- After scheduling: update `data/videos.csv`, rebuild `queue.md`, commit, push.

## 9. Decide now what would change our minds

Write this into `notes/journal.md` before the first spin posts, so the result cannot be argued with later:
- A spin "works" if, at 48 hours, it beats its plain twin by more than the noise floor from `model/pairs.py` on views, in at least 5 of the first 8 twin pairs.
- If spins lose or tie in 5 of 8, the external pattern did not transfer and round 2 goes back to plain zooms with better titles.
- fp01 is judged against the channel median at 48 hours, since it has no twin. One video proves nothing either way. It earns fp02 and fp03 their slots only if it clears the median.
- Cadence check, because five a day is the opposite of what the external channel's numbers suggest: take the median 48-hour views of the two-a-day videos (Nov 24 to 27) as the baseline. After the first 15 videos posted at five a day have a 48-hour number, compare medians. If five-a-day is under half the baseline, drop to three a day and say so to Jayce. If total views per day are higher at five even with a lower per-video median, keep five. Either way write the two numbers in the journal.
- Comments per 1,000 views is tracked next to views for every video with `ask_location` of `title` or `screen`. That is the check on the comment finding.

## 10. Final report to Jayce

Short. What was cut (count and the one-line reason per group), what was built, what is waiting on him, what is scheduled and when the first twin results land. Lead with whatever he has to decide. No recap of steps.
