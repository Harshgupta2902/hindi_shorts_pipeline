#!/usr/bin/env python3
"""Creates channel icon (800x800) and banner (2048x1152). Edit the names below and re-run: python branding.py"""
import random
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
import shorts as S

NAME_HI, NAME_EN = "कहानी कोठी", "Kahani Kothi"
TAGLINE, SUBLINE = "रहस्य | डर | एहसास", "रोज़ 3 नई हिंदी कहानियाँ"
HERE = Path(__file__).parent; FONT = HERE / "fonts/NotoSansDevanagari.ttf"; OUT = HERE / "branding"

def gradient(w, h, top=(12, 14, 45), bot=(75, 45, 115)):
    ys = np.linspace(0, 1, h)[:, None, None]
    return Image.fromarray(np.repeat(np.array(top) * (1 - ys) + np.array(bot) * ys, w, 1).astype(np.uint8)).convert("RGBA")

def stars(d, w, h, n, seed=3, maxy=None):
    r = random.Random(seed)
    for _ in range(n):
        x, y, s = r.randrange(w), r.randrange(maxy or h), r.choice((2, 2, 3, 4)); d.ellipse((x-s, y-s, x+s, y+s), fill=(255, 255, 225, 230))

def mansion(d, x, base, s, lit=(255, 205, 90)):
    dark = (8, 8, 22)
    P = lambda *pts: [(x + px * s, base - py * s) for px, py in pts]
    d.polygon(P((-150, 0), (150, 0), (150, 200), (-150, 200)), fill=dark)
    d.polygon(P((-175, 200), (0, 310), (175, 200)), fill=dark)
    d.polygon(P((-215, 0), (-125, 0), (-125, 270), (-215, 270)), fill=dark)
    d.polygon(P((-232, 270), (-170, 375), (-108, 270)), fill=dark)
    d.polygon(P((125, 0), (205, 0), (205, 230), (125, 230)), fill=dark)
    d.polygon(P((112, 230), (165, 320), (218, 230)), fill=dark)
    d.polygon(P((60, 290), (90, 290), (90, 360), (60, 360)), fill=dark)
    for (a, b) in ((-100, 120), (-40, 120), (40, 120), (100, 120), (-60, 30), (60, 30)):
        d.polygon(P((a - 17, b), (a + 17, b), (a + 17, b + 42), (a - 17, b + 42)), fill=lit)
    for yy in (120, 190):
        d.polygon(P((-188, yy), (-152, yy), (-152, yy + 40), (-188, yy + 40)), fill=lit)
    d.pieslice((x - 30 * s, base - 80 * s, x + 30 * s, base + 80 * s), 180, 360, fill=lit)

def moon(img, cx, cy, r):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
    ld.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(252, 246, 215, 255))
    ld.ellipse((cx - r + r * 0.5, cy - r - r * 0.1, cx + r + r * 0.5, cy + r - r * 0.1), fill=(0, 0, 0, 0))
    img.alpha_composite(layer)

def make_icon():
    img = gradient(800, 800); d = ImageDraw.Draw(img, "RGBA"); stars(d, 800, 800, 60, maxy=420)
    moon(img, 565, 205, 105)
    mansion(d, 395, 610, 0.9); d.rectangle((0, 608, 800, 800), fill=(8, 8, 22))
    f = S.font(80, FONT); d.text((400, 690), NAME_HI, font=f, fill=(255, 224, 120), anchor="mm", language="hi")
    img.convert("RGB").save(OUT / "icon_800x800.png")
    m = Image.new("L", (800, 800), 0); ImageDraw.Draw(m).ellipse((0, 0, 799, 799), fill=255)
    prev = Image.new("RGBA", (800, 800), (255, 255, 255, 0)); prev.paste(img, (0, 0), m); prev.save(OUT / "icon_circle_preview.png")

def make_banner():
    w, h = 2048, 1152; img = gradient(w, h); d = ImageDraw.Draw(img, "RGBA"); stars(d, w, h, 160, seed=9, maxy=800)
    moon(img, 1750, 250, 120)
    mansion(d, 230, 960, 1.5); mansion(d, 1830, 975, 1.2); d.rectangle((0, 955, w, h), fill=(8, 8, 22))
    d.text((1024, 440), NAME_HI, font=S.font(240, FONT), fill=(255, 224, 120), anchor="mm", stroke_width=6, stroke_fill=(0, 0, 0), language="hi")
    d.text((1024, 610), TAGLINE, font=S.font(84, FONT), fill=(255, 255, 255), anchor="mm", language="hi")
    d.text((1024, 720), SUBLINE, font=S.font(64, FONT), fill=(255, 190, 120), anchor="mm", language="hi")
    img.convert("RGB").save(OUT / "banner_2048x1152.png")

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True); make_icon(); make_banner(); print("branding done ->", OUT)
