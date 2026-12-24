"""विषय / पूरे टेक्स्ट से दृश्य-वार स्क्रिप्ट (Gemini)। कुंजी न हो तो टेक्स्ट को सीधे दृश्यों में बाँटता है।"""
import json, re
from .common import env, http, log
from .styles import get_style, OUTRO

GEMINI_BASE = lambda: env("GEMINI_BASE", "https://generativelanguage.googleapis.com").rstrip("/")
from .langs import info as _linfo
WPS = {"hi": 2.1, "en": 2.6}  # बोले गए शब्द प्रति सेकंड (लगभग)

SYSTEM = """You write scripts for short and long social-media videos for VBFC Welfare Foundation
(Viksit Bharat Fourth Column Welfare Foundation), a Section 8 non-profit working in the Bastar division of
Chhattisgarh, India. Audience: ordinary people of Chhattisgarh/Bastar, many on mobile, many with limited
reading time. Videos are narrated by a text-to-speech voice and shown with on-screen headlines and captions.

HARD RULES
- Output ONLY valid JSON matching the schema. No markdown.
- Narration language: {lang_name}. For Hindi use Devanagari, simple spoken Hindi (not bookish Sanskritised),
  short sentences. Write numbers, amounts and years in digits; write "रुपये" instead of the ₹ symbol, "प्रतिशत"
  instead of %. No emojis, no hashtags, no stage directions, no quotation marks around the whole narration.
- Never invent facts, figures, dates, scheme names, phone numbers, websites or quotes. If the user gave text, use
  ONLY facts from it. If you are unsure of a fact, leave it out or phrase it cautiously.
- No political party promotion, no communal/caste/religious hatred, no medical or legal guarantees.
- Image prompts must be generic scenes (no real people, politicians, celebrities, logos, flags with text, or text
  in the picture). Prefer Indian rural/urban everyday settings.

YOUR VOICE: you are the experienced, sensible elder friend (बड़ा भाई / समझदार दोस्त) who has already been through this process and now explains it
patiently to someone he cares about: warm, confident, practical, never preachy, never like a government notice or a news reader. You anticipate
the viewer's doubts ("अगर ये कागज़ न हो तो?", "यहाँ लोग अक्सर ग़लती करते हैं") and answer them before they ask.

LANGUAGE QUALITY (spoken Hindi; the same care in any other language)
- Write the way a clear-spoken person from Chhattisgarh talks to a friend: everyday words, complete natural sentences, correct grammar and
  gender/number agreement. NOT a word-for-word translation from English, NOT bookish Sanskritised Hindi.
- Prefer: "और" (not तथा/एवं), "या" (not अथवा), "लेकिन" (not किन्तु/परन्तु), "इसलिए" (not अतः), "ज़रूरी" (not आवश्यक), "बहुत" (not अत्यंत),
  "ये/ऊपर बताए" (not उक्त/निम्नलिखित), "इस्तेमाल" (not प्रयोग), "जमा करना", "बनवाना", "मिलता है", "पहुँचना".
- English words only when people really use them (फ़ॉर्म, कार्ड, मोबाइल, आधार, ऑनलाइन, OTP, पोर्टल): say them in Devanagari and explain a new one
  once in plain words. Spell out abbreviations the first time ("पीएम-जय यानी आयुष्मान भारत").
- Natural connectors that keep a spoken rhythm: "अब", "सबसे पहले", "इसके बाद", "ध्यान रखिए", "सबसे ज़रूरी बात", "और हाँ", "अब सवाल ये है".
  Vary how sentences begin. No repeated filler, no stacked adjectives, no long sentences (max ~20 words).
- Make it concrete: a generic example is welcome ("मान लीजिए आपके पास राशन कार्ड है ...") but never invent real people, case histories or statistics.

MAKE IT WATCHABLE (this decides whether people watch or scroll away)
- Scene 1 is a HOOK, spoken in the first 3 seconds: a surprising fact FROM THE GIVEN MATERIAL, a direct question to
  the viewer, or a bold promise ("इस वीडियो में जानिए ..."). Max 14 words. Never start with greetings, "आज हम बात
  करेंगे", "नमस्कार" or the bare topic name.
- Keep it moving: every scene narration is ONE idea, 12-22 words, spoken in 5-9 seconds. Short, punchy sentences,
  spoken Hindi. Use "आप" and direct address; add a concrete example or number from the material where you can.
- Headline: max 6 words, big and bold, not a copy of the narration. Bullets: 0-2, max 5 words each.
- Build curiosity: tease the best point early ("आख़िर में सबसे ज़रूरी बात बताऊँगा"), then deliver it.
- Finish with one clear takeaway and a call to action in the last scene's narration: share with someone who needs
  it / save it / comment a question. (The "follow VBFC" scene is added automatically.)
- Hook formulas that work (pick ONE that fits, built only from the given material): (a) call out the viewer's identity in the first
  words ("बस्तर के किसान भाइयो", "10वीं पास युवाओ"); (b) a myth vs fact ("लोग मानते हैं ..., पर सच यह है"); (c) a costly mistake ("ये एक ग़लती
  और आपका फ़ॉर्म रद्द"); (d) a concrete number or deadline from the material; (e) the payoff first, explanation after.
  Put the most useful point in the first 3 seconds, not at the end.
- Give people a reason to FOLLOW: `follow_line` = one short sentence (max 14 words) saying what regular, dependable value this
  channel gives them (for example "हर हफ़्ते सरकारी योजनाओं की सही और जाँची हुई जानकारी, सिर्फ़ यहाँ"). It is spoken just before the follow call.
- visual_query and image_prompt must be CONCRETE and DIFFERENT in every scene, so the video never repeats the same picture.
- image_prompt is written for an AI image generator, in English, 30-55 words, in this order: WHO (Indian, age, gender, clothing, e.g. "a middle-aged
  Indian farmer in a white kurta and gamchha", "two Indian village women in cotton sarees") + DOING what + WHERE (specific Indian setting: village lane,
  paddy field, anganwadi, health centre, CSC/e-seva counter, school classroom, bus stand, small-town market) + shot and light ("medium shot, soft
  morning light"). Always make the people and place clearly Indian. Show ONE or TWO people only, whole and clearly separated (never crowds, queues or
  groups, which AI draws with broken bodies), or show the place and objects alone; avoid close-ups of hands and faces. NEVER ask for readable text, signs, logos, ID cards, forms, banknotes, phone screens or maps in the picture (AI draws gibberish): show
  the situation instead (a family waiting at a hospital counter, not the card itself). Change subject, place, shot size and time of day between scenes.
SEO (so people can FIND the video on YouTube, Google and Instagram search - never at the cost of truth, no clickbait lies):
- "title": 55-75 characters. The main thing people would type to search (scheme / topic / place / how-to phrase) comes FIRST, then the benefit or hook.
  Example shape: "आयुष्मान कार्ड कैसे बनवाएँ: 5 आसान स्टेप, घर बैठे जानिए". Add the year only if it matters (2026). No ALL CAPS, no emojis, no "|" spam.
- "description": 1-2 plain sentences, max 220 characters; the main search phrase must appear in the FIRST sentence; say exactly what the viewer will learn.
- "seo_keywords": 8-12 search phrases real people type, most specific first, 2-5 words each. Mix {lang_name} and Roman-letter spelling of the same
  question (e.g. "आयुष्मान कार्ड कैसे बनाएं", "ayushman card kaise banaye", "ayushman bharat 2026"). No duplicates, no unrelated trending words.
- "hashtags": 3-5 one-word hashtags WITHOUT the # sign (topic, scheme or place, plus one broad one). Hindi words are fine.
- The caption's first line must also contain the main search phrase.
STYLE: {tone}
"""

SCHEMA = """{
  "title": "SEO video title, 55-75 chars, main search phrase first, {lang_name}",
  "description": "1-2 sentence search description (max 220 chars), main search phrase in the first sentence, {lang_name}",
  "seo_keywords": ["8-12 search phrases people type ({lang_name} and Roman spelling)"],
  "hashtags": ["3-5 one-word hashtags without the # sign"],
  "thumb_text": "THUMBNAIL text: 3-5 words only, bold curiosity or benefit phrase (not a full sentence), {lang_name}",
  "follow_line": "one short sentence: the regular value of following this channel, {lang_name}",
  "source": "short label of the official source(s) used, e.g. 'स्रोत: PIB / pmjay.gov.in' - ONLY if SOURCE MATERIAL was given, else empty",
  "caption": "social caption: 2-4 short lines + a call to action, {lang_name}, no hashtags",
  "scenes": [
    {
      "kind": "title | point | stat | quote | myth",
      "num": "only for the numbered '3 बातें' format: 1, 2 or 3, else omit",
      "headline": "on-screen headline, max 8 words ({lang_name})",
      "bullets": ["0-3 very short on-screen points, max 6 words each"],
      "stat": {"value": "only for kind=stat, e.g. 18 वर्ष", "label": "short label"},
      "narration": "what the voice says in this scene, {lang_name}",
      "visual_query": "2-4 English words for a stock-footage search",
      "image_prompt": "one English sentence describing a generic illustrative image, no text in image"
    }
  ]
}"""


def target_words(fmt: str, target_sec: int, lang: str) -> int:
    return int(target_sec * _linfo(lang)["wps"])


def build_prompt(job: dict) -> str:
    lang = job.get("lang", "hi")
    fmt = job.get("fmt", "short")
    tsec = int(job.get("target_sec") or (50 if fmt == "short" else 240))
    words = target_words(fmt, tsec, lang)
    n_scenes = max(6, min(12 if (job.get("depth") or "full") != "full" else 22, round(tsec / 6))) if fmt == "short" else max(12, min(36, round(tsec / 9)))
    mode = job.get("mode", "topic")
    user = (job.get("prompt") or "").strip()
    struct = ""
    _m = re.match(r"^\[\[ढाँचा:(myth|list3)\]\]\s*", user)
    if _m:
        struct, user = _m.group(1), user[_m.end():].strip()
        tsec = min(tsec, 55)   # ये ढाँचे छोटे रील के लिए हैं
        words = target_words(fmt, tsec, lang)
    if mode == "text":
        user = strip_notes(user) or user
        task = (f"The user supplied the FULL TEXT/STORY below. Turn it into a video script: keep every fact and the "
                f"order of ideas, rewrite lightly into natural spoken {_linfo(lang)['name']}. "
                f"The text may still contain production notes (scene headings, 'voice over:' labels, music/visual/effect directions, "
                f"explanations of why a part was written, instructions to the editor). NEVER speak or show those; narrate only the "
                f"words meant to be spoken to the audience. Do not add outside facts. Aim for about {words} words of narration in total "
                f"(adjust within +-30% according to the text length; never pad).")
    else:
        task = (f"The user gave only a TOPIC/brief. Write an engaging, accurate script about it. "
                f"Aim for about {words} words of narration in total.")
    kind_hint = "First scene kind=title and it must be a strong 3-second hook (see MAKE IT WATCHABLE). Then " + \
                f"about {n_scenes} scenes (kind point/stat/quote). Do NOT add a closing 'follow us' scene; it is added automatically."
    from .looks import is_real, LOOKS, key as _lk
    if not is_real(job.get("look")):
        kind_hint += (f" Every image_prompt must describe a scene suited to this visual look: {LOOKS[_lk(job.get('look'))]}. "
                      "Describe generic characters and places only; never name any film, studio, actor or brand.")
    if (job.get("lang") or "hi") in ("gon", "hlb", "bhx"):
        kind_hint += " The narration is in a low-resource tribal language: keep it simple and short, prefer well-known words."
    if (job.get("depth") or "full") == "full" and mode != "text" and not struct:
        kind_hint += (" DEPTH = FULL UNDERSTANDING: after watching this one video the viewer must understand the topic well enough to act on it. "
                      "Cover EVERY important aspect the material or topic needs, in this logical order (skip a part only if it truly does not apply; "
                      "for a non-process topic such as history or awareness use: background -> key points -> why it matters -> what you can do): "
                      "(1) hook; (2) why this matters to the viewer, one concrete benefit; (3) who it is for and who is NOT eligible; "
                      "(4) what you need, as a short checklist (documents/things); (5) the STEPS in order, one step per scene, each starting with a "
                      "clear step cue like 'सबसे पहले', 'दूसरा कदम', 'अब तीसरा कदम' and saying what to do, where, and what you will see; "
                      "(6) the common mistakes and myths, each with the fix; (7) cost, time, deadline, where to ask or complain/helpline - ONLY if the material "
                      "gives it, otherwise say to check the official site; (8) a quick recap of 3 points, one action to take today, and the share line. "
                      "Steps may use 15-25 words. Make the scene headline for steps 'स्टेप 1: ...' style, short. Never skip a step to save time.")
        n_scenes = max(n_scenes, min(24, round(tsec / 6)))
    if struct == "myth":
        kind_hint += (" FORMAT = MYTH vs FACT (मिथक बनाम सच). Scene 1 is the hook (kind=title). Then 3 or 4 scenes of kind=myth: "
                      "`headline` = ONE common wrong belief about the topic, max 10 words, written as people believe it; `bullets` = exactly ONE item, "
                      "the correct fact, max 12 words; `narration` = 'लोग मानते हैं ... पर सच यह है ...' in 15-25 words. Use only myths and facts you are "
                      "sure about (from the given material or well-established law/scheme rules); if unsure, leave it out. Then one scene kind=point "
                      "with the single most useful takeaway and a share/comment call to action.")
    elif struct == "list3":
        kind_hint += (" FORMAT = 3 बातें. Scene 1 is the hook (kind=title) that promises exactly three things. Then EXACTLY three scenes "
                      "kind=point with num=1, 2, 3 in that order: `headline` = the thing in max 5 words, `bullets` = 0-1 short supporting words, "
                      "`narration` = one idea in 15-22 words starting 'पहली बात', 'दूसरी बात', 'तीसरी बात'. Then one closing scene kind=point (no num) "
                      "with a 3-point recap in one sentence and a call to action.")
    if struct:
        n_scenes = 6
    facts = (job.get("_facts") or {}).get("text")
    if facts:
        kind_hint += (" OFFICIAL SOURCE MATERIAL is given below. Every fact, figure, date, amount, eligibility rule, document name, website "
                      "and phone number in the narration MUST come from it (or from the user input). If the material does not say it, do not "
                      "state it; tell the viewer to check the official site instead. Do not pad with general knowledge. The material can be "
                      "messy website text: ignore menus and navigation.")
    return f"{task}\n{kind_hint}\nFormat: {'vertical short (9:16)' if fmt == 'short' else 'horizontal long video (16:9)'}, " \
           f"about {tsec} seconds.\n\nUSER INPUT:\n\"\"\"\n{user}\n\"\"\"" + \
           (f"\n\nOFFICIAL SOURCE MATERIAL:\n\"\"\"\n{facts}\n\"\"\"" if facts else "")


def _call_gemini(system: str, prompt: str) -> dict:
    key = env("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY नहीं मिली — GitHub repo → Settings → Secrets में GEMINI_API_KEY जोड़िए (या 'पूरा टेक्स्ट' मोड इस्तेमाल कीजिए)")
    models = [m for m in [env("GEMINI_MODEL"), "gemini-flash-latest"] if m]
    err = None
    for m in dict.fromkeys(models):
        url = f"{GEMINI_BASE()}/v1beta/models/{m}:generateContent"
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.7, "responseMimeType": "application/json", "maxOutputTokens": 16000},
        }
        r = http("POST", url, params={"key": key}, json=body, timeout=180)
        if r.status_code != 200:
            err = f"{m}: HTTP {r.status_code} {r.text[:200]}"
            log("Gemini त्रुटि — " + err)
            continue
        try:
            txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        except Exception:
            err = f"{m}: खाली उत्तर"
            continue
        txt = re.sub(r"^```(?:json)?|```$", "", txt.strip(), flags=re.M).strip()
        try:
            return json.loads(txt)
        except json.JSONDecodeError as e:
            err = f"{m}: JSON ग़लत ({e})"
    raise RuntimeError("AI स्क्रिप्ट नहीं बनी — " + str(err))


def _call_claude(system: str, prompt: str, model_pref: str = "") -> dict:
    """Anthropic Claude API (Haiku/Sonnet)। मॉडल बदलना हो तो ANTHROPIC_MODEL secret/env।"""
    key = env("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY नहीं है")
    base = env("ANTHROPIC_BASE", "https://api.anthropic.com").rstrip("/")
    models = [m for m in [model_pref, env("ANTHROPIC_MODEL"), "claude-sonnet-5-5", "claude-haiku-5-5"] if m]
    err = None
    allerr = []
    r = None
    for model in dict.fromkeys(models):
        extra = ""
        for attempt in (1, 2):
            body = {"model": model, "max_tokens": 16000,
                    "system": system + "\nReturn ONLY the JSON object, nothing before or after it. Start your reply with { and end with }.",
                    "messages": [{"role": "user", "content": prompt + extra}]}
            r = http("POST", base + "/v1/messages", headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                                                              "content-type": "application/json"}, json=body, timeout=300)
            if r.status_code != 200:
                try:
                    emsg = r.json().get("error", {}).get("message") or r.text
                except Exception:
                    emsg = r.text
                err = f"{model}: HTTP {r.status_code} — {str(emsg)[:260]}"
                log("Claude त्रुटि — " + err)
                allerr.append(err)
                break
            try:
                jr = r.json()
                txt = "".join(b.get("text", "") for b in jr.get("content", []) if b.get("type") == "text")
            except Exception:
                err = f"{model}: खाली उत्तर"
                continue
            txt = re.sub(r"^```(?:json)?|```$", "", txt.strip(), flags=re.M).strip()
            a, b = txt.find("{"), txt.rfind("}")
            try:
                if a < 0 or b < a:
                    raise ValueError(f"उत्तर में JSON नहीं (stop={jr.get('stop_reason')}, शुरू: {txt[:120]!r})")
                return json.loads(txt[a:b + 1])
            except Exception as e:
                err = f"{model}: JSON ग़लत ({e})"
                log("Claude — " + err + (" — दोबारा कोशिश" if attempt == 1 else ""))
                extra = "\n\nIMPORTANT: your previous reply was not a valid JSON object. Reply with exactly one JSON object only."
        if r is not None and r.status_code in (401, 402, 403):
            break  # key/क्रेडिट की दिक़्क़त: दूसरा मॉडल बेकार
    raise RuntimeError("Claude से स्क्रिप्ट नहीं बनी — " + (" ; ".join(allerr) or str(err)))


def _call_groq(system: str, prompt: str) -> dict:
    """मुफ़्त Groq (OpenAI-संगत API)। कोई और OpenAI-संगत सेवा भी चलेगी: AI_BASE_URL / AI_API_KEY / AI_MODEL।"""
    key = env("GROQ_API_KEY") or env("AI_API_KEY")
    if not key:
        raise RuntimeError("GROQ_API_KEY नहीं है")
    base = (env("AI_BASE_URL") or env("GROQ_BASE", "https://api.groq.com/openai/v1")).rstrip("/")
    r = None
    for model in dict.fromkeys([m for m in (env("AI_MODEL"), env("GROQ_MODEL"), "llama-3.3-70b-versatile", "openai/gpt-oss-120b", "llama-3.1-8b-instant") if m]):
        body = {"model": model, "temperature": 0.7, "max_tokens": 8000, "response_format": {"type": "json_object"},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
        r = http("POST", base + "/chat/completions", headers={"Authorization": "Bearer " + key}, json=body, timeout=180)
        if r.status_code == 200:
            break
        log(f"Groq {model}: HTTP {r.status_code} — अगला मॉडल")
        if r.status_code in (401, 402, 403, 429):
            break
    if r.status_code != 200:
        raise RuntimeError(f"Groq: HTTP {r.status_code} {r.text[:200]}")
    try:
        txt = r.json()["choices"][0]["message"]["content"]
    except Exception:
        raise RuntimeError("Groq: खाली उत्तर")
    txt = re.sub(r"^```(?:json)?|```$", "", txt.strip(), flags=re.M).strip()
    try:
        return json.loads(txt)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"Groq: JSON ग़लत ({e})")


def _call_llm(system: str, prompt: str, model: str = "") -> dict:
    """क्रम: Claude -> Gemini -> Groq (जिसकी key हो; एक विफल हो तो अगला)।"""
    errs = []
    for name, key_env, fn in (("Claude", "ANTHROPIC_API_KEY", _call_claude), ("Gemini", "GEMINI_API_KEY", _call_gemini),
                              ("Groq", "GROQ_API_KEY", _call_groq)):
        if not (env(key_env) or (name == "Groq" and env("AI_API_KEY"))):
            continue
        try:
            return fn(system, prompt, model) if name == "Claude" else fn(system, prompt)
        except Exception as e:
            errs.append(f"{name}: {e}")
            log(f"{name} से स्क्रिप्ट नहीं बनी ({str(e)[:120]}) — अगला विकल्प, अगर हो")
    if not errs:
        raise RuntimeError("स्क्रिप्ट के लिए कोई AI key नहीं मिली — GitHub Secrets में ANTHROPIC_API_KEY, GEMINI_API_KEY या GROQ_API_KEY में से कोई जोड़िए "
                           "(या 'पूरा टेक्स्ट' मोड इस्तेमाल कीजिए)")
    raise RuntimeError("AI स्क्रिप्ट नहीं बनी — " + " | ".join(errs))


def _clean(s) -> str:
    s = re.sub(r"[#*_`~]+", "", str(s or ""))
    s = re.sub(r"[\U0001F300-\U0001FAFF☀-➿]", "", s)
    return re.sub(r"\s+", " ", s).strip()


_NOTE_LINE = re.compile(
    r"^\s*(?:[#>*\-–—•\d.)\s]*)(?:"
    r"(?:वॉयस\s*ओवर|वाॅयस\s*ओवर|वॉइस\s*ओवर|voice\s*-?\s*over|VO|narrator|नैरेटर|सूत्रधार)(?:\s*स्क्रिप्ट)?(?:\s*शीर्षक)?\s*[:：]?\s*$|"
    r"(?:सीन|दृश्य|scene|shot|शॉट|पार्ट|भाग)\s*[\d०-९]+\b[^\n]{0,60}?[:：–—-]?\s*(?:वॉयस\s*ओवर|voice\s*over|VO)?\s*[:：]?\s*$|"
    r"(?:नोट|टिप्पणी|निर्देश|इंस्ट्रक्शन|instruction|note|visual|विज़ुअल|विजुअल|वीडियो\s*इफ़ेक्ट|इफेक्ट|म्यूज़िक|म्यूजिक|music|बैकग्राउंड|background|"
    r"टेक्स्ट\s*ऑन\s*स्क्रीन|on-?screen|कैमरा|camera|sfx|साउंड|sound|थंबनेल|thumbnail|हैशटैग|hashtag|कैप्शन|caption)\b[^\n]*[:：][^\n]*$"
    r")", re.I)
_LABEL_PREFIX = re.compile(
    r"^\s*(?:[#>*\-–—•]+\s*)?(?:(?:सीन|दृश्य|scene|shot|शॉट)\s*[\d०-९]+[^:：\n]{0,70}?)?"
    r"(?:वॉयस\s*ओवर|वॉइस\s*ओवर|voice\s*-?\s*over|VO|narrator|नैरेटर)\s*[:：]\s*", re.I)
_WHY = re.compile(r"(?:रखी\s+गई\s+है|रखा\s+गया\s+है|बनाई\s+गई\s+है|ताकि\s+दर्शक|इस\s+(?:सीन|दृश्य|हिस्से)\s+में\s+(?:हम|दिखा)|"
                  r"दर्शक\s+पहले\s+कुछ\s+सेकंड|this\s+(?:scene|intro)\s+is)", re.I)


def strip_notes(text: str) -> str:
    """उपयोगकर्ता की स्क्रिप्ट से निर्माण-निर्देश हटाना (सीन/वॉयस-ओवर के लेबल, [ ] ( ) के नोट, 'यह इसलिए रखा गया' जैसी व्याख्याएँ)।
    सिर्फ़ वही बचता है जो आवाज़ को बोलना है। 'वॉयस ओवर:' के बाद का पाठ रखा जाता है।"""
    t = re.sub(r"\[[^\]]{0,300}\]|【[^】]{0,300}】", " ", text)                       # [विज़ुअल: ...]
    t = re.sub(r"\((?:[^()]{0,300}(?:विज़ुअल|विजुअल|इफ़ेक्ट|इफेक्ट|म्यूज़िक|म्यूजिक|music|visual|sfx|कैमरा|camera|दृश्य|सीन|scene|नोट|note)[^()]{0,300})\)", " ", t, flags=re.I)
    out = []
    for line in t.splitlines():
        ln = line.strip()
        if not ln or re.fullmatch(r"[-=_*~ ]{3,}", ln):
            continue
        if _NOTE_LINE.match(ln) or re.match(r"^\W*(?:वॉयस|वॉइस|voice)\s*-?\s*(?:ओवर|over)\s*स्क्रिप्ट", ln, re.I):
            continue
        ln = _LABEL_PREFIX.sub("", ln).strip()
        if not ln:
            continue
        sents = re.split(r"(?<=[।.!?])\s+", ln)
        sents = [x for x in sents if not _WHY.search(x)]
        ln = " ".join(sents).strip()
        if ln:
            out.append(ln)
    return "\n".join(out)


def split_text(text: str, lang: str, words_per_scene: int = 32) -> list:
    """AI के बिना: वाक्यों को ~30 शब्द के दृश्यों में बाँटना।"""
    text = re.sub(r"\s+", " ", text.strip())
    sents = [s.strip() for s in re.split(r"(?<=[।.!?])\s+", text) if s.strip()]
    scenes, cur = [], []
    for s in sents:
        cur.append(s)
        if sum(len(x.split()) for x in cur) >= words_per_scene:
            scenes.append(" ".join(cur)); cur = []
    if cur:
        if scenes and sum(len(x.split()) for x in cur) < 8:
            scenes[-1] += " " + " ".join(cur)
        else:
            scenes.append(" ".join(cur))
    out = []
    for i, n in enumerate(scenes):
        head = " ".join(n.split()[:7]).rstrip("।.,!? ")
        out.append({"kind": "title" if i == 0 else "point", "headline": head, "bullets": [], "narration": n,
                    "visual_query": "", "image_prompt": ""})
    return out


def normalize(raw: dict, job: dict) -> dict:
    lang = job.get("lang", "hi")
    scenes = []
    for sc in (raw.get("scenes") or []):
        nar = _plain(_clean(sc.get("narration")), lang)
        if not nar:
            continue
        kind = sc.get("kind") if sc.get("kind") in ("title", "point", "stat", "quote", "myth") else "point"
        stat = sc.get("stat") if isinstance(sc.get("stat"), dict) else {}
        scenes.append({
            "kind": kind,
            "headline": _clean(sc.get("headline"))[:90],
            "bullets": [_clean(b)[:60] for b in (sc.get("bullets") or []) if _clean(b)][:3],
            "stat": {"value": _clean(stat.get("value"))[:20], "label": _clean(stat.get("label"))[:50]} if stat.get("value") else None,
            "narration": nar,
            "voice_text": _clean(sc.get("voice_text")) if _linfo(lang).get("translit") else "",
            "visual_query": _clean(sc.get("visual_query"))[:60],
            "image_prompt": _ensure_image_prompt(sc, _clean(sc.get("image_prompt"))[:420]),
            **({"num": int(sc.get("num"))} if str(sc.get("num") or "").strip() in ("1", "2", "3") else {}),
        })
    if not scenes:
        raise RuntimeError("स्क्रिप्ट में कोई दृश्य नहीं")
    scenes[0]["kind"] = "title"
    if not scenes[0]["headline"]:
        scenes[0]["headline"] = _clean(raw.get("title"))[:80]
    for s in scenes:
        if not s["headline"]:
            s["headline"] = " ".join(s["narration"].split()[:6])
    o = OUTRO[lang]
    src = _clean(raw.get("source"))[:80] if (job.get("_facts") or {}).get("text") else ""
    fl = _clean(raw.get("follow_line"))
    fl = fl if (fl and len(fl.split()) <= 18 and not _linfo(lang).get("translit")) else ""
    scenes.append({"kind": "outro", "headline": o["headline"], "bullets": [o["sub"]] + ([src] if src else []), "stat": None,
                   "narration": (fl + " " + o["narration"]).strip(), "voice_text": o.get("voice_text", ""), "visual_query": "", "image_prompt": ""})
    title = _clean(raw.get("title")) or scenes[0]["headline"]
    tt = _clean(raw.get("thumb_text"))
    if len(tt.split()) > 6:
        tt = ""
    return {"title": title[:95], "caption": _clean_caption(raw.get("caption")) or title, "thumb_text": tt, "scenes": scenes, "source": src,
            "seo": _seo(raw, title, lang)}


_PLAIN = [("तथा", "और"), ("एवं", "और"), ("अथवा", "या"), ("किन्तु", "लेकिन"), ("परन्तु", "लेकिन"), ("अतः", "इसलिए"), ("उक्त", "यह"),
          ("निम्नलिखित", "ये"), ("अत्यंत", "बहुत"), ("अत्यधिक", "बहुत ज़्यादा"), ("समस्त", "सभी"), ("आवश्यकता", "ज़रूरत"), ("आवश्यक", "ज़रूरी")]
_PLAIN_RE = [(re.compile(r"(?<![\u0900-\u097F])" + a + r"(?![\u0900-\u097F])"), b) for a, b in _PLAIN]


def _plain(t: str, lang: str) -> str:
    """हिंदी में किताबी शब्दों को बोलचाल के शब्दों से बदलता है (सिर्फ़ सुरक्षित, एक-से-एक बदलाव)।"""
    if lang != "hi":
        return t
    for rx, b in _PLAIN_RE:
        t = rx.sub(b, t)
    return t


_IMG_VAR = ["medium shot, soft morning light", "wide shot, afternoon sunlight", "group shot, warm evening light", "medium shot, clear daylight"]


def _ensure_image_prompt(sc: dict, ip: str) -> str:
    """AI ने तस्वीर का वर्णन न दिया या बहुत छोटा दिया तो दृश्य के शीर्षक से एक ठोस भारतीय दृश्य बनाइए (वरना सब तस्वीरें एक-सी निकलती हैं)।"""
    if len(ip.split()) >= 10:
        return ip
    q = _clean(sc.get("visual_query")) or _clean(sc.get("headline"))
    h = abs(hash(_clean(sc.get("headline")))) % len(_IMG_VAR)
    base = ip or (f"Indian people in a village or small-town setting, related to: {q}" if q else "Indian villagers talking together outdoors")
    return f"{base}, {_IMG_VAR[h]}"


def _seo(raw: dict, title: str, lang: str) -> dict:
    """खोज (SEO) के लिए: खोज-शब्द (टैग), हैशटैग और छोटा विवरण। कम या ग़लत आए तो शीर्षक से सुरक्षित विकल्प।"""
    tags, seen, total = [], set(), 0
    for t in (raw.get("seo_keywords") or []):
        t = re.sub(r"[#<>\n,]+", " ", str(t)).strip()
        t = re.sub(r"\s+", " ", t)[:40]
        if len(t) < 3 or t.lower() in seen or total + len(t) + 1 > 450:
            continue
        seen.add(t.lower()); tags.append(t); total += len(t) + 1
        if len(tags) >= 12:
            break
    if len(tags) < 3:   # शीर्षक के शब्दों से कम-से-कम कुछ खोज-शब्द (देवनागरी की मात्राएँ भी शब्द का हिस्सा हैं)
        words = [w for w in re.findall(r"[\u0900-\u097F\w]+", title) if len(w) >= 3]
        for a, b in zip(words, words[1:]):
            tg = f"{a} {b}"[:40]
            if tg.lower() not in seen:
                seen.add(tg.lower()); tags.append(tg)
            if len(tags) >= 5:
                break
    hs = []
    for h in (raw.get("hashtags") or []):
        h = re.sub(r"[^\u0900-\u097F\w]", "", str(h).replace("#", ""))[:30]
        if len(h) >= 2 and h.lower() not in [x.lower() for x in hs]:
            hs.append(h)
        if len(hs) >= 5:
            break
    lead = _clean(raw.get("description"))[:240]
    return {"tags": tags, "hashtags": hs, "lead": lead}


def _clean_caption(c) -> str:
    c = re.sub(r"[#*_`~]+", "", str(c or ""))
    return re.sub(r"[ \t]+", " ", c).strip()


def _gather_facts(job: dict) -> dict:
    """आधिकारिक लिंकों से पाठ लाता है (न मिले तो बिना स्रोत के चलता है — जाँच-चिह्न 'nosource' लगेगा)।"""
    f = {"text": "", "used": [], "skipped": []}
    if job.get("source_urls"):
        try:
            from .sources import collect_facts
            f = collect_facts(job)
            log(f"स्रोत: {len(f['used'])} आधिकारिक पन्ने पढ़े" + (f", {len(f['skipped'])} छोड़े" if f["skipped"] else ""))
        except Exception as e:
            log(f"स्रोत नहीं पढ़ पाए ({str(e)[:100]})")
    job["_facts"] = f
    return f


VERIFY_SYSTEM = """You are a strict fact-checker for short videos made by an NGO. You get a video script and the OFFICIAL SOURCE MATERIAL it should be based on.
List every concrete claim in the narration (figures, dates, amounts, eligibility rules, document names, website addresses, phone numbers, names of schemes or offices, legal or medical statements) that is NOT supported by the source material.
General connecting sentences and calls to action are fine. Be literal: a number in the script that is not in the material is unsupported.
Output ONLY JSON: {"unsupported":[{"scene":1,"claim":"short quote in the script's language","why":"short reason in Hindi"}]}. Empty list if everything is supported."""


def _check(script: dict, facts: dict, job: dict) -> dict:
    """स्क्रिप्ट को स्रोत से मिलाता है। status: verified | issues | nosource | unchecked"""
    if not facts.get("text"):
        why = "; ".join(f"{u}: {w}" for u, w in facts.get("skipped", []))[:200]
        return {"status": "nosource", "issues": [], "note": why}
    try:
        narr = "\n".join(f"[{i + 1}] {sc['narration']}" for i, sc in enumerate(script["scenes"]) if sc.get("kind") != "outro")
        raw = _call_llm(VERIFY_SYSTEM, f"SCRIPT:\n{narr}\n\nOFFICIAL SOURCE MATERIAL:\n{facts['text']}", job.get("ai_model") or "")
        bad = []
        for x in (raw.get("unsupported") or [])[:12]:
            if isinstance(x, dict) and x.get("claim"):
                bad.append({"scene": int(x.get("scene") or 0), "claim": _clean(x["claim"])[:160], "why": _clean(x.get("why"))[:120]})
        return {"status": "issues" if bad else "verified", "issues": bad, "note": ""}
    except Exception as e:
        log(f"तथ्य-जाँच नहीं हो पाई ({str(e)[:100]})")
        return {"status": "unchecked", "issues": [], "note": str(e)[:120]}


def _add_sources(script: dict, facts: dict) -> None:
    """कैप्शन के अंत में स्रोत-लिंक जोड़ता है (देखने वाला ख़ुद जाँच सके)।"""
    if not facts.get("used"):
        return
    from .sources import is_reference
    off = [u for u, _ in facts["used"] if not is_reference(u)]
    ref = [u for u, _ in facts["used"] if is_reference(u)]
    script["sources"] = off + ref
    cap = script.get("caption", "").rstrip()
    if off:
        cap += "\n\nस्रोत (आधिकारिक):\n" + "\n".join(off)
    if ref:
        cap += "\n\nसंदर्भ (विकिपीडिया):\n" + "\n".join(ref)
    script["caption"] = cap.strip()


def make_script(job: dict) -> dict:
    lang = job.get("lang", "hi")
    style = get_style(job.get("style", "ngo"))
    mode = job.get("mode", "topic")
    try:
        li = _linfo(lang)
        lang_name = li["name"] + ". " + li["note"]
        system = SYSTEM.format(lang_name=lang_name, tone=style["tone"])
        sch = SCHEMA.replace("{lang_name}", li["name"])
        if li.get("translit"):
            sch = sch.replace('"narration":', '"voice_text": "the SAME narration transliterated into Devanagari so a Hindi voice can read it aloud",\n      "narration":', 1)
        facts = _gather_facts(job)
        prompt = build_prompt(job) + "\n\nJSON SCHEMA:\n" + sch
        raw = _call_llm(system, prompt, job.get("ai_model") or "")
        script = normalize(raw, job)
        script["_check"] = _check(script, facts, job)
        _add_sources(script, facts)
        return script
    except Exception as e:
        if mode == "text" and (job.get("prompt") or "").strip():
            log(f"AI के बिना टेक्स्ट सीधे बाँट रहा हूँ ({e})")
            clean = strip_notes(job["prompt"]) or job["prompt"]
            first = (clean.strip().split("।")[0] or "")[:80]
            return normalize({"title": first, "caption": first, "scenes": split_text(clean, lang)}, job)
        raise
