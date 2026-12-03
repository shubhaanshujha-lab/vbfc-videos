# VBFC वीडियो मॉड्यूल — एक बार का सेटअप

**कैसे चलता है:** post.vbfc.org.in के "🎬 वीडियो बनाएँ" पेज पर विषय या पूरा टेक्स्ट देते हैं → GitHub (मुफ़्त) पर वीडियो बनता है (स्क्रिप्ट: Gemini, आवाज़: Google Text-to-Speech, दृश्य: स्टॉक + AI + डिज़ाइन स्लाइड) → वीडियो उसी पेज पर आ जाता है → आप देखकर "तीनों जगह पोस्ट करें" दबाते हैं।

## भाग 1 — चाबियाँ (3 में से 2 मुफ़्त)
| चाबी | कहाँ से | नाम (GitHub secret) |
|---|---|---|
| Gemini (स्क्रिप्ट लिखना) | aistudio.google.com/apikey → Create API key → **"Create key in new project"** (बिलिंग जुड़ा न हो, तभी मुफ़्त चलता है) | `GEMINI_API_KEY` |
| **Claude API (सबसे अच्छी हिंदी; पेड)** | console.anthropic.com → API keys → Create key; पहले वहीं Billing में छोटे credits डालने पड़ते हैं (claude.ai की सब्सक्रिप्शन से अलग है)। मॉडल बदलना हो तो secret `ANTHROPIC_MODEL` (जैसे `claude-haiku-5-5` सस्ता, `claude-sonnet-5-5` बेहतर) | `ANTHROPIC_API_KEY` |
| **Groq (बिना बिलिंग का विकल्प / बैकअप)** | console.groq.com/keys → Create API key (कार्ड नहीं लगता)। हिंदी Gemini जितनी निखरी नहीं, पर काम चलाऊ अच्छी है | `GROQ_API_KEY` |
| Google आवाज़ | Google Cloud (प्रोजेक्ट "VBFC Poster") → APIs & Services → Library → **Cloud Text-to-Speech API → Enable** → Credentials → Create credentials → API key → "Restrict key" में सिर्फ़ Text-to-Speech API चुनें। (NewsBot में जो `tts_api_key` है, वही चलेगी।) Billing खाता जुड़ा होना चाहिए; हर महीने की मुफ़्त सीमा के बाद ही ख़र्च लगता है, 5 मिनट के वीडियो का ख़र्च मामूली है। | `GOOGLE_TTS_KEY` |
| Pexels (असली फ़ोटो/क्लिप) | pexels.com/api → मुफ़्त API key | `PEXELS_API_KEY` |

**बिना बिलिंग:** Google आवाज़ (`GOOGLE_TTS_KEY`) के लिए Billing खाता चाहिए। वह न हो तो इस secret को बनाइए ही मत; मुफ़्त edge-tts हिंदी आवाज़ (स्वरा/मधुर) अपने-आप लग जाएगी। स्क्रिप्ट के लिए Gemini या Groq में से कोई एक काफ़ी है; जितनी key हों, क्रम यह है: Claude → Gemini → Groq (एक विफल हो तो अगला)। Pexels की key न हो तो स्टॉक की जगह AI/डिज़ाइन स्लाइड आती हैं।

## भाग 2 — GitHub
1. GitHub पर नया repository बनाइए, नाम `vbfc-videos`। **Public** रखना बेहतर है: Public repo में Actions के मिनट असीमित और मुफ़्त हैं। इसमें कोई गुप्त चीज़ नहीं है, सब चाबियाँ "Secrets" में रहती हैं।
2. इस zip के अंदर की सारी फ़ाइलें और फ़ोल्डर (`.github`, `assets`, `pipeline`, `worker.py`, `requirements.txt`) repo में **Add file → Upload files** से डालिए → Commit। `.github` फ़ोल्डर दिखना चाहिए।
3. **Settings → Secrets and variables → Actions → New repository secret** में ये बनाइए:
   - `PANEL_URL` = `https://post.vbfc.org.in`
   - `WORKER_KEY` = कम से कम 32 अक्षर की कोई लंबी रैंडम स्ट्रिंग (यही नीचे Hostinger में भी डालनी है)
   - `GEMINI_API_KEY`, `GOOGLE_TTS_KEY`, `PEXELS_API_KEY` (भाग 1 की चाबियाँ)
4. **Actions** टैब खोलिए। "workflows aren't being run" जैसा संदेश आए तो "I understand… enable them" दबाइए।
5. ध्यान: Public repo में 60 दिन तक कोई बदलाव न हो तो GitHub शेड्यूल बंद कर देता है। तब Actions → "VBFC videos" → Enable workflow दबा दीजिए।

## भाग 3 — Hostinger (post.vbfc.org.in)
1. `vbfc_post_update.zip` की फ़ाइलें `public_html` के उसी फ़ोल्डर में डालिए, जहाँ `index.php` है (पुरानी फ़ाइलें बदल जाएँगी)। **`config.php` को मत छूइए, उसे किसी को भेजिए भी मत।**
2. `config.php` में ये पंक्तियाँ जोड़िए:
   ```php
   'worker_key' => 'वही-32+-अक्षर-की-स्ट्रिंग-जो-GitHub-में-WORKER_KEY-है',
   ```
3. hPanel → Advanced → **PHP Configuration → PHP options**: `upload_max_filesize` = `256M`, `post_max_size` = `256M`, `max_execution_time` = `300`। (लंबे वीडियो 50–100 MB तक हो सकते हैं।)
4. `https://post.vbfc.org.in/check.php?key=<cron_key>` खोलकर देखिए: "वीडियो वर्कर: worker_key ठीक" और अपलोड सीमा दिखनी चाहिए।
5. **वैकल्पिक, पर सुविधाजनक:** बटन दबाते ही वीडियो बनना शुरू हो, इसके लिए GitHub → Settings → Developer settings → Personal access tokens → Fine-grained token बनाइए (सिर्फ़ `vbfc-videos` repo, अनुमति **Actions: Read and write**) और `config.php` में:
   ```php
   'gh_token' => 'github_pat_...', 'gh_repo' => 'आपका-यूज़रनाम/vbfc-videos',
   ```
   न भरें तो GitHub हर ≈20 मिनट में ख़ुद देख लेता है, या आप Actions → VBFC videos → Run workflow दबा सकते हैं।

## इस्तेमाल
1. post.vbfc.org.in → **🎬 वीडियो बनाएँ**। विषय/टेक्स्ट लिखिए, शैली, शॉर्ट/लॉन्ग, लंबाई, आवाज़ और दृश्य चुनिए।
2. **शासकीय योजना, इतिहास और रोज़गार** में "पहले स्क्रिप्ट दिखाइए" अपने-आप चुना जाता है: स्क्रिप्ट आने पर तथ्य मिलाइए, सुधारिए, "मंज़ूर" दबाइए, तब वीडियो बनता है। AI तथ्य ग़लत लिख सकता है, इसलिए इन विषयों में यह जाँच ज़रूरी है।
3. वीडियो बनने पर उसी पेज पर चलाकर देखिए। ठीक लगे तो कैप्शन देखकर "पोस्ट की कतार में डालें": आगे वही cron Facebook/Instagram/YouTube पर भेज देता है। ठीक न लगे तो "नए सिरे से बनाएँ"।
4. शॉर्ट = खड़ा 9:16 (Reels/Shorts), लॉन्ग = चौड़ा 16:9 (YouTube/Facebook का सामान्य वीडियो; Instagram Reel पर कटा दिखता है, इसलिए वह डिफ़ॉल्ट में बंद है)।

## जानने लायक
- **AI तस्वीरें:** यथार्थवादी लगें तो प्लेटफ़ॉर्म पर "AI-generated / altered content" का लेबल लगाइए।
- **संगीत:** पार्श्व-संगीत कोड ख़ुद बनाता है, इसलिए कॉपीराइट का झंझट नहीं। अपना लाइसेंस वाला mp3 चाहिए तो `assets/music/` में रख दीजिए।
- **YouTube:** जब तक Google आपके API प्रोजेक्ट का ऑडिट न करे, अपलोड "निजी" ही रहते हैं (पहले बताया जा चुका है)।
- **गति:** 1 मिनट के शॉर्ट में लगभग 3–6 मिनट, 5 मिनट के लॉन्ग में 10–25 मिनट लगते हैं।
- **सुरक्षा:** admin_pass, cron_key, video_token और अब worker_key भी बदलते रहिए, और ये किसी के साथ साझा न कीजिए।

## नया: Pollinations मुफ़्त key (AI चित्र तेज़ और भरोसेमंद)
बिना key के AI चित्र लगभग हर 45 सेकंड में एक ही बनता है, इसलिए कई दृश्य बिगड़ जाते हैं। key से यह रुकावट घटती है।
1. https://enter.pollinations.ai पर GitHub/Google से मुफ़्त खाता बनाइए (आप ख़ुद, यह किसी को न बताइए)।
2. वहाँ "API Keys" में नई key बनाइए (`sk_...` जैसी)।
3. GitHub → repo `vbfc-videos` → Settings → Secrets and variables → Actions → New secret: नाम `POLLINATIONS_API_KEY`, मान वही key।
4. बस। वर्कर अपने-आप key इस्तेमाल करेगा; key न हो तो पुराना बेनाम तरीक़ा चलता रहेगा।
(मुफ़्त योजना की सीमाएँ बदल सकती हैं; सीमा पूरी होने पर वर्कर डिज़ाइन स्लाइड से काम चला लेता है।)

## नया: वीडियो की शैली (लुक)
"वीडियो की शैली" में: असली फ़ोटो (डॉक्यूमेंट्री), कार्टून, बच्चों वाला, बॉलीवुड, हॉलीवुड सिनेमैटिक, पिक्सर जैसा 3D, एनीमे, कॉमिक, वॉटरकलर, गोंड/बस्तर लोक-कला, फ़्लैट इलस्ट्रेशन।
- "असली" के अलावा हर शैली AI चित्र से बनती है (स्टॉक फ़ोटो में कार्टून नहीं होते); आपकी अपनी फ़ोटो/वीडियो फिर भी लगती हैं।
- ये किसी असली फ़िल्म/स्टूडियो/पात्र की नक़ल नहीं; सिर्फ़ मिलता-जुलता अंदाज़ है।

## नया: भाषाएँ
- पक्की आवाज़ के साथ: हिंदी, English, मराठी, बांग्ला, तमिल, गुजराती, तेलुगु; छत्तीसगढ़ी (देवनागरी में लिखी, आवाज़ हिंदी की — उच्चारण कुछ हिंदी जैसा रहेगा)।
- ओड़िया: पर्दे/कैप्शन ओड़िया लिपि में; Google/edge में ओड़िया आवाज़ नहीं, इसलिए आवाज़ हिंदी उच्चारण में (AI साथ में देवनागरी उच्चारण-पाठ बनाता है)।
- प्रायोगिक: गोंडी, हल्बी, भतरी — AI इनमें कम सधा है, शब्द ग़लत हो सकते हैं। इसलिए इनकी स्क्रिप्ट हमेशा "जाँचने के लिए" रुकती है; किसी जानकार से पढ़वाकर ही मंज़ूर करें।
- Google की TTS API में वे भाषाएँ पहले से हैं; आपकी GOOGLE_TTS_KEY से चलेंगी। workflow में `fonts-noto-core` जुड़ गया है ताकि तेलुगु/ओड़िया/बांग्ला/तमिल/गुजराती अक्षर ठीक दिखें।
