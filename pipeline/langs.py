"""वीडियो की भाषाएँ। कुंजियाँ पैनल (vopts.php) जैसी ही हैं।
tts: (Google भाषा-कोड, {लिंग: Google आवाज़}, {लिंग: edge-tts आवाज़}) — None हो तो हिंदी आवाज़ बरती जाती है।
translit: True हो तो AI से 'voice_text' (देवनागरी में उसी का उच्चारण) भी माँगते हैं, ताकि हिंदी आवाज़ पढ़ सके।"""

LANGS = {
    "hi": dict(name="Hindi", wps=2.1, tts=None, tag="hi",
               note="Devanagari, simple spoken Hindi (not bookish Sanskritised), short sentences."),
    "en": dict(name="English", wps=2.6, tts=None, tag="en", note="Simple Indian English, short sentences."),
    "cg": dict(name="Chhattisgarhi", wps=2.1, tts=None, tag="hi",
               note="Natural spoken Chhattisgarhi written in Devanagari (e.g. 'हावय', 'का', 'तोर', 'हमर', 'नइ', 'करथें'). "
                    "Keep it simple and as a villager would say it; avoid heavy Hindi bookish words."),
    "te": dict(name="Telugu", wps=1.7, tag="te", note="Telugu script, simple spoken Telugu.",
               tts=("te-IN", {"female": "te-IN-Standard-A", "male": "te-IN-Standard-B"}, {"female": "te-IN-ShrutiNeural", "male": "te-IN-MohanNeural"})),
    "mr": dict(name="Marathi", wps=1.9, tag="mr", note="Devanagari, simple spoken Marathi.",
               tts=("mr-IN", {"female": "mr-IN-Wavenet-A", "male": "mr-IN-Wavenet-B"}, {"female": "mr-IN-AarohiNeural", "male": "mr-IN-ManoharNeural"})),
    "bn": dict(name="Bengali", wps=1.9, tag="bn", note="Bengali script, simple spoken Bengali.",
               tts=("bn-IN", {"female": "bn-IN-Wavenet-A", "male": "bn-IN-Wavenet-B"}, {"female": "bn-IN-TanishaaNeural", "male": "bn-IN-BashkarNeural"})),
    "ta": dict(name="Tamil", wps=1.6, tag="ta", note="Tamil script, simple spoken Tamil.",
               tts=("ta-IN", {"female": "ta-IN-Wavenet-A", "male": "ta-IN-Wavenet-B"}, {"female": "ta-IN-PallaviNeural", "male": "ta-IN-ValluvarNeural"})),
    "gu": dict(name="Gujarati", wps=1.9, tag="gu", note="Gujarati script, simple spoken Gujarati.",
               tts=("gu-IN", {"female": "gu-IN-Wavenet-A", "male": "gu-IN-Wavenet-B"}, {"female": "gu-IN-DhwaniNeural", "male": "gu-IN-NiranjanNeural"})),
    # ओड़िया: Google/edge में ओड़िया आवाज़ नहीं — पर्दे पर ओड़िया लिपि, आवाज़ हिंदी उच्चारण में
    "or": dict(name="Odia", wps=2.0, tts=None, tag="or", translit=True,
               note="Odia script, simple spoken Odia."),
    # प्रायोगिक: देवनागरी में लिखी जाती हैं, आवाज़ हिंदी की
    "gon": dict(name="Gondi (Chhattisgarh/Bastar, written in Devanagari)", wps=2.0, tts=None, tag="hi", experimental=True,
                note="Best-effort Gondi in Devanagari as spoken around Bastar. Use only words you are confident of; "
                     "where unsure use simple Hindi. Keep sentences very short."),
    "hlb": dict(name="Halbi (Bastar, written in Devanagari)", wps=2.0, tts=None, tag="hi", experimental=True,
                note="Best-effort Halbi in Devanagari as spoken in Bastar. Use only words you are confident of; "
                     "where unsure use simple Hindi/Chhattisgarhi. Keep sentences very short."),
    "bhx": dict(name="Bhatri (Bastar, written in Devanagari)", wps=2.0, tts=None, tag="hi", experimental=True,
                note="Best-effort Bhatri in Devanagari as spoken in Bastar. Use only words you are confident of; "
                     "where unsure use simple Hindi/Chhattisgarhi. Keep sentences very short."),
}

OUTRO = {
    "cg": {"headline": "VBFC ल फ़ॉलो करव", "sub": "vbfc.org.in",
           "narration": "अइसन अउ बढ़िया जानकारी बर वी बी एफ सी वेलफ़ेयर फ़ाउंडेशन ल फ़ॉलो करव, अउ ए वीडियो ल अपन मन संग साझा करव।"},
    "te": {"headline": "VBFC ని ఫాలో అవ్వండి", "sub": "vbfc.org.in",
           "narration": "ఇలాంటి మరిన్ని ఉపయోగకరమైన విషయాల కోసం వీ బీ ఎఫ్ సీ వెల్ఫేర్ ఫౌండేషన్‌ను ఫాలో అవ్వండి, ఈ వీడియోను మీ వారితో పంచుకోండి."},
    "mr": {"headline": "VBFC ला फॉलो करा", "sub": "vbfc.org.in",
           "narration": "अशा आणखी उपयुक्त माहितीसाठी व्ही बी एफ सी वेल्फेअर फाउंडेशनला फॉलो करा आणि हा व्हिडिओ आपल्या माणसांसोबत शेअर करा."},
    "bn": {"headline": "VBFC-কে ফলো করুন", "sub": "vbfc.org.in",
           "narration": "এমন আরও দরকারি তথ্যের জন্য ভি বি এফ সি ওয়েলফেয়ার ফাউন্ডেশনকে ফলো করুন এবং এই ভিডিওটি আপনজনদের সঙ্গে শেয়ার করুন।"},
    "ta": {"headline": "VBFC-ஐ பின்தொடருங்கள்", "sub": "vbfc.org.in",
           "narration": "இது போன்ற பயனுள்ள தகவல்களுக்கு வி பி எஃப் சி வெல்ஃபேர் ஃபவுண்டேஷனை பின்தொடருங்கள், இந்த வீடியோவை உங்கள் உறவினர்களுடன் பகிருங்கள்."},
    "gu": {"headline": "VBFC ને ફૉલો કરો", "sub": "vbfc.org.in",
           "narration": "આવી વધુ ઉપયોગી માહિતી માટે વી બી એફ સી વેલ્ફેર ફાઉન્ડેશનને ફૉલો કરો અને આ વીડિયો પોતાના લોકો સાથે શેર કરો."},
    "or": {"headline": "VBFC କୁ ଫଲୋ କରନ୍ତୁ", "sub": "vbfc.org.in", "voice_text": "ऐसन और उपयोगी जानकारी पाइँ भी बी एफ सी वेलफ़ेयर फ़ाउंडेशन कू फ़ॉलो करन्तु, ए भिडियो कू आपणंक लोकमानंक सहित साझा करन्तु।",
           "narration": "ଏପରି ଆଉ ଉପଯୋଗୀ ସୂଚନା ପାଇଁ ଭି ବି ଏଫ୍ ସି ୱେଲଫେୟାର ଫାଉଣ୍ଡେସନ୍‌କୁ ଫଲୋ କରନ୍ତୁ ଏବଂ ଏହି ଭିଡିଓକୁ ଆପଣଙ୍କ ଲୋକମାନଙ୍କ ସହ ସେୟାର କରନ୍ତୁ।"},
}
for _k in ("gon", "hlb", "bhx"):
    OUTRO[_k] = OUTRO["cg"]


def info(lang: str) -> dict:
    return LANGS.get(lang) or LANGS["hi"]
