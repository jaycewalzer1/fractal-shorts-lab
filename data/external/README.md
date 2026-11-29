# data/external

Other channels' fractal Shorts. Kept apart from `data/videos.csv` on purpose: `model/analyze.py` and the README charts never read this folder. Another channel's views are a source of ideas to test on our own videos, not data to fit our model on.

| file | what | rows |
|---|---|---|
| `videos.csv` | one row per external Short: public stats on `snapshot_date`, format, and features derived from the title | 478 |
| `frames.csv` | brightness, saturation, black fraction, motion and loop seam measured from 8 frames of a sample | 40 |
| `inspection.csv` | what is on screen in the same sample, coded by eye: view mode, caption, how it opens, whether the end pays off | 40 |

Report: `python3 model/external.py` writes `reports/external.md`. Interpretation: `notes/external_findings.md`.

## Channels

| channel | channel_id | pulled | why |
|---|---|---|---|
| Infinity SI Channel | UC6dbfPvMhj2VeTt3ARJfCLQ | 2026-11-28 | all the fractal Shorts in Jayce's watch history that day |

## How it was collected

Signed-in browser on youtube.com, public pages only.

1. Channel Shorts tab, sorted Latest then Popular, scrolled to the end. Union of both lists.
2. Each video's watch page for exact views, likes, length, publish time, description length, keyword count and the largest stream size (`width`, `height`, `fps`).
3. For the frame sample: the Short was opened, paused, and 8 frames were read at 96 px (0 s, 0.5 s, 1 s, 15%, 35%, 60%, 85%, last). No video or audio file was saved, and no frames are stored here.

## Columns worth explaining

`videos.csv`
- `era`: `2025_low_cadence` (before Dec 2025, about one Short every 5.6 days) or `volume_era` (Dec 2025 on, up to 3 a day). Always compare inside one era.
- `views`, `likes`, `comments`: lifetime, as of `snapshot_date`. `comments` is rounded by YouTube above 1,000.
- `aspect`: `square` or `vertical`, from the stream size.
- `posts_same_day`: how many of their Shorts share that publish date.
- `t_*`: 0/1 title flags. What each one matches: `t_number` digit in title, `t_question` question mark, `t_why_warning` "this is why / don't / never / try not", `t_meme_relatable` PC, GPU, song, game, therapist and similar, `t_scale_claim` universe, infinite, bigger, smaller, `t_math_term` Julia, attractor, z^, equation and similar, `t_ask_viewer` which / do you / can you, `t_poetic` reality, dream, consciousness and similar.

`frames.csv`
- `group`: `top` (16 most viewed), `mid` (10 spread through the middle), `bot` (10 least viewed that are older than a month), `hist` (from Jayce's watch history).
- `open_*` first frame, `hook_*` mean of the first second (3 frames), `look_*` mean of all 8. Saturation is (max-min)/max per pixel, brightness is max channel, black is the share of pixels with max channel under 0.08. Same definitions as `features/extract.py`, far fewer frames.
- `loop_seam_diff`: mean absolute difference between first and last frame.

`inspection.csv`
- `view_mode`: `zoom_2d`, `flythrough_3d`, `first_person_game` (HUD or held item visible), `object_on_black`, `particle_sim`, `split_compare`, `multi_scene`, `pattern_static`, `screen_recording`.
- `caption`: `caption` (large text that frames the video), `small_label` (corner text), `none`.
- `opens_on`: `whole_object`, `inside`, `dark_tiny` (small object or nothing in a black frame), `title_card`.

## Adding a channel

Append rows to the three files with a new `channel` value and add the channel to the table above. Keep the same columns so `model/external.py` keeps working.
