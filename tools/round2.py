"""Round 2 slate (2026-11-29): everyday adult life, 25-44, mostly women. One finished video per concept.

  .venv/bin/python tools/round2.py specs                write specs/r2_*.json from CONCEPTS below
  .venv/bin/python tools/round2.py build r2_01 ...      overlays on the twin's picture -> out/hq/<id>.mp4, then glass
                                                        audio, -14 LUFS -> out/r2/<id>.mp4
  .venv/bin/python tools/round2.py final r2_01 ...      copy to rendered/final/, 6-frame sheet, probe, features
  .venv/bin/python tools/round2.py rows                 plan/new_rows/round2.csv (+ round2_features.csv from final)

Picture: each spin sits on the exact picture of a kept, scheduled video (rendered/glass/<id>g.mp4, already loop-fixed
with ease C where it is a loop), so the twin pair differs only in the overlay and the sound variant. r2_10 sits on a
fresh loop-hygiene ease-C re-render of the public y301 (out/r2/r2y301.mp4, specs/finish/r2y301.json), since no local
file of y301 exists. Short raws are lengthened with repeat (exact loops) or a held tail; the last 5 frames dissolve
into frame one (seam xfade), so the payoff reads in the last 1.5 s and the wrap stays clean.

Audio: one glass-family variant per concept (render/asmr.py), periodic over the whole file, ease C at the seam for
loopC pictures, soft glass taps (finish.glass_tap) at the logged overlay cues (message in, notification, check, receipt
line, payoff); at irregular script times, never a grid. Mastered to -14 LUFS under a -2 dBFS sample ceiling, checked
<= -1 dBTP after AAC.
"""
import sys, os, json, csv, wave, shutil, subprocess
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, "render"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "features"))
import post
import finish

MAIN = os.path.abspath(os.path.join(ROOT, "..", "..", "..")) if "/.claude/worktrees/" in ROOT else ROOT
GLASS_DIR = os.path.join(MAIN, "rendered", "glass")
R2 = "out/r2"
FINAL = "rendered/final"
FPS, SR = 30, 48000

# twin row id -> (picture file, rendered/<meta>.json for rate and pitch, loop kind)
TWINS = {
    "n503dg": (f"{GLASS_DIR}/n503dg.mp4", "n503", "exact"),
    "y302cg": (f"{GLASS_DIR}/y302cg.mp4", "y302", "exact"),
    "s406ag": (f"{GLASS_DIR}/s406ag.mp4", "s406a", "exact"),
    "n501ag": (f"{GLASS_DIR}/n501ag.mp4", "n501a", "exact"),
    "y303dacg": (f"{GLASS_DIR}/y303dacg.mp4", "y303da", "exact"),
    "z113g": (f"{GLASS_DIR}/z113g.mp4", "z113", "none"),
    "n504cg": (f"{GLASS_DIR}/n504cg.mp4", "n504", "exact"),
    "s403ag": (f"{GLASS_DIR}/s403ag.mp4", "s403a", "exact"),
    "z112g": (f"{GLASS_DIR}/z112g.mp4", "z112", "none"),
    "n506g": (f"{GLASS_DIR}/n506g.mp4", "n506", "none"),
    "y301": ("out/r2/r2y301.mp4", "y301", "exact"),
}
LOOPC = {"y302cg", "s406ag", "n501ag", "y303dacg", "n504cg", "s403ag", "y301"}     # pictures carrying seam ease C

RECEIPT = [[0, "milk", 2.49], [0.7, "bread", 3.29], [1.25, "a candle", 14.99], [2.1, "throw pillow", 24.99],
           [2.65, "snacks (kids)", 11.40], [3.4, "snacks (me)", 9.80], [4.15, "a plant", 18.00], [4.6, "cute mugs x2", 22.00],
           [5.45, "another candle", 14.99], [6.05, "face masks", 16.50], [6.8, "wine", 13.99], [7.15, "bananas", 1.29]]
RECEIPT_TOTAL = round(sum(l[2] for l in RECEIPT), 2)

CAP = dict(mode="caption", y=0.10)

CONCEPTS = {
    "r2_01": dict(
        spin="laundry", twin="n503dg", hud="counter", caption_kind="relatable",
        title="did 1 load. why is the pile bigger?", caption="almost done with laundry",
        description="it was 1 load this morning.", hashtags="#momlife #fractal #shorts",
        hook="the laundry is never done: you finish a load and the pile grows",
        screen="newton star turning like a drum. a 'loads left' counter climbs 1 to 28 in jumps while washer and dryer "
               "notifications land",
        payoff="7.5 s: a kid's message lands ('can you wash my blue shirt for tomorrow') and the counter jumps to 28",
        why="household load is the most shared adult chore complaint; reads in any country, no words needed past the counter",
        audio=dict(style="asmr_glass_bowl", seed=2101, semis=0),
        pre=[], overlays=[
            dict(mode="notify", items=[[0, "washer", "cycle done. 1 load left!", None, "drop"],
                                       [4.3, "dryer", "cycle done", None, "drop"],
                                       [-1.5, "kid", "can you wash my blue shirt for tomorrow", None, "bell"]]),
            dict(mode="readout", label="loads left", kind="int", curve="step", size=110, min_w=330,
                 keys=[[0, 1], [1.3, 2], [2.4, 4], [3.1, 5], [4.3, 9], [5.2, 12], [6.4, 17], [-1.5, 28]]),
        ]),
    "r2_02": dict(
        spin="group_chat", twin="y302cg", hud="chat", caption_kind="relatable",
        title="how long has your group chat been planning one dinner?", caption="us planning one dinner",
        description="we will see each other in 2027.", hashtags="#groupchat #fractal #shorts",
        hook="a group chat that keeps trying to pick a date for one dinner",
        screen="julia spiral that never ends; our own chat bubbles stack up: this saturday, next week, december, january, "
               "every date gets a reason it doesn't work",
        payoff="7.5 s: 'ok what about 2027' and everyone instantly says perfect",
        why="adult friendship logistics (kids, work trips) is a near-universal 25-44 joke, strongest with women's friend "
            "groups; group chats are huge in the Philippines and Indonesia",
        audio=dict(style="asmr_glass_chimes", seed=2102, semis=2),
        pre=[], overlays=[
            dict(mode="chat", top=0.235, bottom=0.765, msgs=[
                [0, "l", "we NEED a girls dinner", "ana"], [0, "l", "yesss", "mel"],
                [0.9, "r", "this saturday?"], [1.7, "l", "kid has a party sat", "mel"], [2.4, "l", "next week?", "jo"],
                [3.3, "l", "work trip :(", "kat"], [4.0, "r", "december?"], [4.9, "l", "december is insane", "ana"],
                [5.6, "l", "january then!!", "jo"], [6.3, "l", "i'm away all of jan", "kat"],
                [-1.5, "l", "ok what about 2027", "ana"], [-0.95, "l", "perfect", "mel"], [-0.6, "l", "can't wait!!", "kat"]],
                typing=[[6.6, 7.5, "l"]]),
        ]),
    "r2_03": dict(
        spin="overthinking", twin="s406ag", hud="chat", caption_kind="relatable",
        title="how long did you spiral after 'can we talk later'?", caption="me replying to one text",
        description="it was about the cake.", hashtags="#overthinking #fractal #shorts",
        hook="one vague text and you write and delete nine replies",
        screen="julia spiral, played twice. 'can we talk later?' sits in the thread while a message field below types and "
               "deletes draft after draft (draft 1 to 5)",
        payoff="11.3 s: she finally replies 'omg it's about her bday cake lol'",
        why="text anxiety and overthinking is a top relatable theme for women 25-44; the spiral is the overthinking",
        audio=dict(style="asmr_glass_harmonica", seed=2103, semis=-3),
        pre=[dict(mode="repeat", count=2)], overlays=[
            dict(mode="chat", top=0.235, bottom=0.62, msgs=[[0, "l", "hey, can we talk later?", "sam"],
                                                            [-1.5, "l", "omg it's about her bday cake lol", "sam"]],
                 typing=[[10.2, 11.3, "l"]]),
            dict(mode="compose", y=0.665, start=0.6, cps=15, dps=45, label="draft", steps=[
                ["type", "sure!"], ["wait", 0.5], ["del"], ["type", "sure, is everything ok?"], ["wait", 0.6], ["del"],
                ["type", "of course! did i do something?"], ["wait", 0.5], ["del"], ["type", "ok"], ["wait", 0.7], ["del"],
                ["type", "i'm free now actually"], ["wait", 0.5], ["del"]]),
        ]),
    "r2_04": dict(
        spin="mental_load", twin="n501ag", hud="checklist", caption_kind="relatable",
        title="you check 1 thing off and 2 more show up. same?", caption="did one thing on my list",
        description="the list is a fractal now.", hashtags="#mentalload #fractal #shorts",
        hook="every task you check off splits into two smaller tasks, like the fractal behind it",
        screen="cubic star fractal branching; a to-do card where each checked item spawns sub-items (form, printer ink, "
               "the car, the tape) and the 'left' count only grows",
        payoff="7.5 s: 'lie down for 5 min' gets checked and spawns 'feel guilty about lying down'",
        why="the mental load of running a house and kids is a defining 30s experience for mothers; the fractal IS the joke",
        audio=dict(style="asmr_glass_kalimba", seed=2104, semis=5),
        pre=[], overlays=[
            dict(mode="checklist", title="to do today", rows=7, size=40,
                 items=["sign the field trip form", "book the dentist", "gift for saturday's party"],
                 events=[[0.9, "check", 0], [1.2, "add", "find the form", 1], [1.5, "add", "buy printer ink", 1],
                         [2.5, "check", 3], [2.8, "add", "check the car for the form", 2],
                         [3.6, "check", 1], [3.9, "add", "they called, reschedule", 1], [4.2, "add", "find a day nobody's sick", 1],
                         [5.0, "check", 2], [5.3, "add", "wrap it", 1], [5.55, "add", "find tape", 2], [5.8, "add", "where is the tape", 2],
                         [6.4, "add", "lie down for 5 min", 0], [-1.5, "check", 11], [-1.2, "add", "feel guilty about lying down", 1],
                         [0, "left", 3], [1.2, "left", 4], [1.5, "left", 5], [2.8, "left", 6], [3.9, "left", 7],
                         [4.2, "left", 8], [5.3, "left", 9], [5.55, "left", 10], [5.8, "left", 11], [6.4, "left", 12],
                         [-1.2, "left", 13]]),
        ]),
    "r2_05": dict(
        spin="why_chain", twin="y303dacg", hud="chat", caption_kind="relatable",
        title="how many whys before you say because i said so?", caption="bedtime with my 4yo",
        description="we got to the big bang by 9pm.", hashtags="#parenting #fractal #shorts",
        hook="a kid's 'why?' chain at bedtime goes deeper every answer, like the zoom",
        screen="double spiral zoom looping three times deeper; kid's bubbles ('why?') on the left, the parent's answers "
               "getting more cosmic on the right, a 'whys' counter",
        payoff="10.5 s: 'because i said so' ... and the kid answers 'why?' as it loops",
        why="parents of small kids are squarely 25-44; 'why' chains are universal across cultures",
        audio=dict(style="asmr_glass_celesta", seed=2105, semis=7),
        pre=[dict(mode="repeat", count=3)], overlays=[
            dict(mode="chat", top=0.235, bottom=0.655, names="no", msgs=[
                [0, "l", "why is the sky blue?"], [0, "r", "sunlight bounces around up there"],
                [1.0, "l", "why?"], [1.7, "r", "because air is made of tiny bits"], [2.6, "l", "why?"],
                [3.3, "r", "because of the big bang"], [4.2, "l", "why?"], [4.8, "r", "nobody knows, baby"],
                [5.6, "l", "why?"], [6.3, "r", "because the universe is huge"], [7.2, "l", "why is it huge?"],
                [7.9, "r", "it's 9pm. go to sleep"], [8.7, "l", "why?"], [-1.5, "r", "because i said so"], [-0.75, "l", "why?"]],
                typing=[[9.4, 10.5, "r"]]),
            dict(mode="readout", label="whys", kind="int", curve="step", size=96, min_w=200,
                 keys=[[0, 1], [1.0, 2], [2.6, 3], [4.2, 4], [5.6, 5], [7.2, 6], [8.7, 7], [-0.75, 8]]),
        ]),
    "r2_06": dict(
        spin="meeting", twin="z113g", hud="counter", caption_kind="relatable",
        title="how long was your 5 minute meeting today?", caption="it's just a quick sync",
        description="could have been an email.", hashtags="#worklife #fractal #shorts",
        hook="the 'quick sync' that eats the afternoon",
        screen="hypnotic julia spiral; a meeting timer runs from 0:05:00 to 1:47:12, 'you're on mute' and 'one last thing' "
               "notifications",
        payoff="7.5 s: a new invite lands: 'follow-up to this meeting'",
        why="office workers 25-44, the biggest share of the audience; meetings are the everyday work joke everywhere",
        audio=dict(style="asmr_glass_tuned", seed=2106, semis=-2),
        pre=[], overlays=[
            dict(mode="notify", items=[[0, "quick sync", "starts now. 5 min", None, "cal"],
                                       [2.6, "you're on mute", "4 people are waiting for you", None, "mute"],
                                       [4.7, "still in: quick sync", "\"just one last thing\"", None, "clock"],
                                       [-1.5, "new invite", "follow-up to this meeting. 1 h", None, "cal"]]),
            dict(mode="readout", label="quick sync", kind="hms", curve="linear", size=104, min_w=420,
                 keys=[[0, 300], [-1.5, 6432]]),
        ]),
    "r2_07": dict(
        spin="receipt", twin="n504cg", hud="receipt", caption_kind="relatable",
        title="went in for milk. what did you spend?", caption="went in for milk",
        description=f"the milk was $2.49.", hashtags="#relatable #fractal #shorts",
        hook="you went in for milk and the receipt will not stop printing",
        screen="neon newton loop; a paper receipt of our own design feeds out line by line: candle, throw pillow, snacks "
               f"(kids), snacks (me), another candle; total climbs to ${RECEIPT_TOTAL:,.2f}",
        payoff="7.5 s: stamped at the bottom: 'you saved $0.40!'",
        why="the shopping-trip spiral is a classic women 25-44 joke; reads the same in Manila, Jakarta or Ohio",
        audio=dict(style="asmr_glass", seed=2107, semis=3), xfade=8,
        pre=[dict(mode="tail", hold=2.0, push=0.0)], overlays=[
            dict(mode="receipt", top=0.235, width=640, rows=9, lines=RECEIPT, footer=[-1.5, "you saved $0.40!"]),
        ]),
    "r2_08": dict(
        spin="payday", twin="s403ag", hud="counter", caption_kind="relatable",
        title="how many days does your paycheck last?", caption="payday lasted 7 minutes",
        description="see you in 13 days.", hashtags="#payday #fractal #shorts",
        hook="the paycheck lands and drains in minutes",
        screen="julia spiral like a drain; a balance readout falls from $2,431.18 to $3.12 as payment notifications land: "
               f"rent, car, phone, groceries (${RECEIPT_TOTAL:,.2f}, the r2_07 receipt), daycare, forgotten subscriptions",
        payoff="7.5 s: 'next payday in 13 days', balance red at $3.12",
        why="bills and payday are top adult-money jokes; spiral reads as a drain without words",
        audio=dict(style="asmr_glass_bowl", seed=2108, semis=-5),
        pre=[dict(mode="tail", hold=1.4, push=0.0)], overlays=[
            dict(mode="notify", stack=3, items=[[0, "payday!", "+$2,431.18 deposited", None, "wallet"],
                                                [1.1, "payment sent", "rent  -$1,400.00", None, "wallet"],
                                                [2.0, "payment sent", "car  -$312.00", None, "wallet"],
                                                [3.15, "payment sent", "phone  -$65.00", None, "wallet"],
                                                [3.7, "payment sent", f"groceries  -${RECEIPT_TOTAL:,.2f}", None, "wallet"],
                                                [4.85, "payment sent", "daycare  -$420.00", None, "wallet"],
                                                [5.6, "payment sent", "subscriptions you forgot  -$XX", None, "wallet"],
                                                [-1.5, "reminder", "next payday in 13 days", None, "cal"]]),
            dict(mode="readout", label="balance", kind="money", curve="step", size=96, min_w=480, warn_below=100,
                 keys="BALANCE"),
        ]),
    "r2_09": dict(
        spin="phone_time", twin="z112g", hud="counter", caption_kind="relatable",
        title="what's your phone time today? no lying", caption="just checking one thing",
        description="it was one thing.", hashtags="#relatable #fractal #shorts",
        hook="'just checking one thing' and the phone-time counter runs away",
        screen="julia spiral zoom; a 'phone today' readout runs 2h 14m to 7h 41m as you watch, reminder notifications",
        payoff="7.5 s: weekly report notification: 'phone use up 41% from last week'",
        why="screen time guilt is universal for 25-44 parents and workers; the ask in the title invites a number in comments",
        audio=dict(style="asmr_glass_chimes", seed=2109, semis=4),
        pre=[], overlays=[
            dict(mode="notify", items=[[0, "reminder", "you said 'one more video' 40 min ago", None, "clock"],
                                       [3.8, "reminder", "bedtime was 2 hours ago", None, "clock"],
                                       [-1.5, "weekly report", "phone use up 41% from last week", None, "phone"]]),
            dict(mode="readout", label="phone today", kind="hm", curve="linear", size=110, min_w=460,
                 keys=[[0, 2 * 3600 + 14 * 60], [-1.5, 7 * 3600 + 41 * 60]]),
        ]),
    "r2_10": dict(
        spin="sunday_scaries", twin="y301", hud="bar", caption_kind="relatable",
        title="what time do your sunday scaries kick in?", caption="sunday 4pm and it starts",
        description="the weekend was 31% left at 4pm.", hashtags="#sundayscaries #fractal #shorts",
        hook="sunday afternoon dread as the weekend bar drains",
        screen="seahorse spiral zoom (exact loop); a 'weekend left' bar drains 31% to 0% while monday creeps in through "
               "notifications (lunches for the week, work emails on a sunday)",
        payoff="7.5 s: 'tomorrow 8:00 am: weekly planning' as the bar hits 0%",
        why="sunday scaries are a 25-44 working-adult staple; the question in the title asks for a time",
        audio=dict(style="asmr_glass_harmonica", seed=2110, semis=-1),
        pre=[], overlays=[
            dict(mode="notify", items=[[3.2, "reminder", "lunches for the week?", None, "bell"],
                                       [5.2, "work", "3 new emails (it's sunday)", None, "bell"],
                                       [-1.5, "tomorrow", "8:00 am. weekly planning", None, "cal"]]),
            dict(mode="readout", label="weekend left", kind="pct", bar="yes", top=100, curve="linear",
                 keys=[[0, 31], [-1.5, 0]]),
        ]),
    "r2_11": dict(
        spin="body_30s", twin="n506g", hud="status", caption_kind="relatable",
        title="what did you hurt doing absolutely nothing?", caption="my body after turning 30",
        description="i sneezed.", hashtags="#over30 #fractal #shorts",
        hook="the 30-something body report: injuries from sneezing and sleeping",
        screen="icy burning-ship towers; a HUD status panel 'body report, age 34' fills in: back sore (sneezed), neck slept "
               "wrong, knee predicting rain, hangover day 3 (2 drinks), ankle stepped off a curb",
        payoff="7.5 s: last row: doctor, \"that's just age\"",
        why="the 'body at 30' joke is core to 25-44 and lands for both genders; no culture-specific references",
        audio=dict(style="asmr_glass_kalimba", seed=2111, semis=1),
        pre=[dict(mode="tail", hold=2.0, push=0.0)], overlays=[
            dict(mode="statuslist", title="body report. age 34", top=0.235, size=46,
                 rows=[[0, "back", "sore (sneezed)", "amber"], [1.4, "neck", "slept wrong", "amber"],
                       [2.7, "knee", "predicting rain", "red"], [4.0, "hangover", "day 3 (2 drinks)", "red"],
                       [5.3, "ankle", "stepped off a curb", "amber"], [-1.5, "doctor", "\"that's just age\"", "red"]]),
        ]),
}

# payday balance follows the notifications; the forgotten subscriptions land it on $3.12
_pay = [2431.18, -1400.00, -312.00, -65.00, -RECEIPT_TOTAL, -420.00]
_sub = round(sum(_pay) - 3.12, 2)
CONCEPTS["r2_08"]["overlays"][0]["items"][6][2] = f"subscriptions you forgot  -${_sub:,.2f}"
_bal, _keys = 0.0, []
for t, v in zip([0, 1.1, 2.0, 3.15, 3.7, 4.85, 5.6], _pay + [-_sub]):
    _bal = round(_bal + v, 2)
    _keys.append([t, _bal])
CONCEPTS["r2_08"]["overlays"][1]["keys"] = _keys

TAP_VEL = {"msg": 0.32, "notify": 0.42, "check": 0.36, "add": 0.2, "print": 0.22, "status": 0.34, "tick_up": 0.26,
           "payoff": 0.6}
PENTA = [0, 2, 4, 7, 9, 12, 14]


def twin_row(tid):
    for r in csv.DictReader(open(os.path.join(MAIN, "data", "videos.csv"))):
        if r["id"] == tid:
            return r
    return {}


def write_specs():
    for vid, C in CONCEPTS.items():
        tid = C["twin"]
        pic, meta, loop = TWINS[tid]
        sp = dict(id=vid, twin_of=tid, twin_kind=C["spin"], spin=C["spin"], view_mode="zoom_2d", title=C["title"],
                  caption=C["caption"], caption_kind=C["caption_kind"], hud=C["hud"], payoff_end="yes", ask_location="title",
                  description=C["description"], hashtags=C["hashtags"], hook=C["hook"], on_screen=C["screen"],
                  payoff=C["payoff"], why_demo=C["why"], raw=os.path.relpath(pic, ROOT) if pic.startswith(ROOT) else pic,
                  raw_note=("exact picture of the scheduled twin file" if tid != "y301" else
                            "loop-hygiene ease-C re-render of y301 (specs/finish/r2y301.json); no local y301 file exists"),
                  twin_meta=f"rendered/{meta}.json", twin_loop=loop,
                  loop_variant=("C" if tid in LOOPC else "none") + f"+xfade{C.get('xfade', 5)}",
                  overlays=C["pre"] + C["overlays"] + [dict(CAP, text=C["caption"])],
                  seam_xfade=C.get("xfade", 5), audio_style=C["audio"]["style"], audio_seed=C["audio"]["seed"],
                  pitch_semitones=C["audio"]["semis"], audio_lufs=-14.0, glass_taps=TAP_VEL, words_pick=1)
        json.dump(sp, open(f"specs/{vid}.json", "w"), indent=1)
        print("spec", vid)


def xfade_stage(c, k):
    n = c.n

    def g(src):
        f0 = None
        for i, f in enumerate(src):
            if i == 0:
                f0 = np.asarray(f, np.float32)
            j = i - (n - k)
            if j >= 0:
                t = (j + 1) / (k + 1)
                a = t * t * (3 - 2 * t)
                f = post.Image.fromarray(np.clip(np.asarray(f, np.float32) * (1 - a) + f0 * a, 0, 255).astype(np.uint8))
            yield f
    c.log.append(dict(mode="seam_xfade", frames=k, change="last k frames dissolve into frame one (smoothstep)"))
    return c.then(g)


def picture(vid):
    sp = json.load(open(f"specs/{vid}.json"))
    c = post.Clip.open(sp["raw"])
    c.audio = None
    for step in sp["overlays"]:
        step = dict(step)
        mode = step.pop("mode")
        c = post.apply_overlay(c, mode, **step)
    c = xfade_stage(c, sp.get("seam_xfade", 5))
    extra = {k: sp[k] for k in ("twin_of", "twin_kind", "spin", "view_mode", "caption", "caption_kind", "hud",
                                "payoff_end", "ask_location", "title", "loop_variant") if k in sp}
    post.SR = SR
    path = c.write(vid, extra_meta=extra)
    return path, c


def glass_audio(vid, src, dst):
    import asmr
    sp = json.load(open(f"specs/{vid}.json"))
    m = json.load(open(os.path.join(MAIN, sp["twin_meta"]))) if os.path.exists(os.path.join(MAIN, sp["twin_meta"])) else {}
    if sp["twin_of"] == "y301" and os.path.exists("out/r2/r2y301.json"):
        m = json.load(open("out/r2/r2y301.json"))
    nf = post.probe_frames(src)
    n = nf * SR // FPS
    raw_dur = float(m.get("duration_s") or 9)
    rate = float(m.get("depth_doublings_actual") or 20) / raw_dur / 3.5
    semis = float(sp.get("pitch_semitones", 0))
    aspec = dict(audio_seed=sp["audio_seed"])
    if sp["loop_variant"].startswith("C"):
        aspec["seam_ease"] = dict(half_s=0.5, floor=0.15)
    bed = asmr.synth(sp["audio_style"], n, SR, rate, semis, spec=aspec)
    cues = json.load(open(f"out/{vid}.json")).get("cues", [])
    rng = np.random.default_rng(sp["audio_seed"])
    taps = []
    for cu in cues:
        v = sp["glass_taps"].get(cu["cue"])
        if not v or cu["t"] <= 0.05 or any(abs(cu["t"] - x) < 0.08 for x in taps):
            continue                                     # one tap per moment (a message and its counter share one)
        payoff = cu["t"] >= nf / FPS - 1.55 and cu["cue"] in ("msg", "notify", "check", "status", "payoff", "tick_up")
        s = semis + (12 if payoff else rng.choice(PENTA))
        bed = bed + (0.62 if payoff else v) * finish.glass_tap(n, SR, s, at=cu["t"], vel=0.8)
        taps.append(round(cu["t"], 2))
    x = bed.astype(np.float64)
    for _ in range(10):
        x = x * 10 ** ((-14.0 - asmr.lufs(x, SR)) / 20)
        x = asmr.limit(x, SR, finish.CEIL_DB)
        if abs(asmr.lufs(x, SR) + 14.0) < 0.1:
            break
    os.makedirs(R2, exist_ok=True)
    wav = f"{R2}/{vid}_glass.wav"
    with wave.open(wav, "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                           "-c:a", "aac", "-b:a", "160k", "-ar", str(SR), "-movflags", "+faststart", dst])
    lo = finish.loudness(dst)
    if lo["true_peak_dbtp"] is None or lo["true_peak_dbtp"] > -1.0:
        raise SystemExit(f"{vid}: true peak {lo}")
    info = dict(audio_style=sp["audio_style"], audio_seed=sp["audio_seed"], rate=round(rate, 3), pitch=semis, taps_at=taps, **lo)
    json.dump(info, open(f"{R2}/{vid}_audio.json", "w"), indent=1)
    print("audio", vid, json.dumps(info), flush=True)
    return info


def build(vid):
    path, _ = picture(vid)
    glass_audio(vid, path, f"{R2}/{vid}.mp4")


def final(vid):
    import extract
    os.makedirs(FINAL, exist_ok=True)
    dst = f"{FINAL}/{vid}.mp4"
    shutil.copyfile(f"{R2}/{vid}.mp4", dst)
    finish.sheet6(dst, f"{FINAL}/{vid}_sheet.jpg", vid)
    pr = finish.probe(dst)
    feats = extract.measure(dst)
    p = "plan/new_rows/round2_features.csv"
    rows = {r["id"]: r for r in csv.DictReader(open(p))} if os.path.exists(p) else {}
    rows[vid] = feats
    with open(p, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(feats.keys()))
        w.writeheader()
        w.writerows([rows[k] for k in sorted(rows)])
    pr.update({k: feats[k] for k in ("dur_s", "hook_black_frac", "hold_worst_black_second", "loop_seam_diff")})
    pr.update(json.load(open(f"{R2}/{vid}_audio.json")))
    json.dump(pr, open(f"{FINAL}/{vid}.probe.json", "w"), indent=1)
    print("final", vid, json.dumps(pr), flush=True)
    return pr


def rows():
    cols = open("plan/new_rows/overlay.csv").readline().strip().split(",")
    out = []
    for vid in CONCEPTS:
        sp = json.load(open(f"specs/{vid}.json"))
        tr = twin_row(sp["twin_of"])
        pr = json.load(open(f"{FINAL}/{vid}.probe.json")) if os.path.exists(f"{FINAL}/{vid}.probe.json") else {}
        r = {c: "" for c in cols}
        for c in ("set", "region", "palette", "saturation", "hue_shift", "depth_doublings", "speed_dbl_per_s", "opening"):
            r[c] = tr.get(c, "")
        r.update(id=vid, format="spin_2d", status="final_awaiting_review", title=sp["title"],
                 title_style="question", description=sp["description"], hashtags=sp["hashtags"],
                 duration_s=pr.get("dur_s", ""), pitch_semitones=sp["pitch_semitones"], audio="synth_glass",
                 on_screen_text="yes", loop_type=("exact" if sp["twin_loop"] == "exact" else "payoff_tail"),
                 audio_style=sp["audio_style"], audio_bpm=0, resolution="1080x1920", twin_of=sp["twin_of"],
                 twin_kind=sp["twin_kind"], format_detail=sp["payoff"], spin=sp["spin"], view_mode=sp["view_mode"],
                 caption=sp["caption"], caption_kind=sp["caption_kind"], hud=sp["hud"], payoff_end="yes",
                 ask_location="title", loop_variant=sp["loop_variant"], final_file=f"rendered/final/{vid}.mp4")
        if pr:
            r["notes"] = (f"FINAL rendered/final/{vid}.mp4 (sheet {vid}_sheet.jpg): {pr['dur_s']} s, hook_black {pr['hook_black_frac']}, "
                          f"worst black second {pr['hold_worst_black_second']}, seam {pr['loop_seam_diff']}; overlays via render/post.py "
                          f"(round 2 modes); picture = {sp['raw_note']}; {pr.get('lufs')} LUFS, true peak {pr.get('true_peak_dbtp')} dBTP; "
                          f"{sp['audio_style']} seed {sp['audio_seed']}")
        out.append(r)
    with open("plan/new_rows/round2.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader(); w.writerows(out)
    print("rows", len(out))


if __name__ == "__main__":
    cmd, ids = sys.argv[1], sys.argv[2:] or list(CONCEPTS)
    if cmd == "specs":
        write_specs()
    elif cmd == "build":
        for v in ids:
            build(v)
    elif cmd == "final":
        for v in ids:
            final(v)
    elif cmd == "rows":
        rows()
