"""Check a re-rendered file's picture against the original's measured features in data/features.csv
(the original upload files are not kept). Prints the largest gap over the picture features.
Usage: python3 tools/compare_picture.py <new_id>:<old_id> ...   (new file in out/hq/<new_id>.mp4)"""
import sys, os, csv
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "features"))
import extract

PIC = ["dur_s", "hook_black_frac", "hook_saturation", "hook_brightness", "hook_motion", "hook_detail", "hold_black_frac_mean",
       "hold_worst_black_second", "hold_motion_mean", "hold_color_change", "loop_seam_diff", "loop_end_black_center",
       "look_saturation", "look_brightness", "look_colorfulness", "look_detail"]
old = {r["id"]: r for r in csv.DictReader(open("data/features.csv"))}
for pair in sys.argv[1:]:
    new, o = pair.split(":")
    m = extract.measure(f"out/hq/{new}.mp4")
    gaps = {k: round(abs(float(m[k]) - float(old[o][k])), 4) for k in PIC}
    worst = max(gaps, key=gaps.get)
    print(f"{new} vs {o}: worst gap {worst}={gaps[worst]} | hook_black {m['hook_black_frac']} (was {old[o]['hook_black_frac']}), "
          f"look_brightness {m['look_brightness']} (was {old[o]['look_brightness']}), loop_seam {m['loop_seam_diff']} (was {old[o]['loop_seam_diff']})")
