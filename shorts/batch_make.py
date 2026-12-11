#!/usr/bin/env python3
"""Turns a compact story bank file into ready-to-render story JSON files.
   python batch_make.py bank\\batch01.txt            -> stories\\<id>.json + bank\\index_batch01.md
   python batch_make.py bank\\batch01.txt --thumbs   -> also makes thumbnails
Bank format (one block per story):
=== story7 | mystery         (id | mystery / horror / emotional)
TITLE: YouTube title
THUMB: line one | line two
A: name | #shirtcolour | long old dark pale   (optional tokens)
B: name | #shirtcolour | tokens                (optional second character)
DESC: one-sentence teaser, no spoilers
ASK: question for the pinned comment
KW: extra, keywords
theme|mood|prop|who|narration text         (one line = one scene; who = a, b, ab (a talks) or ba (b talks))
"""
import argparse, json, re, sys
from pathlib import Path
import branding as B

HERE = Path(__file__).parent
THEMES = {"night", "dark", "warm", "day", "dawn", "horror"}
CATS = {
 "mystery": dict(voice="hi-IN-SwaraNeural", rate="-5%", music="mystery", kind="mystery", hi="रहस्य कहानी", tags="#MysteryStory #रहस्य", mood="scared", mouth=5, warn="",
   base="hindi kahani, mystery story in hindi, suspense story hindi, रहस्य कहानी, हिंदी कहानी, rahasya kahani, suspense kahani, animated story hindi, hindi cartoon story, hindi shorts, shorts story"),
 "horror": dict(voice="hi-IN-MadhurNeural", rate="-5%", music="horror", kind="horror", hi="डरावनी कहानी", tags="#HindiHorror #डरावनीकहानी", mood="scared", mouth=5, warn="⚠️ डरावनी सामग्री: बच्चों के लिए नहीं। ",
   base="hindi horror story, darawani kahani, डरावनी कहानी, horror story in hindi, bhutiya kahani, scary story hindi, hindi thriller, animated horror hindi, hindi horror shorts, horror shorts"),
 "emotional": dict(voice=None, rate="-8%", music="emotional", kind="emotional", hi="भावुक कहानी", tags="#EmotionalStory #दिलछूनेवालीकहानी", mood="sad", mouth=0, warn="",
   base="emotional story hindi, heart touching story, दिल छू लेने वाली कहानी, hindi moral story, hindi kahani, emotional kahani, bhavuk kahani, sad story hindi, animated story hindi, hindi shorts, kahani shorts"),
}

def spec(line):
    p = [x.strip() for x in line.split("|")]; name, shirt, tok = p[0], p[1], p[2:]
    d = {"shirt": shirt}
    if "long" in tok: d.update(long_hair=True, hair="#1d1d1d")
    if "old" in tok: d.update(hair="#d9d9d9", skin="#e0ac69")
    if "dark" in tok: d.update(skin="#1a1a1a", shirt="#0b0b0b", hair="#000")
    if "pale" in tok: d.update(skin="#cfd8dc", hair="#0b0b0b")
    return name, d

def chars_for(who, A, Bc, sid):
    if "b" in who and Bc is None: sys.exit(f"{sid}: scene uses 'b' but no B: character defined")
    if who == "a": return [dict(A)]
    if who == "b": return [dict(Bc)]
    if who == "ab": return [dict(A, x=0.28, talks=True), dict(Bc, x=0.72, talks=False)]
    if who == "ba": return [dict(A, x=0.28, talks=False), dict(Bc, x=0.72, talks=True)]
    sys.exit(f"{sid}: bad 'who' value: {who}")

def build(block):
    head, *lines = block.strip().splitlines(); sid, cat = [x.strip() for x in head.split("|")]
    c = CATS[cat]; f = {}; A = Bc = None; scenes = []
    for ln in lines:
        ln = ln.strip()
        if not ln: continue
        m = re.match(r"^(TITLE|THUMB|DESC|ASK|KW|A|B):\s*(.*)$", ln)
        if m:
            k, v = m.groups()
            if k == "A": A = spec(v)[1]
            elif k == "B": Bc = spec(v)[1]
            else: f[k] = v
            continue
        parts = ln.split("|", 4)
        if len(parts) == 5 and parts[0].strip() in THEMES: scenes.append((parts[0].strip(), parts[1].strip(), parts[2].strip(), parts[3].strip(), parts[4].strip()))
        else: sys.exit(f"{sid}: cannot read line: {ln[:50]}")
    n = int(re.sub(r"\D", "", sid) or 0); voice = c["voice"] or ("hi-IN-SwaraNeural" if n % 2 else "hi-IN-MadhurNeural")
    l1, l2 = [x.strip() for x in f["THUMB"].split("|")]
    desc = f"{f['DESC']}\n\nयह एक Hindi {c['kind']} story ({c['hi']}) है। {c['warn']}अंत तक देखिए!\n\n🔔 {B.NAME_HI} पर रोज़ 3 नई हिंदी कहानियाँ: रहस्य, डर और दिल छू लेने वाली।\n👍 पसंद आए तो लाइक और शेयर करें। {f['ASK']}"
    tags = ", ".join([f["KW"], c["base"], "kahani kothi", "कहानी कोठी"])
    while len(tags) > 480: tags = tags.rsplit(",", 1)[0]
    story = {"voice": voice, "rate": c["rate"], "music": c["music"],
             "meta": {"title": f["TITLE"], "description": desc, "hashtags": f"#Shorts #HindiStory {c['tags']} #हिंदीकहानी", "tags": tags, "pinned_comment": f["ASK"] + " 👇"},
             "thumb": {"line1": l1, "line2": l2, "mood": c["mood"], "mouth": c["mouth"]},
             "scenes": [{"text": t, "theme": th, "mood": mo, **({"prop": pr} if pr else {}), "chars": chars_for(w, A, Bc, sid)} for th, mo, pr, w, t in scenes]}
    words = sum(len(s[4].split()) for s in scenes)
    return sid, cat, story, words

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("bank"); ap.add_argument("--thumbs", action="store_true"); a = ap.parse_args()
    text = Path(a.bank).read_text(encoding="utf-8"); blocks = [b for b in re.split(r"(?m)^=== ", text) if b.strip()]
    out = HERE / "stories"; out.mkdir(exist_ok=True); rows = []
    for b in blocks:
        sid, cat, story, words = build(b)
        (out / f"{sid}.json").write_text(json.dumps(story, ensure_ascii=False, indent=2), encoding="utf-8")
        est = words / 2.4; flag = "" if 38 <= est <= 58 else "  <-- check length"
        rows.append(f"| {sid} | {cat} | {story['meta']['title']} | {words} | ~{est:.0f}s{flag} |"); print(sid, cat, words, "words", f"~{est:.0f}s{flag}")
    idx = HERE / "bank" / f"index_{Path(a.bank).stem}.md"
    idx.write_text("| id | category | title | words | est. length |\n|---|---|---|---|---|\n" + "\n".join(rows) + "\n", encoding="utf-8")
    if a.thumbs:
        import thumbs
        for b in blocks:
            sid = b.split("|")[0].strip(); story = json.loads((out / f"{sid}.json").read_text(encoding="utf-8"))
            thumbs.OUT.mkdir(exist_ok=True); thumbs.portrait(story).save(thumbs.OUT / f"{sid}_portrait.png"); thumbs.landscape(story).save(thumbs.OUT / f"{sid}_landscape.png")
        print("thumbnails done")
    print("index ->", idx)

if __name__ == "__main__": main()
