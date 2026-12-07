# fractal-shorts-lab: where to start

This repo runs Jayce's YouTube Shorts channel (JJ, @jjwalzer, fractal zooms). Views are the metric.

Read in this order:
1. `RECOVERY_100K.md`: the active Dec 7 recovery & 100K+ views/day scaling plan, immediate execution commands, and decision gates.
2. `README.md`: what is working and what is not, right now.
3. `OPTIMAL.md`: the best-supported video, how to vary it, when to post, the rules.
4. `insights/INSIGHTS.md`: every current belief with its evidence, the tests running, what was retired. `insights/STALL.md` is the long account of the Dec 2 stall.
5. `insights/journal.md` (last entry first): what was decided and why.
6. `tools/yt_api.py` (and `workflows/README.md`) before touching YouTube — **use official OAuth Data API v3 (`tools/yt_api.py`), never Chrome DOM chunk injection**. `AUDIT.md` for the weekly audit.

Map (this is the whole repo):
- `videos/`: every public or queued Short, one folder each: `meta.json`, plus `video.mp4` and `spec.json` when we have them. `videos/INDEX.md` lists them. `videos/t08/` is the worked decomposition.
- `insights/`: `INSIGHTS.md` (the ledger), `STALL.md`, `stall_study.md` (generated tables), `journal.md`, and background notes (`algorithm.md`, `external_findings.md`, `audience_watch.md`, `rff_super.md`, `loops.md`).
- `workflows/`: one page per YouTube operation in Chrome, scripts in `workflows/js/`.
- `engines/`: other fractal generators. `engines/get.sh <name>` clones one; clones are ignored by git.
- `data/`: `videos.csv` (every video ever made, every knob), `snapshots.csv` (one row per public video per pull), `studio_content.csv` (Studio's list at the last pull), `retention.csv`, `descriptions.txt`, `features.csv`, `pulled_from_queue.csv`, `optimal_spec.json`, `pulls/` (raw), `batches/` (two old batch designs).
- `tools/`: `yt_api.py` (official OAuth YouTube Data/Analytics API CLI), `dupe_check.py` (the perceptual dHash + density gate), `plan_recovery.py` (`data/recovery_schedule.csv`), `make_flagship_batch.py` (`nx01-nx06` 3D relief batch), `ingest_studio.py`, `sync_status.py`, `stall_study.py`, `build_library.py`, `build_readme.py`, `decompose.py`, `extract.py` (picture, sound and dHash features from a file).
- `render/`: `zoom.py` (parametric renderer supporting 3D normal-map relief, stripe average, jewel interiors, color-phase seam locking, and `mandelbrot`/`julia`/`multibrot3`/`multibrot4`/`newton`/`newton4`/`newton5`), `loop.py` (loop seams), `asmr.py` (sound).

After any pull or queue change, in this order:
```
python3 tools/ingest_studio.py data/pulls/<stamp>.txt
python3 tools/sync_status.py
python3 tools/build_library.py
python3 tools/build_readme.py
python3 tools/dupe_check.py --strict
```
Then update `insights/INSIGHTS.md`.

House rules:
- Never post the same picture or title twice. One formula post a day.
- Every finding goes in `insights/INSIGHTS.md` with its n and what would retire it. Retire rows that stop being true.
- `README.md` and `videos/INDEX.md` are generated. Never edit them by hand.
- Every upload is 1080x1920; its file is kept at `videos/<id>/video.mp4`.
- Out of the queue means private and logged, never deleted.
- No code copied from a GPL engine into this repo.
- Do not add a script for a one-off job. If a job will not recur weekly, do it inline and write down the result.
- Write for Jayce: verdict first, short, plain, numbers with their n.

Removed on 2026-12-06, all in git history (commit e76da6e and earlier): the regression model and its charts (it never beat "guess the average"), BOARD.md, PLAYBOOK.md and VARIATION.md (folded into OPTIMAL.md and the ledger), `render/post.py` and the other format renderers, one-off batch scripts, `rendered/`, `plan/`, `specs/` for videos that no longer exist.
