# fractal-shorts-lab

Fractal zoom Shorts, treated as an experiment. Every video is rendered from a spec, every spec is logged, and performance gets pulled back in so the next batch is picked on evidence instead of vibes.

Scope right now: fractal zoom videos only (Mandelbrot mostly, plus other sets when the same thing that makes the zoom work still applies).

## The loop

1. **Render** a batch from `specs/*.json` with `render/zoom.py`. Each spec is one video and holds every knob: set, region, depth, duration (speed), palette, saturation, hue shift, audio pitch.
2. **Post** on the daily grid: 3 zoom variations (9:30 AM, 3:30 PM, 6:30 PM PT) plus 1 trial slot (12:30 PM PT). Titles, descriptions, hashtags and calls to action are varied on purpose and logged like any other knob.
3. **Snapshot** performance from YouTube Studio into `data/snapshots.csv` (recipe in `tools/studio_scrape.md`).
4. **Analyze** with `python3 model/analyze.py --suggest 6`. This is basic quant: shrunk group averages, rank correlations, a sanity check on whether any model beats guessing the average, and Thompson-sampled suggestions.
5. **Read and decide.** A person or an LLM reads `reports/latest.md` next to `notes/journal.md` and the video cards, writes down what changed their mind, and writes the next specs. The model proposes, judgment disposes. See `PLAYBOOK.md`.

## Layout

| path | what |
|---|---|
| `render/zoom.py` | parametric renderer (keyframe zoom, loop ending on a mini-set, synth audio) |
| `specs/` | one JSON per rendered video |
| `data/videos.csv` | one row per video: every creative and metadata knob, schedule, YouTube id |
| `data/snapshots.csv` | dated performance pulls (views, avg view time, % viewed, stayed to watch, subs, shares, comments) |
| `features/extract.py` | measures hook, hold, loop and look features from the video files into `data/features.csv` |
| `model/analyze.py` | the quant pass, writes `reports/latest.md` |
| `notes/journal.md` | dated observations, hypotheses, decisions. The memory of the project |
| `notes/algorithm.md` | what is known about how Shorts get ranked, how our videos score against it, and whether modeling it is worth it |
| `PLAYBOOK.md` | how to run a review session |
| `queue.md` | the current posting schedule |

## Rendering

```
pip install numba numpy pillow pandas
python3 render/zoom.py specs/z101.json specs/z102.json   # specs sharing a zoom path share keyframes
python3 render/zoom.py specs/z101.json --preview         # 3-frame preview sheet
```

Output is 720x1280, 30 fps, H.264 + AAC, in `out/` (not committed).
