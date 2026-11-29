"""Write the finish worker's specs: picked title, new caption and brief columns from plan/words.csv, plus the
raw / overlay chain (2D spins), look params (looks.py spins) and caption (orbit and march spins).
Run once from the repo root: python tools/finish_specs.py"""
import json, csv, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
words = {r["id"]: r for r in csv.DictReader(open("plan/words.csv"))}

KIND = dict(sp01="relatable", sp02="relatable", sp03="relatable", sp04="relatable", sp05a="relatable", sp06="question",
            sp07="question", sp08a="question", sp09a="label", sp09b="dread", sp10="label", sp11="relatable", sp12="dread",
            sp13="label", fp01="dread", fp02="relatable", fp03="dread")
SET = dict(sp02="julia", sp05a="julia", sp10="julia", sp11="julia", sp07="burning_ship", sp12="burning_ship",
           sp06="multibrot3", fp01="menger", fp02="mandel_voxels", fp03="mandelbulb")
LOOP = dict(sp01="C", sp02="E", sp03="C", sp04="E+morph", sp05a="B", sp06="C", sp08a="C", sp11="C", sp13="C",
            sp12="hygiene audio only (not a loop base)", fp03="end ease 0.5 s to 15% + hygiene")
TINT_BLUE, TINT_GREY, TINT_PURPLE = [30, 34, 80], [44, 46, 58], [40, 30, 70]


def fin(rid, **kw):
    return dict(hygiene=True, raw_spec=f"specs/finish/{rid}.json", mix_cues=True, **kw)


OVERLAY = {
    "sp01": dict(raw="out/finish/sp01r.mp4", finish=fin("sp01r"), overlays=[
        dict(mode="lift", seconds=1.0, fade=0.6, tint=TINT_BLUE),
        dict(mode="tail", hold=2.0, push=0.03),
        dict(mode="warm", start=6.6, ramp=1.4),
        dict(mode="clock", start="2:07", end="5:58", until=7.0, flip="6:00", flip_at=7.4)]),
    "sp02": dict(raw="out/finish/sp02r.mp4", finish=fin("sp02r"), overlays=[
        dict(mode="bar", stall_at=7.0)]),
    "sp03": dict(raw="out/finish/sp03r.mp4", finish=fin("sp03r", beds=[["cue_hum", -6.0]]), overlays=[
        dict(mode="lift", seconds=1.0, fade=0.6, tint=TINT_GREY),
        dict(mode="doors", hold=2.0),
        dict(mode="floor", end=4e9)]),
    "sp04": dict(raw="out/finish/sp04rm.mp4", finish=fin("sp04r"), overlays=[
        dict(mode="lift", seconds=1.0, fade=0.6, tint=TINT_PURPLE),
        dict(mode="lift", seconds=1.0, fade=0.6, tint=TINT_PURPLE, at="end"),
        dict(mode="lowpower", hold=2.0, dim_to=0.68),
        dict(mode="battery", pos="bl")]),
    "sp05a": dict(raw="out/finish/sp05r.mp4", finish=fin("sp05r"), overlays=[
        dict(mode="repeat", count=2)]),
    "sp06": dict(raw="out/finish/sp06r.mp4", finish=fin("sp06r"), overlays=[
        dict(mode="split", b="out/finish/sp06f.mp4", layout="stack", fake="b", x_at=7.8)]),
    "sp07": dict(raw="out/finish/n505.mp4", finish=dict(hygiene=False, mix_cues=True), overlays=[
        dict(mode="freeze_tag", hold=3.0, cx=500, cy=1112)]),
    "sp13": dict(raw="out/finish/sp13r.mp4", finish=fin("sp13r"), overlays=[
        dict(mode="lift", seconds=1.0, fade=0.6, tint=TINT_BLUE),
        dict(mode="stopwatch", to=9.0)]),
}

for vid, w in words.items():
    p = f"specs/{vid}.json"
    s = json.load(open(p))
    pick = int(w["pick"])
    cap = w["caption_new"]
    title = w[f"title_{pick}"]
    s.update(title=title, caption=cap, caption_kind=KIND[vid], description=w["description"], hashtags=w["hashtags"],
             words_pick=pick, ask_location="title" if "?" in title else s.get("ask_location", "none"))
    s.pop("ask", None)
    if vid in SET:
        s["set"] = SET[vid]
    if vid in LOOP:
        s["loop_variant"] = LOOP[vid]
    if vid in OVERLAY:
        o = OVERLAY[vid]
        s.update(raw=o["raw"], finish=o["finish"], overlays=o["overlays"] + [dict(mode="caption", text=cap)])
        if "raw_spec" in o["finish"]:
            s["raw_spec"] = o["finish"]["raw_spec"]
        s["note"] = ("finish worker: raw rendered by tools/finish.py raw (twin spec + loop variant, target pinned to the "
                     "twin's logged one), overlays by render/post.py, audio rebuilt with loop hygiene and the cue sounds "
                     "mixed in; final file rendered/final/%s.mp4" % vid)
    if vid in ("sp08a", "sp10", "sp11", "sp12"):
        prm = s.setdefault("params", {})
        prm["cap"] = cap
        if vid == "sp12":
            prm["cap2"] = "it saw you"
        s["caption_renderer"] = "render/post.py draw_caption (vendored Inter), was the looks.caption stand-in"
        s["note"] = "caption drawn with render/post.py caption mode (finish worker)"
        if vid == "sp08a":
            r = json.load(open("rendered/y305.json"))
            s["twin_overrides"] = dict(pin_target=[r["target"][0], r["target"][1], r["target_period"]], loop_hygiene=True,
                                       seam_ease=dict(half_s=0.5, floor=0.15))
            s["loop_hygiene"] = True
            s["twin_of"], s["twin_kind"] = "y305", "flags"
        if vid == "sp11":
            s["twin_overrides"] = dict(loop_hygiene=True, seam_ease=dict(half_s=0.5, floor=0.15), audio_style="riser")
            s["loop_hygiene"] = True
            s["twin_of"], s["twin_kind"] = "s406", "doodle"
        if vid == "sp12":
            s["loop_hygiene"] = True
            s["twin_of"], s["twin_kind"] = "n506", "noticed"
        if vid == "sp10":
            s["twin_of"], s["twin_kind"] = "z113", "1978"
    if vid in ("sp09a", "sp09b"):
        s["caption_renderer"] = "render/post.py draw_caption (vendored Inter), was extras.caption_standin"
    json.dump(s, open(p, "w"), indent=1, ensure_ascii=False)
    print(vid, "|", title, "|", cap, "|", s.get("ask_location"))
