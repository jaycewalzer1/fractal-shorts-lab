"""Section 6 checks for the round 2 finals (rendered/final/r2_*.mp4) -> reports/round2_qa.json (+ masked frame ones).

    .venv/bin/python tools/round2_qa.py [ids...]

Numbers: ffprobe for format, ffmpeg ebur128 for LUFS and true peak, features/extract.measure for hook and seam, the
twin's own file measured the same way for its seam, the overlay boxes logged in out/<id>.json for the safe area,
spectral-flux onsets for the "no regular tick" rule (longest run of neighbouring gaps within 10% of each other).
"""
import sys, os, json, csv, re, subprocess
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, os.path.join(ROOT, "features"))
sys.path.insert(0, os.path.join(ROOT, "render"))
import finish, extract, post
from PIL import Image, ImageDraw
from round2 import TWINS, CONCEPTS

QA_DIR = "out/r2/qa"
BRANDS = ["minecraft", "backrooms", "roblox", "fortnite", "nintendo", "mario", "pokemon", "apple", "iphone", "tiktok",
          "youtube", "netflix", "disney", "samsung", "android", "lego", "zelda", "portal", "half-life", "steam", "whatsapp",
          "imessage", "messenger", "instagram", "facebook", "slack", "zoom", "teams", "gmail", "outlook", "venmo", "paypal",
          "walmart", "target", "costco", "starbucks", "amazon", "spotify", "screen time", "chase", "gcash", "shopee", "tokopedia"]
W, H = 1080, 1920
SAFE_X1, SAFE_Y1 = int(W * 0.86), int(H * 0.78)


def onset_regularity(mp4):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mp4, "-map", "0:a", "-ac", "1", "-ar", "22050", "-f", "f32le", "-"],
                         capture_output=True).stdout
    a = np.frombuffer(raw, np.float32)
    hop, win = 256, 1024
    frames = np.lib.stride_tricks.sliding_window_view(a, win)[::hop] * np.hanning(win)
    S = np.abs(np.fft.rfft(frames, axis=1))
    flux = np.maximum(0, np.diff(np.log1p(S), axis=0)).sum(1)
    thr = np.median(flux) + 2.5 * flux.std()
    pk = [i for i in range(1, len(flux) - 1) if flux[i] > thr and flux[i] >= flux[i - 1] and flux[i] >= flux[i + 1]]
    t = []
    for i in pk:
        tt = (i + 1) * hop / 22050
        if not t or tt - t[-1] > 0.08:
            t.append(tt)
    g = np.diff(t)
    run = best = 0
    for k in range(1, len(g)):
        run = run + 1 if abs(g[k] - g[k - 1]) < 0.1 * max(g[k], g[k - 1]) else 0
        best = max(best, run)
    return dict(onsets=len(t), equal_gap_run=best + (1 if best else 0), onset_times=[round(x, 2) for x in t])


def masked_frame_one(vid):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f"rendered/final/{vid}.mp4", "-frames:v", "1", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    im = Image.fromarray(np.frombuffer(raw, np.uint8).reshape(H, W, 3).copy())
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle((0, SAFE_Y1, W, H), fill=(255, 0, 0, 110)); d.rectangle((SAFE_X1, 0, W, SAFE_Y1), fill=(255, 0, 0, 110))
    os.makedirs(QA_DIR, exist_ok=True)
    im.save(f"{QA_DIR}/{vid}_f0_masked.png")
    im.resize((360, 640), Image.LANCZOS).save(f"{QA_DIR}/{vid}_f0_360.png")


def check(vid):
    mp4 = f"rendered/final/{vid}.mp4"
    sp = json.load(open(f"specs/{vid}.json"))
    pr = finish.probe(mp4)
    lo = finish.loudness(mp4)
    ft = extract.measure(mp4)
    q = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,codec_type", "-of", "json", mp4],
                                  capture_output=True, text=True).stdout)
    codecs = sorted(s["codec_name"] for s in q["streams"])
    tw = sp["twin_of"]
    tpath = TWINS[tw][0]
    tft = extract.measure(tpath)
    meta = json.load(open(f"out/{vid}.json"))
    boxes = meta.get("text_boxes", [])
    cap = [b for b in boxes if b["what"] == "caption"]
    bad = [b for b in boxes if b["box"][2] > SAFE_X1 or b["box"][3] > SAFE_Y1 or b["box"][1] < int(H * 0.07)]
    cap_h = (cap[0]["box"][3] - cap[0]["box"][1]) if cap else 0
    title = sp["title"]
    words_all = " ".join([title, sp["caption"], sp["description"], sp["hashtags"], json.dumps(sp["overlays"])]).lower()
    brand_hits = [b for b in BRANDS if re.search(r"\b" + re.escape(b) + r"\b", words_all)]
    tick = onset_regularity(mp4)
    masked_frame_one(vid)
    feats_ok = any(r["id"] == vid for r in csv.DictReader(open("plan/new_rows/round2_features.csv")))
    row_ok = os.path.exists("plan/new_rows/round2.csv") and any(r["id"] == vid for r in csv.DictReader(open("plan/new_rows/round2.csv")))
    r = dict(id=vid, res=pr["res"], fps=pr["fps"], codecs=codecs, dur=ft["dur_s"], frames=pr["frames"],
             sample_peak=pr["peak_dbfs"], lufs=lo["lufs"], true_peak=lo["true_peak_dbtp"],
             hook_black=ft["hook_black_frac"], worst_black=ft["hold_worst_black_second"], seam=ft["loop_seam_diff"],
             twin=tw, twin_seam=tft["loop_seam_diff"], caption=sp["caption"], caption_words=len(sp["caption"].split()),
             caption_box=cap[0]["box"] if cap else None, caption_px_h=cap_h, boxes_outside_safe=[b["what"] for b in bad],
             title=title, title_len=len(title), title_has_q_or_num=("?" in title or bool(re.search(r"\d", title))),
             dashes=("—" in words_all or "–" in words_all), hashtags=len(sp["hashtags"].split()),
             brand_hits=brand_hits, audio_style=sp["audio_style"], equal_gap_run=tick["equal_gap_run"], onsets=tick["onsets"],
             spec=True, row=row_ok, features=feats_ok)
    fails = []
    if r["res"] != "1080x1920" or r["fps"] != "30/1" or codecs != ["aac", "h264"]:
        fails.append("format")
    if not 9 <= r["dur"] <= 15:
        fails.append("length")
    if r["true_peak"] is None or r["true_peak"] > -1.0 or r["sample_peak"] > -1.0:
        fails.append("peak")
    if abs(r["lufs"] + 14) > 0.6:
        fails.append("lufs")
    if r["hook_black"] >= 0.15:
        fails.append("hook_black")
    if r["worst_black"] >= 0.5:
        fails.append("worst_black")
    if r["seam"] > r["twin_seam"]:
        fails.append("seam")
    if not cap or bad or r["caption_words"] > 7:
        fails.append("caption/safe")
    if r["title_len"] >= 70 or not r["title_has_q_or_num"] or r["dashes"] or r["hashtags"] != 3:
        fails.append("title")
    if brand_hits:
        fails.append("brand")
    if not sp["audio_style"].startswith("asmr_glass"):
        fails.append("audio family")
    if r["equal_gap_run"] >= 4:
        fails.append("regular ticks")
    if not (row_ok and feats_ok):
        fails.append("row/features")
    r["fails"] = fails
    r["verdict"] = "PASS" if not fails else "FAIL"
    print(json.dumps(r), flush=True)
    return r


if __name__ == "__main__":
    ids = sys.argv[1:] or list(CONCEPTS)
    p = "reports/round2_qa.json"
    allr = json.load(open(p)) if os.path.exists(p) else {}
    for v in ids:
        allr[v] = check(v)
    json.dump(allr, open(p, "w"), indent=1)
