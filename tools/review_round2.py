"""Round 2 review page (swarm_prompt section 7): reports/round2_review.md and .html, in this checkout and in the main
checkout (where rendered/final/ holds the files the lead's page plays).

    .venv/bin/python tools/review_round2.py
"""
import json, html, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from round2 import CONCEPTS, MAIN

FLAGS = {
    "r2_02": "twin y302cg is also sp02's twin (loading). keep the two spins and the twin on three different days",
    "r2_03": "12.8 s (the julia loop played twice), longer than the 9 s sweet spot; the joke needs the drafts",
    "r2_04": "twin n501ag is also sp06's twin",
    "r2_05": "12 s (4 s loop x3). kid's lines on the left, parent on the right",
    "r2_06": "twin z113g is not a loop (seam 0.258); the spin dissolves back to frame one so it loops cleaner than its twin",
    "r2_07": "$ prices: reads fine abroad but is US-flavoured. 8-frame seam dissolve (n504cg's seam is 0.032, the tightest twin)",
    "r2_08": "same $ note. groceries line is the r2_07 receipt total ($153.73), a callback if both post",
    "r2_09": "twin z112g is also sp05b's twin (being rendered by the other worker)",
    "r2_10": "built on a fresh ease-C re-render of the public y301 (no local y301 file), not the exact uploaded picture",
    "r2_11": "icy burning ship with big black hull: hook black 0.103 (limit 0.15), the darkest opener of the round",
}


def main():
    qa = json.load(open("reports/round2_qa.json"))
    rows = []
    for vid in CONCEPTS:
        sp = json.load(open(f"specs/{vid}.json"))
        q = qa[vid]
        rows.append(dict(id=vid, spin=sp["spin"], title=sp["title"], caption=sp["caption"], hook=sp["hook"], payoff=sp["payoff"],
                         dur=q["dur"], hb=q["hook_black"], wb=q["worst_black"], seam=q["seam"], twin=sp["twin_of"],
                         tseam=q["twin_seam"], audio=sp["audio_style"], lufs=q["lufs"], tp=q["true_peak"], verdict=q["verdict"],
                         flag=FLAGS.get(vid, ""), desc=sp["description"], tags=sp["hashtags"]))
    md = ["# Round 2 review: everyday adult life", "",
          "One finished first video per concept, built for the 25-44, mostly female audience Studio shows. Say yes or no per concept.",
          "Concepts and reasoning: reports/round2_slate.md. QA: reports/round2_qa.md (11 of 11 pass section 6).", "",
          "| id | spin | title | caption | payoff | s | hook black | worst black s | seam (twin) | audio | notes | file |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['id']} | {r['spin']} | {r['title']} | {r['caption']} | {r['payoff']} | {r['dur']:g} | {r['hb']:.3f} | "
                  f"{r['wb']:.3f} | {r['seam']:.3f} ({r['twin']} {r['tseam']:.3f}) | {r['audio']} | {r['flag']} | "
                  f"rendered/final/{r['id']}.mp4, {r['id']}_sheet.jpg |")
    md += ["", "## Watch for", "",
           "- Text size: chat bubbles, notification bodies and the receipt are 38-52 px on a 1080 frame (13-17 px on a 360 px phone preview). Readable, but smaller than the captions. Check on a phone that the jokes land without pausing.",
           "- Sound: each concept is a glass variant with soft glass taps at its message/notification moments, at irregular times (QA measured no run of more than 2 equal gaps). r2_04 and r2_07 have the busiest tap tracks (24 and 17 onsets). Listen for clutter.",
           "- Twin reuse: 7 of 11 twins are also round 1 twins. Spins on a shared twin must not share a day with that twin or with each other.",
           "- All captions are `relatable`, so round 2 does not vary caption_kind.",
           "- Glass variants repeat (7 variants, 11 concepts): bowl r2_01/r2_08, chimes r2_02/r2_09, harmonica r2_03/r2_10, kalimba r2_04/r2_11. Keep repeats on different days.",
           "- Nothing is uploaded. specs/r2_*.json, plan/new_rows/round2.csv and round2_features.csv are on branch round2, not merged."]
    cards = []
    e = lambda x: html.escape(str(x))
    for r in rows:
        cards.append(f"""<article>
  <video src="../rendered/final/{r['id']}.mp4" controls loop playsinline preload="metadata"></video>
  <div class="meta">
    <div class="id">{e(r['id'])} <span>{e(r['spin'])}</span> <b class="ok">{e(r['verdict'])}</b></div>
    <h2>{e(r['title'])}</h2>
    <p class="cap">caption: {e(r['caption'])}</p>
    <p class="hook">{e(r['hook'])}. payoff: {e(r['payoff'])}</p>
    <dl><dt>length</dt><dd>{r['dur']:g} s</dd><dt>hook black</dt><dd>{r['hb']:.3f}</dd>
    <dt>worst black s</dt><dd>{r['wb']:.3f}</dd><dt>seam</dt><dd>{r['seam']:.3f} vs twin {r['tseam']:.3f}</dd>
    <dt>twin</dt><dd>{e(r['twin'])}</dd><dt>audio</dt><dd>{e(r['audio'])}, {r['lufs']} LUFS, {r['tp']} dBTP</dd>
    <dt>description</dt><dd>{e(r['desc'])} {e(r['tags'])}</dd></dl>
    {f'<p class="flag">{e(r["flag"])}</p>' if r['flag'] else ''}
    <img src="../rendered/final/{r['id']}_sheet.jpg" alt="{e(r['id'])} contact sheet" loading="lazy">
  </div>
</article>""")
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Round 2 review</title><style>
:root{{--bg:#f6f5f2;--fg:#1b1b1d;--mut:#6b6b70;--card:#fff;--line:#e4e2dc;--flag:#8a4b00;--ok:#1d7a46}}
@media (prefers-color-scheme:dark){{:root{{--bg:#121214;--fg:#ececee;--mut:#9a9aa2;--card:#1c1c20;--line:#2c2c31;--flag:#f0b060;--ok:#5fd08f}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.45 -apple-system,system-ui,sans-serif}}
header{{padding:24px 16px 8px;max-width:1200px;margin:auto}} h1{{margin:0 0 4px;font-size:22px}} header p{{margin:0 0 4px;color:var(--mut)}}
main{{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:16px;padding:16px;max-width:1200px;margin:auto}}
article{{background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden;display:grid;grid-template-columns:150px 1fr}}
video{{width:150px;height:267px;background:#000;object-fit:cover}} .meta{{padding:10px 12px;min-width:0}}
.id{{font:600 12px ui-monospace,monospace;color:var(--mut)}} .id span{{font-weight:400}} .ok{{color:var(--ok)}}
h2{{font-size:15px;margin:4px 0}} .cap,.hook{{margin:0 0 6px;color:var(--mut)}} .hook{{font-size:13px}}
dl{{display:grid;grid-template-columns:auto 1fr;gap:1px 8px;margin:0;font-size:12px}} dt{{color:var(--mut)}} dd{{margin:0;overflow-wrap:anywhere}}
.flag{{color:var(--flag);font-size:12px;margin:6px 0 0}} img{{width:100%;margin-top:8px;border-radius:4px}}
ul{{max-width:1200px;margin:0 auto;padding:0 32px 32px;color:var(--mut)}}
@media (max-width:420px){{article{{grid-template-columns:1fr}} video{{width:100%;height:auto;aspect-ratio:9/16}}}}
</style></head><body><header><h1>Round 2 review: everyday adult life</h1>
<p>11 concepts for the 25-44, mostly female audience. One finished video each, nothing uploaded. Yes or no per concept.</p>
<p>QA: 11 of 11 pass section 6 (reports/round2_qa.md). Concepts and reasoning: reports/round2_slate.md.</p></header>
<main>{''.join(cards)}</main>
<ul>{''.join(f'<li>{e(x[2:])}</li>' for x in md if x.startswith('- '))}</ul></body></html>"""
    for base in {ROOT, MAIN}:
        os.makedirs(f"{base}/reports", exist_ok=True)
        open(f"{base}/reports/round2_review.md", "w").write("\n".join(md) + "\n")
        open(f"{base}/reports/round2_review.html", "w").write(page)
        print("wrote", f"{base}/reports/round2_review.md and .html")


if __name__ == "__main__":
    main()
