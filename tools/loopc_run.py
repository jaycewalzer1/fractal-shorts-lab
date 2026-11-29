"""Variant-C roll-out: re-render one scheduled loop with hygiene + seam ease C, rebuild its post.py format,
check it and log it (tools/loopc_finish.py). Usage: python3 tools/loopc_run.py <id> [<id> ...]

Each job keeps the scheduled version's picture, target, palette, length, sound style and on-screen text.
Raws go to out/loopC/, finished files to rendered/loopC/<id>.mp4.
"""
import sys, os, json, subprocess, shutil
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import loopc_spec

PY = sys.executable
RISER = "riser"
# id -> (kind, details). kind zoom: (source spec id, audio override). race/versus: raws + labels. spot: raw + args.
JOBS = {
    "y305": ("zoom", "y305", None), "n501a": ("zoom", "n501a", None), "z102": ("zoom", "z102", None),
    "y302": ("zoom", "y302", None), "y303da": ("zoom", "y303da", None), "n503d": ("zoom", "n503", None),
    "y302d": ("copy", "y302"), "z111": ("zoom", "z111", None), "n504": ("zoom", "n504", None),
    "n507a": ("zoom", "n507a", None), "s406a": ("zoom", "s406a", None), "s405": ("zoom", "s405", None),
    "s402": ("zoom", "s402", None), "s403a": ("zoom", "s403a", None),
    "cr02": ("race", ["cr02a", "cr02b"], ["neon", "forest"], None),
    "cr03s": ("race", ["cr03a", "cr03b"], ["ice", "fire"], RISER),
    "cr01": ("race", ["cr01a", "cr01b"], ["rainbow", "black & white"], None),
    "fv03": ("versus", ["fv03m", "fv03n"], ["Mandelbrot", "Newton fractal"], None),
    "fv01": ("versus", ["fv01m", "fv01j"], ["Mandelbrot", "Julia set"], None),
    "fv02a": ("versus", ["fv02m", "fv02c"], ["Mandelbrot", "cubic Mandelbrot"], RISER),
    "sd01": ("spot", "sd01", ["760", "560", "gray"]), "sd02": ("spot", "sd02", ["820", "1250"]),
    "sd03": ("spot", "sd03", ["360", "1095"]),
    "tx01": ("text", "s405"),
}
# the old features row a re-render is compared against (the scheduled upload's measured features)
OLD = {"n503d": "n503d", "y302d": "y302d", "cr03s": "cr03", "fv02a": "fv02", "n501a": "n501", "y303da": "y303d",
       "n507a": "n507", "s406a": "s406", "s403a": "s403"}


def sh(*a):
    print("+", " ".join(a), flush=True)
    subprocess.check_call(list(a))


def raw(rid, src, audio=None):
    """Render out/loopC/<rid>.mp4 from the spec of `src` with ease C (skips if already rendered)."""
    if os.path.exists(f"out/loopC/{rid}.mp4") and os.path.exists(f"out/loopC/{rid}.json"):
        return
    s = loopc_spec.build(rid, "C", src_id=src, audio_style=audio)
    sh(PY, "render/zoom.py", f"specs/loopC/{rid}.json")


def run(vid):
    j = JOBS[vid]
    kind = j[0]
    old = OLD.get(vid, vid)
    os.makedirs("out/hq/loopC", exist_ok=True)
    if kind == "zoom":
        raw(vid, j[1], j[2])
        out, meta = f"out/loopC/{vid}.mp4", f"out/loopC/{vid}.json"
    elif kind == "copy":
        raw(j[1], j[1])
        out, meta = f"out/loopC/{j[1]}.mp4", f"out/loopC/{j[1]}.json"
    elif kind in ("race", "versus"):
        a, b = j[1]
        raw(a, a, j[3]); raw(b, b, j[3])
        sh(PY, "render/post.py", kind, f"loopC/{vid}", f"loopC/{a}", f"loopC/{b}", *j[2])
        out, meta = f"out/hq/loopC/{vid}.mp4", f"out/loopC/{a}.json"
    elif kind == "spot":
        r = j[1] + "r"
        raw(r, j[1])
        sh(PY, "render/post.py", "spot", f"loopC/{vid}", f"loopC/{r}", *j[2])
        out, meta = f"out/hq/loopC/{vid}.mp4", f"out/loopC/{r}.json"
    elif kind == "text":
        raw(j[1], j[1])
        sys.path.insert(0, os.path.join(ROOT, "render"))
        import extras, post
        extras.BOLD = post.BOLD          # the DejaVu Bold the original was drawn with (Linux path does not exist here)
        extras.text_hook(f"loopC/{vid}", src=f"loopC/{j[1]}")
        out, meta = f"out/hq/loopC/{vid}.mp4", f"out/loopC/{j[1]}.json"
    sh(PY, "tools/loopc_finish.py", vid, out, meta, old, f"source {j[1]}")
    print("FINISHED", vid, flush=True)


if __name__ == "__main__":
    for v in sys.argv[1:]:
        try:
            run(v)
        except Exception as e:
            print("FAILED", v, repr(e), flush=True)
