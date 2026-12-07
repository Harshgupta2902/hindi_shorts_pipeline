#!/usr/bin/env python3
"""Hindi 2D-story Shorts renderer: story JSON -> 1080x1920 MP4 (voice + captions + music).
Usage:  python shorts.py stories/story1.json            (real Hindi voice via edge-tts)
        python shorts.py stories/story1.json --demo     (no internet: placeholder tone voice)
        python shorts.py --check                        (verify tools)
"""
import argparse, asyncio, json, math, random, subprocess, sys, wave, shutil, os
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, features

W, H, FPS, SR = 1080, 1920, 30, 44100
HERE = Path(__file__).parent
THEMES = {  # top color, bottom color, ground color, celestial
    "night": ((15, 20, 55), (60, 50, 110), (12, 12, 30), "moon"),
    "dark":  ((10, 8, 20), (35, 20, 50), (6, 5, 12), "none"),
    "warm":  ((255, 170, 90), (255, 220, 150), (120, 70, 50), "sun"),
    "day":   ((90, 170, 255), (200, 235, 255), (70, 140, 80), "sun"),
    "dawn":  ((255, 120, 110), (255, 200, 150), (90, 60, 90), "sun"),
    "horror": ((5, 25, 30), (20, 70, 70), (3, 10, 12), "moon"),
}
CHORDS = {"mystery": (110, 130.81, 164.81), "horror": (110, 116.54, 155.56),
          "emotional": (130.81, 164.81, 196.0)}

def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, **kw)
    if r.returncode: sys.exit("Command failed: " + " ".join(map(str, cmd)) + "\n" + r.stderr.decode(errors="ignore")[-800:])
    return r

def probe(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]).stdout.decode().strip())

def check():
    ok = True
    for t in ("ffmpeg", "ffprobe"):
        f = shutil.which(t); print(t, "OK" if f else "MISSING (install ffmpeg and add to PATH)"); ok &= bool(f)
    r = features.check("raqm"); print("Pillow Hindi text shaping (raqm):", "OK" if r else "MISSING - Hindi conjuncts will look broken")
    if not r: print("  Fix: pip install -U pillow ; on Windows also install fribidi (e.g. via MSYS2) or tell Claude to switch captions to ffmpeg/libass.")
    try: import edge_tts; print("edge-tts OK")
    except ImportError: print("edge-tts MISSING: pip install edge-tts"); ok = False
    print("font:", "OK" if (HERE/"fonts/NotoSansDevanagari.ttf").exists() else "MISSING fonts/NotoSansDevanagari.ttf")
    return ok

# ---------- audio ----------
def synth(text, voice, rate, out, demo):
    if demo:
        d = max(1.5, 0.38 * len(text.split()))
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency=170:duration={d}", "-af",
             "tremolo=f=4.5:d=0.95,volume=0.4", str(out)]); return
    import edge_tts
    try:
        asyncio.run(edge_tts.Communicate(text, voice, rate=rate).save(str(out)))
    except Exception as e:
        sys.exit("VOICE FAILED (internet/firewall/VPN blocking Microsoft speech service?): %s\nTip: run 'pip install -U edge-tts' and retry." % e)
    if not Path(out).exists() or Path(out).stat().st_size < 1000:
        sys.exit("VOICE FAILED: empty audio file. Check internet connection and run 'pip install -U edge-tts'.")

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
    rms = np.sqrt((a[:n*hop].reshape(n, hop) ** 2).mean(1))
    rms = rms / (np.percentile(rms, 95) + 1e-6)
    rms = np.convolve(np.clip(rms, 0, 1), np.ones(3) / 3, mode="same")
    return np.pad(rms, (0, max(0, nframes - n)))[:nframes]

def make_music(kind, dur, music_dir, out):
    files = [p for p in Path(music_dir).glob("*") if p.suffix.lower() in (".mp3", ".wav", ".m4a")] if Path(music_dir).exists() else []
    if files:
        return random.choice(files), True
    f = CHORDS.get(kind, CHORDS["mystery"])
    ins = sum([["-f", "lavfi", "-i", f"sine=frequency={x}:duration={dur}"] for x in f], [])
    run(["ffmpeg", "-y", *ins, "-filter_complex", "amix=inputs=3:normalize=0,lowpass=f=500,tremolo=f=0.25:d=0.5,volume=1.2",
         "-ar", str(SR), "-ac", "2", str(out)])
    return out, False

# ---------- drawing ----------
def font(size, path):
    f = ImageFont.truetype(str(path), size)
    try:  # variable font: make it bold (axis order differs between font versions, so look it up by name)
        vals = []
        for ax in f.get_variation_axes():
            n = ax["name"].decode() if isinstance(ax["name"], bytes) else str(ax["name"])
            vals.append(min(ax["maximum"], 800) if "weight" in n.lower() else ax["default"])
        f.set_variation_by_axes(vals)
    except Exception: pass
    return f

def lerp(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

def make_bg(theme, seed):
    top, bot, ground, sky = THEMES.get(theme, THEMES["night"])
    ys = np.linspace(0, 1, H)[:, None, None]
    arr = (np.array(top)[None, None, :] * (1 - ys) + np.array(bot)[None, None, :] * ys)
    img = Image.fromarray(np.repeat(arr, W, 1).astype(np.uint8))
    d = ImageDraw.Draw(img); rnd = random.Random(seed)
    if theme in ("night", "horror", "dark"):
        for _ in range(70):
            x, y, r = rnd.randrange(W), rnd.randrange(900), rnd.choice((2, 2, 3, 4)); d.ellipse((x-r, y-r, x+r, y+r), fill=(255, 255, 220))
    if sky == "moon": d.ellipse((740, 180, 940, 380), fill=(250, 245, 215)); d.ellipse((790, 170, 990, 370), fill=top)
    if sky == "sun": d.ellipse((140, 230, 340, 430), fill=(255, 240, 170))
    for k, shade in enumerate((0.55, 0.8, 1.0)):
        base = 1250 + k * 90; col = lerp(bot, ground, shade); pts = [(0, H), (0, base)]
        for x in range(0, W + 90, 90): pts.append((x, base - rnd.randrange(40, 160) + k * 20))
        pts += [(W, H)]; d.polygon(pts, fill=col)
    vig = np.hypot(*np.meshgrid(np.linspace(-1, 1, W), np.linspace(-1, 1, H)))
    img = Image.fromarray((np.array(img) * np.clip(1.15 - 0.45 * vig[..., None], 0.45, 1)).astype(np.uint8))
    return img

def draw_char(spec, mouth, blink, mood):
    S = 2; im = Image.new("RGBA", (600 * S, 780 * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    s = lambda *v: tuple(int(x * S) for x in v)
    skin, shirt, hair = spec.get("skin", "#f1c27d"), spec.get("shirt", "#e4572e"), spec.get("hair", "#2b1b12")
    d.rounded_rectangle(s(150, 430, 450, 780), 90 * S, fill=shirt)
    d.rectangle(s(265, 400, 335, 450), fill=skin)
    d.ellipse(s(105, 270, 165, 370), fill=skin); d.ellipse(s(435, 270, 495, 370), fill=skin)
    if spec.get("long_hair"): d.rounded_rectangle(s(110, 110, 490, 560), 120 * S, fill=hair)
    d.ellipse(s(130, 100, 470, 440), fill=skin)
    d.pieslice(s(120, 85, 480, 445), 180, 360, fill=hair); d.ellipse(s(150, 130, 450, 230), fill=hair)
    ey = {"scared": 52, "sad": 40, "happy": 42}.get(mood, 44)
    for ex in (230, 370):
        if blink: d.line(s(ex - 38, 300, ex + 38, 300), fill="#222", width=8 * S)
        else:
            d.ellipse(s(ex - 42, 300 - ey, ex + 42, 300 + ey), fill="white", outline="#222", width=3 * S)
            pr = 14 if mood == "scared" else 20; d.ellipse(s(ex - pr, 300 - pr, ex + pr, 300 + pr), fill="#1b1b1b")
        a = {"scared": -22, "sad": 20, "happy": -6}.get(mood, 0); sg = -1 if ex < 300 else 1
        d.line(s(ex - 40, 245 - (a if ex < 300 else -a) * 0.5, ex + 40, 245 + (a if ex < 300 else -a) * 0.5), fill=hair, width=12 * S)
    d.ellipse(s(170, 350, 215, 385), fill=(255, 150, 140, 120)); d.ellipse(s(385, 350, 430, 385), fill=(255, 150, 140, 120))
    m = mouth / 5.0
    if m > 0.1: d.ellipse(s(265 - 35 + m * -5, 385, 335 + m * 5, 385 + 14 + 60 * m), fill="#5a1220")
    elif mood == "happy": d.arc(s(255, 360, 345, 420), 20, 160, fill="#5a1220", width=8 * S)
    elif mood in ("sad", "scared"): d.arc(s(255, 400, 345, 450), 200, 340, fill="#5a1220", width=8 * S)
    else: d.line(s(265, 405, 335, 405), fill="#5a1220", width=8 * S)
    return im

def draw_prop(d, prop, t, cfg):
    if prop == "clock":
        cx, cy, r = W // 2, 560, 190
        d.ellipse((cx-r-14, cy-r-14, cx+r+14, cy+r+14), fill=(120, 80, 40)); d.ellipse((cx-r, cy-r, cx+r, cy+r), fill=(250, 245, 230))
        for k in range(12):
            a = k * math.pi / 6; d.line((cx + math.cos(a)*(r-28), cy + math.sin(a)*(r-28), cx + math.cos(a)*(r-10), cy + math.sin(a)*(r-10)), fill="#222", width=6)
        sgn = -1 if cfg.get("reverse") else 1
        for ln, sp, w in ((r*0.55, 0.4, 10), (r*0.8, 4.0, 6)):
            a = sgn * t * sp - math.pi / 2; d.line((cx, cy, cx + math.cos(a)*ln, cy + math.sin(a)*ln), fill="#222", width=w)
    elif prop == "door":
        x, y = 150, 300; d.rectangle((x, y, x+260, y+460), fill=(90, 55, 35), outline=(40, 25, 15), width=8)
        d.ellipse((x+200, y+240, x+228, y+268), fill=(230, 190, 70))
        gl = int(40 + 30 * math.sin(t * 4)); d.rectangle((x+20, y+460, x+240, y+460+gl), fill=(255, 220, 120))
    elif prop == "box":
        x, y = 640, 520; d.rounded_rectangle((x, y, x+300, y+170), 18, fill=(150, 100, 50), outline=(70, 40, 20), width=8)
        d.rectangle((x, y+60, x+300, y+85), fill=(70, 40, 20)); d.rectangle((x+135, y+55, x+165, y+105), fill=(240, 200, 70))

def wrap(text, f, maxw):
    lines, cur = [], ""
    for w in text.split():
        trial = (cur + " " + w).strip()
        if f.getlength(trial) <= maxw: cur = trial
        else: lines.append(cur); cur = w
    return lines + [cur]

def caption_img(text, fnt, color):
    probe_d = ImageDraw.Draw(Image.new("RGBA", (10, 10))); lines = wrap(text, fnt, 940); lh = int(fnt.size * 1.35)
    im = Image.new("RGBA", (1000, lh * len(lines) + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, ln in enumerate(lines):
        d.text((500, 20 + i * lh), ln, font=fnt, fill=color, anchor="ma", stroke_width=12, stroke_fill="#000", language="hi")
    return im

# ---------- main render ----------
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("story", nargs="?"); ap.add_argument("--demo", action="store_true")
    ap.add_argument("--check", action="store_true"); ap.add_argument("--font", default=str(HERE / "fonts/NotoSansDevanagari.ttf"))
    ap.add_argument("--music-dir", default=str(HERE / "music")); ap.add_argument("--out", default=str(HERE / "out"))
    ap.add_argument("--max-frames", type=int, default=0, help="debug: render only first N frames")
    a = ap.parse_args()
    if a.check: sys.exit(0 if check() else 1)
    if not a.story: ap.error("story JSON required")
    story = json.loads(Path(a.story).read_text(encoding="utf-8")); name = Path(a.story).stem
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); tmp = out / f"_tmp_{name}"; tmp.mkdir(exist_ok=True)
    voice, rate, scenes = story.get("voice", "hi-IN-SwaraNeural"), story.get("rate", "+0%"), story["scenes"]

    wavs, speech = [], []
    for i, sc in enumerate(scenes):
        mp3 = tmp / f"s{i}.mp3"; synth(sc["text"], voice, rate, mp3, a.demo); speech.append(probe(mp3))
        wv = tmp / f"s{i}.wav"; to_wav(mp3, wv, 0.35); wavs.append(wv)
    voice_wav = tmp / "voice.wav"; concat_wavs(wavs, voice_wav)
    durs = [s + 0.35 for s in speech]; starts = np.cumsum([0] + durs[:-1]); total = sum(durs)
    nfr = int(math.ceil(total * FPS)); env = envelope(voice_wav, nfr)
    print(f"Duration {total:.1f}s", "(target 35-60s)" if not 35 <= total <= 60 else "")

    f_cap = font(112, a.font); f_cap_small = font(88, a.font)
    bgs = [make_bg(sc.get("theme", "night"), i * 7 + 1) for i, sc in enumerate(scenes)]
    char_cache, cap_chunks = {}, []
    for i, sc in enumerate(scenes):
        words = sc["text"].split(); chunks, j = [], 0
        while j < len(words):
            n = 3 if sum(len(w) for w in words[j:j+3]) < 22 else 2; chunks.append(" ".join(words[j:j+n])); j += n
        wts = [sum(len(w) + 2 for w in c.split()) for c in chunks]; cum = np.cumsum([0] + wts) / sum(wts) * speech[i]
        cap_chunks.append([(cum[k], cum[k+1], caption_img(c, f_cap if len(c) < 20 else f_cap_small, "#ffe14d" if k % 2 == 0 else "#ffffff")) for k, c in enumerate(chunks)])
    rnd = random.Random(5); parts = [(rnd.randrange(W), rnd.randrange(H), rnd.uniform(2, 5), rnd.uniform(15, 50)) for _ in range(40)]

    def compose(i, lt):
        sc = scenes[i]; frame = bgs[i].copy(); d = ImageDraw.Draw(frame, "RGBA")
        draw_prop(d, sc.get("prop"), lt, sc)
        chars = sc.get("chars", [{}]); scale = 0.85 if len(chars) == 1 else 0.62
        gf = int((starts[i] + lt) * FPS); gf = min(gf, nfr - 1)
        talking = lt < speech[i]; m = int(round(env[gf] * 5)) if talking else 0
        blink = int(lt * 10) % 31 == 0
        for k, ch in enumerate(chars):
            mood = ch.get("mood", sc.get("mood", "neutral")); who_talks = ch.get("talks", k == 0)
            key = (i, k, m if who_talks else 0, blink, mood)
            if key not in char_cache:
                im = draw_char(ch, key[2], blink, mood); char_cache[key] = im.resize((int(600*scale), int(780*scale)), Image.LANCZOS)
            im = char_cache[key]; fx = ch.get("x", 0.5) if len(chars) > 1 else 0.5
            bob = int(10 * math.sin(lt * 3 + k)); frame.paste(im, (int(W * fx - im.width / 2), int(1210 + bob)), im)
        for (x, y, r, sp) in parts: yy = (y - sp * lt * 3) % H; d.ellipse((x - r, yy - r, x + r, yy + r), fill=(255, 255, 255, 70))
        z = 1 + 0.07 * lt / durs[i]; cw, ch_ = W / z, H / z; box = ((W - cw) / 2, (H - ch_) / 2, (W + cw) / 2, (H + ch_) / 2)
        return frame.resize((W, H), Image.BILINEAR, box=box)

    silent = tmp / "silent.mp4"
    enc = subprocess.Popen(["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", str(silent)],
                           stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    total_frames = a.max_frames or nfr
    for f in range(total_frames):
        t = f / FPS; i = int(np.searchsorted(starts, t, side="right") - 1); lt = t - starts[i]
        frame = compose(i, lt)
        if i > 0 and lt < 0.35: frame = Image.blend(compose(i - 1, durs[i - 1] - 0.01), frame, lt / 0.35)
        for (c0, c1, img) in cap_chunks[i]:
            if c0 <= lt < c1 + (0.2 if c1 >= speech[i] - 0.01 else 0):
                u = min(1, (lt - c0) / 0.18); sc_ = 0.75 + 0.25 * u + 0.1 * math.sin(math.pi * u)
                im2 = img.resize((int(img.width * sc_), int(img.height * sc_)), Image.BILINEAR)
                frame.paste(im2, (W // 2 - im2.width // 2, 960 - im2.height // 2), im2); break
        ImageDraw.Draw(frame).rectangle((0, H - 14, int(W * t / total), H), fill=(255, 225, 77))
        enc.stdin.write(frame.tobytes())
        if f % 150 == 0: print(f"frame {f}/{total_frames}", flush=True)
    enc.stdin.close(); enc.wait()
    if a.max_frames: Image.fromarray(np.zeros((1, 1, 3), np.uint8)); print("debug render done:", silent); return

    mus, loop = make_music(story.get("music", "mystery"), total + 2, a.music_dir, tmp / "music.wav")
    final = out / f"{name}.mp4"
    run(["ffmpeg", "-y", "-i", str(silent), "-i", str(voice_wav), *(["-stream_loop", "-1"] if loop else []), "-i", str(mus),
         "-filter_complex", f"[2:a]volume=0.13,afade=t=out:st={max(0,total-2):.2f}:d=2[m];[1:a][m]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=44100[a]",
         "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.2f}", str(final)])
    meta = story.get("meta", {})
    (out / f"{name}_youtube.txt").write_text(
        f"TITLE:\n{meta.get('title','')}\n\nDESCRIPTION:\n{meta.get('description','')}\n\nHASHTAGS:\n{meta.get('hashtags','')}\n\nTAGS:\n{meta.get('tags','')}\n\nPINNED COMMENT:\n{meta.get('pinned_comment','')}\n\nUPLOAD SETTINGS:\nCategory: Entertainment | Language: Hindi | Audience: No, not made for kids | Answer the 'altered or synthetic content' question honestly\n", encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True); print("DONE:", final)

if __name__ == "__main__": main()
