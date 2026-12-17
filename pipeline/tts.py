"""आवाज़: Google Cloud Text-to-Speech (मुख्य)। कुंजी/कोटा न हो तो मुफ़्त edge-tts (बैकअप)।"""
import base64, os, re
from .common import env, http, log, ffmpeg, duration

TTS_BASE = lambda: env("TTS_BASE", "https://texttospeech.googleapis.com").rstrip("/")

VOICES = {
    # (भाषा, लिंग) -> (Google आवाज़, edge-tts आवाज़)
    ("hi", "female"): ("hi-IN-Neural2-A", "hi-IN-SwaraNeural"),
    ("hi", "male"): ("hi-IN-Neural2-B", "hi-IN-MadhurNeural"),
    ("en", "female"): ("en-IN-Neural2-A", "en-IN-NeerjaNeural"),
    ("en", "male"): ("en-IN-Neural2-B", "en-IN-PrabhatNeural"),
}


def _voice(lang: str, gender: str, chosen: str = ""):
    from .langs import info
    t = info(lang)["tts"]
    if t:
        g, e = t[1][gender], t[2][gender]
    else:
        g, e = VOICES.get((lang if lang in ("hi", "en") else "hi", gender), VOICES[("hi", "female")])
    if gender == "female":
        g = env("TTS_VOICE_F_" + lang.upper(), g)
    else:
        g = env("TTS_VOICE_M_" + lang.upper(), g)
    if chosen and chosen.startswith(_lcode(lang)):
        g = chosen  # पैनल में सुनकर चुनी गई Google आवाज़
    elif not chosen and not _plain[0]:
        # डिफ़ॉल्ट आवाज़ें (Chirp3-HD): महिला Aoede, पुरुष Enceladus; बंद करना हो तो TTS_DEFAULT_FEMALE=none / TTS_DEFAULT_MALE=none
        dv = env("TTS_DEFAULT_FEMALE", "Aoede") if gender == "female" else env("TTS_DEFAULT_MALE", "Enceladus")
        if dv and dv.lower() != "none":
            g = f"{_lcode(lang)}-Chirp3-HD-{dv}"
    return g, e


_plain = [False]   # True: डिफ़ॉल्ट Aoede छोड़कर सामान्य आवाज़ (Aoede उस भाषा में न चले तो)


def _lcode(lang: str) -> str:
    from .langs import info
    t = info(lang)["tts"]
    return t[0] if t else ("en-IN" if lang == "en" else "hi-IN")


def _chunks(text: str, limit: int = 1500) -> list:
    sents = [s for s in re.split(r"(?<=[।.!?])\s+", text) if s]
    out, cur = [], ""
    for s in sents:
        if len((cur + " " + s).encode("utf-8")) > limit and cur:
            out.append(cur); cur = s
        else:
            cur = (cur + " " + s).strip()
    if cur:
        out.append(cur)
    return out or [text]


def _google(text: str, lang: str, gender: str, out_wav: str, chosen: str = "") -> None:
    key = env("GOOGLE_TTS_KEY")
    if not key:
        raise RuntimeError("GOOGLE_TTS_KEY नहीं है")
    voice, _ = _voice(lang, gender, chosen)
    rate = float(env("TTS_RATE", "0.96"))
    parts = []
    for i, ch in enumerate(_chunks(text)):
        body = {"input": {"text": ch},
                "voice": {"languageCode": _lcode(lang), "name": voice},
                "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": 24000, "speakingRate": rate}}
        r = http("POST", f"{TTS_BASE()}/v1/text:synthesize", params={"key": key}, json=body, timeout=90)
        if r.status_code != 200 and not chosen and "Chirp3-HD" in voice and not _plain[0]:
            log(f"डिफ़ॉल्ट आवाज़ {voice} नहीं चली (HTTP {r.status_code}) — सामान्य आवाज़ से")
            _plain[0] = True
            try:
                return _google(text, lang, gender, out_wav, chosen)
            finally:
                _plain[0] = False
        if r.status_code != 200:
            msg = r.text[:300].replace("\n", " ")
            hint = " (Google Cloud में Text-to-Speech API चालू करें और key पर वही API अनुमति रखें)" if r.status_code in (400, 403) else ""
            raise RuntimeError(f"Google TTS HTTP {r.status_code}: {msg}{hint}")
        audio = base64.b64decode(r.json().get("audioContent", ""))
        if len(audio) < 1000:
            raise RuntimeError("Google TTS ने ख़ाली आवाज़ दी")
        p = out_wav + f".part{i}.wav"
        with open(p, "wb") as f:
            f.write(audio)
        parts.append(p)
    if len(parts) == 1:
        os.replace(parts[0], out_wav)
        return
    lst = out_wav + ".list.txt"
    with open(lst, "w") as f:
        f.write("".join(f"file '{os.path.abspath(p)}'\n" for p in parts))
    ffmpeg("-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out_wav)
    for p in parts:
        os.remove(p)


def _edge(text: str, lang: str, gender: str, out_wav: str) -> None:
    try:
        import asyncio, edge_tts
    except ImportError:
        raise RuntimeError("edge-tts इंस्टॉल नहीं है")
    _, voice = _voice(lang, gender)
    mp3 = out_wav + ".mp3"

    async def go():
        await edge_tts.Communicate(text, voice, rate="-4%").save(mp3)

    asyncio.run(go())
    ffmpeg("-i", mp3, "-ar", "24000", "-ac", "1", out_wav)
    os.remove(mp3)


def synth(text: str, lang: str, gender: str, out_wav: str, voice_name: str = "") -> float:
    """text -> out_wav (24kHz mono)। लौटाता है: अवधि (सेकंड)।"""
    text = re.sub(r"\s+", " ", text).strip()
    errs = []
    for name, fn in (("Google TTS", _google), ("edge-tts", _edge)):
        if name == "edge-tts" and env("TTS_NO_FALLBACK") == "1":
            break
        try:
            fn(text, lang, gender, out_wav, voice_name) if fn is _google else fn(text, lang, gender, out_wav)
            d = duration(out_wav)
            if d < 0.3:
                raise RuntimeError("आवाज़ बहुत छोटी")
            if errs:
                log("आवाज़ बैकअप से बनी — " + " | ".join(errs))
            return d
        except Exception as e:
            errs.append(f"{name}: {e}")
    raise RuntimeError("आवाज़ नहीं बनी — " + " | ".join(errs))
