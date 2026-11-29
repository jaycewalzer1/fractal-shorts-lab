"""Looks for the spin slate: whole-frame restyles built from the iteration data itself, not from a
finished mp4. Each look re-computes the twin's zoom frame by frame (same set, same path, same pacing as
render/zoom.py) and maps the escape counts to pixels its own way.

Looks:
  flag      the zoom coloured from a country's flag; the flag fills the mini set at both ends   (sp08)
  ascii     split screen: top half a 1978-style line-printer plot of the same escape counts,
            bottom half today's render. the printer runs out of characters near the end        (sp10)
  notebook  pencil contour lines on ruled notebook paper; the page edge slides in at the end     (sp11)
  darken    a bright zoom that slowly darkens and closes in, caption swap at 0:06, a one-frame
            brightness pulse at the end                                                         (sp12)
  sunrise   reusable grade only (sunrise_grade), sp01 is built by the overlay worker

Usage:
  python3 render/looks.py <look> <id> <twin-spec-or-raw-id> [key=value ...] [--preview]
  python3 render/looks.py flag sp08a specs/y305.json country=us duration_s=9
  python3 render/looks.py ascii sp10 specs/z113.json --preview
  python3 render/looks.py specs/sp10.json [--preview]      # same, from a look spec
  python3 render/looks.py flags_sheet | sunrise_sheet        # shortlist sheet for sp08, grade demo for sp01
The twin can be given as a spec path or a bare id (then specs/<id>.json is read). Output goes to
out/hq/<id>.mp4 plus out/<id>.json, previews to rendered/previews/looks/<id>_preview.jpg.

Captions: `caption()` here is a minimal stand-in that keeps text inside the Shorts safe area
(out of the bottom 22% and right 14%). The overlay worker's apply_overlay in render/post.py replaces it
at merge time.
"""
import sys, os, json, math, cmath, subprocess, colorsys, time
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zoom
import loop as seamloop

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "out")
PREV = os.path.join(ROOT, "rendered", "previews", "looks")
W, H, FPS = 1080, 1920, 30
SAFE_X1 = int(W * 0.86)          # right 14% is Shorts UI
SAFE_Y1 = int(H * 0.78)          # bottom 22% is Shorts UI


def _font_path(*names):
    dirs = ["/usr/share/fonts/truetype/dejavu", "/System/Library/Fonts/Supplemental", "/System/Library/Fonts", "/Library/Fonts"]
    for n in names:
        for d in dirs:
            p = os.path.join(d, n)
            if os.path.exists(p):
                return p
    raise SystemExit(f"no font among {names}")


BOLD = _font_path("DejaVuSans-Bold.ttf", "Arial Bold.ttf")
MONO = _font_path("DejaVuSansMono-Bold.ttf", "Courier New Bold.ttf", "Menlo.ttc")
PRINTER = _font_path("Courier New Bold.ttf", "DejaVuSansMono-Bold.ttf", "Menlo.ttc")
HAND = _font_path("Bradley Hand Bold.ttf", "Noteworthy.ttc", "DejaVuSans-Bold.ttf")


# ---------------------------------------------------------------- caption stand-in
def caption(img, s, y=150, size=78, font=None, fill=(255, 255, 255), stroke=(0, 0, 0), stroke_w=None, x_center=None):
    """One line, centered in the safe width (0 .. 86% of W), shrunk until it fits. Returns the text box."""
    d = ImageDraw.Draw(img)
    font = font or BOLD
    margin = 48
    while True:
        f = ImageFont.truetype(font, size)
        sw = max(3, size // 12) if stroke_w is None else stroke_w
        w = d.textlength(s, font=f) + 2 * sw
        if w <= SAFE_X1 - 2 * margin or size <= 30:
            break
        size -= 2
    cx = SAFE_X1 / 2 if x_center is None else x_center
    x = max(margin, min(cx - w / 2, SAFE_X1 - margin - w))
    y = min(y, SAFE_Y1 - size - 20)
    d.text((x + sw, y), s, font=f, fill=fill, stroke_width=sw, stroke_fill=stroke)
    return (x, y, x + w, y + size * 1.2)


def post_caption(img, s, y=0.10, style="plate"):
    """The real caption: render/post.py caption mode (vendored Inter, one line, safe-area checked), same
    layout as the overlay spins. Replaces the stand-in above for every caption a viewer reads."""
    import post
    return post.draw_caption(img, s, y=y, style=style)


# ---------------------------------------------------------------- the zoom path, frame by frame
class Path:
    """Replays render/zoom.py's camera: same geometry, same black-weighted pacing, same beat surge.
    view(f) gives the exact centre and per-pixel step of output frame f, so any look can compute escape
    counts at any resolution for exactly the frame the twin shows."""

    def __init__(self, spec, duration=None):
        self.spec = spec
        self.g = g = zoom.geometry(spec)
        self.dur = duration or spec["duration_s"]
        self.nf = int(round(self.dur * FPS))
        self.kind = g["kind"]
        self.ex = g.get("exact")
        nk = g["nk"]
        m_end = max(4000, 8 * g["period"]) if self.kind != "julia" else 1200
        if self.ex:
            m_end = self.ex["maxiter"]
        if g.get("maxiter"):
            m_end = g["maxiter"]
        self.m_end = m_end
        # keyframe black share at low res, for the same pacing zoom.render uses
        black = []
        for k in range(nk):
            c, u, mi = self._at(k, 108)
            nu = self.escape(c, u, 108, 192, mi)
            black.append(float((nu < 0).mean()))
        black = np.array(black)
        self.seg = np.maximum(0.12, 1 - (black[:-1] + black[1:]) / 2) ** 1.5
        # loop hygiene, as zoom.render does it: circular smoothing of the pacing weights (loops only)
        self.seg = seamloop.periodic_seg(self.seg, spec)
        self.cum = np.concatenate([[0], np.cumsum(self.seg)])
        src_dur = spec["duration_s"]
        self.beats = round(src_dur * spec["beat_bpm"] / 60) if spec.get("beat_bpm") else 0
        self.amp = spec.get("beat_strength", 0.8)
        self.dens = self.ex["density"] if self.ex else spec.get("color_density", 0.09)
        self.phase = spec.get("color_phase", 0.0)

    def _at(self, x, w):
        g = self.g
        nk = g["nk"]
        sk = cmath.exp(g["L"] * x / (nk - 1))
        c = g["P"] + (g["C0"] - g["P"]) * sk
        u = g["W0"] / w * sk
        mi = int(500 + (self.m_end - 500) * x / (nk - 1))
        return c, u, mi

    def x_of(self, f, nf=None):
        """Keyframe coordinate of frame f (0 .. nk-1), one pass of the zoom over nf frames."""
        nf = nf or self.nf
        u = f / nf
        if self.spec.get("seam_ease"):             # seam ease (loop.py warp_phase): the loop stays exact
            u = seamloop.warp_phase(u, dict(self.spec, duration_s=nf / FPS), nf)
        if self.beats:
            u = u + self.amp * math.sin(2 * math.pi * self.beats * u) / (2 * math.pi * self.beats)
        tgt = u * self.cum[-1]
        k = min(int(np.searchsorted(self.cum, tgt, side="right")) - 1, self.g["nk"] - 2)
        return k + (tgt - self.cum[k]) / self.seg[k]

    def escape(self, c, u, w, h, mi):
        g = self.g
        return zoom.escape(c.real, c.imag, u.real, u.imag, w, h, mi, zoom.KINDS[self.kind], g["jc"].real, g["jc"].imag)

    def field(self, f, w, h, nf=None, region_w=W, crop_h=None):
        """Escape counts of frame f at w x h px. region_w is the output width the frame covers
        (W for a full frame). crop_h (in output px) keeps only the middle crop_h rows of the 9:16 view."""
        x = self.x_of(f, nf)
        c, u, mi = self._at(x, region_w)
        u = u * region_w / w
        return self.escape(c, u, w, h, mi)

    def zoom_log10(self, f, nf=None):
        x = self.x_of(f, nf)
        return -self.g["L"].real * x / (self.g["nk"] - 1) / math.log(10)

    def colour(self, nu, lut, interior=(0, 0, 0)):
        img = zoom.colorize(nu, lut, self.dens, self.phase, linear=bool(self.ex), newton=(self.kind == "newton"))
        img[nu < 0] = interior
        return img


def load_spec(arg):
    p = arg if arg.endswith(".json") else os.path.join(ROOT, "specs", f"{arg}.json")
    return json.load(open(p))


def ss_field(path, f, ss=1.5, nf=None):
    w, h = int(W * ss), int(H * ss)
    return path.field(f, w, h, nf)


def down(arr, size=(W, H)):
    im = Image.fromarray(arr) if isinstance(arr, np.ndarray) else arr
    return im.resize(size, Image.LANCZOS) if im.size != size else im


# ---------------------------------------------------------------- sp08 flags
# Flag colours only (no emblems). Each list is the order the palette cycles through; `fill` is how the
# flag is laid into the mini set: vertical / horizontal stripes, or a custom painter.
FLAGS = {
    "us":          dict(name="the usa", colors=[(178, 34, 52), (255, 255, 255), (60, 59, 110), (255, 255, 255)],
                        fill="us"),
    "india":       dict(name="india", colors=[(255, 153, 51), (255, 255, 255), (19, 136, 8), (0, 0, 128)],
                        fill=("h", [(255, 153, 51), (255, 255, 255), (19, 136, 8)]), wheel=(0, 0, 128)),
    "uk":          dict(name="the uk", colors=[(1, 33, 105), (255, 255, 255), (200, 16, 46), (255, 255, 255)],
                        fill="uk"),
    "brazil":      dict(name="brazil", colors=[(0, 151, 57), (254, 221, 0), (1, 33, 105), (255, 255, 255)],
                        fill="brazil"),
    "philippines": dict(name="the philippines", colors=[(0, 56, 168), (255, 255, 255), (206, 17, 38), (252, 209, 22)],
                        fill="philippines"),
    "germany":     dict(name="germany", colors=[(40, 40, 40), (221, 0, 0), (255, 206, 0), (221, 0, 0)],
                        fill=("h", [(40, 40, 40), (221, 0, 0), (255, 206, 0)])),
    "indonesia":   dict(name="indonesia", colors=[(206, 17, 38), (255, 255, 255), (255, 120, 120), (255, 255, 255)],
                        fill=("h", [(206, 17, 38), (255, 255, 255)])),
    "mexico":      dict(name="mexico", colors=[(0, 104, 71), (255, 255, 255), (206, 17, 38), (255, 255, 255)],
                        fill=("v", [(0, 104, 71), (255, 255, 255), (206, 17, 38)])),
}
SHORTLIST = ["us", "india", "uk", "brazil", "philippines", "germany", "indonesia", "mexico"]


def flag_lut(key, n=2048, saturation=1.0):
    """Smooth cycle through the flag's colours, with a short soft blend between each so the zoom keeps its
    banding but every pixel reads as one of the flag's colours."""
    cols = np.array(FLAGS[key]["colors"] + [FLAGS[key]["colors"][0]], float) / 255
    k = len(cols) - 1
    t = np.linspace(0, k, n, endpoint=False)
    i = np.floor(t).astype(int)
    fr = t - i
    fr = np.clip((fr - 0.55) / 0.45, 0, 1)            # hold each colour, then blend into the next
    fr = fr * fr * (3 - 2 * fr)
    rgb = cols[i] * (1 - fr[:, None]) + cols[i + 1] * fr[:, None]
    if saturation != 1.0:
        rgb = np.array([colorsys.hsv_to_rgb(*(lambda h, s, v: (h, min(1, s * saturation), v))(*colorsys.rgb_to_hsv(*c))) for c in rgb])
    return (rgb * 255).astype(np.uint8)


def flag_image(key, w, h):
    """The flag drawn flat at w x h (simplified: stripes and fields, no emblems or text)."""
    F = FLAGS[key]
    im = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(im)
    fill = F["fill"]
    if isinstance(fill, tuple):
        mode, cols = fill
        n = len(cols)
        for i, c in enumerate(cols):
            if mode == "h":
                d.rectangle([0, h * i / n, w, h * (i + 1) / n], fill=c)
            else:
                d.rectangle([w * i / n, 0, w * (i + 1) / n, h], fill=c)
        if F.get("wheel"):
            r = h / 3 * 0.42
            d.ellipse([w / 2 - r, h / 2 - r, w / 2 + r, h / 2 + r], outline=F["wheel"], width=max(2, int(r / 9)))
            for a in range(24):
                th = a / 24 * 2 * math.pi
                d.line([w / 2, h / 2, w / 2 + r * math.cos(th), h / 2 + r * math.sin(th)], fill=F["wheel"], width=max(1, int(r / 30)))
    elif fill == "us":
        for i in range(13):
            d.rectangle([0, h * i / 13, w, h * (i + 1) / 13], fill=(178, 34, 52) if i % 2 == 0 else (255, 255, 255))
        cw, ch = w * 0.4, h * 7 / 13
        d.rectangle([0, 0, cw, ch], fill=(60, 59, 110))
        for r in range(9):
            for c in range(6 if r % 2 == 0 else 5):
                x = cw * (c + (0.5 if r % 2 == 0 else 1.0)) / 6
                y = ch * (r + 0.5) / 9
                s = min(cw, ch) / 40
                d.ellipse([x - s, y - s, x + s, y + s], fill=(255, 255, 255))
    elif fill == "uk":
        d.rectangle([0, 0, w, h], fill=(1, 33, 105))
        t = h / 5
        d.line([0, 0, w, h], fill=(255, 255, 255), width=int(t))
        d.line([0, h, w, 0], fill=(255, 255, 255), width=int(t))
        d.line([0, 0, w, h], fill=(200, 16, 46), width=int(t / 3))
        d.line([0, h, w, 0], fill=(200, 16, 46), width=int(t / 3))
        d.rectangle([w / 2 - t * 0.9, 0, w / 2 + t * 0.9, h], fill=(255, 255, 255))
        d.rectangle([0, h / 2 - t * 0.9, w, h / 2 + t * 0.9], fill=(255, 255, 255))
        d.rectangle([w / 2 - t * 0.5, 0, w / 2 + t * 0.5, h], fill=(200, 16, 46))
        d.rectangle([0, h / 2 - t * 0.5, w, h / 2 + t * 0.5], fill=(200, 16, 46))
    elif fill == "brazil":
        d.rectangle([0, 0, w, h], fill=(0, 151, 57))
        mx, my = w * 0.085, h * 0.12
        d.polygon([(w / 2, my), (w - mx, h / 2), (w / 2, h - my), (mx, h / 2)], fill=(254, 221, 0))
        r = h * 0.25
        d.ellipse([w / 2 - r, h / 2 - r, w / 2 + r, h / 2 + r], fill=(1, 33, 105))
    elif fill == "philippines":
        d.rectangle([0, 0, w, h / 2], fill=(0, 56, 168))
        d.rectangle([0, h / 2, w, h], fill=(206, 17, 38))
        d.polygon([(0, 0), (h * 0.866, h / 2), (0, h)], fill=(255, 255, 255))
        r = h * 0.09
        d.ellipse([h * 0.29 - r, h / 2 - r, h * 0.29 + r, h / 2 + r], fill=(252, 209, 22))
    return im


def flag_render(vid, spec, country="us", duration_s=None, preview=False, cap=None, ss=1.5):
    """sp08. Same zoom as the twin, coloured from the flag. The set's interior (black in the twin) holds the
    flag itself at the start and the end: frame one is the full set filled with the flag, it drains to the
    flag's darkest colour as the zoom dives, and in the last 1.5 s the flag comes back up inside the mini set.
    Because the twin ends on a mini copy framed like the opening, the end frame matches frame one."""
    dur = float(duration_s or spec["duration_s"])
    P = Path(spec, dur)
    lut = flag_lut(country, saturation=spec.get("saturation", 1.0))
    cols = FLAGS[country]["colors"]
    nf = P.nf
    dark = min(cols, key=lambda c: sum(c))          # interior mid-dive: the flag's darkest colour, never black
    flag = np.asarray(flag_image(country, 900, 600), np.float32)
    sw, sh = int(W * ss), int(H * ss)
    dx = (np.arange(sw) + 0.5) / ss - W / 2
    dy = (np.arange(sh) + 0.5) / ss - H / 2
    D = dx[None, :] + 1j * dy[:, None]                 # output px offset from the frame centre

    def bbox(r):
        """Bounding box (output px) of the set's body in reference frame r: the full set at the open, the
        mini set it lands on at the end."""
        from scipy import ndimage
        nu = P.field(r, 270, 480)
        lab, n = ndimage.label(ndimage.binary_opening(nu < 0, iterations=2))
        if n == 0:
            return 0.3 * W, 0.4 * H, 0.7 * W, 0.6 * H
        sizes = ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))
        cy, cx = H / 2 * 480 / H, 270 / 2
        best = max(range(1, n + 1), key=lambda k: sizes[k - 1] / (1 + np.hypot(*(np.array(ndimage.center_of_mass(lab == k)) - (240, cx))) / 60))
        ys, xs = np.nonzero(lab == best)
        return xs.min() * W / 270, ys.min() * H / 480, (xs.max() + 1) * W / 270, (ys.max() + 1) * H / 480

    refs = {0: bbox(0), nf - 1: bbox(nf - 1)}

    def flag_at(f, r):
        """The flag laid over the set as it sits in frame r, carried along with the zoom to frame f."""
        xf, xr = P.x_of(f), P.x_of(r)
        cf, uf, _ = P._at(xf, W)
        cr, ur, _ = P._at(xr, W)
        pos = (cf - cr) / ur + D * (uf / ur)
        x0, y0, x1, y1 = refs[r]
        u = (pos.real + W / 2 - x0) / (x1 - x0)
        v = (pos.imag + H / 2 - y0) / (y1 - y0)
        out = flag[(np.clip(v, 0, 0.999) * flag.shape[0]).astype(int), (np.clip(u, 0, 0.999) * flag.shape[1]).astype(int)]
        off = (u < -0.03) | (u > 1.03) | (v < -0.03) | (v > 1.03)     # stray interior specks away from the body
        out[off] = dark
        return out
    cap = cap or f"your country as a mandelbrot zoom"
    pay = int(1.5 * FPS)

    def frame(f):
        nu = ss_field(P, f, ss)
        img = P.colour(nu, lut).astype(np.float32)
        inside = (nu < 0)
        # flag strength inside the set: full at the open, fades out over 1 s, back up over the last 1.5 s
        a = max(0.0, 1 - f / FPS) if f < FPS else (min(1.0, (f - (nf - pay)) / (pay * 0.7)) if f >= nf - pay else 0.0)
        a = a * a * (3 - 2 * a)
        if a > 0:
            fill = flag_at(f, 0 if f < FPS else nf - 1) * a + np.array(dark, np.float32) * (1 - a)
            img[inside] = fill[inside]
        else:
            img[inside] = dark
        im = down(img.clip(0, 255).astype(np.uint8))
        post_caption(im, cap)
        if f >= nf - pay:
            post_caption(im, FLAGS[country]["name"], y=0.19, style="outline")
        return im

    return dict(P=P, frame=frame, nf=nf, dur=dur, sheet=[0, nf // 2, nf - pay // 2, nf - 1],
                meta=dict(look="flag", country=country, palette=f"flag_{country}", caption=cap))


# ---------------------------------------------------------------- sp10 ascii printout
# One character per band of escape counts, in the order a 1978 program would hand them out: a grey ramp,
# then the upper-case alphabet, digits and symbols of a line printer. Past the last one there is nothing
# left to print, so those cells stay blank.
RAMP = " .:-=+*#%@" + "ABCDEFGHIJKLMNOPQRSTUVWXYZ" + "0123456789" + "$&?<>()/!"
INSIDE = "@"


def paper_texture(w, h, seed=0, base=(246, 244, 236), grain=6.0):
    rng = np.random.default_rng(seed)
    n = rng.standard_normal((h // 4 + 1, w // 4 + 1)).astype(np.float32)
    n = np.asarray(Image.fromarray(((n * 0.5 + 0.5).clip(0, 1) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255 - 0.5
    fine = rng.standard_normal((h, w)).astype(np.float32) * 0.35
    t = np.array(base, np.float32)[None, None, :] + (n * grain + fine * grain * 0.6)[..., None]
    return t


def greenbar(w, h, row_h, holes=True):
    """Tractor-feed line-printer paper: pale green bands every three lines, sprocket holes down both sides."""
    t = paper_texture(w, h, 1, base=(244, 246, 238))
    y = np.arange(h)[:, None]
    band = ((y // (row_h * 3)) % 2 == 0)
    t[band[:, 0]] = t[band[:, 0]] * 0.94 + np.array([200, 232, 205], np.float32) * 0.06 * 2.2 - 6
    im = Image.fromarray(t.clip(0, 255).astype(np.uint8))
    if holes:
        d = ImageDraw.Draw(im)
        for yy in range(row_h, h, int(row_h * 1.6)):
            for xx in (22, w - 22):
                d.ellipse([xx - 9, yy - 9, xx + 9, yy + 9], fill=(150, 150, 146))
        d.line([44, 0, 44, h], fill=(215, 215, 208), width=2)
        d.line([w - 44, 0, w - 44, h], fill=(215, 215, 208), width=2)
    return im


def ascii_render(vid, spec, duration_s=None, preview=False, cols=58, band_iters=None, cap=None, give_up=1.5):
    """sp10. One zoom, two halves. Both halves are computed from the same escape counts of the same frame:
    the top samples them on a coarse character grid and prints a character per cell, the bottom is today's
    colour render. Each band of `band_iters` escape counts gets the next character of RAMP (55 of them). As
    the zoom deepens the counts climb, the plot walks through the alphabet, and once counts pass the last
    character those cells print blank: the spiral arms go first, then the whole page. A counter in the header
    shows the characters left. In the last `give_up` seconds the printer stops and says so."""
    dur = float(duration_s or spec["duration_s"])
    P = Path(spec, dur)
    lut = zoom.build_lut(spec["palette"], spec.get("saturation", 1.0), spec.get("hue_shift", 0.0))
    nf = P.nf
    hh = H // 2                                     # each half is 1080 x 960
    margin = 62
    cw = (W - 2 * margin) / cols
    fnt = ImageFont.truetype(PRINTER, int(cw * 1.62))
    ch = int(cw * 1.75)
    hdr_y = hh - 118                                # "1978" header sits just above the divider (out of the top 7% band)
    rows = int((hdr_y - 12 - 150) // ch)
    top0 = 150                                      # first print line
    # sample grid: each character cell is cw x ch output px of the top half's 1080 x 960 view
    gw, gh = cols, rows
    paper = greenbar(W, hh, ch)
    # escape counts in the top half's view: the middle 960 rows of the 9:16 frame
    if band_iters is None:
        # the median cell runs out of characters at 80% of the clip, just before the printer gives up
        hi = P.field(int(nf * 0.8), 108, 96, region_w=W)
        band_iters = max(1.0, float(np.median(hi[hi >= 0])) / len(RAMP)) if (hi >= 0).any() else 5.0
    stop = nf - int(give_up * FPS)
    cap = cap or "same zoom, 48 years apart"
    rng = np.random.default_rng(7)
    ink_jit = rng.uniform(0.55, 1.0, (rows + 4, cols + 4))

    def grid(f):
        # character cell centres, in the top half's frame (the middle 960 px of a 1920 px tall frame)
        x = P.x_of(f)
        c, u, mi = P._at(x, W)
        # build cell centres directly: a cell (i, j) sits at output px (margin + (i+.5)cw, top0 + (j+.5)ch)
        # relative to the half's centre (540, 480); zoom.escape samples a regular grid, so sample at cw step
        # horizontally and ch step vertically by computing a fine grid and picking.
        fine = P.escape(c, u * cw / 2, int(cols * 2) + 2, int(rows * ch / (cw / 2)) + 2, mi)
        fy0 = (fine.shape[0] - 1) / 2
        fx0 = (fine.shape[1] - 1) / 2
        out = np.empty((rows, cols), np.float32)
        for j in range(rows):
            py = top0 + (j + 0.5) * ch - hh / 2
            yi = int(round(fy0 + py / (cw / 2)))
            for i in range(cols):
                px = margin + (i + 0.5) * cw - W / 2
                xi = int(round(fx0 + px / (cw / 2)))
                out[j, i] = fine[min(max(yi, 0), fine.shape[0] - 1), min(max(xi, 0), fine.shape[1] - 1)]
        return out

    frozen = {}

    def top(f):
        im = paper.copy()
        d = ImageDraw.Draw(im)
        g = grid(min(f, stop))
        if f >= stop:
            g = frozen.setdefault("g", g)
        used = 0
        for j in range(rows):
            line = []
            for i in range(cols):
                v = g[j, i]
                if v < 0:
                    line.append(INSIDE)
                else:
                    b = int(v / band_iters)
                    used = max(used, b)
                    line.append(RAMP[b] if b < len(RAMP) else " ")
            s = "".join(line)
            y = top0 + j * ch
            # each line printed char by char with its own ink density, like a worn ribbon
            for i, chh in enumerate(s):
                if chh == " ":
                    continue
                k = ink_jit[j, i]
                col = tuple(int(30 + (1 - k) * 90) for _ in range(3))
                d.text((margin + i * cw, y), chh, font=fnt, fill=col)
        d.text((margin, hdr_y), "1978", font=ImageFont.truetype(PRINTER, 96), fill=(25, 25, 25))
        hdr = ImageFont.truetype(PRINTER, 28)
        zf = 10 ** P.zoom_log10(min(f, stop))
        left = max(0, len(RAMP) - 1 - used) if f < stop else 0
        d.text((margin + 300, hdr_y + 22), f"ESCAPE TIME PLOT  CHARS LEFT {left:2d}", font=hdr, fill=(70, 70, 70))
        d.text((margin + 300, hdr_y + 58), f"MAG {zf:9.2E}  MAXIT {int(P._at(P.x_of(min(f, stop)), W)[2]):4d}", font=hdr, fill=(70, 70, 70))
        if f >= stop:
            k = (f - stop) / max(1, nf - stop)
            box = [margin - 6, hh // 2 - 70, W - margin + 6, hh // 2 + 70]
            d.rectangle(box, fill=(244, 246, 238))
            msg = ImageFont.truetype(PRINTER, 46)
            d.text((margin + 10, hh // 2 - 58), "*** OUT OF CHARACTERS ***", font=msg, fill=(25, 25, 25))
            if k > 0.35:
                d.text((margin + 10, hh // 2 + 4), "JOB ABORTED.  STOP", font=msg, fill=(25, 25, 25))
        return im

    def bottom(f):
        x = P.x_of(f)
        c, u, mi = P._at(x, W)
        ss = 1.5
        nu = P.escape(c, u / ss, int(W * ss), int(hh * ss), mi)
        return down(P.colour(nu, lut), (W, hh))

    def frame(f):
        im = Image.new("RGB", (W, H))
        im.paste(top(f), (0, 0))
        im.paste(bottom(f), (0, hh))
        d = ImageDraw.Draw(im)
        d.rectangle([0, hh - 3, W, hh + 3], fill=(20, 20, 20))
        caption(im, "2026", y=hh + 26, size=80, fill=(255, 255, 255), x_center=170,
                font=os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "Inter-Variable.ttf"))
        post_caption(im, cap)
        return im

    return dict(P=P, frame=frame, nf=nf, dur=dur, sheet=[0, nf // 2, stop - 8, nf - 1],
                meta=dict(look="ascii", ascii_cols=cols, ascii_band_iters=round(band_iters, 3), ascii_ramp=RAMP,
                          give_up_s=give_up, caption=cap))


# ---------------------------------------------------------------- sp11 notebook
def ruled_paper(w, h, seed=3, rule=66, top=230, margin_x=150):
    t = paper_texture(w, h, seed, base=(247, 245, 236), grain=7.0)
    y = np.arange(h)
    for yy in range(top, h, rule):
        for dy, a in ((-1, 0.35), (0, 1.0), (1, 0.35)):
            if 0 <= yy + dy < h:
                t[yy + dy] = t[yy + dy] * (1 - 0.42 * a) + np.array([120, 160, 215], np.float32) * 0.42 * a
    for dx, a in ((-1, 0.4), (0, 1.0), (1, 1.0), (2, 0.4)):
        t[:, margin_x + dx] = t[:, margin_x + dx] * (1 - 0.5 * a) + np.array([220, 90, 100], np.float32) * 0.5 * a
    return t


def desk_texture(w, h, seed=5):
    rng = np.random.default_rng(seed)
    n = rng.standard_normal((h // 2 + 1, 8)).astype(np.float32)
    streak = np.asarray(Image.fromarray(((n * 0.25 + 0.5).clip(0, 1) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255 - 0.5
    fine = rng.standard_normal((h, w)).astype(np.float32) * 3
    base = np.array([138, 112, 86], np.float32)
    return base[None, None] + (streak * 28 + fine)[..., None]


def notebook_render(vid, spec, loops=2, preview=False, cap=None, lines_per_cycle=6, edge_s=1.5):
    """sp11. Pencil contour drawing of the twin's zoom on ruled notebook paper. Lines are the contours of
    the escape count (lines_per_cycle per colour cycle of the twin's palette), drawn anti-aliased at a fixed
    pencil width from the field's own gradient, with graphite grain; the set's interior gets light hatching.
    The twin is an exact loop, so the video plays it `loops` times. In the last `edge_s` seconds the page's
    edge slides in from the right and the drawing carries on over the desk."""
    one = int(round(spec["duration_s"] * FPS))
    dur = loops * one / FPS
    P = Path(spec, spec["duration_s"])
    nf = loops * one
    paper = ruled_paper(W, H)
    desk = desk_texture(W, H)
    rng = np.random.default_rng(11)
    tooth = np.asarray(Image.fromarray((rng.random((H // 2, W // 2)) * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), np.float32) / 255
    yy, xx = np.mgrid[0:H, 0:W]
    hatch = (((xx + yy) % 14) < 2).astype(np.float32) * 0.5 + (((xx - yy) % 22) < 2).astype(np.float32) * 0.25
    cap = cap or "drew this in my calc notes"
    edge0 = nf - int(edge_s * FPS)
    ss = 1.0
    graphite = np.array([62, 62, 72], np.float32)

    def page_edge(f):
        if f < edge0:
            return None
        k = (f - edge0) / max(1, nf - 1 - edge0)
        k = 1 - (1 - k) ** 3
        return W + 40 - k * (W * 0.42)

    def frame(f):
        nu = P.field(f % one, W, H, nf=one)
        inside = nu < 0
        v = np.where(inside, 0, np.maximum(nu, 0) if P.ex else np.sqrt(np.maximum(nu, 0)))
        s = v * P.dens * lines_per_cycle + P.phase * lines_per_cycle
        gy, gx = np.gradient(s)
        gm = np.sqrt(gx * gx + gy * gy) + 1e-6
        fr = s - np.round(s)
        dist = np.abs(fr) / gm                                  # px from the nearest contour
        line = np.clip(1.6 - dist, 0, 1)                        # ~2 px pencil line
        line = np.minimum(line, 0.9)
        dense = np.clip((gm - 0.35) / 0.6, 0, 1) * 0.38         # where contours crowd, it reads as shading
        a = np.maximum(line, dense)
        # interior boundary outline + light hatching inside
        bnd = np.asarray(Image.fromarray((inside * 255).astype(np.uint8)).filter(ImageFilter.FIND_EDGES), np.float32) / 255
        bnd = np.asarray(Image.fromarray((bnd * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)), np.float32) / 255
        a = np.maximum(a, bnd * 0.95)
        a = np.where(inside, np.maximum(a, hatch * 0.45), a)
        a = a * (0.55 + 0.45 * tooth)                           # graphite skips on the paper tooth
        e = page_edge(f)
        if e is None:
            base = paper
        else:
            m = (xx < e).astype(np.float32)
            shadow = np.clip(1 - (xx - e) / 26, 0, 1) * (xx >= e) * 0.45
            base = paper * m[..., None] + desk * (1 - m[..., None]) * (1 - shadow[..., None])
        img = base * (1 - a[..., None]) + graphite * a[..., None]
        im = Image.fromarray(img.clip(0, 255).astype(np.uint8))
        post_caption(im, cap)
        return im

    return dict(P=P, frame=frame, nf=nf, dur=dur, sheet=[0, one // 2, edge0 + int(0.5 * FPS), nf - 1],
                meta=dict(look="notebook", loops=loops, lines_per_cycle=lines_per_cycle, page_edge_s=edge_s, caption=cap))


# ---------------------------------------------------------------- sp12 darken, and the sunrise grade
def darken_curve(t, dur, start=1.2, floor=0.22):
    """Brightness multiplier at time t: 1 until `start`, then an eased fall to `floor` by the end."""
    if t <= start:
        return 1.0
    k = min(1.0, (t - start) / max(1e-6, dur - start - 0.4))
    k = k * k * (3 - 2 * k)
    return 1 - (1 - floor) * k


def darken_grade(rgb, t, dur, start=1.2, floor=0.22, eye=(0.5, 0.42), outside=0.06):
    """Slow darken for sp12. Overall gain falls from 1 to `floor`, the frame cools, and an almond-shaped
    opening (an eyelid, wide and soft at first) closes in on `eye` (x, y as a share of the frame), with
    everything outside it falling to `outside`. On n506 the end frame has a pale vertical slit between the
    two towers at about (0.5, 0.42), so the almond plus that slit reads as a cat's eye looking back."""
    k = (1 - darken_curve(t, dur, start, 0.0))      # 0 -> 1 over the clip
    h, w = rgb.shape[:2]
    yy, xx = np.ogrid[0:h, 0:w]
    a = w * (0.5 + 2.5 * (1 - k))                     # half width of the almond: huge at first, ~0.5 W at the end
    hb = h * (0.13 + 0.9 * (1 - k))                   # half height at its middle
    x = (xx - w * eye[0]) / a
    lid = hb * np.clip(1 - x * x, 0, 1) + 1e-3
    r = np.maximum(np.abs(x), np.abs(yy - h * eye[1]) / lid)
    inside = np.clip((1.0 - r) / 0.35, 0, 1)           # soft edge
    gain = (1 - k) + k * (floor * inside + outside * (1 - inside))
    out = rgb.astype(np.float32) * gain[..., None]
    out = out * np.array([1 - 0.12 * k, 1 - 0.05 * k, 1.0], np.float32)
    return out.clip(0, 255).astype(np.uint8)


def sunrise_grade(rgb, t, start=0.7, night=0.25):
    """sp01 grade, reusable. t is 0..1 through the clip. Before `start` the frame sits under a mild 2am
    night tint (slightly cooler and dimmer, by `night`); from `start` to 1 it warms to a sunrise: lifted
    golden highlights, orange mids, and a warm glow rising from the bottom of the frame. Takes and returns an
    HxWx3 uint8 array."""
    a = rgb.astype(np.float32) / 255
    h, w = a.shape[:2]
    k = 0.0 if t < start else ((t - start) / (1 - start))
    k = k * k * (3 - 2 * k)
    n = night * (1 - k)
    lum = a.mean(-1, keepdims=True)
    cool = a * (1 - n * 0.35) * np.array([0.9, 0.95, 1.08]) * (1 - n * 0.3) + lum * n * 0.15
    warm = cool * np.array([1 + 0.22 * k, 1 + 0.06 * k, 1 - 0.28 * k])
    yy = np.linspace(0, 1, h)[:, None, None]
    glow = np.clip((yy - 0.35) / 0.65, 0, 1) ** 1.6 * k
    warm = warm + glow * np.array([0.42, 0.2, 0.02]) * (1 - warm * 0.5)
    warm = warm + (warm > 0.6) * k * 0.08 * np.array([1.0, 0.85, 0.4])
    # sky wash: the frame's own light re-tinted pink at the top to gold at the bottom, like a sunrise sky
    sky = np.array([1.0, 0.5, 0.42]) * (1 - yy) + np.array([1.0, 0.8, 0.35]) * yy
    lift = 0.25 + 0.95 * warm.mean(-1, keepdims=True)
    warm = warm * (1 - 0.45 * k) + (lift * sky) * 0.45 * k
    return (warm.clip(0, 1) * 255).astype(np.uint8)


def track(P, f, px, nf=None):
    """Where a fixed point of the plane sits in output frame f, as a share of (W, H)."""
    x = P.x_of(f, nf)
    c, u, _ = P._at(x, W)
    d = (px - c) / u
    return 0.5 + d.real / W, 0.5 + d.imag / H


def at_px(P, f, fx, fy, nf=None):
    """The point of the plane under output pixel (fx*W, fy*H) of frame f."""
    x = P.x_of(f, nf)
    c, u, _ = P._at(x, W)
    return c + complex((fx - 0.5) * W, (fy - 0.5) * H) * u


def darken_render(vid, spec, duration_s=None, preview=False, cap=None, cap2="it saw you", cap2_at=6.0, floor=0.45,
                  eye_x=0.365, eye_y=0.39):
    """sp12. The twin's zoom at its own palette, graded with darken_grade. Caption swaps to `cap2` at
    `cap2_at` s. The second-to-last frame is a one-frame brightness pulse; the last frame is dark, and the
    loop cuts back to the bright frame one."""
    dur = float(duration_s or spec["duration_s"])
    P = Path(spec, dur)
    lut = zoom.build_lut(spec["palette"], spec.get("saturation", 1.0), spec.get("hue_shift", 0.0))
    nf = P.nf
    cap = cap or "something down there is awake"
    pulse = nf - 2
    eye_pt = at_px(P, nf - 1, eye_x, eye_y)          # the pale slit between the towers in the twin's end frame

    def frame(f):
        t = f / FPS
        nu = ss_field(P, f, 1.5)
        rgb = np.asarray(down(P.colour(nu, lut)))
        if f == pulse:
            g = np.clip(rgb.astype(np.float32) * 1.6 + 25, 0, 255).astype(np.uint8)
        else:
            g = darken_grade(rgb, t, dur, floor=floor, eye=track(P, f, eye_pt))
        im = Image.fromarray(g)
        post_caption(im, cap if t < cap2_at else cap2)
        return im

    return dict(P=P, frame=frame, nf=nf, dur=dur, sheet=[0, int(cap2_at * FPS) + 3, pulse, nf - 1],
                meta=dict(look="darken", darken_floor=floor, eye_point=[eye_pt.real, eye_pt.imag], caption=cap, caption2=cap2, caption2_at_s=cap2_at,
                          pulse_frame=pulse))


# ---------------------------------------------------------------- output
BANNED_AUDIO = set(zoom.BANNED_STYLES)   # Jayce, 2026-11-28: arp, then pulse, pad and sfx are out; riser replaces them


def audio_for(vid, spec, dur, style=None, depth=None):
    """Synth bed for the clip, from the twin's sound knobs. `style` overrides the twin's audio_style; a banned
    style falls back to riser. `depth` (doublings over the clip) sets the riser's climb like zoom.render does."""
    wav = os.path.join(OUT, f"{vid}.wav")
    style = style or spec.get("audio_style", "riser")
    if style in BANNED_AUDIO:
        style = "riser"
    rate = (depth / dur / 3.5) if depth else 1.0
    bpm = zoom.make_audio(wav, dur, spec.get("pitch_semitones", 0.0), rate, style, spec.get("bpm", 120))
    # zoom.make_audio peaks at -3 dBFS; AAC overshoot on the pulse kick can take that past -1 dBFS, so sit at -6
    import wave as _w
    with _w.open(wav) as r:
        prm, pcm = r.getparams(), np.frombuffer(r.readframes(r.getnframes()), np.int16).astype(np.float32)
    pcm = pcm / max(np.abs(pcm).max(), 1) * 0.5 * 32767
    with _w.open(wav, "w") as w_:
        w_.setparams(prm); w_.writeframes(pcm.astype(np.int16).tobytes())
    return wav, bpm


def peak_dbfs(path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "f32le", "-"], capture_output=True).stdout
    pk = float(np.abs(np.frombuffer(raw, np.float32)).max()) if raw else 0.0
    return 20 * math.log10(max(pk, 1e-9))


def remux_audio(vid, spec, dur, style=None, depth=None):
    """Rebuild the audio of out/hq/<vid>.mp4 from the synth (video stream copied untouched)."""
    path = f"{OUT}/hq/{vid}.mp4"
    wav, _ = audio_for(vid, spec, dur, style, depth)
    tmp = path + ".tmp.mp4"
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                           "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", tmp])
    os.replace(tmp, path)
    os.remove(wav)
    return peak_dbfs(path)


def encode(vid, job, spec, style=None, hygiene=False):
    """hygiene: loop file hygiene (notes/loops.md 1) through loop.make_loop_audio: 48 kHz, exactly 1600
    samples per frame, no fades, the waveform wraps continuously, no -shortest."""
    os.makedirs(f"{OUT}/hq", exist_ok=True)
    depth = job["P"].g["D"] * job["dur"] / job["P"].dur
    if hygiene:
        st = style or spec.get("audio_style", "riser")
        st = "riser" if st in BANNED_AUDIO else st
        wav = os.path.join(OUT, f"{vid}.wav")
        bpm, _, _ = seamloop.make_loop_audio(wav, dict(spec, audio_style=st, duration_s=job["nf"] / FPS), job["nf"],
                                             depth / job["dur"] / 3.5)
        aargs = seamloop.ffmpeg_audio_args(dict(spec, loop_hygiene=True, loop="exact"))
    else:
        wav, bpm = audio_for(vid, spec, job["dur"], style, depth)
        aargs = ["-c:a", "aac", "-b:a", "128k", "-shortest"]
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", wav, "-map", "0:v", "-map", "1:a",
           "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-maxrate", "12M", "-bufsize", "24M",
           "-pix_fmt", "yuv420p", *aargs, "-movflags", "+faststart", f"{OUT}/hq/{vid}.mp4"]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    for f in range(job["nf"]):
        im = job["frame"](f)
        ff.stdin.write(np.asarray(im.convert("RGB"), np.uint8).tobytes())
        if f in (0, job["nf"] // 2, job["nf"] - 1):
            im.save(f"{OUT}/{vid}_f{f:03d}.jpg", quality=85)
        if f % 30 == 0:
            print(vid, f, "/", job["nf"], round(time.time() - t0), "s", flush=True)
    ff.stdin.close(); ff.wait()
    os.replace(wav, wav + ".done") if False else os.remove(wav)
    return bpm, round(time.time() - t0, 1)


def sheet(vid, job, picks=(0.0, 0.5, 0.92)):
    """3-frame preview sheet (frame one, middle, payoff), half size, into rendered/previews/looks/."""
    os.makedirs(PREV, exist_ok=True)
    idx = job.get("sheet") or [min(job["nf"] - 1, int(p * job["nf"])) for p in picks]
    ims = [job["frame"](i) for i in idx]
    sw, sh = W // 2, H // 2
    sh_im = Image.new("RGB", (sw * len(ims) + 12 * (len(ims) - 1), sh + 56), (18, 18, 18))
    d = ImageDraw.Draw(sh_im)
    lab = ImageFont.truetype(MONO, 30)
    for k, (i, im) in enumerate(zip(idx, ims)):
        x = k * (sw + 12)
        sh_im.paste(im.resize((sw, sh), Image.LANCZOS), (x, 56))
        d.text((x + 8, 12), f"{vid}  t={i / FPS:.2f}s  f{i}", font=lab, fill=(230, 230, 230))
    p = os.path.join(PREV, f"{vid}_preview.jpg")
    sh_im.save(p, quality=88)
    print("sheet", p, flush=True)
    return p


def flags_sheet(twin="y305", duration_s=9):
    """Every shortlisted country's frame one and payoff frame on one sheet, so the lead can pick three."""
    spec = load_spec(twin)
    sw, sh = W // 4, H // 4
    im = Image.new("RGB", (len(SHORTLIST) * (sw + 8), 2 * sh + 50), (18, 18, 18))
    d = ImageDraw.Draw(im)
    lab = ImageFont.truetype(MONO, 22)
    for k, c in enumerate(SHORTLIST):
        job = flag_render("sp08", spec, country=c, duration_s=duration_s)
        x = k * (sw + 8)
        im.paste(job["frame"](0).resize((sw, sh), Image.LANCZOS), (x, 40))
        im.paste(job["frame"](job["nf"] - 1).resize((sw, sh), Image.LANCZOS), (x, 50 + sh))
        d.text((x + 6, 8), c, font=lab, fill=(230, 230, 230))
    p = os.path.join(PREV, "sp08_flags_shortlist.jpg")
    im.save(p, quality=86)
    print("sheet", p)


def sunrise_sheet(twin="z102", n=4):
    """sp01 grade demo: the twin's colours at t = 0, 0.6, 0.85, 1 through sunrise_grade."""
    spec = load_spec(twin)
    P = Path(spec)
    lut = zoom.build_lut(spec["palette"], spec.get("saturation", 1.0), spec.get("hue_shift", 0.0))
    ts = [0.0, 0.6, 0.85, 1.0]
    sw, sh = W // 3, H // 3
    im = Image.new("RGB", (len(ts) * (sw + 8), sh + 40), (18, 18, 18))
    d = ImageDraw.Draw(im)
    for k, t in enumerate(ts):
        f = min(P.nf - 1, int(t * P.nf))
        rgb = P.colour(P.field(f, sw, sh, region_w=W), lut)
        im.paste(Image.fromarray(sunrise_grade(rgb, t)), (k * (sw + 8), 40))
        d.text((k * (sw + 8) + 6, 8), f"t={t}", font=ImageFont.truetype(MONO, 22), fill=(230, 230, 230))
    p = os.path.join(PREV, "sp01_sunrise_grade.jpg")
    im.save(p, quality=86)
    print("sheet", p)


LOOKS = {"flag": flag_render, "ascii": ascii_render, "notebook": notebook_render, "darken": darken_render}


def parse_kv(args):
    kv = {}
    for a in args:
        k, v = a.split("=", 1)
        try:
            v = int(v)
        except ValueError:
            try:
                v = float(v)
            except ValueError:
                pass
        kv[k] = v
    return kv


def run(look, vid, twin, preview=False, audio_style=None, twin_overrides=None, hygiene=False, **kv):
    """twin_overrides: keys laid over the twin's spec before the path is built (pin_target to keep the twin's
    logged mini set, seam_ease / loop_hygiene for the loop variant). hygiene: loop-hygiene audio."""
    spec = dict(load_spec(twin), **(twin_overrides or {}))
    job = LOOKS[look](vid, spec, **kv)
    if preview:
        return sheet(vid, job)
    bpm, secs = encode(vid, job, spec, audio_style, hygiene)
    m = dict(spec)
    m.update(job["meta"])
    m.update(loop_hygiene=bool(hygiene), twin_overrides=twin_overrides or {})
    st = audio_style or spec.get("audio_style", "riser")
    m.update(id=vid, twin_of=spec["id"], raw=spec["id"], duration_s=round(job["dur"], 3), resolution="1080x1920",
             audio_bpm=bpm, render_s=secs, fps=FPS, audio_style="riser" if st in BANNED_AUDIO else st)
    m.pop("frame_zoom_log10", None)
    json.dump(m, open(f"{OUT}/{vid}.json", "w"), indent=1)
    print("done", vid, job["dur"], "s", secs, "s render", flush=True)
    return m


if __name__ == "__main__":
    if sys.argv[1:2] == ["remux_audio"]:            # remux_audio <id>: rebuild audio from specs/<id>.json
        for v in sys.argv[2:]:
            sp = json.load(open(os.path.join(ROOT, "specs", f"{v}.json")))
            m = json.load(open(f"{OUT}/{v}.json"))
            tw = load_spec(sp["twin"])
            depth = Path(tw).g["D"] * sp.get("params", {}).get("loops", 1)
            print(v, round(remux_audio(v, tw, m["duration_s"], sp.get("audio_style"), depth), 2), "dBFS")
        raise SystemExit
    a = [x for x in sys.argv[1:] if x != "--preview"]
    pv = "--preview" in sys.argv
    if not a:
        raise SystemExit(__doc__)
    if a[0].endswith(".json"):                       # a look spec: {"id", "look", "twin", "params"}
        sp = json.load(open(a[0]))
        run(sp["look"], sp["id"], sp["twin"], preview=pv, audio_style=sp.get("audio_style"),
            twin_overrides=sp.get("twin_overrides"), hygiene=sp.get("loop_hygiene", False), **sp.get("params", {}))
        raise SystemExit
    if a[0] in ("flags_sheet", "sunrise_sheet"):
        globals()[a[0]]()
        raise SystemExit
    run(a[0], a[1], a[2], preview=pv, **parse_kv(a[3:]))
