#!/usr/bin/env python3
"""Hindi 2D-story Shorts renderer: story JSON -> 1080x1920 MP4 (voice + captions + music).
Usage:  python shorts.py stories/story1.json            (real Hindi voice via edge-tts)
        python shorts.py stories/story1.json --demo     (no internet: placeholder tone voice)
        python shorts.py --check                        (verify tools)

Voice: mood-based rate/pitch/volume + phrase pauses (no SSML tags — Hindi Neural is more reliable this way).
Anim: mood camera, character lean/arms, atmosphere FX, more props, smoother transitions.
"""
import argparse, asyncio, json, math, random, re, subprocess, sys, wave, shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, features

W, H, FPS, SR = 1080, 1920, 30, 44100
HERE = Path(__file__).parent
THEMES = {  # top, bottom, ground, celestial
    "night": ((15, 20, 55), (60, 50, 110), (12, 12, 30), "moon"),
    "dark":  ((10, 8, 20), (35, 20, 50), (6, 5, 12), "none"),
    "warm":  ((255, 170, 90), (255, 220, 150), (120, 70, 50), "sun"),
    "day":   ((90, 170, 255), (200, 235, 255), (70, 140, 80), "sun"),
    "dawn":  ((255, 120, 110), (255, 200, 150), (90, 60, 90), "sun"),
    "horror": ((5, 25, 30), (20, 70, 70), (3, 10, 12), "moon"),
}
# Spoken storytelling feel per mood (applied via edge-tts kwargs, not SSML)
MOOD_VOICE = {
    "neutral": {"rate": "-5%",  "pitch": "+0Hz", "volume": "+0%", "pause": 0.28},
    "scared":  {"rate": "-3%",  "pitch": "+4Hz", "volume": "+6%", "pause": 0.38},
    "sad":     {"rate": "-12%", "pitch": "-6Hz", "volume": "-2%", "pause": 0.48},
    "happy":   {"rate": "-4%",  "pitch": "+3Hz", "volume": "+4%", "pause": 0.26},
    "tense":   {"rate": "-7%",  "pitch": "+2Hz", "volume": "+3%", "pause": 0.40},
    "soft":    {"rate": "-10%", "pitch": "-3Hz", "volume": "-4%", "pause": 0.42},
}
CHORDS = {"mystery": (110, 130.81, 164.81), "horror": (110, 116.54, 155.56),
          "emotional": (130.81, 164.81, 196.0)}

def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, **kw)
    if r.returncode:
        sys.exit("Command failed: " + " ".join(map(str, cmd)) + "\n" + r.stderr.decode(errors="ignore")[-800:])
    return r

def probe(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                      "-of", "csv=p=0", str(path)]).stdout.decode().strip())

def check():
    ok = True
    for t in ("ffmpeg", "ffprobe"):
        f = shutil.which(t)
        print(t, "OK" if f else "MISSING (install ffmpeg and add to PATH)"); ok &= bool(f)
    r = features.check("raqm")
    print("Pillow Hindi text shaping (raqm):", "OK" if r else "MISSING - Hindi conjuncts will look broken")
    if not r:
        print("  Fix: pip install -U pillow ; on Windows also install fribidi.")
    try:
        import edge_tts; print("edge-tts OK")
    except ImportError:
        print("edge-tts MISSING: pip install edge-tts"); ok = False
    print("font:", "OK" if (HERE / "fonts/NotoSansDevanagari.ttf").exists() else "MISSING fonts/NotoSansDevanagari.ttf")
    return ok

# ---------- expressive voice ----------
def split_phrases(text):
    text = re.sub(r"\s+", " ", text.strip())
    parts = re.split(r"(?<=[।!?…])\s*|(?<=[,，،])\s+", text)
    return [p.strip() for p in parts if p and p.strip()] or [text]

def silence_wav(seconds, path):
    n = int(SR * seconds)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(b"\x00\x00" * 2 * n)

def mood_voice(mood, rate_override=None, pitch_override=None):
    v = dict(MOOD_VOICE.get(mood, MOOD_VOICE["neutral"]))
    if rate_override: v["rate"] = rate_override
    if pitch_override: v["pitch"] = pitch_override
    return v

def synth(text, voice, rate, out, demo, mood="neutral", pitch=None):
    """Synthesize with mood pitch/rate and natural pauses between phrases."""
    if demo:
        d = max(1.5, 0.38 * len(text.split()))
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency=170:duration={d}", "-af",
             "tremolo=f=4.5:d=0.95,volume=0.4", str(out)])
        return
    import edge_tts
    v = mood_voice(mood, rate_override=rate, pitch_override=pitch)
    phrases = split_phrases(text)
    tmp = Path(out).parent
    parts = []
    try:
        for i, ph in enumerate(phrases):
            mp3 = tmp / f"_ph_{Path(out).stem}_{i}.mp3"
            asyncio.run(edge_tts.Communicate(
                ph, voice, rate=v["rate"], pitch=v["pitch"], volume=v["volume"]
            ).save(str(mp3)))
            wav = tmp / f"_ph_{Path(out).stem}_{i}.wav"
            run(["ffmpeg", "-y", "-i", str(mp3), "-ar", str(SR), "-ac", "2", str(wav)])
            parts.append(wav)
            if i < len(phrases) - 1:
                pause = v["pause"]
                if ph.endswith(("।", "!", "?", "…")):
                    pause *= 1.2
                elif ph.endswith((",", "，", "،")):
                    pause *= 0.55
                sil = tmp / f"_ph_{Path(out).stem}_{i}_sil.wav"
                silence_wav(pause, sil)
                parts.append(sil)
        # Write combined phrase audio as wav, then encode to requested out (usually mp3 path used as probe source)
        combined = tmp / f"_ph_{Path(out).stem}_all.wav"
        concat_wavs(parts, combined)
        run(["ffmpeg", "-y", "-i", str(combined), "-codec:a", "libmp3lame", "-q:a", "2", str(out)])
        # cleanup phrase temps
        for p in parts:
            p.unlink(missing_ok=True)
        combined.unlink(missing_ok=True)
        for p in tmp.glob(f"_ph_{Path(out).stem}_*.mp3"):
            p.unlink(missing_ok=True)
    except Exception as e:
        # Fallback: single flat take
        try:
            asyncio.run(edge_tts.Communicate(text, voice, rate=rate or "+0%").save(str(out)))
        except Exception as e2:
            sys.exit("VOICE FAILED (internet/firewall/VPN blocking Microsoft speech?): %s / %s\nTip: pip install -U edge-tts" % (e, e2))
    if not Path(out).exists() or Path(out).stat().st_size < 1000:
        sys.exit("VOICE FAILED: empty audio file. Check internet and run 'pip install -U edge-tts'.")

def to_wav(src, dst, pad):
    run(["ffmpeg", "-y", "-i", str(src), "-af", f"apad=pad_dur={pad}", "-ar", str(SR), "-ac", "2", str(dst)])

def concat_wavs(paths, dst):
    with wave.open(str(dst), "wb") as o:
        for i, p in enumerate(paths):
            with wave.open(str(p)) as w:
                if i == 0: o.setparams(w.getparams())
                o.writeframes(w.readframes(w.getnframes()))

def envelope(wav_path, nframes):
    with wave.open(str(wav_path)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, 2).mean(1).astype(np.float32)
    hop = SR // FPS; n = len(a) // hop
    rms = np.sqrt((a[:n * hop].reshape(n, hop) ** 2).mean(1))
    rms = rms / (np.percentile(rms, 95) + 1e-6)
    rms = np.convolve(np.clip(rms, 0, 1), np.ones(3) / 3, mode="same")
    return np.pad(rms, (0, max(0, nframes - n)))[:nframes]

def make_music(kind, dur, music_dir, out):
    files = [p for p in Path(music_dir).glob("*") if p.suffix.lower() in (".mp3", ".wav", ".m4a")] if Path(music_dir).exists() else []
    if files:
        return random.choice(files), True
    f = CHORDS.get(kind, CHORDS["mystery"])
    ins = sum([["-f", "lavfi", "-i", f"sine=frequency={x}:duration={dur}"] for x in f], [])
    run(["ffmpeg", "-y", *ins, "-filter_complex",
         "amix=inputs=3:normalize=0,lowpass=f=500,tremolo=f=0.25:d=0.5,volume=1.2",
         "-ar", str(SR), "-ac", "2", str(out)])
    return out, False

# ---------- drawing ----------
def font(size, path):
    f = ImageFont.truetype(str(path), size)
    try:
        vals = []
        for ax in f.get_variation_axes():
            n = ax["name"].decode() if isinstance(ax["name"], bytes) else str(ax["name"])
            vals.append(min(ax["maximum"], 800) if "weight" in n.lower() else ax["default"])
        f.set_variation_by_axes(vals)
    except Exception:
        pass
    return f

def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

def ease_out_back(t):
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2

def ease_out_cubic(t):
    return 1 - (1 - t) ** 3

def make_bg(theme, seed):
    top, bot, ground, sky = THEMES.get(theme, THEMES["night"])
    ys = np.linspace(0, 1, H)[:, None, None]
    arr = (np.array(top)[None, None, :] * (1 - ys) + np.array(bot)[None, None, :] * ys)
    img = Image.fromarray(np.repeat(arr, W, 1).astype(np.uint8))
    d = ImageDraw.Draw(img); rnd = random.Random(seed)
    if theme in ("night", "horror", "dark"):
        for _ in range(90):
            x, y, r = rnd.randrange(W), rnd.randrange(900), rnd.choice((1, 2, 2, 3, 4))
            bright = rnd.randint(200, 255)
            d.ellipse((x - r, y - r, x + r, y + r), fill=(bright, bright, bright - 20))
    if sky == "moon":
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
        for r, a in ((160, 40), (120, 70), (90, 110)):
            gd.ellipse((840 - r, 280 - r, 840 + r, 280 + r), fill=(250, 245, 215, a))
        img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB"); d = ImageDraw.Draw(img)
        d.ellipse((740, 180, 940, 380), fill=(250, 245, 215))
        d.ellipse((790, 170, 990, 370), fill=top)
    if sky == "sun":
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
        for r, a in ((180, 35), (120, 60), (80, 90)):
            gd.ellipse((240 - r, 330 - r, 240 + r, 330 + r), fill=(255, 230, 150, a))
        img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB"); d = ImageDraw.Draw(img)
        d.ellipse((140, 230, 340, 430), fill=(255, 240, 170))
        if theme in ("dawn", "day", "warm"):
            rays = Image.new("RGBA", (W, H), (0, 0, 0, 0)); rd = ImageDraw.Draw(rays)
            for ang in range(-40, 50, 12):
                a = math.radians(ang)
                rd.line((240, 330, 240 + math.cos(a) * 900, 330 + math.sin(a) * 900),
                        fill=(255, 220, 160, 28), width=18)
            img = Image.alpha_composite(img.convert("RGBA"), rays).convert("RGB"); d = ImageDraw.Draw(img)
    for k, shade in enumerate((0.55, 0.8, 1.0)):
        base = 1250 + k * 90; col = lerp(bot, ground, shade); pts = [(0, H), (0, base)]
        for x in range(0, W + 90, 90):
            pts.append((x, base - rnd.randrange(40, 160) + k * 20))
        pts += [(W, H)]; d.polygon(pts, fill=col)
    if theme in ("night", "dark", "horror", "warm"):
        for _ in range(5):
            bx = rnd.randrange(40, W - 120); bw = rnd.randrange(70, 140); bh = rnd.randrange(120, 280)
            by = 1180 + rnd.randrange(0, 40); col = lerp(ground, (0, 0, 0), 0.35)
            d.rectangle((bx, by - bh, bx + bw, by + 40), fill=col)
            if theme != "horror" and rnd.random() > 0.4:
                for wy in range(by - bh + 20, by - 20, 36):
                    for wx in range(bx + 12, bx + bw - 12, 28):
                        if rnd.random() > 0.55:
                            lit = (255, 210, 120) if theme != "dark" else (80, 100, 140)
                            d.rectangle((wx, wy, wx + 12, wy + 18), fill=lit)
    vig = np.hypot(*np.meshgrid(np.linspace(-1, 1, W), np.linspace(-1, 1, H)))
    img = Image.fromarray((np.array(img) * np.clip(1.15 - 0.45 * vig[..., None], 0.45, 1)).astype(np.uint8))
    return img

def draw_char(spec, mouth, blink, mood, t=0.0):
    S = 2
    im = Image.new("RGBA", (600 * S, 820 * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    s = lambda *v: tuple(int(x * S) for x in v)
    skin = spec.get("skin", "#f1c27d"); shirt = spec.get("shirt", "#e4572e"); hair = spec.get("hair", "#2b1b12")
    lean = {"scared": 8, "sad": -6, "happy": 4, "tense": 3}.get(mood, 0)
    head_tilt = {"scared": -8, "sad": 10, "happy": -4, "tense": -3}.get(mood, 0)
    arm_lift = {"scared": 35, "sad": -15, "happy": 25, "tense": 10}.get(mood, 0)
    sway = math.sin(t * 2.4) * 4
    d.ellipse(s(160 + lean, 760, 440 + lean, 810), fill=(0, 0, 0, 55))
    d.ellipse(s(70 + lean + sway, 430 - arm_lift, 150 + lean + sway, 560 - arm_lift // 2), fill=skin)
    d.ellipse(s(450 + lean - sway, 430 - arm_lift, 530 + lean - sway, 560 - arm_lift // 2), fill=skin)
    d.rounded_rectangle(s(150 + lean, 430, 450 + lean, 780), 90 * S, fill=shirt)
    d.arc(s(200 + lean, 480, 400 + lean, 620), 200, 340, fill=(0, 0, 0, 30), width=6 * S)
    d.rectangle(s(265 + lean, 400, 335 + lean, 450), fill=skin)
    if spec.get("long_hair"):
        hx = int(6 * math.sin(t * 1.8))
        d.rounded_rectangle(s(110 + lean + hx, 110, 490 + lean + hx, 580), 120 * S, fill=hair)
    hy = int(head_tilt * 0.6)
    d.ellipse(s(105 + lean, 270 + hy, 165 + lean, 370 + hy), fill=skin)
    d.ellipse(s(435 + lean, 270 + hy, 495 + lean, 370 + hy), fill=skin)
    d.ellipse(s(130 + lean, 100 + hy, 470 + lean, 440 + hy), fill=skin)
    d.pieslice(s(120 + lean, 85 + hy, 480 + lean, 445 + hy), 180, 360, fill=hair)
    d.ellipse(s(150 + lean, 130 + hy, 450 + lean, 230 + hy), fill=hair)
    ey = {"scared": 56, "sad": 38, "happy": 40, "tense": 48}.get(mood, 44)
    for ex in (230, 370):
        ex2 = ex + lean
        if blink:
            d.line(s(ex2 - 38, 300 + hy, ex2 + 38, 300 + hy), fill="#222", width=8 * S)
        else:
            d.ellipse(s(ex2 - 42, 300 + hy - ey, ex2 + 42, 300 + hy + ey), fill="white", outline="#222", width=3 * S)
            pr = 12 if mood == "scared" else (16 if mood == "tense" else 20)
            look = {"scared": 6, "sad": 0, "happy": -2, "tense": 4}.get(mood, 0)
            d.ellipse(s(ex2 - pr + look, 300 + hy - pr, ex2 + pr + look, 300 + hy + pr), fill="#1b1b1b")
            if mood == "happy":
                d.ellipse(s(ex2 - 8 + look, 292 + hy, ex2 - 2 + look, 298 + hy), fill="white")
        a = {"scared": -26, "sad": 22, "happy": -10, "tense": -14}.get(mood, 0)
        d.line(s(ex2 - 40, 245 + hy - (a if ex < 300 else -a) * 0.5,
                 ex2 + 40, 245 + hy + (a if ex < 300 else -a) * 0.5), fill=hair, width=12 * S)
    blush_a = 140 if mood in ("sad", "happy", "scared") else 90
    d.ellipse(s(170 + lean, 350 + hy, 215 + lean, 385 + hy), fill=(255, 140, 130, blush_a))
    d.ellipse(s(385 + lean, 350 + hy, 430 + lean, 385 + hy), fill=(255, 140, 130, blush_a))
    m = mouth / 5.0; mx = 300 + lean
    if m > 0.1:
        d.ellipse(s(mx - 35 + m * -5, 385 + hy, mx + 35 + m * 5, 385 + hy + 14 + 60 * m), fill="#5a1220")
        if m > 0.45:
            d.ellipse(s(mx - 18, 400 + hy, mx + 18, 420 + hy + 20 * m), fill="#c45c6a")
    elif mood == "happy":
        d.arc(s(255 + lean, 360 + hy, 345 + lean, 425 + hy), 15, 165, fill="#5a1220", width=9 * S)
    elif mood in ("sad", "scared"):
        d.arc(s(255 + lean, 400 + hy, 345 + lean, 455 + hy), 200, 340, fill="#5a1220", width=9 * S)
    elif mood == "tense":
        d.line(s(275 + lean, 405 + hy, 325 + lean, 400 + hy), fill="#5a1220", width=8 * S)
    else:
        d.line(s(265 + lean, 405 + hy, 335 + lean, 405 + hy), fill="#5a1220", width=8 * S)
    return im

def draw_prop(d, prop, t, cfg):
    if prop == "clock":
        cx, cy, r = W // 2, 560, 190
        d.ellipse((cx - r, cy + r - 10, cx + r, cy + r + 30), fill=(0, 0, 0, 50))
        d.ellipse((cx - r - 14, cy - r - 14, cx + r + 14, cy + r + 14), fill=(120, 80, 40))
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(250, 245, 230))
        for k in range(12):
            a = k * math.pi / 6
            d.line((cx + math.cos(a) * (r - 28), cy + math.sin(a) * (r - 28),
                    cx + math.cos(a) * (r - 10), cy + math.sin(a) * (r - 10)), fill="#222", width=6)
        sgn = -1 if cfg.get("reverse") else 1
        for ln, sp, w in ((r * 0.55, 0.4, 10), (r * 0.8, 4.0, 6)):
            a = sgn * t * sp - math.pi / 2
            d.line((cx, cy, cx + math.cos(a) * ln, cy + math.sin(a) * ln), fill="#222", width=w)
        d.ellipse((cx - 12, cy - 12, cx + 12, cy + 12), fill=(180, 40, 40))
    elif prop == "door":
        x, y = 150, 300
        swing = 0.08 * abs(math.sin(t * 1.2))
        d.rectangle((x, y, x + 260, y + 460), fill=(90, 55, 35), outline=(40, 25, 15), width=8)
        d.ellipse((x + 200, y + 240, x + 228, y + 268), fill=(230, 190, 70))
        gl = int(40 + 30 * math.sin(t * 4))
        d.rectangle((x + 20, y + 460, x + 240, y + 460 + gl), fill=(255, 220, 120, 180))
        d.polygon([(x + 250, y + 40), (x + 260 + int(40 * swing), y + 20),
                   (x + 260 + int(80 * swing), y + 480), (x + 250, y + 460)], fill=(255, 230, 150, 40))
    elif prop == "box":
        x, y = 640, 520; bob = int(6 * math.sin(t * 2))
        d.rounded_rectangle((x, y + bob, x + 300, y + 170 + bob), 18, fill=(150, 100, 50), outline=(70, 40, 20), width=8)
        d.rectangle((x, y + 60 + bob, x + 300, y + 85 + bob), fill=(70, 40, 20))
        d.rectangle((x + 135, y + 55 + bob, x + 165, y + 105 + bob), fill=(240, 200, 70))
    elif prop == "letter":
        x, y = 700, 480; fy = int(10 * math.sin(t * 2.5))
        d.rounded_rectangle((x, y + fy, x + 220, y + 160 + fy), 8, fill=(255, 248, 220), outline=(180, 150, 100), width=4)
        for i in range(4):
            d.line((x + 24, y + 36 + i * 28 + fy, x + 196, y + 36 + i * 28 + fy), fill=(180, 140, 100), width=3)
    elif prop == "phone":
        x, y = 720, 500; buzz = int(3 * math.sin(t * 28))
        d.rounded_rectangle((x + buzz, y, x + 140 + buzz, y + 260), 22, fill=(30, 30, 40), outline=(10, 10, 15), width=6)
        d.rounded_rectangle((x + 12 + buzz, y + 28, x + 128 + buzz, y + 220), 8, fill=(40, 80, 120))
        d.ellipse((x + 55 + buzz, y + 230, x + 85 + buzz, y + 250), fill=(60, 60, 70))
    elif prop == "window":
        x, y = 120, 280
        d.rectangle((x, y, x + 320, y + 420), fill=(30, 40, 70), outline=(200, 200, 210), width=10)
        d.line((x + 160, y, x + 160, y + 420), fill=(200, 200, 210), width=8)
        d.line((x, y + 210, x + 320, y + 210), fill=(200, 200, 210), width=8)
        for i in range(12):
            rx = x + 20 + (i * 47) % 280
            ry = y + 30 + int((t * 180 + i * 40) % 380)
            d.line((rx, ry, rx - 4, ry + 18), fill=(180, 200, 255, 140), width=2)

def wrap(text, f, maxw):
    lines, cur = [], ""
    for w in text.split():
        trial = (cur + " " + w).strip()
        if f.getlength(trial) <= maxw: cur = trial
        else: lines.append(cur); cur = w
    return lines + [cur]

def caption_img(text, fnt, color):
    lines = wrap(text, fnt, 940); lh = int(fnt.size * 1.35)
    im = Image.new("RGBA", (1000, lh * len(lines) + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, ln in enumerate(lines):
        d.text((500, 20 + i * lh), ln, font=fnt, fill=color, anchor="ma",
               stroke_width=12, stroke_fill="#000", language="hi")
    return im

def draw_atmosphere(frame, theme, mood, lt, parts, sparkles):
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(overlay)
    for (x, y, r, sp) in parts:
        yy = (y - sp * lt * 3) % H
        alpha = 55 if theme in ("day", "warm", "dawn") else 70
        d.ellipse((x - r, yy - r, x + r, yy + r), fill=(255, 255, 255, alpha))
    if mood in ("sad", "soft") or theme == "dawn":
        for (x, y, r, sp) in sparkles:
            yy = (y - sp * lt * 1.5) % 900
            tw = int(120 + 100 * abs(math.sin(lt * 3 + x)))
            d.ellipse((x - r, yy - r, x + r, yy + r), fill=(255, 230, 150, tw))
    if theme in ("horror", "dark") or mood == "scared":
        fog_y = int(900 + 40 * math.sin(lt * 0.7))
        d.ellipse((-100, fog_y, W + 100, fog_y + 280), fill=(80, 100, 110, 35))
        d.ellipse((-50, fog_y + 120, W + 50, fog_y + 360), fill=(40, 60, 70, 28))
    if mood == "scared" and int(lt * 8) % 17 == 0:
        d.rectangle((0, 0, W, H), fill=(255, 255, 255, 28))
    return Image.alpha_composite(frame.convert("RGBA"), overlay).convert("RGB")

# ---------- main render ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("story", nargs="?")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--font", default=str(HERE / "fonts/NotoSansDevanagari.ttf"))
    ap.add_argument("--music-dir", default=str(HERE / "music"))
    ap.add_argument("--out", default=str(HERE / "out"))
    ap.add_argument("--max-frames", type=int, default=0, help="debug: render only first N frames")
    a = ap.parse_args()
    if a.check:
        sys.exit(0 if check() else 1)
    if not a.story:
        ap.error("story JSON required")

    story = json.loads(Path(a.story).read_text(encoding="utf-8")); name = Path(a.story).stem
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    tmp = out / f"_tmp_{name}"; tmp.mkdir(exist_ok=True)
    voice = story.get("voice", "hi-IN-SwaraNeural")
    rate = story.get("rate", "-5%")
    pitch = story.get("pitch")  # optional e.g. "-4Hz"
    scenes = story["scenes"]
    scene_pad = float(story.get("scene_pad", 0.45))

    wavs, speech = [], []
    for i, sc in enumerate(scenes):
        mood = sc.get("mood", "neutral")
        sc_rate = sc.get("rate", rate)
        sc_pitch = sc.get("pitch", pitch)
        mp3 = tmp / f"s{i}.mp3"
        synth(sc["text"], voice, sc_rate, mp3, a.demo, mood=mood, pitch=sc_pitch)
        speech.append(probe(mp3))
        wv = tmp / f"s{i}.wav"; to_wav(mp3, wv, scene_pad); wavs.append(wv)
    voice_wav = tmp / "voice.wav"; concat_wavs(wavs, voice_wav)
    durs = [s + scene_pad for s in speech]
    starts = np.cumsum([0] + durs[:-1]); total = sum(durs)
    nfr = int(math.ceil(total * FPS)); env = envelope(voice_wav, nfr)
    print(f"Duration {total:.1f}s", "(target 35-60s)" if not 35 <= total <= 60 else "")

    f_cap = font(112, a.font); f_cap_small = font(88, a.font)
    bgs = [make_bg(sc.get("theme", "night"), i * 7 + 1) for i, sc in enumerate(scenes)]
    char_cache, cap_chunks = {}, []
    for i, sc in enumerate(scenes):
        words = sc["text"].split(); chunks, j = [], 0
        while j < len(words):
            n = 3 if sum(len(w) for w in words[j:j + 3]) < 22 else 2
            chunks.append(" ".join(words[j:j + n])); j += n
        wts = [sum(len(w) + 2 for w in c.split()) for c in chunks]
        cum = np.cumsum([0] + wts) / sum(wts) * speech[i]
        mood = sc.get("mood", "neutral")
        c_a = {"sad": "#ffd6a5", "scared": "#ff6b6b", "happy": "#ffe14d", "tense": "#ffd93d", "soft": "#ffd6a5"}.get(mood, "#ffe14d")
        cap_chunks.append([
            (cum[k], cum[k + 1], caption_img(c, f_cap if len(c) < 20 else f_cap_small, c_a if k % 2 == 0 else "#ffffff"))
            for k, c in enumerate(chunks)
        ])
    rnd = random.Random(5)
    parts = [(rnd.randrange(W), rnd.randrange(H), rnd.uniform(1.5, 4), rnd.uniform(12, 45)) for _ in range(48)]
    sparkles = [(rnd.randrange(W), rnd.randrange(900), rnd.uniform(2, 5), rnd.uniform(8, 22)) for _ in range(24)]

    def compose(i, lt):
        sc = scenes[i]; mood = sc.get("mood", "neutral")
        frame = bgs[i].copy(); d = ImageDraw.Draw(frame, "RGBA")
        draw_prop(d, sc.get("prop"), lt, sc)
        chars = sc.get("chars", [{}]); scale = 0.85 if len(chars) == 1 else 0.62
        gf = int((starts[i] + lt) * FPS); gf = min(gf, nfr - 1)
        talking = lt < speech[i]; m = int(round(env[gf] * 5)) if talking else 0
        blink = (int(lt * 10) % 28) in (0, 1)
        enter = ease_out_cubic(min(1.0, lt / 0.4))
        for k, ch in enumerate(chars):
            cmood = ch.get("mood", mood); who_talks = ch.get("talks", k == 0)
            tq = round(lt * 4) / 4
            key = (i, k, m if who_talks else 0, blink, cmood, tq)
            if key not in char_cache:
                im = draw_char(ch, key[2], blink, cmood, t=tq)
                char_cache[key] = im.resize((int(600 * scale), int(820 * scale)), Image.LANCZOS)
            im = char_cache[key]
            fx = ch.get("x", 0.5) if len(chars) > 1 else 0.5
            bob = int(12 * math.sin(lt * 2.6 + k))
            shake = int(3 * math.sin(lt * 18)) if cmood == "scared" and talking else 0
            y_base = int(1180 + bob + (1 - enter) * 80)
            sh = Image.new("RGBA", (im.width, 40), (0, 0, 0, 0))
            ImageDraw.Draw(sh).ellipse((im.width * 0.15, 5, im.width * 0.85, 35), fill=(0, 0, 0, int(50 * enter)))
            frame.paste(sh, (int(W * fx - im.width / 2) + shake, y_base + im.height - 50), sh)
            if enter < 1:
                faded = im.copy()
                alpha = faded.split()[-1].point(lambda p: int(p * enter))
                faded.putalpha(alpha)
                frame.paste(faded, (int(W * fx - im.width / 2) + shake, y_base), faded)
            else:
                frame.paste(im, (int(W * fx - im.width / 2) + shake, y_base), im)
        frame = draw_atmosphere(frame, sc.get("theme", "night"), mood, lt, parts, sparkles)
        progress = lt / max(durs[i], 0.01)
        if mood == "scared":
            z = 1.02 + 0.10 * progress + 0.012 * abs(math.sin(lt * 9))
            pan_x, pan_y = 8 * math.sin(lt * 6), 4 * math.cos(lt * 5)
        elif mood in ("sad", "soft"):
            z = 1.0 + 0.06 * progress
            pan_x, pan_y = -6 * progress, 4 * progress
        elif mood == "happy":
            z = 1.0 + 0.05 * math.sin(progress * math.pi)
            pan_x, pan_y = 4 * math.sin(lt), -3 * progress
        else:
            z = 1.0 + 0.07 * progress
            pan_x, pan_y = 3 * math.sin(lt * 0.5), 0
        cw, ch_ = W / z, H / z
        box = ((W - cw) / 2 + pan_x, (H - ch_) / 2 + pan_y, (W + cw) / 2 + pan_x, (H + ch_) / 2 + pan_y)
        box = (max(0, box[0]), max(0, box[1]), min(W, box[2]), min(H, box[3]))
        return frame.resize((W, H), Image.BILINEAR, box=box)

    silent = tmp / "silent.mp4"
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", str(silent)],
        stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    total_frames = a.max_frames or nfr
    for f in range(total_frames):
        t = f / FPS
        i = int(np.searchsorted(starts, t, side="right") - 1)
        i = max(0, min(i, len(scenes) - 1)); lt = t - starts[i]
        frame = compose(i, lt)
        if i > 0 and lt < 0.42:
            u = ease_out_cubic(lt / 0.42)
            frame = Image.blend(compose(i - 1, durs[i - 1] - 0.01), frame, u)
        for (c0, c1, img) in cap_chunks[i]:
            if c0 <= lt < c1 + (0.2 if c1 >= speech[i] - 0.01 else 0):
                raw_u = min(1, (lt - c0) / 0.2)
                u = ease_out_back(raw_u) if raw_u < 1 else 1
                sc_ = 0.72 + 0.28 * min(u, 1)
                im2 = img.resize((max(1, int(img.width * sc_)), max(1, int(img.height * sc_))), Image.BILINEAR)
                cy = int(960 - im2.height // 2 - 18 * (1 - min(u, 1)))
                frame.paste(im2, (W // 2 - im2.width // 2, cy), im2); break
        ImageDraw.Draw(frame).rectangle((0, H - 14, int(W * t / total), H), fill=(255, 225, 77))
        enc.stdin.write(frame.convert("RGB").tobytes())
        if f % 150 == 0:
            print(f"frame {f}/{total_frames}", flush=True)
    enc.stdin.close(); enc.wait()
    if a.max_frames:
        print("debug render done:", silent); return

    mus, loop = make_music(story.get("music", "mystery"), total + 2, a.music_dir, tmp / "music.wav")
    final = out / f"{name}.mp4"
    music_vol = 0.10 if story.get("music") == "emotional" else 0.12
    run(["ffmpeg", "-y", "-i", str(silent), "-i", str(voice_wav),
         *(["-stream_loop", "-1"] if loop else []), "-i", str(mus),
         "-filter_complex",
         f"[2:a]volume={music_vol},afade=t=out:st={max(0, total - 2):.2f}:d=2[m];"
         f"[1:a][m]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=44100[a]",
         "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
         "-t", f"{total:.2f}", str(final)])
    meta = story.get("meta", {})
    (out / f"{name}_youtube.txt").write_text(
        f"TITLE:\n{meta.get('title', '')}\n\nDESCRIPTION:\n{meta.get('description', '')}\n\n"
        f"HASHTAGS:\n{meta.get('hashtags', '')}\n\nTAGS:\n{meta.get('tags', '')}\n\n"
        f"PINNED COMMENT:\n{meta.get('pinned_comment', '')}\n\n"
        f"UPLOAD SETTINGS:\nCategory: Entertainment | Language: Hindi | Audience: No, not made for kids | "
        f"Answer the 'altered or synthetic content' question honestly\n",
        encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)
    print("DONE:", final)

if __name__ == "__main__":
    main()
