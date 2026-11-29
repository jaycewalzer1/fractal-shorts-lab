"""Write plan/new_rows/sound_arp_swap.csv: one row per riser copy of a scheduled arp video (arp ban, 2026-11-28).
Each row is the original's row with the new id, status queued_upload, audio_style riser, the measured length and a
note. Same publish_pt and slot as the original. Run after render/swap_audio.py has written out/<new>_audio_check.json.
Usage: python3 tools/arp_swap_rows.py"""
import csv, json, os

SWAPS = [("n501", "n501a"), ("ib01r", "ib01ra"), ("y303d", "y303da"), ("cr03", "cr03s"), ("n507", "n507a"),
         ("s406", "s406a"), ("fv02", "fv02a"), ("s403", "s403a"), ("gw03", "gw03a")]

rows = {r["id"]: r for r in csv.DictReader(open("data/videos.csv"))}
hdr = next(csv.reader(open("data/videos.csv")))
out = []
for old, new in SWAPS:
    chk = f"out/{new}_audio_check.json"
    if not os.path.exists(chk):
        continue
    c = json.load(open(chk))
    r = dict(rows[old])
    r.update(id=new, youtube_id="", status="queued_upload", audio_style="riser", audio_bpm="0", audio="synth",
             duration_s=str(round(c["video_s"], 3)),
             notes=f"replaces {old}: arp banned. same picture, riser audio (pitch {c['pitch']:g}, rate {c['rate']:.3f}, "
                   f"{'seamless loop' if c['loop'] else 'no loop'}); audio peak {c['peak_dbfs']} dBFS after AAC; "
                   f"audio {c['audio_s']} s = video {c['video_s']} s; md5 {c['md5']}, {c['parts']} parts")
    if old == "y303d":
        r.update(twin_of="y303", twin_kind="audio_ab")    # no longer an exact duplicate: riser vs y303's arp
    out.append(r)
os.makedirs("plan/new_rows", exist_ok=True)
with open("plan/new_rows/sound_arp_swap.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=hdr)
    w.writeheader()
    w.writerows(out)
print(len(out), "rows")
