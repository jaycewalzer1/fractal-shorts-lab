# fractal-shorts-lab: where to start

This repo runs Jayce's YouTube Shorts channel (JJ, @jjwalzer, fractal zooms). Views are the metric.

Read in this order:
1. `OPTIMAL.md`: the best-supported video, how to vary it, when to post.
2. `STALL.md`: why views fell on Dec 2 2026 and the no-duplicates rule. Not optional.
3. `VARIATION.md`: what to hold and what to change inside the recipe, and the open test.
4. `notes/journal.md` (last entry first): what was decided and why.
5. `workflows/README.md` before touching YouTube. `AUDIT.md` for the weekly audit. `PLAYBOOK.md` for how to judge results.

Map:
- `videos/`: every public or queued Short, one folder each (`meta.json`, `video.mp4` when we have the file). `videos/INDEX.md` lists them. `videos/t08/` is the worked example of a full decomposition.
- `optimal/spec.json`: the optimal video as a spec template.
- `engines/`: other fractal generators as pinned submodules, one per kind of picture. `engines/README.md` says which can run where.
- `workflows/`: how an agent does each YouTube operation in Chrome (pull, queue, upload, retention, metadata) with scripts in `workflows/js/`.
- `data/`: `videos.csv` (one row per video ever made, every knob), `snapshots.csv` (one row per public video per pull), `studio_content.csv` (Studio's list at the last pull), `retention.csv`, `descriptions.txt`, `features.csv` (measured from files), `pulled_from_queue.csv`, `pulls/` (raw), `batches/` (old batch designs), `external/` (other channels).
- `tools/`: `dupe_check.py` (the gate), `ingest_studio.py`, `sync_status.py`, `stall_study.py`, `build_library.py`, `decompose.py`. That is all of them.
- `features/extract.py`: measures picture and sound features from a file.
- `render/`: `zoom.py` (the renderer), `loop.py`, `post.py`, `asmr.py` and `swap_audio.py` (sound), `chunk.sh`. `specs/`: per-video JSON.
- `model/`: `analyze.py` (fits, writes `reports/latest.md`), `charts.py` (rebuilds charts and README.md; never edit README.md by hand), `board.py` (BOARD.md), `external.py`.
- `notes/`: `algorithm.md`, `external_findings.md`, `audience_watch.md`, `rff_super.md`, `loops.md`, `formats.md`.

After any pull or queue change, in this order:
`tools/ingest_studio.py <pull>` -> `tools/sync_status.py` -> `tools/build_library.py` -> `tools/dupe_check.py --strict` -> `model/analyze.py` -> `model/charts.py`.

House rules:
- Never post the same picture or title twice. One formula post a day.
- Every upload is 1080x1920 and its file is kept at `videos/<id>/video.mp4`.
- Taking something out of the queue means setting it private and logging it, never deleting.
- No code copied from a GPL engine into this repo.
- Removed on 2026-12-06 and recoverable from git history (commit 3cfdb6e and earlier): one-off batch scripts in `tools/`, `render/recreate`, `render/march.py`, `render/extras.py`, `render/looks.py`, `rendered/`, `plan/`, old review reports.
- Write for Jayce: verdict first, short, plain, numbers with their n.
