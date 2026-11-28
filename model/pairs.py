"""Noise floor and twin tests.

exact_duplicate twins are the same file, title and description posted twice. The gap between the two
view counts is pure luck plus timing, so it sets the bar: an effect smaller than the typical duplicate
gap cannot be told from noise. Other twin kinds (text_hook, ...) differ in exactly one thing.

Run: python3 model/pairs.py   (writes reports/pairs.md)
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze

d = analyze.load().set_index("id")
L = ["# Twin pairs", ""]
gaps = []
for i, r in d[d["twin_of"].fillna("") != ""].iterrows():
    o = d.loc[r["twin_of"]] if r["twin_of"] in d.index else None
    if o is None:
        continue
    def best(x):
        return x["views_48h"] if not np.isnan(x["views_48h"]) else x["views"]
    a, b = best(o), best(r)
    if np.isnan(a) or np.isnan(b):
        L.append(f"- {r['twin_of']} vs {i} ({r['twin_kind']}): waiting for data")
        continue
    ratio = max(a, b) / max(1, min(a, b))
    L.append(f"- {r['twin_of']} ({a:,.0f}) vs {i} ({b:,.0f}), {r['twin_kind']}: {ratio:.1f}x apart")
    if r["twin_kind"] == "exact_duplicate":
        gaps.append(ratio)
L += ["", (f"**Noise floor: identical videos land a median {np.median(gaps):.1f}x apart (n = {len(gaps)} pairs).** Treat any effect smaller than that as unproven."
           if gaps else "No duplicate pair has data on both sides yet, so the noise floor is unknown.")]
open("reports/pairs.md", "w").write("\n".join(L) + "\n")
print("\n".join(L))
