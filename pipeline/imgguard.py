"""AI चित्र-रक्षक (तीनों वीडियो-मेकर में एक-सी फ़ाइल: gv-studio-worker, newsbot-videos, vbfc-videos)।

मक़सद: कटे सिर, गलत/ज़्यादा अंग, पिघले चेहरे और बेमतलब लिखावट वाले AI चित्र वीडियो में न जाएँ।
सब मुफ़्त (Cloudflare Workers AI की रोज़ की 10,000 neurons सीमा के भीतर):

  1. बेहतर मॉडल: FLUX.2 klein 4B (खड़ा 720x1280, ~104 neurons) — न चले तो पुराना FLUX-1 schnell।
  2. बनावट के नियम: एक-दो मुख्य लोग, पूरे फ़्रेम में, अलग-अलग; पीछे के लोग कम और दूर; हर सतह सादी, कोई लिखावट नहीं।
  3. हर चित्र की जाँच: Mistral Small 3.1 (दृष्टि मॉडल, ~28 neurons) हर व्यक्ति का सिर/शरीर और लिखावट देखता है।
     (न चले तो Gemma 4; GEMINI_API_KEY हो तो Gemini भी।)
  4. खराब निकले तो नए बीज से दोबारा; फिर "बिना लोगों वाला" रूप (सिर्फ़ जगह और वस्तुएँ); फिर भी खराब तो
     कोई चित्र नहीं — बुलाने वाला अपना सुरक्षित विकल्प (ब्रांड रंग / डिज़ाइन-स्लाइड) लगाता है।
  5. सीमा ख़त्म (429) हो तो इस वीडियो में दोबारा नहीं बुलाता — बेकार खर्च नहीं।

खर्च बचाने के लिए: एक वीडियो में ज़्यादा से ज़्यादा 4 नए चित्र (बाक़ी दृश्य उन्हीं को उलटकर/नए हिस्से से बरतते हैं), जाँच पहले
Gemini की मुफ़्त सीमा से (कुंजी हो तो), छोटे (512px) रूप पर।

बदलने लायक (env): IMG_MODEL, IMG_TRIES (कुल कोशिशें, डिफ़ॉल्ट 3), IMG_PER_VIDEO (डिफ़ॉल्ट 4), IMG_QA=0 (जाँच बंद),
IMG_QA_ORDER (डिफ़ॉल्ट "gemini,cf"), IMG_QA_MODEL।
"""
import base64, io, json, os, re, subprocess, sys, time

import requests

KLEIN = "@cf/black-forest-labs/flux-2-klein-4b"
SCHNELL = "@cf/black-forest-labs/flux-1-schnell"
QA_MODELS = ["@cf/mistralai/mistral-small-3.1-24b-instruct", "@cf/google/gemma-4-26b-a4b-it"]

# FLUX "no X" लिखने पर अक्सर X ही बना देता है, इसलिए नियम सकारात्मक भाषा में
RULE_PEOPLE = ("Composition: one or two main people only, each fully inside the frame from head to toe or from the waist up, "
               "clearly separated from each other, natural correct anatomy with one head, two arms and two hands; "
               "any background people are few, small and far away; all walls, boards, screens, clothes and signs are "
               "completely plain and blank; vertical frame")
RULE_NOPEOPLE = ("Show this idea only through the place, objects and nature, an empty scene without any people or animals; "
                 "all walls, boards, screens and signs are completely plain and blank; vertical frame")

QA_PROMPT = """You are a strict quality inspector for AI-generated pictures used in a professional news video.
First, list EVERY person or character you can see (also small ones in the background), one by one. For each person say:
"head": "ok" if one complete head with a face (or back of the head) sits on the neck; "missing" if the body has no head or the head is replaced by background; "cut" if the head is cut off only by the picture edge; "deformed" if the head or face is broken, melted, doubled or monstrous.
"body": "ok", or "wrong" if arms/legs are missing, extra, fused, bent impossibly, or the body merges into another person or object.
Then report whether any writing is visible: "none", "tiny" (only tiny unreadable marks) or "visible" (letters, words, numbers, signboards, logos, fake writing).
Reply ONLY with JSON: {"persons":[{"where":"left","head":"ok","body":"ok"}],"text":"none","other_glitch":false,"problems":""}"""

_DEAD = set()        # इस वीडियो में जो सेवा सीमा/अनुमति से रुक गई
STATS = {"made": 0, "rejected": 0, "unchecked": 0, "failed": 0, "units": 0.0, "reused": 0, "local": 0}
# Cloudflare का अनुमानित खर्च (neurons), दाम-पन्ने से: klein 104.2 प्रति MP (कम से कम 1 MP); schnell 1024² पर 4 टाइल×4.8 + 6 स्टेप×9.6
UNITS = {KLEIN: 104.2, SCHNELL: 76.8}


def env(k, d=""):
    return (os.environ.get(k) or d).strip()


def cf_ok() -> bool:
    return bool(env("CF_ACCOUNT_ID") and env("CF_API_TOKEN")) and "cf" not in _DEAD


def _limit(r) -> bool:
    t = (r.text or "").lower()
    return r.status_code in (401, 403, 429) or "neurons" in t or "daily free allocation" in t


def _cf(model: str, json_body=None, files=None, timeout=150):
    url = f"https://api.cloudflare.com/client/v4/accounts/{env('CF_ACCOUNT_ID')}/ai/run/{model}"
    r = requests.post(url, headers={"Authorization": "Bearer " + env("CF_API_TOKEN")}, json=json_body, files=files, timeout=timeout)
    if r.status_code != 200:
        if _limit(r):
            _DEAD.add("cf")
        raise RuntimeError(f"{model.split('/')[-1]} HTTP {r.status_code}: {r.text[:160]}")
    j = r.json()
    return j.get("result") if isinstance(j.get("result"), dict) else j


# ------------------------------------------------------------------ चित्र बनाना
def _valid(data: bytes) -> bool:
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(data))
        return min(im.size) >= 256
    except Exception:
        return False


def generate(prompt: str, seed: int, w: int = 720, h: int = 1280, log=print) -> bytes:
    """klein (खड़ा चित्र) → schnell (चौकोर)। न बने तो b""।"""
    if not cf_ok():
        return b""
    order = [env("IMG_MODEL", KLEIN)]
    if SCHNELL not in order:
        order.append(SCHNELL)
    for m in order:
        try:
            if "flux-2" in m:
                res = _cf(m, files={"prompt": (None, prompt[:2000]), "width": (None, str(w)), "height": (None, str(h)),
                                    "seed": (None, str(int(seed) % 2_000_000_000))})
            else:
                res = _cf(m, json_body={"prompt": prompt[:2000], "steps": 6})
            b64 = (res or {}).get("image")
            data = base64.b64decode(b64) if b64 else b""
            STATS["units"] += UNITS.get(m, 104.2) * (max(1.0, w * h / 1_048_576) if "flux-2" in m else 1)
            if _valid(data):
                return data
            log(f"चित्र: {m.split('/')[-1]} से खाली जवाब")
        except Exception as e:
            log(f"चित्र: {str(e)[:220]}")
            if "cf" in _DEAD:
                log("चित्र: Cloudflare की आज की मुफ़्त सीमा/अनुमति ख़त्म — इस वीडियो में AI चित्र नहीं")
                return b""
    return b""


# ------------------------------------------------------------------ जाँच
def _small_b64(data: bytes, side=512) -> str:
    from PIL import Image
    im = Image.open(io.BytesIO(data)).convert("RGB")
    im.thumbnail((side, side))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=88)
    return base64.b64encode(b.getvalue()).decode()


def _json(txt) -> dict:
    if isinstance(txt, dict):
        return txt
    txt = re.sub(r"```(?:json)?", "", str(txt or ""))
    a, b = txt.find("{"), txt.rfind("}")
    try:
        return json.loads(txt[a:b + 1]) if 0 <= a < b else {}
    except Exception:
        return {}


def verdict(j: dict):
    """जाँच का JSON → (ठीक है?, कारण)। समझ न आए तो (None, ...)।"""
    if not isinstance(j, dict) or ("persons" not in j and "text" not in j):
        return None, "जाँच का जवाब समझ नहीं आया"
    why = []
    for p in (j.get("persons") or []):
        if not isinstance(p, dict):
            continue
        hd, bd = str(p.get("head", "ok")).lower(), str(p.get("body", "ok")).lower()
        where = str(p.get("where") or "")[:30]
        if hd in ("missing", "deformed"):
            why.append(f"सिर {'नहीं' if hd == 'missing' else 'बिगड़ा'} ({where})")
        if bd == "wrong":
            why.append(f"अंग गलत ({where})")
    if str(j.get("text", "none")).lower() == "visible":
        why.append("लिखावट दिख रही है")
    if j.get("other_glitch") in (True, "true", "yes"):
        why.append("और गड़बड़: " + str(j.get("problems") or "")[:80])
    return (not why), "; ".join(why)


def _gemini(data: bytes):
    key = env("GEMINI_API_KEY").split(",")[0].strip()
    if not key or "gemini" in _DEAD:
        return None
    for m in ("gemini-2.5-flash", "gemini-2.0-flash"):
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                              headers={"x-goog-api-key": key}, timeout=90,
                              json={"contents": [{"parts": [{"text": QA_PROMPT},
                                                            {"inline_data": {"mime_type": "image/jpeg", "data": _small_b64(data)}}]}],
                                    "generationConfig": {"temperature": 0}})
            if r.status_code == 200:
                return r.json()["candidates"][0]["content"]["parts"][0]["text"]
            if r.status_code in (401, 403, 429):
                _DEAD.add("gemini")
                return None
        except Exception:
            continue
    return None


def _cf_check(data: bytes, log=print):
    models = [env("IMG_QA_MODEL")] if env("IMG_QA_MODEL") else []
    models += [m for m in QA_MODELS if m not in models]
    for m in models:
        if not cf_ok():
            break
        try:
            res = _cf(m, json_body={"messages": [{"role": "user", "content": [
                {"type": "text", "text": QA_PROMPT},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + _small_b64(data)}}]}],
                "max_tokens": 1200, "temperature": 0}, timeout=90)
            STATS["units"] += float((res.get("usage") or {}).get("neurons") or 25)
            out = res.get("response")
            if out is None and res.get("choices"):
                out = (res["choices"][0].get("message") or {}).get("content")
            ok, why = verdict(_json(out))
            if ok is not None:
                return ok, why
        except Exception as e:
            log(f"जाँच: {str(e)[:160]}")
    return None, ""


def check(data: bytes, log=print):
    """→ (ठीक है? True/False, या None = जाँच हो ही नहीं सकी; कारण)।
    क्रम (IMG_QA_ORDER, डिफ़ॉल्ट "gemini,cf"): Gemini की मुफ़्त सीमा पहले (कुंजी हो तो) ताकि Cloudflare की इकाइयाँ बचें।"""
    if env("IMG_QA", "1") == "0":
        return None, "जाँच बंद"
    for who in [x.strip() for x in env("IMG_QA_ORDER", "gemini,cf").split(",") if x.strip()]:
        if who == "gemini":
            g = _gemini(data)
            if g:
                ok, why = verdict(_json(g))
                if ok is not None:
                    return ok, why
        elif who == "cf":
            ok, why = _cf_check(data, log)
            if ok is not None:
                return ok, why
    return None, "जाँच-मॉडल उपलब्ध नहीं"


# ------------------------------------------------------------------ बिना Cloudflare: GitHub के अपने कंप्यूटर (CPU) पर
# जब Cloudflare की रोज़ की मुफ़्त सीमा ख़त्म हो (या कुंजी न हो) और IMG_LOCAL=1 हो:
#   SSD-1B (Apache-2.0) + LCM-LoRA (openrail++), 4 कदम, ~100 सेकंड प्रति चित्र (4 CPU)।
#   इस छोटे मॉडल से लोगों के अंग बिगड़ने का ख़तरा ज़्यादा है और बिना Cloudflare के भरोसेमंद सिर-जाँच नहीं मिलती,
#   इसलिए यहाँ सिर्फ़ बिना लोगों वाले दृश्य (जगह और वस्तुएँ) बनते हैं, और RapidOCR (Apache-2.0) हर चित्र में लिखावट जाँचता है।
#   सार्वजनिक (public) रिपॉज़िटरी में GitHub के मिनट मुफ़्त और असीमित हैं।
_LOCAL = {}
LOCAL_RULE = ("empty deserted scene with no humans and no animals, only the place, buildings, nature and objects; "
              "all walls, boards, screens and signs completely plain and blank; vertical frame")


def local_ok() -> bool:
    return env("IMG_LOCAL", "0") == "1" and "local" not in _DEAD


def _local_setup(log=print):
    if "pipe" in _LOCAL:
        return _LOCAL["pipe"]
    t = time.time()
    try:
        import torch, diffusers, rapidocr_onnxruntime  # noqa: F401
    except ImportError:
        log("स्थानीय चित्र: पैकेज डाल रहा हूँ (CPU torch, diffusers, RapidOCR)…")
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--index-url", "https://download.pytorch.org/whl/cpu", "torch"], check=True)
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "diffusers", "transformers", "accelerate", "peft",
                        "safetensors", "rapidocr_onnxruntime"], check=True)
    import torch
    from diffusers import StableDiffusionXLPipeline, LCMScheduler
    from rapidocr_onnxruntime import RapidOCR
    torch.set_num_threads(os.cpu_count() or 4)
    pipe = StableDiffusionXLPipeline.from_pretrained(env("IMG_LOCAL_MODEL", "segmind/SSD-1B"), torch_dtype=torch.float32, use_safetensors=True)
    pipe.scheduler = LCMScheduler.from_config(pipe.scheduler.config)
    pipe.load_lora_weights(env("IMG_LOCAL_LORA", "latent-consistency/lcm-lora-ssd-1b"))
    pipe.fuse_lora()
    pipe.set_progress_bar_config(disable=True)
    _LOCAL["pipe"], _LOCAL["ocr"] = pipe, RapidOCR()
    log(f"स्थानीय चित्र-मॉडल तैयार ({round(time.time() - t)} सेकंड)")
    return pipe


def local_generate(prompt: str, seed: int, w: int, h: int, log=print) -> bytes:
    try:
        import torch
        pipe = _local_setup(log)
        lw, lh = (576, 1024) if h >= w else (1024, 576)
        t = time.time()
        im = pipe(prompt=prompt[:600], num_inference_steps=int(env("IMG_LOCAL_STEPS", "4")), guidance_scale=1.0,
                  width=lw, height=lh, generator=torch.Generator().manual_seed(int(seed) % 2_000_000_000)).images[0]
        b = io.BytesIO()
        im.save(b, "JPEG", quality=93)
        log(f"स्थानीय चित्र: {round(time.time() - t)} सेकंड")
        return b.getvalue()
    except Exception as e:
        log(f"स्थानीय चित्र: नहीं बना ({str(e)[:200]})")
        _DEAD.add("local")
        return b""


def ocr_words(data: bytes) -> list:
    """चित्र में पढ़ने लायक लिखावट (भरोसा > 0.6, कम से कम 2 अक्षर)।"""
    try:
        import numpy as np
        from PIL import Image
        res, _ = _LOCAL["ocr"](np.array(Image.open(io.BytesIO(data)).convert("RGB")))
        return [r[1] for r in (res or []) if float(r[2]) > 0.6 and len(str(r[1]).strip()) >= 2]
    except Exception:
        return []


def make_local(scene: str, style: str, seed: int, w: int, h: int, log=print) -> dict:
    tries = max(1, int(env("IMG_LOCAL_TRIES", "2") or 2))
    why = ""
    for k in range(tries):
        data = local_generate(f"{scene}. {style}. {LOCAL_RULE}", seed + 7919 * k, w, h, log)
        if not data:
            break
        words = ocr_words(data)
        if not words:
            STATS["made"] += 1
            STATS["local"] += 1
            return {"data": data, "ok": True, "checked": True, "tries": k + 1, "why": "", "local": True}
        STATS["rejected"] += 1
        why = "लिखावट: " + ", ".join(words[:3])
        log(f"स्थानीय चित्र खारिज — {why}; दोबारा")
    STATS["failed"] += 1
    return {"data": b"", "ok": False, "checked": True, "tries": tries, "why": why, "local": True}


# ------------------------------------------------------------------ पूरा क्रम
def make(scene: str, style: str, seed: int, w: int = 720, h: int = 1280, log=print, allow_people: bool = True) -> dict:
    """scene = दृश्य का अंग्रेज़ी विवरण, style = शैली के शब्द।
    → {"data": bytes या b"", "ok": bool, "checked": bool, "tries": n, "why": "..."}"""
    tries = max(1, int(env("IMG_TRIES", "3") or 3))
    scene = scene.strip().rstrip(". ")
    if (not cf_ok() or env("IMG_FORCE_LOCAL") == "1") and local_ok():
        return make_local(scene, style, seed, w, h, log)
    plans = []
    for k in range(tries):
        last = (k == tries - 1 and tries > 1) or not allow_people
        rule = RULE_NOPEOPLE if last else RULE_PEOPLE
        plans.append((f"{scene}. {style}. {rule}", seed + 7919 * k, last))
    why = ""
    for k, (prompt, sd, nopeople) in enumerate(plans):
        data = generate(prompt, sd, w, h, log)
        if not data:
            break
        ok, why = check(data, log)
        if ok is None:
            STATS["unchecked"] += 1
            STATS["made"] += 1
            log(f"चित्र: बिना जाँच के ({why})")
            return {"data": data, "ok": True, "checked": False, "tries": k + 1, "why": why}
        if ok:
            STATS["made"] += 1
            if k:
                log(f"चित्र: कोशिश {k + 1} में ठीक" + (" (बिना लोगों वाला रूप)" if nopeople else ""))
            return {"data": data, "ok": True, "checked": True, "tries": k + 1, "why": ""}
        STATS["rejected"] += 1
        log(f"चित्र: जाँच में खारिज — {why}; दोबारा बना रहा हूँ")
    if "cf" in _DEAD and local_ok():   # बीच में Cloudflare की सीमा ख़त्म: GitHub के कंप्यूटर पर बिना लोगों वाला दृश्य
        return make_local(scene, style, seed, w, h, log)
    STATS["failed"] += 1
    log("चित्र: ठीक चित्र नहीं बना — सुरक्षित विकल्प लगेगा" + (f" ({why})" if why else ""))
    return {"data": b"", "ok": False, "checked": True, "tries": len(plans), "why": why}


def reset():
    for k in STATS:
        STATS[k] = 0


def summary() -> str:
    s = STATS
    return (f"AI चित्र: {s['made']} बने, {s['reused']} दृश्यों में दोबारा इस्तेमाल, {s['rejected']} खारिज करके फिर बनाए, "
            f"{s['failed']} की जगह सुरक्षित विकल्प, {s['unchecked']} बिना जाँच, {s['local']} GitHub के कंप्यूटर पर बने; "
            f"Cloudflare खर्च लगभग {round(s['units'])} इकाइयाँ")


def per_video() -> int:
    """एक वीडियो में ज़्यादा से ज़्यादा कितने नए AI चित्र (IMG_PER_VIDEO, डिफ़ॉल्ट 4) — बाक़ी दृश्य इन्हीं को नए कोण से बरतते हैं।"""
    try:
        return max(1, int(env("IMG_PER_VIDEO", "4")))
    except ValueError:
        return 4


def slots(n: int, cap: int = 0) -> set:
    """n दृश्यों (0..n-1) में से किन्हें नया चित्र मिले: पहला हमेशा, बाक़ी बराबर दूरी पर।"""
    cap = cap or per_video()
    if n <= cap:
        return set(range(n))
    return {round(k * (n - 1) / (cap - 1)) for k in range(cap)} if cap > 1 else {0}


def variant(data_or_img, k: int = 1):
    """दोबारा इस्तेमाल के लिए वही चित्र नए रूप में: शीशे जैसा उलटा + थोड़ा अलग हिस्सा (PIL Image लौटाता है)।"""
    from PIL import Image, ImageOps
    im = data_or_img if isinstance(data_or_img, Image.Image) else Image.open(io.BytesIO(data_or_img)).convert("RGB")
    im = ImageOps.mirror(im)
    w, h = im.size
    cw, ch = int(w * 0.86), int(h * 0.86)
    x = (w - cw) // 2 + (int(w * 0.06) if k % 2 else -int(w * 0.06))
    y = (h - ch) // 2 + (-int(h * 0.04) if k % 2 else int(h * 0.04))
    x, y = max(0, min(w - cw, x)), max(0, min(h - ch, y))
    STATS["reused"] += 1
    return im.crop((x, y, x + cw, y + ch)).resize((w, h), Image.LANCZOS)
