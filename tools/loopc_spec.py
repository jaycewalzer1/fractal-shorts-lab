"""Write specs/loopC/<id>.json: the scheduled spec plus loop hygiene and the variant-C seam ease.

Usage: python3 tools/loopc_spec.py <id> [<id> ...]      (source: specs/<id>.json or specs/v/<id>.json)
  - frame count kept: duration_s snapped to the frames the scheduled file had (int(d*30), the old rule)
  - mandelbrot mini_match zooms are pinned to the target logged in rendered/<id>.json, so the zoom lands
    on the same mini set as the scheduled file
  - arp is never used: an arp spec is refused (use the riser copy id instead)
Env EASE=B|C|E picks the seam strategy (default C).
"""
import sys, os, json

EASES = {
    "N": {},                       # hygiene only, no seam ease (picture kept, e.g. the n503d noise-floor pair)
    "C": dict(seam_ease=dict(half_s=0.5, floor=0.15)),
    "B": dict(seam_ease=dict(half_s=0.25, floor=0.3)),
    "E": dict(seam_ease=dict(half_s=0.4, floor=0.1), seam_pulse=[0.14, 0.06], seam_accent=dict(gain=0.55, duck=0.45)),
}


def build(vid, ease="C", src_id=None, audio_style=None):
    src_id = src_id or vid
    p = f"specs/{src_id}.json" if os.path.exists(f"specs/{src_id}.json") else f"specs/v/{src_id}.json"
    s = json.load(open(p))
    # riser only (2026-11-28 night: arp, pulse, pad and sfx are banned in zoom.make_audio)
    if s.get("audio_style", "riser") != "riser":
        s["audio_style_was"] = s["audio_style"]
    s["audio_style"] = audio_style or "riser"
    nf = int(s["duration_s"] * 30)
    s.update(id=vid, loop_hygiene=True, out_dir="out/loopC", loopC_source=p, duration_s=round(nf / 30, 6), **EASES[ease])
    s["loop_variant"] = ease
    m = f"rendered/{src_id}.json"
    if s.get("set") == "mandelbrot" and s.get("loop") != "exact" and os.path.exists(m) and not s.get("pin_target"):
        mm = json.load(open(m))
        s["pin_target"] = [mm["target"][0], mm["target"][1], mm["target_period"]]
    os.makedirs("specs/loopC", exist_ok=True)
    json.dump(s, open(f"specs/loopC/{vid}.json", "w"), indent=1)
    return s


if __name__ == "__main__":
    for v in sys.argv[1:]:
        s = build(v, os.environ.get("EASE", "C"))
        print(v, s["duration_s"], s.get("audio_style"), s.get("pin_target"), s.get("loop", "mini_match"))
