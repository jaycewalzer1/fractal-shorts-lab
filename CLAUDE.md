# fractal-shorts-lab: where to start

This repo runs Jayce's YouTube Shorts channel (JJ, @jjwalzer, fractal zooms). Views are the metric.

Read in this order:
1. `STALL.md`: why views fell on Dec 2 2026 and the no-duplicates rule. Not optional.
2. `VARIATION.md`: what to hold and what to change inside the winning recipe, and the open test.
3. `PLAYBOOK.md`: how a review session runs, experiment rules, current beliefs.
4. `notes/journal.md` (last entry first): what was decided and why.
5. `AUDIT.md`: the weekly audit runbook.

Map:
- `data/videos.csv`: one row per video ever made, with every knob. `data/snapshots.csv`: one row per public video per pull. `data/studio_content.csv`: Studio's list at the last pull. `data/pulled_from_queue.csv`: what was taken out of the queue and why. `data/pulls/`: raw pulls.
- `tools/dupe_check.py`: the gate. Run with `--strict` before any upload or schedule change.
- `tools/stall_study.py`: reuse, density and retention tables from a pull into `reports/stall_study.md`.
- `tools/studio_pull.js`, `tools/ingest_studio.py`, `tools/studio_scrape.md`: getting numbers out of Studio.
- `render/`: the renderer (`zoom.py`), sound (`asmr.py`), looks, recreations. `specs/`: per-video JSON.
- `model/`: `analyze.py` (fits), `charts.py` (rebuilds charts and README.md; never edit README.md by hand), `board.py`.
- `notes/`: `algorithm.md` (what YouTube says and does), `external_findings.md` (other channels), `rff_super.md`, `loops.md`.
- Most other files in `tools/` are one-off scripts from past batches. They are history, not an API.

House rules:
- Never post the same picture or title twice. One formula post a day.
- Every upload is 1080x1920.
- Taking something out of the queue means setting it private and logging it, never deleting.
- Write for Jayce: verdict first, short, plain, numbers with their n.
