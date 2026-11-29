"""Repack the kept queue toward five a day (swarm_prompt section 8).

Kept videos fill Z1, X, Z2, Z3 in their current order; Z4 (9:00 PM) is left for approved spins.
Rules: at most two plain zooms a day, a twin never shares a day with its pair, no format twice in a day
unless nothing else fits. Writes plan/repack.csv (id, old, new) and prints the per-day table.

    .venv/bin/python tools/repack.py [first_day]
"""
import sys, datetime as dt
import pandas as pd

SLOTS = [("Z1", "09:30"), ("X", "12:30"), ("Z2", "15:30"), ("Z3", "18:30")]
first = dt.date.fromisoformat(sys.argv[1] if len(sys.argv) > 1 else "2026-11-29")
FREEZE_BEFORE = "2026-11-30"          # too close to move safely: these stay exactly where they are
FIXED = {"ib01ra"}                    # held in its slot until Jayce says whether it posts

d = pd.read_csv("data/videos.csv")
pub = d[d.status == "public"]
todo = d[d.status == "scheduled"].sort_values("publish_pt").to_dict("records")
pair = {}
for r in d.to_dict("records"):
    if isinstance(r["twin_of"], str):
        pair.setdefault(r["id"], set()).add(r["twin_of"]); pair.setdefault(r["twin_of"], set()).add(r["id"])
posted = {r["id"]: r["publish_pt"][:10] for r in pub.to_dict("records")}

def fits(r, day, today, strict):
    if any(posted.get(t) == str(day) for t in pair.get(r["id"], ())):
        return False
    if any(t["id"] in pair.get(r["id"], ()) for t in today):
        return False
    zooms = sum(t["format"] == "zoom" for t in today)
    if r["format"] == "zoom" and zooms >= 2:
        return False
    if strict and r["format"] != "zoom" and any(t["format"] == r["format"] for t in today):
        return False
    return True

plan, day = [], first
held = [r for r in todo if r["publish_pt"] < FREEZE_BEFORE or r["id"] in FIXED]
todo = [r for r in todo if r not in held]
while todo:
    today = [r for r in held if r["publish_pt"][:10] == str(day)]
    for r in today:
        plan.append(dict(id=r["id"], format=r["format"], old=r["publish_pt"], new=r["publish_pt"],
                         slot=[s for s, hm in SLOTS if hm == r["publish_pt"][11:]][0]))
    taken = {p["new"][11:] for p in plan if p["new"][:10] == str(day)}
    free = [s for s in SLOTS if s[1] not in taken]
    if len(today) >= len(SLOTS):
        day += dt.timedelta(days=1); continue
    for strict in (True, False):
        for r in list(todo):
            if len(today) == len(SLOTS):
                break
            if fits(r, day, today, strict):
                today.append(r); todo.remove(r)
    if not today and todo:
        sys.exit("stuck on " + str([r["id"] for r in todo]))
    # zooms in the Z slots, other formats in X, as before
    new = [r for r in today if r not in held]
    for r, (slot, hm) in zip(new, free):
        plan.append(dict(id=r["id"], format=r["format"], old=r["publish_pt"], new=f"{day} {hm}", slot=slot))
    day += dt.timedelta(days=1)

p = pd.DataFrame(plan)
p.to_csv("plan/repack.csv", index=False)
p["day"] = p.new.str[:10]
print(p.pivot_table(index="day", columns="slot", values="id", aggfunc="first")[[s for s, _ in SLOTS]].to_string())
print(len(p), "videos over", p.day.nunique(), "days; moved:", (p.old != p.new).sum())
