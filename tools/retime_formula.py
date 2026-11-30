"""Second pass on the formula batch's post times (2026-11-30).

tools/rebalance.py spread colour, length and loop over the slots but left description and hashtags tied to
the time of day (one hashtag set sat entirely at 18:30). This re-deals the 16 designed videos over the same
16 dates and times so that all five knobs are spread, moving as few videos as it can. A 16-run design cannot
make time independent of all five knobs at once, so what is left over is printed.

Usage: python3 tools/retime_formula.py          (prints the swap list)
       python3 tools/retime_formula.py --write  (also updates plan/rebalance_2026-11-30.csv)
"""
import csv, os, sys, random, collections, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = ["palette", "duration_s", "loop_variant", "cta", "hashtags"]


def table(assign, design, key):
    return collections.Counter((when[11:], design[i][key]) for i, when in assign.items())


def cost(assign, design, cur, others):
    c = 0
    by_day = collections.defaultdict(list)
    for i, when in assign.items():
        by_day[when[:10]].append(i)
    for d, xs in by_day.items():
        ts = [design[x]["target"] for x in xs]
        ps = [design[x]["palette"] for x in xs] + others.get(d, [])
        c += 1000 * (len(ts) - len(set(ts))) + 30 * (len(ps) - len(set(ps)))
    ids = sorted(assign)
    for a in ids:
        for b in ids:
            if a < b and design[a]["target"] == design[b]["target"]:
                gap = abs((dt.date.fromisoformat(assign[a][:10]) - dt.date.fromisoformat(assign[b][:10])).days)
                c += 200 if gap < 2 else 0
    for key in KEYS:
        c += 3 * sum(v * v for v in table(assign, design, key).values())
    return c + sum(1 for i in assign if assign[i] != cur[i])      # each move costs a little


if __name__ == "__main__":
    plan = list(csv.DictReader(open(f"{ROOT}/plan/rebalance_2026-11-30.csv")))
    design = {r["id"]: r for r in csv.DictReader(open(f"{ROOT}/plan/formula_batch1.csv"))}
    cur = {r["id"]: r["new_pt"] for r in plan if r["id"] in design and r["id"] != "opt00"}
    others = {"2026-12-01": ["rainbow"]}                         # opt00 stays at Dec 1 15:30
    ids, rng = sorted(cur), random.Random(20261130)
    best, bc = dict(cur), cost(cur, design, cur, others)
    print("before", bc)
    for _ in range(300):
        a = dict(cur)
        if _:
            order = list(cur.values()); rng.shuffle(order); a = dict(zip(ids, order))
        ca = cost(a, design, cur, others)
        for _ in range(6000):
            x, y = rng.sample(ids, 2)
            a[x], a[y] = a[y], a[x]
            cn = cost(a, design, cur, others)
            if cn <= ca: ca = cn
            else: a[x], a[y] = a[y], a[x]
        if ca < bc: best, bc = dict(a), ca
    print("after ", bc)
    for key in KEYS:
        t = table(best, design, key)
        print(key, "worst cell", max(t.values()), "| cells with 2+:", {k: v for k, v in t.items() if v > 1})
    moves = [(i, cur[i], best[i]) for i in ids if cur[i] != best[i]]
    for m in sorted(moves, key=lambda m: m[2]):
        print("move", *m)
    print(len(moves), "moves")
    if "--write" in sys.argv:
        for r in plan:
            if r["id"] in best:
                r["new_pt"], r["slot"] = best[r["id"]], best[r["id"]][11:]
        plan.sort(key=lambda r: r["new_pt"])
        with open(f"{ROOT}/plan/rebalance_2026-11-30.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(plan[0].keys())); w.writeheader(); w.writerows(plan)
