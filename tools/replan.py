"""Rebuild the Nov 30 - Dec 11 schedule after Jayce's audio call (2026-11-29).

    .venv/bin/python tools/replan.py

Audio over the 63 posts from Nov 29 on: about 60% riser, glass on 3 only (y305g, already public; sp03, tonight;
r3z_01), the five concept sounds kept (sp09a/b orbit, fp01-03 ambience), and 17 videos left for a trending song
that Jayce adds in the YouTube phone app. Songs go on videos that are no spin's twin, so each spin/twin pair keeps
the same sound and the twin test stays clean.

Slots: 9:30, 12:30, 3:30, 6:30, 9:00 PT. Rules: 3D spread across the run (fp01 Nov 30, r3z_01 Dec 2, fp02 Dec 4,
r3z_02 Dec 6, fp03 Dec 8), sp14a-d on Dec 2-5 at 9 PM, a spin never on its twin's day, no two of one spin a day,
at most two plain zooms a day, songs from Dec 3 on (time for the phone step), at most 2 songs a day. Nov 30 and
the first Dec 1 slot only use files whose upload can stay as it is, since Studio's daily upload limit blocks
re-uploads until about midday Nov 30. Writes plan/replan.csv and prints the day table.
"""
import datetime as dt
import pandas as pd

SLOTS = ["09:30", "12:30", "15:30", "18:30", "21:00"]
GLASS = {"r3z_01"}
CONCEPT = {"sp09a", "sp09b", "fp01", "fp02", "fp03"}
LIVE_OK = {"gw01", "sc01"} | CONCEPT | GLASS            # uploads that stay as they are (only the date moves)
SONG = ["cr01g", "cr02cg", "cr03cg", "fv01g", "fv02ag", "fv03cg", "sd01g", "sd02g", "sd03g", "gw02g", "gw03ag",
        "mb01g", "mj01g", "y303dacg", "n503dg", "n504cg", "y302dcg"]
TWIN = {"sp01": "z102gr", "sp02": "y302cg", "sp03": "z111cg", "sp04": "n507ag", "sp05a": "s403ag", "sp05b": "z112g",
        "sp06": "n501gr", "sp07": "n505g", "sp08a": "y305g", "sp08b": "s402g", "sp08c": "s405g", "sp10": "z113g",
        "sp11": "s406ag", "sp12": "n506g"}
FIXED = {"gw01": "2026-11-30 09:30", "sp09a": "2026-11-30 12:30", "sc01": "2026-11-30 15:30", "fp01": "2026-11-30 21:00",
         "sp09b": "2026-12-01 09:30",
         "sp14a": "2026-12-02 21:00", "sp14b": "2026-12-03 21:00", "sp14c": "2026-12-04 21:00", "sp14d": "2026-12-05 21:00",
         "r3z_01": "2026-12-02 15:30", "fp02": "2026-12-04 15:30", "r3z_02": "2026-12-06 15:30", "fp03": "2026-12-08 15:30"}
TODAY = {"y305g": "2026-11-29 09:30", "jm01gr": "2026-11-29 12:30", "n501gr": "2026-11-29 15:30",
         "z102gr": "2026-11-29 18:30", "sp03": "2026-11-29 21:00"}


def main():
    d = pd.read_csv("data/videos.csv", dtype=str)
    s = d[(d.status == "scheduled") & (d.publish_pt > "2026-11-29 21:00")]
    ids = list(dict.fromkeys(list(s.id) + ["sp05b", "sp08b", "sp08c"]))
    fmt = d.drop_duplicates("id", keep="last").set_index("id")["format"].to_dict()
    fmt.update({"sp05b": "spin_2d", "sp08b": "flag_palette", "sp08c": "flag_palette"})
    spin = lambda i: i[:4] if i.startswith("sp") else None
    audio = {i: ("glass" if i in GLASS else "concept" if i in CONCEPT else "song" if i in SONG else "riser") for i in ids}
    plan = dict(FIXED)
    # songs: two a day from Dec 3 (12:30 and 6:30), so Jayce's phone step is spread and none pile up at the end
    so = [i for i in SONG if i in ids]
    day0 = dt.date(2026, 12, 3)
    k = 0
    while so:
        dd = day0 + dt.timedelta(days=k // 2)
        plan[so.pop(0)] = f"{dd} {'12:30' if k % 2 == 0 else '18:30'}"
        k += 1
    pool = [i for i in ids if i not in plan]
    # interleave spins, plain riser videos and songs so every day mixes them
    sp = [i for i in pool if i.startswith("sp")]
    so = [i for i in pool if audio[i] == "song"]
    pl = [i for i in pool if i not in sp and i not in so]
    pool = []
    for k in range(max(len(sp), len(so), len(pl))):
        for lst in (sp, pl, so, sp if k % 2 else pl):
            if lst:
                pool.append(lst.pop(0))
    pool = list(dict.fromkeys(pool))
    day = dt.date(2026, 11, 30)
    taken = {v for v in plan.values()}
    while pool and day <= dt.date(2026, 12, 14):
        for hm in SLOTS:
            when = f"{day} {hm}"
            if when in taken or when == "2026-11-30 18:30":
                continue
            today = [i for i, w in {**plan, **TODAY}.items() if w[:10] == str(day)]
            for i in list(pool):
                if when < "2026-12-01 12:30" and i not in LIVE_OK:
                    continue
                if audio[i] == "song" and (str(day) < "2026-12-03" or sum(audio.get(t) == "song" for t in today) >= 2):
                    continue
                if spin(i) and any(spin(t) == spin(i) for t in today):
                    continue
                if i in TWIN and TWIN[i] in today or any(TWIN.get(t) == i for t in today):
                    continue
                if fmt.get(i) == "zoom" and sum(fmt.get(t) == "zoom" for t in today) >= 2:
                    continue
                plan[i] = when; taken.add(when); pool.remove(i)
                break
        day += dt.timedelta(days=1)
    if pool:
        print("UNPLACED", pool)
    p = pd.DataFrame([(i, w, audio[i], fmt.get(i), "keep_upload" if i in LIVE_OK else "song_phone" if audio[i] == "song" else "riser_reupload")
                      for i, w in plan.items()], columns=["id", "publish_pt", "audio", "format", "action"]).sort_values("publish_pt")
    p.to_csv("plan/replan.csv", index=False)
    allp = pd.concat([p, pd.DataFrame([(i, w, "riser" if i.endswith("gr") else "glass", fmt.get(i), "today") for i, w in TODAY.items()],
                                      columns=p.columns)])
    print(allp.audio.value_counts().to_string(), len(allp))
    p["day"] = p.publish_pt.str[:10]; p["slot"] = p.publish_pt.str[11:]
    print(p.pivot_table(index="day", columns="slot", values="id", aggfunc="first").fillna("").to_string())
    print(p.action.value_counts().to_string())


if __name__ == "__main__":
    main()
