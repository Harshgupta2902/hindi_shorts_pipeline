# Hindi Shorts Studio — 3 animated Hindi stories every day

A one-folder toolkit that turns a story file (`.json`) into a finished vertical YouTube Short:
**1080×1920 MP4 · Hindi AI voice · animated 2D scenes · big Hindi captions · background music · YouTube title/description/tags file.**

Working folder on your PC: `C:\Codebase\shorts`

---

## 1. The channel plan

| | |
|---|---|
| Language | Natural spoken Hindi (Devanagari) |
| Format | Vertical 9:16, 1080×1920, 30 fps |
| Length | 35–60 seconds (the script prints a warning if outside this) |
| Output | 3 Shorts per day |
| Rules | Strong hook in the first 2 seconds, engaging middle, surprising ending. Original stories only. Never repeat a story, character, hook or topic (track it in `STORY_LOG.md`). |

### Daily content mix

| Slot | Category | Mood | Music style (`"music"` in JSON) |
|---|---|---|---|
| Video 1 | Mystery / suspense | curious, tense | `mystery` |
| Video 2 | Horror / thriller | scary, sudden ending | `horror` |
| Video 3 | Emotional / unexpected twist | heart-touching, tearful | `emotional` |

---

## 2. Suggested daily timetable (edit to suit you)

These times are a **starting guess**, not a measured best time. After about 2 weeks, open YouTube Studio → Analytics → Audience → "When your viewers are on YouTube" and move the slots to match.

**Production (one sitting, about 1–1.5 hours)**

| Time (IST) | Task |
|---|---|
| 10:00 | Pick today's 3 topics from section 4. Ask Claude for the 3 stories (JSON). Proofread the Hindi. |
| 10:30 | Save the JSON files in `stories\`. Render all three (section 5). |
| 11:15 | Watch each video once: voice, spelling in captions, ending twist, music volume. |
| 11:30 | Upload to YouTube Studio and **schedule** the posts below. |

**Suggested posting slots**

| Slot | Video | Why this time |
|---|---|---|
| ~1:00 PM | Mystery | lunch-break scrolling |
| ~6:00 PM | Emotional twist | after-work / evening wind-down |
| ~9:00 PM | Horror | late evening suits scary content |

If you would rather batch for the whole week: render 21 videos on Sunday and schedule them all.

---

## 3. One-time setup

1. Install **Python 3.10+** from python.org (tick "Add Python to PATH").
2. Install **ffmpeg** from ffmpeg.org and add it to PATH. Open a new terminal and run `ffmpeg -version` to confirm.
3. In `C:\Codebase\shorts`, open a terminal and run:
   ```
   pip install edge-tts pillow numpy
   python shorts.py --check
   ```
   Every line should say OK. If the "Hindi text shaping (raqm)" line says MISSING, Hindi letters will join incorrectly in captions. Ask Claude to switch captions to ffmpeg's subtitle renderer.
4. Music (optional but recommended): download royalty-free tracks you are allowed to use (YouTube Audio Library or Pixabay Music). Put the `.mp3` files in the `music\` folder. Without them the tool generates a simple background drone.

---

## 4. Topic bank (so stories never repeat)

Mark a topic as used in `STORY_LOG.md`. When a list runs out, ask Claude for 7 new seeds.

**Mystery**
1. ✅ उल्टी चलती घड़ी (story1)
2. हर रात दरवाज़े के नीचे आने वाला अनजान ख़त
3. पुरानी लाइब्रेरी से ग़ायब होती किताब
4. वो ट्रेन जो किसी स्टेशन पर नहीं रुकती
5. पुरानी तस्वीर में एक अतिरिक्त चेहरा
6. वो चाबी जो हर शहर में किसी के पास मिलती है
7. रेडियो पर सुनाई देती अपनी ही आवाज़

**Horror / thriller**
1. ✅ लिफ़्ट में तीसरी मंज़िल का बटन (story2)
2. आईने में देर से हिलती परछाईं
3. बंद स्कूल की घंटी
4. रात की आख़िरी बस का अनजान यात्री
5. पुराने कुएँ से आती लोरी
6. अनजान नंबर से आई अपनी ही सेल्फ़ी
7. हॉस्टल का कमरा नंबर 13

**Emotional / twist**
1. ✅ आधी रोटी का क़र्ज़ (story3)
2. पापा की पुरानी चप्पल
3. माँ का हमेशा ख़ाली रहने वाला टिफ़िन
4. अजनबी की छतरी
5. दादाजी की अधूरी चिट्ठी
6. स्कूल की आख़िरी बेंच
7. रिक्शेवाले की वापसीpython shorts की सवारी

---

## 5. Daily workflow (step by step)

1. **Get stories.** Tell Claude: *"Create today's 3 stories (mystery, horror, emotional) using topics X, Y, Z. Output them as story JSON files like `stories\story1.json`."*
2. **Save** each as `stories\<date>_mystery.json`, `<date>_horror.json`, `<date>_emotional.json` (for example `2026-12-08_mystery.json`).
3. **Render:**
   ```
   .py stories\2026-12-08_mystery.json
   python shorts.py stories\2026-12-08_horror.json
   python shorts.py stories\2026-12-08_emotional.json
   ```
   Results appear in `out\` as `<name>.mp4` plus `<name>_youtube.txt` (title, description, hashtags, tags to copy-paste).
4. **Quality check** (below), then upload and schedule.
5. **Update `STORY_LOG.md`** with the date, topic, hook and character names.

Useful options: `--demo` (no internet, placeholder tone instead of a real voice, for layout checks), `--music-dir <folder>`, `--out <folder>`, `--font <ttf path>`.

### Quality checklist before uploading
- [ ] Hook lands within the first 2 seconds
- [ ] Hindi spelling is right in the captions (the voice can be right while a caption is wrong)
- [ ] Voice pronounces names and numbers naturally. If not, rewrite the word phonetically in the JSON.
- [ ] Ending has a clear twist or emotional hit
- [ ] Music is quiet enough that the narration is clear
- [ ] Length is 35–60 s and the story does not repeat anything in `STORY_LOG.md`

---

## 6. Story file format (`stories\*.json`)

```json
{
  "voice": "hi-IN-SwaraNeural",      // or hi-IN-MadhurNeural (male)
  "rate": "-3%",                      // narration speed
  "music": "mystery",                 // mystery | horror | emotional
  "meta": { "title": "...", "description": "...", "hashtags": "...", "tags": "..." },
  "scenes": [
    {
      "text": "Hindi narration for this scene",
      "theme": "night",               // night | dark | warm | day | dawn | horror
      "prop": "clock",                // clock | door | box | (omit for none)
      "reverse": true,                // clock only: hands run backwards
      "mood": "scared",               // neutral | scared | sad | happy
      "chars": [ { "shirt": "#3a86ff", "skin": "#f1c27d", "hair": "#2b1b12", "long_hair": false } ]
    }
  ]
}
```
- 5–7 scenes of 1–2 sentences each gives about 40–55 seconds.
- Two characters in one scene: give each an `"x"` (0.3 and 0.7) and `"talks": true/false`.
- Keep character names, outfits and colours different from earlier stories.

---

## 6b. Channel branding, thumbnails and metadata

| What | Where | How to (re)make it |
|---|---|---|
| Channel name, handle, About text, settings | `CHANNEL.md` | edit the text |
| Profile icon (800×800) and banner (2048×1152) | `branding\` | `python branding.py` |
| Thumbnails (1080×1920 and 1280×720) | `thumbnails\` | `python thumbs.py stories\story1.json` (add several files to do many) |
| Titles, alternatives, description rules, tags, pinned comment | `YOUTUBE_METADATA.md` and the `"meta"` block of each story | copy from `out\<name>_youtube.txt` after rendering |

For every new story, add a `"thumb"` block to its JSON, for example:
`"thumb": {"line1": "उल्टी घड़ी", "line2": "कल शाम 6 बजे?", "mood": "scared", "mouth": 5}`
(`mood`: scared / sad / happy / neutral. `mouth` 0–5.)

---

## 7. Folder layout

```
shorts\
  shorts.py            the renderer
  thumbs.py            makes thumbnails from the story JSON
  branding.py          makes the channel icon and banner
  README.md            this file
  CHANNEL.md           channel name, About text, settings
  YOUTUBE_METADATA.md  titles, tags, thumbnails and reach checklist
  STORY_LOG.md         every story made (prevents repeats)
  branding\            icon + banner PNGs
  thumbnails\         portrait + landscape thumbnail PNGs
  fonts\               NotoSansDevanagari.ttf (needed for Hindi captions)
  music\               your royalty-free tracks
  stories\             one .json per video
  out\                 finished .mp4 + _youtube.txt
```

---

## 8. Honest limits (read once)

- Animation is **simple 2D cartoon motion** (moving mouth, bobbing, props, zoom, transitions). It is not studio-level character animation.
- No sound effects library yet. Music is your tracks or a generated drone.
- The voice is an AI voice from Microsoft's free service via `edge-tts`. It can mispronounce some words, and it is an unofficial client, so it could change or stop working.
- Claude cannot upload to YouTube or run by itself on a schedule. You start each batch.
- Check YouTube's current rules on AI-generated and mass-produced content before monetising. Channels with near-identical videos can be limited, so vary the visuals and add your own creative touch.

---

## 9. If you switch Claude account / start a new chat

Claude does **not** remember earlier chats across accounts. This folder is the memory. Paste the block below as your first message, then attach `README.md`, `STORY_LOG.md` and `shorts.py` (or open `C:\Codebase\shorts` in Claude Code / Cowork).

> I run a Hindi storytelling YouTube Shorts channel. The folder `C:\Codebase\shorts` has a renderer (`shorts.py`) that turns story JSON files into 1080x1920 MP4s with Hindi edge-tts voice, animated 2D scenes, captions and music. Read `README.md`, `STORY_LOG.md` and one example in `stories\`. Each day I need 3 new original stories (mystery, horror, emotional twist), 35–60 seconds, natural Devanagari Hindi, strong 2-second hook, surprising ending. Do not repeat anything in `STORY_LOG.md`. For each story give me: the complete JSON in the same format, plus the title with emojis, SEO description, hashtags and tags inside `meta`. Be honest about anything you cannot do (for example, rendering needs internet access to Microsoft's voice service). After I confirm, add the new stories to `STORY_LOG.md`.





use this to generate vide0: ./render.sh stories/story2.json
use this to upload video: python upload.py stories/story1.json