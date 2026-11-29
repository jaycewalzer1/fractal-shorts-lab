"""Round 3 HUD: our own line-art layout for the block-survival and arena-survival fractal worlds.

Thin white lines, JetBrains Mono numbers (render/fonts, OFL), a dark stroke so it reads on sky and on blocks.
Nothing here copies a game's HUD: no icon rows, no hotbar, no game font. Everything stays inside the Shorts safe
area (x 48..928, y 134..1497 on 1080x1920), checked per draw.

spec "hud_items": list of dicts, each with "type":
  left       keys [[t, n], ...]                 "12 left" counter, top left
  countdown  t0, t1, from                       a big centred number counting down from `from` to 0 over [t0, t1],
                                                with a ring that empties; at 0 it shows `go_text` for 0.6 s
  zone       keys [[t, seconds_left]], center, map_r, world_r   "zone 0:09" with a small line-art minimap:
                                                the zone circle shrinking and the player dot, top right
  feed       events [[t, text], ...], hold      a small line that slides in under the counters (kill feed style)
  day        day, clock_keys [[t, minutes]]     "day 01" and a 24 h clock
  bars       hp [[t, v]], food [[t, v]]         two thin outline bars, labelled "hp" and "food"
  ylevel     keys [[t, y]]                      "y  64" read-out with a little vertical ruler
  timer      t0, (stop_at)                      a run timer 00:00.000, top right
  jumps      keys [[t, n]], of                  "jump 07/12"
  text       text, at [x, y], size, (visible [t0, t1])   any small mono label
"""
import os, sys, math
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import post

OW, OH = 1080, 1920
SAFE = (48, int(OH * 0.07), int(OW * 0.86), int(OH * 0.78))
WHITE = (255, 255, 255)
INK = (0, 0, 0)


def kv(keys, t, step=False):
    if step:
        v = keys[0][1]
        for k in keys:
            if t >= k[0]:
                v = k[1]
        return v
    return float(np.interp(t, [k[0] for k in keys], [k[1] for k in keys]))


class Hud:
    def __init__(self, spec):
        self.spec = spec
        self.items = spec.get("hud_items", [])
        self.f = {}
        self.boxes = []

    def F(self, size, weight=500):
        k = (size, weight)
        if k not in self.f:
            self.f[k] = post.font("mono", size, weight)
        return self.f[k]

    def txt(self, d, xy, s, size, weight=500, anchor="la", fill=WHITE, stroke=3):
        d.text(xy, s, font=self.F(size, weight), fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=INK)
        b = d.textbbox(xy, s, font=self.F(size, weight), anchor=anchor, stroke_width=stroke)
        self.boxes.append(b)
        return b

    def line(self, d, pts, w=3):
        d.line(pts, fill=INK, width=w + 4)
        d.line(pts, fill=WHITE, width=w)

    def rect(self, d, box, w=3, fill=None):
        d.rectangle(box, outline=INK, width=w + 4)
        d.rectangle(box, outline=WHITE, width=w, fill=fill)
        self.boxes.append(box)

    def draw(self, img, t, state):
        self.boxes = []
        d = ImageDraw.Draw(img)
        x0, y0 = 64, 150
        ytop = y0
        for it in self.items:
            ty = it["type"]
            if it.get("visible") and not (it["visible"][0] <= t < it["visible"][1]):
                continue
            if ty == "left":
                n = int(kv(it["keys"], t, step=True))
                if it.get("prefix"):                       # e.g. "arena 03": label before the number
                    b0 = self.txt(d, (x0, ytop + 40), it["prefix"], 36, 500)
                    b = self.txt(d, (b0[2] + 14, ytop), f"{n:02d}", 92, 600)
                else:
                    b = self.txt(d, (x0, ytop), f"{n:02d}", 92, 600)
                    self.txt(d, (b[2] + 14, b[3] - 8), it.get("label", "left"), 36, 500, anchor="ld")
                ytop = b[3] + 18
            elif ty == "day":
                b = self.txt(d, (x0, ytop), f"day {int(it['day']):02d}", 64, 600)
                if it.get("clock_keys"):
                    mins = kv(it["clock_keys"], t) % 1440
                    self.txt(d, (b[2] + 22, b[3] - 6), f"{int(mins // 60):02d}:{int(mins % 60):02d}", 40, 500, anchor="ld")
                ytop = b[3] + 18
            elif ty == "bars":
                for lab in ("hp", "food"):
                    if lab not in it:
                        continue
                    v = float(np.clip(kv(it[lab], t), 0, 1))
                    self.txt(d, (x0, ytop + 4), lab, 30, 500)
                    bx = x0 + 96
                    self.rect(d, (bx, ytop + 6, bx + 330, ytop + 32), w=3)
                    if v > 0:
                        d.rectangle((bx + 6, ytop + 12, bx + 6 + int(318 * v), ytop + 26), fill=WHITE)
                    for k in range(1, 10):                         # tick marks every 10%
                        xx = bx + 6 + int(318 * k / 10)
                        d.line([(xx, ytop + 30), (xx, ytop + 36)], fill=WHITE, width=2)
                    ytop += 50
                ytop += 6
            elif ty == "ylevel":
                y = kv(it["keys"], t)
                b = self.txt(d, (x0, ytop), "y", 36, 500)
                b2 = self.txt(d, (x0 + 40, ytop - 14), f"{int(round(y)):4d}", 72, 600)
                ytop = b2[3] + 18
            elif ty == "jumps":
                n = int(kv(it["keys"], t, step=True))
                b = self.txt(d, (x0, ytop), "jump", 36, 500, anchor="la")
                b2 = self.txt(d, (b[2] + 16, ytop - 22), f"{n:02d}/{int(it['of']):02d}", 72, 600)
                ytop = b2[3] + 18
            elif ty == "feed":
                hold = it.get("hold", 2.2)
                yy = ytop + 4
                for et, text in it["events"]:
                    if et <= t < et + hold:
                        a = min(1.0, (t - et) / 0.18)
                        off = int((1 - a) * 40)
                        b = self.txt(d, (x0 + off, yy), text, 44, 600)
                        self.line(d, [(x0 - 14 + off, b[1] + 4), (x0 - 14 + off, b[3] - 2)], w=3)
                        yy = b[3] + 10
                ytop = max(ytop, yy)
            elif ty == "zone":
                secs = max(0.0, kv(it["keys"], t))
                mx1 = SAFE[2] - 30
                r = it.get("map_r", 92)
                cx, cy = mx1 - r, y0 + r + 8
                # minimap: outer arena circle, zone circle, player dot, all line art
                d.ellipse((cx - r - 2, cy - r - 2, cx + r + 2, cy + r + 2), outline=INK, width=6)
                d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=WHITE, width=2)
                z = state.get("zone")
                wr = it.get("world_r", 120.0)
                c = it["center"]
                if z:
                    zr = r * z["R"] / wr
                    d.ellipse((cx - zr, cy - zr, cx + zr, cy + zr), outline=(120, 190, 255), width=4)
                    p = state["cam"]
                    px, py = cx + r * (p[0] - c[0]) / wr, cy + r * (p[2] - c[1]) / wr
                    d.ellipse((px - 8, py - 8, px + 8, py + 8), fill=WHITE, outline=INK, width=2)
                self.boxes.append((cx - r, cy - r, cx + r, cy + r))
                lab = it.get("label", "zone")
                self.txt(d, (cx, cy + r + 14), f"{lab} {int(secs // 60)}:{int(secs % 60):02d}", 40, 600, anchor="ma")
            elif ty == "timer":
                tt = max(0.0, min(t, it.get("stop_at", 1e9)) - it.get("t0", 0.0))
                s = f"{int(tt // 60):02d}:{tt % 60:06.3f}"
                self.txt(d, (SAFE[2] - 30, y0), s, 58, 600, anchor="ra")
            elif ty == "countdown":
                t0, t1, n0 = it["t0"], it["t1"], it.get("from", 10)
                if t0 <= t < t1:
                    left = n0 * (t1 - t) / (t1 - t0)
                    n = int(math.ceil(left - 1e-6))
                    cx, cy = OW // 2 - 40, int(OH * it.get("y", 0.47))
                    R = 150
                    frac = left - math.floor(left)
                    d.ellipse((cx - R - 3, cy - R - 3, cx + R + 3, cy + R + 3), outline=INK, width=10)
                    d.ellipse((cx - R, cy - R, cx + R, cy + R), outline=(255, 255, 255), width=3)
                    d.arc((cx - R, cy - R, cx + R, cy + R), -90, -90 + 360 * frac, fill=WHITE, width=10)
                    self.txt(d, (cx, cy), f"{n}", 190, 700, anchor="mm", stroke=6)
                    self.boxes.append((cx - R, cy - R, cx + R, cy + R))
                elif t1 <= t < t1 + it.get("go_hold", 0.7) and it.get("go_text"):
                    cx, cy = OW // 2 - 40, int(OH * it.get("y", 0.47))
                    self.txt(d, (cx, cy), it["go_text"], 150, 700, anchor="mm", stroke=6)
            elif ty == "value":                                  # label + keyed number, e.g. "drop  46 m"
                v = kv(it["keys"], t)
                b = self.txt(d, (x0, ytop + 6), it.get("label", ""), 34, 500)
                b2 = self.txt(d, (b[2] + 18, ytop - 8), it.get("fmt", "{:.0f}").format(v), 60, 600)
                if it.get("unit"):
                    self.txt(d, (b2[2] + 8, b2[3] - 6), it["unit"], 34, 500, anchor="ld")
                ytop = b2[3] + 16
            elif ty == "text":
                self.txt(d, tuple(it["at"]), it["text"], it.get("size", 34), it.get("weight", 500), anchor=it.get("anchor", "la"))
        cap = self.spec.get("caption")
        if cap and (not self.spec.get("caption_until") or t < self.spec["caption_until"]):
            post.draw_caption(img, cap, y=self.spec.get("caption_y", 470) / OH)
        for b in self.boxes:
            if not (b[0] >= SAFE[0] - 20 and b[2] <= SAFE[2] and b[1] >= SAFE[1] and b[3] <= SAFE[3]):
                raise SystemExit(f"hud item outside the safe area: {b}")
        return img
