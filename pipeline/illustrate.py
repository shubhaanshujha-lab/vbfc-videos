"""स्क्रिप्ट की हर पंक्ति के अर्थ से मेल खाता सपाट (flat) 2D चित्र — AI से SVG बनवाकर, सुरक्षित छानकर।

scene_art(scenes, context) -> [svg या None, ...]   (scenes: [{"text": "..."}, ...] — हर दृश्य के लिए एक चित्र)
  • पूरी वीडियो के लिए सिर्फ़ एक AI-कॉल (सस्ता, और सारे चित्र एक ही शैली में)।
  • कुंजी न हो / AI विफल हो / SVG ग़लत हो → उस दृश्य का मान None; वहाँ पुराने कीवर्ड-आइकन चलते हैं।
  • कुंजी (जो भी हो): ANTHROPIC_API_KEY (ANTHROPIC_MODEL), GEMINI_API_KEY (GEMINI_MODEL), GROQ_API_KEY।
"""
import json, os, re
import xml.etree.ElementTree as ET

import requests

PALETTE = {"ink": "#2B1B17", "red": "#C0392B", "blue": "#2E6FA7", "orange": "#E8A33D", "maroon": "#7A1F1F",
           "gold": "#F2C14E", "sand": "#E9E1D3", "green": "#4E8B52", "sky": "#4A90C8", "skin": "#F1C9A0", "brown": "#7A4B2E",
           "white": "#FFFFFF", "grey": "#9AA0A6"}

SYSTEM = """You are an illustrator for short Hindi explainer videos. For every scene line you receive, draw ONE flat 2D vector
illustration that shows exactly WHAT THAT LINE IS ABOUT, so a viewer who mutes the sound still understands the picture.

Style: flat vector, thick dark outlines (stroke="#2B1B17" stroke-width="5" stroke-linejoin="round"), solid fills, no gradients,
no shadows, friendly and simple, like a modern explainer reel.

Hard rules:
- Output a JSON object: {"art":[{"i":0,"svg":"<g>...</g>"}, ...]} with one entry per scene index, nothing else.
- Each svg is a single <g> that fits inside a 300x300 box CENTERED on (0,0): every coordinate between -150 and 150.
- Use ONLY these elements: g, rect, circle, ellipse, path, polygon, polyline, line. NO text, NO image, NO use, NO style, NO script.
- Use ONLY these colors: """ + ", ".join(f"{k} {v}" for k, v in PALETTE.items()) + """.
- Compose 5 to 14 shapes that depict the specific subject of the line (the actual objects, place, action or idea:
  e.g. a satellite orbiting the Earth; a camera facing a coastline; a hospital building with a cross and an ambulance;
  a school building with children; a farmer with a plough; a river with a dam). Never a generic placeholder, never a ballot
  box unless the line is about voting.
- People: simple figures (rounded body, round head in skin color, hair as a dark cap). Never a real or recognisable person,
  no flags, no logos, no religious figures' faces.
- Different scenes must look different from each other: vary the subject and the composition.
- Keep every svg under 3500 characters."""

_ALLOWED_TAGS = {"g", "rect", "circle", "ellipse", "path", "polygon", "polyline", "line"}
_ALLOWED_ATTRS = {"x", "y", "cx", "cy", "r", "rx", "ry", "width", "height", "d", "points", "fill", "stroke", "stroke-width",
                  "stroke-linecap", "stroke-linejoin", "transform", "opacity", "fill-opacity", "stroke-dasharray",
                  "x1", "y1", "x2", "y2"}
_COLOR = re.compile(r"^(none|#[0-9a-fA-F]{3,8})$")
_NUMLIST = re.compile(r"^[0-9eE+\-.,\s]*$")
_PATH = re.compile(r"^[MmLlHhVvCcSsQqTtAaZz0-9eE+\-.,\s]*$")
_TRANSFORM = re.compile(r"^(\s*(translate|scale|rotate)\(\s*[-0-9.,\s]+\)\s*)+$")


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def clean_svg(svg: str, max_elems: int = 90, max_len: int = 7000):
    """AI के SVG से सिर्फ़ सुरक्षित आकार/गुण रखकर भीतरी markup लौटाता है; भरोसे लायक न हो तो None।"""
    if not isinstance(svg, str) or not svg.strip() or len(svg) > max_len * 2:
        return None
    s = svg.strip()
    s = re.sub(r"^```(?:svg|xml)?|```$", "", s, flags=re.M).strip()
    s = re.sub(r"<\?xml[^>]*\?>|<!DOCTYPE[^>]*>", "", s)
    if "<!ENTITY" in s or "<script" in s.lower():
        return None
    s = re.sub(r'\sxmlns(:\w+)?="[^"]*"', "", s)
    try:
        root = ET.fromstring("<root>" + s + "</root>")
    except ET.ParseError:
        return None
    count = [0]

    def walk(el):
        t = _local(el.tag)
        if t not in _ALLOWED_TAGS:
            return None
        count[0] += 1
        if count[0] > max_elems:
            raise ValueError("बहुत ज़्यादा तत्व")
        attrs = []
        for k, v in el.attrib.items():
            k = _local(k)
            v = (v or "").strip()
            if k not in _ALLOWED_ATTRS or len(v) > 1600:
                continue
            if k in ("fill", "stroke"):
                if not _COLOR.match(v):
                    continue
            elif k == "d":
                if not _PATH.match(v):
                    continue
            elif k == "transform":
                if not _TRANSFORM.match(v):
                    continue
            elif k == "stroke-linecap" or k == "stroke-linejoin":
                if v not in ("round", "butt", "square", "miter", "bevel"):
                    continue
            elif not _NUMLIST.match(v):
                continue
            attrs.append(f'{k}="{v}"')
        kids = ""
        if t == "g":
            for c in el:
                r = walk(c)
                if r:
                    kids += r
        elif t in ("rect", "circle", "ellipse", "path", "polygon", "polyline", "line") and len(el):
            pass
        if t == "g" and not kids:
            return None
        if t != "g" and not attrs:
            return None
        a = (" " + " ".join(attrs)) if attrs else ""
        return f"<{t}{a}>{kids}</{t}>" if t == "g" else f"<{t}{a}/>"

    try:
        out = ""
        for c in root:
            r = walk(c)
            if r:
                out += r
    except ValueError:
        return None
    if not out or len(out) > max_len:
        return None
    # कम से कम 3 आकार — वरना यह चित्र नहीं, लकीर-भर है
    if len(re.findall(r"<(rect|circle|ellipse|path|polygon|polyline|line)\b", out)) < 3:
        return None
    return out if out.startswith("<g") else "<g>" + out + "</g>"


# ---------------------------------------------------------------- AI-कॉल (Claude → Gemini → Groq)
def _json_from(txt: str):
    txt = re.sub(r"^```(?:json)?|```$", "", (txt or "").strip(), flags=re.M).strip()
    a, b = txt.find("{"), txt.rfind("}")
    if a < 0 or b < a:
        raise ValueError("JSON नहीं")
    return json.loads(txt[a:b + 1])


def _claude(system: str, prompt: str) -> dict:
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    base = (os.environ.get("ANTHROPIC_BASE") or "https://api.anthropic.com").rstrip("/")
    models = [m for m in dict.fromkeys([os.environ.get("ANTHROPIC_MODEL", "").strip(), "claude-sonnet-5-5", "claude-haiku-5-5"]) if m]
    err = None
    for model in models:
        r = requests.post(base + "/v1/messages", headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                          json={"model": model, "max_tokens": 12000, "system": system + "\nReturn ONLY the JSON object.",
                                "messages": [{"role": "user", "content": prompt}]}, timeout=240)
        if r.status_code != 200:
            err = f"{model}: HTTP {r.status_code}"
            if r.status_code in (401, 402, 403):
                break
            continue
        try:
            return _json_from("".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text"))
        except Exception as e:
            err = f"{model}: {e}"
    raise RuntimeError(err or "Claude विफल")


def _gemini(system: str, prompt: str) -> dict:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    base = (os.environ.get("GEMINI_BASE") or "https://generativelanguage.googleapis.com").rstrip("/")
    err = None
    for m in dict.fromkeys([os.environ.get("GEMINI_MODEL", "").strip(), "gemini-flash-latest"]):
        if not m:
            continue
        r = requests.post(f"{base}/v1beta/models/{m}:generateContent", params={"key": key}, timeout=240, json={
            "systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.6, "responseMimeType": "application/json", "maxOutputTokens": 16000}})
        if r.status_code != 200:
            err = f"{m}: HTTP {r.status_code}"
            continue
        try:
            return _json_from(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        except Exception as e:
            err = f"{m}: {e}"
    raise RuntimeError(err or "Gemini विफल")


def _groq(system: str, prompt: str) -> dict:
    key = (os.environ.get("GROQ_API_KEY") or os.environ.get("AI_API_KEY") or "").strip()
    base = (os.environ.get("AI_BASE_URL") or "https://api.groq.com/openai/v1").rstrip("/")
    err = None
    for model in dict.fromkeys([os.environ.get("AI_MODEL", "").strip(), "llama-3.3-70b-versatile", "openai/gpt-oss-120b"]):
        if not model:
            continue
        r = requests.post(base + "/chat/completions", headers={"Authorization": "Bearer " + key}, timeout=240, json={
            "model": model, "temperature": 0.6, "max_tokens": 8000, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]})
        if r.status_code != 200:
            err = f"{model}: HTTP {r.status_code}"
            continue
        try:
            return _json_from(r.json()["choices"][0]["message"]["content"])
        except Exception as e:
            err = f"{model}: {e}"
    raise RuntimeError(err or "Groq विफल")


def _ask(system: str, prompt: str, log=print):
    for name, env_names, fn in (("Claude", ("ANTHROPIC_API_KEY",), _claude), ("Gemini", ("GEMINI_API_KEY",), _gemini),
                                ("Groq", ("GROQ_API_KEY", "AI_API_KEY"), _groq)):
        if not any(os.environ.get(e, "").strip() for e in env_names):
            continue
        try:
            return fn(system, prompt)
        except Exception as e:
            log(f"चित्र: {name} विफल ({str(e)[:140]}) — अगला विकल्प, अगर हो")
    return None


def has_key() -> bool:
    return any(os.environ.get(e, "").strip() for e in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY", "AI_API_KEY"))


def scene_art(scenes: list, context: str = "", log=print) -> list:
    """scenes: [{"text": "<उस दृश्य की पंक्ति/कथन>"}, ...] → हर दृश्य के लिए सुरक्षित SVG (या None)।"""
    n = len(scenes)
    out = [None] * n
    todo = [(i, (s.get("text") or "").strip()) for i, s in enumerate(scenes) if (s.get("text") or "").strip()]
    if not todo or not has_key():
        if todo:
            log("चित्र: कोई AI कुंजी नहीं मिली — मानक आइकन इस्तेमाल होंगे")
        return out
    lines = "\n".join(f"{i}: {t}" for i, t in todo)
    prompt = (f"Video topic / headline (Hindi): {context or '-'}\n\nScenes (index: line). Draw one illustration per index, "
              f"each showing exactly what its own line says:\n{lines}\n\nReturn {{\"art\":[{{\"i\":<index>,\"svg\":\"<g>...</g>\"}}, ...]}}")
    raw = _ask(SYSTEM, prompt, log)
    if not raw:
        return out
    ok = 0
    for it in (raw.get("art") or raw.get("scenes") or []):
        try:
            i = int(it.get("i"))
        except Exception:
            continue
        if 0 <= i < n:
            svg = clean_svg(it.get("svg"))
            if svg:
                out[i] = svg
                ok += 1
    log(f"चित्र: {ok}/{len(todo)} दृश्यों के लिए स्क्रिप्ट-आधारित चित्र बने")
    return out
