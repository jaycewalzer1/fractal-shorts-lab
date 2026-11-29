"""Update the spin rows in plan/new_rows/{overlay,looks,sound,march}.csv from the finished specs and the
measured final files (rendered/final/<id>.probe.json). Run after tools/finish.py final."""
import csv, json, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
FILES = ["plan/new_rows/overlay.csv", "plan/new_rows/looks.csv", "plan/new_rows/sound.csv", "plan/new_rows/march.csv"]
HUD = dict(sp01="clock", sp02="bar", sp03="floor", sp04="battery", sp05a="none", sp06="none", sp07="none", sp08a="none",
           sp09a="none", sp09b="none", sp10="none", sp11="none", sp12="none", sp13="stopwatch", fp01="depth",
           fp02="altitude", fp03="oxygen")
VIEW = dict(sp06="split", sp10="split", sp09a="orbit", sp09b="orbit", fp01="first_person_3d", fp02="first_person_3d",
            fp03="first_person_3d")
PAYOFF = dict(sp05a="no")
LOOPT = dict(sp01="payoff_tail", sp02="exact", sp03="payoff_tail", sp04="payoff_tail", sp05a="exact", sp06="exact",
             sp07="payoff_tail", sp08a="mini_match", sp09a="none", sp09b="none", sp10="none", sp11="exact",
             sp12="flash_loop", sp13="mini_match", fp01="none", fp02="none", fp03="light_burst")
STYLE = {"?": "question"}

for path in FILES:
    rows = list(csv.DictReader(open(path)))
    cols = list(rows[0].keys()) if rows else []
    for need in ("spin", "view_mode", "caption", "caption_kind", "hud", "payoff_end", "ask_location", "loop_variant", "final_file"):
        if need not in cols:
            cols.append(need)
    for r in rows:
        vid = r["id"]
        if not os.path.exists(f"rendered/final/{vid}.probe.json"):
            continue
        s = json.load(open(f"specs/{vid}.json"))
        pr = json.load(open(f"rendered/final/{vid}.probe.json"))
        r.update(title=s["title"], description=s["description"], hashtags=s["hashtags"], caption=s["caption"],
                 caption_kind=s["caption_kind"], ask_location=s["ask_location"], hud=HUD[vid],
                 view_mode=VIEW.get(vid, "zoom_2d"), payoff_end=PAYOFF.get(vid, "yes"), spin=s.get("spin", r.get("spin", "")),
                 duration_s=f"{pr['video_s']:g}", resolution=pr["res"], on_screen_text="yes", loop_type=LOOPT[vid],
                 loop_variant=s.get("loop_variant", "none"), status="final_awaiting_review",
                 final_file=f"rendered/final/{vid}.mp4", title_style="question" if "?" in s["title"] else r.get("title_style", ""))
        style = pr.get("audio_style") or ("orbit_sonify" if vid.startswith("sp09") else "march_ambience")
        r["audio_style"] = style
        r["audio"] = "synth_glass" if style.startswith("asmr_glass") else ("synth_orbit" if style == "orbit_sonify" else "synth_ambience")
        r["audio_bpm"] = "0"
        if s.get("set"):
            r["set"] = s["set"]
        if s.get("twin_of"):
            r["twin_of"] = s["twin_of"]
        note = (f"FINAL rendered/final/{vid}.mp4 (sheet {vid}_sheet.jpg): {pr['video_s']:g} s, hook_black {pr['hook_black_frac']}, "
                f"worst black second {pr['hold_worst_black_second']}, seam {pr['loop_seam_diff']}, audio {pr['sr']} Hz peak "
                f"{pr['peak_dbfs']} dBFS; caption via render/post.py; loop variant {s.get('loop_variant', 'none')}")
        if pr.get("lufs") is not None:
            note += f"; {pr['lufs']} LUFS, true peak {pr['true_peak_dbtp']} dBTP"
        if pr.get("audio_seed") is not None:
            note += f"; {style} seed {pr['audio_seed']}"
        if vid == "sp12":
            note += ("; seam check waived by the lead (2026-11-28): the dark-to-bright cut back to frame one is the payoff, "
                     "so loop_seam_diff 0.584 vs n506 0.390 is intended")
        if vid == "sp11":
            note += "; last 5 frames cross-fade from the desk back to frame one (seam 0.075 vs s406 0.149)"
        if vid == "fp01":
            note += "; footsteps dropped (read as a metronome at ~0.55 s)"
        old = r.get("notes", "")
        r["notes"] = note + (" | earlier: " + old.split(" | earlier: ")[-1] if old and not old.startswith("FINAL") else
                             (" | earlier: " + old.split(" | earlier: ")[-1] if " | earlier: " in old else ""))
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in cols})
    print(path, len(rows))
