"""Rows for round 3: plan/new_rows/round3.csv (same columns as plan/new_rows/march.csv) and
plan/new_rows/round3_features.csv (features/extract.py measure() on each final).

    .venv/bin/python tools/r3_rows.py
"""
import os, sys, csv, json

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "features"))
REJECTED = {"r3_01", "r3_02", "r3_03"}
REASON = "no fractal zoom motif (Jayce 2026-11-29)"
IDS = ["r3_01", "r3_02", "r3_03", "r3z_01", "r3z_02"]


def main():
    cols = next(csv.reader(open(os.path.join(ROOT, "plan", "new_rows", "march.csv"))))
    qa = json.load(open(os.path.join(ROOT, "reports", "round3_qa.json")))
    rows, feats = [], []
    import extract
    for i in IDS:
        if i not in qa:
            continue
        s = json.load(open(os.path.join(ROOT, "specs", f"{i}.json")))
        q = qa[i]
        loop = bool(s.get("loop"))
        note = (f"FINAL rendered/final/{i}.mp4 (sheet {i}_sheet.jpg): {q['video_s']:g} s, hook_black {q['hook_black_frac']}, "
                f"worst black second {q['hold_worst_black_second']}, seam {q['loop_seam_diff']}, {q['lufs']} LUFS, "
                f"true peak {q['true_peak_dbtp']} dBTP; renderer {s['renderer']} scene={s['scene']}; {s.get('audio_note', '')}")
        if i in REJECTED:
            note = f"REJECTED: {REASON}. " + note
        r = {c: "" for c in cols}
        r.update(id=i, format="first_person_3d", status="rejected" if i in REJECTED else "final_awaiting_review",
                 title=s["title"], title_style="question", description=s.get("description", ""), cta="none",
                 hashtags=s.get("hashtags", ""), set="menger" if s["scene"] in ("voxel", "arena_nest") else "block_world",
                 region=s["scene"], palette="scene", duration_s=f"{q['video_s']:g}", audio="synth_ambience_glass",
                 opening="caption_over_scene", on_screen_text="yes", notes=note,
                 loop_type=s.get("loop_type", "exact_zoom" if loop else "none"), audio_style="r3_wind_" + s["audio_bed"]["glass"],
                 audio_bpm="0", resolution=q["res"], format_detail=f"{s['renderer']}.py scene={s['scene']}", spin=s["spin"],
                 view_mode="first_person_3d", caption=s["caption"], caption_kind=s.get("caption_kind", ""), hud=s.get("hud", ""),
                 payoff_end=s.get("payoff_end", "yes"), ask_location=s.get("ask_location", "title"),
                 render_res="720x1280 ss2x2 -> 1080x1920", loop_variant="exact 9x zoom per period" if loop else "none",
                 final_file=f"rendered/final/{i}.mp4")
        rows.append(r)
        f = extract.measure(os.path.join(ROOT, s.get("out_dir", "out/r3"), f"{i}.mp4"))
        f["id"] = i
        feats.append(f)
    with open(os.path.join(ROOT, "plan", "new_rows", "round3.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader(); w.writerows(rows)
    with open(os.path.join(ROOT, "plan", "new_rows", "round3_features.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(feats[0].keys()))
        w.writeheader(); w.writerows(feats)
    print(len(rows), "rows,", len(feats), "feature rows")


if __name__ == "__main__":
    main()
