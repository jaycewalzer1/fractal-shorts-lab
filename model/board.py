"""Every reel on one page: a chart of how the posted ones did and what is queued, and a board of thumbnails.

Writes charts/reels_{light,dark}.png (posted: views by post date; queued: the slot calendar),
charts/board_posted_{light,dark}.jpg (every posted reel's picture, most viewed first),
charts/board_queue_{light,dark}.jpg (the queue, a week per block, a picture per slot) and BOARD.md
(the two boards plus a table of every reel). Called from model/charts.py; also runs alone:
    python3 model/board.py

Thumbnails are one frame from the rendered file, cached in charts/thumbs/<id>.jpg and committed, so the
GitHub Action can rebuild the boards without the videos. A reel with no local file gets a plain tile.
Colours are the two leading slots of the dataviz reference palette (checked for colour-blind separation
in both themes): blue = formula arm, orange = experiments.
"""
import os, re, glob, subprocess, datetime as dt
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.lines import Line2D
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THEMES = {"light": dict(surface="#fcfcfb", ink="#0b0b0b", ink2="#52514e", muted="#898781", grid="#e1e0d9", axis="#c3c2b7", formula="#2a78d6", experiment="#eb6834", tile="#f0efec"),
          "dark": dict(surface="#1a1a19", ink="#f0efec", ink2="#c3c2b7", muted="#898781", grid="#2c2c2a", axis="#383835", formula="#3987e5", experiment="#d95926", tile="#262624")}
SLOTS = ["09:30", "12:30", "15:30", "18:30", "21:00"]
E_ROT = [("12:30", "21:00"), ("15:30", "21:00"), ("09:30", "18:30"), ("09:30", "12:30"), ("15:30", "18:30")]   # experiment slots, 5-day cycle from Dec 1
HELD = {"2026-12-03 21:00": "Jayce's own Short"}                # in Studio, not a lab video, not in data/videos.csv
SAME_PICTURE = {"z101": "t08", "y303": "y303da", "n503": "n503d", "jm01gr": "jm01g", "n501gr": "n501g", "z102gr": "z102g", "h04": "h04r", "sc02": "sc02g"}
FONT = f"{ROOT}/render/fonts/Inter-Variable.ttf"


def font(size, weight=400):
    try:
        f = ImageFont.truetype(FONT, size)
        try:
            f.set_variation_by_axes([weight] if len(f.get_variation_axes()) == 1 else [size if a["name"] in (b"Optical Size", "Optical Size") else weight for a in f.get_variation_axes()])
        except Exception:
            pass
        return f
    except Exception:
        from matplotlib import font_manager
        return ImageFont.truetype(font_manager.findfont("DejaVu Sans:bold" if weight >= 600 else "DejaVu Sans"), size)


def compact(v):
    return f"{v / 1e6:.1f}M" if v >= 1e6 else f"{v / 1e3:.1f}K" if v >= 1e4 else f"{v / 1e3:.1f}K" if v >= 1e3 else f"{int(v)}"


def reels(d):
    """One row per reel that is posted or queued: when, title, group, status (posted / queued / song), views."""
    rows = []
    recipe = d["format"].eq("zoom") & d["set"].eq("mandelbrot") & d["title"].str.contains(r"in \d+ seconds", case=False)
    for (_, r), rec in zip(d.iterrows(), recipe):
        if r["status"] not in ("public", "scheduled") or pd.isna(r["pub"]):
            continue
        group = r["arm"] if r["arm"] in ("formula", "experiment") else ("formula" if rec else "experiment")
        rows.append(dict(id=r["id"], yid=r["youtube_id"], when=r["pub"], title=r["title"], group=group, format=r["format"],
                         status="posted" if r["status"] == "public" else "queued", views=r["views"] if r["status"] == "public" else np.nan))
    titles = dict(zip(d["id"], d["title"]))
    path = f"{ROOT}/plan/phone_songs.md"
    for line in open(path) if os.path.exists(path) else []:
        m = re.match(r"\| \d+ \| (\w+ \w+ \d+, [\d:]+ [AP]M) \| \d+_([a-z0-9]+)\.mp4 \| ([^|]+) \|", line)
        if m:
            when = dt.datetime.strptime(m.group(1) + " 2026", "%a %b %d, %I:%M %p %Y")
            rows.append(dict(id=m.group(2), yid="", when=pd.Timestamp(when), title=m.group(3).strip(), group="experiment", format="phone_song", status="song", views=np.nan))
    return pd.DataFrame(rows).sort_values("when").reset_index(drop=True)


def thumb(i):
    """Cached 216x384 frame for a reel id, made from the rendered file when one is on this machine."""
    out = f"{ROOT}/charts/thumbs/{i}.jpg"
    if os.path.exists(out):
        return out
    names = [i] + ([SAME_PICTURE[i]] if i in SAME_PICTURE else [])
    src = None
    for n in names:
        for pat in (f"videos/{n}/video.mp4", f"rendered/final/{n}.mp4", f"out/hq/{n}.mp4", f"rendered/riser/{n}.mp4", f"rendered/glass/{n}.mp4", f"rendered/loopC/{n}.mp4", f"out/{n}.mp4",
                    f"out/phone_songs/*_{n}.mp4", f"rendered/*/{n}.mp4", f"out/*/{n}.mp4", f".claude/worktrees/*/out/{n}.mp4"):
            g = sorted(glob.glob(f"{ROOT}/{pat}"))
            if g:
                src = g[0]; break
        if src:
            break
    if not src:
        return None
    try:
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src], capture_output=True, text=True).stdout or 9)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{dur * 0.45:.2f}", "-i", src, "-frames:v", "1", "-vf", "scale=216:384:force_original_aspect_ratio=increase,crop=216:384", "-q:v", "5", out], check=True)
        return out if os.path.exists(out) else None
    except Exception:
        return None


def wrap(draw, text, f, width, lines):
    words, out, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=f) <= width:
            cur = t
        else:
            out.append(cur); cur = w
            if len(out) == lines:
                break
    if len(out) < lines and cur:
        out.append(cur)
    elif len(out) == lines and (cur or len(" ".join(out)) < len(text)):
        last = out[-1]
        while last and draw.textlength(last + "…", font=f) > width:
            last = last[:-1]
        out[-1] = last.rstrip() + "…"
    return out[:lines]


def paste_thumb(img, draw, i, title, box, T, radius=8):
    x, y, w, h = box
    p = thumb(i)
    mask = Image.new("L", (w, h), 0); ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=255)
    if p:
        img.paste(Image.open(p).convert("RGB").resize((w, h), Image.LANCZOS), (x, y), mask)
    else:                                         # no file on disk: a plain tile that says so
        img.paste(Image.new("RGB", (w, h), T["tile"]), (x, y), mask)
        f = font(max(10, w // 11), 500)
        for k, line in enumerate(wrap(draw, "no picture saved", f, w - 12, 2)):
            draw.text((x + w / 2, y + h / 2 - 8 + k * (f.size + 3)), line, font=f, fill=T["muted"], anchor="mm")


def chart(R, T, path, today):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
    fig, (a, b) = plt.subplots(1, 2, figsize=(13, 5.6), gridspec_kw=dict(width_ratios=[1, 1.25], wspace=0.16), facecolor=T["surface"])
    for ax in (a, b):
        ax.set_facecolor(T["surface"])
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_color(T["axis"]); ax.spines[s].set_linewidth(0.8)
        ax.tick_params(colors=T["muted"], length=0, labelsize=9)
        ax.grid(False)                            # charts.py turns grids on globally; this figure draws its own
    P = R[R["status"].eq("posted") & R["views"].notna()]
    a.grid(axis="y", visible=True, color=T["grid"], linewidth=0.8); a.set_axisbelow(True)
    for g in ("experiment", "formula"):
        q = P[P["group"].eq(g)]
        a.scatter(q["when"], q["views"].clip(lower=1), s=74, color=T[g], edgecolors=T["surface"], linewidths=2, zorder=3)
    a.set_yscale("log")
    a.set_yticks([1, 10, 100, 1e3, 1e4, 1e5]); a.set_yticklabels(["1", "10", "100", "1K", "10K", "100K"])
    a.set_ylim(max(0.6, P["views"].min() * 0.5), P["views"].max() * 3.2)
    a.minorticks_off()
    for k, (_, r) in enumerate(P.sort_values("views", ascending=False).head(5).iterrows()):   # label only the five biggest
        a.annotate(compact(r["views"]), (r["when"], r["views"]), xytext=(0, 8), textcoords="offset points", ha="center", va="bottom", fontsize=8.5, color=T["ink2"])
    a.xaxis.set_major_locator(mdates.DayLocator(interval=3)); a.xaxis.set_major_formatter(mdates.DateFormatter("%b %-d"))
    a.set_xlim(P["when"].min() - pd.Timedelta(days=1.5), today + pd.Timedelta(days=1.2))
    a.set_title(f"Posted: {len(P)} reels with a view count so far", loc="left", fontsize=12, color=T["ink"], fontweight="bold", pad=24)
    a.text(0, 1.03, "One dot per reel, at the time it went up. Log scale. Newer reels have had less time.", transform=a.transAxes, fontsize=8.5, color=T["muted"])

    Q = R[~R["status"].eq("posted")]
    d0, d1 = today.normalize(), Q["when"].max().normalize()
    days = pd.date_range(d0, d1)
    for day in days:                              # open slots: a formula slot with nothing in it yet
        es = E_ROT[(day.date() - dt.date(2026, 12, 1)).days % 5] if day.date() >= dt.date(2026, 12, 1) else ()
        for k, s in enumerate(SLOTS):
            key = f"{day.date()} {s}"
            if s not in es and day.date() >= dt.date(2026, 12, 1) and not (Q["when"].dt.strftime("%Y-%m-%d %H:%M") == key).any() and key not in HELD:
                b.scatter([day], [k], s=10, color=T["axis"], zorder=2)
    def slot_of(t):
        return int(np.argmin([abs((t.hour * 60 + t.minute) - (int(s[:2]) * 60 + int(s[3:]))) for s in SLOTS]))
    for g in ("formula", "experiment"):
        q = Q[Q["group"].eq(g) & Q["status"].eq("queued")]
        b.scatter(q["when"].dt.normalize(), [slot_of(t) for t in q["when"]], s=92, marker="s", color=T[g], edgecolors=T["surface"], linewidths=2, zorder=3)
    q = Q[Q["status"].eq("song")]
    b.scatter(q["when"].dt.normalize(), [slot_of(t) for t in q["when"]], s=62, marker="s", facecolors=T["surface"], edgecolors=T["experiment"], linewidths=2, zorder=3)
    b.set_yticks(range(5)); b.set_yticklabels(["9:30 AM", "12:30 PM", "3:30 PM", "6:30 PM", "9:00 PM"]); b.set_ylim(4.6, -0.6)
    b.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO)); b.xaxis.set_major_formatter(mdates.DateFormatter("%b %-d"))
    b.set_xlim(d0 - pd.Timedelta(days=0.8), d1 + pd.Timedelta(days=0.8))
    nq, ns = int(Q["status"].eq("queued").sum()), int(Q["status"].eq("song").sum())
    b.set_title(f"Queued: {nq} scheduled, {ns} phone songs to upload", loc="left", fontsize=12, color=T["ink"], fontweight="bold", pad=24)
    b.text(0, 1.03, "One square per reel, by day and time slot (Pacific): three formula posts, two experiments a day.", transform=b.transAxes, fontsize=8.5, color=T["muted"])
    h = [Line2D([], [], marker="s", ls="", color=T["formula"], markersize=8, label="Formula arm"),
         Line2D([], [], marker="s", ls="", color=T["experiment"], markersize=8, label="Experiment"),
         Line2D([], [], marker="s", ls="", markerfacecolor=T["surface"], markeredgecolor=T["experiment"], markeredgewidth=2, markersize=7, label="Experiment, phone song not uploaded yet"),
         Line2D([], [], marker="o", ls="", color=T["axis"], markersize=3.5, label="Open formula slot")]
    leg = fig.legend(handles=h, loc="lower center", ncol=4, frameon=False, fontsize=9, handletextpad=0.3, columnspacing=1.8, bbox_to_anchor=(0.5, -0.005))
    for t in leg.get_texts():
        t.set_color(T["ink2"])
    fig.subplots_adjust(left=0.05, right=0.985, top=0.86, bottom=0.14)
    fig.savefig(path, dpi=150, facecolor=T["surface"]); plt.close(fig)


def board_posted(R, T, path):
    P = R[R["status"].eq("posted")].sort_values("views", ascending=False, na_position="last")
    cols, tw, th, gap, pad = 6, 216, 384, 26, 40
    cell_h = th + 118
    W = pad * 2 + cols * tw + (cols - 1) * gap
    rows = -(-len(P) // cols)
    img = Image.new("RGB", (W, 104 + rows * cell_h + pad - 20), T["surface"]); d = ImageDraw.Draw(img)
    d.text((pad, 34), "Posted reels, most viewed first", font=font(30, 650), fill=T["ink"])
    d.text((pad, 74), "The bar under each picture is its views against the biggest one. Blue is the formula arm (the 'in N seconds' Mandelbrot zooms), orange is everything else.", font=font(15, 400), fill=T["ink2"])
    top = P["views"].max()
    for n, (_, r) in enumerate(P.iterrows()):
        x, y = pad + (n % cols) * (tw + gap), 110 + (n // cols) * cell_h
        paste_thumb(img, d, r["id"], r["title"], (x, y, tw, th), T)
        if pd.isna(r["views"]):                   # posted since the last pull
            d.text((x, y + th + 14), "no count yet", font=font(16, 500), fill=T["muted"])
        else:
            d.text((x, y + th + 10), compact(r["views"]), font=font(24, 650), fill=T["ink"])
        d.text((x + tw, y + th + 20), f"{r['when'].strftime('%b')} {r['when'].day}", font=font(14, 400), fill=T["muted"], anchor="ra")
        if not pd.isna(r["views"]):
            bw = max(6, int(tw * r["views"] / top))
            d.rounded_rectangle((x, y + th + 44, x + bw, y + th + 52), 4, fill=T[r["group"]])
            d.rectangle((x, y + th + 44, x + min(4, bw), y + th + 52), fill=T[r["group"]])      # square at the baseline
        for k, line in enumerate(wrap(d, r["title"], font(14, 450), tw, 2)):
            d.text((x, y + th + 62 + k * 19), line, font=font(14, 450), fill=T["ink2"])
    img.save(path, quality=88)


def board_queue(R, T, path, today):
    Q = R[~R["status"].eq("posted")]
    start = (today - pd.Timedelta(days=today.weekday())).normalize()
    weeks = int(np.ceil(((Q["when"].max().normalize() - start).days + 1) / 7))
    gut, cw, tw, th, rh, hh, pad = 92, 204, 63, 112, 126, 44, 36
    W = pad * 2 + gut + 7 * cw
    block = hh + 5 * rh + 26
    img = Image.new("RGB", (W, 112 + weeks * block + 10), T["surface"]); d = ImageDraw.Draw(img)
    d.text((pad, 30), "The queue, week by week", font=font(30, 650), fill=T["ink"])
    lx = pad
    for label, kind in (("Formula arm", "formula"), ("Experiment", "experiment"), ("Experiment, phone song not uploaded yet", "song"), ("Open formula slot", "open")):
        if kind == "song":
            d.rounded_rectangle((lx, 81, lx + 13, 94), 3, outline=T["experiment"], width=2)
        elif kind == "open":
            d.ellipse((lx + 3, 84, lx + 10, 91), fill=T["axis"])
        else:
            d.rounded_rectangle((lx, 81, lx + 13, 94), 3, fill=T[kind])
        d.text((lx + 20, 79), label, font=font(15, 400), fill=T["ink2"]); lx += 20 + d.textlength(label, font=font(15, 400)) + 30
    key = {r["when"].strftime("%Y-%m-%d %H:%M"): r for _, r in Q.iterrows()}
    f_id, f_t, f_h = font(12, 600), font(12.5, 420), font(15, 600)
    for w in range(weeks):
        y0 = 112 + w * block
        for k, s in enumerate(["9:30 AM", "12:30 PM", "3:30 PM", "6:30 PM", "9:00 PM"]):
            d.text((pad, y0 + hh + k * rh + 6), s, font=font(13, 500), fill=T["muted"])
        for c in range(7):
            day = start + pd.Timedelta(days=w * 7 + c)
            x = pad + gut + c * cw
            d.text((x, y0 + 8), f"{day.strftime('%a %b')} {day.day}", font=f_h, fill=T["ink"] if day >= today.normalize() else T["muted"])
            d.line((x, y0 + hh - 8, x + cw - 14, y0 + hh - 8), fill=T["grid"], width=1)
            es = E_ROT[(day.date() - dt.date(2026, 12, 1)).days % 5] if day.date() >= dt.date(2026, 12, 1) else SLOTS
            for k, s in enumerate(SLOTS):
                y = y0 + hh + k * rh
                r = key.get(f"{day.date()} {s}")
                tx = x + tw + 10
                if r is None:
                    held = HELD.get(f"{day.date()} {s}")
                    if held:
                        d.text((x, y + 6), held, font=f_t, fill=T["muted"])
                    elif s not in es and today.normalize() <= day <= Q["when"].max().normalize():
                        d.ellipse((x + 2, y + 10, x + 9, y + 17), fill=T["axis"])
                        d.text((x + 16, y + 6), "open", font=f_t, fill=T["muted"])
                    continue
                paste_thumb(img, d, r["id"], r["title"], (x, y, tw, th), T, radius=6)
                if r["status"] == "song":
                    d.rounded_rectangle((tx, y + 3, tx + 11, y + 14), 3, outline=T["experiment"], width=2)
                else:
                    d.rounded_rectangle((tx, y + 3, tx + 11, y + 14), 3, fill=T[r["group"]])
                d.text((tx + 17, y + 2), r["id"], font=f_id, fill=T["muted"])
                for j, line in enumerate(wrap(d, r["title"], f_t, cw - tw - 26, 5)):
                    d.text((tx, y + 22 + j * 17), line, font=f_t, fill=T["ink2"])
    img.save(path, quality=88)


def picture(stem, alt, ext):
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="charts/{stem}_dark.{ext}">'
            f'<img alt="{alt}" src="charts/{stem}_light.{ext}"></picture>')


def build(d=None):
    """Returns the README lines for the 'Every reel' section."""
    os.chdir(ROOT)
    if d is None:
        import analyze
        d = analyze.load()
    R = reels(d)
    snap = pd.read_csv("data/snapshots.csv")
    asof = pd.to_datetime(snap["snapshot_pt"].dropna().astype(str).max() if snap["snapshot_pt"].notna().any() else snap["snapshot_date"].max())
    today = max(asof, R.loc[R["status"].eq("posted"), "when"].max())
    for name, T in THEMES.items():
        chart(R, T, f"charts/reels_{name}.png", today)
        board_posted(R, T, f"charts/board_posted_{name}.jpg")
        board_queue(R, T, f"charts/board_queue_{name}.jpg", today)
    P, Q = R[R["status"].eq("posted")], R[~R["status"].eq("posted")]
    best = P.sort_values("views", ascending=False).iloc[0]
    stamp = f"{asof.strftime('%b')} {asof.day}, {asof.strftime('%H:%M')} PT"
    L = ["# Every reel", "", f"Built by `python3 model/board.py` (and by `model/charts.py`) from `data/videos.csv`, `data/snapshots.csv` and `plan/phone_songs.md`. Views as of {stamp}. Times are Pacific.", "",
         f"**{len(P)} posted, {int(P['views'].sum()):,} views. {int(Q['status'].eq('queued').sum())} scheduled in Studio, {int(Q['status'].eq('song').sum())} phone songs still to upload, last one {Q['when'].max().strftime('%b')} {Q['when'].max().day}.**", "",
         picture("reels", "Posted reels by views and the queue by slot", "png"), "", "## Posted", "", picture("board_posted", "Thumbnails of every posted reel with its views", "jpg"), "",
         "A grey tile means the video file was never kept on the machine that builds this page (the first posts came from an older renderer).", "",
         "## Queued", "", picture("board_queue", "The queue as a weekly calendar with a thumbnail per slot", "jpg"), "",
         "## The same thing as a table", "", "| When (PT) | Reel | Arm | Format | Status | Views |", "|---|---|---|---|---|---|"]
    for _, r in R.iterrows():
        title = r["title"].replace("|", "/")
        link = f"[{title}](https://youtube.com/shorts/{r['yid']})" if r["status"] == "posted" and r["yid"] else title
        status = {"posted": "posted", "queued": "scheduled", "song": "phone song, not uploaded"}[r["status"]]
        views = "" if pd.isna(r["views"]) else f"{int(r['views']):,}"
        L.append(f"| {r['when'].strftime('%b')} {r['when'].day}, {r['when'].strftime('%H:%M')} | {link} `{r['id']}` | {r['group']} | {r['format']} | {status} | {views} |")
    open("BOARD.md", "w").write("\n".join(L) + "\n")
    return ["## Every reel", "",
            f"{len(P)} posted with {int(P['views'].sum()):,} views between them (the biggest: {compact(best['views'])}), {int(Q['status'].eq('queued').sum())} scheduled and {int(Q['status'].eq('song').sum())} phone songs to come. "
            "**[The board](BOARD.md) has a thumbnail of every one, posted and queued, and the same list as a table.**", "",
            picture("reels", "Posted reels by views and the queue by slot", "png"), ""]


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    print("\n".join(build()[:3]))
