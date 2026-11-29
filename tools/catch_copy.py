"""Catch the tiny copy: a pause game where the payoff is in the fractal (2026-11-29, Jayce picked this direction).

    .venv/bin/python tools/catch_copy.py [cc01|cc02|cc03] [--preview]

Variants (same game, a different copy and palette each): cc01 the seahorse-valley copy h04 ends on (rainbow), cc02 the
elephant-valley copy from s405 (holiday), cc03 the upright cardioid-edge copy from z104 (ice).

The zoom opens on the whole Mandelbrot set, cruises down seahorse valley, and aims at a real mini copy of the set about
10 billion x deep (the pinned h04 target, period 1177). The copy's outline sits on screen from frame 0 with a size
readout, and the copy glows gold from the first frame it exists as a pixel, so you watch it grow toward the outline (the
zoom slows on the approach), fit it exactly on one frame (100%, a chime), then grow past it while it overflows
the outline (about 250% at the loop point). Jayce, 2026-11-29: it has to show progress toward and past the goal, not just two
frames that differ. Writes out/pause/cc01.mp4, out/pause/cc01.json (catch frame, zoom per frame) and a sheet.
"""
import cmath, json, math, os, subprocess, sys, wave
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "render"))
import zoom, post, extras

KW, KH, OW, OH, FPS = zoom.KW, zoom.KH, zoom.OW, zoom.OH, zoom.FPS
OUT = os.path.join(ROOT, "out", "pause")
# id: (render whose target copy to use, palette, opening centre + width, catch frame width in copy widths). A plain zoom
# keeps the copy at a fixed spot on screen, (copy - opening centre) / opening width off centre, so a copy far from the
# usual opening (-0.75, 3.0) gets an opening nudged toward it, or it ends up under the Shorts buttons on the right.
VARIANTS = {"cc01": ("w101", "rainbow", (-0.75, 3.0), 1.6), "cc02": ("s405", "holiday", (-0.1, 3.6), 2.0),
            "cc03": ("z104", "ice", (-0.75, 3.0), 1.3)}     # z106's copy was a lumpy distorted one; z104's stands upright
VID = next((a for a in sys.argv[1:] if a in VARIANTS), "cc01")
N, FB = 262, 230                                # 8.7 s; the catch lands on frame FB, then about 1 s of overshoot
GOLD = np.array([255, 196, 70], np.float32)

_src, PALETTE, (_c0, _w0), CATCH = VARIANTS[VID]
zoom.OPEN["mandelbrot"] = (complex(_c0, 0), _w0)
_m = json.load(open(os.path.join(ROOT, "rendered", f"{_src}.json")))
PERIOD = int(_m["target_period"])
NUC = zoom.nucleus(complex(*_m["target"]), PERIOD, 0)
S = zoom.mandel_size(NUC, PERIOD)
MC, MW = NUC - 0.75 * S, 2.5 * abs(S)           # mini's middle and width (the set spans c in [-2, 0.5])
# zoom straight at the copy so it grows evenly into its outline; stop at 2.5x the fit (this copy is a distorted one,
# so aiming at its "seahorse valley" by the usual c -> nuc + s*c map lands inside it and the tail goes flat gold)
SPEC = dict(id=VID, set="mandelbrot", loop="plain", center=[MC.real, MC.imag],
            end_width=CATCH * MW / 2.5, maxiter=12000, palette=PALETTE, color_density=0.09, audio_style="riser")


def schedule(D):
    """Doublings per frame: steady cruise, slowing to about 0.08 around the catch so the copy visibly grows into the
    outline (about 6% bigger per frame: only the catch frame reads 100%), then easing back up into the tail."""
    xf = math.log2(zoom.OPEN["mandelbrot"][1] / (CATCH * MW))   # the whole copy in view, 50-60% of the width
    f = np.arange(N)
    bump = -0.07 * np.exp(-((f - FB) / 22.0) ** 2)
    pre = (xf - bump[:FB].sum()) / FB
    post_ = (D - xf - bump[FB:].sum()) / (N - FB)
    v = np.where(f < FB, pre, post_) + bump
    x = np.concatenate([[0], np.cumsum(v)])[:N]
    return x, xf


def keyframe_images(g, lut):
    cache = os.path.join(OUT, f"{VID}_keys")
    if os.path.isdir(cache) and len(os.listdir(cache)) == g["nk"]:
        return [Image.open(os.path.join(cache, f"{k:02d}.png")).convert("RGB") for k in range(g["nk"])]
    os.makedirs(cache, exist_ok=True)
    nus = zoom.keyframes(g)
    nk, L, P, C0 = g["nk"], g["L"], g["P"], g["C0"]
    u0 = g["W0"] / KW
    a = (np.arange(KW) - KW / 2)[None, :]
    b = (np.arange(KH) - KH / 2)[:, None]
    imgs = []
    for k, nu in enumerate(nus):
        rgb = zoom.colorize(nu, lut, 0.09, 0.0).astype(np.float32)
        sk = cmath.exp(L * k / (nk - 1))
        ck, u = P + (C0 - P) * sk, u0 * sk
        c = ck + u * (a + 1j * b)
        r = np.abs(c - MC) / MW
        lab, n = ndimage.label((nu < 0) & (r < 0.7))
        m = (lab == np.bincount(lab.ravel())[1:].argmax() + 1).astype(np.float32) if n else np.zeros_like(r, np.float32)
        if m.any():
            # the copy itself: gold, brighter toward its middle; then a halo so it reads even as a few pixels
            shade = np.clip(1.15 - 0.6 * r, 0.6, 1.15)[..., None]
            rgb = rgb * (1 - m[..., None]) + np.clip(GOLD * shade, 0, 255) * m[..., None]
            px = MW / abs(u)
            rad = min(max(10.0, 0.08 * px), 36.0)
            halo = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(rad)), np.float32) / 255
            halo = np.clip(halo * (3.0 if px > 40 else 6.0), 0, 1)[..., None] * (1 - m[..., None])
            rgb = rgb + halo * (GOLD - rgb) * 0.75 * min(1.0, 400 / px)
        imgs.append(Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)))
        imgs[-1].save(os.path.join(cache, f"{k:02d}.png"))
    return imgs


def target(g, xf):
    """The copy's outline as it will look on the catch frame, at output size: a thin glowing ring plus a dark slot."""
    sk = 2.0 ** -xf
    ck, u = g["P"] + (g["C0"] - g["P"]) * sk, g["W0"] / OW * sk
    nu = zoom.escape(ck.real, ck.imag, u, 0.0, OW, OH, 12000, 0, 0.0, 0.0)
    a = (np.arange(OW) - OW / 2)[None, :]
    b = (np.arange(OH) - OH / 2)[:, None]
    lab, _ = ndimage.label((nu < 0) & (np.abs(ck + u * (a + 1j * b) - MC) / MW < 0.7))
    m = lab == np.bincount(lab.ravel())[1:].argmax() + 1      # the copy itself, not the specks around it
    M = Image.fromarray((m * 255).astype(np.uint8))
    ring = np.asarray(M.filter(ImageFilter.MaxFilter(7)), np.float32) - np.asarray(M.filter(ImageFilter.MinFilter(3)), np.float32)
    ring = np.clip(ring, 0, 255) / 255
    glow = np.asarray(Image.fromarray((ring * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(7)), np.float32) / 255
    box = M.getbbox()
    return ring[..., None], np.clip(glow * 2.2, 0, 1)[..., None], m[..., None].astype(np.float32), box


def overlay(fr, f, ratio, tgt):
    """Outline + size readout. Before the catch the outline is white; on the catch it flashes gold; after, it fades."""
    ring, glow, slot, box = tgt
    a = np.asarray(fr, np.float32)
    if f < FB:
        k, col = 1.0, np.array([255, 255, 255], np.float32)
        a = a * (1 - 0.35 * slot * (1 - min(ratio, 1.0) ** 4))     # dark slot, fills in as the copy arrives
    elif f == FB:
        k, col = 1.0, GOLD
    else:
        k, col = max(0.0, 1 - (f - FB) / 24), np.array([255, 255, 255], np.float32)
    w = 1.6 if f == FB else 1.0
    a = a + k * glow * 0.55 * w * (col - a)
    a = a * (1 - k * ring) + k * ring * col
    fr = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    p = 100 * ratio
    pct = "100%" if f == FB else f"{p:.0f}%" if p >= 10 else f"{p:.1f}%" if p >= 1 else f"{p:.{1 - math.floor(math.log10(p))}f}%"
    if pct == "100%" and f != FB:
        pct = "99%" if ratio < 1 else "101%"
    post.draw_caption(fr, "pause at exactly 100%", y=0.08)
    d = ImageDraw.Draw(fr)
    fnt = post.font("sans", 120 if f == FB else 104, 800)
    tw = d.textlength(pct, font=fnt)
    cx = (box[0] + box[2]) / 2
    fill = tuple(int(v) for v in GOLD) if f == FB else (255, 255, 255)
    d.text((cx - tw / 2, min(box[3] + 40, 1380)), pct, font=fnt, fill=fill, stroke_width=8, stroke_fill=(0, 0, 0))
    return fr


def audio(path, D):
    n = N * 44100 // FPS
    zoom.make_audio(path, N / FPS, 0.0, D / (N / FPS) / 3.5, "riser", n=n, seamless=True)
    w = wave.open(path); ch, sw = w.getnchannels(), w.getsampwidth(); raw = w.readframes(w.getnframes()); w.close()
    x = np.frombuffer(raw, np.int16).reshape(-1, ch).astype(np.float32) / 32768
    sting = extras.cue_sting_land() * 10 ** (-5 / 20)
    s0 = FB * 44100 // FPS - 300                                   # the tick lands on the catch frame
    e = min(len(x), s0 + len(sting))
    x[s0:e] += sting[:e - s0, None]
    x /= max(1.0, np.abs(x).max() / 0.97)
    w = wave.open(path, "wb"); w.setnchannels(ch); w.setsampwidth(sw); w.setframerate(44100)
    w.writeframes((x * 32767).astype(np.int16).tobytes()); w.close()


def main(preview=False):
    os.makedirs(OUT, exist_ok=True)
    g = zoom.geometry(SPEC)
    D, nk, L, P, C0 = g["D"], g["nk"], g["L"], g["P"], g["C0"]
    x, xf = schedule(D)
    lut = zoom.build_lut(PALETTE)
    if preview:
        print("D", round(D, 2), "nk", nk, "catch at", round(xf, 2), "doublings, keyframe", round(xf / D * (nk - 1), 2))
        return
    kimgs = keyframe_images(g, lut)
    tgt = target(g, xf)
    print("outline box", tgt[3], flush=True)
    u0 = g["W0"] / KW
    off0 = (C0 - P) / u0
    e = 48
    ramp = np.minimum(np.arange(KW), np.arange(KW)[::-1])[None, :]
    rampy = np.minimum(np.arange(KH), np.arange(KH)[::-1])[:, None]
    mask_src = Image.fromarray((np.clip(np.minimum(ramp, rampy) / e, 0, 1) * 255).astype(np.uint8))

    def warp(img, r, resample):
        o = off0 * (r - 1)
        a, b, d, e2 = r.real, -r.imag, r.imag, r.real
        cx = KW / 2 + o.real - a * KW / 2 - b * KH / 2
        cy = KH / 2 + o.imag - d * KW / 2 - e2 * KH / 2
        return img.transform((KW, KH), Image.AFFINE, (a, b, cx, d, e2, cy), resample=resample)

    wav = f"{OUT}/{VID}.wav"
    audio(wav, D)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}",
                           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "16",
                           "-maxrate", "16M", "-bufsize", "32M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                           "-movflags", "+faststart", f"{OUT}/{VID}.mp4"], stdin=subprocess.PIPE)
    sheet, zl = [], []
    for f in range(N):
        kf = x[f] / D * (nk - 1)
        k = min(int(kf), nk - 2)
        zl.append(round(x[f] * math.log10(2), 4))
        r = cmath.exp(L * (kf - k) / (nk - 1))
        r2 = cmath.exp(L * (kf - k - 1) / (nk - 1))
        fr = warp(kimgs[k], r, Image.BICUBIC)
        fr.paste(warp(kimgs[k + 1], r2, Image.BILINEAR), (0, 0), warp(mask_src, r2, Image.BILINEAR))
        fr = overlay(fr.resize((OW, OH), Image.LANCZOS), f, 2.0 ** (x[f] - xf), tgt)
        ff.stdin.write(fr.convert("RGB").tobytes())
        if f in (0, 120, FB - 12, FB - 1, FB, FB + 1, FB + 3, N - 1):
            sheet.append(fr.resize((270, 480)))
    ff.stdin.close(); ff.wait()
    os.remove(wav)
    s = Image.new("RGB", (270 * len(sheet), 480))
    for i, im in enumerate(sheet):
        s.paste(im, (270 * i, 0))
    s.save(f"{OUT}/{VID}_sheet.jpg", quality=88)
    json.dump(dict(SPEC, catch_frame=FB, catch_doublings=round(xf, 3), zoom_factor=float(f"{2 ** D:.3g}"),
                   mini=[NUC.real, NUC.imag, PERIOD], frame_zoom_log10=zl, duration_s=N / FPS),
              open(f"{OUT}/{VID}.json", "w"), indent=1)
    print("done", VID, f"{2 ** xf:.3g}x at frame {FB}")


if __name__ == "__main__":
    main("--preview" in sys.argv)
