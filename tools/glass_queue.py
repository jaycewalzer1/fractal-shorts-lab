"""Final glass audio for the scheduled queue: one audio-only swap per id with tools/glass_swap.py, picture source
per the rules below, result in rendered/glass/<id>g.mp4 and a row in plan/glass_swaps.csv.

Picture source, in order: the loopC file on origin/w/loopC (eased with seam ease C, except the morphs, which
loopc_run left un-eased), else a file on origin/w/riser, else a local out/hq file checked against the row
(md5 from the row's notes, or tools/compare_picture.py against data/features.csv), else a pinned re-render.

Usage: NUMBA_NUM_THREADS=4 .venv/bin/python tools/glass_queue.py <id> [<id> ...]
"""
import os, sys, json, csv, subprocess, hashlib, shutil

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "render"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
os.chdir(ROOT)
import asmr
from glass_swap import swap, nframes

LOG = "plan/glass_swaps.csv"
# id -> dict(src=("loopC"|"riser", path) or ("local", path, md5|None), ease, meta=base id for rate/pitch, rate, style)
JOBS = {
    "y303dac": dict(src=("loopC", "rendered/loopC/y303da.mp4"), ease="C", meta="y303da"),
    "mb01": dict(src=("loopC", "rendered/loopC/mb01.mp4"), ease="none"),
    # n506 (sound worker, same day) already went out as plain asmr_glass, which is this slot's pick on Dec 1;
    # cr02c takes the slot-0 pick (bowl) that n506 did not use, so the day still has no repeat.
    "cr02c": dict(src=("loopC", "rendered/loopC/cr02.mp4"), ease="C", style="asmr_glass_bowl"),
    # n503d: the unchanged n503 picture (loopc_run: no ease); compare_picture n503d:n503 worst gap 0.0001.
    # Coordinator 2026-11-28: give it glass, Jayce's ear beats keeping the noise-floor pair exact.
    "n503d": dict(src=("loopC", "rendered/loopC/n503d.mp4"), ease="none", meta="n503"),
    "fv03c": dict(src=("loopC", "rendered/loopC/fv03.mp4"), ease="C"),
    "cr03c": dict(src=("loopC", "rendered/loopC/cr03s.mp4"), ease="C"),
    "z111c": dict(src=("loopC", "rendered/loopC/z111.mp4"), ease="C", meta="z111"),
    "n504c": dict(src=("loopC", "rendered/loopC/n504.mp4"), ease="C", meta="n504"),
    "sd01": dict(src=("loopC", "rendered/loopC/sd01.mp4"), ease="C"),
    "fv01": dict(src=("loopC", "rendered/loopC/fv01.mp4"), ease="C"),
    # Repack (plan/repack.csv `new`) moved the late posts; data/videos.csv still has the old dates, so these picks
    # are set by hand against the final days. Dec 8: sd03 is harmonica, so gw03a takes celesta.
    "gw03a": dict(src=("local", "../agent-a1f12f6b0e6fbee5f/out/hq/gw03a.mp4", "98937603aa4dac4ed55200d924bb858b"), ease="none",
                  style="asmr_glass_celesta"),
    "sd02": dict(src=("loopC", "rendered/loopC/sd02.mp4"), ease="C"),
    "tx01": dict(src=("loopC", "rendered/loopC/tx01.mp4"), ease="C", meta="s405"),
    "n507a": dict(src=("loopC", "rendered/loopC/n507a.mp4"), ease="C", rate=1.073),
    "s406a": dict(src=("loopC", "rendered/loopC/s406a.mp4"), ease="C", rate=0.982),
    "cr01": dict(src=("loopC", "rendered/loopC/cr01.mp4"), ease="C"),
    "s403a": dict(src=("loopC", "rendered/loopC/s403a.mp4"), ease="C", rate=0.825),
    "sd03": dict(src=("loopC", "rendered/loopC/sd03.mp4"), ease="C"),
    # Dec 7 after the repack: s403a is harmonica, so s402 takes kalimba and fv02a water glasses.
    "s402": dict(src=("loopC", "rendered/loopC/s402.mp4"), ease="C", style="asmr_glass_kalimba"),
    "fv02a": dict(src=("loopC", "rendered/loopC/fv02a.mp4"), ease="C", rate=0.635, style="asmr_glass_tuned"),
    "s405": dict(src=("loopC", "rendered/loopC/s405.mp4"), ease="C", meta="s405"),
}


def row(vid):
    for r in csv.DictReader(open("data/videos.csv")):
        if r["id"] == vid:
            return r
    raise SystemExit(f"{vid} not in data/videos.csv")


def fetch(vid, src):
    kind, path = src[0], src[1]
    dst = f"out/asmr_src/{vid}_src.mp4"
    os.makedirs("out/asmr_src", exist_ok=True)
    if kind in ("loopC", "riser"):
        ref = {"loopC": "origin/w/loopC", "riser": "origin/w/riser"}[kind]
        with open(dst, "wb") as fh:
            subprocess.check_call(["git", "show", f"{ref}:{path}"], stdout=fh)
        return dst, f"{ref} {path}"
    p = os.path.normpath(os.path.join(ROOT, path))
    md5 = hashlib.md5(open(p, "rb").read()).hexdigest()
    if src[2] and md5 != src[2]:
        raise SystemExit(f"{vid}: {p} md5 {md5} does not match the row's {src[2]}")
    shutil.copy(p, dst)
    return dst, f"local {os.path.basename(os.path.dirname(os.path.dirname(p)))}/out/hq/{os.path.basename(p)}; md5 {md5[:8]} matches the row"


def log(r, source):
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["id", "day", "out", "source", "style", "seed", "ease", "rate", "lufs", "true_peak_dbtp",
                        "frames", "samples", "samples_ok", "wrap_step_vs_p99"])
        w.writerow([r["id"], r["day"], r["out"], source, r["style"], r["seed"], r["ease"], r["rate"], r["lufs"],
                    r["true_peak_dbtp"], r["frames"], r["samples"], r["samples_match"] and r["decoded_samples"] == r["samples"],
                    r["wrap_step_vs_p99"]])


if __name__ == "__main__":
    for vid in sys.argv[1:]:
        j, rw = JOBS[vid], row(vid)
        src, source = fetch(vid, j["src"])
        nf = nframes(src)
        want = float(rw["duration_s"])
        if abs(nf / 30 - want) > 0.05:
            raise SystemExit(f"{vid}: picture is {nf / 30:.3f} s, the row says {want} s")
        day = rw["publish_pt"][:10]
        v = asmr.glass_variant(vid, day)
        r = swap(vid, src, f"rendered/glass/{vid}g.mp4", day, j.get("style"), v["seed"], j["ease"], -14.0,
                 rate=j.get("rate"), meta_id=j.get("meta"))
        if j.get("style"):
            source += f"; style set by hand ({j['style']}), glass_variant pick was {v['style']}"
        log(r, source)
        print(json.dumps(r), flush=True)
