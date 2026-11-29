"""Overlay modes and finished-format builds on top of raw zoom renders (out/<raw>.mp4, 1080x1920, 30 fps).

API for other modules (march, looks, deep, ...)
-----------------------------------------------
    import post
    clip = post.Clip.open("z102")                 # an id in out/ or a path to any mp4 (zoom log read from out/<id>.json)
    clip = post.Clip.from_frames(frames, zl=None, audio=None)   # frames: list/iterable of PIL images or HxWx3 uint8 arrays
    clip = post.apply_overlay(clip, "caption", text="one more zoom then bed")
    clip = post.apply_overlay(clip, "hud", label="depth", start=0, end=412, unit="m", pos="bl")
    clip.write("sp01")                            # out/hq/sp01.mp4 + out/hq/sp01.cues.json + out/sp01.json
                                                  # + rendered/previews/overlay/sp01.jpg (first, middle, last frame)
    frames = list(clip.iter())                    # or take the frames back instead of writing

    apply_overlay(frames_or_path_or_clip, mode, **kw) always returns a Clip, so calls chain. Modes are lazy
    (frames stream from ffmpeg), so a 15 s clip never sits in memory. Modes that add frames (tail, doors,
    lowpower, freeze_tag, end_card, repeat, retime) update clip.n and clip.zl right away, so the overlays
    applied after them see the final length.

    Per-frame drawing, for code that renders its own frames (march's first-person HUDs):
        post.draw_caption(img, text)                          -> bbox
        post.draw_hud_value(img, label, value_text, pos="bl", slot=0)   -> bbox
        post.draw_hud_bar(img, label, frac, value_text=None, pos="bl", slot=0) -> bbox
        post.draw_battery(img, pct, pos="bl", slot=0, label=None)       -> bbox
    img is an RGB PIL image, drawn in place. Every bbox is checked against the Shorts safe area.

Safe area (Shorts UI): no text in the bottom 22% or the right 14% of the frame, and nothing in the top 7%
(search and camera icons). SAFE = (x0, y0, x1, y1) below. Fonts are vendored OFL fonts in render/fonts/
(Inter for captions, JetBrains Mono for HUD numbers).

HUD style (ours, generic): thin white line art (3 px at 1080 wide), corner brackets instead of boxes,
lower-case mono labels, mono numbers, a soft dark halo under every line so it reads on any fractal.

New modes, CLI: python3 render/post.py <mode> <id> <raw> key=value ...
  caption    text= [y=0.10] [style=plate|outline] [size=]            one line, big, inside the safe area
  clock      start=2:07 end=5:58 [ampm=AM] [until=s] [flip=6:00 flip_at=s]   digital clock, colon blinks
  bar        [label=loading] [stall_at=s] [top=99]                   progress bar that crawls and never passes 99%
  floor      [end=4e9] [prefix=B]                                    elevator floor display tied to zoom depth
  battery    [pos=bl]                                                battery 100% -> 1% tied to zoom depth
  stopwatch  [to=9.0] [zoom=yes]                                     stopwatch 0.00 -> to, plus live zoom factor
  hud        label= [start= end= unit= fmt=] [values=[...]] [bar=no] [icon=battery] [pos=bl] [slot=0]
  split      b=<raw2> [layout=stack|side] [fake=a|b] [x_at=s] [label_a= label_b=]   red X lands on the fake
  freeze_tag [hold=3.0] [cx= cy=]                                    freeze the last frame, blank name tag
  end_card   text= [dur=1.5] [dim=0.4]                               card over the dimmed last frame, ^ = superscript
  doors      [hold=2.0]                                              elevator doors close, ding, open on the last frame
  lowpower   [hold=2.0]                                              "low power mode" toast, frame dims
  tail       hold= [push=0.03]                                       hold the last frame (slow push) to reach a length
  lift       [seconds=1.0] [fade=0.6] [tint=r,g,b]                   lift black pixels on the first frames only
  warm       start=s [ramp=1.2]                                      sunrise gradient-map from start to the end
  repeat     count=2                                                 play the clip N times (exact loops)
  retime     to=s                                                    resample to an exact length (logs the speed change)
Round 2 modes (everyday life; t < 0 means seconds before the end; items at t <= 0 are fully on screen in frame one):
  chat       msgs=[[t,l|r,text,name],...] [top= bottom=] [typing=[[t0,t1,side],...]] [names=yes]   our own chat bubbles
  compose    steps=[["type",s],["wait",s],["del"],["at",t],...] [y=0.665] [label=draft]   a field where drafts get typed and deleted
  checklist  title= items=[...] events=[[t,"check",i],[t,"add",text,indent],[t,"left",N]]   to-do card that grows
  receipt    lines=[[t,item,price],...] [footer=[t,text]]                    paper receipt feeding out, running total
  notify     items=[[t,title,body,until,icon],...] [y=0.235] [stack=3]       notification cards, icons: bell clock mute wallet basket cal phone drop
  readout    label= keys=[[t,v],...] [kind=int|money|hms|hm|pct] [curve=linear|step|ease] [bar=yes top=]   keyframed HUD number or bar
  statuslist title= rows=[[t,label,value,red|amber|green|grey|blue],...]     HUD status panel
Finished videos: python3 render/post.py build specs/<id>.json   (spec holds "raw" and an "overlays" list)
Mode demo via the CLI writes its preview to rendered/previews/overlay/<mode>.jpg; build writes <id>.jpg.

Raw helpers:
  python3 render/post.py twin_raw specs/z102.json rendered/z102.json
      re-render a twin's raw on its logged target. Boundary search is chaotic across machines, so a plain
      re-render can land on a different mini-set (z102 and n507 did on this Mac); this pins the logged one.
  python3 render/post.py fake_twin specs/n501.json 3.03 n501f
      the same zoom settings with z^3.03 + c (the Misiurewicz point is followed to the new set), for sp06.

Cues: modes that would carry a sound (ding, alarm, shutter...) do not mix audio. They log
{"t": seconds, "cue": name} into out/hq/<id>.cues.json so the cue sounds can be mixed in later.

Legacy formats (positional args, unchanged): guess scale reverse race versus spot drop plain
  Usage: python3 render/post.py <format> <id> <raw> [raw2] [args ...]
"""
import sys, os, json, math, subprocess, wave
import numpy as np
import numba as nb
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zoom

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
OUT = os.path.join(ROOT, "out")
PREV = os.path.join(ROOT, "rendered", "previews", "overlay")
W, H, FPS = 1080, 1920, 30
SR = 44100

FONT_SANS = os.path.join(HERE, "fonts", "Inter-Variable.ttf")
FONT_MONO = os.path.join(HERE, "fonts", "JetBrainsMono-Variable.ttf")
_DJ = "/usr/share/fonts/truetype/dejavu/"
# legacy formats keep DejaVu where it exists (the machine they were made on), else the vendored fonts
if not os.path.exists(_DJ + "DejaVuSans-Bold.ttf"):     # macOS: same DejaVu files, shipped with matplotlib
    try:
        import matplotlib
        _DJ = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf") + "/"
    except ImportError:
        pass
BOLD = _DJ + "DejaVuSans-Bold.ttf" if os.path.exists(_DJ + "DejaVuSans-Bold.ttf") else FONT_SANS
MONO = _DJ + "DejaVuSansMono-Bold.ttf" if os.path.exists(_DJ + "DejaVuSansMono-Bold.ttf") else FONT_MONO

SAFE = (48, int(H * 0.07), int(W * 0.86), int(H * 0.78))      # x0, y0, x1, y1: 48, 134, 928, 1497
WHITE, INK, RED = (255, 255, 255), (14, 14, 18), (235, 40, 40)
LINE = 5
BACK = (6, 8, 12, 120)          # translucent backing inside the brackets, so thin lines read on busy fractals

_fonts = {}


def font(kind="sans", size=64, weight=700):
    """Vendored variable fonts at a given weight (cached)."""
    key = (kind, int(size), weight)
    if key not in _fonts:
        path = FONT_SANS if kind == "sans" else FONT_MONO
        f = ImageFont.truetype(path, int(size))
        try:
            f.set_variation_by_axes([32, weight] if kind == "sans" else [weight])
        except Exception:
            pass
        _fonts[key] = f
    return _fonts[key]


# ---------------------------------------------------------------- frame io
def probe_frames(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                          "stream=nb_read_packets", "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    return int(out.strip())


def frames(path):
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         stdout=subprocess.PIPE)
    n = W * H * 3
    try:
        while True:
            b = p.stdout.read(n)
            if len(b) < n:
                break
            yield Image.frombuffer("RGB", (W, H), b).copy()
    finally:
        p.stdout.close(); p.kill(); p.wait()


def read_audio(path, af=None):
    cmd = ["ffmpeg", "-loglevel", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(SR)]
    if af:
        cmd += ["-af", af]
    raw = subprocess.run(cmd + ["-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def resolve(raw):
    """raw id or path -> (mp4 path, meta dict or {})."""
    if os.path.exists(raw):
        path = raw
        rid = os.path.splitext(os.path.basename(raw))[0]
    else:
        rid, path = raw, f"{OUT}/{raw}.mp4"
    m = {}
    for cand in (f"{OUT}/{rid}.json", os.path.splitext(path)[0] + ".json"):
        if os.path.exists(cand):
            m = json.load(open(cand))
            break
    return path, rid, m


class Clip:
    """A lazy stream of frames plus what overlays need to know: length, per-frame zoom (log10), audio, cues."""

    def __init__(self, gen_fn, n, zl=None, audio=None, meta=None, raw_ids=None):
        self._gen = gen_fn          # zero-arg callable returning a fresh frame iterator
        self.n = n
        self.zl = list(zl) if zl is not None else None
        self.audio = audio          # mono float32 at SR, or None
        self.meta = dict(meta or {})
        self.raw_ids = list(raw_ids or [])
        self.cues, self.boxes, self.log = [], [], []
        self.n_raw = n              # frames that are the raw zoom itself (before any added tail)
        self.preview_mid = None     # a mode can point the preview's middle frame at its payoff

    @classmethod
    def open(cls, raw):
        path, rid, m = resolve(raw)
        zl = m.get("frame_zoom_log10")
        n = len(zl) if zl else probe_frames(path)
        return cls(lambda: frames(path), n, zl, read_audio(path), m, [rid])

    @classmethod
    def from_frames(cls, frs, zl=None, audio=None, meta=None):
        frs = [f if isinstance(f, Image.Image) else Image.fromarray(np.asarray(f, np.uint8)) for f in frs]
        return cls(lambda: (f.copy() for f in frs), len(frs), zl, audio, meta)

    def iter(self):
        return self._gen()

    def then(self, fn):
        """New lazy stage: fn(src_iterator) -> iterator."""
        prev = self._gen
        self._gen = lambda: fn(prev())
        return self

    def extend(self, k, zl_tail=None):
        """k frames get added at the end: keep the zoom log in step."""
        if self.zl is not None:
            self.zl += list(zl_tail) if zl_tail is not None else [self.zl[-1]] * k
        self.n += k

    def t(self, i):
        return i / FPS

    def cue(self, name, t, note=""):
        self.cues.append(dict(t=round(float(t), 3), cue=name, **({"note": note} if note else {})))

    def zoom_frac(self, i):
        """0 at the first frame, 1 where the zoom is deepest (log scale)."""
        if not self.zl:
            return min(1.0, i / max(1, self.n_raw - 1))
        top = max(self.zl) or 1.0
        return max(0.0, min(1.0, self.zl[min(i, len(self.zl) - 1)] / top))

    def zoom_factor(self, i):
        if not self.zl:
            return float(self.meta.get("zoom_factor", 1.0)) ** self.zoom_frac(i)
        return 10 ** self.zl[min(i, len(self.zl) - 1)]

    # -------- output
    def write(self, vid, preview=None, extra_meta=None, hygiene=False, mix_cues=False, beds=None):
        """hygiene: loop file hygiene (notes/loops.md 1). Audio at the module SR (set post.SR = 48000 first),
        exactly n * SR / FPS samples, no fades, waveform continuous across the wrap, no -shortest.
        mix_cues: mix the logged cues (ding, alarm, ...) from render/extras.py into the bed at their times.
        beds: [(cue name, gain dB)] tiled under the whole clip (e.g. cue_hum)."""
        os.makedirs(f"{OUT}/hq", exist_ok=True)
        os.makedirs(PREV, exist_ok=True)
        wav = f"{OUT}/hq/{vid}.wav"          # kept (gitignored): the bed the cue sounds get mixed onto
        write_wav(wav, self.audio_out(hygiene, mix_cues, beds))
        aargs = ["-c:a", "aac", "-b:a", "128k"] + (["-ar", str(SR)] if hygiene else ["-shortest"])
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
               "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a",
               "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-maxrate", "12M", "-bufsize", "24M", "-pix_fmt", "yuv420p",
               *aargs, "-movflags", "+faststart", f"{OUT}/hq/{vid}.mp4"]
        ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        mid = self.preview_mid if self.preview_mid is not None else self.n // 2
        keep, k = {0: None, mid: None, self.n - 1: None}, 0
        for k, fr in enumerate(self.iter()):
            fr = fr.convert("RGB")
            if fr.size != (W, H):
                fr = fr.resize((W, H), Image.LANCZOS)
            ff.stdin.write(fr.tobytes())
            if k in keep:
                keep[k] = fr.copy()
        ff.stdin.close(); ff.wait()
        sheet = Image.new("RGB", (3 * W // 3, H // 3), (0, 0, 0))
        for j, (i, fr) in enumerate(sorted(keep.items())):
            if fr is not None:
                sheet.paste(fr.resize((W // 3, H // 3), Image.LANCZOS), (j * W // 3, 0))
        ppath = preview or f"{PREV}/{vid}.jpg"
        sheet.save(ppath, quality=86)
        json.dump(dict(id=vid, cues=sorted(self.cues, key=lambda c: c["t"]), duration_s=round(self.n / FPS, 3),
                       note="cue sounds are not mixed in; mix each at t seconds"),
                  open(f"{OUT}/hq/{vid}.cues.json", "w"), indent=1)
        m = {k_: v for k_, v in self.meta.items() if k_ != "frame_zoom_log10"}
        m.update(id=vid, raw=self.raw_ids, resolution=f"{W}x{H}", duration_s=round(self.n / FPS, 3),
                 overlay_log=self.log, text_boxes=self.boxes, cues=self.cues, **(extra_meta or {}))
        json.dump(m, open(f"{OUT}/{vid}.json", "w"), indent=1)
        print("done", vid, f"{self.n / FPS:.2f}s", f"{OUT}/hq/{vid}.mp4", ppath, flush=True)
        return f"{OUT}/hq/{vid}.mp4"

    def audio_out(self, hygiene=False, mix_cues=False, beds=None):
        n = int(round(self.n / FPS * SR))
        a = self.audio if self.audio is not None and len(self.audio) else np.zeros(SR, np.float32)
        a = np.resize(a, n).astype(np.float32)          # cyclic: added tails continue the (looping) synth
        if mix_cues or beds:
            a = mix_cue_sounds(a, self.cues if mix_cues else [], beds or [])
        if hygiene:
            import loop as seamloop
            a, _ = seamloop.fix_wrap(a.astype(np.float64), sr=SR)
            a = a.astype(np.float32)
        else:
            f = int(0.030 * SR)              # 30 ms eased fades: a hard start makes AAC overshoot past 0 dBFS
            a[:f] *= np.linspace(0, 1, f) ** 2; a[-f:] *= np.linspace(1, 0, f) ** 2
        pk = np.abs(a).max()
        # -2.5 dBFS before AAC, so encoder overshoot stays under -1 dBFS. Mixed cues and the E seam hit are
        # sharper transients (sp02 measured -0.87 after AAC at 0.75), so those builds sit at -4 dBFS.
        cap = 0.63 if (mix_cues and self.cues) or hygiene else 0.75
        if pk > cap:
            a *= cap / pk
        return a


# logged cue name -> the synthesized cue in render/extras.py ("stuck" and "end_card" have no sound)
CUE_SOUND = {"alarm": "cue_alarm", "ding": "cue_ding", "lowpower": "cue_lowpower", "x": "cue_sting_x",
             "land": "cue_sting_land", "shutter": "cue_click"}
CUE_GAIN_DB = -5.0


def mix_cue_sounds(a, cues, beds=()):
    """Drop the extras.py cue sounds into the bed a (mono float at the module SR) at their logged times.
    beds: [(cue name, gain dB)] tiled from 0 to the end (cue_hum is seamless at 1.0 s)."""
    import extras
    from scipy.signal import resample_poly
    from math import gcd
    a = a.astype(np.float64).copy()
    g = gcd(SR, extras.SR)

    def snd(name):
        s = extras.cue_array(name)
        return resample_poly(s, SR // g, extras.SR // g) if SR != extras.SR else s
    for name, gain in beds:
        s = snd(name)
        a += np.resize(s, len(a)) * 10 ** (gain / 20)
    for cu in cues:
        name = CUE_SOUND.get(cu["cue"])
        if not name:
            continue
        s = snd(name) * 10 ** (CUE_GAIN_DB / 20)
        i = int(round(cu["t"] * SR))
        s = s[:max(0, len(a) - i)]
        a[i:i + len(s)] += s
    return a.astype(np.float32)


def write_wav(path, a):
    pcm = (np.clip(a, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


# ---------------------------------------------------------------- drawing primitives
def in_safe(b):
    x0, y0, x1, y1 = SAFE
    return b[0] >= x0 and b[1] >= y0 and b[2] <= x1 and b[3] <= y1


def _check(b, what):
    if not in_safe(b):
        print(f"warning: {what} at {tuple(int(v) for v in b)} leaves the safe area {SAFE}", file=sys.stderr)
    return tuple(int(v) for v in b)


def composite(img, layer, box=None, halo=0.6, blur=4):
    """Put an RGBA layer onto img with a soft dark halo under it (legibility on any background)."""
    box = box or (0, 0, W, H)
    box = (max(0, int(box[0]) - 16), max(0, int(box[1]) - 16), min(W, int(box[2]) + 16), min(H, int(box[3]) + 16))
    sub = layer.crop(box)
    a = sub.getchannel("A")
    if halo > 0:
        sh = a.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * halo))
        shadow = Image.new("RGBA", sub.size, (0, 0, 0, 0)); shadow.putalpha(sh)
        base = img.crop(box).convert("RGBA")
        base.alpha_composite(shadow); base.alpha_composite(sub)
    else:
        base = img.crop(box).convert("RGBA"); base.alpha_composite(sub)
    img.paste(base.convert("RGB"), box[:2])


def _layer():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def fit_size(text, kind, weight, max_w, start, lo):
    d = ImageDraw.Draw(Image.new("L", (8, 8)))
    s = start
    while s > lo and d.textlength(text, font=font(kind, s, weight)) > max_w:
        s -= 2
    return s


_cap_cache = {}


def draw_caption(img, text, y=0.10, style="plate", size=None, max_size=92, min_size=62, weight=750):
    """One line, big, high contrast, inside the safe area. Falls back to two lines only if one line
    would need a font smaller than min_size (warns: rewrite the caption shorter)."""
    key = (text, y, style, size, max_size, min_size, weight)
    if key not in _cap_cache:
        _cap_cache[key] = _caption_layer(*key)
    L, box, halo, blur = _cap_cache[key]
    composite(img, L, box, halo=halo, blur=blur)
    return _check(box, "caption")


def _caption_layer(text, y, style, size, max_size, min_size, weight):
    x0, _, x1, _ = SAFE
    pad_x, pad_y = 34, 22
    avail = (x1 - x0) - 2 * pad_x
    lines = [text]
    s = size or fit_size(text, "sans", weight, avail, max_size, min_size)
    d0 = ImageDraw.Draw(Image.new("L", (8, 8)))
    if d0.textlength(text, font=font("sans", s, weight)) > avail:
        words = text.split()
        best = min(range(1, len(words)), key=lambda k: abs(len(" ".join(words[:k])) - len(" ".join(words[k:]))))
        lines = [" ".join(words[:best]), " ".join(words[best:])]
        s = size or min(fit_size(l, "sans", weight, avail, max_size, 40) for l in lines)
        print(f"warning: caption '{text}' needs two lines at {s}px; one line would be under {min_size}px", file=sys.stderr)
    f = font("sans", s, weight)
    asc, desc = f.getmetrics()
    lh = int(s * 1.12)
    tw = max(d0.textlength(l, font=f) for l in lines)
    bw, bh = tw + 2 * pad_x, lh * len(lines) + 2 * pad_y - (lh - s) // 2
    cx = W / 2 if (W / 2 - bw / 2 >= x0 and W / 2 + bw / 2 <= x1) else (x0 + x1) / 2
    top = int(H * y)
    box = (cx - bw / 2, top, cx + bw / 2, top + bh)
    L = _layer(); d = ImageDraw.Draw(L)
    if style == "plate":
        d.rounded_rectangle(box, radius=int(s * 0.32), fill=(255, 255, 255, 246))
        for k, l in enumerate(lines):
            lw = d.textlength(l, font=f)
            d.text((cx - lw / 2, top + pad_y + k * lh - int(s * 0.06)), l, font=f, fill=INK + (255,))
        return L, box, 0.35, 10
    else:
        for k, l in enumerate(lines):
            lw = d.textlength(l, font=f)
            d.text((cx - lw / 2, top + pad_y + k * lh), l, font=f, fill=WHITE + (255,), stroke_width=max(4, s // 11),
                   stroke_fill=(0, 0, 0, 255))
        return L, box, 0.5, 4


def _hud_origin(pos, slot, w, h):
    """Anchor a HUD block. pos: bl (above the Shorts UI band, left), tl (under the caption, left), tc, bc."""
    x0, y0, x1, y1 = SAFE
    gap = 26
    if pos == "bl":
        x, y = x0 + 22, y1 - 22 - h - slot * (h + gap)
    elif pos == "br":
        x, y = x1 - 22 - w, y1 - 22 - h - slot * (h + gap)
    elif pos == "tl":
        x, y = x0 + 22, int(H * 0.235) + slot * (h + gap)
    elif pos == "tc":
        x, y = (x0 + x1) / 2 - w / 2, int(H * 0.235) + slot * (h + gap)
    elif pos == "bc":
        x, y = (x0 + x1) / 2 - w / 2, y1 - 22 - h - slot * (h + gap)
    elif pos == "c":
        x, y = (x0 + x1) / 2 - w / 2, H * 0.45 - h / 2 + slot * (h + gap)
    else:                                   # explicit "x,y"
        x, y = (float(v) for v in str(pos).split(","))
    return int(x), int(y)


def brackets(d, box, arm=28, width=LINE, fill=WHITE + (255,), back=True):
    """Corner brackets: the signature line-art frame of our HUD."""
    x0, y0, x1, y1 = box
    if back:
        d.rectangle((x0 + 3, y0 + 3, x1 - 3, y1 - 3), fill=BACK)
    for (cx, cy, sx, sy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        d.line([(cx, cy + sy * arm), (cx, cy), (cx + sx * arm, cy)], fill=fill, width=width)


def draw_hud_value(img, label, value, pos="bl", slot=0, size=84, min_w=0, color=WHITE, label_size=34):
    """A labelled mono readout in corner brackets."""
    fv, fl = font("mono", size, 700), font("mono", label_size, 600)
    d0 = ImageDraw.Draw(Image.new("L", (8, 8)))
    vw, lw = d0.textlength(value, font=fv), d0.textlength(label, font=fl)
    pad = 22
    w = int(max(vw, lw, min_w) + 2 * pad)
    h = int(label_size + size + 2 * pad + 10)
    x, y = _hud_origin(pos, slot, w, h)
    L = _layer(); d = ImageDraw.Draw(L)
    box = (x, y, x + w, y + h)
    brackets(d, box)
    d.text((x + pad, y + pad - 4), label, font=fl, fill=(255, 255, 255, 230))
    d.text((x + pad, y + pad + label_size + 2), value, font=fv, fill=color + (255,))
    composite(img, L, box)
    return _check(box, f"hud {label}")


def draw_hud_bar(img, label, frac, value=None, pos="bl", slot=0, w=620, color=WHITE, ticks=10, label_size=36):
    """A labelled thin-outline bar, filled to frac (0..1), with tick marks."""
    fl = font("mono", label_size, 600)
    pad, bh = 22, 44
    h = label_size + bh + 2 * pad + 14
    x, y = _hud_origin(pos, slot, w, h)
    L = _layer(); d = ImageDraw.Draw(L)
    box = (x, y, x + w, y + h)
    brackets(d, box)
    d.text((x + pad, y + pad - 4), label, font=fl, fill=(255, 255, 255, 230))
    if value is not None:
        vw = d.textlength(value, font=fl)
        d.text((x + w - pad - vw, y + pad - 4), value, font=fl, fill=color + (255,))
    bx0, by0, bx1, by1 = x + pad, y + pad + label_size + 10, x + w - pad, y + pad + label_size + 10 + bh
    d.rectangle((bx0, by0, bx1, by1), outline=WHITE + (255,), width=LINE)
    fw = int((bx1 - bx0 - 10) * max(0.0, min(1.0, frac)))
    if fw > 0:
        d.rectangle((bx0 + 5, by0 + 5, bx0 + 5 + fw, by1 - 5), fill=color + (235,))
    for k in range(1, ticks):
        tx = bx0 + (bx1 - bx0) * k / ticks
        d.line([(tx, by1 + 4), (tx, by1 + 12)], fill=(255, 255, 255, 190), width=2)
    composite(img, L, box)
    return _check(box, f"hud bar {label}")


def draw_battery(img, pct, pos="bl", slot=0, label=None, size=1.0, show_pct=True):
    """Line-art battery: outline, nub, fill (turns red under 20%), mono percent beside it."""
    pct = max(0.0, min(100.0, pct))
    bw, bh, pad = int(170 * size), int(78 * size), 22
    fv = font("mono", int(66 * size), 700)
    fl = font("mono", 34, 600)
    d0 = ImageDraw.Draw(Image.new("L", (8, 8)))
    txt = f"{pct:.0f}%"
    tw = d0.textlength("100%", font=fv)
    lab_h = 44 if label else 0
    w = int(pad + bw + 16 + 18 + tw + pad)
    h = int(lab_h + bh + 2 * pad)
    x, y = _hud_origin(pos, slot, w, h)
    L = _layer(); d = ImageDraw.Draw(L)
    box = (x, y, x + w, y + h)
    brackets(d, box)
    if label:
        d.text((x + pad, y + pad - 6), label, font=fl, fill=(255, 255, 255, 215))
    bx, by = x + pad, y + pad + lab_h
    d.rounded_rectangle((bx, by, bx + bw, by + bh), radius=int(12 * size), outline=WHITE + (255,), width=LINE + 1)
    d.rounded_rectangle((bx + bw + 4, by + bh * 0.3, bx + bw + 16, by + bh * 0.7), radius=4, fill=WHITE + (255,))
    col = RED if pct < 20 else WHITE
    fw = (bw - 20) * pct / 100
    if fw >= 1:
        d.rounded_rectangle((bx + 10, by + 10, bx + 10 + fw, by + bh - 10), radius=int(6 * size), fill=col + (240,))
    if show_pct:
        d.text((bx + bw + 34, by + bh / 2 - fv.size * 0.62), txt, font=fv, fill=col + (255,))
    composite(img, L, box)
    return _check(box, "battery")


def superscript(d, xy, text, f, f_small, fill):
    """Draw text where '^' raises the following token. Returns width."""
    x, y = xy
    parts = text.split("^")
    for k, p in enumerate(parts):
        if k == 0:
            d.text((x, y), p, font=f, fill=fill); x += d.textlength(p, font=f)
        else:
            tok, _, rest = p.partition(" ")
            d.text((x + 2, y - f.size * 0.12), tok, font=f_small, fill=fill); x += d.textlength(tok, font=f_small) + 4
            if rest:
                rest = " " + rest
                d.text((x, y), rest, font=f, fill=fill); x += d.textlength(rest, font=f)
    return x - xy[0]


def text_width_sup(text, f, fs):
    d = ImageDraw.Draw(Image.new("L", (8, 8)))
    return superscript(d, (0, 0), text, f, fs, 255)


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def lum_of(arr):
    return arr.mean(-1) / 255.0


def lift_blacks(img, amount, tint=(34, 38, 78), knee=0.10):
    """Lift near-black pixels toward tint (amount 0..1). Only dark pixels move; colour areas stay as rendered."""
    if amount <= 0:
        return img
    a = np.asarray(img, np.float32)
    w = np.clip(1 - lum_of(a) / knee, 0, 1)[..., None] * amount
    a = a + w * np.array(tint, np.float32)
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


SUNRISE = np.array([(52, 14, 40), (150, 40, 50), (240, 110, 50), (255, 190, 100), (255, 238, 200)], np.float32)


def sunrise_map(img, p):
    """Blend toward a dawn gradient map of the frame's own luminance (p 0..1)."""
    if p <= 0:
        return img
    a = np.asarray(img, np.float32)
    l = lum_of(a)
    x = np.clip(l, 0, 1) * (len(SUNRISE) - 1)
    i0 = np.floor(x).astype(np.int32).clip(0, len(SUNRISE) - 2)
    fr = (x - i0)[..., None]
    g = SUNRISE[i0] * (1 - fr) + SUNRISE[i0 + 1] * fr
    a = a * (1 - 0.75 * p) + g * 0.75 * p
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def push(img, s):
    """Centre crop scale-up by s (>=1): a slow push-in on a held frame."""
    if s <= 1.0001:
        return img
    cw, ch = W / s, H / s
    return img.resize((W, H), Image.BICUBIC, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))


def dim(img, k):
    return Image.fromarray((np.asarray(img, np.float32) * k).clip(0, 255).astype(np.uint8))


# ---------------------------------------------------------------- modes
def m_caption(c, text, y=0.10, style="plate", size=None):
    c.log.append(dict(mode="caption", text=text, y=y, style=style))
    box = draw_caption(Image.new("RGB", (W, H)), text, y, style, size)
    c.boxes.append(dict(what="caption", box=box, text=text))
    c.meta["caption"] = text

    def g(src):
        for f in src:
            draw_caption(f, text, y, style, size)
            yield f
    return c.then(g)


def _clock_parse(s):
    h, m = str(s).split(":")
    return int(h) * 60 + int(m)


def m_clock(c, start="2:07", end="5:58", ampm="AM", until=None, flip=None, flip_at=None, pos="bl", label="tonight"):
    a, b = _clock_parse(start), _clock_parse(end)
    nu = int(round(until * FPS)) if until is not None else c.n_raw
    fl = int(round(flip_at * FPS)) if (flip and flip_at is not None) else None
    if fl is not None:
        c.cue("alarm", fl / FPS, f"clock flips to {flip} {ampm}")
    c.log.append(dict(mode="clock", start=start, end=end, until_s=nu / FPS, flip=flip, flip_at=flip_at))
    c.meta["hud"] = "clock"

    def label_at(i):
        if fl is not None and i >= fl:
            mins = _clock_parse(flip)
        else:
            mins = a + (b - a) * min(1.0, i / max(1, nu - 1))
        mins = int(mins)
        hh = mins // 60 % 12 or 12
        colon = ":" if (i // 15) % 2 == 0 or (fl is not None and i >= fl) else " "
        return f"{hh}{colon}{mins % 60:02d} {ampm}"

    def g(src):
        for i, f in enumerate(src):
            ringing = fl is not None and i >= fl and (i - fl) // 6 % 2 == 0
            box = draw_hud_value(f, "alarm" if ringing else label, label_at(i), pos=pos, size=96, min_w=430,
                                 color=(255, 225, 170) if ringing else WHITE)
            if i == 0:
                c.boxes.append(dict(what="clock", box=box))
            yield f
    return c.then(g)


def m_bar(c, label="loading", stall_at=None, top=99, pos="bc"):
    """Crawls with small stalls, slows into `top`% and sits there. The loop seam snaps it back to 0."""
    n = c.n
    st = int(round((stall_at if stall_at is not None else c.n / FPS - 1.7) * FPS))
    st = max(2, min(st, n - 1))
    rng = np.random.default_rng(7)
    steps = rng.random(st) ** 3                   # bursty progress with stalls
    steps[rng.random(st) < 0.18] = 0
    curve = np.cumsum(steps); curve = curve / curve[-1]
    curve = 1 - (1 - curve) ** 1.6                 # slows down toward the top
    pct = np.concatenate([[0.0], top * curve[:-1], np.full(max(0, n - st + 1), float(top))])[:n]
    c.log.append(dict(mode="bar", label=label, top=top, stall_at_s=round(st / FPS, 2)))
    c.meta["hud"] = "bar"
    c.cue("stuck", st / FPS, f"bar reaches {top}% and stops")

    def g(src):
        for i, f in enumerate(src):
            dots = "." * (1 + (i // 10) % 3)
            box = draw_hud_bar(f, f"{label}{dots:<3}", pct[i] / 100, f"{int(pct[i])}%", pos=pos, w=780, label_size=44)
            if i == 0:
                c.boxes.append(dict(what="bar", box=box))
            yield f
    return c.then(g)


def m_floor(c, end=4e9, prefix="B", pos="tc", label="floor"):
    """Elevator display. Floor number = end ** (zoom depth / max depth), so it tracks the real zoom."""
    c.log.append(dict(mode="floor", end=end, prefix=prefix))
    c.meta["hud"] = "floor"

    def at(i):
        v = max(1, int(round(float(end) ** c.zoom_frac(i))))
        if i >= c.n_raw - 1:
            v = int(float(end))
        return f"▼ {prefix}{v:,}"

    def g(src):
        for i, f in enumerate(src):
            box = draw_hud_value(f, label, at(i), pos=pos, size=76, min_w=660)
            if i == 0:
                c.boxes.append(dict(what="floor", box=box))
            yield f
    return c.then(g)


def m_battery(c, pos="bl", start=100, end=1):
    c.log.append(dict(mode="battery", start=start, end=end, tied_to="zoom depth"))
    c.meta["hud"] = "battery"

    def g(src):
        for i, f in enumerate(src):
            p = start + (end - start) * c.zoom_frac(i)
            if i >= c.n_raw - 1:
                p = end
            box = draw_battery(f, p, pos=pos, size=1.25)
            if i == 0:
                c.boxes.append(dict(what="battery", box=box))
            yield f
    return c.then(g)


def fmt_big(x):
    if x < 1e6:
        return f"{x:,.0f}"
    return f"{x:,.0f}"


def m_stopwatch(c, to=None, zoom="yes", pos="bl"):
    to = float(to if to is not None else c.n / FPS)
    final = float(c.meta.get("zoom_factor") or c.zoom_factor(c.n_raw - 1))
    c.log.append(dict(mode="stopwatch", to=to, zoom=zoom, final_zoom=final))
    c.meta["hud"] = "stopwatch"
    c.cue("land", (c.n - int(0.5 * FPS)) / FPS, "counter lands on the final number and turns gold")

    def g(src):
        for i, f in enumerate(src):
            t = to * i / max(1, c.n - 1)
            b1 = draw_hud_value(f, "time", f"{t:05.2f} s", pos=pos, slot=1 if zoom == "yes" else 0, size=80, min_w=430)
            if zoom == "yes":
                z = final if i >= c.n_raw - 1 else c.zoom_factor(i)
                landed = i >= c.n - int(0.5 * FPS)
                b2 = draw_hud_value(f, "zoom", f"x{fmt_big(z)}", pos=pos, slot=0, size=80, min_w=760,
                                    color=(255, 230, 120) if landed else WHITE)
            if i == 0:
                c.boxes.append(dict(what="stopwatch", box=b1))
                if zoom == "yes":
                    c.boxes.append(dict(what="zoom counter", box=b2))
            yield f
    return c.then(g)


def m_hud(c, label="depth", start=0.0, end=100.0, unit="", fmt="{:,.0f}", values=None, bar="no", icon=None, pos="bl",
          slot=0, tie="time", color=None):
    """Generic HUD readout. values: per-frame list, or start..end over the clip (tie=time) or over zoom depth (tie=zoom).
    bar=yes draws a bar of value/max(start,end) instead of a number box. icon=battery draws the battery icon."""
    col = tuple(color) if color else WHITE
    c.log.append(dict(mode="hud", label=label, start=start, end=end, unit=unit, bar=bar, icon=icon, pos=pos, slot=slot))
    c.meta.setdefault("hud", label)

    def val(i):
        if values is not None:
            return float(values[min(i, len(values) - 1)])
        x = c.zoom_frac(i) if tie == "zoom" else i / max(1, c.n - 1)
        return start + (end - start) * x

    top = max(abs(float(start)), abs(float(end))) or 1.0

    def g(src):
        for i, f in enumerate(src):
            v = val(i)
            if icon == "battery":
                box = draw_battery(f, v, pos=pos, slot=slot, label=label)
            elif bar == "yes":
                frac = v / top
                box = draw_hud_bar(f, label, frac, f"{fmt.format(v)}{unit}", pos=pos, slot=slot,
                                   color=RED if frac < 0.2 else col)
            else:
                box = draw_hud_value(f, label, f"{fmt.format(v)}{(' ' + unit) if unit else ''}", pos=pos, slot=slot, color=col)
            if i == 0:
                c.boxes.append(dict(what=f"hud {label}", box=box))
            yield f
    return c.then(g)


def draw_x(img, box, p):
    """Red X over box, p 0..1 scales it in with a small overshoot."""
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    s = min(x1 - x0, y1 - y0) * 0.34 * (1.15 * ease(p * 1.4) - 0.15 * ease(p * 1.4 - 0.4) if p < 1 else 1.0)
    L = _layer(); d = ImageDraw.Draw(L)
    for sgn in (1, -1):
        d.line([(cx - s, cy - sgn * s), (cx + s, cy + sgn * s)], fill=RED + (255,), width=46)
    composite(img, L, (cx - s - 30, cy - s - 30, cx + s + 30, cy + s + 30), halo=0.7, blur=8)


def m_split(c, b, layout="stack", fake="b", x_at=None, label_a=None, label_b=None):
    """Two raws side by side (side) or stacked (stack), cropped from the centre. A red X lands on the fake."""
    bpath, bid, bm = resolve(b)
    c.raw_ids.append(bid)
    xa = int(round((x_at if x_at is not None else c.n / FPS - 1.2) * FPS))
    c.cue("x", xa / FPS, f"red X lands on {fake}")
    c.log.append(dict(mode="split", b=bid, layout=layout, fake=fake, x_at_s=round(xa / FPS, 2)))
    c.meta["view_mode"] = "split"
    if layout == "stack":
        boxes = [(0, 0, W, H // 2), (0, H // 2, W, H)]
    else:
        boxes = [(0, 0, W // 2, H), (W // 2, 0, W, H)]
    fb = boxes[1] if fake == "b" else boxes[0]

    def g(src):
        for i, (fa, fbb) in enumerate(zip(src, frames(bpath))):
            im = Image.new("RGB", (W, H))
            if layout == "stack":
                im.paste(fa.crop((0, H // 4, W, 3 * H // 4)), (0, 0))
                im.paste(fbb.crop((0, H // 4, W, 3 * H // 4)), (0, H // 2))
                ImageDraw.Draw(im).rectangle([0, H // 2 - 4, W, H // 2 + 3], fill=WHITE)
            else:
                im.paste(fa.crop((W // 4, 0, 3 * W // 4, H)), (0, 0))
                im.paste(fbb.crop((W // 4, 0, 3 * W // 4, H)), (W // 2, 0))
                ImageDraw.Draw(im).rectangle([W // 2 - 4, 0, W // 2 + 3, H], fill=WHITE)
            for lab, bx in ((label_a, boxes[0]), (label_b, boxes[1])):
                if lab:
                    L = _layer(); d = ImageDraw.Draw(L); f = font("mono", 40, 560)
                    d.text((bx[0] + 70, bx[3] - 120 if bx[3] < H else SAFE[3] - 80), lab, font=f, fill=WHITE + (255,))
                    composite(im, L)
            if i >= xa:
                draw_x(im, fb, (i - xa) / 6)
            yield im
    return c.then(g)


def tag_shape(d, x, y, w, h, fill, outline):
    """Luggage-style tag pointing left, with a punched hole."""
    k = h * 0.45
    poly = [(x, y + h / 2), (x + k, y), (x + w, y), (x + w, y + h), (x + k, y + h)]
    d.polygon(poly, fill=fill)
    d.line(poly + [poly[0]], fill=outline, width=LINE + 1, joint="curve")
    r = h * 0.09
    hx, hy = x + k * 0.55, y + h / 2
    d.ellipse((hx - r, hy - r, hx + r, hy + r), fill=(0, 0, 0, 0), outline=outline, width=LINE)
    return hx, hy


def m_freeze_tag(c, hold=3.0, cx=None, cy=None, label="name:"):
    """Freeze on the last frame (a quick shutter flash), then a blank name tag slides in on a string to (cx, cy)."""
    k = int(round(hold * FPS)); n0 = c.n
    cx = W * 0.5 if cx is None else cx; cy = H * 0.5 if cy is None else cy
    c.extend(k)
    c.cue("shutter", n0 / FPS, "freeze frame")
    c.log.append(dict(mode="freeze_tag", hold=hold, at_s=round(n0 / FPS, 2), target=[cx, cy]))
    tw, th = 620, 200
    tx, ty = SAFE[0] + 120, int(H * 0.62)
    c.boxes.append(dict(what="name tag", box=_check((tx, ty, tx + tw, ty + th), "name tag")))

    def g(src):
        last = None
        for f in src:
            last = f
            yield f
        for j in range(k):
            im = last.copy()
            if j < 4:
                im = Image.blend(im, Image.new("RGB", (W, H), WHITE), 0.55 * (1 - j / 4))
            p = ease(j / 9)
            L = _layer(); d = ImageDraw.Draw(L)
            ox = tx - (1 - p) * (tw + 200)
            hx, hy = ox + th * 0.45 * 0.55, ty + th / 2
            # string from the hole to the structure, with a small ring on the structure
            d.line([(hx, hy), (cx, cy)], fill=WHITE + (235,), width=LINE)
            d.ellipse((cx - 22, cy - 22, cx + 22, cy + 22), outline=WHITE + (255,), width=LINE + 1)
            tag_shape(d, ox, ty, tw, th, (250, 248, 240, 255), (30, 30, 34, 255))
            fl = font("mono", 44, 560)
            d.text((ox + th * 0.55, ty + 34), label, font=fl, fill=INK + (255,))
            ux0, ux1, uy = ox + th * 0.55, ox + tw - 40, ty + th - 50
            d.line([(ux0, uy), (ux1, uy)], fill=INK + (255,), width=LINE)
            if (j // 12) % 2 == 0 and p >= 1:
                d.rectangle((ux0 + 6, uy - 62, ux0 + 12, uy - 8), fill=INK + (255,))   # blinking cursor
            composite(im, L, (min(ox, cx) - 30, min(ty, cy) - 30, max(ox + tw, cx) + 30, max(ty + th, cy) + 30), halo=0.5)
            yield im
    return c.then(g)


def m_end_card(c, text="tomorrow: 10^24", dur=1.5, dim_to=0.4, size=None):
    k = int(round(dur * FPS)); n0 = c.n
    c.extend(k)
    c.cue("end_card", n0 / FPS, text)
    c.log.append(dict(mode="end_card", text=text, dur=dur, at_s=round(n0 / FPS, 2)))
    x0, _, x1, _ = SAFE
    s = size or 96
    while s > 48 and text_width_sup(text, font("sans", s, 800), font("sans", int(s * 0.6), 800)) > (x1 - x0) - 60:
        s -= 4
    f, fs = font("sans", s, 800), font("sans", int(s * 0.6), 800)
    tw = text_width_sup(text, f, fs)
    bx = ((x0 + x1) / 2 - tw / 2, H * 0.42, (x0 + x1) / 2 + tw / 2, H * 0.42 + s * 1.2)
    c.boxes.append(dict(what="end card", box=_check(bx, "end card"), text=text))

    def g(src):
        last = None
        for f_ in src:
            last = f_
            yield f_
        for j in range(k):
            p = ease(j / 8)
            im = dim(last, 1 - (1 - dim_to) * p)
            L = _layer(); d = ImageDraw.Draw(L)
            superscript(d, (bx[0], bx[1] + (1 - p) * 40), text, f, fs, WHITE + (int(255 * p),))
            d.line([(bx[0], bx[3] + 18), (bx[0] + tw * p, bx[3] + 18)], fill=WHITE + (255,), width=LINE)
            composite(im, L, (bx[0], bx[1], bx[2], bx[3] + 60), halo=0.4)
            yield im
    return c.then(g)


def m_tail(c, hold=2.0, push_by=0.03):
    """Hold the last frame for `hold` s with a slow push-in, so a payoff has room without changing the zoom."""
    k = int(round(hold * FPS))
    c.extend(k)
    c.log.append(dict(mode="tail", hold=hold, push=push_by))

    def g(src):
        last = None
        for f in src:
            last = f
            yield f
        for j in range(k):
            yield push(last, 1 + push_by * ease((j + 1) / k))
    return c.then(g)


def doors_frame(img, closed):
    """Two brushed-metal doors meeting in the middle; closed 0 (open) .. 1 (shut)."""
    if closed <= 0:
        return img
    im = img.copy()
    half = int(W / 2 * closed)
    grad = np.linspace(58, 92, W // 2)[None, :, None] * np.ones((H, 1, 1))
    noise = np.random.default_rng(5).normal(0, 3, (H, 1, 1))
    panel = np.clip(grad + noise + np.array([0, 2, 8]), 0, 255).astype(np.uint8)
    left = Image.fromarray(panel[:, W // 2 - half:])
    right = Image.fromarray(panel[:, ::-1][:, :half])
    if half > 0:
        im.paste(left, (0, 0)); im.paste(right, (W - half, 0))
        d = ImageDraw.Draw(im)
        d.line([(half - 2, 0), (half - 2, H)], fill=(220, 224, 232), width=LINE)
        d.line([(W - half + 1, 0), (W - half + 1, H)], fill=(220, 224, 232), width=LINE)
    return im


def m_doors(c, hold=2.0):
    """Doors close fast (0.33 s), stay shut a beat, ding, slide open on the held last frame."""
    k = int(round(hold * FPS)); n0 = c.n
    kc, ks = 10, 7
    c.extend(k)
    c.cue("ding", (n0 + kc) / FPS, "doors shut, then open on the mini set")
    c.preview_mid = n0 + kc + ks + 8          # doors half open
    c.log.append(dict(mode="doors", hold=hold, at_s=round(n0 / FPS, 2)))

    def g(src):
        last = None
        for f in src:
            last = f
            yield f
        ko = max(1, k - kc - ks - 6)
        for j in range(k):
            if j < kc:
                cl = ease((j + 1) / kc)
            elif j < kc + ks:
                cl = 1.0
            else:
                cl = 1 - ease((j - kc - ks + 1) / ko)
            yield doors_frame(push(last, 1 + 0.02 * ease(j / k)), cl)
    return c.then(g)


def m_lowpower(c, hold=2.0, text="low power mode", dim_to=0.5):
    k = int(round(hold * FPS)); n0 = c.n
    on = 6
    c.extend(k)
    c.cue("lowpower", (n0 + on) / FPS, "toast appears, frame dims")
    c.log.append(dict(mode="lowpower", hold=hold, dim_to=dim_to, at_s=round(n0 / FPS, 2)))
    f = font("mono", 54, 560)
    tw = ImageDraw.Draw(Image.new("L", (8, 8))).textlength(text, font=f)
    bx = ((SAFE[0] + SAFE[2]) / 2 - tw / 2 - 40, H * 0.44, (SAFE[0] + SAFE[2]) / 2 + tw / 2 + 40, H * 0.44 + 120)
    c.boxes.append(dict(what="lowpower toast", box=_check(bx, "toast"), text=text))

    def g(src):
        last = None
        for f_ in src:
            last = f_
            yield f_
        for j in range(k):
            p = ease((j - on) / 12) if j >= on else 0
            im = dim(push(last, 1 + 0.015 * ease(j / k)), 1 - (1 - dim_to) * p)
            if j >= on:
                L = _layer(); d = ImageDraw.Draw(L)
                a = int(255 * min(1, (j - on) / 5))
                d.rounded_rectangle(bx, radius=18, fill=(10, 10, 14, int(a * 0.8)))
                brackets(d, bx, fill=WHITE + (a,))
                d.text((bx[0] + 40, bx[1] + 28), text, font=f, fill=WHITE + (a,))
                composite(im, L, bx, halo=0.3)
            yield im
    return c.then(g)


def m_lift(c, seconds=1.0, fade=0.6, tint=(34, 38, 78), at="start"):
    """Frame-one rule fix: lift near-black pixels on the first `seconds`, fading out over `fade`.
    at="end": the same lift on the last `seconds` of the clip as it stands (fading in over `fade` before
    them), so a loop that ends on the set's black interior wraps onto a lifted frame one with the same look.
    Apply it before a tail mode, so the held frame is the lifted one. Logged as a change against the twin."""
    tint = tuple(int(v) for v in (tint.split(",") if isinstance(tint, str) else tint))
    a, b = int(round(seconds * FPS)), int(round((seconds + fade) * FPS))
    n = c.n
    fr = [0, b] if at == "start" else [n - b, n]
    c.log.append(dict(mode="lift", seconds=seconds, fade=fade, tint=list(tint), at=at, frames=fr,
                      change="near-black pixels (lum < 0.10) lifted toward tint on these frames only"))

    def g(src):
        for i, f in enumerate(src):
            k = i if at == "start" else n - 1 - i
            if k < 0:                      # frames a later tail adds are held copies of the lifted last frame
                yield f
                continue
            amt = 1.0 if k < a else (1 - ease((k - a) / max(1, b - a)) if k < b else 0.0)
            yield lift_blacks(f, amt, tint) if amt > 0 else f
    return c.then(g)


def m_warm(c, start=None, ramp=1.2):
    s = int(round((start if start is not None else c.n / FPS - 1.5) * FPS)); r = max(1, int(round(ramp * FPS)))
    c.log.append(dict(mode="warm", start_s=round(s / FPS, 2), ramp=ramp,
                      note="simple sunrise gradient map in post.py; the looks worker's sunrise grade can replace it"))

    def g(src):
        for i, f in enumerate(src):
            yield sunrise_map(f, ease((i - s) / r)) if i >= s else f
    return c.then(g)


def m_repeat(c, count=2):
    count = int(count)
    n0 = c.n
    if c.zl is not None:
        c.zl = c.zl * count
    c.n = n0 * count; c.n_raw = c.n
    if c.audio is not None:
        c.audio = np.tile(c.audio, count)
    c.log.append(dict(mode="repeat", count=count))
    prev = c._gen

    def gen():
        for _ in range(count):
            for f in prev():
                yield f
    c._gen = gen
    return c


def m_retime(c, to=15.0):
    """Resample frame indices so the clip is exactly `to` s. Logs the speed change (it is a change vs the twin)."""
    n0, n1 = c.n, int(round(float(to) * FPS))
    idx = [min(n0 - 1, int(round(j * n0 / n1))) for j in range(n1)]
    speed = n0 / n1
    if c.zl is not None:
        c.zl = [c.zl[i] for i in idx]
    if c.audio is not None and len(c.audio):
        src_t = np.arange(int(n1 / FPS * SR)) * speed
        c.audio = np.interp(src_t, np.arange(len(c.audio)), c.audio).astype(np.float32)
    c.n = n1; c.n_raw = n1
    c.log.append(dict(mode="retime", frames_in=n0, frames_out=n1, speed=round(speed, 4),
                      change=f"played {100 * (speed - 1):+.2f}% speed (picture and sound) to land on {to} s"))
    prev = c._gen

    def gen():
        it = prev(); cur, ci = None, -1
        for j in idx:
            while ci < j:
                cur = next(it); ci += 1
            yield cur.copy()
    c._gen = gen
    return c


def m_audio(c, style="riser"):
    """Replace the music bed with the renderer's own synth in `style`, made exactly as render/zoom.py makes it for
    the raw (same duration, pitch and rate), so the spin matches a twin re-rendered with that audio_style.
    Apply before repeat / retime. (arp is banned as of 2026-11-28: use riser.)"""
    m = c.meta
    dur = float(m.get("duration_s") or c.n / FPS)
    D = float(m.get("depth_doublings_actual") or 0) or 1.0
    tmp = f"{OUT}/_audio_{os.getpid()}.wav"
    zoom.make_audio(tmp, dur, float(m.get("pitch_semitones", 0.0)), D / dur / 3.5, style, m.get("bpm", 120))
    with wave.open(tmp) as w:
        c.audio = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32767
    os.replace(tmp, f"{OUT}/_audio_last.wav")                     # overwritten each time, gitignored
    c.meta["audio_style"] = style
    c.log.append(dict(mode="audio", style=style, change=f"music bed is zoom.make_audio style {style} (twin re-rendered with the same)"))
    return c


MODES = dict(audio=m_audio, caption=m_caption, clock=m_clock, bar=m_bar, floor=m_floor, battery=m_battery, stopwatch=m_stopwatch,
             hud=m_hud, split=m_split, freeze_tag=m_freeze_tag, end_card=m_end_card, tail=m_tail, doors=m_doors,
             lowpower=m_lowpower, lift=m_lift, warm=m_warm, repeat=m_repeat, retime=m_retime)


# ---------------------------------------------------------------- round 2 modes: everyday-life overlays (2026-11-29)
# chat, compose, checklist, receipt, notify, readout, statuslist. All our own generic designs: no messenger,
# bank, phone-OS or store look-alikes (peach and white bubbles, frosted dark cards, line-art icons).
# Every mode logs cues (msg, notify, check, print, payoff...) that tools/round2.py turns into soft glass taps.
CARD_DARK = (16, 17, 22, 216)
CARD_LIGHT = (250, 249, 246, 242)
PAPER = (252, 250, 243, 255)
ME_BUBBLE = (255, 212, 186)          # warm peach: ours, not a messenger's blue or green
THEM_BUBBLE = (247, 247, 249)
GREY = (128, 128, 136)
DOT = {"red": (236, 72, 72), "amber": (245, 176, 60), "green": (70, 196, 120), "grey": (150, 150, 158), "blue": (110, 160, 255)}


def _norm_t(c, t):
    """Times may be negative: seconds before the end of the clip."""
    t = float(t)
    return c.n / FPS + t if t < 0 else t


def _age(t, t0, k):
    """0..1 entrance progress over k frames; items placed at t <= 0 are fully in from frame one."""
    return 1.0 if t0 <= 0 else ease((t - t0) * FPS / k)


def _kf(keys, t, curve="linear"):
    keys = sorted((float(a), float(b)) for a, b in keys)
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t < t1:
            if curve == "step":
                return v0
            x = (t - t0) / max(1e-6, t1 - t0)
            x = ease(x) if curve == "ease" else x
            return v0 + (v1 - v0) * x
    return keys[-1][1]


def fmt_value(v, kind="int", unit=""):
    if kind == "money":
        s = ("-" if v < 0 else "") + f"${abs(v):,.2f}"
    elif kind == "hms":
        v = int(v); s = f"{v // 3600}:{v // 60 % 60:02d}:{v % 60:02d}"
    elif kind == "hm":
        v = int(v); s = f"{v // 3600}h {v // 60 % 60:02d}m"
    elif kind == "pct":
        s = f"{v:.0f}%"
    else:
        s = f"{int(round(v)):,}"
    return s + (f" {unit}" if unit else "")


def wrap(text, f, maxw):
    d = ImageDraw.Draw(Image.new("L", (8, 8)))
    out, cur = [], ""
    for w_ in str(text).split():
        nxt = (cur + " " + w_).strip()
        if cur and d.textlength(nxt, font=f) > maxw:
            out.append(cur); cur = w_
        else:
            cur = nxt
    if cur:
        out.append(cur)
    return out or [""]


def _alpha(img, a):
    """RGBA image with its alpha multiplied by a (0..1)."""
    if a >= 0.999:
        return img
    im = img.copy()
    im.putalpha(im.getchannel("A").point(lambda v: int(v * max(0.0, a))))
    return im


def _box_union(bs):
    bs = [b for b in bs if b]
    if not bs:
        return None
    return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))


# ---- chat
def _bubble(text, side, name, size, maxw, show_name):
    f = font("sans", size, 560)
    fn = font("mono", 32, 640)
    padx, pady = 30, 18
    lines = wrap(text, f, maxw - 2 * padx)
    d0 = ImageDraw.Draw(Image.new("L", (8, 8)))
    tw = max(d0.textlength(l, font=f) for l in lines)
    lh = int(size * 1.22)
    bw, bh = int(tw + 2 * padx), int(lh * len(lines) + 2 * pady - (lh - size) * 0.6)
    nh = 40 if (show_name and name) else 0
    im = Image.new("RGBA", (max(bw, 10), bh + nh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if nh:
        d.text((10, 0), name, font=fn, fill=(255, 255, 255, 240))
    col = ME_BUBBLE if side == "r" else THEM_BUBBLE
    r = min(36, bh // 2)
    d.rounded_rectangle((0, nh, bw - 1, nh + bh - 1), radius=r, fill=col + (244,))
    k = 16                                            # the tail corner is squarer, on the speaker's side
    if side == "r":
        d.rounded_rectangle((bw - 1 - 2 * k, nh + bh - 1 - 2 * k, bw - 1, nh + bh - 1), radius=6, fill=col + (244,))
    else:
        d.rounded_rectangle((0, nh + bh - 1 - 2 * k, 2 * k, nh + bh - 1), radius=6, fill=col + (244,))
    for j, l in enumerate(lines):
        d.text((padx, nh + pady + j * lh - int(size * 0.08)), l, font=f, fill=INK + (255,))
    return im


def _typing_bubble(phase, side):
    bw, bh = 150, 84
    im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    col = ME_BUBBLE if side == "r" else THEM_BUBBLE
    d.rounded_rectangle((0, 0, bw - 1, bh - 1), radius=40, fill=col + (244,))
    for k in range(3):
        a = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(2 * math.pi * (phase - k * 0.18)))
        cx = 42 + k * 33
        d.ellipse((cx - 10, bh / 2 - 10, cx + 10, bh / 2 + 10), fill=(90, 90, 98, int(255 * a)))
    return im


def m_chat(c, msgs=None, top=0.235, bottom=0.74, typing=None, size=52, maxw=700, names="yes"):
    """A chat thread of our own design. msgs: [[t, side l|r, text, name?], ...] (t < 0 counts from the end).
    New bubbles fade in at the bottom and push the thread up; bubbles above `top` fade out.
    typing: [[t0, t1, side, name?], ...] three-dot bubble shown between t0 and t1 (visual only)."""
    msgs = msgs or [[0, "l", "we should hang out soon!!", "ana"], [1.0, "l", "yes omg", "mel"], [2.0, "r", "this weekend?"],
                    [3.2, "l", "can't, kid thing", "mel"], [4.4, "l", "next month then?", "ana"]]
    M = [dict(t=_norm_t(c, m[0]), side=m[1], text=m[2], name=(m[3] if len(m) > 3 else None)) for m in msgs]
    M.sort(key=lambda m: m["t"])
    prev = None
    for m in M:
        m["img"] = _bubble(m["text"], m["side"], m["name"], size, maxw, names == "yes" and m["side"] == "l" and m["name"] != prev)
        prev = m["name"] if m["side"] == "l" else None
        c.cue("msg", m["t"], m["side"])
    TY = [dict(t0=_norm_t(c, a[0]), t1=_norm_t(c, a[1]), side=a[2]) for a in (typing or [])]
    c.log.append(dict(mode="chat", msgs=[[m["t"], m["side"], m["text"], m["name"]] for m in M], top=top, bottom=bottom,
                      typing=[[a["t0"], a["t1"], a["side"]] for a in TY]))
    y_top, y_bot = H * top, H * bottom
    x0, x1 = SAFE[0] + 10, SAFE[2] - 10
    gap = 16
    boxes = []

    def g(src):
        for i, f in enumerate(src):
            t = i / FPS
            items = [(m["t"], m["img"], m["side"]) for m in M if m["t"] <= t + 1e-6]
            for a in TY:
                if a["t0"] <= t < a["t1"]:
                    items.append((a["t0"], _typing_bubble(t * 1.6, a["side"]), a["side"]))
            items.sort(key=lambda x: x[0])
            L = _layer()
            y = y_bot
            drawn = []
            for (t0, im, side) in reversed(items):
                grow = _age(t, t0, 6)
                h = im.height
                yb = y
                y = y - (h + gap) * grow
                if yb < y_top:
                    break
                a = _age(t, t0, 5)
                yt = yb - h
                if yt < y_top:
                    a *= max(0.0, (yb - y_top) / h)
                x = x1 - im.width if side == "r" else x0
                if a > 0.01:
                    L.alpha_composite(_alpha(im, a), (int(x), int(yt + (1 - grow) * 24)))
                    drawn.append((x, yt, x + im.width, yb))
            bx = _box_union(drawn)
            if bx:
                composite(f, L, bx, halo=0.35, blur=8)
                if i == 0:
                    boxes.append(_check(bx, "chat"))
            yield f
    c.boxes.append(dict(what="chat panel", box=_check((x0, int(y_top), x1, int(y_bot)), "chat panel")))
    return c.then(g)


# ---- compose
def m_compose(c, steps=None, start=0.3, cps=15, dps=45, y=0.665, label="draft", placeholder="message", size=48):
    """A message field of our own design where drafts get typed and deleted. steps: ["type", text], ["wait", s],
    ["del"] (all) or ["del", n chars], ["at", t] (wait until t s). label="draft" shows "draft N" above the field."""
    steps = steps or [["type", "sure!"], ["wait", 0.5], ["del"], ["type", "sure, is everything ok?"], ["wait", 0.6], ["del"],
                      ["type", "did i do something"], ["wait", 0.5], ["del"]]
    n = c.n
    text = [""] * n
    draft = [0] * n
    cur, k, dn, tcur = "", 0, 0, float(start)
    events = []
    for st in steps:
        op = st[0]
        if op == "type":
            dn += 1
            events.append((tcur, "type"))
            for ch in st[1]:
                cur += ch; tcur += 1.0 / cps
                events.append((tcur, cur, dn))
        elif op == "wait":
            tcur += float(st[1])
        elif op == "at":
            tcur = max(tcur, _norm_t(c, st[1]))
        elif op == "del":
            m_ = len(cur) if len(st) < 2 else int(st[1])
            events.append((tcur, "del"))
            for _ in range(m_):
                cur = cur[:-1]; tcur += 1.0 / dps
                events.append((tcur, cur, dn))
    state = ("", 0)
    ei = 0
    tl = [e for e in events if len(e) == 3]
    for i in range(n):
        t = i / FPS
        while ei < len(tl) and tl[ei][0] <= t:
            state = (tl[ei][1], tl[ei][2]); ei += 1
        text[i], draft[i] = state
    for e in events:
        if len(e) == 2 and e[1] == "del":
            c.cue("delete", e[0])
    c.log.append(dict(mode="compose", steps=steps, start=start, cps=cps, dps=dps, y=y, end_s=round(tcur, 2)))
    x0, x1 = SAFE[0] + 10, SAFE[2] - 10
    bh = 118
    by = int(H * y)
    f = font("sans", size, 520)
    fl = font("mono", 34, 600)
    box = (x0, by - (48 if label else 0), x1, by + bh)
    c.boxes.append(dict(what="compose", box=_check(box, "compose")))

    def g(src):
        for i, fr in enumerate(src):
            L = _layer(); d = ImageDraw.Draw(L)
            d.rounded_rectangle((x0, by, x1, by + bh), radius=bh // 2, fill=CARD_LIGHT)
            bx = x1 - 22 - 76                                 # send button: a circle with an up arrow, ours
            d.ellipse((bx, by + 21, bx + 76, by + 97), fill=(40, 40, 46, 255) if text[i] else (200, 200, 206, 255))
            cxm = bx + 38
            d.line([(cxm, by + 80), (cxm, by + 40)], fill=(255, 255, 255, 255), width=6)
            d.line([(cxm - 15, by + 55), (cxm, by + 40), (cxm + 15, by + 55)], fill=(255, 255, 255, 255), width=6)
            avail = bx - 24 - (x0 + 40)
            s = text[i]
            shown = s
            while shown and d.textlength(shown, font=f) > avail:
                shown = shown[1:]
            if shown != s:
                shown = "…" + shown[1:]
            ty = by + bh / 2 - size * 0.62
            if s:
                d.text((x0 + 40, ty), shown, font=f, fill=INK + (255,))
                cx = x0 + 40 + d.textlength(shown, font=f) + 4
            else:
                d.text((x0 + 40, ty), placeholder, font=f, fill=GREY + (255,))
                cx = x0 + 38
            if (i // 16) % 2 == 0:
                d.rectangle((cx, by + 30, cx + 4, by + bh - 30), fill=(40, 40, 46, 255))
            if label and draft[i]:
                d.text((x0 + 24, by - 46), f"{label} {draft[i]}", font=fl, fill=(255, 255, 255, 240))
            composite(fr, L, box, halo=0.4, blur=8)
            yield fr
    return c.then(g)


# ---- checklist
def m_checklist(c, title="to do", items=None, events=None, top=0.235, rows=7, size=40, counter="left"):
    """A to-do card. items: starting rows (text or [text, indent]). events: [t, "check", row], [t, "add", text, indent?],
    [t, "left", N] (header count; otherwise the unchecked rows are counted), [t, "title", text]."""
    items = items or ["laundry", "reply to the school email", "call mom back"]
    events = events or [[1.0, "check", 0], [1.4, "add", "fold the laundry", 1], [1.7, "add", "put it away", 1]]
    R0 = [dict(text=(it if isinstance(it, str) else it[0]), ind=(0 if isinstance(it, str) else int(it[1])), add=-1.0, chk=None)
          for it in items]
    EV = sorted([[_norm_t(c, e[0])] + list(e[1:]) for e in events], key=lambda e: e[0])
    rows_all = [dict(r) for r in R0]
    lefts, titles = [], []
    for e in EV:
        if e[1] == "add":
            rows_all.append(dict(text=e[2], ind=int(e[3]) if len(e) > 3 else 0, add=e[0], chk=None))
            c.cue("add", e[0])
        elif e[1] == "check":
            rows_all[int(e[2])]["chk"] = e[0]
            c.cue("check", e[0])
        elif e[1] == "left":
            lefts.append((e[0], float(e[2])))
        elif e[1] == "title":
            titles.append((e[0], e[2]))
    c.log.append(dict(mode="checklist", title=title, items=items, events=events, top=top))
    x0, x1 = SAFE[0] + 10, SAFE[2] - 10
    rh = int(size * 1.9)
    hh = 96
    cw, chh = x1 - x0, hh + rows * rh + 28
    cy = int(H * top)
    f, fs = font("sans", size, 560), font("sans", size, 560)
    fh, fc = font("sans", 46, 760), font("mono", 38, 700)
    c.boxes.append(dict(what="checklist", box=_check((x0, cy, x1, cy + chh), "checklist")))

    def g(src):
        for i, fr in enumerate(src):
            t = i / FPS
            vis = [r for r in rows_all if r["add"] <= t + 1e-6]
            hs = [rh * (_age(t, r["add"], 6) if r["add"] >= 0 else 1.0) for r in vis]
            total = sum(hs)
            bh_ = min(rows * rh, max(3 * rh, total))           # the card grows with the list, up to `rows` rows
            chh_ = int(hh + 14 + bh_ + 18)
            card = Image.new("RGBA", (cw, chh_), (0, 0, 0, 0))
            d = ImageDraw.Draw(card)
            d.rounded_rectangle((0, 0, cw - 1, chh_ - 1), radius=34, fill=CARD_LIGHT)
            tt = title
            for (t0, s) in titles:
                if t >= t0:
                    tt = s
            d.text((36, 26), tt, font=fh, fill=INK + (255,))
            left = int(_kf(lefts, t, "step")) if lefts and t >= lefts[0][0] else sum(1 for r in vis if not (r["chk"] is not None and r["chk"] <= t))
            ctext = f"{left:,} {counter}"
            cwid = d.textlength(ctext, font=fc)
            d.text((cw - 36 - cwid, 32), ctext, font=fc, fill=(206, 50, 50, 255))
            d.line([(36, hh), (cw - 36, hh)], fill=(214, 212, 206, 255), width=3)
            # the list scrolls to keep the newest row in view
            off = max(0.0, total - rows * rh)
            body = Image.new("RGBA", (cw, int(bh_)), (0, 0, 0, 0))
            bd = ImageDraw.Draw(body)
            y = -off
            for r, h_ in zip(vis, hs):
                if y + h_ > 0 and y < rows * rh:
                    a = ease((t - r["add"]) * FPS / 6) if r["add"] >= 0 else 1.0
                    if y < 0:
                        a *= max(0.0, (y + rh) / rh)
                    A = int(255 * a)
                    xi = 36 + 60 * r["ind"]
                    yy = y + (rh - 46) / 2
                    done = r["chk"] is not None and r["chk"] <= t
                    bd.rounded_rectangle((xi, yy, xi + 46, yy + 46), radius=10, outline=INK + (A,), width=4,
                                         fill=(INK + (A,)) if done else None)
                    if done:
                        p = ease((t - r["chk"]) * FPS / 5)
                        pts = [(xi + 11, yy + 24), (xi + 20, yy + 34), (xi + 36, yy + 13)]
                        bd.line(pts[:2] if p < 0.5 else pts, fill=(255, 255, 255, A), width=6)
                    col = (150, 150, 156) if done else INK
                    bd.text((xi + 70, yy - 2), r["text"], font=f, fill=col + (A,))
                    if done:
                        p = ease((t - r["chk"]) * FPS / 7)
                        wl = bd.textlength(r["text"], font=f)
                        bd.line([(xi + 68, yy + 25), (xi + 68 + (wl + 6) * p, yy + 25)], fill=(150, 150, 156, A), width=4)
                y += h_
            card.alpha_composite(body, (0, hh + 14))
            L = _layer(); L.alpha_composite(card, (x0, cy))
            composite(fr, L, (x0, cy, x1, cy + chh_), halo=0.35, blur=10)
            yield fr
    return c.then(g)


# ---- receipt
def m_receipt(c, lines=None, top=0.235, width=620, rows=9, footer=None, header="thank you for shopping", total_label="TOTAL",
              size=38):
    """A paper receipt (ours) feeding out of a slot. lines: [[t, item, price], ...]. The running total sits at the
    bottom of the paper. footer: [t, text] stamped under the total (the payoff)."""
    lines = lines or [[0, "milk", 2.49], [0.8, "bread", 3.29], [1.6, "a candle", 14.99], [2.4, "another candle", 14.99]]
    Ls = sorted([[_norm_t(c, l[0]), l[1], float(l[2])] for l in lines], key=lambda l: l[0])
    for l in Ls:
        c.cue("print", l[0])
    ft = [_norm_t(c, footer[0]), footer[1]] if footer else None
    if ft:
        c.cue("payoff", ft[0], ft[1])
    c.log.append(dict(mode="receipt", lines=Ls, footer=ft, top=top))
    f = font("mono", size, 560)
    fb = font("mono", int(size * 1.2), 760)
    lh = int(size * 1.45)
    cx = (SAFE[0] + SAFE[2]) / 2
    px0, px1 = int(cx - width / 2), int(cx + width / 2)
    sy = int(H * top)                       # the slot
    head_h = lh * 2
    tot_h = lh * 2 + 20
    foot_h = lh * 2 + 30 if ft else 0
    maxbody = rows * lh
    c.boxes.append(dict(what="receipt", box=_check((px0 - 30, sy, px1 + 30, sy + 30 + head_h + maxbody + tot_h + foot_h + 30), "receipt")))

    def money(v):
        return f"${v:,.2f}"

    def g(src):
        for i, fr in enumerate(src):
            t = i / FPS
            vis = [l for l in Ls if l[0] <= t + 1e-6]
            grow = [_age(t, l[0], 5) for l in vis]
            body = sum(grow) * lh
            shown_total = sum(l[2] * gg for l, gg in zip(vis, grow))
            fp = ease((t - ft[0]) * FPS / 6) if ft and t >= ft[0] else 0.0
            ph = head_h + min(body, maxbody) + tot_h + foot_h * fp
            P = Image.new("RGBA", (width, int(ph) + 30), (0, 0, 0, 0))
            d = ImageDraw.Draw(P)
            d.rectangle((0, 0, width, ph), fill=PAPER)
            zz = 20                                           # torn zigzag bottom
            pts = [(0, ph)] + [(x, ph + (14 if (x // zz) % 2 else 0)) for x in range(0, width + zz, zz)] + [(width, ph)]
            d.polygon(pts, fill=PAPER)
            off = max(0.0, body - maxbody)
            y = head_h - off
            hw = d.textlength(header, font=f)
            if y - head_h + lh * 0.4 > -lh:
                d.text(((width - hw) / 2, y - head_h + lh * 0.4), header, font=f, fill=(90, 90, 96, 255))
            for l, gg in zip(vis, grow):
                if y + lh > head_h * 0.2:
                    A = int(255 * gg * (1 if y >= 0 else max(0, (y + lh) / lh)))
                    d.text((34, y), l[1], font=f, fill=INK + (A,))
                    pr = money(l[2]); d.text((width - 34 - d.textlength(pr, font=f), y), pr, font=f, fill=INK + (A,))
                y += lh * gg
            ty = head_h + min(body, maxbody) + 12
            for xx in range(34, width - 34, 22):
                d.line([(xx, ty), (xx + 11, ty)], fill=(150, 150, 150, 255), width=3)
            d.text((34, ty + 18), total_label, font=fb, fill=INK + (255,))
            tv = money(shown_total)
            d.text((width - 34 - d.textlength(tv, font=fb), ty + 18), tv, font=fb, fill=INK + (255,))
            if fp > 0:
                fy = ty + tot_h
                fw = d.textlength(ft[1], font=fb)
                bx = ((width - fw) / 2 - 22, fy - 6, (width + fw) / 2 + 22, fy + lh + 14)
                d.rounded_rectangle(bx, radius=10, outline=(206, 50, 50, int(255 * fp)), width=5)
                d.text(((width - fw) / 2, fy), ft[1], font=fb, fill=(206, 50, 50, int(255 * fp)))
            L = _layer()
            L.alpha_composite(P, (px0, sy + 18))
            dd = ImageDraw.Draw(L)
            dd.rounded_rectangle((px0 - 30, sy, px1 + 30, sy + 30), radius=15, fill=(30, 30, 36, 255))
            dd.rectangle((px0 - 4, sy + 12, px1 + 4, sy + 20), fill=(8, 8, 10, 255))
            composite(fr, L, (px0 - 30, sy, px1 + 30, sy + 18 + int(ph) + 16), halo=0.45, blur=10)
            yield fr
    return c.then(g)


# ---- notify
def _icon(d, x, y, s, kind):
    """Line-art icons of our own, drawn in a white rounded square."""
    d.rounded_rectangle((x, y, x + s, y + s), radius=int(s * 0.26), fill=(255, 255, 255, 240))
    k = INK + (255,)
    w = 5
    m = s * 0.24
    a0, b0, a1, b1 = x + m, y + m, x + s - m, y + s - m
    cx, cy = x + s / 2, y + s / 2
    if kind == "clock":
        d.ellipse((a0, b0, a1, b1), outline=k, width=w)
        d.line([(cx, cy), (cx, b0 + 9)], fill=k, width=w); d.line([(cx, cy), (a1 - 10, cy)], fill=k, width=w)
    elif kind == "mute":
        d.rounded_rectangle((cx - 9, b0, cx + 9, cy + 6), radius=9, outline=k, width=w)
        d.line([(cx, cy + 6), (cx, b1)], fill=k, width=w); d.line([(a0, b0), (a1, b1)], fill=(206, 50, 50, 255), width=w + 1)
    elif kind == "wallet":
        d.rounded_rectangle((a0, b0 + 6, a1, b1), radius=6, outline=k, width=w)
        d.line([(a0 + 6, b0 + 6), (a1 - 8, b0 - 2)], fill=k, width=w); d.ellipse((a1 - 16, cy, a1 - 6, cy + 10), fill=k)
    elif kind == "basket":
        d.polygon([(a0, cy - 4), (a1, cy - 4), (a1 - 6, b1), (a0 + 6, b1)], outline=k, width=w)
        d.arc((a0 + 6, b0 - 4, a1 - 6, cy + 14), 200, 340, fill=k, width=w)
    elif kind == "cal":
        d.rounded_rectangle((a0, b0 + 4, a1, b1), radius=6, outline=k, width=w)
        d.line([(a0, b0 + 18), (a1, b0 + 18)], fill=k, width=w)
        d.line([(a0 + 10, b0 - 2), (a0 + 10, b0 + 10)], fill=k, width=w); d.line([(a1 - 10, b0 - 2), (a1 - 10, b0 + 10)], fill=k, width=w)
    elif kind == "phone":
        d.rounded_rectangle((cx - 15, b0 - 4, cx + 15, b1 + 4), radius=7, outline=k, width=w)
        d.line([(cx - 5, b1 - 4), (cx + 5, b1 - 4)], fill=k, width=w)
    elif kind == "drop":
        d.ellipse((a0 + 4, cy - 4, a1 - 4, b1), outline=k, width=w)
        d.line([(a0 + 8, cy + 2), (cx, b0), (a1 - 8, cy + 2)], fill=k, width=w)
    else:                                                  # bell
        d.arc((a0 + 2, b0, a1 - 2, b1 + 14), 180, 360, fill=k, width=w)
        d.line([(a0 + 2, cy + 7), (a0 + 2, b1 - 6), (a1 - 2, b1 - 6), (a1 - 2, cy + 7)], fill=k, width=w)
        d.ellipse((cx - 5, b1 - 2, cx + 5, b1 + 8), fill=k)


def _note_card(title, body, icon, cw, when="now"):
    ft, fb, fw = font("sans", 46, 720), font("sans", 42, 500), font("sans", 32, 500)
    pad, isz = 28, 88
    bl = wrap(body, fb, cw - 2 * pad - isz - 22) if body else []
    bl = bl[:2]
    h = pad * 2 + 54 + 50 * len(bl)
    im = Image.new("RGBA", (cw, max(h, isz + 2 * pad)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, cw - 1, im.height - 1), radius=32, fill=CARD_DARK, outline=(255, 255, 255, 70), width=2)
    _icon(d, pad, pad, isz, icon)
    tx = pad + isz + 22
    ww = d.textlength(when, font=fw)
    tt = title
    while tt and d.textlength(tt, font=ft) > cw - tx - pad - ww - 16:
        tt = tt[:-2] + "…"
    d.text((tx, pad - 4), tt, font=ft, fill=(255, 255, 255, 255))
    d.text((cw - pad - ww, pad + 2), when, font=fw, fill=(170, 170, 178, 255))
    for j, l in enumerate(bl):
        d.text((tx, pad + 54 + 50 * j), l, font=fb, fill=(228, 228, 234, 255))
    return im


def m_notify(c, items=None, y=0.235, icon="bell", stack=3):
    """Notification cards (ours: frosted dark, line-art icon) that slide in at the top of the panel and push older
    ones down. items: [[t, title, body, until?, icon?], ...]."""
    items = items or [[1.0, "reminder", "you have 3 things due today"], [3.0, "reminder", "you have 7 things due today"]]
    cw = SAFE[2] - SAFE[0] - 20
    N = []
    for it in items:
        it = list(it) + [None] * (5 - len(it))
        t0 = _norm_t(c, it[0])
        N.append(dict(t=t0, until=_norm_t(c, it[3]) if it[3] is not None else None,
                      img=_note_card(it[1], it[2], it[4] or icon, cw), title=it[1]))
        c.cue("notify", t0, it[1])
    N.sort(key=lambda a: a["t"])
    c.log.append(dict(mode="notify", items=[[a["t"], a["title"]] for a in N], y=y, stack=stack))
    x0 = SAFE[0] + 10
    y0 = H * y
    gap = 18
    maxh = max(a["img"].height for a in N) if N else 0
    c.boxes.append(dict(what="notify", box=_check((x0, int(y0), x0 + cw, int(y0 + stack * (maxh + gap))), "notify")))

    def g(src):
        for i, fr in enumerate(src):
            t = i / FPS
            act = [a for a in N if a["t"] <= t + 1e-6 and (a["until"] is None or t < a["until"] + 0.3)]
            act.sort(key=lambda a: -a["t"])
            L = _layer()
            drawn = []
            for k, a in enumerate(act):
                p = _age(t, a["t"], 8)
                yy = y0 - (1 - p) * 60
                for b in act[:k]:                               # pushed down by every newer card
                    yy += (b["img"].height + gap) * _age(t, b["t"], 8)
                al = p
                if a["until"] is not None and t >= a["until"]:
                    al *= 1 - ease((t - a["until"]) / 0.3)
                if k >= stack:
                    al *= 1 - ease((t - act[k - stack]["t"]) * FPS / 8) if k == stack else 0
                if al > 0.01:
                    L.alpha_composite(_alpha(a["img"], al), (int(x0), int(yy)))
                    drawn.append((x0, yy, x0 + cw, yy + a["img"].height))
            bx = _box_union(drawn)
            if bx:
                composite(fr, L, bx, halo=0.3, blur=10)
            yield fr
    return c.then(g)


# ---- readout
def m_readout(c, label="count", keys=None, kind="int", unit="", curve="linear", pos="bl", slot=0, size=84, bar="no",
              top=None, warn_below=None, warn_above=None, min_w=0, flash="yes"):
    """A HUD readout (our corner-bracket style) driven by keyframes [[t, value], ...] (t < 0 counts from the end).
    kind: int, money, hms, hm, pct. bar=yes draws a bar of value/top. The value flashes warm when it jumps (step)."""
    keys = [[_norm_t(c, k[0]), float(k[1])] for k in (keys or [[0, 1], [-1.5, 28]])]
    top = float(top) if top is not None else max(abs(v) for _, v in keys) or 1.0
    c.log.append(dict(mode="readout", label=label, keys=keys, kind=kind, unit=unit, curve=curve, pos=pos, slot=slot, bar=bar))
    c.meta.setdefault("hud", label)
    if curve == "step":
        for t0, v in keys[1:]:
            c.cue("tick_up", t0, f"{label} {fmt_value(v, kind, unit)}")
    steps = sorted(k[0] for k in keys)

    def g(src):
        for i, fr in enumerate(src):
            t = i / FPS
            v = _kf(keys, t, curve)
            col = WHITE
            if (warn_below is not None and v < warn_below) or (warn_above is not None and v > warn_above):
                col = (255, 120, 110)
            if flash == "yes" and curve == "step":
                since = min([t - s for s in steps if s <= t and s > 0] or [9])
                if since < 0.35:
                    col = (255, 226, 140)
            txt = fmt_value(v, kind, unit)
            if bar == "yes":
                box = draw_hud_bar(fr, label, v / top, txt, pos=pos, slot=slot, w=780, label_size=40,
                                   color=RED if v / top < 0.2 else col)
            else:
                box = draw_hud_value(fr, label, txt, pos=pos, slot=slot, size=size, min_w=min_w, color=col)
            if i == 0:
                c.boxes.append(dict(what=f"readout {label}", box=box))
            yield fr
    return c.then(g)


# ---- statuslist
def m_statuslist(c, title="status", rows=None, top=0.235, size=40):
    """A HUD status panel (corner brackets, mono): rows [[t, label, value, colour], ...] pop in one by one with a dot
    (red, amber, green, grey, blue)."""
    rows = rows or [[0, "back", "sore", "amber"], [1.5, "knee", "predicting rain", "red"]]
    R = sorted([[_norm_t(c, r[0]), r[1], r[2], r[3] if len(r) > 3 else "grey"] for r in rows], key=lambda r: r[0])
    for r in R:
        c.cue("status", r[0], r[1])
    c.log.append(dict(mode="statuslist", title=title, rows=R, top=top))
    x0, x1 = SAFE[0] + 10, SAFE[2] - 10
    fl, fv, fh = font("mono", size, 640), font("sans", size, 540), font("mono", 40, 640)
    rh = int(size * 2.0)
    hh = 76
    cy = int(H * top)
    ch = hh + len(R) * rh + 30
    c.boxes.append(dict(what="statuslist", box=_check((x0, cy, x1, cy + ch), "statuslist")))

    def g(src):
        for i, fr in enumerate(src):
            t = i / FPS
            vis = [r for r in R if r[0] <= t + 1e-6]
            hcur = hh + sum(rh * _age(t, r[0], 6) for r in vis) + 30
            L = _layer(); d = ImageDraw.Draw(L)
            box = (x0, cy, x1, cy + hcur)
            brackets(d, box, arm=34)
            d.rectangle((x0 + 3, cy + 3, x1 - 3, cy + hcur - 3), fill=(6, 8, 12, 178))
            d.text((x0 + 30, cy + 22), title, font=fh, fill=(255, 255, 255, 235))
            y = cy + hh
            for r in vis:
                a = _age(t, r[0], 6)
                A = int(255 * a)
                col = DOT.get(r[3], DOT["grey"])
                d.ellipse((x0 + 32, y + rh / 2 - 13, x0 + 58, y + rh / 2 + 13), fill=col + (A,))
                d.text((x0 + 80, y + rh / 2 - size * 0.62), r[1], font=fl, fill=(255, 255, 255, A))
                vw = d.textlength(r[2], font=fv)
                d.text((x1 - 30 - vw, y + rh / 2 - size * 0.62), r[2], font=fv, fill=col + (A,) if r[3] == "red" else (236, 236, 240, A))
                y += rh * a
            composite(fr, L, box, halo=0.35, blur=8)
            yield fr
    return c.then(g)


MODES.update(chat=m_chat, compose=m_compose, checklist=m_checklist, receipt=m_receipt, notify=m_notify, readout=m_readout,
             statuslist=m_statuslist)


def apply_overlay(src, mode, **kw):
    """src: a Clip, a raw id / mp4 path, or a list of frames. Returns a Clip (lazy), so calls chain."""
    if isinstance(src, Clip):
        c = src
    elif isinstance(src, str):
        c = Clip.open(src)
    else:
        c = Clip.from_frames(src, zl=kw.pop("zl", None), audio=kw.pop("audio", None))
    if mode == "tail" and "push" in kw:
        kw["push_by"] = kw.pop("push")
    if mode == "end_card" and "dim" in kw:
        kw["dim_to"] = kw.pop("dim")
    return MODES[mode](c, **kw)


# ---------------------------------------------------------------- a fake twin: z^d + c with a real power d


@nb.njit(parallel=True, fastmath=True, cache=True)
def escape_power(cx0, cy0, ux, uy, Wd, Hd, maxiter, d):
    """Same escape and smoothing as zoom.escape (kind 0/3), but z -> z^d + c for a real power d."""
    out = np.empty((Hd, Wd), np.float32)
    for j in nb.prange(Hd):
        for i in range(Wd):
            a = i - Wd * 0.5
            b = j - Hd * 0.5
            cx = cx0 + a * ux - b * uy
            cy = cy0 + a * uy + b * ux
            zx, zy = 0.0, 0.0
            n = 0
            esc = False
            r2 = 0.0
            while n < maxiter:
                r2 = zx * zx + zy * zy
                if r2 == 0.0:
                    zx, zy = cx, cy
                else:
                    r = r2 ** (d * 0.5)
                    th = math.atan2(zy, zx) * d
                    zx, zy = r * math.cos(th) + cx, r * math.sin(th) + cy
                n += 1
                r2 = zx * zx + zy * zy
                if r2 > 65536.0:
                    esc = True
                    break
            if esc:
                out[j, i] = n + 1 - math.log(0.5 * math.log(r2)) / math.log(d) + math.log(math.log(256.0)) / math.log(d)
            else:
                out[j, i] = -1.0
    return out


def render_power_twin(spec_path, power, new_id):
    """Render the exact zoom path of spec_path (same keyframes, colours, audio) with z^power + c instead.
    Used for sp06's fake: the picture moves the same way, the maths is slightly off."""
    spec = json.load(open(spec_path))
    note = ""
    if spec.get("loop") == "exact" and spec["set"] in ("mandelbrot", "multibrot3"):
        # The real twin sits on a Misiurewicz point (preperiod k, period p). The same point is not on the boundary
        # of the z^power set (a deep zoom there shows an empty frame), so follow that point to the z^power set:
        # Newton for the same (k, p) starting from the real one. Same depth, duration, colours and audio.
        d0 = 3 if spec["set"] == "multibrot3" else 2
        c, lam, k, p = zoom.misiurewicz(complex(*spec["seed"]), radius=spec.get("search_radius", 0.03), d=d0)
        d = float(power)
        for _ in range(100):
            z, dz, zk, dzk = 0j, 0j, 0j, 0j
            for n in range(k + p):
                if n == k:
                    zk, dzk = z, dz
                dz = d * z ** (d - 1) * dz + 1
                z = z ** d + c
            s = (z - zk) / (dz - dzk)
            c -= s
            if abs(s) < 1e-16:
                break
        orb = [0j]
        for n in range(k + p):
            orb.append(orb[-1] ** d + c)
        lam2 = 1 + 0j
        for w in orb[k:k + p]:
            lam2 *= d * w ** (d - 1)
        note = f"; Misiurewicz point (k={k}, p={p}) followed from {c - 0:.6g} with multiplier {lam2:.4g} (real: {lam:.4g})"
        orig = zoom.misiurewicz
        zoom.misiurewicz = lambda *a, **kw: (c, lam2, k, p)
        try:
            g = zoom.geometry(spec)
        finally:
            zoom.misiurewicz = orig
    else:
        g = zoom.geometry(spec)
    nk, L, P, C0 = g["nk"], g["L"], g["P"], g["C0"]
    u0 = g["W0"] / zoom.KW
    m_end = g["exact"]["maxiter"] if g.get("exact") else (g.get("maxiter") or max(4000, 8 * g["period"]))
    nus = []
    import cmath
    for k in range(nk):
        sk = cmath.exp(L * k / (nk - 1))
        ck = P + (C0 - P) * sk
        u = u0 * sk
        mi = int(500 + (m_end - 500) * k / (nk - 1))
        nus.append(escape_power(ck.real, ck.imag, u.real, u.imag, zoom.KW, zoom.KH, mi, float(power)))
    s2 = dict(spec, id=new_id, power=float(power), note=f"fake twin of {spec['id']}: same settings and colours, z^{power}+c" + note)
    return zoom.render(s2, g, nus)


def rerender_logged(spec_path, logged_path):
    """Re-render a raw on the exact path that was logged when it was first made.
    Target finding walks the set's boundary, which is chaotic: a different machine (libm, CPU) can land on a
    different mini-set from the same seed. This pins the logged target (nucleus refined from rendered/<id>.json,
    logged period) so the re-render is the twin that was posted, not a new zoom."""
    spec = json.load(open(spec_path))
    lg = json.load(open(logged_path))
    if spec["set"] == "mandelbrot" and spec.get("loop") not in ("exact", "plain"):
        p = int(lg["target_period"])
        nuc = zoom.nucleus(complex(*lg["target"]), p, "mandelbrot") or complex(*lg["target"])
        s = zoom.mandel_size(nuc, p)
        orig = zoom.find_target
        zoom.find_target = lambda *a, **k: (nuc, s, p)
        try:
            g = zoom.geometry(spec)
        finally:
            zoom.find_target = orig
    else:
        g = zoom.geometry(spec)
    D = g["D"]
    print(spec["id"], "logged depth", lg.get("depth_doublings_actual"), "now", round(D, 2),
          "logged rot", lg.get("rotation_turns"), "now", round(g["L"].imag / (2 * math.pi), 3), flush=True)
    return zoom.render(spec, g, zoom.keyframes(g))


# ---------------------------------------------------------------- build a finished video from a spec
def build(spec_path):
    sp = json.load(open(spec_path))
    c = Clip.open(sp["raw"])
    for step in sp["overlays"]:
        step = dict(step)
        mode = step.pop("mode")
        c = apply_overlay(c, mode, **step)
    extra = {k: sp[k] for k in ("twin_of", "twin_kind", "spin", "view_mode", "caption", "caption_kind", "hud",
                                "payoff_end", "ask_location", "title") if k in sp}
    path = c.write(sp["id"], extra_meta=extra)
    return path, c


def parse_kv(args):
    kw = {}
    for a in args:
        k, _, v = a.partition("=")
        try:
            kw[k] = json.loads(v)
        except ValueError:
            kw[k] = v
    return kw


# ================================================================ legacy formats (unchanged behaviour)
def text(img, s, y, size=64, font=BOLD, fill=(255, 255, 255), x=None):
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(font, size)
    w = d.textlength(s, font=f)
    d.text(((img.width - w) / 2 if x is None else x, y), s, font=f, fill=fill, stroke_width=max(3, size // 12), stroke_fill=(0, 0, 0))


def encode(vid, frame_iter, audio_src=None, wav=None, af=None):
    """Write out/hq/<vid>.mp4. Audio comes from audio_src's track (optionally filtered) or a wav file."""
    os.makedirs(f"{OUT}/hq", exist_ok=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if wav:
        cmd += ["-i", wav, "-map", "0:v", "-map", "1:a"]
    elif audio_src:
        cmd += ["-i", audio_src, "-map", "0:v", "-map", "1:a"] + (["-af", af] if af else [])
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-maxrate", "12M", "-bufsize", "24M", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", f"{OUT}/hq/{vid}.mp4"]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = 0
    for fr in frame_iter:
        ff.stdin.write(np.asarray(fr.convert("RGB"), np.uint8).tobytes())
        n += 1
    ff.stdin.close(); ff.wait()
    return n


def meta(raw):
    return json.load(open(f"{OUT}/{raw}.json"))


def save_meta(vid, fmt, raws, extra=None):
    m = dict(meta(raws[0]))
    m.pop("frame_zoom_log10", None)
    m.update(id=vid, format=fmt, raw=raws, resolution="1080x1920", **(extra or {}))
    json.dump(m, open(f"{OUT}/{vid}.json", "w"), indent=1)
    print("done", vid, fmt)


def wav_of(path, dur, style, bpm=120):
    used = zoom.make_audio(path, dur, 0.0, 1.0, style, bpm)
    return path


SPOTS = {"A": ("seahorse", (-0.7453, 0.1127)), "B": ("elephant", (0.275, 0.007)), "C": ("north_bulb", (-0.1592, 1.0338))}


def to_px(re, im):
    """Pixel position of a point on the opening Mandelbrot frame (center -0.75, 3.0 wide over 1080 px)."""
    return W / 2 + (re + 0.75) / 3.0 * W, H / 2 + im / 3.0 * W


def guess(vid, raw, answer):
    m = meta(raw)
    fr = list(frames(f"{OUT}/{raw}.mp4"))
    first = fr[0].copy(); d = ImageDraw.Draw(first)
    f = ImageFont.truetype(BOLD, 84)
    spots = {k: v[1] for k, v in SPOTS.items()}
    spots[answer] = tuple(m["target"])          # the correct circle sits exactly where the zoom ends
    for letter, (re, im) in spots.items():
        x, y = to_px(re, im)
        d.ellipse([x - 62, y - 62, x + 62, y + 62], outline=(255, 255, 255), width=9)
        d.ellipse([x - 62, y - 62, x + 62, y + 62], outline=(0, 0, 0), width=3)
        d.text((x + 70, y - 52), letter, font=f, fill=(255, 255, 255), stroke_width=7, stroke_fill=(0, 0, 0))
    text(first, "where does this zoom end?", 150, 70)
    text(first, "A, B or C", 245, 80, fill=(255, 225, 90))
    last = fr[-1].copy()
    text(last, f"it was {answer}", 820, 110, fill=(255, 225, 90))
    seq = [first] * (2 * FPS) + fr + [last] * FPS
    dur = len(seq) / FPS
    style = m.get("audio_style", "riser")
    wav = wav_of(f"/tmp/{vid}.wav", dur, "riser" if style == "arp" else style)   # arp banned 2026-11-28: riser instead
    encode(vid, iter(seq), wav=wav)
    save_meta(vid, "guess_where", [raw], dict(answer=answer, duration_s=round(dur, 2), on_screen_text="yes", loop_type="none"))


SIZES = [(1000, "a kilometer"), (100, "a football field"), (10, "a house"), (2, "a person"), (0.25, "a dinner plate"),
         (0.02, "a coin"), (2e-3, "an ant"), (5e-4, "a grain of sand"), (8e-5, "a human hair"), (1e-5, "a skin cell"),
         (1.5e-6, "a bacterium"), (1e-7, "a virus")]


def fmt_len(m):
    for unit, k in (("km", 1e3), ("m", 1), ("cm", 1e-2), ("mm", 1e-3), ("µm", 1e-6), ("nm", 1e-9)):
        if m >= k:
            v = m / k
            return f"{v:,.0f} {unit}" if v >= 10 else f"{v:.1f} {unit}"
    return f"{m * 1e9:.2f} nm"


def scale(vid, raw):
    m = meta(raw); zl = m["frame_zoom_log10"]
    def it():
        for i, fr in enumerate(frames(f"{OUT}/{raw}.mp4")):
            width = 1000 / 10 ** zl[min(i, len(zl) - 1)]
            near = min(SIZES, key=lambda s: abs(math.log10(s[0]) - math.log10(width)))
            text(fr, "if this screen started 1 km wide", 130, 54)
            text(fr, fmt_len(width), 1520, 120, font=MONO, fill=(255, 225, 90))
            text(fr, f"about {near[1]}", 1680, 66)
            yield fr
    encode(vid, it(), audio_src=f"{OUT}/{raw}.mp4")
    save_meta(vid, "scale_counter", [raw], dict(on_screen_text="yes", final_width_m=1000 / 10 ** zl[-1]))


def reverse(vid, raw):
    os.makedirs(f"{OUT}/hq", exist_ok=True)
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{OUT}/{raw}.mp4", "-vf", "reverse", "-af", "areverse",
                           "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-maxrate", "12M", "-bufsize", "24M",
                           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", f"{OUT}/hq/{vid}.mp4"])
    save_meta(vid, "zoom_out", [raw], dict(direction="out"))


def race(vid, raw_a, raw_b, name_a, name_b):
    def it():
        for fa, fb in zip(frames(f"{OUT}/{raw_a}.mp4"), frames(f"{OUT}/{raw_b}.mp4")):
            im = Image.new("RGB", (W, H))
            im.paste(fa.crop((270, 0, 810, H)), (0, 0))
            im.paste(fb.crop((270, 0, 810, H)), (540, 0))
            ImageDraw.Draw(im).rectangle([536, 0, 543, H], fill=(255, 255, 255))
            text(im, "which side wins?", 140, 76)
            text(im, name_a, 1700, 58, x=60)
            text(im, name_b, 1700, 58, x=600)
            yield im
    encode(vid, it(), audio_src=f"{OUT}/{raw_a}.mp4")
    save_meta(vid, "color_race", [raw_a, raw_b], dict(palette=f"{meta(raw_a)['palette']}+{meta(raw_b)['palette']}", on_screen_text="yes"))


def versus(vid, raw_top, raw_bot, name_top, name_bot):
    def it():
        for ft, fb in zip(frames(f"{OUT}/{raw_top}.mp4"), frames(f"{OUT}/{raw_bot}.mp4")):
            im = Image.new("RGB", (W, H))
            im.paste(ft.crop((0, 480, W, 1440)), (0, 0))
            im.paste(fb.crop((0, 480, W, 1440)), (0, 960))
            ImageDraw.Draw(im).rectangle([0, 956, W, 963], fill=(255, 255, 255))
            text(im, name_top, 40, 64, x=40)
            text(im, name_bot, 990, 64, x=40)
            text(im, "which one wins?", 1800, 60)
            yield im
    encode(vid, it(), audio_src=f"{OUT}/{raw_top}.mp4")
    save_meta(vid, "fractal_versus", [raw_top, raw_bot], dict(set=f"{meta(raw_top)['set']}+{meta(raw_bot)['set']}", on_screen_text="yes"))


def spot(vid, raw, cx, cy, mode="swap", start=0.45, length=0.9):
    """Inside a 70 px circle at (cx, cy) the colours rotate for `length` seconds starting at `start` of the clip."""
    n = int(round(meta(raw)["duration_s"] * FPS)); a = int(start * n); b = min(n, a + int(length * FPS))
    yy, xx = np.mgrid[0:H, 0:W]
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    alpha = (np.clip((55 - dist) / 18, 0, 1) * 0.6)[..., None]      # soft-edged, 55 px, 60% strength
    def it():
        for i, f in enumerate(frames(f"{OUT}/{raw}.mp4")):
            if a <= i < b:
                arr = np.asarray(f).astype(np.float32)
                other = arr[..., [2, 0, 1]] if mode == "swap" else np.repeat(arr.mean(axis=2, keepdims=True), 3, axis=2)
                arr = arr * (1 - alpha) + other * alpha     # partial colour swap (or greyscale) inside the circle
                f = Image.fromarray(arr.clip(0, 255).astype(np.uint8))
            else:
                f = f.copy()
            text(f, "one thing changes in this loop", 140, 56)
            text(f, "find it", 220, 76, fill=(255, 225, 90))
            yield f
    encode(vid, it(), audio_src=f"{OUT}/{raw}.mp4")
    save_meta(vid, "spot_difference", [raw], dict(on_screen_text="yes", anomaly=[cx, cy, mode, round(a / FPS, 2), round(b / FPS, 2)]))


def drop_audio(path, dur, sr=44100):
    """Riser that builds the whole clip, a beat of silence, then a hit right where the mini set lands (the loop seam)."""
    n = int(dur * sr); t = np.arange(n) / sr
    land = dur - 0.28
    x = np.clip(t / (land - 0.12), 0, 1)
    f = 80 * 2 ** (4 * x ** 1.6)
    rise = np.sin(2 * np.pi * np.cumsum(f) / sr) * x ** 2
    noise = np.random.default_rng(3).standard_normal(n) * x ** 3 * 0.35
    sig = (0.45 * rise + 0.6 * noise) * (t < land - 0.12)
    tt = np.clip(t - land, 0, None)
    hit = (np.sin(2 * np.pi * 50 * tt * np.exp(-2.5 * tt)) * np.exp(-4 * tt) * 1.6
           + np.random.default_rng(4).standard_normal(n) * np.exp(-25 * tt) * 0.6) * (t >= land)
    sig = sig + hit
    sig /= np.abs(sig).max()
    pcm = (sig * 0.8 * 32767).astype(np.int16)
    with wave.open(path, "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())


def drop(vid, raw):
    n = int(round(meta(raw)["duration_s"] * FPS)); land = n - int(0.28 * FPS)
    white = Image.new("RGB", (W, H), (255, 255, 255))
    def it():
        for i, f in enumerate(frames(f"{OUT}/{raw}.mp4")):
            if i >= land:
                f = Image.blend(f, white, 0.85 * (1 - (i - land) / (n - land)))
            yield f
    wav = f"/tmp/{vid}.wav"; drop_audio(wav, n / FPS)
    encode(vid, it(), wav=wav)
    save_meta(vid, "beat_drop", [raw], dict(audio_style="drop"))


def plain(vid, raw):
    os.makedirs(f"{OUT}/hq", exist_ok=True)
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{OUT}/{raw}.mp4", "-c:v", "libx264", "-preset", "slow",
                           "-crf", "17", "-maxrate", "12M", "-bufsize", "24M", "-pix_fmt", "yuv420p", "-c:a", "copy",
                           "-movflags", "+faststart", f"{OUT}/hq/{vid}.mp4"])
    save_meta(vid, "seasonal", [raw])


LEGACY = ("guess", "scale", "reverse", "race", "versus", "spot", "drop", "plain")

if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        print(__doc__); sys.exit(0)
    if a[0] == "build":
        for p in a[1:]:
            build(p)
    elif a[0] == "fake_twin":                       # python3 render/post.py fake_twin specs/n501.json 3.03 n501f
        render_power_twin(a[1], float(a[2]), a[3])
    elif a[0] == "twin_raw":                        # python3 render/post.py twin_raw specs/z102.json rendered/z102.json
        rerender_logged(a[1], a[2])
    elif a[0] in MODES:                           # python3 render/post.py <mode> <id> <raw> key=value ...
        vid, raw, kw = a[1], a[2], parse_kv(a[3:])
        c = apply_overlay(raw, a[0], **kw)
        c.write(vid, preview=f"{PREV}/{a[0]}.jpg")
    elif a[0] in LEGACY:
        fn = globals()[a[0]]
        args = [int(x) if x.lstrip("-").isdigit() else (float(x) if x.replace(".", "", 1).isdigit() else x) for x in a[1:]]
        fn(*args)
    else:
        raise SystemExit(f"unknown mode {a[0]}; modes: {', '.join(MODES)}; legacy: {', '.join(LEGACY)}")
