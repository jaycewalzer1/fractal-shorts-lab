"""Measure the loop-test variants and write the numbers notes/loops.md quotes.

Usage: .venv/bin/python tools/loop_report.py loopA_y302 loopA0_y302 ...   -> out/loop_report.json (+ prints a table)
Reads out/hq/<id>.mp4 and out/<id>.json. Previews go to out/loop_preview/.
"""
import sys, os, json, glob
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "render"))
import loop

ids = sys.argv[1:]
rep = {}
for i in ids:
    p = f"out/hq/{i}.mp4"
    r = {"probe": loop.probe(p), "seam": loop.seam(p)}
    r["sim"] = {k: v for k, v in loop.sim([f"out/{i}.json"])[0].items() if not isinstance(v, dict)}
    import numpy as np
    r["imgsim"] = {m: np.mean([loop.image_sim(p, c) for c in loop.CASES if c["mode"] == m], axis=0).round(3).tolist()
                   for m in ("pause", "catchup")}
    r["chunks"] = [(os.path.basename(c), os.path.getsize(c)) for c in sorted(glob.glob(f"out/chunks/{i}.part*"))]
    rep[i] = r
    pr, sm = r["probe"], r["sim"]
    print(f"{i:12s} v={pr['video_s']:.4f} a={pr['audio_s']:.4f} c={pr['container_s']:.4f} dec={pr['audio_decoded_s']} "
          f"wrapjump={pr.get('audio_wrap_jump_vs_mean_step')} seam_ratio={r['seam']['seam_step_ratio_neighbors']} "
          f"pause_jerk={sm['pause_jerk']} catch_jerk={sm['catchup_jerk']} catch_jump={sm['catchup_jump']} pacing={sm['pacing_rms']} "
          f"img={r['imgsim']} chunks={r['chunks']}", flush=True)
json.dump(rep, open("out/loop_report.json", "w"), indent=1)
