# YouTube metadata pack (titles, descriptions, tags, thumbnails)

> **Honest note:** nobody can guarantee "top reach". On Shorts the biggest factors are viewers *not swiping away in the first 2 seconds*, watching to the end (or replaying), and sharing. Titles, descriptions and tags help YouTube understand and search for the video, but they are secondary. Use this pack as a strong starting point, then keep what works in YouTube Studio → Analytics.

## What drives reach (checklist for every Short)
- [ ] Hook in the first 2 seconds (all three scripts open with an impossible or shocking line)
- [ ] 35–55 s long, ending with a twist so people watch to the end
- [ ] Title: the hook comes first, ideally under about 60 characters, one emoji at the start
- [ ] Description: first line repeats the hook with keywords; put `#Shorts` plus 2–4 other hashtags at the end (YouTube shows the first 3 above the title)
- [ ] Ask one easy question in the pinned comment so people reply
- [ ] Add the video to its playlist; use the same category and language every time
- [ ] Post at the same times daily so viewers get used to it (see README timetable)
- [ ] Answer the "altered or synthetic content" question honestly. Check YouTube's current policy on AI voices and AI content when you upload.

## Thumbnails
Files are in `thumbnails\`:
| File | Size | Use |
|---|---|---|
| `storyN_portrait.png` | 1080×1920 | Reels/Instagram/Facebook cover, or a cover frame for the Short |
| `storyN_landscape.png` | 1280×720 | YouTube Studio custom thumbnail (shows on your channel page, in search and when the link is shared) |

Shorts normally take their thumbnail from a frame of the video. I'm not sure that your Studio version offers a custom thumbnail upload for Shorts, so check on your upload screen. Regenerate any thumbnail with `python thumbs.py stories\storyN.json`; the big text is the `"thumb"` block in the story file.

---

## Video 1 — Mystery · `story1` · post ~1:00 PM
**Title (use this):** ⏰ उल्टी चलती घड़ी का रहस्य… 30 दिन बाद क्या हुआ?
**Alternatives:**
- कबाड़ी से ख़रीदी घड़ी, और शुरू हुई उल्टी गिनती 😱
- ⏰ Hindi Mystery Story: उल्टी घड़ी का राज़
- उस घड़ी में 30 दिन की गिनती क्यों थी? 🔔

**Thumbnail text:** उल्टी घड़ी / कल शाम 6 बजे?
**Description, tags, pinned comment:** in `stories\story1.json` → they are written to `out\story1_youtube.txt` when you render.

## Video 2 — Horror · `story2` · post ~9:00 PM
**Title (use this):** 🛗 लिफ़्ट में तीसरी मंज़िल का बटन… बिल्डिंग में हैं सिर्फ़ 2 मंज़िलें! 😨
**Alternatives:**
- रात 2 बजे लिफ़्ट में दिखा वो बटन 😱 (Hindi Horror)
- 🛗 वो लिफ़्ट जो आपको लौटने नहीं देती
- तीसरी मंज़िल का बटन किसने बनाया? 👻

**Thumbnail text:** तीसरी मंज़िल / का बटन!
**Settings:** Audience "not made for kids". YouTube may age-restrict horror; that's fine.

## Video 3 — Emotional twist · `story3` · post ~6:00 PM
**Title (use this):** 🫓 आधी रोटी का क़र्ज़… अम्मा ने पूरी ज़िंदगी चुकाया 😭
**Alternatives:**
- एक आधी रोटी और लोहे का डिब्बा 🥹 (Emotional Hindi Story)
- 😭 अम्मा का आख़िरी तोहफ़ा
- आधी रोटी का क़र्ज़: रुला देने वाली कहानी

**Thumbnail text:** आधी रोटी / का क़र्ज़

---

## For every new story (template)
1. **Title:** `[1 emoji] [hook with the strange detail]… [question or number]` (about 45–60 characters)
2. **Description line 1:** one-sentence teaser with the key topic words, without giving away the twist
3. **Description line 2:** "यह एक Hindi [mystery / horror / emotional] story ([हिंदी नाम]) है।"
4. **CTA:** 🔔 channel name + "रोज़ 3 नई हिंदी कहानियाँ" + one question for comments
5. **Hashtags (end):** `#Shorts` + category tag + `#हिंदीकहानी` (3–5 total)
6. **Tags (under 500 characters):** 5 Hindi (Devanagari) + 8 Roman-letter Hinglish terms people actually type (`kahani`, `darawani`, `bhutiya`, `rahasya`) + 2 story-specific terms + the channel name
7. **Thumbnail:** two lines, max 3 words each, yellow top line, white second line, shocked or sad face
