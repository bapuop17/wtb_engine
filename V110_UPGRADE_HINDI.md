# WTB Engine V110 — क्या बदला (पहले यह पढ़ो)

पुराना सब कुछ वैसा ही है: वही workflow, वही secrets, वही schedule, वही upload/history system।
सिर्फ़ वो हिस्से upgrade किए हैं जिनसे video में गड़बड़ हो रही थी।

## 1. तुम्हारे live videos में जो गड़बड़ मिली (और fix)

मैंने channel का "Why Nvidia's China Strategy Angers US Lawmakers" video frame-by-frame देखा:

| Video में क्या दिखा | असली वजह (code में) | V110 में |
|---|---|---|
| 2:48 पर **"80% COMPLIANCE TIMELINE"** | कोई number न मिले तो code अपने-आप **80%** लिख देता था | Number तभी दिखेगा जब वही number research के source में हो |
| 1:30 पर chart **T-6 … PEAK … NOW** | Data न हो तो code **नकली curve** बना देता था | Chart सिर्फ़ असली, verified data से |
| Footage की जगह काला screen + text | Narration में number आते ही footage हटाकर graphic लगा देता था | Real footage/photo screen पर रहती है; graphic ~4-6 sec बाद वापस footage पर जाता है |
| "THE CORE QUESTIONS" card 13+ sec freeze | Chapter card पूरे beat तक अटका रहता था | Card ~4-6 sec, फिर footage |
| 2:10 पर लगभग खाली काला frame | Media नहीं मिला तो भी "footage के ऊपर text" वाला design लगता था | Media न हो तो उस beat के sourced claim वाला news card दिखता है |
| "PHASE 01/02/03", "ACTOR 01", "TRIGGER → GLOBAL IMPACT" | Data कम हो तो placeholder text भर देता था | Placeholder हटाए गए |
| SFX लगभग सुनाई नहीं देते थे | SFX music के अंदर mix होकर 8% volume + ducking में दब जाते थे | SFX अलग track पर; voice के नीचे भी सुनाई देंगे |
| Photo beat में 10-15 sec एक ही photo | Extra photos download होते थे पर use नहीं होते थे | हर ~3.5 sec पर अगली real photo (crossfade के साथ) |
| News article की असली photos | Download होती थीं, कभी use नहीं होती थीं | Opening beats + thumbnail में यही real event photo |
| Gemini photo check | Bug: image की जगह file path भेजता था, check कभी चला ही नहीं | Fix — गलत/watermark/meme photo reject होगी |

## 2. नए YouTuber वाले features

- **Subtitles (long video में burned-in):** साफ़ white text, black outline, बोला जा रहा word पीला highlight।
- **End में outro (~12 sec):** "…subscribe to World Talk Brief…" बोलेगा + animated SUBSCRIBE button, bell, channel name, handle।
- **Shorts के end में CTA:** "Want the full story? The complete video is on World Talk Brief. Tap our channel name below…" + स्क्रीन पर "WATCH THE FULL VIDEO" card और नीचे channel name की तरफ़ arrow।
- **Subscribe nudge:** video के ~30% पर कोने में छोटा animated Subscribe button (बिना आवाज़ के)।
- **Channel bug:** ऊपर दाएँ कोने में छोटा "● WORLD TALK BRIEF"।
- **Research → Story brief:** script से पहले AI एक "story brief" बनाता है (angle, hook, central question, viewer को क्यों फ़र्क पड़ता है, 3-5 insights, counterpoint, आगे क्या देखना है)। Output में `story_brief.json`।
- **Script tone:** smart YouTuber वाला — "you/we", सवाल, analogies, open loops, chapter के end में takeaway, हल्का wit (मौत/युद्ध/disaster पर कभी मज़ाक नहीं)। 2-3 beat में एक बार "World Talk Brief" नाम।
- **Description:** ऊपर Subscribe link, Shorts में ऊपर "▶ Watch the full video" link, आख़िर में hashtags। अब description बहुत लंबी होने पर पूरा run fail नहीं होगा (sources छोटे कर देगा)।
- **Captions upload:** `captions.srt` YouTube पर भी upload करने की कोशिश करेगा। अगर तुम्हारे token में permission नहीं है तो सिर्फ़ warning आएगी, video upload पर कोई असर नहीं।
- Shorts में source/credit line अब YouTube के title वाले हिस्से के नीचे नहीं छिपेगी।
- Long video छोटा (2-3 min) बन रहा था; Part-2 script अब 8+ beats पर भी चलेगा, तो video ज़्यादा लंबे बनेंगे।

## 3. GitHub में कैसे डालें

1. ZIP extract करो → अंदर `wtb_engine-main` folder की **सारी files** अपनी repo के root में replace करो (`.github` folder भी)।
2. Commit + push करो। Secrets कुछ नहीं बदलने।
3. Actions में **"WTB Studio - Code Checks"** run होगा — ये green होना चाहिए।
4. फिर **पहली बार manually "preview" mode** में run करो (Actions → workflow → Run workflow → mode: `preview`)।
   अब preview में **`WTB-Preview-Video-…` artifact** मिलेगा जिसमें `documentary.mp4`, `short.mp4`, `thumbnail.jpg` होंगे — download करके देखो।
5. पसंद आए तो schedule पहले की तरह अपने-आप publish करता रहेगा।

**ध्यान दो:** schedule (हर 3 घंटे) पहले जैसा ही है, यानी push करने के बाद अगला scheduled run सीधे **publish** करेगा।
अगर पहले सिर्फ़ preview देखना है, तो push से पहले repository Variable `WTB_PRIVACY` = `unlisted` रख दो, और preview पसंद आने के बाद हटा दो।

## 4. ON/OFF switches (`studio_config.json`)

```
"channel_outro": true        end-card outro
"short_cta": true            Shorts का "watch full video" end
"subscribe_nudge": true      बीच में subscribe pop-up
"channel_bug": true          कोने में channel नाम
"burn_long_captions": true   long video में subtitles
"upload_captions": true      SRT YouTube पर upload
"sfx": true                  sound effects
"music_volume": 0.12         background music (पहले 0.08 था)
"sfx_volume": 0.9
"max_vision_checks": 14      Gemini photo checks per run
"legacy_gate_hacks": false   पुराना "graphic का screenshot बनाकर footage गिनना" hack (true = पुराना behaviour)
```
कोई feature पसंद न आए तो बस उसे `false` कर दो।

## 5. ईमानदारी वाली बातें

- मेरे computer पर FFmpeg/NumPy install नहीं हो पाया, इसलिए full video render मैं locally नहीं चला सका।
  Pure-Python वाले 12 नए tests locally pass हुए हैं, और outro/subtitles/CTA के frames render करके देखे हैं।
  बाकी rendering tests (सभी 20 VFX types × media के साथ/बिना) GitHub पर `tests/test_v110_upgrade.py` में चलेंगे — workflow में ये **production से पहले** चलते हैं, तो कुछ टूटा तो upload होने से पहले ही रुक जाएगा।
- **Security:** `wtb_engine.py` और `studio/media.py` में एक **Serper API key code के अंदर hard-coded** है। अगर repo public है तो ये key सबको दिख रही है। Serper पर नई key बनाओ, उसे GitHub Secret `SERPER_API_KEY` में डालो और पुरानी key बंद कर दो। (मैंने code से नहीं हटाई ताकि अभी कुछ बंद न हो।)
- YouTube/Google से डाउनलोड की गई दूसरे channels की news footage पर copyright claim का risk पहले जैसा ही है।
