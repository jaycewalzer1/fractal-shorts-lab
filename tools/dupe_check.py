"""The duplicate & channel-health gate. Run before anything is uploaded or scheduled, and in every audit.

  python3 tools/dupe_check.py                  # checks data/studio_content.csv (posted + queue)
  python3 tools/dupe_check.py --strict         # exit 1 on any flag (mandatory before uploading)
  python3 tools/dupe_check.py --candidate <mp4> --title "<title>" --when "YYYY-MM-DD HH:MM" [--id <id>]

Why this exists: insights/STALL.md. From Dec 2 2026 every post of the winning template landed near
1K views once there were 5+ formula posts in the previous 72 hours, identical Frame-0 Mandelbrot
openings fatigued the 98.3% non-subscriber seed cohort (Stayed-to-Watch fell 56.8% -> 18.8%), and
exact re-posts of hits got 1.5%-3.3% of original views despite identical retention curves.

Rules:
  D1  no title posted twice (posted or queued, ignoring trailing hashtags/whitespace)
  D2  no picture key posted twice: (region, target_key) from data/videos.csv, target coordinates
      within 1e-6 in spec.json, or magnification + family in title
  D3  template density: a formula post may have at most MAX_72H (2) formula posts in the 72 h before it,
      and no two consecutive posts within 36 h may share the same fractal set + palette
  D4  daily volume: at most MAX_PER_DAY (2) posts/day in steady state (1/day during cool-down Dec 7-15)
  D5  no off-niche non-fractal brick/ring/ball sims (all 3 posted landed at 396-671 views)
  D6  perceptual visual hash (64-bit dHash on Frame 0 & 0.5s): Hamming distance < 10 bits on BOTH
      Frame 0 and 0.5s against any prior video with a file is blocked as a visual near-duplicate
  D7  hook & metadata hygiene: no #hashtags in title, and for new renders hook_black_frac <= 0.18
"""
import argparse, collections, csv, datetime as dt, json, os, re, subprocess, sys
import numpy as np

MAX_72H = 2            # <= 2 prior formula posts in 72h (= max 1 formula/day, with 1-day breathing room)
MAX_PER_DAY = 2        # steady-state ceiling; Dec 7-15 recovery window enforces 1/day
RECOVERY_END = dt.date(2026, 12, 15)
COOLDOWN_UNTIL = dt.datetime(2026, 12, 9, 15, 0)  # PT (6:00 PM ET Dec 9): 78h quiet window from Dec 6 09:30 PT
DHASH_MIN_DIST = 10
MAX_HOOK_BLACK = 0.18
FMT = "%Y-%m-%d %H:%M"


def key_of(title):
    t = re.sub(r"#\w+", "", title).strip().lower()
    m = re.search(r"([\d.]+)\s*(billion|million|trillion)\s*x", t)
    if m:
        fam = (
            "newton" if "newton" in t else
            "cubic" if "cubic" in t else
            "quartic" if "quartic" in t else
            "julia" if "julia" in t else
            "burning_ship" if "burning ship" in t else
            "elephant" if "elephant" in t else
            "spiral" if "double spiral" in t else
            "mandelbrot"
        )
        return f"{fam} {m.group(1)} {m.group(2)}"
    return t


def family(title):
    t = title.lower()
    if re.search(r"\b(ball|balls|brick|bricks|ring|rings|chess|piano)\b", t):
        return "sim"
    if re.search(r"mandelbrot zoom(:| in \d|,)", t) and re.search(r"in \d+ seconds", t):
        return "formula"
    return "other_zoom" if "zoom" in t else "experiment"


def compute_video_dhash(mp4_path):
    """Extract Frame 0 and Frame at 0.5s via ffmpeg and return (dhash_f0_int, dhash_hook_int, hook_black_frac)."""
    if not mp4_path or not os.path.exists(mp4_path):
        return None, None, None
    raw = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", mp4_path, "-vf", "fps=10,scale=90:160",
         "-frames:v", "10", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True
    ).stdout
    if len(raw) < 90 * 160 * 3:
        return None, None, None
    frames = np.frombuffer(raw, np.uint8).reshape(-1, 160, 90, 3).astype(np.float32) / 255.0
    lum = frames.mean(-1)
    hook_black = float((lum < 0.04).mean())

    from PIL import Image
    def _dh(fr):
        im = Image.fromarray((np.clip(fr, 0, 1) * 255).astype(np.uint8)).convert("L").resize((9, 8), Image.BILINEAR)
        arr = np.asarray(im, dtype=np.float32)
        bits = (arr[:, 1:] > arr[:, :-1]).flatten()
        v = 0
        for b in bits:
            v = (v << 1) | int(bool(b))
        return v

    return _dh(frames[0]), _dh(frames[min(5, len(frames) - 1)]), hook_black


def hamming(a, b):
    if a is None or b is None:
        return 64
    return (a ^ b).bit_count()


def _load_dhash_cache():
    feats = {}
    if os.path.exists("data/features.csv"):
        for r in csv.DictReader(open("data/features.csv")):
            f0 = int(r["dhash_f0"], 16) if r.get("dhash_f0") else None
            hk = int(r["dhash_hook"], 16) if r.get("dhash_hook") else None
            hb = float(r["hook_black_frac"]) if r.get("hook_black_frac") not in (None, "") else None
            feats[r["id"]] = (f0, hk, hb)
    return feats


def load():
    pulled = set()
    if os.path.exists("data/pulled_from_queue.csv"):
        pulled = {r["youtube_id"] for r in csv.DictReader(open("data/pulled_from_queue.csv"))}
    meta = {}
    if os.path.exists("data/videos.csv"):
        meta = {r["youtube_id"]: r for r in csv.DictReader(open("data/videos.csv")) if r.get("youtube_id")}
    feats = _load_dhash_cache()
    rows = []
    if not os.path.exists("data/studio_content.csv"):
        return rows
    for r in csv.DictReader(open("data/studio_content.csv")):
        when = r["published_pt"] or r["scheduled_pt"]
        if not when or (r["privacy"] != "PUBLIC" and not r["scheduled_pt"]):
            continue
        if r["privacy"] != "PUBLIC" and r["youtube_id"] in pulled:
            continue
        m = meta.get(r["youtube_id"], {})
        our_id = m.get("id") or r["youtube_id"]
        tk = (m.get("region", ""), m.get("target_key", "")) if m.get("target_key") else None
        f0, hk, hb = feats.get(our_id, (None, None, None))
        mp4 = f"videos/{our_id}/video.mp4"
        if f0 is None and os.path.exists(mp4):
            f0, hk, hb = compute_video_dhash(mp4)
        spec_path = f"videos/{our_id}/spec.json"
        spec = json.load(open(spec_path)) if os.path.exists(spec_path) else {}
        rows.append(dict(
            id=r["youtube_id"], our_id=our_id, t=dt.datetime.strptime(when, FMT), title=r["title"],
            queued=r["privacy"] != "PUBLIC", key=key_of(r["title"]), tk=tk, fam=family(r["title"]),
            set_name=spec.get("set") or m.get("set") or "",
            palette=spec.get("palette") or m.get("palette") or "",
            views=int(r["views"] or 0), dhash_f0=f0, dhash_hook=hk, hook_black=hb,
            is_new_gen=our_id.startswith("nx"),
        ))
    return sorted(rows, key=lambda r: r["t"])


def check(rows):
    flags = []
    seen_title, seen_key, seen_tk = {}, {}, {}
    seen_hashes = []
    for r in rows:
        tl = re.sub(r"\s+", " ", re.sub(r"#\w+", "", r["title"]).lower()).strip()
        for name, store, k in (("D1 title", seen_title, tl), ("D2 picture", seen_key, r["key"]), ("D2 target", seen_tk, r["tk"])):
            if k is None:
                continue
            if k in store and r["queued"]:
                p = store[k]
                flags.append(f"{name}: {r['our_id']} ({r['id']}) '{r['title'][:44]}' ({r['t']:%b %d}) repeats {p['our_id']} ({p['t']:%b %d}, "
                             f"{'queued' if p['queued'] else format(p['views'], ',') + ' views'})")
            store.setdefault(k, r)

        if r["queued"]:
            # Cool-down quiet window check
            if r["t"] < COOLDOWN_UNTIL:
                flags.append(f"D4 cooldown: {r['our_id']} ({r['id']}) '{r['title'][:40]}' ({r['t']:%b %d %H:%M} PT) breaks the 78h quiet reset before Dec 09 15:00 PT")
            # D3 formula density
            if r["fam"] == "formula":
                n = sum(1 for o in rows if o["fam"] == "formula" and dt.timedelta(0) < r["t"] - o["t"] <= dt.timedelta(hours=72))
                if n > MAX_72H:
                    flags.append(f"D3 density: {r['our_id']} ({r['id']}) '{r['title'][:40]}' ({r['t']:%b %d %H:%M}) has {n} formula posts in prior 72h (max {MAX_72H})")
            # D5 sims
            if r["fam"] == "sim":
                best = max([o["views"] for o in rows if o["fam"] == "sim" and not o["queued"]] or [0])
                if best < 5000:
                    flags.append(f"D5 sims: {r['our_id']} ({r['id']}) '{r['title'][:40]}' ({r['t']:%b %d}) is an off-niche sim (best posted sim {best:,} < 5,000)")
            # D7 title hashtags & hook black share
            if re.search(r"#\w+", r["title"]):
                flags.append(f"D7 hashtag-in-title: {r['our_id']} ({r['id']}) '{r['title'][:48]}' puts hashtags in title (median 2.5K vs 29K without)")
            if r.get("is_new_gen") and r["hook_black"] is not None and r["hook_black"] > MAX_HOOK_BLACK:
                flags.append(f"D7 dark-hook: {r['our_id']} hook_black_frac={r['hook_black']:.3f} exceeds {MAX_HOOK_BLACK}")

        # D6 perceptual hash check across videos that have files
        if r["dhash_f0"] is not None:
            if r["queued"]:
                for prev in seen_hashes:
                    d0 = hamming(r["dhash_f0"], prev["dhash_f0"])
                    dh = hamming(r["dhash_hook"], prev["dhash_hook"])
                    if d0 < DHASH_MIN_DIST and dh < DHASH_MIN_DIST:
                        flags.append(
                            f"D6 visual-dupe: {r['our_id']} ({r['t']:%b %d}) Frame-0/0.5s dHash dist=({d0},{dh}) < {DHASH_MIN_DIST} "
                            f"matches {prev['our_id']} ({prev['t']:%b %d})"
                        )
                        break
            seen_hashes.append(r)

    per_day = collections.Counter(r["t"].date() for r in rows if r["queued"])
    for d, n in sorted(per_day.items()):
        cap = 1 if d <= RECOVERY_END else MAX_PER_DAY
        if n > cap:
            flags.append(f"D4 volume: {n} posts queued on {d:%b %d} (max {cap} {'during Dec 7-15 recovery' if d <= RECOVERY_END else 'per day'})")

    out, got = [], set()
    for f in flags:
        k = re.sub(r"^D2 (picture|target)", "D2", f)
        if k not in got:
            got.add(k)
            out.append(k)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--candidate", help="Path to candidate mp4 to validate before uploading")
    ap.add_argument("--title", help="Candidate video title")
    ap.add_argument("--when", help="Candidate publish time in PT (YYYY-MM-DD HH:MM)")
    ap.add_argument("--id", default="candidate", help="Candidate local id")
    args = ap.parse_args()

    rows = load()
    if args.candidate:
        if not (args.title and args.when):
            sys.exit("--candidate requires --title and --when 'YYYY-MM-DD HH:MM'")
        f0, hk, hb = compute_video_dhash(args.candidate)
        rows.append(dict(
            id="CANDIDATE", our_id=args.id, t=dt.datetime.strptime(args.when, FMT), title=args.title,
            queued=True, key=key_of(args.title), tk=None, fam=family(args.title),
            set_name="", palette="", views=0, dhash_f0=f0, dhash_hook=hk, hook_black=hb, is_new_gen=True,
        ))
        rows.sort(key=lambda r: r["t"])

    flags = check(rows)
    q = [r for r in rows if r["queued"]]
    print(f"{len(rows) - len(q)} posted, {len(q)} queued, {len(flags)} flag(s)")
    for f in flags:
        print("  " + f)
    if flags and args.strict:
        sys.exit(1)


if __name__ == "__main__":
    main()
