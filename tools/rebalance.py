"""Rebalance 2026-11-30: more than half of every day is the formula arm, the rest experiments, and post time is
spread on purpose so it can be tuned (Jayce, 2026-11-30).

Each day has five slots (09:30, 12:30, 15:30, 18:30, 21:00 PT). Three go to the formula arm and two to
experiments, and which two rotates on a five-day cycle so both arms see every slot. Formula videos are dealt
into their slots by a seeded search that keeps colour, length and loop spread evenly over the slots.

Writes plan/rebalance_2026-11-30.csv (id, old time, new time, arm, action). Does not touch Studio.
"""
import csv, os, random, datetime as dt, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLOTS = ["09:30", "12:30", "15:30", "18:30", "21:00"]
E_ROT = [("12:30", "21:00"), ("15:30", "21:00"), ("09:30", "18:30"), ("09:30", "12:30"), ("15:30", "18:30")]
D0 = dt.date(2026, 12, 1)


def e_slots(day):
    if day == dt.date(2026, 12, 3):      # Jayce's own "last pixel" Short already holds 21:00 that day
        return ("09:30", "21:00")
    return E_ROT[(day - D0).days % 5]


def f_slots(day):
    return [s for s in SLOTS if s not in e_slots(day)]


# experiments in posting order from Dec 4, two a day. S = a phone-song upload (Jayce adds the song in the app).
FIXED_E = {"sp01": "2026-12-01 12:30", "ib01rag": "2026-12-01 21:00", "r3z_01": "2026-12-02 15:30", "sp14a": "2026-12-02 21:00",
           "cc01": "2026-12-03 09:30"}
E_ORDER = ["sp06", "sp13", "sp10", "sp02", "r3z_02", "cc02", "sp08a", "sp04", "sp12", "S:cr01g", "cc03", "sp07", "sp05a", "S:fv01g",
           "sp05b", "fp02", "sp11", "S:sd01g", "sp08b", "y302cg", "fp03", "S:gw02g", "sp08c", "sp09b", "S:mb01g", "tx01g",
           "n506g", "z113g", "S:mj01g", "sp14b", "n505g", "sp14c", "S:cr02cg", "sp14d", "s403ag", "S:fv02ag", "z112g", "S:sd02g",
           "s406ag", "S:gw03ag", "sc02", "S:cr03cg", "S:fv03cg", "S:sd03g", "S:n503dg", "S:n504cg", "S:y303dacg", "S:y302dcg"]
FIXED_F = {"opt00": "2026-12-01 15:30", "t07": "2026-12-03 15:30", "t06": "2026-12-06 15:30", "t05": "2026-12-08 15:30"}
OLD_F = ["s402g", "n507ag", "z111cg", "s405g"]            # earlier Mandelbrot time-promise zooms, kept as formula variants
AVOID = {("s405g", "2026-12-06"), ("n507ag", "2026-12-07")}   # their spin twins post those days
F_DAYS = [D0 + dt.timedelta(days=i) for i in range(8)]


def plan():
    vids = {r["id"]: r for r in csv.DictReader(open(f"{ROOT}/data/videos.csv"))}
    design = {r["id"]: r for r in csv.DictReader(open(f"{ROOT}/plan/formula_batch1.csv"))}
    out = {}
    # experiments
    out.update(FIXED_E)
    day, queue = dt.date(2026, 12, 4), list(E_ORDER)
    while queue:
        slots = list(e_slots(day))
        todays = [queue.pop(0) for _ in range(min(2, len(queue)))]
        # keep a video in its current slot when it is already on this day
        for v in list(todays):
            cur = vids.get(v, {}).get("publish_pt", "")
            if cur.startswith(str(day)) and cur[11:] in slots:
                out[v] = cur; slots.remove(cur[11:]); todays.remove(v)
        for v, s in zip(todays, slots):
            out[v] = f"{day} {s}"
        day += dt.timedelta(days=1)
    # formula
    free = [f"{d} {s}" for d in F_DAYS for s in f_slots(d) if f"{d} {s}" not in FIXED_F.values()]
    ids = [i for i in design if i not in FIXED_F] + OLD_F
    assert len(free) == len(ids), (len(free), len(ids))
    rng = random.Random(20261130)

    def cost(assign):
        c = 0
        by_day = collections.defaultdict(list)
        for i, when in assign.items():
            by_day[when[:10]].append(i)
            if (i, when[:10]) in AVOID:
                c += 1000
        for d, xs in by_day.items():
            ts = [design[x]["target"] for x in xs if x in design]
            ps = [design[x]["palette"] for x in xs if x in design] + (["rainbow"] if any(v[:10] == d and k == "opt00" for k, v in FIXED_F.items()) else [])
            c += 1000 * (len(ts) - len(set(ts))) + 30 * (len(ps) - len(set(ps)))
        for a in design:
            for b in design:
                if a < b and design[a]["target"] == design[b]["target"] and a in assign and b in assign:
                    gap = abs((dt.date.fromisoformat(assign[a][:10]) - dt.date.fromisoformat(assign[b][:10])).days)
                    c += 200 if gap < 2 else 0
        for key in ("palette", "duration_s", "loop_variant"):
            tab = collections.Counter((when[11:], design[i][key]) for i, when in assign.items() if i in design)
            c += sum(v * v for v in tab.values())
        return c

    best, bc = None, 1e18
    for _ in range(200):
        order = free[:]; rng.shuffle(order)
        a = dict(zip(ids, order)); ca = cost(a)
        for _ in range(4000):
            x, y = rng.sample(ids, 2)
            a[x], a[y] = a[y], a[x]
            cn = cost(a)
            if cn <= ca: ca = cn
            else: a[x], a[y] = a[y], a[x]
        if ca < bc: best, bc = dict(a), ca
    out.update(FIXED_F); out.update(best)
    return out, vids, design, bc


if __name__ == "__main__":
    out, vids, design, bc = plan()
    rows = []
    for v, when in out.items():
        song = v.startswith("S:")
        vid = v[2:] if song else v
        old = vids.get(vid, {}).get("publish_pt", "")
        arm = "formula" if (vid in design or vid in FIXED_F or vid in OLD_F) else "experiment"
        action = "phone_song" if song else ("upload" if vid in design else ("stay" if old == when else "move"))
        rows.append(dict(id=vid, old_pt=old, new_pt=when, slot=when[11:], arm=arm, action=action, youtube_id=vids.get(vid, {}).get("youtube_id", "")))
    rows.sort(key=lambda r: r["new_pt"])
    with open(f"{ROOT}/plan/rebalance_2026-11-30.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    day = None
    for r in rows:
        if r["new_pt"][:10] != day:
            day = r["new_pt"][:10]; print()
        print(r["new_pt"], r["arm"][:4], r["id"].ljust(9), r["action"].ljust(10), "was " + r["old_pt"] if r["action"] == "move" else "",
              (design[r["id"]]["palette"] + " " + design[r["id"]]["duration_s"] + "s " + design[r["id"]]["target"] + " " + design[r["id"]]["loop_variant"]) if r["id"] in design else "")
    print("\ncost", bc, collections.Counter(r["action"] for r in rows))
