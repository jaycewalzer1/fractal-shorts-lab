"""Formula arm, batch 1 (2026-11-30). Jayce: more than half the channel hunts for the winning formula by
tuning colour, time, loop, description and hashtags; post time is recorded and tuned too.

16 videos in an L16 orthogonal array (every level of every factor meets every level of every other factor
once) plus opt00, the current best recipe on a new target. All are plain Mandelbrot seahorse-valley zooms that
open on the full set and end on a centred mini, riser sound, title "Mandelbrot zoom: N x in T seconds".

Writes specs/opt*.json and plan/formula_batch1.csv. Render with tools/formula_render.sh.
"""
import csv, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# targets scouted 2026-11-30: (seed, depth asked for). Each ends on a mini that fills the frame like h04's.
TARGETS = {"D": ((-0.749, 0.07), 33), "E": ((-0.75, 0.05), 30), "G": ((-0.7465, 0.095), 30), "T1": ((-0.7468, 0.115), 31),
           "T2": ((-0.752, 0.1), 31), "T3": ((-0.7475, 0.05), 31), "T4": ((-0.746, 0.11), 31), "T6": ((-0.7447, 0.15), 31),
           "T7": ((-0.7505, 0.05), 31)}
L16 = ["11111", "12222", "13333", "14444", "21234", "22143", "23412", "24321",
       "31342", "32431", "33124", "34213", "41423", "42314", "43241", "44132"]
COLOR = {"1": "rainbow", "2": "blue_gold", "3": "neon", "4": "ember"}
TIME = {"1": 9, "2": 8, "3": 10, "4": 11}
DESC = {"1": "comment_where", "2": "comment_where+send", "3": "none", "4": "palette_vote+send"}
TAGS = {"1": "#mandelbrot #fractal #math #shorts", "2": "#fractal #math #shorts",
        "3": "#mandelbrot #fractal #satisfying #shorts", "4": "#mandelbrot #fractal #math #zoom #infinity #shorts"}
LOOP = {"1": "", "2": "C", "3": "", "4": "C"}          # seam ease C or the plain wrap the hits had
# Two design rows share each target (and its keyframes). The pairing was searched so the two always differ in
# colour, time and loop, and so all six colour pairs and all six time pairs occur: no target carries one look.
PAIRS = {"T1": (1, 7), "T2": (2, 12), "T3": (3, 14), "T4": (4, 13), "T6": (5, 10), "T7": (6, 16), "E": (8, 11), "G": (9, 15)}
TARGET_OF = {row: t for t, pr in PAIRS.items() for row in pr}


def rows():
    out = [dict(id="opt00", target="D", palette="rainbow", duration_s=9, cta="comment_where", hashtags=TAGS["1"], loop_variant="")]
    for i, r in enumerate(L16):
        out.append(dict(id=f"opt{i + 1:02d}", target=TARGET_OF[i + 1], palette=COLOR[r[0]], duration_s=TIME[r[1]],
                        cta=DESC[r[2]], hashtags=TAGS[r[3]], loop_variant=LOOP[r[4]]))
    return out


if __name__ == "__main__":
    rs = rows()
    for r in rs:
        seed, depth = TARGETS[r["target"]]
        spec = dict(set="mandelbrot", saturation=1.0, hue_shift=0.0, pitch_semitones=0, spin_turns=0, color_density=0.09,
                    audio="synth_riser", id=r["id"], region="seahorse", seed=list(seed), depth_doublings=depth,
                    duration_s=r["duration_s"], palette=r["palette"], audio_style="riser", loop_hygiene=True,
                    arm="formula", target_key=r["target"],
                    note="formula arm batch 1 (tools/formula_batch.py): one cell of the colour x time x loop x description x hashtags design")
        if r["loop_variant"] == "C":
            spec.update(seam_ease={"half_s": 0.5, "floor": 0.15}, loop_variant="C")
        json.dump(spec, open(f"{ROOT}/specs/{r['id']}.json", "w"), indent=1)
    with open(f"{ROOT}/plan/formula_batch1.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rs[0].keys())); w.writeheader(); w.writerows(rs)
    for t in TARGETS:
        print(t, " ".join(r["id"] for r in rs if r["target"] == t))
