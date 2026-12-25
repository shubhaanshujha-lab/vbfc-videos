"""दृश्य: Pexels (फ़ोटो/क्लिप), AI तस्वीर (Pollinations), या सिर्फ़ डिज़ाइन की हुई स्लाइड।
जो स्रोत विफल हो, अगला आज़माया जाता है; आख़िर में हमेशा डिज़ाइन स्लाइड।"""
import os, random, re, time, urllib.parse
from .common import env, http, log, ffmpeg
from .styles import get_style
from . import looks, imgguard

PEXELS_BASE = lambda: env("PEXELS_BASE", "https://api.pexels.com").rstrip("/")
PIXABAY_BASE = lambda: env("PIXABAY_BASE", "https://pixabay.com").rstrip("/")
AI_IMG_BASE = lambda: env("AI_IMG_BASE", "https://image.pollinations.ai").rstrip("/")


class Visuals:
    def __init__(self, mode: str, orient: str, style_key: str, work: str, seed: int = 7, look: str = "real"):
        self.mode, self.orient, self.work = mode, orient, work
        self.look = looks.key(look)
        self.style = get_style(style_key)
        self.used = set()
        self.rnd = random.Random(seed)
        self.seed_off = 0 if seed == 7 else seed
        self.W, self.H = (1080, 1920) if orient == "v" else (1920, 1080)
        self.ai_fail = 0      # लगातार विफलताएँ (सफलता पर शून्य)
        self.pool = []        # अब तक मिली पृष्ठभूमियाँ: कुछ न मिले तो इन्हीं को दोबारा (नए ज़ूम के साथ) बरतना
        self._last_ai = 0.0
        self._fps = []        # अब तक की AI तस्वीरों की उँगली-छाप (दोहराव पकड़ने के लिए)
        self.credits = []     # खुले-लाइसेंस वाली फ़ोटो के श्रेय (कैप्शन में जुड़ते हैं)
        self._dead_keys = set()
        self._dead_prov = set()   # जिन AI सेवाओं ने भुगतान/अनुमति माँगी, उन्हें इस वीडियो में दोबारा न आज़माएँ
        self._open_dead = set()  # जिन खुले स्रोतों ने मना किया, उन्हें इस वीडियो में दोबारा न आज़माएँ
        imgguard.reset()
        self.fresh = None     # किन दृश्यों को नया AI चित्र (plan() भरता है); बाक़ी पिछले चित्र का नया रूप — Cloudflare खर्च बचाने को
        self.ai_last = None

    # ---- स्रोतों का क्रम ----
    def order(self, idx: int, kind: str) -> list:
        if self.mode == "slides" or kind == "outro":
            return []
        if not looks.is_real(self.look):
            return ["ai"]          # कार्टून/पिक्सर/बॉलीवुड आदि स्टॉक से नहीं मिलते — सिर्फ़ AI चित्र
        if self.mode == "stock":
            return ["stock", "ai"]
        if self.mode == "ai":
            return ["ai", "stock"]
        # mix: स्टॉक (Pexels/Pixabay की key हो तो चलते क्लिप भी; वरना बिना key वाले खुले स्रोत Wikimedia/Openverse) और AI बारी-बारी
        if env("PEXELS_API_KEY") or env("PIXABAY_API_KEY"):
            return ["stock", "ai"] if idx % 3 != 2 else ["ai", "stock"]
        # key न हो तो AI पहले (दृश्य-वर्णन के अनुसार बनती है); खुले स्रोत की फ़ोटो तभी जब AI न चले, और वह भी सिर्फ़ ठीक-ठाक मेल खाने पर
        return ["ai", "stock"]

    def plan(self, kinds: list, skip=()):
        """kinds = हर दृश्य का kind। AI-शैलियों में एक वीडियो में ज़्यादा से ज़्यादा IMG_PER_VIDEO (डिफ़ॉल्ट 5) नए चित्र।"""
        body = [i for i, k in enumerate(kinds) if k != "outro" and i not in skip]
        try:
            cap = max(1, int(env("IMG_PER_VIDEO", "5")))
        except ValueError:
            cap = 5
        self.fresh = {body[k] for k in imgguard.slots(len(body), cap)} if body else set()

    def _reuse(self, idx):
        out = os.path.join(self.work, f"bg{idx}.jpg")
        imgguard.variant(open(self.ai_last, "rb").read(), idx).save(out, "JPEG", quality=92)
        return {"type": "image", "path": out}

    def get(self, idx: int, scene: dict):
        """-> {'type': 'image'|'video'|'none', 'path': ...}"""
        ai_only = not looks.is_real(self.look) and self.mode != "slides" and scene.get("kind") != "outro"
        if ai_only and self.fresh is not None and idx not in self.fresh and self.ai_last:
            return self._reuse(idx)
        for src in self.order(idx, scene.get("kind", "point")):
            if src == "ai" and (self.ai_fail >= 5 or getattr(self, "_ai_dead", False)):
                continue
            try:
                res = self._stock(idx, scene) if src == "stock" else self._ai(idx, scene)
                if res:
                    if src == "ai":
                        self.ai_fail = 0
                    self.pool.append(res)
                    return res
            except Exception as e:
                log(f"दृश्य {idx + 1}: {src} विफल ({str(e)[:140]})")
                if src == "ai":
                    self.ai_fail += 1
        if ai_only and self.ai_last:   # AI-शैली: जाँचा हुआ पिछला चित्र नए रूप में, सादी स्लाइड से बेहतर मेल
            return self._reuse(idx)
        # असंबद्ध पुरानी तस्वीर दोहराने से बेहतर है: विषय के आइकन वाली डिज़ाइन-स्लाइड (वह हमेशा विषय से मेल खाती है)
        log(f"दृश्य {idx + 1}: मेल खाती तस्वीर नहीं मिली — डिज़ाइन-स्लाइड")
        return {"type": "none", "path": None}

    # ---- Pexels ----
    def _queries(self, scene):
        q = scene.get("visual_query") or ""
        return [x for x in [q, self.rnd.choice(self.style["queries"])] if x]

    def _stock(self, idx, scene):
        """स्टॉक: पहले Pexels (key हो तो), फिर Pixabay।"""
        res = None
        if env("PEXELS_API_KEY"):
            try:
                res = self._pexels(idx, scene)
            except Exception as e:
                log(f"दृश्य {idx + 1}: Pexels विफल ({str(e)[:100]})")
        if not res and env("PIXABAY_API_KEY"):
            res = self._pixabay(idx, scene)
        if not res and env("OPEN_STOCK", "1") == "1":     # बिना key वाले खुले स्रोत
            res = self._open_stock(idx, scene)
        return res

    # ---- बिना key वाले खुले स्रोत: Wikimedia Commons, फिर Openverse ----
    _OK_LIC = ("cc0", "pd", "public domain", "cc by", "cc-by", "cc by-sa", "cc-by-sa", "gfdl", "attribution")
    _STOP = set("the a an of and in on at to for with from by is are was india indian image photo picture scene people person"
                " man woman close up shot view street small large old new background".split())
    _BAD_WORDS = ("painting", "portrait", "drawing", "engraving", "illustration", "sketch", "museum", "statue", "manuscript", "oil on", "logo", "map of", "flag of", "diagram", "chart", "coat of arms", "svg", "icon", "poster", "screenshot",
                  "stamp", "signature", "portrait of", "nude", "advert", "cover", "scan", "book", "manuscript")

    def _open_stock(self, idx, scene):
        queries = []
        for q in self._queries(scene):
            q = " ".join(q.replace(",", " ").split())[:80]
            if q and q not in queries:
                queries.append(q)
                if len(q.split()) > 3:                    # लंबा वाक्य कम नतीजे देता है: पहले तीन शब्द भी आज़माएँ
                    queries.append(" ".join(q.split()[:3]))
        for src in ("commons", "openverse"):
            if src in self._open_dead:
                continue
            for q in queries:
                try:
                    res = self._commons(idx, q) if src == "commons" else self._openverse(idx, q)
                except Exception as e:
                    log(f"दृश्य {idx + 1}: {src} विफल ({str(e)[:100]})")
                    self._open_dead.add(src)
                    break
                if res:
                    return res
        return None

    def _fit(self, w, h) -> bool:
        """चित्र ऊर्ध्वाधर/क्षैतिज फ़्रेम में बिना ज़्यादा कटे बैठे और काफ़ी बड़ा हो।"""
        if not w or not h or max(w, h) < 1000 or min(w, h) < 640:
            return False
        r = w / h
        return (r <= 1.1) if self.orient == "v" else (r >= 1.2)

    def _relevant(self, q: str, *texts) -> bool:
        """खोज-शब्दों में से कम से कम आधे (न्यूनतम 2) शीर्षक/वर्णन में मिलें, वरना फ़ोटो असंबद्ध मानी जाएगी।"""
        toks = [w for w in re.findall(r"[a-z]{4,}", q.lower()) if w not in self._STOP]
        if not toks:
            return False
        blob = " ".join(texts).lower()
        hit = sum(1 for w in set(toks) if w[:5] in blob)
        return hit >= min(len(set(toks)), max(2, (len(set(toks)) + 1) // 2))

    def _ok_title(self, t: str) -> bool:
        t = (t or "").lower()
        return t.endswith((".jpg", ".jpeg")) and not any(b in t for b in self._BAD_WORDS)

    def _commons(self, idx, q):
        ua = {"User-Agent": env("OPEN_UA", "VBFCVideoBot/1.0 (https://vbfc.org.in; vbfc@vbfc.org.in)")}
        prm = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 30,
               "gsrsearch": f"{q} filetype:bitmap", "prop": "imageinfo", "iiprop": "url|size|extmetadata",
               "iiurlwidth": 1600 if self.orient != "v" else 1400}
        r = http("GET", "https://commons.wikimedia.org/w/api.php", params=prm, headers=ua, timeout=40)
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}")
        pages = list(((r.json().get("query") or {}).get("pages") or {}).values())
        pages.sort(key=lambda p: p.get("index", 0))
        cand = []
        for pg in pages:
            ii = (pg.get("imageinfo") or [{}])[0]
            meta = ii.get("extmetadata") or {}
            lic = (meta.get("LicenseShortName", {}).get("value") or "").lower()
            if ("commons", pg.get("pageid")) in self.used or not self._ok_title(pg.get("title", "")):
                continue
            if not lic or ("nc" in lic.split() or "-nc" in lic or "nd" in lic.replace("and", "")) or not any(k in lic for k in self._OK_LIC):
                continue
            desc = re.sub(r"<[^>]+>", " ", (meta.get("ImageDescription", {}).get("value") or ""))
            cats = (meta.get("Categories", {}).get("value") or "").replace("|", " ")
            if self._fit(ii.get("width"), ii.get("height")) and self._relevant(q, pg.get("title", ""), desc, cats):
                cand.append((pg, ii, meta, lic))
        self.rnd.shuffle(cand)
        for pg, ii, meta, lic in cand[:4]:
            url = ii.get("thumburl") or ii.get("url")
            out = os.path.join(self.work, f"bg{idx}.jpg")
            try:
                self._download(url, out, headers=ua)
            except Exception:
                continue
            if self._reject_img(out):
                continue
            self.used.add(("commons", pg.get("pageid")))
            who = re.sub(r"<[^>]+>", "", (meta.get("Artist", {}).get("value") or "")).strip()[:50]
            self._credit(f"{who or 'Wikimedia Commons'} ({(meta.get('LicenseShortName', {}).get('value') or lic)[:30]}, Wikimedia Commons)")
            return {"type": "image", "path": out}
        return None

    def _openverse(self, idx, q):
        ua = {"User-Agent": env("OPEN_UA", "VBFCVideoBot/1.0 (https://vbfc.org.in; vbfc@vbfc.org.in)")}
        prm = {"q": q, "license_type": "commercial,modification", "extension": "jpg", "page_size": 20,
               "category": "photograph", "aspect_ratio": "tall" if self.orient == "v" else "wide", "mature": "false"}
        r = http("GET", "https://api.openverse.org/v1/images/", params=prm, headers=ua, timeout=40, tries=1)
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}")
        res = [x for x in r.json().get("results", []) if ("ov", x.get("id")) not in self.used
               and self._fit(x.get("width"), x.get("height")) and self._ok_title(x.get("title", "") + ".jpg")
               and self._relevant(q, x.get("title", ""), " ".join(t.get("name", "") for t in (x.get("tags") or [])))]
        self.rnd.shuffle(res)
        for x in res[:4]:
            out = os.path.join(self.work, f"bg{idx}.jpg")
            try:
                self._download(x["url"], out, headers=ua)
            except Exception:
                continue
            if self._reject_img(out):
                continue
            self.used.add(("ov", x.get("id")))
            lic = f"{x.get('license', '')} {x.get('license_version') or ''}".strip().upper()
            self._credit(f"{(x.get('creator') or 'अज्ञात')[:50]} ({lic}, {x.get('source') or 'Openverse'})")
            return {"type": "image", "path": out}
        return None

    def _credit(self, line: str):
        if line not in self.credits:
            self.credits.append(line)

    def _reject_img(self, path: str) -> bool:
        """पहले से लग चुकी या बहुत मिलती-जुलती तस्वीर, या कटी/टूटी फ़ाइल न लें।"""
        try:
            data = open(path, "rb").read()
            fp = self._fp(data)
            if fp is None and len(data) < 20000:
                return True
            if self._dup(fp):
                return True
            if fp is not None:
                self._fps.append(fp)
            return False
        except Exception:
            return True

    # ---- Pixabay (मुफ़्त key, फ़ोटो + वीडियो) ----
    def _pixabay(self, idx, scene):
        key = env("PIXABAY_API_KEY")
        base = PIXABAY_BASE()
        v = self.orient == "v"
        for q in self._queries(scene):
            q = q[:90]
            if env("PIXABAY_VIDEOS", "1") == "1":
                r = http("GET", f"{base}/api/videos/", params={"key": key, "q": q, "safesearch": "true", "per_page": 20}, timeout=40)
                if r.status_code == 200:
                    hits = [h for h in r.json().get("hits", []) if ("pv", h["id"]) not in self.used]
                    self.rnd.shuffle(hits)
                    for h in hits:
                        for size in ("medium", "large", "small"):
                            f = (h.get("videos") or {}).get(size) or {}
                            w, hh = f.get("width") or 0, f.get("height") or 0
                            if f.get("url") and w and hh and ((hh >= w) if v else (w >= hh)) and max(w, hh) >= 900:
                                out = os.path.join(self.work, f"bg{idx}.mp4")
                                self._download(f["url"], out)
                                self.used.add(("pv", h["id"]))
                                return {"type": "video", "path": out}
            r = http("GET", f"{base}/api/", params={"key": key, "q": q, "image_type": "photo", "safesearch": "true",
                                                    "orientation": "vertical" if v else "horizontal", "min_width": 700,
                                                    "per_page": 20}, timeout=40)
            if r.status_code == 200:
                hits = [h for h in r.json().get("hits", []) if ("pp", h["id"]) not in self.used]
                self.rnd.shuffle(hits)
                for h in hits:
                    url = h.get("largeImageURL") or h.get("webformatURL")
                    if url:
                        out = os.path.join(self.work, f"bg{idx}.jpg")
                        self._download(url, out)
                        self.used.add(("pp", h["id"]))
                        return {"type": "image", "path": out}
        return None

    # ---- Pexels ----
    def _pexels(self, idx, scene):
        key = env("PEXELS_API_KEY")
        if not key:
            return None
        hdr = {"Authorization": key}
        ori = "portrait" if self.orient == "v" else "landscape"
        want_clip = env("PEXELS_VIDEOS", "1") == "1"
        for q in self._queries(scene):
            if want_clip:
                r = http("GET", f"{PEXELS_BASE()}/videos/search", headers=hdr,
                         params={"query": q, "orientation": ori, "size": "medium", "per_page": 12}, timeout=40)
                if r.status_code == 200:
                    vids = [v for v in r.json().get("videos", []) if ("v", v["id"]) not in self.used]
                    self.rnd.shuffle(vids)
                    for v in vids:
                        files = [f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4"
                                 and 700 <= (f.get("width") or 0) <= 1920]
                        if not files:
                            continue
                        files.sort(key=lambda f: abs((f["width"] if self.orient == "v" else f["width"]) - (1080 if self.orient == "v" else 1280)))
                        out = os.path.join(self.work, f"bg{idx}.mp4")
                        self._download(files[0]["link"], out)
                        self.used.add(("v", v["id"]))
                        return {"type": "video", "path": out}
            r = http("GET", f"{PEXELS_BASE()}/v1/search", headers=hdr,
                     params={"query": q, "orientation": ori, "per_page": 15}, timeout=40)
            if r.status_code == 200:
                ph = [p for p in r.json().get("photos", []) if ("p", p["id"]) not in self.used]
                self.rnd.shuffle(ph)
                if ph:
                    src = ph[0]["src"]
                    url = src.get("large2x") or src.get("large") or src.get("original")
                    out = os.path.join(self.work, f"bg{idx}.jpg")
                    self._download(url, out)
                    self.used.add(("p", ph[0]["id"]))
                    return {"type": "image", "path": out}
        return None

    # ---- AI तस्वीर ----
    @staticmethod
    def _fp(data: bytes):
        """तस्वीर की 64-बिट उँगली-छाप (dHash)। PIL न चले तो None।"""
        try:
            import io
            from PIL import Image
            im = Image.open(io.BytesIO(data)).convert("L").resize((9, 8))
            px = list(im.getdata())
            bits = 0
            for r in range(8):
                for c in range(8):
                    bits = (bits << 1) | (1 if px[r * 9 + c] > px[r * 9 + c + 1] else 0)
            return bits
        except Exception:
            return None

    def _dup(self, fp) -> bool:
        return fp is not None and any(bin(fp ^ o).count("1") <= 8 for o in self._fps)

    # ---- AI तस्वीर: कई सेवाएँ, जो चले वही। क्रम: Cloudflare (मुफ़्त दैनिक सीमा) → Gemini (आपकी मौजूदा key) → Pollinations ----
    def _providers(self):
        pr = []
        if env("CF_ACCOUNT_ID") and env("CF_API_TOKEN"):
            pr.append("cloudflare")
        if imgguard.local_ok():
            pr.append("local")      # Cloudflare की सीमा ख़त्म: GitHub के कंप्यूटर पर बिना लोगों वाला दृश्य (imgguard)
        if self._gkeys() and env("GEMINI_IMAGES", "1") == "1":
            pr.append("gemini")
        pr.append("pollinations")
        return [x for x in pr if x not in self._dead_prov]

    def _cf_bytes(self, prompt, seed):
        import base64
        url = (f"https://api.cloudflare.com/client/v4/accounts/{env('CF_ACCOUNT_ID')}/ai/run/"
               f"{env('CF_IMG_MODEL', '@cf/black-forest-labs/flux-1-schnell')}")
        r = http("POST", url, headers={"Authorization": "Bearer " + env("CF_API_TOKEN")},
                 json={"prompt": prompt[:2000], "steps": 6}, timeout=120, tries=2)
        if r.status_code in (401, 403, 429) or (r.status_code == 400 and "neurons" in r.text.lower()):
            self._dead_prov.add("cloudflare")
            raise RuntimeError(f"Cloudflare HTTP {r.status_code}: {r.text[:140]}")
        if r.status_code != 200:
            raise RuntimeError(f"Cloudflare HTTP {r.status_code}: {r.text[:140]}")
        d = r.json()
        b64 = ((d.get("result") or {}).get("image")) or d.get("image")
        if not b64:
            raise RuntimeError("Cloudflare: तस्वीर नहीं आई")
        return base64.b64decode(b64)

    def _gkeys(self):
        """GEMINI_IMG_KEYS (अल्पविराम से अलग, कई खातों की) या वरना GEMINI_API_KEY; थक चुकी key छोड़कर।"""
        ks = [k.strip() for k in (env("GEMINI_IMG_KEYS") or env("GEMINI_API_KEY")).split(",") if k.strip()]
        return [k for k in ks if k not in self._dead_keys]

    def _gemini_bytes(self, prompt, seed):
        import base64
        model = env("GEMINI_IMG_MODEL", "gemini-2.5-flash-image")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        body = {"contents": [{"parts": [{"text": "Generate an image: " + prompt}]}],
                "generationConfig": {"responseModalities": ["IMAGE"],
                                     "imageConfig": {"aspectRatio": "9:16" if self.orient == "v" else "16:9"}}}
        r = None
        for key in self._gkeys():
            r = http("POST", url, headers={"x-goog-api-key": key}, json=body, timeout=120, tries=2)
            if r.status_code == 200:
                break
            log(f"Gemini key …{key[-4:]}: HTTP {r.status_code} {r.text[:120]}")
            if r.status_code in (400, 401, 402, 403, 404, 429):    # इस खाते की सीमा/अनुमति ख़त्म: अगला खाता
                self._dead_keys.add(key)
                continue
            raise RuntimeError(f"Gemini HTTP {r.status_code}")
        if r is None or r.status_code != 200:
            self._dead_prov.add("gemini")
            raise RuntimeError(f"Gemini: कोई key नहीं चली (HTTP {r.status_code if r is not None else '-'})")
        for c in (r.json().get("candidates") or []):
            for part in ((c.get("content") or {}).get("parts") or []):
                inl = part.get("inlineData") or part.get("inline_data")
                if inl and inl.get("data"):
                    return base64.b64decode(inl["data"])
        raise RuntimeError("Gemini: तस्वीर नहीं आई")

    def _poll_bytes(self, idx, prompt, _try):
        w, h = (768, 1344) if self.orient == "v" else (1344, 768)
        pkey = env("POLLINATIONS_API_KEY")
        hdr = None
        if pkey:
            url = f"{env('POLLINATIONS_KEYED_BASE', 'https://gen.pollinations.ai').rstrip('/')}/image/{urllib.parse.quote(prompt)}"
            hdr = {"Authorization": "Bearer " + pkey}
            wait = 1.0 - (time.time() - self._last_ai)
        else:
            url = f"{AI_IMG_BASE()}/prompt/{urllib.parse.quote(prompt)}"
            wait = 4.0 - (time.time() - self._last_ai)
        if wait > 0:
            time.sleep(wait)
        r = None
        models = [m.strip() for m in env("AI_IMG_MODELS", "flux,").split(",")]
        for k, model in enumerate(models):
            prm = {"width": w, "height": h, "nologo": "true", "seed": 1000 + idx + 17 * k + self.seed_off + 7919 * _try,
                   "negative_prompt": looks.negative(self.look)}
            if model:
                prm["model"] = model
            r = http("GET", url, params=prm, headers=hdr, timeout=150, tries=3) if hdr else http("GET", url, params=prm, timeout=150, tries=3)
            self._last_ai = time.time()
            ct = r.headers.get("content-type", "")
            if r.status_code == 200 and ct.startswith("image/") and len(r.content) >= 5000:
                return r.content
            if r.status_code in (401, 402, 403) and hdr:
                log(f"Pollinations key से HTTP {r.status_code} — बिना key आज़मा रहा हूँ")
                hdr = None
                url = f"{AI_IMG_BASE()}/prompt/{urllib.parse.quote(prompt)}"
                continue
            if r.status_code in (401, 402, 403):
                self._dead_prov.add("pollinations")
                raise RuntimeError(f"Pollinations HTTP {r.status_code} (भुगतान/अनुमति)")
            time.sleep(5)
        raise RuntimeError(f"Pollinations HTTP {r.status_code if r is not None else '?'}")

    def _ai(self, idx, scene, _try=0):
        prompt = scene.get("image_prompt") or ((scene.get("visual_query") or "") + " india")
        if not prompt.strip():
            return None
        base_prompt = prompt
        # दृश्य-वर्णन पहले, फिर छोटा भारत-संदर्भ, फिर शैली
        prompt = f"{prompt.rstrip('. ')}. {looks.india_context(prompt)}, {looks.suffix(self.look)}"
        seed = 1000 + idx + self.seed_off + 7919 * _try
        data, last = None, None
        w, h = (720, 1280) if self.orient == "v" else (1280, 720)
        for prov in self._providers():
            try:
                if prov == "cloudflare":
                    # imgguard: FLUX.2 klein + बनावट के नियम + हर चित्र की मुफ़्त जाँच (कटे सिर/गलत अंग/लिखावट) + दोबारा
                    g = imgguard.make(f"{base_prompt.rstrip('. ')}. {looks.india_context(base_prompt)}", looks.LOOKS[self.look],
                                      seed, w, h, log)
                    if "cf" in imgguard._DEAD:
                        self._dead_prov.add("cloudflare")
                    data = g["data"] or None
                    if data is None and g["tries"] and not ("cf" in imgguard._DEAD):
                        # जाँच में बार-बार खारिज: बिना जाँच वाली दूसरी सेवा पर न जाएँ — डिज़ाइन-स्लाइड बेहतर
                        last = RuntimeError("AI चित्र जाँच में खारिज: " + g["why"])
                        break
                elif prov == "local":
                    g = imgguard.make_local(base_prompt.rstrip(". "), looks.LOOKS[self.look], seed, w, h, log)
                    if "local" in imgguard._DEAD:
                        self._dead_prov.add("local")
                    data = g["data"] or None
                    if data is None:
                        last = RuntimeError("स्थानीय चित्र नहीं बना: " + g["why"])
                        break
                else:
                    data = (self._gemini_bytes(prompt, seed) if prov == "gemini" else self._poll_bytes(idx, prompt, _try))
                    if data and len(data) >= 5000:
                        ok, why = imgguard.check(data, log)
                        if ok is False:
                            log(f"दृश्य {idx + 1}: {prov} का चित्र जाँच में खारिज — {why}")
                            data = None
                            continue
                if data and len(data) >= 5000:
                    self._last_ok = prov
                    break
                data = None
            except Exception as e:
                last = e
                log(f"दृश्य {idx + 1}: AI सेवा {prov} विफल ({str(e)[:170]})")
        if not data:
            if not self._providers():
                self._ai_dead = True
                log("AI चित्र बंद: कोई सेवा नहीं चली — बाक़ी दृश्य डिज़ाइन-स्लाइड से बनेंगे")
            raise RuntimeError(f"AI तस्वीर नहीं बनी ({str(last)[:100]})")
        fp = self._fp(data)
        if self._dup(fp):  # पहले जैसी तस्वीर: दूसरा कोण और बीज आज़माइए
            if _try < 2:
                log(f"दृश्य {idx + 1}: AI तस्वीर पिछली जैसी आई — नए कोण/बीज से दोबारा ({_try + 1})")
                alt = (", seen from a different camera angle with different people and a different place",
                       ", wide establishing shot of a completely different location")[_try]
                return self._ai(idx, dict(scene, image_prompt=base_prompt + alt), _try + 1)
            raise RuntimeError("AI तस्वीर बार-बार पिछली जैसी आई")
        if fp is not None:
            self._fps.append(fp)
        out = os.path.join(self.work, f"bg{idx}.jpg")
        with open(out, "wb") as f:
            f.write(data)
        self.ai_last = out
        return {"type": "image", "path": out}

    def _download(self, url, out, headers=None):
        r = http("GET", url, timeout=240, stream=False, **({"headers": headers} if headers else {}))
        if r.status_code != 200 or len(r.content) < 5000:
            raise RuntimeError(f"डाउनलोड HTTP {r.status_code}")
        with open(out, "wb") as f:
            f.write(r.content)
