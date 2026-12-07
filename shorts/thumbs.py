#!/usr/bin/env python3
"""Makes thumbnails for a story: python thumbs.py stories\\story1.json   (needs a "thumb" block in the JSON)
Creates thumbnails\\<name>_portrait.png (1080x1920, Shorts/Reels cover) and <name>_landscape.png (1280x720, YouTube Studio)."""
import json, sys, random
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
import shorts as S
import branding as B

HERE = Path(__file__).parent; FONT = HERE / "fonts/NotoSansDevanagari.ttf"; OUT = HERE / "thumbnails"

def fit(text, maxw, size, minsize=60):
    while size > minsize:
        f = S.font(size, FONT)
        if f.getlength(text) <= maxw: return f
        size -= 6
    return S.font(minsize, FONT)

def stroke_text(d, xy, text, f, fill, anchor="ma", sw=16):
    d.text(xy, text, font=f, fill=fill, anchor=anchor, stroke_width=sw, stroke_fill=(0, 0, 0), language="hi")

def chars_of(story, th):
    sc = story["scenes"][0]; chars = sc.get("chars", [{}]); mood = th.get("mood", "scared")
    return sc, chars, mood, th.get("mouth", 5)

def portrait(story):
    th = story["thumb"]; sc, chars, mood, mouth = chars_of(story, th)
    img = S.make_bg(sc.get("theme", "night"), 3).convert("RGBA"); d = ImageDraw.Draw(img, "RGBA")
    S.draw_prop(d, sc.get("prop"), th.get("prop_t", 2.0), sc)
    scale = 1.0 if len(chars) == 1 else 0.72
    for k, ch in enumerate(chars):
        im = S.draw_char(ch, mouth if k == 0 else 0, False, mood if len(chars) == 1 else ch.get("mood", mood))
        im = im.resize((int(600 * scale), int(780 * scale)), Image.LANCZOS); fx = 0.5 if len(chars) == 1 else ch.get("x", 0.5)
        img.alpha_composite(im, (int(S.W * fx - im.width / 2), int(1120 + (1 - scale) * 200)))
    d = ImageDraw.Draw(img, "RGBA")
    pill = S.font(54, FONT); w = pill.getlength(B.NAME_HI) + 70
    d.rounded_rectangle((S.W / 2 - w / 2, 50, S.W / 2 + w / 2, 135), 40, fill=(0, 0, 0, 150)); d.text((S.W / 2, 92), B.NAME_HI, font=pill, fill=(255, 224, 120), anchor="mm", language="hi")
    f1 = fit(th["line1"], 960, 190); f2 = fit(th["line2"], 960, 150)
    stroke_text(d, (S.W / 2, 800), th["line1"], f1, th.get("c1", (255, 225, 77)), sw=18)
    stroke_text(d, (S.W / 2, 800 + int(f1.size * 1.3)), th["line2"], f2, th.get("c2", (255, 255, 255)), sw=16)
    return img.convert("RGB")

def landscape(story):
    th = story["thumb"]; sc, chars, mood, mouth = chars_of(story, th); w, h = 1280, 720
    top, bot, ground, sky = S.THEMES.get(sc.get("theme", "night"), S.THEMES["night"])
    img = B.gradient(w, h, top, bot); d = ImageDraw.Draw(img, "RGBA"); rnd = random.Random(4)
    if sc.get("theme", "night") in ("night", "horror", "dark"): B.stars(d, w, h, 70, maxy=400)
    if sky == "moon": B.moon(img, 1130, 120, 70)
    if sky == "sun": d.ellipse((560, 30, 660, 130), fill=(255, 240, 170, 255))
    for k, shade in enumerate((0.55, 0.8, 1.0)):
        base = 560 + k * 45; pts = [(0, h), (0, base)] + [(x, base - rnd.randrange(20, 80) + k * 10) for x in range(0, w + 80, 80)] + [(w, h)]
        d.polygon(pts, fill=S.lerp(bot, ground, shade) + (255,))
    scale = 0.95 if len(chars) == 1 else 0.62
    for k, ch in enumerate(chars):
        im = S.draw_char(ch, mouth if k == 0 else 0, False, mood if len(chars) == 1 else ch.get("mood", mood))
        im = im.resize((int(600 * scale), int(780 * scale)), Image.LANCZOS)
        x = 690 if len(chars) == 1 else int(640 + ch.get("x", 0.5) * 600 - im.width / 2 - 120)
        img.alpha_composite(im, (x, 120 if len(chars) == 1 else 250))
    if sc.get("prop"):
        cv = Image.new("RGBA", (S.W, S.H), (0, 0, 0, 0)); S.draw_prop(ImageDraw.Draw(cv, "RGBA"), sc["prop"], th.get("prop_t", 2.0), sc); bb = cv.getbbox()
        if bb:
            pr = cv.crop(bb); ph = 190; pr = pr.resize((int(pr.width * ph / pr.height), ph), Image.LANCZOS); img.alpha_composite(pr, (60, 480))
    d = ImageDraw.Draw(img, "RGBA"); pill = S.font(38, FONT); pw = pill.getlength(B.NAME_HI) + 50
    d.rounded_rectangle((50, 28, 50 + pw, 88), 30, fill=(0, 0, 0, 150)); d.text((50 + pw / 2, 58), B.NAME_HI, font=pill, fill=(255, 224, 120), anchor="mm", language="hi")
    f1 = fit(th["line1"], 620, 150); f2 = fit(th["line2"], 620, 120)
    stroke_text(d, (60, 120), th["line1"], f1, th.get("c1", (255, 225, 77)), anchor="la", sw=12)
    stroke_text(d, (60, 120 + int(f1.size * 1.3)), th["line2"], f2, th.get("c2", (255, 255, 255)), anchor="la", sw=12)
    return img.convert("RGB")

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for p in sys.argv[1:]:
        story = json.loads(Path(p).read_text(encoding="utf-8")); name = Path(p).stem
        portrait(story).save(OUT / f"{name}_portrait.png"); landscape(story).save(OUT / f"{name}_landscape.png"); print("thumbnail ->", name)
