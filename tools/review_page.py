"""Build the spin-slate review (swarm_prompt section 7): reports/spin_slate_review.md and a local .html with players.

    .venv/bin/python tools/review_page.py
"""
import json, html, os
import pandas as pd

IDS = ["sp01", "sp02", "sp03", "sp04", "sp05a", "sp06", "sp07", "sp08a", "sp09a", "sp09b",
       "sp10", "sp11", "sp12", "sp13", "fp01", "fp02", "fp03", "sp14a"]
# what Jayce should know before saying yes; from QA (reports/spin_slate_qa.md) and the finish worker
FLAGS = {
    "sp05a": "plain spiral plus a relatable caption, close to the recolours that were cut",
    "sp06": "fake half is z^3.03 vs z^3",
    "sp08a": "country series; b and c would be Indonesia and the Philippines (your top audiences after the US)",
    "sp09a": "sound is the concept: orbit sonification, not glass. hook is audio, may not land with sound off",
    "sp09b": "sound is the concept: orbit sonification, not glass",
    "sp10": "the '1978' half is our own printer-style render, title says 1978 style. printout uses Courier New",
    "sp12": "loop seam check waived: the dark-to-bright cut is the payoff. the eye reads only loosely as an eye",
    "sp13": "built on h04r, a rebuild of the 46K h04 (original file missing)",
    "fp01": "3D, no twin: judged against channel median. ambience audio, footsteps removed",
    "fp02": "3D, weaker than fp01 by the march worker's own read",
    "fp03": "3D, weaker than fp01; ends on a light burst",
    "sp14a": "day series, episode 1 of 4 on one deep path (10^0 to 10^15). not a loop: it ends where day 2 starts, so the seam (0.232) is expected. glass celesta, swapped in for the planned riser. overlay is the renderer's stand-in counter",
}

feat = pd.read_csv("plan/new_rows/finish_features.csv").set_index("id")
rowsrc = pd.concat([pd.read_csv(f"plan/new_rows/{n}.csv", dtype=str) for n in ("overlay", "looks", "sound", "march")])
audio = rowsrc.drop_duplicates("id", keep="last").set_index("id")["audio_style"]
allf = pd.read_csv("data/features.csv").set_index("id") if os.path.exists("data/features.csv") else pd.DataFrame()

rows = []
for i in IDS:
    s = json.load(open(f"specs/{i}.json"))
    f = feat.loc[i]
    twin = s.get("twin_of") or ""
    tseam = allf.loc[twin, "loop_seam_diff"] if twin in allf.index else None
    rows.append(dict(id=i, spin=s.get("spin", ""), title=s.get("title", ""), caption=s.get("caption", ""),
                     length=f.dur_s, hook=f.hook_black_frac, worst=f.hold_worst_black_second,
                     seam=f.loop_seam_diff, tseam=tseam, twin=twin, audio=audio.get(i, s.get("audio_style", "")),
                     loop=s.get("loop_variant", ""), flag=FLAGS.get(i, "")))

md = ["# Spin slate review", "",
      "One finished first video per concept. Say yes or no per concept; yes means the rest of that concept gets made and scheduled into the 9 PM slot.",
      "QA: all 17 slate finals pass section 6 (sp12 seam waived, see notes); sp14a added after, not a loop by design. Full numbers in reports/spin_slate_qa.md.", "",
      "| id | concept | title | caption | s | hook black | worst black s | seam (twin) | audio | notes | file |",
      "|---|---|---|---|---|---|---|---|---|---|---|"]
for r in rows:
    ts = f"{r['seam']:.3f} ({r['twin']} {r['tseam']:.3f})" if r["tseam"] is not None else f"{r['seam']:.3f}"
    md.append(f"| {r['id']} | {r['spin']} | {r['title']} | {r['caption']} | {r['length']:g} | {r['hook']:.2f} | {r['worst']:.2f} | "
              f"{ts} | {r['audio']} | {r['flag']} | rendered/final/{r['id']}.mp4, {r['id']}_sheet.jpg |")
open("reports/spin_slate_review.md", "w").write("\n".join(md) + "\n")

cards = []
for r in rows:
    ts = f"{r['seam']:.3f} vs twin {r['tseam']:.3f}" if r["tseam"] is not None else f"{r['seam']:.3f}"
    e = lambda x: html.escape(str(x))
    cards.append(f"""<article>
  <video src="../rendered/final/{r['id']}.mp4" controls loop playsinline preload="metadata"></video>
  <div class="meta">
    <div class="id">{e(r['id'])} <span>{e(r['spin'])}</span></div>
    <h2>{e(r['title'])}</h2>
    <p class="cap">caption: {e(r['caption'])}</p>
    <dl><dt>length</dt><dd>{r['length']:g} s</dd><dt>hook black</dt><dd>{r['hook']:.2f}</dd>
    <dt>worst black s</dt><dd>{r['worst']:.2f}</dd><dt>seam</dt><dd>{e(ts)}</dd>
    <dt>twin</dt><dd>{e(r['twin'] or 'none')}</dd><dt>audio</dt><dd>{e(r['audio'])}</dd></dl>
    {f'<p class="flag">{e(r["flag"])}</p>' if r['flag'] else ''}
    <img src="../rendered/final/{r['id']}_sheet.jpg" alt="{e(r['id'])} contact sheet">
  </div>
</article>""")
page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Spin slate review</title><style>
:root{{--bg:#f6f5f2;--fg:#1b1b1d;--mut:#6b6b70;--card:#fff;--line:#e4e2dc;--flag:#8a4b00}}
@media (prefers-color-scheme:dark){{:root{{--bg:#121214;--fg:#ececee;--mut:#9a9aa2;--card:#1c1c20;--line:#2c2c31;--flag:#f0b060}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.45 -apple-system,system-ui,sans-serif}}
header{{padding:24px 16px 8px;max-width:1200px;margin:auto}} h1{{margin:0 0 4px;font-size:22px}} header p{{margin:0;color:var(--mut)}}
main{{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:16px;padding:16px;max-width:1200px;margin:auto}}
article{{background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden;display:grid;grid-template-columns:150px 1fr}}
video{{width:150px;height:267px;background:#000;object-fit:cover}} .meta{{padding:10px 12px}}
.id{{font:600 12px ui-monospace,monospace;color:var(--mut)}} .id span{{font-weight:400}}
h2{{font-size:15px;margin:4px 0}} .cap{{margin:0 0 6px;color:var(--mut)}}
dl{{display:grid;grid-template-columns:auto 1fr;gap:1px 8px;margin:0;font-size:12px}} dt{{color:var(--mut)}} dd{{margin:0}}
.flag{{color:var(--flag);font-size:12px;margin:6px 0 0}} img{{width:100%;margin-top:8px;border-radius:4px}}
</style></head><body><header><h1>Spin slate review</h1>
<p>18 concepts, one finished video each. Yes or no per concept. QA passed all 17 slate finals (sp12 seam waived); sp14a added after, not a loop by design.</p></header>
<main>{''.join(cards)}</main></body></html>"""
open("reports/spin_slate_review.html", "w").write(page)
print("wrote reports/spin_slate_review.md and .html")
