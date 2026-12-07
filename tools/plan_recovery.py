"""Build data/recovery_schedule.csv: zero-flag recovery & 100K+/day ramp schedule.

Strategy encoded here:
  1. 78-hour total quiet reset: Dec 6 12:30 PM ET -> Wed Dec 9 6:30 PM ET (0 posts, 0 deletions, 0 Chrome DOM scripts).
  2. Unschedule / set Private remaining off-niche sims (LhVMthI8hQE, Jw8uZLK0rxE, K8oHC82oY-4, rc03, rc04, rc05)
     and overcrowded/short legacy filler so the queue has 0 dupe_check.py --strict flags.
  3. Strip hashtags out of all queued video titles (I12: #hashtags in title averaged 2.5K vs 29K clean).
  4. Dec 9 - Dec 15 (7-day trust & VTR rebuild): strictly 1 Short/day at 6:30 PM ET (15:30 PT), alternating
     fractal families & palettes every single day, mixing the best clean queued renders with the new 3D-relief
     next-gen flagship batch (nx01-nx06).
  5. Dec 16 onward (ramp toward 100K+ views/day): 2 Shorts/day (12:30 PM ET + 6:30 PM ET), never two Mandelbrot
     formula posts on the same day, <= 2 formula posts in any 72h window.

Usage:
  python3 tools/plan_recovery.py            # writes data/recovery_schedule.csv
  python3 tools/plan_recovery.py --simulate # also previews simulated studio_content.csv through dupe_check --strict
"""
import csv, datetime as dt, json, os, re, sys, zoneinfo

PT = zoneinfo.ZoneInfo("America/Los_Angeles")
ET = zoneinfo.ZoneInfo("America/New_York")
FMT = "%Y-%m-%d %H:%M"

# Off-niche sims & duplicate/weak items to set PRIVATE (unscheduled)
PULL_REASONS = {
    "LhVMthI8hQE": "off-niche brick/ball sim scheduled during Dec 7 cooldown (prior sims got 396-671 views)",
    "Jw8uZLK0rxE": "off-niche 20s ring sim (sims averaged 500 views and confuse fractal seed audience)",
    "K8oHC82oY-4": "off-niche 30s blue ring sim (long + off-niche)",
    "_-kWe2dY1-w": "rc03 ball-wall sim (off-niche sim mechanic)",
    "BQcCRR9IbdQ": "rc04 chess-piano sim (off-niche non-fractal sim)",
    "Osyhg6KOHXQ": "rc05 midi-tunnel piano sim (off-niche non-fractal sim)",
    "Td5tj26yL4o": "z111cg (7s wrong-length zoom scheduled Dec 7 cooldown + Frame-0/0.5s dHash dist=(8,7) visual near-clone of posted sp03)",
    "3IPM9tcJd_g": "sp08b (Frame-0/0.5s dHash dist=(8,7) visual near-clone of posted s402g)",
    "xo_oy2EKtqU": "sp05b (Frame-0/0.5s dHash dist=(6,6) visual near-clone colliding with z112g; gimmick overlay)",
    "FoLomAZJtuA": "sp09b (Frame-0/0.5s dHash dist=(6,6) visual near-clone of posted sp09a)",
    "xSol-832ApQ": "opt11 (Frame-0/0.5s dHash dist=(4,6) visual near-clone of posted opt07 + 34.5% black opening)",
}

# Clean curated schedule in PT (15:30 PT = 6:30 PM ET prime slot; 09:30 PT = 12:30 PM ET secondary slot).
# Every single post in Dec 9-16 has 0.0% black pixels on Frame 0 and zero full-cardioid Mandelbrot openings.
CURATED_SLOTS_PT = [
    # --- PHASE 1: 7-Day Recovery Window (1/day at 6:30 PM ET, 100% 0.0%-black openings across 6 fractal families) ---
    ("2026-12-09 15:30", "existing", "aVLFKB4hanw", "mx03", None, "Phase 1 Day 1: Julia rose 9s (0.0% black Frame 0, breaks Mandelbrot fatigue)"),
    ("2026-12-10 15:30", "upload",   "",            "nx01", None, "Phase 1 Day 2: 3D Relief Mandelbrot spiral gold-obsidian 9s (0.0% black, phase-locked loop)"),
    ("2026-12-11 15:30", "upload",   "",            "nx02", None, "Phase 1 Day 3: 5-root Newton z^5-1 3D cyber-orchid exact loop (sequel to 38.5K Newton hit)"),
    ("2026-12-12 15:30", "existing", "dxV0tN6Wv68", "mx05", None, "Phase 1 Day 4: Julia frost 9s (0.0% black Frame 0)"),
    ("2026-12-13 15:30", "upload",   "",            "nx03", None, "Phase 1 Day 5: Quartic Multibrot z^4+c 3D emerald-gold exact spiral (sequel to 32.7K cubic hit)"),
    ("2026-12-14 15:30", "upload",   "",            "nx04", None, "Phase 1 Day 6: 3D Relief Julia Dragon exact loop in solar-flare + glass ASMR"),
    ("2026-12-15 15:30", "upload",   "",            "nx05", None, "Phase 1 Day 7: 4-root Newton z^4-1 3D arctic-aurora exact loop (0.0% black)"),

    # --- PHASE 2: 2/day Ramp Toward 100K+/day (12:30 PM ET + 6:30 PM ET, never 2 Mandelbrots same day) ---
    ("2026-12-16 09:30", "existing", "yd_x0W8dwqY", "mx01", None, "Phase 2 Ramp: Julia tie-dye 9s (0.0% black Frame 0)"),
    ("2026-12-16 15:30", "upload",   "",            "nx06", None, "Phase 2 Ramp: 3D Cubic Mandelbrot z^3+c relief zoom 9s (0.0% black)"),
    ("2026-12-17 09:30", "existing", "efXnNuUxlu0", "y302cg", None, "Phase 2 Ramp: Julia neon 4M x in 9s exact loop"),
    ("2026-12-17 15:30", "existing", "f9BjibJDjSM", "mx06", None, "Phase 2 Ramp: Mandelbrot needle rasta 9s (15.4% black)"),
    ("2026-12-18 09:30", "existing", "FhlQDjUrpZc", "sp12", "Did you see it at 0:06?", "Cleaned hashtags from title"),
    ("2026-12-18 15:30", "existing", "KnCElJN13iY", "n506g", None, "Burning Ship ice zoom in 7s"),
    ("2026-12-19 09:30", "existing", "osIQeIGvjeE", "s403ag", None, "Julia rainbow spiral endless loop"),
    ("2026-12-19 15:30", "existing", "P61TbBiI_jA", "mx04", None, "Mandelbrot period-2 forest 9s (17.5% black, spaced 48h)"),
    ("2026-12-20 09:30", "existing", "eRXchOzfIp0", "z112g", None, "Julia rainbow spiral 9s"),
    ("2026-12-20 15:30", "existing", "ocvu0uEeCXE", "s405g", None, "Elephant valley zoom 20M x in 6s"),
    ("2026-12-21 09:30", "existing", "uT5C8YOKbn4", "sc02", None, "Scale counter: kilometer to single cell in 10s"),
    ("2026-12-21 15:30", "existing", "sKg1zM6PaeQ", "mx02", None, "Mandelbrot north-bulb ice 9s (spaced 48h)"),
    ("2026-12-22 09:30", "existing", "x9NIUgWEZms", "s406ag", None, "Julia rasta zoom loops forever"),
    ("2026-12-22 15:30", "existing", "fSAVI7w04oc", "sp08c", "The Philippines as a Mandelbrot zoom. Which country next?", "Cleaned hashtags from title"),
    ("2026-12-23 09:30", "existing", "AtkhkRt-NoM", "fp03", "You have 12 seconds of air. Do you make it?", "3D Mandelbulb cave (cleaned title hashtags)"),
    ("2026-12-23 15:30", "existing", "Zq2zMOKVfqA", "Zq2zMOKVfqA", "What's inside the last pixel?", "Jayce's Short (cleaned title hashtags)"),
    ("2026-12-24 15:30", "existing", "sfOxuZFc98o", "z113g", None, "Julia neon zoom in 9s"),
    ("2026-12-25 15:30", "existing", "CKW2h3tbFWs", "sp05a", "Brain in 15 seconds. Which class is this?", "Cleaned title hashtags"),
    ("2026-12-26 09:30", "existing", "fAIo-Xn_b3A", "cc02", None, "Pause catch challenge #2"),
    ("2026-12-26 15:30", "existing", "YX-rcHg8ncA", "sp11", "What do you doodle in class?", "Notebook Julia zoom (cleaned title hashtags)"),
    ("2026-12-27 09:30", "existing", "lD7tIRygmdI", "fp02", "180 m above a Mandelbrot island. Jump or stay?", "3D Mandelbrot island (cleaned title hashtags)"),
    ("2026-12-27 15:30", "existing", "IO-qukcdc0Q", "cc03", None, "Pause catch challenge #3"),
    ("2026-12-28 15:30", "existing", "uS4jB6GsX6s", "n505g", None, "Burning Ship mini-ship zoom"),
]

# Day-series sp14b/c/d: sp14a landed at 874 views (under channel median), so PLAYBOOK gate says set Private!
PULL_SERIES = {
    "hckMgTzY-hI": "sp14b (day 2): gated on sp14a clearing channel median; sp14a got 874 views",
    "90LgOtYMcyY": "sp14c (day 3): gated on sp14a clearing channel median; sp14a got 874 views",
    "ro56nA8J1Rg": "sp14d (day 4): gated on sp14a clearing channel median; sp14a got 874 views",
}


def build():
    pulled_already = set()
    if os.path.exists("data/pulled_from_queue.csv"):
        pulled_already = {r["youtube_id"] for r in csv.DictReader(open("data/pulled_from_queue.csv"))}

    studio = {r["youtube_id"]: r for r in csv.DictReader(open("data/studio_content.csv"))}
    vmeta = {r["id"]: r for r in csv.DictReader(open("data/videos.csv")) if r.get("id")}

    plan_rows = []

    # 1. Set private actions
    all_pulls = {**{k: v for k, v in PULL_REASONS.items() if v}, **PULL_SERIES}
    for yid, reason in all_pulls.items():
        if yid in studio and yid not in pulled_already and studio[yid]["privacy"] != "PUBLIC":
            old_pt = studio[yid]["scheduled_pt"]
            old_et = ""
            if old_pt:
                old_et = dt.datetime.strptime(old_pt, FMT).replace(tzinfo=PT).astimezone(ET).strftime(FMT)
            plan_rows.append(dict(
                action="set_private", local_id="", youtube_id=yid,
                old_when_pt=old_pt, old_when_et=old_et, new_when_pt="",
                title=studio[yid]["title"], new_title="", description="", mp4_path="", reason=reason
            ))

    # 2. Reschedules and new flagship uploads
    for when_pt, kind, yid, lid, new_title, reason in CURATED_SLOTS_PT:
        if kind == "existing":
            if yid not in studio or studio[yid]["privacy"] == "PUBLIC":
                continue
            s = studio[yid]
            old_pt = s["scheduled_pt"]
            old_et = dt.datetime.strptime(old_pt, FMT).replace(tzinfo=PT).astimezone(ET).strftime(FMT) if old_pt else ""
            if old_pt == when_pt and not new_title:
                continue
            plan_rows.append(dict(
                action="reschedule", local_id=lid, youtube_id=yid,
                old_when_pt=old_pt, old_when_et=old_et, new_when_pt=when_pt,
                title=s["title"], new_title=new_title or "", description="", mp4_path="", reason=reason
            ))
        elif kind == "upload":
            spec_p = f"videos/{lid}/spec.json"
            meta_p = f"videos/{lid}/render_meta.json"
            mp4_p = f"videos/{lid}/video.mp4"
            sp = json.load(open(meta_p if os.path.exists(meta_p) else spec_p)) if (os.path.exists(meta_p) or os.path.exists(spec_p)) else {}
            t = sp.get("title", f"Next-gen fractal {lid}")
            d = sp.get("description_full", "")
            plan_rows.append(dict(
                action="upload", local_id=lid, youtube_id="",
                old_when_pt="", old_when_et="", new_when_pt=when_pt,
                title=t, new_title="", description=d, mp4_path=mp4_p, reason=reason
            ))

    os.makedirs("data", exist_ok=True)
    fields = ["action", "local_id", "youtube_id", "old_when_pt", "old_when_et", "new_when_pt",
              "title", "new_title", "description", "mp4_path", "reason"]
    with open("data/recovery_schedule.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(plan_rows)
    print(f"Wrote data/recovery_schedule.csv ({len(plan_rows)} actions: "
          f"{sum(r['action']=='set_private' for r in plan_rows)} set_private, "
          f"{sum(r['action']=='reschedule' for r in plan_rows)} reschedule, "
          f"{sum(r['action']=='upload' for r in plan_rows)} upload)")
    return plan_rows


def simulate(plan_rows):
    """Simulate applying plan_rows to studio_content + pulled_from_queue and run dupe_check.check()."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import dupe_check as dc
    rows = dc.load()
    pull_ids = {r["youtube_id"] for r in plan_rows if r["action"] == "set_private"}
    resched = {r["youtube_id"]: r for r in plan_rows if r["action"] == "reschedule"}
    sim_rows = []
    for r in rows:
        if r["queued"] and r["id"] in pull_ids:
            continue
        if r["queued"] and r["id"] in resched:
            upd = resched[r["id"]]
            r = dict(r)
            r["t"] = dt.datetime.strptime(upd["new_when_pt"], FMT)
            if upd["new_title"]:
                r["title"] = upd["new_title"]
                r["key"] = dc.key_of(r["title"])
                r["fam"] = dc.family(r["title"])
        sim_rows.append(r)
    for r in plan_rows:
        if r["action"] == "upload":
            f0, hk, hb = dc.compute_video_dhash(r["mp4_path"])
            sim_rows.append(dict(
                id=f"NEW_{r['local_id']}", our_id=r["local_id"],
                t=dt.datetime.strptime(r["new_when_pt"], FMT), title=r["title"],
                queued=True, key=dc.key_of(r["title"]), tk=None, fam=dc.family(r["title"]),
                set_name="", palette="", views=0, dhash_f0=f0, dhash_hook=hk, hook_black=hb, is_new_gen=True,
            ))
    sim_rows.sort(key=lambda r: r["t"])
    flags = dc.check(sim_rows)
    q = [r for r in sim_rows if r["queued"]]
    print(f"SIMULATED AFTER PLAN: {len(sim_rows) - len(q)} posted, {len(q)} queued, {len(flags)} flag(s)")
    for fl in flags:
        print("  FLAG:", fl)
    if flags:
        sys.exit(1)


if __name__ == "__main__":
    pr = build()
    if "--simulate" in sys.argv:
        simulate(pr)
