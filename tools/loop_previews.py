"""Preview mp4s for the loop test: each loop repeated 4x through the simulated Shorts player hold.
Writes out/loop_preview/grid_hold.mp4 (all variants, last frame +1, frame 0 held 7 frames, pause model),
grid_hold_catchup.mp4 (same hold, catch-up model), and one <id>_hold.mp4 per variant with its own audio
(silent while frozen)."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "render"))
import loop

V = ["A0", "A", "B", "C", "D", "E"]
LAB = {"A0": "A0 9.0s plain", "A": "A 9.6s plain", "B": "B ease .25s/30%", "C": "C ease .5s/15%", "D": "D hit+flash", "E": "E landing"}
os.makedirs("out/loop_preview", exist_ok=True)
paths = [f"out/hq/loop{v}_y302.mp4" for v in V]
hold = dict(extra_last=1, hold=7, mode="pause")
which = sys.argv[1:] or ["grid", "each"]
if "grid" in which:
    loop.preview("out/loop_preview/grid_hold.mp4", hold, paths, [LAB[v] for v in V])
    print("grid_hold", flush=True)
if "each" in which:
    for v, p in zip(V, paths):
        loop.preview(f"out/loop_preview/loop{v}_y302_hold.mp4", hold, [p], [LAB[v]], w=540, h=960, with_audio=p)
        print("each", v, flush=True)
