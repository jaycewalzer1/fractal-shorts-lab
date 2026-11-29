"""Write plan/new_rows/march.csv: one row per fp* video, same header as data/videos.csv plus the
section 6 columns and render_res. Reads the spec and the render meta (out/<id>.json or rendered/<id>.json).

Usage: python plan/new_rows/write_march_rows.py fp01 [fp02 ...]
"""
import sys, os, csv, json

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
NEW = ["spin", "view_mode", "caption", "caption_kind", "hud", "payoff_end", "ask_location", "render_res"]

# per-video text the spec does not carry (titles are starting points; the words worker writes options)
TEXT = {
    "fp01": dict(title="day 1 inside the cube. there's another cube 💀", title_style="number_dread",
                 description="i walked in. it kept going.", cta="none", hashtags="#liminal #fractal #shorts",
                 region="menger_sponge_walk", opening="fog_cube_ahead",
                 notes="first-person walk through a Menger sponge; payoff: corridor opens onto a bigger cube, flashlight dies; "
                       "HUD is the march.py stand-in (render/post.py overlay not merged yet); audio synth ambience, cues in out/fp01_cues.json"),
    "fp02": dict(title="someone built the mandelbrot set out of blocks. i jumped", title_style="story",
                 description="the whole set, one block per pixel.", cta="none", hashtags="#mandelbrot #fractal #shorts",
                 region="mandelbrot_island", opening="sky_over_island",
                 notes="first-person fall onto a voxel heightfield of the Mandelbrot set (height from escape count); payoff: splash into the lake, tiny copy of the island on the lake floor"),
    "fp03": dict(title="you have 12 seconds of air", title_style="number_dread",
                 description="don't stop swimming.", cta="none", hashtags="#mandelbulb #fractal #shorts",
                 region="mandelbulb_cave", opening="inside_cave",
                 notes="first-person swim through a Mandelbulb cave; oxygen bar runs out at the end; payoff: surface breaks into light on the last frame"),
}


def row(vid, header):
    spec = json.load(open(f"{ROOT}/specs/{vid}.json"))
    meta = {}
    for p in (f"{ROOT}/out/{vid}.json", f"{ROOT}/rendered/{vid}.json"):
        if os.path.exists(p):
            meta = json.load(open(p)); break
    t = TEXT.get(vid, {})
    rw, rh = spec.get("render_res", [1080, 1920])
    ss = spec.get("supersample", 1)
    r = {k: "" for k in header}
    r.update(id=vid, format="first_person_3d", status="rendered" if meta else "spec",
             title=t.get("title", ""), title_style=t.get("title_style", ""), description=t.get("description", ""),
             cta=t.get("cta", ""), hashtags=t.get("hashtags", ""), set=spec["scene"], region=t.get("region", ""),
             palette="grey_fog" if spec["scene"] == "menger" else spec.get("palette", "scene"),
             saturation="", hue_shift="", duration_s=spec["duration_s"], depth_doublings="", speed_dbl_per_s="",
             pitch_semitones="", audio="synth_ambience", opening=t.get("opening", ""), on_screen_text="yes",
             notes=t.get("notes", "") + (f"; {meta.get('s_per_frame')} s/frame on {meta.get('backend')}" if meta else ""),
             loop_type=spec.get("loop_type", "none"), audio_style=spec.get("audio_style", "march_ambience"), audio_bpm=0,
             resolution="1080x1920", twin_of="", twin_kind="", cadence="", format_detail=f"march.py scene={spec['scene']}",
             spin=spec.get("spin", ""), view_mode="first_person_3d", caption=spec.get("caption", ""),
             caption_kind=spec.get("caption_kind", ""), hud=spec.get("hud", "none"), payoff_end=spec.get("payoff_end", "no"),
             ask_location=spec.get("ask_location", "none"),
             render_res=f"{rw}x{rh}" + (f" ss{ss}x{ss}" if ss > 1 else ""))
    mp4 = f"{ROOT}/out/{vid}.mp4"
    if os.path.exists(mp4):
        sys.path.insert(0, f"{ROOT}/features")
        import extract
        f = extract.measure(mp4)
        r["notes"] += (f"; measured: dur {f['dur_s']} s, hook_black_frac {f['hook_black_frac']}, "
                       f"hold_worst_black_second {f['hold_worst_black_second']}, hook_brightness {f['hook_brightness']}")
    return r


if __name__ == "__main__":
    header = next(csv.reader(open(f"{ROOT}/data/videos.csv")))
    header = header + [c for c in NEW if c not in header]
    dest = f"{ROOT}/plan/new_rows/march.csv"
    old = {}
    if os.path.exists(dest):
        old = {r["id"]: r for r in csv.DictReader(open(dest))}
    for vid in sys.argv[1:]:
        old[vid] = row(vid, header)
    with open(dest, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=header)
        w.writeheader()
        w.writerows([old[k] for k in sorted(old)])
    print(dest, len(old), "rows")
