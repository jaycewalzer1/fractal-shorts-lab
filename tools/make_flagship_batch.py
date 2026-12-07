"""Generate and render the 6 next-gen 3D-relief flagship Shorts (nx01-nx06).

Every video is engineered against the channel's empirical findings (OPTIMAL.md & insights/STALL.md):
  - 8.5 to 9.0 seconds (sweet-spot duration band: median 30.5K when spaced)
  - 3D normal-map relief + specular highlights + stripe-average micro-texture (breaks flat 2D template look)
  - Unique Frame-0 perceptual hash (dHash distance >= 16 across all pairs) and low black share (< 0.12)
  - Exact self-similar mathematical loops (Newton-5, Multibrot-4, Julia Dragon, Newton-4, Cubic Multibrot-3)
    or phase-locked color-matched mini-set loop (3D Seahorse-Scepter Mandelbrot)
  - Audio mix: 5 riser (seamless 48 kHz loop hygiene) + 1 glass ASMR (nx04)

Usage:
  python3 tools/make_flagship_batch.py --preview   # fast 3-panel contact sheets
  python3 tools/make_flagship_batch.py             # full 1080x1920 renders into videos/<id>/video.mp4
"""
import json, math, os, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "render"))
import zoom


def human_zoom(zf):
    if zf >= 1e9:
        val = zf / 1e9
        s = f"{val:.1f}".rstrip("0").rstrip(".") if val < 10 else f"{int(round(val))}"
        return f"{s} billion"
    if zf >= 1e6:
        val = zf / 1e6
        s = f"{val:.1f}".rstrip("0").rstrip(".") if val < 10 else f"{int(round(val))}"
        return f"{s} million"
    return f"{int(round(zf)):,}"


SPECS = [
    dict(
        id="nx01",
        set="mandelbrot",
        region="south_seahorse_misiurewicz",
        loop="exact",
        seed=[-0.74529, -0.11308],
        snap_boundary=False,
        search_radius=0.04,
        start_width=1.2e-3,
        depth_doublings=24.0,
        duration_s=9.0,
        palette="gold_obsidian",
        color_cycles=4,
        shade="relief_stripe",
        stripe_freq=3.0,
        stripe_amp=0.75,
        relief_strength=1.45,
        specular=0.30,
        light_angle_deg=42.0,
        interior_glow=1.0,
        exact_full_iter=True,
        open_angle_deg=128.0,
        audio_style="riser",
        pitch_semitones=0.0,
        loop_hygiene=True,
        seam_ease={"half_s": 0.30, "floor": 0.30},
        title_tpl="3D Mandelbrot spiral zoom: {z} x in 9 seconds",
        desc_tpl="3D relief Mandelbrot spiral zoom, {z} x in 9 seconds on an exact loop. Which fractal or color palette should I render next?\n\n#mandelbrot #fractal #math #shorts",
    ),
    dict(
        id="nx02",
        set="newton5",
        region="newton5_origin",
        loop="exact",
        start_width=0.28,
        depth_doublings=31.0,
        duration_s=9.0,
        palette="cyber_orchid",
        color_cycles=4,
        shade="relief",
        relief_strength=1.50,
        specular=0.34,
        light_angle_deg=55.0,
        open_angle_deg=18.0,
        spin_turns=0.0,
        exact_full_iter=True,
        audio_style="riser",
        pitch_semitones=2.0,
        loop_hygiene=True,
        seam_ease={"half_s": 0.30, "floor": 0.35},
        title_tpl="5-root Newton fractal zoom: {z} x (perfect loop)",
        desc_tpl="Newton's method on z^5 - 1, zooming {z} x on an exact self-similar loop. Can you spot the seam?\n\n#newtonfractal #fractal #math #shorts",
    ),
    dict(
        id="nx03",
        set="multibrot4",
        region="quartic_crown_spiral",
        loop="exact",
        seed=[0.2905, 1.0842],
        snap_boundary=False,
        search_radius=0.12,
        start_width=2e-5,
        depth_doublings=20.5,
        duration_s=9.0,
        palette="emerald_gold",
        color_cycles=4,
        shade="relief_stripe",
        stripe_freq=3.0,
        stripe_amp=0.65,
        relief_strength=1.40,
        specular=0.28,
        light_angle_deg=35.0,
        interior_glow=1.0,
        exact_full_iter=True,
        audio_style="riser",
        pitch_semitones=-2.0,
        loop_hygiene=True,
        seam_ease={"half_s": 0.30, "floor": 0.32},
        title_tpl="Quartic Mandelbrot zoom: {z} x in 9 seconds",
        desc_tpl="The z^4 + c quartic Mandelbrot set in 3D emerald and gold relief ({z} x exact spiral loop). Which power of z next?\n\n#mandelbrot #fractal #math #shorts",
    ),
    dict(
        id="nx04",
        set="julia",
        region="julia_dragon_spiral",
        loop="exact",
        julia_c=[0.36, 0.10],
        julia_fixed_branch="+",
        start_width=4e-3,
        depth_doublings=28.0,
        duration_s=9.0,
        palette="solar_flare",
        color_cycles=4,
        shade="relief_stripe",
        stripe_freq=4.0,
        stripe_amp=0.60,
        relief_strength=1.35,
        specular=0.30,
        light_angle_deg=60.0,
        interior_glow=1.0,
        exact_full_iter=True,
        audio_style="asmr_glass",
        pitch_semitones=0.0,
        loop_hygiene=True,
        seam_ease={"half_s": 0.30, "floor": 0.35},
        title_tpl="Julia dragon fractal zoom: {z} x on an endless loop",
        desc_tpl="3D Julia dragon spiral at c = -0.7269 + 0.1889i, zooming {z} x and landing right where it started. How many loops did you watch?\n\n#juliaset #fractal #satisfying #shorts",
    ),
    dict(
        id="nx05",
        set="newton4",
        region="newton4_cathedral",
        loop="exact",
        start_width=0.30,
        depth_doublings=30.5,
        duration_s=8.5,
        palette="arctic_aurora",
        color_cycles=4,
        shade="relief_stripe",
        stripe_freq=4.0,
        stripe_amp=0.55,
        relief_strength=1.45,
        specular=0.32,
        light_angle_deg=30.0,
        open_angle_deg=45.0,
        spin_turns=0.0,
        exact_full_iter=True,
        audio_style="riser",
        pitch_semitones=3.0,
        loop_hygiene=True,
        seam_ease={"half_s": 0.28, "floor": 0.35},
        title_tpl="4-root Newton fractal zoom: {z} x in 8 seconds",
        desc_tpl="Newton's method on z^4 - 1 in 3D aurora relief, {z} x in 8.5 seconds. Comment which fractal equation I should try next.\n\n#newtonfractal #fractal #mathart #shorts",
    ),
    dict(
        id="nx06",
        set="multibrot3",
        region="cubic_scepter_spiral",
        loop="exact",
        seed=[0.5983, 0.6439],
        snap_boundary=False,
        search_radius=0.12,
        start_width=5e-4,
        depth_doublings=25.0,
        duration_s=9.0,
        palette="gold_obsidian",
        hue_shift=0.14,
        color_cycles=4,
        shade="relief_stripe",
        stripe_freq=3.0,
        stripe_amp=0.65,
        relief_strength=1.40,
        specular=0.30,
        light_angle_deg=120.0,
        open_angle_deg=-35.0,
        interior_glow=1.0,
        exact_full_iter=True,
        audio_style="riser",
        pitch_semitones=1.0,
        loop_hygiene=True,
        seam_ease={"half_s": 0.30, "floor": 0.32},
        title_tpl="3D cubic Mandelbrot zoom: {z} x in 9 seconds",
        desc_tpl="The z^3 + c cubic Mandelbrot set in 3D relief, zooming {z} x on a seamless spiral loop. Where should the next zoom go?\n\n#fractal #mandelbrot #math #shorts",
    ),
]


def main():
    preview = "--preview" in sys.argv
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    for raw in SPECS:
        vid = raw["id"]
        if only and vid not in only:
            continue
        vdir = os.path.join(ROOT, "videos", vid)
        os.makedirs(vdir, exist_ok=True)
        sp = dict(raw)
        title_tpl = sp.pop("title_tpl")
        desc_tpl = sp.pop("desc_tpl")
        sp["out_dir"] = vdir
        json.dump(sp, open(os.path.join(vdir, "spec.json"), "w"), indent=1)
        meta = zoom.render(sp, preview=preview)
        z_str = human_zoom(meta["zoom_factor"])
        meta["title"] = title_tpl.format(z=z_str)
        meta["description_full"] = desc_tpl.format(z=z_str)
        json.dump(meta, open(os.path.join(vdir, "render_meta.json"), "w"), indent=1)
        if not preview:
            gen_mp4 = os.path.join(vdir, f"{vid}.mp4")
            dst_mp4 = os.path.join(vdir, "video.mp4")
            if os.path.exists(gen_mp4):
                shutil.move(gen_mp4, dst_mp4)
            gen_json = os.path.join(vdir, f"{vid}.json")
            if os.path.exists(gen_json):
                os.remove(gen_json)
            print(f"FINAL {vid}: '{meta['title']}' | loop_wrap_diff={meta.get('loop_wrap_diff')} | {dst_mp4}")
        else:
            print(f"PREVIEW {vid}: '{meta['title']}' | zoom={meta['zoom_factor']} | period={meta['target_period']}")


if __name__ == "__main__":
    main()
