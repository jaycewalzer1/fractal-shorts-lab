"""Round 3 review page: copies the finals (mp4, 6-frame sheet, probe json) into the main checkout's
rendered/final/ and writes reports/round3_review.md + .html there (and the same two files in this worktree).

    .venv/bin/python tools/r3_review.py r3_01 r3_02 ...     (ids in page order; only ids that passed QA)
"""
import os, sys, json, html, shutil

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
MAIN = os.path.abspath(os.path.join(ROOT, "..", "..", ".."))          # .claude/worktrees/round3 -> main checkout
assert os.path.exists(os.path.join(MAIN, "PLAYBOOK.md")), MAIN

REJECTED = {"r3_01", "r3_02", "r3_03"}
REJECT_WHY = "rejected by Jayce 2026-11-29: no fractal zoom motif"
NOTES = {
    "r3z_01": "exact loop: the camera flies straight at the centre of the gold sponge on an exponential path; every 5 s "
              "it is 9x closer and the picture repeats one arena deeper (2 periods, 10 s). 'arena' counter goes 01, 02, "
              "03 and resets at the loop. players and trees are small; the sponge is the subject.",
    "r3z_02": "exact loop, same trick: each world is a 9x9 block world with its middle block mined out, and the next "
              "world sits in that hole, exactly one block wide. 'world' counter 01, 02, 03 then resets at the loop. "
              "the outer world's walls frame the top of the picture (we are always inside a mined block).",
    "r3_01": "arena ep 1. the other players are small at this distance (they read as figures on the pads, not faces). the "
             "light pillars over the pads go out at 'go'. #5 is out on the far side, left of the sponge.",
    "r3_02": "arena ep 2. the crate's beam lights the whole view a little blue near the end. the loot is a 9-block gold "
             "sponge, a tiny copy of the 54-block one in the middle; the big one is behind it in the last frame.",
    "r3_03": "arena ep 3. opens red-tinted outside the wall; we cross it at 4.6 s, the hp bar stops there. last 1.3 s "
             "looks back at the wall right behind us. the far side of the wall shows as a faint grid over the sky.",
    "r3_04": "arena ep 4 (final). blue hour, the sponge's lamp rows lit. the zone wall is faint here (the hud minimap "
             "carries it). 'last one standing' is our own words; sparks in the sky are silent.",
    "r3_05": "block survival day 1. sunset is sped up (18:40 to 21:05 in 12 s). the set's edge lights up at 10.4 s.",
    "r3_06": "block survival, dig. no digging sounds on purpose (they would tick). the floor opens at 10.35 s onto the "
             "81-block hollow middle of a buried sponge, lava at the bottom.",
    "r3_07": "parkour. jumps are at uneven times and silent (no landing thuds, they would make a beat). last landing on "
             "a big sponge island, then it looks down.",
    "r3_08": "the gate. a gold sponge with a glowing sheet in its tunnel; white flash, then a world with a giant "
             "voxel mandelbulb over a lava sea.",
}


def main(ids):
    qa = json.load(open(os.path.join(ROOT, "reports", "round3_qa.json")))
    dst = os.path.join(MAIN, "rendered", "final")
    rows = []
    for i in ids:
        s = json.load(open(os.path.join(ROOT, "specs", f"{i}.json")))
        q = qa[i]
        src = os.path.join(ROOT, s.get("out_dir", "out/r3"))
        for ext in (".mp4", "_sheet.jpg", ".probe.json"):
            shutil.copy2(os.path.join(src, i + ext), os.path.join(dst, i + ext))
        rows.append(dict(rej=i in REJECTED, id=i, spin=s["spin"], series=f"{s.get('series', '')} ep {s.get('episode', '')}", title=s["title"],
                         caption=s["caption"], desc=s.get("description", ""), tags=s.get("hashtags", ""), q=q,
                         audio=s.get("audio_note", ""), note=NOTES.get(i, ""), payoff=s.get("reveal_at")))
    rows.sort(key=lambda r: r["rej"])
    live = [r for r in rows if not r["rej"]]
    n_pass = sum(1 for r in live if r["q"]["pass"])
    md = ["# Round 3 review: first-person fractal survival worlds", "",
          "Second pass after Jayce's note on r3_01-r3_03 (no fractal zoom motif): every concept is now a continuous, "
          "seamlessly looping 3D fractal zoom with the survival-game theme wrapped around it. Say yes or no per concept. "
          "Genre only: no game names, assets, fonts, HUD art, quotes or sounds. "
          f"QA: {n_pass} of {len(live)} pass section 6, numbers in reports/round3_qa.md. Concepts and reasoning: "
          "reports/round3_slate.md (branch round3). r3_01-r3_03 stay at the bottom, marked rejected.", "",
          "| id | concept | title | caption | s | hook black | worst black s | LUFS | true peak | audio | notes | file |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        q = r["q"]
        md.append(f"| {r['id']} | {r['spin']} ({r['series']}) | {r['title']} | {r['caption']} | {q['video_s']:g} | "
                  f"{q['hook_black_frac']:.3f} | {q['hold_worst_black_second']:.3f} | {q['lufs']} | {q['true_peak_dbtp']} | "
                  f"{r['audio']} | {(REJECT_WHY + '. ') if r['rej'] else ''}{r['note']} | rendered/final/{r['id']}.mp4, {r['id']}_sheet.jpg |")
    md += ["", "Nothing is uploaded. Specs, rows and features are on branch round3, not merged."]
    for base in (MAIN, ROOT):
        open(os.path.join(base, "reports", "round3_review.md"), "w").write("\n".join(md) + "\n")
    e = lambda x: html.escape(str(x))
    cards = []
    for r in rows:
        q = r["q"]
        cards.append(f"""<article class="{'rej' if r['rej'] else ''}">
  {f'<p class="rejtag">{e(REJECT_WHY)}</p>' if r['rej'] else ''}
  <video src="../rendered/final/{r['id']}.mp4" controls loop playsinline preload="metadata"></video>
  <div class="meta">
    <div class="id">{e(r['id'])} <span>{e(r['spin'])} · {e(r['series'])}</span></div>
    <h2>{e(r['title'])}</h2>
    <p class="cap">caption: {e(r['caption'])}</p>
    <p class="desc">{e(r['desc'])} <span>{e(r['tags'])}</span></p>
    <dl><dt>length</dt><dd>{q['video_s']:g} s</dd><dt>hook black</dt><dd>{q['hook_black_frac']:.3f}</dd>
    <dt>worst black s</dt><dd>{q['hold_worst_black_second']:.3f}</dd><dt>loudness</dt><dd>{q['lufs']} LUFS, {q['true_peak_dbtp']} dBTP</dd>
    <dt>payoff</dt><dd>{e(r['payoff'])} s</dd><dt>audio</dt><dd>{e(r['audio'])}</dd><dt>QA</dt><dd>{'pass' if q['pass'] else 'FAIL ' + ', '.join(q['fails'])}</dd></dl>
    {f'<p class="flag">{e(r["note"])}</p>' if r['note'] else ''}
  </div>
  <img src="../rendered/final/{r['id']}_sheet.jpg" alt="{e(r['id'])} contact sheet">
</article>""")
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Round 3 review</title><style>
:root{{--bg:#f6f5f2;--fg:#1b1b1d;--mut:#6b6b70;--card:#fff;--line:#e4e2dc;--flag:#8a4b00}}
@media (prefers-color-scheme:dark){{:root{{--bg:#121214;--fg:#ececee;--mut:#9a9aa2;--card:#1c1c20;--line:#2c2c31;--flag:#f0b060}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.45 -apple-system,system-ui,sans-serif}}
header{{padding:24px 16px 8px;max-width:1200px;margin:auto}} h1{{margin:0 0 4px;font-size:22px}} header p{{margin:0;color:var(--mut)}}
main{{display:grid;grid-template-columns:repeat(auto-fill,minmax(360px,1fr));gap:16px;padding:16px;max-width:1200px;margin:auto}}
article{{background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden;display:grid;grid-template-columns:160px 1fr}}
video{{width:160px;height:284px;background:#000;object-fit:cover}} .meta{{padding:10px 12px}}
.id{{font:600 12px ui-monospace,monospace;color:var(--mut)}} .id span{{font-weight:400}}
h2{{font-size:15px;margin:4px 0}} .cap,.desc{{margin:0 0 6px;color:var(--mut)}} .desc span{{font-size:12px}}
dl{{display:grid;grid-template-columns:auto 1fr;gap:1px 8px;margin:0;font-size:12px}} dt{{color:var(--mut)}} dd{{margin:0}}
.flag{{color:var(--flag);font-size:12px;margin:6px 0 0}} article.rej{{opacity:.55}}
.rejtag{{grid-column:1/-1;margin:0;padding:6px 12px;background:#b3261e;color:#fff;font:600 12px ui-monospace,monospace}} article>img{{grid-column:1/-1;width:100%;display:block}}
</style></head><body><header><h1>Round 3 review: first-person fractal survival worlds</h1>
<p>Every concept is a continuous 3D fractal zoom that loops seamlessly, themed as survival games. Yes or no per concept. QA: {n_pass} of {len(live)} pass. Nothing uploaded. The rejected first pass (r3_01-r3_03) is kept at the bottom.</p></header>
<main>{''.join(cards)}</main></body></html>"""
    for base in (MAIN, ROOT):
        open(os.path.join(base, "reports", "round3_review.html"), "w").write(page)
    print("wrote", os.path.join(MAIN, "reports", "round3_review.html"), "and .md;", len(rows), "concepts")


if __name__ == "__main__":
    main(sys.argv[1:])
